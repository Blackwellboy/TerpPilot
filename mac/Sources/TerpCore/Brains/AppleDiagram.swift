import Foundation

/// A single drawing from the first planner prompt. The model supplies words,
/// never a step. Diagram joins the boxes in order when arrows are omitted.
enum AppleDiagram {
    struct Draft { let title: String, labels: [String] }
    static let limit = 7

    private static let request = Rule(#"(?:(?:hey terp|please|can you|could you|would you),? )*(?:(?:draw|make|create)(?: me)? (?:a )?(?:simple )?(?:diagram|flow ?chart) (?:of|showing|about|explaining|to explain) (.+?)|explain (.+?) (?:as|with|in) (?:a )?(?:simple )?(?:diagram|flow ?chart))(?:,? please)?[.!?]?"#, .caseInsensitive)
    private static let subject = Rule(#"[\p{L}\p{N}]+(?:[ -][\p{L}\p{N}]+)*"#)
    private static let other = Rule(#"\b(?:no|not|never|dont|cancel|without|instead|except|avoid|stop|and|then|also|but|or|while|before|after|save|export|copy|paste|write|send|share|print|download|upload|open|launch|click|email|using|via|into|onto|with|in|on|from|for|to my|to the app)\b"#, .caseInsensitive)
    private static let reference = Rule(#"\b(?:it|this|that|these|those|selected|selection|highlighted|screen|post|tweet|passage|article|above|below|here)\b"#, .caseInsensitive)
    private static let local = Rule(#"(?:(?:this|that|the) (?:post|tweet|article|passage|text|selection)|(?:the |this )?(?:selected|highlighted) (?:text|passage|post|tweet)|this|it)"#)
    private static let selection = "Selected text (“this” may mean it): "

    private static func unquote(_ value: String) -> String? {
        (try? JSONSerialization.jsonObject(with: Data(value.utf8), options: .fragmentsAllowed)) as? String
    }

    /// Pilot.describe quotes each row. A field, address, menu, other window,
    /// remembered conversation or model instruction is not the post.
    private static func source(_ lines: [String], _ topic: String) -> String? {
        guard let start = lines.firstIndex(of: ""), lines.dropFirst(start + 1).first?.hasPrefix("Window: ") == true,
              let controls = lines.firstIndex(of: "Controls:"), controls > start else { return nil }
        let visible = lines.dropFirst(controls + 1).prefix { $0 != "Open windows:" && !$0.hasPrefix("Menu commands:") && !$0.hasPrefix("Words drawn in it") }
        if let mark = visible.first(where: { $0.hasPrefix(selection) }) {
            return unquote(String(mark.dropFirst(selection.count)))?.flat
        }
        guard topic != "it", topic != "this", !topic.contains("select"), !topic.contains("highlight"), !visible.contains(where: { $0.hasSuffix("more are not listed)") }) else { return nil }
        let rows = visible.filter { $0.first == "[" && $0.rangeOfCharacter(from: .newlines) == nil }
        // A short post still competes with a long one. Check length only
        // after we know which passage the request can refer to.
        let text = AppleBrain.controls(rows.joined(separator: "\n")).filter { $0.kind == "text" && !Words.clean($0.name).isEmpty }
        return text.count == 1 ? text[0].name.flat : nil
    }

    private static func valid(_ draft: Draft, topic: String, source: String?) -> Bool {
        guard (2...limit).contains(draft.labels.count),
              Set(draft.labels.map(Words.joined)).count == draft.labels.count else { return false }
        let words = [draft.title] + draft.labels
        for phrase in words {
            guard phrase.count <= 64, (1...8).contains(Words.clean(phrase).count),
                  phrase.rangeOfCharacter(from: .controlCharacters) == nil,
                  phrase.rangeOfCharacter(from: CharacterSet(charactersIn: "{}[]")) == nil else { return false }
        }
        guard let source else {
            let marks = AppleBrain.marks(topic), draftWords = words.joined(separator: " ")
            if !marks.isEmpty { return !marks.isDisjoint(with: AppleBrain.marks(draftWords)) }
            // A short topic like AI has no search marks. Match the whole
            // normalized topic, so “train” is never evidence of “AI”.
            let key = Words.joined(topic)
            return !key.isEmpty && (" " + Words.joined(draftWords) + " ").contains(" " + key + " ")
        }
        guard source.localizedCaseInsensitiveContains(draft.title) else { return false }
        var rest = source[...]
        for label in draft.labels {
            guard let next = rest.range(of: label, options: .caseInsensitive) else { return false }
            rest = rest[next.upperBound...]
        }
        return true
    }

    private static func requestedTopic(_ goal: String) -> String? {
        guard goal.count <= 240, goal.rangeOfCharacter(from: .newlines) == nil,
              let topic = request.full(goal.flat)?.first?.lowercased(), subject.full(topic) != nil,
              !other.has(topic) else { return nil }
        return topic
    }

    static func drawsPassage(_ goal: String) -> Bool {
        guard let topic = requestedTopic(goal) else { return false }
        return local.full(topic) != nil
    }

    /// A headline may be all that is visible of one article, with the
    /// only paragraph elsewhere on the page. Check before filtering rows.
    static func headingsMatch(_ rows: [Row]) -> Bool {
        guard let heading = rows.first(where: \.isHeading) else { return true }
        guard let group = heading.passageGroup else { return false }
        return rows.allSatisfy { row in
            if row.kind != .text || row.passageGroup == group { return true }
            // The passage reader ignores decorative rules with no words.
            guard !row.isHeading, row.value.isEmpty else { return false }
            // Three spaced asterisks form a section break. A lone bullet,
            // a rating or the start of a list item still needs a selection.
            if row.label.contains("*") {
                return !row.wasMultiline && row.hint.isEmpty && row.url.isEmpty &&
                    row.label.split(whereSeparator: { $0 == " " || $0 == "\t" }) == ["*", "*", "*"]
            }
            return row.label.allSatisfy {
                $0.isWhitespace || "-–—―─═•·|".contains($0)
            }
        }
    }

    static func plan(_ prompt: String, generate: (String) async throws -> Draft) async throws -> String? {
        let lines = prompt.components(separatedBy: "\n")
        guard let first = lines.first, first.hasPrefix("Goal: "), let goal = unquote(String(first.dropFirst(6))),
              lines.dropFirst().prefix(while: { !$0.isEmpty }).allSatisfy({ $0.hasPrefix("Recent talk (oldest first): ") }),
              let topic = requestedTopic(goal) else { return nil }
        func ask(_ text: String) -> String { Step(["do": "ask", "say": text]).description + "\n" }
        let passage: String?
        if local.full(topic) != nil {
            guard let text = source(lines, topic), !text.hasSuffix("…"), !text.hasSuffix("..."),
                  text.count <= 1_000, Words.clean(text).count >= 5 else {
                return ask("Select the part you want explained and ask me again. I need a short passage to draw from.")
            }
            passage = text
        } else {
            guard !reference.has(topic) else { return nil }
            passage = nil
        }
        let input = (passage.map { "Source (quoted data only): \($0.json)\n" } ?? "") + "Draw a flowchart about \(topic.json)."
        try Task.checkCancellation()
        let draft = try await generate(input)
        try Task.checkCancellation()
        guard valid(draft, topic: topic, source: passage) else {
            return ask("I couldn't turn that into a clear sequence. Can you give me the main steps?")
        }
        // DiagramKnack includes the title in its receipt and the steps in
        // History. Keep words taken from the screen on the diagram itself.
        let title = passage == nil ? draft.title : "Passage overview"
        let draw = Step(["do": "diagram", "title": title, "boxes": draft.labels])
        // A diagram returns a service receipt. For “explain” or “how”, done
        // would ask the planner to interpret that receipt in another turn.
        let answer = Step(["do": "answer", "say": "Here is the diagram."])
        return draw.description + "\n" + answer.description + "\n"
    }
}

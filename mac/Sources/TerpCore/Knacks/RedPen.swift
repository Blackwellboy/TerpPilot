import Foundation

/// "Check this before I send it": what a program can prove to be wrong in the text the user is writing. Nothing is changed, nothing is sent, no model reads it,
/// and it never says that a letter is fine to send. Also how long that text is, and hearing it once more.
struct RedPenKnack: Knack {
    /// Tests have a day of their own.
    var today: @Sendable () -> RedPenDay = { RedPenDay.now() }

    let acts: Set<String> = ["redpen"]
    let guide = #"{"do":"redpen","act":"check"}    finds wrong weekdays, sums, names, missing attachments and what was left to fill in, in the text they are writing. It knows no spelling. "act":"length" tells how long that text is, "act":"read" reads it to them."#

    // MARK: the words

    private static let it = #"(?:(?:this|that|it|my|the)(?: (?:whole |new )?(?:e ?mail|mail|message|letter|text|reply|draft|post|note|comment))?|what i(?:'ve| have)? (?:wrote|written|typed))"#
    private static let out = "(?:before (?:i|it|we) (?:send|sends|post|submit|goes?|hit)(?: (?:it|this|that|out|off|send))*)", wrong = "(?:mistakes?|errors?)"
    // Spelling, typos and grammar are not in here: those are for a brain.
    private static let checks = Rule("(?:double )?(?:check|look over|go over|review|read over|look at) \(it)(?: over| through)? (?:for \(wrong) )?\(out)|(?:double )?check \(it) for \(wrong)|proof ?read \(it) \(out)|"
        + "(?:is|are|was) \(it) (?:ready|okay|ok|good|fine|alright) to (?:send|go out|post)(?: (?:it|this|like this|out))*|can i send \(it)(?: out)?(?: like (?:this|that)| as (?:it|this) is)+|"
        + "(?:is (?:there )?)?(?:anything|something) wrong with (?:my|this|the) (?:e ?mail|mail|message|letter|reply|draft)|did i (?:forget|miss) (?:the|my|an|any) (?:attachment|file)s?")
    private static let thing = "(?:e ?mail|mail|message|letter|text|reply|draft|post|note|comment|essay)"
    private static let length = Rule("how long is (?:this|that|my|the) \(thing)(?: so far)?|how many (?:words|characters) (?:is|are in|are there in|does) (?:this|that|my|the) \(thing)(?: have| so far)?|how (?:many words|much) (?:have i written|did i write|have i typed)(?: so far)?|how long is what i(?:'ve| have)? (?:wrote|written|typed)(?: so far)?")
    private static let reads = Rule("read (?:it|this|that|(?:my|the) \(thing)|what i(?:'ve| have)? (?:wrote|written|typed)) back(?: to me)?|read back (?:my|the) \(thing)(?: to me)?|read(?: me)?(?: back)? what i(?:'ve| have)? (?:wrote|written|typed)(?: so far| to me)?")

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count < 90, ["check", "read", "send", "how ", "wrong", "look", "go over", "review", "did i", "is ", "are "].contains(where: said.contains) else { return nil }
        let act = Self.checks.full(said) != nil ? "check" : Self.length.full(said) != nil ? "length" : Self.reads.full(said) != nil ? "read" : nil
        return act.map { ["do": "redpen", "act": $0] }
    }
    func quiet(_ step: Step) -> Bool { step.string("act") != "length" }
    func told(_ step: Step) -> String { ["length": "Counted the words", "read": "Read it back"][step.string("act") ?? ""] ?? "Looked for mistakes" }

    // MARK: the window

    private static let toBox = Rule(#"(?:to|an|a|para|destinat\w+|empfanger|recipients?)\b(?: recipients?| field)?\W*"#), ccBox = Rule(#"b?(?:cc|kopie|copie|copia)\b(?: recipients?| field)?\W*"#)
    private static let from = Rule(#"(?:from|von|de|da)\W*"#), subjectBox = Rule(#"(?:add a )?(?:subject|betreff|objet|asunto|assunto|oggetto)\b.{0,20}"#)
    private static let noLetter = Rule(#"\b(?:search|suche|recherche|buscar|pesquisar|cerca|url|address and search|address bar|smart search)"#)
    private static let file = Rule(#"[\w)\]-]\.(?:pdf|docx?|xlsx?|pptx?|odt|ods|odp|rtf|txt|csv|md|png|jpe?g|gif|heic|webp|svg|zip|7z|rar|dmg|mp[34]|mov|wav|m4a|ics|eml|msg|psd|ai|fig|dwg|epub|pages|numbers|key|html?|json|xml)\b|"#
        + #"\b\d+(?:[.,]\d+)? ?(?:KB?|MB|bytes)\b|(?:remove|delete) (?:the )?(?:attachment|file)|^attachments?: ?\S|\banh[aä]nge? (?:entfernen|löschen)|(?:quitar|eliminar) (?:el )?(?:archivo|adjunto)|supprimer la pi[eè]ce|rimuovi allegato|remover anexo|"#
        + #"//(?:docs|drive)\.google\.com|sharepoint\.com/|//(?:1drv\.ms|onedrive\.)|icloud\.com/|dropbox\.com/|wetransfer\.com|//we\.tl/"#, .caseInsensitive)

    private static func name(_ r: Row) -> String { RedPenLetter.level((r.label.isEmpty ? r.hint : r.label).flat) }
    private static func isHead(_ r: Row) -> Bool { let n = name(r); return toBox.full(n) != nil || ccBox.full(n) != nil || subjectBox.full(n) != nil }

    /// The box the user writes in: the one with the cursor, or the only long one. In Mail the text is a page, whose lines stand there one by one.
    static func box(_ s: Screen) -> (row: Row?, text: String)? {
        func fits(_ r: Row) -> Bool { r.kind.holdsText && r.label != "password field" && !isHead(r) && !noLetter.has(name(r)) && !Gate.isShell(s, r) }
        let at = s.focused()
        if let at, fits(at) { let t = s.whole(at); if t.contains(where: { $0.isLetter || $0.isNumber }) { return (at, t) } }
        let long = s.rows.filter { $0.kind == .area && fits($0) && $0.id != at?.id }.map { (row: $0, text: s.whole($0)) }.filter { $0.text.count >= 20 }.sorted { $0.text.count > $1.text.count }
        if let best = long.first, long.count == 1 || best.text.count > 3 * long[1].text.count { return (best.row, best.text) }
        if s.bundle == "com.apple.mail", let head = s.rows.lastIndex(where: { $0.kind == .field && subjectBox.full(name($0)) != nil }) {
            let lines = s.rows[(head + 1)...].filter { $0.web && $0.kind == .text }.map(\.label)
            if !lines.isEmpty { return (nil, lines.joined(separator: "\n")) }
        }
        return nil
    }

    static func letter(_ s: Screen, _ row: Row?, _ text: String) -> RedPenLetter {
        let rows = s.rows, own = row.flatMap { r in rows.firstIndex { $0.id == r.id } }, end = own ?? rows.count
        // What belongs to this letter stands before it. Several letters may be open.
        func near(_ rule: Rule) -> Int? { rows[..<end].lastIndex { $0.kind.holdsText && rule.full(name($0)) != nil } }
        let subject = near(subjectBox), to = near(toBox), cc = near(ccBox)
        func people(_ i: Int?) -> [String] {
            guard let i else { return [] }
            let written = rows[i].value.isEmpty ? [] : [rows[i].value]
            var signs: [String] = []
            for r in rows[max(0, i - 30)..<i].reversed() {              // they stand in the box as text, or right before it as little signs
                let n = name(r)
                if toBox.full(n) != nil || ccBox.full(n) != nil { return signs.reversed() + written }
                if r.kind.holdsText || from.full(n) != nil { break }
                if r.kind != .button, r.kind != .popup, r.kind != .image, !r.label.isEmpty { signs.append(r.label) }
            }
            return written                                             // no "To" before them, so those may be anybody
        }
        let frame = row?.frame ?? .zero
        let files = s.partial || text.contains("\u{fffc}") || rows.contains { r in
            if r.id == row?.id || r.kind.holdsText { return false }
            let inside = r.frame.width > 0 && frame.contains(CGPoint(x: r.frame.midX, y: r.frame.midY))
            if r.kind == .image, inside || row == nil && r.web { return true }
            return file.has(r.label + " " + r.value + " " + r.url) && (!inside || r.kind != .text)
        }
        return RedPenLetter(text, to: people(to), cc: people(cc), subject: subject.map { rows[$0].value }, files: files, mail: to != nil || subject != nil, whole: row != nil)
    }

    // MARK: what is said

    /// One or two sentences.
    static func sentences(_ found: [RedPenSlip]) -> String {
        guard let first = found.first else { return "" }
        let rest = found.dropFirst().prefix(3).map { String($0.say.dropLast()) }, more = found.count - 4
        guard !rest.isEmpty else { return first.say }
        if rest.count == 1 { return first.say + " " + found[1].say }
        return first.say + " Also: " + rest.map { $0.hasPrefix("“") ? $0 : $0.prefix(1).lowercased() + $0.dropFirst() }.joined(separator: "; ") + (more > 0 ? "; and \(more) more" : "") + "."
    }

    static func words(_ t: String) -> Int { t.split(whereSeparator: \.isWhitespace).filter { $0.contains { $0.isLetter || $0.isNumber } }.count }
    static func length(_ t: String) -> String {
        let n = words(t), s = Int((Double(n) / 230 * 60).rounded())
        let time = s < 45 ? "less than a minute" : s < 90 ? "about a minute" : "about \(Int((Double(s) / 60).rounded())) minutes"
        return "That is \(n) word\(n == 1 ? "" : "s") and \(t.trimmingCharacters(in: .whitespacesAndNewlines).count) characters, \(time) to read."
    }
    /// The beginning of a long one, up to the end of a sentence.
    static func reading(_ t: String, _ most: Int = 1500) -> String {
        let all = t.replacingOccurrences(of: "\u{fffc}", with: " ").components(separatedBy: .newlines).map(\.flat).filter { !$0.isEmpty }.joined(separator: "\n")
        guard all.count > most else { return all }
        let head = String(all.prefix(most)), end = head.lastIndex { ".!?\n".contains($0) } ?? head.lastIndex(of: " ") ?? head.endIndex
        let part = String(head[..<end]) + (end < head.endIndex && head[end] != "\n" && head[end] != " " ? String(head[end]) : "")
        return part + "\nThat was the beginning, \(words(part)) of \(words(all)) words."
    }

    private static let most = 30_000
    func serve(_ step: Step, _ m: Moment) throws -> String {
        let act = step.string("act") ?? "check"
        guard ["check", "length", "read"].contains(act) else { throw Trouble("“\(act.cut(30))” is nothing I can do with a text") }
        guard let s = m.screen else { throw Trouble("no window is open in front") }
        if s.isClosed || [s.app, s.host].contains(where: { !$0.isEmpty && m.isPrivate($0) }) { throw Trouble("you want me to stay out of \(s.app)") }
        try s.read(); try m.check()
        guard let (row, text) = Self.box(s) else {
            if act != "check" { throw Pass() }                       // it may be about a page or a mail that came in
            return "Click into the text you are writing first, then ask me again."
        }
        try m.check()
        if act == "length" { return (row == nil ? "I can only count what shows here. " : "") + Self.length(text) }
        if act == "read" { return Self.reading(text) }
        let long = text.count > Self.most
        var letter = Self.letter(s, row, long ? String(text.prefix(Self.most)) : text)
        if long { letter = RedPenLetter(letter.text, to: letter.to, cc: letter.cc, subject: letter.subject, files: letter.files, mail: letter.mail, whole: false) }
        let found = RedPen.checks(letter, today())
        try m.check()
        if !found.isEmpty { return Self.sentences(found) }
        return "I found no wrong dates, sums or names, and nothing left to fill in\(long ? " in the first part" : row == nil ? " in what shows here" : ""). I did not check the spelling."
    }
}

import Foundation
import Testing
@testable import TerpCore

private func audited(_ text: String, by n: Int = 6) -> [String] {
    final class Got: @unchecked Sendable { var all: [String] = [] }
    let g = Got(), s = Steps { g.all.append($0.act.hasPrefix("unreadable") ? "bad" : $0.description) }
    var rest = Substring(text)
    while !rest.isEmpty { s.add(String(rest.prefix(n))); rest = rest.dropFirst(n) }
    s.end()
    return g.all
}

@Suite struct BrainAudit {
    // MARK: what a model is told

    /// It is read by a model for every new conversation, so it must not grow without anybody seeing it.
    @Test func thePlannerIsNotTooLong() {
        #expect(Prompts.planner.count < 21_000, "\(Prompts.planner.count)"); #expect(Knacks.guide.count < 10_500, "\(Knacks.guide.count)")
        #expect(Prompts.planner.hasPrefix("You are the planner")); #expect(Prompts.planner.hasSuffix(Knacks.guide))
    }
    /// Whoever keeps what it has read finds it again only if not a letter is different.
    @Test func theGuideIsAlwaysTheSame() {
        #expect(Knacks.guide.hasSuffix(Knacks.all.map(\.guide).filter { !$0.isEmpty }.joined(separator: "\n")))
        // Pin the examples, including repeated dates. Searching for today's
        // date fails on the example day and misses other moving dates.
        let dates = Rule(#"\d{4}-\d{1,2}-\d{1,2}(?:[T ]\d{1,2}:\d{2}(?::\d{2})?)?"#)
        let examples = dates.all(Knacks.guide).compactMap { $0[0] }
        #expect(examples == ["2026-03-05", "2026-03-05", "2026-12-31", "2027-01-01 17:00", "2026-03-05T15:00"])
    }
    @Test func theSmallModelIsToldLittle() {
        #expect(Prompts.small.count < 2_600 && Prompts.smallAnswer.count < 900 && Prompts.thinker.count < 900)
        for p in [Prompts.small, Prompts.smallAnswer, Prompts.thinker] { #expect(!p.contains("More steps") && !p.contains(#""do""#)) }
    }
    @Test func clockTimesAreAlarms() {
        let timer = Prompts.planner.split(separator: "\n").first { $0.hasPrefix(#"{"do":"timer""#) } ?? ""
        #expect(timer.contains("For a clock time use alarm")); #expect(!Prompts.planner.contains("Work out the minutes")); #expect(Knacks.guide.contains(#"{"do":"alarm","at":"#))
    }
    /// Each example in a guide is a step that can be read, and its "do" belongs to that knack.
    @Test func examplesCanBeRead() {
        for k in Knacks.all where !k.guide.isEmpty {
            for line in k.guide.split(separator: "\n") {
                #expect(line.hasPrefix(#"{"do":""#), "\(line.prefix(60))")
                var got: [Step] = []; let s = Steps { got.append($0) }; s.add(String(line)); s.end()
                #expect(!got.isEmpty && got.allSatisfy { k.acts.contains($0.act) }, "\(line.prefix(60)) \(got.map(\.act))")
            }
        }
    }

    // MARK: what a model writes

    @Test(arguments: [#"{"name":"click","arguments":{"id":5}}"#, "<tool_call>\n{\"name\": \"click\", \"arguments\": {\"id\": 5}}\n</tool_call>", #"{"name":"click","parameters":{"id":5}}"#, #"{"name":"click","arguments":"{\"id\":5}"}"#])
    func asAToolCall(_ t: String) { #expect(audited(t) == [#"{"do":"click","id":5}"#]) }
    /// A name alone is no step, and one that was cut off is none either.
    @Test(arguments: [#"{"name":"click"}"#, #"{"name":"click","arguments":5}"#, #"{"name":"click","arguments":{"id":5"#, #"{"name":"click","arguments":"id 5"}"#]) func noToolCall(_ t: String) { #expect(audited(t) == ["bad"]) }
    @Test func aStepKeepsItsOwnName() { #expect(audited(#"{"do":"routine","name":"a","arguments":{"do":"run"}}"#).first?.contains(#""do":"routine""#) == true) }

    // MARK: what a server sends

    @Test func errorsOfAnyShape() {
        #expect(WebBrain.read(#"data: {"error":"model runner has stopped"}"#, .openai) == .failed("model runner has stopped"))
        #expect(WebBrain.read(#"{"error":{"message":"no room"}}"#, .openai) == .failed("no room")); #expect(WebBrain.read(#"error: {"message":"x"}"#, .openai) == .nothing)
        #expect(WebBrain.read(#"data: {"error":null,"choices":[{"delta":{"content":"a"}}]}"#, .openai) == .text("a"))
        for l in ["", ": keep-alive", "event: ping", "data:", "data: {\"cho", "data: [DONE]", #"data: {"choices":[],"usage":{"prompt_tokens":9}}"#] { #expect(WebBrain.read(l, .openai) == .nothing, "\(l)") }
    }
    @Test func aServerThatDoesNotStream() { #expect(WebBrain.read(#"{"choices":[{"message":{"content":"all of it"},"finish_reason":"stop"}]}"#, .openai) == .text("all of it")) }
    @Test func thoughtsBesideTheWords() {
        let o = WebBrain.object(#"data: {"choices":[{"delta":{"reasoning_content":"hm","content":null},"finish_reason":"length"}],"usage":{"prompt_tokens":2048}}"#) ?? [:], b = WebBrain.beside(o)
        #expect(b.thought == "hm" && b.read == 2048 && b.end == "length" && WebBrain.read(o, .openai) == .nothing)
        let none = WebBrain.beside(WebBrain.object(#"data: {"choices":[{"delta":{"content":"a"},"finish_reason":null}],"usage":null}"#) ?? [:]); #expect(none.thought == "" && none.read == nil && none.end == nil)
    }
    @Test func onlyAPartWasRead() {
        #expect(WebBrain.dropped(2048, of: 24_000)); #expect(!WebBrain.dropped(5500, of: 24_000)); #expect(!WebBrain.dropped(0, of: 24_000)); #expect(!WebBrain.dropped(nil, of: 24_000))
    }
    @Test func goingInCircles() {
        #expect(WebBrain.circles("Sure. " + String(repeating: #"{"do":"look"}"# + "\n", count: 30))); #expect(WebBrain.circles(String(repeating: "I should click. ", count: 20)))
        #expect(!WebBrain.circles(String(repeating: "I should click. ", count: 5))); #expect(!WebBrain.circles(String(repeating: "-", count: 600))); #expect(!WebBrain.circles(String(repeating: "=-+ ", count: 200)))
        #expect(!WebBrain.circles((1...80).map { "{\"do\":\"click\",\"id\":\($0)}" }.joined(separator: "\n"))); #expect(!WebBrain.circles(""))
        let done = #"{"do":"click","id":1}"# + "\n" + #"{"do":"done","say":"ok"}"#
        #expect(WebBrain.upToEnding(done + "\n" + done) == done); #expect(WebBrain.upToEnding(#"{"do":"click","id":1}"#) == nil)
    }
    @Test func askedOnceMore() {
        #expect(WebBrain.again(529, nil, near: false) == 1 && WebBrain.again(429, "3", near: false) == 3 && WebBrain.again(500, nil, near: false) == 1)
        #expect(WebBrain.again(429, "60", near: false) == nil && WebBrain.again(500, nil, near: true) == nil && WebBrain.again(400, nil, near: false) == nil && WebBrain.again(401, nil, near: false) == nil && WebBrain.again(200, nil, near: false) == nil)
    }
    @Test func theRulesAreKept() throws {
        let b = WebBrain(maker: .anthropic, address: "https://api.example.com", key: "k", model: "m", rules: "RULES")
        let r = try b.request("q", nil).httpBody ?? Data(), o = try JSONSerialization.jsonObject(with: r) as? [String: Any], s = (o?["system"] as? [[String: Any]])?.first
        #expect(s?["text"] as? String == "RULES" && (s?["cache_control"] as? [String: String]) == ["type": "ephemeral", "ttl": "1h"] && (o?["cache_control"] as? [String: String]) == ["type": "ephemeral"])
        #expect(try b.request("q", nil).httpBody == r)
        let near = WebBrain(maker: .openai, address: "http://127.0.0.1:1/v1", key: "", model: "m", rules: "RULES", steps: true)
        func body(_ most: Int?) throws -> [String: Any] { try JSONSerialization.jsonObject(with: near.request("q", nil, most: most).httpBody ?? Data()) as? [String: Any] ?? [:] }
        #expect(try body(nil)["stream_options"] != nil); #expect(try body(1)["stream_options"] == nil)          // not allowed without a stream
        #expect(try (body(nil)["messages"] as? [[String: Any]])?.first?["content"] as? String == "RULES")
    }

    // MARK: Claude Code

    @Test func claudeIsDoneBeforeItSaysSo() {
        func run(_ all: [String]) -> [String?] { var e = ClaudeBrain.Ending(); return all.map { l in e.add((try? JSONSerialization.jsonObject(with: Data(l.utf8))) as? [String: Any] ?? [:]) } }
        let start = #"{"type":"message_start"}"#, stop = #"{"type":"message_stop"}"#
        func words(_ t: String) -> String { #"{"type":"content_block_delta","delta":{"type":"text_delta","text":"\#(t)"}}"# }
        func why(_ t: String) -> String { #"{"type":"message_delta","delta":{"stop_reason":"\#(t)"}}"# }
        #expect(run([start, words("a"), words("b"), why("end_turn"), stop]).last == "ab")
        #expect(run([start, words("Let me look."), why("tool_use"), stop, start, words("It rains."), why("end_turn"), stop]).compactMap { $0 } == ["It rains."])
        for w in ["max_tokens", "refusal", "tool_use"] { #expect(run([start, words("a"), why(w), stop]).allSatisfy { $0 == nil }) }
        #expect(run([start, why("end_turn"), stop]).allSatisfy { $0 == nil })
    }
}

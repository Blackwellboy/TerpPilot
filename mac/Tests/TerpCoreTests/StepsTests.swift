import Foundation
import Network
import Testing
@testable import TerpCore

private func steps(_ text: String, by n: Int = 7) -> [String] {
    final class Got: @unchecked Sendable { var all: [String] = [] }
    let g = Got(), s = Steps { g.all.append($0.act.hasPrefix("unreadable") ? "bad" : $0.description) }
    var rest = Substring(text)
    while !rest.isEmpty { s.add(String(rest.prefix(n))); rest = rest.dropFirst(n) }
    s.end()
    return g.all
}
private let one = #"{"do":"click","id":1}"#, two = #"{"do":"click","id":2}"#

@Suite struct TheSteps {
    static let shapes: [String] = [
        "\(one)\n\(two)", "\(one)\(two)", "Sure! \(one) and then \(two)", "```json\n\(one)\n\(two)\n```", "[\(one), \(two)]", "[\n  \(one),\n  \(two)\n]", "{\"steps\":[\(one),\(two)]}",
        "{\n  \"do\": \"click\",\n  \"id\": 1\n}\n{\n  \"do\": \"click\"\n  ,\"id\": 2\n}", "- \(one)\r\n- \(two)\r\n", "{'do':'click','id':1}\n{do:\"click\",id:2,}", "{\"do\":\"click\",\"id\":1\n\(two)", "\(one)}\n\(two)]",
        "Use {curly} ones. \(one)\n\(two)",
    ]
    @Test(arguments: shapes) func anyShape(_ t: String) { for n in [1, 5, 1000] { #expect(steps(t, by: n) == [one, two], "\(n)") } }

    /// Whatever cannot be read ends it. What comes after must not run on something else.
    @Test(arguments: [#"{"do":"click" "id":1}"#, #"{do click 1}"#, #"{"thought":"first the row"}"#, #"{"do":"set","id":1,"value":"hel}"#, "{}", #"{"do":"click","id":}"#]) func unreadable(_ t: String) { for n in [1, 1000] { #expect(steps(t + "\n" + two + "\n" + one, by: n).first == "bad"); #expect(steps(t + "\n" + two, by: n).count == 1) } }

    /// The answer was cut off. "Delete 1" may have been "Delete 12".
    @Test(arguments: [#"{"do":"click","id":1"#, #"{"do":"set","id":1,"value":"Dear"#, #"{"do":"set","id":1,"value":"Dear""#, #"{"do":"menu","path":["File""#, #"{"do":"drag","path":[[1,2],[3,4]"#, #"{"do":"drag","from":[1,2]"#, #"{"do":"cl"#]) func cutOff(_ t: String) { #expect(steps(t) == ["bad"]) }
    @Test func cutOffButHarmless() { #expect(steps(#"{"do":"done","say":"Sent""#) == [#"{"do":"done","say":"Sent"}"#]) }

    @Test(arguments: [#"{"do":"done","expect":["shows":"x"]}"#, #"{"do":"done","expect":[{"shows":"x"]}"#, #"{"do":"done","expect":[{"shows":"x"}}]}"#, #"{"do":"done","expect":[{"shows":"x"}]"#]) func slips(_ t: String) { #expect(steps(t) == [#"{"do":"done","expect":[{"shows":"x"}]}"#]) }
    @Test func twoChecks() { #expect(steps(#"{"do":"done","expect":["shows":"x","shows":"y"]}"#) == [#"{"do":"done","expect":[{"shows":"x"},{"shows":"y"}]}"#]) }
    @Test func bracketsInWords() { let t = #"{"do":"set","id":1,"value":"a } \" ] {\"do\":\"click\",\"id\":9}"}"#; #expect(steps(t, by: 1).count == 1); #expect(steps(t, by: 1)[0].contains("set")) }
    @Test func linesInWords() { #expect(steps("{\"do\":\"type\",\"text\":\"a\nb\"}") == [#"{"do":"type","text":"a\nb"}"#]) }
    /// A step runs as soon as it is whole, not when its line is.
    @Test func atOnce() { final class N: @unchecked Sendable { var n = 0 }; let c = N(), s = Steps { _ in c.n += 1 }; s.add(one); #expect(c.n == 1) }

    /// Wherever an answer breaks off, nothing runs that was not in the whole of it.
    @Test func cutAnywhere() {
        let all = [#"{"do":"click","id":12}"#, #"{"do":"set","id":3,"value":"Dear Ada, \"hi\" {x} [1]"}"#, #"{"do":"menu","path":["File","Save As…"]}"#, #"{"do":"drag","from":[1,2],"to":[33,44]}"#, #"{"do":"key","keys":"cmd+s"}"#]
        for text in [all.joined(separator: "\n"), "Sure: " + all.joined(separator: " "), "[" + all.joined(separator: ",\n") + "]", all.joined(separator: "\n").replacingOccurrences(of: ",\"", with: ",\n  \"")] {
            let whole = steps(text, by: 1000); #expect(whole.count == 5)
            for n in 0...text.count {
                let got = steps(String(text.prefix(n)), by: 1000), good = got.last == "bad" ? got.dropLast() : got[...]
                #expect(Array(good) == Array(whole.prefix(good.count)), "\(n)")
            }
        }
    }

    @Test func theRightRow() async {
        let l = "Sure! " + one + "\n" + two + "\n" + #"{"do":"done","say":"Gone","expect":[{"changed":0}]}"#
        let s = Fake([Row(id: 1, kind: .row, label: "Old"), Row(id: 2, kind: .button, label: "Archive"), Row(id: 3, kind: .row, label: "New")]), (p, _) = pilot(Desk(s), [l])
        _ = await p.run("archive the old one over there"); #expect(s.did.first == "press Old")
    }
    @Test func aSingleCheck() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), [#"{"do":"set","id":1,"value":"hi"}{"do":"done","say":"ok","expect":{"id":1,"value":"hi"}}"#])
        #expect(await p.run("write hi in the message box")?.status == .done); #expect(b.asked.count == 1)
    }
}

@Suite struct BothParts {
    private let typed = #"{"do":"set","id":1,"value":"hello"}"#, done = #"{"do":"done","say":"Typed and saved.","expect":[{"id":1,"value":"hello"}]}"#
    @Test func theOtherHalfIsDone() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), [typed + "\n" + done, #"{"do":"click","id":3}"# + "\n" + #"{"do":"done","say":"Saved.","expect":[{"gone":"Save draft"}]}"#])
        s.onPress = { s, r in s.rows.removeAll { $0.id == r.id } }
        let o = await p.run("could you write hello in there and save it for me")
        #expect(s.did == ["set Message=hello", "press Save draft"]); #expect(o?.status == .done); #expect(b.asked.last!.contains("more than one part"))
    }
    @Test func itIsAskedOnlyOnce() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), [typed + "\n" + done, done])
        #expect(await p.run("could you write hello in there and save it for me")?.status == .done); #expect(b.asked.count == 2)
    }
    @Test func openingIsNotAllOfIt() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), [#"{"do":"open","app":"Notes","say":"Notes is open."}"#, typed + "\n" + done])
        #expect(await p.run("could you get notes up for me and jot hello in it")?.say == "Typed and saved."); #expect(s.did == ["set Message=hello"]); #expect(b.asked.count == 2)
    }
    @Test func openingCanBeAllOfIt() async { let s = Fake(form), (p, b) = pilot(Desk(s), [#"{"do":"open","app":"Notes","say":"Notes is open."}"#]); #expect(await p.run("could you get notes up for me")?.status == .done); #expect(b.asked.count == 1) }
    @Test(arguments: ["open Paint and draw me a mouse", "open notepad, then type hello", "start Spotify and then play some jazz", "no wait, type meeting at noon and save it"]) func more(_ t: String) { #expect(Reflexes.goesOn(t)) }
    @Test(arguments: ["open Paint", "open the drag and drop folder", "open Paint and Notepad", "No, just open the zed folder", "okay, please open Paint", "and then save it", "start Command and Conquer"]) func noMore(_ t: String) { #expect(!Reflexes.goesOn(t)) }

    @Test func aNoTellsWhatWasDone() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), [#"{"do":"set","id":1,"value":"Hi Ada"}{"do":"click","id":2}"#]); p.approve = { _ in false }
        let o = await p.run("tell Ada hi and post it"); #expect(o?.status == .declined); #expect(o?.say.contains("filled in Message: “Hi Ada”") == true); #expect(o?.undo == true)
        let (q, _) = pilot(Desk(Fake(form)), [#"{"do":"click","id":2}"#]); q.approve = { _ in false }
        #expect(await q.run("could you post that thing for me")?.say.contains("Before that") == false)
    }
}

@Suite struct TheClock {
    @Test(arguments: [("Set a timer for 8 seconds for the pasta.", 8, "pasta"), ("Set a ten minute timer.", 600, ""), ("set a 10-minute timer for the chicken", 600, "chicken"), ("start a pasta timer for ten minutes", 600, "pasta"), ("timer for half an hour", 1800, ""),
                      ("set a timer for an hour and a half", 5400, ""), ("set a timer for 1 minute and 30 seconds", 90, ""), ("remind me in ten minutes to call mom", 600, "to call mom"), ("remind me to check the oven in 5 minutes", 300, "to check the oven"),
                      ("Can you set a timer for a minute?", 60, ""), ("5 minute timer", 300, ""), ("set a timer for two and a half hours", 9000, ""), ("remind me in an hour about the laundry", 3600, "laundry"), ("set a timer 5 minutes", 300, "")])
    func understood(_ t: String, _ s: Int, _ what: String) { #expect(reflex(t) == .step(["do": "timer", "seconds": String(s), "for": what])); #expect(Reflexes.parts(t).count == 1) }
    @Test(arguments: ["set a timer", "set a timer for eight", "remind me to send the video in the morning", "set two timers for five minutes", "cancel the timer", "remind me in ten minutes to check the page and tell me what it says",
                      "set a timer for ten minutes for the pasta and five minutes for the eggs", "how long is left on the timer", "set a timer for 1.5 hours", "set a timer for ten minutes and open YouTube", "remind me in 3 days to call mom", "set a timer for zero minutes"])
    func forTheBrain(_ t: String) { if case .step(let s)? = reflex(t) { #expect(s["do"] != "timer") } }
    @Test func theWholeReminder() { #expect(Reflexes.parts("remind me in ten minutes to check the page and tell me what it says").count == 1); #expect(Reflexes.parts("set a timer for ten minutes and open YouTube").count == 2) }
    @Test func itSaysSo() async {
        let v = MacServices(store: temporary(), practice: true), (p, b) = pilot(Desk(Fake(form)), [], v)
        let o = await p.run("set a timer for 90 seconds for the eggs"); #expect(o?.say == "Okay, 1 minute 30 seconds for eggs"); #expect(o?.aloud == true); #expect(b.asked.isEmpty)
        #expect(await p.run("remind me in an hour to call mom")?.say == "Okay, I'll remind you in 1 hour to call mom")
        #expect(abs(v.alarms.first { $0.what == "eggs" }!.at.timeIntervalSinceNow - 90) < 3)
        _ = try? v.serve(Step(["do": "timer", "cancel": "call mom"]), nil); #expect(v.alarms.map(\.what) == ["eggs"])
    }
}

@Suite struct MoreThanOneThing {
    @Test(arguments: [("Open Hacker News and tell me the top story.", 2), ("Open Discord. Click general.", 2), ("Refresh the page and then read me the headline", 2), ("search for salt and pepper", 1), ("Write a note that says see you on Friday, but leave it unsent.", 1),
                      ("My sister moves on Monday. Write her a card.", 1), ("Two things. One, go mute the radio. And then open my notes.", 2), ("Write Ada that the door is stuck. Open the window instead.", 1), ("search for dr. who", 1)]) func parts(_ t: String, _ n: Int) { #expect(Reflexes.parts(t).count == n) }
    @Test func counted() { #expect(Reflexes.plain("Two things. One, mute the music") == "mute the music"); #expect(Reflexes.plain("open two things") == "open two things") }

    private let page = [Row(id: 1, kind: .field, label: "Search"), Row(id: 2, kind: .button, label: "File"), Row(id: 3, kind: .link, label: "Home")]
    @Test func theSearchBox() {
        guard case .search(let r, let w, _)? = reflex("Search in the search box for salt and pepper.", Fake(page)) else { Issue.record("no search"); return }
        #expect(r?.id == 1 && w == "salt and pepper")
        #expect(reflex("search in the search box for salt", Fake(form)) == nil)          // there is none
    }
    @Test(arguments: ["search in the search box for some...", "search for some…", "search for the"]) func stillToCome(_ t: String) { #expect(reflex(t, Fake(page)) == nil) }
    @Test(arguments: ["open that file", "open the file", "show me the file"]) func theirFile(_ t: String) { #expect(reflex(t, Fake(page)) == nil) }
    @Test func theMenu() { #expect(reflex("click file", Fake(page)) == .click(page[1])) }

    @Test func theRightFolder() {
        let d = { Date(timeIntervalSince1970: $0) }
        let (all, n) = MacServices.ranked([("/a/harbor_old", d(9)), ("/a/Harbor", d(1)), ("/a/my harbor", d(5))], ["harbor"]); #expect(all == ["/a/Harbor", "/a/harbor_old", "/a/my harbor"] && n == 1)
        #expect(MacServices.ranked([("/a/budget 2.pdf", d(9)), ("/a/budget.pdf", d(1))], ["budget"]).0.first == "/a/budget.pdf")
        #expect(MacServices.isFolder("/Applications") && !MacServices.isFolder("/System/Applications/Calculator.app") && !MacServices.isFolder("/etc/hosts"))
    }
}

/// A brain on the user's own machine.
final class Close: Brain, @unchecked Sendable {
    let b: Script; var name = "close", room = 48_000, sees = false, near = true, read: [String] = [], began: [String] = []
    var opening: String? { read.last }
    func start(_ w: String) { began.append(w) }
    init(_ l: [String]) { b = Script(l) }
    func ask(_ t: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String { try await b.ask(t, picture: picture, onText: onText) }
    func ahead(_ t: String) { read.append(t) }
    func stop() {}
    func fresh() {}
}
@Suite struct NearBy {
    @Test func theWindowComesFirst() async {
        let b = Close([#"{"do":"fail","say":"no"}"#]), s = Fake(form), p = Pilot(desktop: Desk(s), services: nil, planner: { b }, thinker: { _ in b })
        p.readAhead(b); _ = await p.run("do something odd with the message box")
        #expect(b.read.count == 1 && b.began == b.read); #expect(!b.b.asked[0].contains("Save draft")); #expect(b.b.asked[0].hasSuffix(#"Goal: "do something odd with the message box""#))
        s.rows.append(Row(id: 9, kind: .button, label: "Publish")); b.b.lines = [#"{"do":"fail","say":"no"}"#]          // too small a window to tell only the difference
        _ = await p.run("do something odd with the message box"); #expect(b.began.last!.contains("Publish"))
        let (_, far) = pilot(Desk(s), []); p.readAhead(far)
    }
    @Test func onlyWhatChanged() {
        let old = "Window: \"a\"\nControls:\n" + (1...60).map { "[\($0)] button \"Number \($0) of them\"" }.joined(separator: "\n")
        var l = old.components(separatedBy: "\n"); l[11] = "[10] button \"Other\""; l.remove(at: 31); l.insert("[99] text \"Saved\"", at: 40)
        let c = Pilot.changes(old, l.joined(separator: "\n"))!
        #expect(c.contains("any more: [30]\n")); #expect(c.contains("(after [9])\n[10] button \"Other\"")); #expect(c.contains("\n[99] text \"Saved\"")); #expect(c.count < 250)
        #expect(Pilot.changes(old, old) == "(exactly as before)"); #expect(Pilot.changes(old, "Window: \"b\"") == nil)
        l.swapAt(3, 5); #expect(Pilot.changes(old, l.joined(separator: "\n")) == nil)
    }
    @Test func whoIsNear() {
        for a in ["http://localhost:1/v1", "http://127.0.0.1:1/v1", "http://bigbox:8/v1", "http://bigbox.local/v1", "http://192.168.1.5/v1", "http://100.80.1.2/v1", "http://[::1]:1/v1"] { #expect(WebBrain.isHome(a), "\(a)") }
        for a in ["https://api.example.com/v1", "http://8.8.8.8/v1", "http://172.40.1.1/v1", "https://10.example.com/v1", ""] { #expect(!WebBrain.isHome(a), "\(a)") }
        #expect(!WebBrain(maker: .openai, address: "http://localhost:1/v1", key: "k", model: "m", rules: "").near)
    }
}

/// A server that answers what the test tells it to.
private final class Mock: @unchecked Sendable {
    private let l = try! NWListener(using: .tcp, on: .any), lock = NSLock()
    private var got: [[String: Any]] = []
    private var headers: [String] = []
    var asked: [[String: Any]] { lock.withLock { got } }
    var requests: [String] { lock.withLock { headers } }
    let answer: ([String: Any]) -> (Int, [String], Double)          // the code, the pieces, and the pause between them
    private let rawStream: Bool
    init(rawStream: Bool = false, _ a: @escaping ([String: Any]) -> (Int, [String], Double)) { self.rawStream = rawStream; answer = a }
    func start() async -> String {
        l.newConnectionHandler = { [self] c in c.start(queue: .global()); read(c, Data()) }
        await withCheckedContinuation { k in l.stateUpdateHandler = { if case .ready = $0 { k.resume() } }; l.start(queue: .global()) }
        return "http://127.0.0.1:\(l.port!.rawValue)/v1"
    }
    private func read(_ c: NWConnection, _ had: Data) {
        c.receive(minimumIncompleteLength: 1, maximumLength: 1 << 20) { [self] d, _, end, e in
            let all = had + (d ?? Data())
            if let r = all.range(of: Data("\r\n\r\n".utf8)) {
                let head = String(decoding: all[..<r.lowerBound], as: UTF8.self), n = Rule(#"content-length: (\d+)"#, .caseInsensitive).find(head)?[1].flatMap(Int.init) ?? 0
                if all.count - r.upperBound >= n, let o = try? JSONSerialization.jsonObject(with: all[r.upperBound...]) as? [String: Any] { lock.withLock { got.append(o); headers.append(head) }; return reply(c, o) }
            }
            if !end, e == nil { read(c, all) }
        }
    }
    private func reply(_ c: NWConnection, _ o: [String: Any]) {
        let (code, pieces, pause) = answer(o)
        func send(_ s: String) { c.send(content: Data(s.utf8), completion: .contentProcessed { _ in }) }
        send("HTTP/1.1 \(code) X\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n")
        if code != 200 || rawStream { if !pieces.isEmpty { send(pieces.joined()) } }
        else if o["stream"] as? Bool == true { for p in pieces { send("data: {\"choices\":[{\"delta\":{\"content\":\(p.json)}}]}\n\n"); Thread.sleep(forTimeInterval: pause) } }
        else { send("{\"choices\":[{\"message\":{\"content\":\(pieces.joined().json)}}]}") }
        c.send(content: nil, contentContext: .finalMessage, isComplete: true, completion: .contentProcessed { _ in c.cancel() })
    }
}
@Suite struct TheUsersServer {
    private final class Got: @unchecked Sendable { @Locked var all: [String] = [] }
    private func brain(_ at: String, _ m: String, thinks: Bool = false, key: String = "") -> WebBrain { WebBrain(maker: .openai, address: at, key: key, model: m, rules: "R", steps: true, thinks: thinks) }

    @Test func withoutThinking() async throws {
        let s = Mock { _ in (200, ["ok"], 0) }, at = await s.start(); _ = try await brain(at, "a").ask("q", picture: nil) { _ in }; _ = try await brain(at, "b", thinks: true).ask("q", picture: nil) { _ in }
        #expect(s.asked[0]["reasoning_effort"] as? String == "none"); #expect(s.asked[1]["reasoning_effort"] == nil); #expect(s.asked[1]["temperature"] != nil)
        #expect((s.asked[0]["chat_template_kwargs"] as? [String: Bool]) == ["enable_thinking": false]); #expect(s.asked[0]["temperature"] != nil)
    }
    @Test func withoutThinkingForAKeyedSelfHostedServer() async throws {
        let s = Mock { _ in (200, ["ok"], 0) }, at = await s.start()
        _ = try await brain(at, "a", key: "test-token").ask("q", picture: nil) { _ in }
        _ = try await brain(at, "a", thinks: true, key: "test-token").ask("q", picture: nil) { _ in }
        #expect(s.asked.count == 2)
        #expect(s.asked[0]["reasoning_effort"] as? String == "none")
        #expect((s.asked[0]["chat_template_kwargs"] as? [String: Bool]) == ["enable_thinking": false])
        #expect(s.asked[0]["temperature"] == nil); #expect(s.asked[0]["stream_options"] == nil)
        #expect(s.asked[1]["reasoning_effort"] == nil)
        #expect(s.asked[1]["chat_template_kwargs"] == nil)
        #expect(s.asked[1]["temperature"] == nil); #expect(s.asked[1]["stream_options"] == nil)
    }
    @Test func withoutThinkingCoversEveryOpenAIFormatAddress() throws {
        for (address, key, home) in [("https://api.example.com/v1", "", false), ("https://api.example.com/v1", "test-token", false), ("http://127.0.0.1:1/v1", "test-token", true)] {
            let request = try brain(address, "a", key: key).request("q", nil), body = try JSONSerialization.jsonObject(with: request.httpBody ?? Data()) as? [String: Any] ?? [:]
            #expect(body["reasoning_effort"] as? String == "none", "\(address)")
            #expect((body["chat_template_kwargs"] as? [String: Bool]) == (home ? ["enable_thinking": false] : nil), "\(address)")
            #expect(body["temperature"] == nil, "\(address)")
            #expect(body["stream_options"] == nil, "\(address)")
        }
    }
    @Test func anthropicDoesNotGainOpenAIReasoningOptions() throws {
        let b = WebBrain(maker: .anthropic, address: "https://api.example.com", key: "test-token", model: "m", rules: "R", steps: true, thinks: false)
        let body = try JSONSerialization.jsonObject(with: b.request("q", nil).httpBody ?? Data()) as? [String: Any] ?? [:]
        #expect(body["reasoning_effort"] == nil); #expect(body["chat_template_kwargs"] == nil); #expect(body["temperature"] == nil)
    }
    @Test func aSeparateThinkerLeavesReasoningToTheServer() throws {
        let b = WebBrain(maker: .openai, address: "http://127.0.0.1:1/v1", key: "test-token", model: "m", rules: "", steps: false, thinks: false)
        let body = try JSONSerialization.jsonObject(with: b.request("q", nil).httpBody ?? Data()) as? [String: Any] ?? [:]
        #expect(body["reasoning_effort"] == nil && body["chat_template_kwargs"] == nil)
    }
    @Test(arguments: ["reasoning_effort", "chat_template_kwargs"])
    func onlyTheUnsupportedFieldIsRemoved(_ field: String) async throws {
        let s = Mock { $0[field] != nil ? (422, ["Unsupported parameter: \(field)"], 0) : (200, ["ok"], 0) }
        let base = await s.start(), address = base + "/custom?route=local/"
        let b = brain(address, "a", key: "test-token")
        b.start("a synthetic window")
        let picture = Data([1, 2, 3])
        let first = try b.request("q", picture)
        #expect(first.url?.absoluteString == base + "/custom/chat/completions?route=local/")
        #expect(try await b.ask("q", picture: picture) { _ in } == "ok")
        try #require(s.asked.count == 2 && s.requests.count == 2)
        for header in s.requests {
            #expect(header.hasPrefix("POST /v1/custom/chat/completions?route=local/ HTTP/"))
            let tokens = header.components(separatedBy: "\r\n").filter { $0.lowercased().hasPrefix("authorization:") }
                .map { $0.dropFirst("authorization:".count).trimmingCharacters(in: .whitespaces) }
            #expect(tokens == ["Bearer test-token"])
        }
        var expected = s.asked[0]
        let removed = expected.removeValue(forKey: field)
        #expect(removed != nil)
        #expect((expected["messages"] as? [Any])?.count == 4)
        #expect(String(decoding: first.httpBody ?? Data(), as: UTF8.self).contains(picture.base64EncodedString()))
        let wanted = try JSONSerialization.data(withJSONObject: expected, options: .sortedKeys)
        let retried = try JSONSerialization.data(withJSONObject: s.asked[1], options: .sortedKeys)
        #expect(retried == wanted)
        _ = try await b.ask("again", picture: nil) { _ in }
        try #require(s.asked.count == 3)
        #expect(s.asked[2][field] == nil)
        #expect(s.asked[2][field == "reasoning_effort" ? "chat_template_kwargs" : "reasoning_effort"] != nil)
        #expect((s.asked[2]["messages"] as? [Any])?.count == 6)
    }
    @Test(arguments: [false, true]) func successiveOptionRejectionsOnlyTeachAfterAcceptance(_ warmup: Bool) async throws {
        let s = Mock { body in
            if body["reasoning_effort"] != nil { return (400, ["Unknown field reasoning_effort"], 0) }
            if body["chat_template_kwargs"] != nil { return (422, ["Unsupported parameter: chat_template_kwargs"], 0) }
            return (200, ["ok"], 0)
        }
        let b = brain(await s.start(), "a", key: warmup ? "" : "test-token")
        if warmup { try await b.warm() }
        else { #expect(try await b.ask("q", picture: nil) { _ in } == "ok") }
        #expect(try await b.ask("next", picture: nil) { _ in } == "ok")
        #expect(s.asked.map { $0["reasoning_effort"] != nil } == [true, false, false, false])
        #expect(s.asked.map { $0["chat_template_kwargs"] != nil } == [true, true, false, false])
        #expect(s.asked.map { ($0["messages"] as? [Any])?.count ?? 0 } == [2, 2, 2, warmup ? 2 : 4])
    }
    @Test func repeatedRejectionStopsWithoutLearningOrStrippingAnotherOption() async throws {
        let s = Mock { _ in (400, ["Unknown field reasoning_effort"], 0) }
        let b = brain(await s.start(), "a", key: "test-token")
        do { _ = try await b.ask("q", picture: nil) { _ in }; Issue.record("Expected rejection") }
        catch is Down {}
        #expect(s.asked.map { $0["reasoning_effort"] != nil } == [true, false])
        #expect(s.asked.allSatisfy { $0["chat_template_kwargs"] != nil })
        let next = try JSONSerialization.jsonObject(with: b.request("next", nil).httpBody ?? Data()) as? [String: Any]
        #expect(next?["reasoning_effort"] != nil && next?["chat_template_kwargs"] != nil)
    }
    @Test(arguments: [
        (#"{"error":{"Message":"Unknown field reasoning_effort"}}"#, "reasoning_effort"),
        (#"{"Type":"error","Code":400,"Error":{"Message":"Unknown field reasoning_effort"}}"#, "reasoning_effort"),
        (#"{"Error":{"Code":"invalid_value","Param":"reasoning_effort","Message":"Invalid value: 'none'."}}"#, "reasoning_effort"),
        (#"{"DETAIL":[{"Loc":["body","enable_thinking"],"Type":"extra_forbidden","input":{"Message":"Invalid API key","message":"Unknown field reasoning_effort"}}]}"#, "chat_template_kwargs"),
        (#"{"param":null,"error":{"message":"Unknown field reasoning_effort"}}"#, "reasoning_effort"),
        (#"{"type":null,"code":null,"DETAIL":null,"message":null,"ERROR":{"Param":null,"Message":"Unknown field reasoning_effort"}}"#, "reasoning_effort"),
        (#"{"error":{"code":"invalid_value","param":"reasoning_effort","message":"Invalid value: 'none'. Supported values are: 'low', 'medium', and 'high'."}}"#, "reasoning_effort"),
        (#"{"error":{"message":"This model does not support the parameter 'reasoning_effort'.","param":null}}"#, "reasoning_effort"),
        (#"{"error":{"code":"unsupported_parameter","param":"chat_template_kwargs.enable_thinking","message":"Unsupported parameter: chat_template_kwargs.enable_thinking"}}"#, "chat_template_kwargs"),
        (#"{"error":{"param":"enable_thinking","message":"This model does not support the parameter 'chat_template_kwargs.enable_thinking'."}}"#, "chat_template_kwargs"),
        (#"{"error":{"param":"chat_template_kwargs","message":"Unknown field enable_thinking"}}"#, "chat_template_kwargs"),
        (#"{"error":{"code":"unsupported_parameter","param":"enable_thinking"}}"#, "chat_template_kwargs"),
        (#"{"code":"unsupported_parameter","param":"reasoning_effort","message":null}"#, "reasoning_effort"),
        (#"{"ERROR":{"CODE":"unknown_parameter","Param":"chat_template_kwargs","Message":null}}"#, "chat_template_kwargs"),
        (#"{"error":{"type":"invalid_request_error","message":"The model 'local-1' does not support reasoning_effort."}}"#, "reasoning_effort"),
        (#"{"detail":[{"loc":["body","chat_template_kwargs","enable_thinking"],"type":"extra_forbidden"}]}"#, "chat_template_kwargs"),
        (#"{"detail":[{"loc":["body","chat_template_kwargs.enable_thinking"],"type":"extra_forbidden"}]}"#, "chat_template_kwargs"),
        (#"{"detail":[{"loc":["body","enable_thinking"],"type":"extra_forbidden"}]}"#, "chat_template_kwargs"),
    ]) func plannerNormalizesOnlyTheRejectedOption(_ detail: String, _ field: String) async throws {
        let s = Mock { $0[field] != nil ? (400, [detail], 0) : (200, ["ok"], 0) }
        let b = brain(await s.start(), "a", key: "test-token")
        #expect(try await b.ask("q", picture: nil) { _ in } == "ok")
        #expect(s.asked.map { $0[field] != nil } == [true, false])
        let other = field == "reasoning_effort" ? "chat_template_kwargs" : "reasoning_effort"
        #expect(s.asked.allSatisfy { $0[other] != nil })
        let next = try JSONSerialization.jsonObject(with: b.request("again", nil).httpBody ?? Data()) as? [String: Any]
        #expect(next?[field] == nil && next?[other] != nil)
    }
    @Test(arguments: [400, 401]) func rejectedValueMustStillBePresentAndNeverTeachesOnFailure(_ status: Int) async throws {
        let detail = #"{"error":{"code":"invalid_value","param":"reasoning_effort","message":"Invalid value: 'none'."}}"#
        let s = Mock { _ in (status, [detail], 0) }, b = brain(await s.start(), "a", key: "test-token")
        do { _ = try await b.ask("q", picture: nil) { _ in }; Issue.record("Expected rejection") }
        catch is Down {}
        let expected = status == 400 ? [true, false] : [true]
        #expect(s.asked.map { $0["reasoning_effort"] as? String == "none" } == expected)
        #expect(s.asked.allSatisfy { $0["chat_template_kwargs"] != nil })
        let next = try JSONSerialization.jsonObject(with: b.request("next", nil).httpBody ?? Data()) as? [String: Any]
        #expect(next?["reasoning_effort"] as? String == "none" && next?["chat_template_kwargs"] != nil)
    }
    @Test func literalValidationTargetsTheFieldEvenWhenTheMessageDoesNotNameIt() async throws {
        let detail = #"{"detail":[{"loc":["body","reasoning_effort"],"type":"literal_error","msg":"Input should be 'low', 'medium' or 'high'","input":"none"}]}"#
        let s = Mock { $0["reasoning_effort"] != nil ? (422, [detail], 0) : (200, ["ok"], 0) }
        let b = brain(await s.start(), "a", key: "test-token")
        #expect(try await b.ask("q", picture: nil) { _ in } == "ok")
        #expect(s.asked.map { $0["reasoning_effort"] != nil } == [true, false])
        #expect(s.asked.allSatisfy { $0["chat_template_kwargs"] != nil })
    }
    @Test(arguments: [
        #"{"error":{"message":"Unknown field reasoning_effort"},"Error":{"Code":"invalid_api_key"}}"#,
        #"{"code":"invalid_api_key","Error":{"Message":"Unknown field reasoning_effort"}}"#,
        #"{"param":"model","Error":{"Message":"Unknown field reasoning_effort"}}"#,
        #"{"error":{"message":"Unknown field reasoning_effort","Message":"Unknown field model"}}"#,
        #"{"error":{"Type":"authentication_error","message":"Unknown field reasoning_effort"}}"#,
        #"{"error":{"code":"unsupported_parameter","param":"enable_thinking","message":false}}"#,
        #"{"error":{"code":"unsupported_parameter","param":"enable_thinking","detail":"Invalid API key"}}"#,
        #"{"error":{"message":"Unknown field reasoning_effort","detail":"Invalid API key"}}"#,
        #"{"code":"unsupported_parameter","param":"enable_thinking","error":400}"#,
        #"{"error":{"Param":"model","message":"Unknown field reasoning_effort"}}"#,
        #"{"Error":{"Code":"invalid_value","Param":"reasoning_effort","Message":"Invalid value: 'NONE'."}}"#,
        #"{"detail":[{"loc":["body","enable_thinking"],"Loc":["body","model"],"type":"extra_forbidden"}]}"#,
        #"{"Error":{"Request":{"Message":"Unknown field reasoning_effort"}}}"#,
        #"{"error":{"code":"invalid_value","param":"reasoning_effort","message":"Invalid value: 'low'. Supported values are: 'none' and 'high'."}}"#,
        #"{"param":null,"PARAM":"model","error":{"message":"Unknown field reasoning_effort"}}"#,
        #"{"message":"Invalid API key","param":null,"error":{"message":"Unknown field reasoning_effort"}}"#,
        #"{"code":["authentication_error"],"error":{"message":"Unknown field reasoning_effort"}}"#,
        #"{"error":{"code":"invalid_value","param":"reasoning_effort","message":"Invalid value: 'NONE'."}}"#,
        #"{"error":{"code":"invalid_value","param":"reasoning_effort","message":"Invalid value: 'none'. Supported values are: 'none' and 'high'."}}"#,
        #"{"error":{"code":"invalid_value","param":"reasoning_effort","message":"Invalid value: 'none'. Invalid API key."}}"#,
        #"{"error":{"code":"invalid_value","param":"model","message":"Invalid value: 'none'."}}"#,
        #"{"error":{"code":"invalid_value","param":"enable_thinking","message":"Invalid value: 'none'."}}"#,
        #"{"error":{"code":"invalid_value","type":"authentication_error","param":"reasoning_effort","message":"Invalid value: 'none'."}}"#,
        #"{"detail":[{"loc":["body","messages",0],"type":"literal_error","msg":"Invalid message","input":"Unknown field reasoning_effort"}]}"#,
        #"{"error":{"type":"authentication_error","message":"Invalid token"},"request":{"reasoning_effort":"none"}}"#,
        #"{"error":{"param":"model","message":"Unsupported parameter: reasoning_effort"}}"#,
        #"{"error":{"param":"reasoning_effort","code":"unsupported_parameter","message":"Unsupported parameter: chat_template_kwargs.enable_thinking"}}"#,
        #"{"error":{"param":"chat_template_kwargs.other","message":"Unknown field enable_thinking"}}"#,
        #"{"error":{"code":"invalid_api_key","message":"This model does not support the parameter 'reasoning_effort'."}}"#,
        #"{"error":{"code":"model_not_found","message":"This model does not support the parameter 'reasoning_effort'."}}"#,
        #"{"error":{"code":"unsupported_parameter","param":"enable_thinking","message":"Invalid API key"}}"#,
        #"{"error":{"param":"chat_template_kwargs","message":"Unknown field chat_template_kwargs.enable_thinking.other"}}"#,
        #"{"error":{"message":"Invalid key. This model does not support the parameter 'reasoning_effort'."}}"#,
        #"{"error":{"message":"Invalid input","request":"This model does not support the parameter 'reasoning_effort'."}}"#,
        #"{"detail":[{"loc":["body","chat_template_kwargs","other"],"type":"extra_forbidden"}]}"#,
        #"{"detail":[{"loc":["body","enable_thinking"],"type":"extra_forbidden"},{"loc":["body","image"],"type":"literal_error"}]}"#,
        "Unsupported parameter: chat_template_kwargs[other]",
        "Unsupported parameters: reasoning_effort and image",
        "This model does not support the parameter 'chat_template_kwargs.other'.",
        "Invalid image format. Request included reasoning_effort and chat_template_kwargs.",
    ]) func anEchoOrAnUnrelatedFailureNeverRetries(_ detail: String) async throws {
        let s = Mock { _ in (422, [detail], 0) }, b = brain(await s.start(), "a", key: "test-token")
        do { _ = try await b.ask("q", picture: nil) { _ in }; Issue.record("Expected a validation failure") }
        catch is Down {}
        #expect(s.asked.count == 1)
    }
    @Test func partialStreamFailureNeverNegotiatesOrLearns() async throws {
        let s = Mock(rawStream: true) { body in
            if body["reasoning_effort"] != nil { return (400, ["Unknown field reasoning_effort"], 0) }
            return (200, [#"data: {"choices":[{"delta":{"content":"partial"}}]}"#, "\n\n",
                          #"data: {"error":{"message":"Unknown field chat_template_kwargs"}}"#, "\n\n"], 0)
        }
        let b = brain(await s.start(), "a", key: "test-token")
        do { _ = try await b.ask("q", picture: nil) { _ in }; Issue.record("Expected a stream failure") }
        catch is Down {}
        #expect(s.asked.count == 2)
        let next = try JSONSerialization.jsonObject(with: b.request("next", nil).httpBody ?? Data()) as? [String: Any]
        #expect(next?["reasoning_effort"] != nil && next?["chat_template_kwargs"] != nil)
    }
    @Test(arguments: [400, 422]) func unrelatedErrorsDoNotChangeTheNextRequest(_ status: Int) async throws {
        let s = Mock { _ in (status, ["Invalid image format"], 0) }, b = brain(await s.start(), "a", key: "test-token")
        do { _ = try await b.ask("q", picture: Data([1])) { _ in }; Issue.record("invalid picture accepted") }
        catch is Down {}
        #expect(s.asked.count == 1)
        let body = try JSONSerialization.jsonObject(with: b.request("next", nil).httpBody ?? Data()) as? [String: Any] ?? [:]
        #expect(body["reasoning_effort"] != nil && body["chat_template_kwargs"] != nil)
    }
    @Test func aServerThatDoesNotKnowTheWord() async throws {
        let s = Mock { $0["reasoning_effort"] == nil ? (200, ["ok"], 0) : (400, [], 0) }, b = brain(await s.start(), "a")
        #expect(try await b.ask("q", picture: nil) { _ in } == "ok"); _ = try await b.ask("again", picture: nil) { _ in }
        #expect(s.asked.count == 3); #expect((s.asked[2]["messages"] as? [Any])?.count == 4)
    }
    @Test(arguments: [400, 422]) func anOnlineServerThatRejectsReasoningEffortIsAskedAgainWithoutIt(_ status: Int) async throws {
        let s = Mock { $0["reasoning_effort"] == nil ? (200, ["ok"], 0) : (status, [], 0) }, b = brain(await s.start(), "a", key: "test-token")
        #expect(try await b.ask("q", picture: nil) { _ in } == "ok")
        #expect(s.asked.count == 2)
        #expect(s.asked[0]["reasoning_effort"] as? String == "none")
        #expect((s.asked[0]["chat_template_kwargs"] as? [String: Bool]) == ["enable_thinking": false])
        #expect(s.asked[1]["reasoning_effort"] == nil); #expect(s.asked[1]["chat_template_kwargs"] == nil); #expect(s.asked[1]["temperature"] == nil)
        _ = try await b.ask("again", picture: nil) { _ in }
        #expect(s.asked.count == 3); #expect(s.asked[2]["reasoning_effort"] == nil)
    }
    @Test(arguments: [400, 422]) func anOnlineServerThatAlwaysRejectsTheOptionsGetsOnlyOneRetry(_ status: Int) async throws {
        let s = Mock { _ in (status, [], 0) }, b = brain(await s.start(), "a", key: "test-token")
        do {
            _ = try await b.ask("q", picture: nil) { _ in }
            Issue.record("Expected HTTP \(status) to fail")
        } catch is Down {}
        #expect(s.asked.count == 2)
        #expect(s.asked[0]["reasoning_effort"] as? String == "none")
        #expect((s.asked[0]["chat_template_kwargs"] as? [String: Bool]) == ["enable_thinking": false])
        #expect(s.asked[1]["reasoning_effort"] == nil); #expect(s.asked[1]["chat_template_kwargs"] == nil)
        let next = try JSONSerialization.jsonObject(with: b.request("next", nil).httpBody ?? Data()) as? [String: Any] ?? [:]
        #expect(next["reasoning_effort"] != nil && next["chat_template_kwargs"] != nil)
    }
    @Test(arguments: [401, 500]) func onlineErrorsOtherThanRejectedOptionsKeepTheRequest(_ status: Int) async throws {
        let s = Mock { _ in (status, [], 0) }, b = brain(await s.start(), "a", key: "test-token")
        do {
            _ = try await b.ask("q", picture: nil) { _ in }
            Issue.record("Expected HTTP \(status) to fail")
        } catch is Down {}
        #expect(s.asked.count == (status == 500 ? 2 : 1))
        #expect(s.asked.allSatisfy { $0["reasoning_effort"] as? String == "none" })
    }
    /// The model writes its thoughts first, and only marks where they end. No step in them may run.
    @Test(arguments: [false, true]) func keyedThoughtsAfterAPlainReply(_ thinks: Bool) async throws {
        let tentative = #"{"do":"click","id":7}"#, final = #"{"do":"ask","say":"Which one?"}"#
        let s = Mock { body in
            if body["reasoning_effort"] != nil { return (400, ["Unknown field reasoning_effort"], 0) }
            let count = (body["messages"] as? [Any])?.count ?? 0
            return count == 2 ? (200, ["plain"], 0) : (200, [tentative + "\n", "no</th", "ink>", final], 0)
        }
        let b = brain(await s.start(), "a", thinks: thinks, key: "test-token"), g = Got()
        try await b.warm()
        b.ahead("never send this window")
        #expect(!b.near && b.opening == nil && s.asked.isEmpty)
        #expect(try await b.ask("q", picture: nil) { _ in } == "plain")
        #expect(try await b.ask("again", picture: nil) { g.all.append($0) } == final)
        #expect(g.all.joined() == final)
        #expect(s.asked.count == (thinks ? 2 : 3))
    }
    @Test func failedWarmupDoesNotDisableOptions() async throws {
        let s = Mock { _ in (422, [], 0) }, b = brain(await s.start(), "a")
        try await b.warm()
        #expect(s.asked.count == 2)
        let next = try JSONSerialization.jsonObject(with: b.request("next", nil).httpBody ?? Data()) as? [String: Any] ?? [:]
        #expect(next["reasoning_effort"] != nil && next["chat_template_kwargs"] != nil && next["stream_options"] != nil)
    }
    @Test func warmupCannotAuthorizeStepsBeforeTheEndOfThinking() async throws {
        let tentative = #"{"do":"click","id":7}"#, final = #"{"do":"ask","say":"Which one?"}"#
        let s = Mock { $0["stream"] as? Bool == true ? (200, [tentative, "</th", "ink>", final], 0) : (200, ["Ready."], 0) }
        let b = brain(await s.start(), "a"), g = Got()
        try await b.warm()
        #expect(try await b.ask("q", picture: nil) { g.all.append($0) } == final)
        #expect(g.all.joined() == final)
    }
    @Test func aRepeatedEndingNeedsAnUnambiguousEndOfStream() async throws {
        let edit = #"{"do":"set","id":1,"value":"A"}"#
        let done = #"{"do":"done","expect":[{"id":1,"value":"A"}]}"#
        let loop = edit + "\n" + String(repeating: done + "\n", count: 12)
        #expect(WebBrain.circles(loop))
        let ended = "data: [DONE]\n\n"
        let stop = "data: {\"choices\":[{\"finish_reason\":\"stop\"}]}\n\n"
        let length = "data: {\"choices\":[{\"finish_reason\":\"length\"}]}\n\n"
        func event(_ piece: String) -> String { "data: {\"choices\":[{\"delta\":{\"content\":\(piece.json)}}]}\n\n" }
        for suffix in [ended, stop, "", length + ended, "data: broken\n\n" + ended,
                       event("</think>") + event(#"{"do":"ask","say":"Which one?"}"#) + ended,
                       event(#"{"do":"click","id":1}"#) + ended, event(String(repeating: done + "\n", count: 100)) + ended] {
            let stream = event(loop) + suffix
            let s = Mock(rawStream: true) { body in
                let warm = #"{"choices":[{"message":{"content":"Ready."}}]}"#
                return (200, [body["stream"] as? Bool == true ? stream : warm], 0)
            }
            let b = brain(await s.start(), "loop"), g = Got()
            try await b.warm()
            if suffix == ended || suffix == stop {
                let answer = try await b.ask("q", picture: nil) { g.all.append($0) }
                #expect(answer == edit + "\n" + done)
                #expect(g.all == [answer])
                let next = try JSONSerialization.jsonObject(with: b.request("again", nil).httpBody ?? Data()) as? [String: Any]
                let prior = (next?["messages"] as? [[String: Any]])?.dropLast().last
                #expect(prior?["content"] as? String == answer)
            } else {
                do { _ = try await b.ask("q", picture: nil) { g.all.append($0) }; Issue.record("Unexpected recovery") }
                catch is Down {}
                #expect(g.all.isEmpty)
            }
        }
        for bad in ["", "thinking", #"{"do":"click","id":1}"#, #"{"do":"set","value":"A"}"#] {
            #expect(WebBrain.repeatedEnding(bad + "\n" + done + "\n" + done) == nil)
        }
    }
    @Test func thoughts() async throws {
        let s = Mock { _ in (200, ["maybe {\"do\":\"click\"}\n", "no</th", "ink>\n", "yes"], 0.01) }, b = brain(await s.start(), "a"), g = Got()
        for _ in 0..<2 { g.all = []; #expect(try await b.ask("q", picture: nil) { g.all.append($0) } == "\nyes"); #expect(g.all.joined() == "\nyes") }
    }
    @Test func plainOnesComeAtOnce() async throws {
        let s = Mock { $0["stream"] as? Bool == true ? (200, ["a", "b", "c"], 0.15) : (200, ["Ready."], 0) }, b = brain(await s.start(), "a"), g = Got(); try await b.warm()
        let from = Date(); _ = try await b.ask("q", picture: nil) { _ in if g.all.isEmpty { g.all = [String(Date().timeIntervalSince(from))] } }
        #expect(Double(g.all[0])! < 0.3)
    }
    @Test func anOldAnswerStaysOut() async throws {
        let s = Mock { _ in (200, ["a", "b", "c"], 0.1) }, b = brain(await s.start(), "a")
        let old = Task { try await b.ask("old", picture: nil) { _ in } }; try await Task.sleep(for: .milliseconds(80))
        b.fresh(); _ = try await old.value; _ = try await b.ask("new", picture: nil) { _ in }
        #expect((s.asked.last?["messages"] as? [Any])?.count == 2)
    }
    @Test func readAhead() async throws {
        let s = Mock { _ in (200, ["ok"], 0) }, b = brain(await s.start(), "a"); b.ahead("window"); b.ahead("window"); #expect(b.opening == "window"); b.fresh(); b.start("window"); _ = try await b.ask("goal", picture: nil) { _ in }
        #expect(s.asked.count == 2); #expect(s.asked[0]["max_tokens"] as? Int == 1); #expect((s.asked[1]["messages"] as? [Any])?.count == 4)
        #expect((s.asked[1]["messages"] as? [[String: String]])?.prefix(2) == (s.asked[0]["messages"] as? [[String: String]])?.prefix(2))
    }
}

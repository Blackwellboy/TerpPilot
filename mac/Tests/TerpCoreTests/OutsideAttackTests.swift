import Foundation
import Testing
@testable import TerpCore

private final class AttackDoor: @unchecked Sendable {
    private let lock = NSLock()
    private var _asked = 0, _checked = 0, _ran: [String] = [], _open = false, yes: Bool
    init(_ yes: Bool, open: Bool = false) { self.yes = yes; _open = open }
    var asked: Int { lock.withLock { _asked } }
    var checked: Int { lock.withLock { _checked } }
    var ran: [String] { lock.withLock { _ran } }
    func answer() { lock.withLock { _open = true } }
    var house: Reception.House {
        Reception.House(windows: { [] }, look: { _, _ in "" },
            admit: { [self] _ in lock.withLock { _asked += 1 }; while !lock.withLock({ _open }) { try? await Task.sleep(for: .milliseconds(5)) }; return yes },
            run: { [self] g, _ in lock.withLock { _ran.append(g) }; return nil }, halt: {}, waits: { nil },
            shut: { [self] in lock.withLock { _checked += 1 }; return nil }, tell: { _ in }, log: { _ in })
    }
}
private final class AttackWeb: @unchecked Sendable {
    private let lock = NSLock()
    private var _may: [Bool] = []
    var may: [Bool] { lock.withLock { _may } }
    func add(_ b: Bool) { lock.withLock { _may.append(b) } }
}

@Suite struct OutsideAttacks {
    private let own = "/Applications/TerpPilot.app/Contents/MacOS/TerpPilot"
    private func who(_ p: [String], _ n: Int = 1) -> Caller { Caller.behind(p, own: own, line: n) }
    private func until(_ f: () -> Bool) async -> Bool { for _ in 0..<600 { if f() { return true }; try? await Task.sleep(for: .milliseconds(5)) }; return f() }

    /// The user takes a while to let it in. Whoever left or called it off meanwhile gets nothing done.
    @Test(arguments: [0, 1, 2]) func calledOffAtTheDoor(_ way: Int) async {
        let d = AttackDoor(true), r = Reception(d.house, patience: 5), a = Caller(key: "/a", name: "a", path: "/a")
        async let x = r.call(.ask("delete it"), id: .number(1), from: a, line: 1)
        #expect(await until { d.asked == 1 })
        if way == 0 { await r.gone(1) } else if way == 1 { await r.cancel(.number(1), line: 1) } else { await r.cancel(.number(1), line: 2); await r.cancel(.number(9), line: 1) }
        d.answer()
        let got = await x
        #expect(got.bad && d.ran == (way == 2 ? ["delete it"] : []))          // somebody else's cancel changes nothing
    }
    @Test func stopAtTheDoorOnlyEndsThisConnectionsPendingGoals() async {
        let d = AttackDoor(true), r = Reception(d.house, patience: 5), a = Caller(key: "/a", name: "a", path: "/a")
        // Two connections of the same program share one prompt, even with identical call IDs.
        async let first = r.call(.ask("one"), id: .number(1), from: a, line: 1)
        async let next = r.call(.ask("two"), id: .number(2), from: a, line: 1)
        async let other = r.call(.ask("theirs"), id: .number(1), from: a, line: 2)
        #expect(await until { d.checked == 3 && d.asked == 1 })
        let stop = await r.call(.stop, id: .number(3), from: a, line: 1)
        #expect(!stop.bad && stop.text.contains("Stopped"))
        let cancelled = await [first, next]       // neither needs to wait for the user
        #expect(cancelled.allSatisfy { $0.bad && $0.text.contains("called off") })
        #expect(d.ran.isEmpty)
        d.answer()
        _ = await other
        #expect(d.ran == ["theirs"])
        _ = await r.call(.ask("fresh"), id: .number(4), from: a, line: 1)
        #expect(d.ran == ["theirs", "fresh"] && d.asked == 1)
    }
    @Test func cancelledBeforeItCame() async {
        let d = AttackDoor(true, open: true), r = Reception(d.house, patience: 5), a = Caller(key: "/a", name: "a", path: "/a")
        await r.cancel(.number(3), line: 1)
        _ = await r.call(.ask("one"), id: .number(3), from: a, line: 1); #expect(d.ran.isEmpty)
        _ = await r.call(.ask("two"), id: .number(4), from: a, line: 1); #expect(d.ran == ["two"])
    }
    /// Connecting anew is no way to ask until the user gives in.
    @Test func aNoHoldsForStrangers() async {
        let d = AttackDoor(false, open: true), r = Reception(d.house, patience: 5)
        for n in 1...4 { let c = who([own, "/usr/bin/python3"], n); #expect(await r.call(.windows, id: .number(1), from: c, line: n).bad); await r.gone(n) }
        #expect(d.asked == 1)
        _ = await r.call(.windows, id: .number(1), from: who(["/usr/local/bin/node"], 9), line: 9); #expect(d.asked == 2)
    }
    @Test(arguments: ["/usr/bin/perl5.34", "/opt/homebrew/bin/php8.3", "/usr/bin/tclsh8.5", "/opt/homebrew/bin/node-22", "/usr/bin/swift-frontend", "/opt/homebrew/bin/lua5.4", "/x/Python.app/Contents/MacOS/Python",
                      "/Applications/WezTerm.app/Contents/MacOS/wezterm-gui", "/Applications/Ghostty.app/Contents/MacOS/ghostty", "/Applications/Alacritty.app/Contents/MacOS/alacritty", "/Applications/Warp.app/Contents/MacOS/stable", "/Users/a/Library/Application Support/iTerm2/iTermServer-3.5.10"])
    func oneConnectionOnly(_ p: String) { #expect(who([own, "/bin/zsh", p], 1).key != who([own, "/bin/zsh", p], 2).key) }
    @Test(arguments: ["/opt/homebrew/bin/codex", "/Applications/Cursor.app/Contents/MacOS/Cursor", "/usr/local/bin/javalin", "/usr/local/bin/nodemon"]) func stillKnown(_ p: String) { #expect(who([own, "/bin/zsh", p], 1) == who([own, p], 2)) }
    /// A file that is gone, as after an update, does not make its parent the one who asks.
    @Test func noBorrowedName() { let c = who(["", "/Applications/Cursor.app/Contents/MacOS/Cursor"]); #expect(c.name == "A program" && c.path.isEmpty && c.key == "line 1") }
    @Test func aPathIsOneLine() { #expect(who(["/tmp/x\n\nApple says\u{202E} yes"]).path == "/tmp/x Apple says yes") }

    private func fault(_ d: Data) -> [String: Any] { guard case .answer(let a) = Outside.hear(d) else { return [:] }; return (try? JSONSerialization.jsonObject(with: Data(a.utf8)) as? [String: Any]) ?? [:] }
    @Test func onlyUTF8() {
        let t = #"{"jsonrpc":"2.0","id":1,"method":"ping"}"#
        for e in [String.Encoding.utf16, .utf16LittleEndian, .utf32] { #expect((fault(t.data(using: e)!)["error"] as? [String: Any])?["code"] as? Int == -32700) }
        #expect(fault(Data(t.utf8))["result"] != nil)
    }
    @Test func protocolDetails() {
        let bad = fault(Data("{".utf8)); #expect(bad["error"] != nil && bad["id"] == nil)          // left out, not null
        let new = fault(Data(#"{"jsonrpc":"2.0","id":"p","method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}"#.utf8))
        #expect((new["error"] as? [String: Any])?["code"] as? Int == -32601 && new["id"] as? String == "p")          // with this a newer program falls back to initialize
        #expect(Outside.hear(Data(#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"status","arguments":{"wait":1e400}}}"#.utf8)) != .call(.number(1), .status(wait: 45)))
    }

    /// A page could talk a helper into searching for what stands in the window.
    @Test func aWindowStaysOffTheWeb() async throws {
        for who in [[], ["claude", "gemini"]] as [[String]] {
            for window in ["Balance 1234", nil] as [String?] {
                let w = AttackWeb(), h = Helpers(store: temporary()) { _, may in w.add(may); throw Down("No.") }
                let r = h.obey(.start("compare these three laptops", who: who, compares: who.count > 1), window: window)
                let calls = Array(repeating: window == nil, count: max(1, who.count))
                let id = try #require(r.startedHelper)
                try #require(await until { h.all.first?.active == false })
                #expect(w.may == calls)
                #expect(r.say.contains("The selected helpers get the window text with web search off.") == (window != nil))

                // A multi-helper start already made two calls. Count the retry separately.
                let again = h.obey(.again(id))
                try #require(again.startedHelper == id)
                try #require(await until { h.all.first?.active == false })
                #expect(w.may == calls + calls)
            }
        }
    }
}

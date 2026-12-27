import Foundation
import Testing
@testable import TerpCore

private let k = ShortcutsKnack()
private let mine = ["Morning Lights", "Evening Lights", "Movietime", "Café Playlist", "Log Water", "-x"]
private func ask(_ t: String) -> [String: String]? { k.asked(Reflexes.plain(t), t) }
private func settled(_ s: [String: Any], heard: Bool = true, _ shelf: ShortcutsKnack.Shelf = .init(), selected: String? = nil) throws -> Step {
    try ShortcutsKnack.settle(Step(s), heard: heard, names: mine, shelf: shelf, selection: { selected })
}
private func shortcutTrouble(_ f: () throws -> Void) -> String { do { try f(); return "" } catch { return "\(error)" } }

@Suite struct ShortcutsWords {
    @Test(arguments: [("Run my shortcut Morning Lights.", "morning lights"), ("run the shortcut called morning lights please", "morning lights"), ("Hey Terp, can you run the morning lights shortcut?", "morning lights"), ("start shortcut log water", "log water"), ("run lights and music shortcut", "lights and music")])
    func runs(_ t: (String, String)) { #expect(ask(t.0) == ["do": "shortcut", "name": t.1]) }
    @Test(arguments: ["run the shortcut translate with this", "run my translate shortcut on the selected text", "run the shortcut translate with what I selected"])
    func withThis(_ t: String) { #expect(ask(t) == ["do": "shortcut", "name": "translate", "with": "selection"]) }
    @Test(arguments: ["what shortcuts do I have?", "Which shortcuts do I have", "list my shortcuts", "show me all my shortcuts"]) func lists(_ t: String) { #expect(ask(t) == ["do": "shortcuts"]) }
    @Test func rules() {
        #expect(ask("Always run that one without asking.") == ["do": "shortcut", "rule": "always"])
        #expect(ask("always run the shortcut log water without asking me") == ["do": "shortcut", "rule": "always", "name": "log water"])
        #expect(ask("ask me again before running the log water shortcut") == ["do": "shortcut", "rule": "ask", "name": "log water"])
        #expect(ask("ask before running that shortcut") == ["do": "shortcut", "rule": "ask"])
        #expect(ask("ask before every shortcut") == ["do": "shortcut", "rule": "ask", "all": "yes"])
    }
    @Test(arguments: ["open shortcuts", "run", "run the tests", "run my shortcut", "run a shortcut", "run the keyboard shortcut", "what is the shortcut for copy", "what is a shortcut", "create a shortcut that opens mail", "start a new shortcut", "click shortcuts", "search for shortcuts",
                      "run the shortcut lights and tell me what it says", "run the shortcut lights at 8", "run my shortcut lights every morning", "run the shortcut lights without asking", "don't run the shortcut lights", "run the shortcut to the beach",
                      "run the shortcut lights when the download is done", "run the shortcut note with the text hello", "ask Ada about lunch", "open mail without asking", "always open mail without asking", "take a shortcut", "run the shortcut lights and run the shortcut tv"])
    func leftAlone(_ t: String) { #expect(ask(t) == nil) }
    @Test func inParts() { #expect(Reflexes.parts("run the shortcut lights and music").count == 1); #expect(Reflexes.parts("run the shortcut lights and open mail").count == 2) }
}

@Suite struct ShortcutsNames {
    private func find(_ s: String) -> ShortcutsKnack.Hit { ShortcutsKnack.find(s, in: mine) }
    @Test func which() {
        #expect(find("morning lights") == .exact("Morning Lights") && find("cafe playlist") == .exact("Café Playlist"))
        #expect(find("movie time") == .near("Movietime") && find("the morning") == .near("Morning Lights") && find("log waters") == .near("Log Water"))
        #expect(find("lights") == .several(["Morning Lights", "Evening Lights"]))
        #expect(find("unlock the door") == .none && find("") == .none && find("the") == .none)
        #expect(ShortcutsKnack.find("tea", in: ["Tea", "tea!"]) == .several(["Tea", "tea!"]) && ShortcutsKnack.find("Tea", in: ["Tea", "tea!"]) == .exact("Tea"))
    }
    @Test func asksWithTheExactName() throws {
        #expect(k.question(try settled(["do": "shortcut", "name": "movie time"]), spoken: "") == "Run the shortcut “Movietime”")
        let s = try settled(["do": "shortcut", "name": "log water", "with": "selection"], selected: "two\nglasses")
        #expect(s.string("text") == "two\nglasses" && k.question(s, spoken: "")?.contains("two glasses") == true)
        #expect(shortcutTrouble { _ = try settled(["do": "shortcut", "name": "log water", "with": "selection"]) } == "nothing is selected")
        #expect(shortcutTrouble { _ = try settled(["do": "shortcut", "name": "lights"]) }.contains("\"Morning Lights\" or \"Evening Lights\""))
        #expect(shortcutTrouble { _ = try settled(["do": "shortcut", "name": "-x"]) }.contains("dash"))          // it would be read as an option
    }
    @Test func withoutAsking() throws {
        let shelf = ShortcutsKnack.Shelf(always: ["Movietime", "Morning Lights"])
        #expect(k.question(try settled(["do": "shortcut", "name": "movietime"], shelf), spoken: "") == nil)
        #expect(k.question(try settled(["do": "shortcut", "name": "movie time"], shelf), spoken: "") != nil)       // only nearly its name
        #expect(k.question(try settled(["do": "shortcut", "name": "log water"], shelf), spoken: "") != nil)
        // A brain always asks, whatever it writes.
        #expect(k.question(try settled(["do": "shortcut", "name": "Movietime", "sure": "yes", "heard": "yes"], heard: false, shelf), spoken: "run movietime") != nil)
        #expect(k.question(Step(["do": "shortcut", "name": "Movietime"]), spoken: "") != nil)
    }
    @Test(arguments: ["always", "ask"]) func noBrainMakesTheRule(_ r: String) throws {
        #expect(shortcutTrouble { _ = try settled(["do": "shortcut", "rule": r, "name": "Movietime", "heard": "yes"], heard: false) }.contains("only the user"))
        let m = Moment(store: temporary())
        #expect(shortcutTrouble { _ = try k.serve(Step(["do": "shortcut", "rule": r, "name": "Movietime"]), m) }.contains("only the user"))
        #expect(m.store.load(ShortcutsKnack.file, ShortcutsKnack.Shelf()).always.isEmpty)
    }
    @Test func thatOne() throws {
        let now = ShortcutsKnack.Shelf(last: "Log Water", at: Date()), old = ShortcutsKnack.Shelf(last: "Log Water", at: Date().addingTimeInterval(-3600))
        #expect(try settled(["do": "shortcut", "rule": "always"], now).string("name") == "Log Water")
        #expect(shortcutTrouble { _ = try settled(["do": "shortcut", "rule": "always"], old) }.contains("which shortcut"))
        #expect(shortcutTrouble { _ = try settled(["do": "shortcut", "rule": "always", "name": "movie time"]) }.contains("Movietime"))
    }
    @Test func keptAndTakenBack() throws {
        final class Backs: @unchecked Sendable { var all: [() throws -> Void] = [] }
        let backs = Backs(), store = temporary(), m = Moment(store: store, keep: { backs.all.append($0) })
        func always() -> [String] { store.load(ShortcutsKnack.file, ShortcutsKnack.Shelf()).always }
        _ = try k.serve(try settled(["do": "shortcut", "rule": "always", "name": "log water"]), m); #expect(always() == ["Log Water"])
        _ = try k.serve(try settled(["do": "shortcut", "rule": "ask", "all": "yes"]), m); #expect(always().isEmpty)
        try backs.all.last?(); #expect(always() == ["Log Water"])
        _ = try k.serve(try settled(["do": "shortcut", "rule": "ask", "name": "log water"]), m); #expect(always().isEmpty)
    }
    @Test func practiceRunsNothing() { let m = Moment(store: temporary()); #expect(throws: Trouble.self) { try k.serve(Step(["do": "shortcut", "name": "Tea"]), m) }; #expect(throws: Trouble.self) { try k.ready(Step(["do": "shortcut", "name": "Tea"]), m, heard: true) } }
}

@Suite struct ShortcutsDoing {
    @Test func told() throws {
        #expect(try ShortcutsKnack.report("Tea", .over(code: 0, out: "", err: "")) == "“Tea” has run.")
        #expect(try ShortcutsKnack.report("Tea", .over(code: 0, out: "4 minutes\n", err: "")) == "“Tea” has run. It says: 4 minutes")
        #expect(try ShortcutsKnack.report("Tea", .over(code: 0, out: "a\0b", err: "")).contains("not text"))
        #expect(try ShortcutsKnack.report("Tea", .going).contains("still running"))
        #expect(throws: Failed.self) { try ShortcutsKnack.report("Tea", .over(code: 1, out: "", err: "no")) }
        #expect(ShortcutsKnack.lines("Tea\nMorning Lights\n\n") == ["Tea", "Morning Lights"])
        #expect(ShortcutsKnack.listed(["A", "B", "C"], ["B", "gone"], most: 2) == "You have 3 shortcuts: A, B, and 1 more. I don't ask before B.")
        #expect(ShortcutsKnack.listed([], [], most: 2).contains("no shortcuts"))
    }
    @Test func programs() throws {
        let name = "a; $(touch x) `id` \"q\""                     // no shell sees it
        #expect(try ShortcutsKnack.start("/bin/echo", ["run", name], patience: 5, stopped: { false }) == .over(code: 0, out: "run \(name)\n", err: ""))
        #expect(try ShortcutsKnack.start("/bin/sleep", ["1"], patience: 0.1, stopped: { false }) == .going)
        #expect(throws: Halt.self) { try ShortcutsKnack.start("/bin/sleep", ["5"], patience: 5, stopped: { true }) }
    }
    @Test func theText() throws {
        // sh -c 'cat "$1"' x --input-path FILE: $2 is the file.
        #expect(try ShortcutsKnack.start("/bin/sh", ["-c", "echo $1; cat \"$2\"", "x"], patience: 5, text: "héllo", stopped: { false }) == .over(code: 0, out: "--input-path\nhéllo", err: ""))
    }
}

/// A desk whose shortcuts are made up: what the pilot does with a knack that makes its step definite.
private final class ShortcutsDesk: Services {
    let m = Moment(store: temporary()); var shelf = ShortcutsKnack.Shelf(always: ["Movietime"]), did: [String] = []
    func ready(_ s: Step, _ screen: Screen?, heard: Bool) throws -> Step { try ShortcutsKnack.settle(s, heard: heard, names: mine, shelf: shelf, selection: { nil }) }
    func serve(_ s: Step, _ screen: Screen?) throws -> String { did.append(s.string("name") ?? ""); return "ran" }
    func facts() -> String { "" }
}
@Suite struct ShortcutsAsked {
    private func go(_ t: String, _ lines: [String] = [], yes: Bool = true) async -> (did: [String], asked: [String], status: Pilot.Status?) {
        final class Asks: @unchecked Sendable { var all: [String] = [] }
        let v = ShortcutsDesk(), (p, _) = pilot(Desk(Fake(form)), lines, v), asks = Asks()
        p.approve = { asks.all.append($0); return yes }
        let o = await p.run(t); return (v.did, asks.all, o?.status)
    }
    @Test func byTheUser() async {
        let a = await go("run my shortcut log water"); #expect(a.did == ["Log Water"] && a.asked == ["Run the shortcut “Log Water”"])
        let b = await go("run my shortcut log water", yes: false); #expect(b.did.isEmpty && b.status == .declined)
        let c = await go("run my shortcut movietime"); #expect(c.did == ["Movietime"] && c.asked.isEmpty)
        let d = await go("run my shortcut unlock the door"); #expect(d.did.isEmpty && d.asked.isEmpty && d.status == .fail)
    }
    @Test func byABrain() async {
        let a = await go("set the mood for a film", [#"{"do":"shortcut","name":"Movietime","sure":"yes","heard":"yes"}"# + "\n" + #"{"do":"done"}"#]); #expect(a.did == ["Movietime"] && a.asked == ["Run the shortcut “Movietime”"])
        let b = await go("set the mood for a film", [#"{"do":"shortcut","rule":"always","name":"Log Water","heard":"yes"}"#]); #expect(b.did.isEmpty)
    }
}

@Suite struct ShortcutsDoor {
    private func door(_ s: String) -> Door? { URL(string: s).flatMap { Door($0) } }
    @Test func opens() {
        #expect(door("terppilot://ask?text=open%20mail") == .ask("open mail") && door("TerpPilot://listen") == .listen && door("terppilot://ask") == .ask(""))
        #expect(door("terppilot://ask?text=a%0Ab%E2%80%AEc%00") == .ask("a bc"))          // new lines, and a sign that turns the writing around
    }
    @Test(arguments: ["terppilot://run?text=x", "https://ask?text=x", "terppilot://", "terppilot://ask/now?text=x", "terppilot://listen/x"]) func stays(_ s: String) { #expect(door(s) == nil) }
    @Test func neverTooLong() { #expect(door("terppilot://ask?text=" + String(repeating: "a", count: 1001)) == nil) }
}

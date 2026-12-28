import AppKit
import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

// The real mouse and keys, pictures, playing, and commands.

private final class Notes: @unchecked Sendable { private let lock = NSLock(); private var a: [String] = []; var all: [String] { lock.withLock { a } }; func add(_ s: String) { lock.withLock { a.append(s) } } }
private let room = CGRect(x: 100, y: 200, width: 800, height: 600)
private func see(_ words: [(String, Double, Double)], _ shade: UInt8 = 0) -> Sight { Sight(image: Data([1]), lines: words.map { Sight.Line($0.0, CGRect(x: room.minX + $0.1 / 1000 * room.width - 30, y: room.minY + $0.2 / 1000 * room.height - 10, width: 60, height: 20)) }, frame: room, small: [shade, shade]) }
private func blank() -> Fake { let s = Fake([]); s.app = "Chess"; s.bundle = "test.chess"; s.title = "Game"; s.place = room; return s }

@Suite struct Places {
    private func touch(_ j: String, _ g: Sight? = see([]), _ now: CGRect = room) throws -> Touch { try Pilot.touch(Step.parse(j)!, g, now) }
    @Test func count() throws {
        #expect(try touch(#"{"do":"point","x":500,"y":250}"#) == .click(CGPoint(x: 500, y: 350), right: false, times: 1, seconds: 0.05))
        #expect(try touch(#"{"do":"point","at":[0,1000],"how":"double"}"#) == .click(CGPoint(x: 100, y: 800), right: false, times: 2, seconds: 0.05))
        #expect(try touch(#"{"do":"point","x":500,"y":250}"#, see([]), room.offsetBy(dx: 40, dy: 0)) == .click(CGPoint(x: 540, y: 350), right: false, times: 1, seconds: 0.05))          // the window was moved meanwhile
        #expect(try touch(#"{"do":"drag","from":[0,0],"to":[1000,1000]}"#).places == [CGPoint(x: 100, y: 200), CGPoint(x: 900, y: 800)])
        #expect(try touch(#"{"do":"drag","path":[[0,0],[500,0],[500,500]],"seconds":2}"#).places.count == 3)
        #expect(try touch(#"{"do":"hold","keys":"W + shift","seconds":2}"#) == .hold(["w", "shift"], seconds: 2))
    }
    @Test(arguments: [#"{"do":"point","x":1200,"y":10}"#, #"{"do":"point"}"#, #"{"do":"point","x":5,"y":5,"how":"lick"}"#, #"{"do":"drag","from":[1,1]}"#, #"{"do":"hold","keys":"warp"}"#, #"{"do":"hold","keys":""}"#]) func nonsense(_ j: String) { #expect(throws: Trouble.self) { try touch(j) } }
    @Test func notWithoutLooking() {
        #expect(throws: Trouble.self) { try touch(#"{"do":"point","x":5,"y":5}"#, nil) }
        #expect(throws: Trouble.self) { try touch(#"{"do":"point","x":5,"y":5}"#, see([]), CGRect(x: 0, y: 0, width: 400, height: 600)) }          // another size
    }
}

@Suite struct WhatIsThere {
    @Test(arguments: ["Buy hints", "the Buy button", "Place order", "Delete account", "Send gift", "Send", "Move to Trash", "Reply"]) func inAGame(_ t: String) { #expect(Gate.reach([t], on: "", playing: true) != nil && Gate.reach([], on: t, playing: true) != nil) }
    @Test(arguments: ["Attack", "Call", "Run", "Trade", "Block", "Leave the cave", "New game", "7", "Discard"]) func aMove(_ t: String) { #expect(Gate.reach([t], on: t, playing: true) == nil) }
    @Test(arguments: ["Proceed to Checkout", "Confirm Purchase", "Save and Send", "Yes, Delete Account", "Cancel Delete", "Place your order right now"]) func whereverItStands(_ t: String) { #expect(Gate.reach([t], on: "blue button", playing: false) != nil) }
    @Test(arguments: ["100 Gems ($9.99)", "4,99 €", "Kaufen", "購入", "Delete my account", "Reset your progress"]) func shops(_ t: String) { #expect(Gate.reach([t], on: "", playing: true) != nil) }
    @Test func anOkInADialog() { #expect(Gate.reach(["OK"], on: "OK", playing: false, dialog: ["This will permanently erase the disk"]) != nil && Gate.reach(["Cancel"], on: "Cancel", playing: false, dialog: ["This will permanently erase the disk"]) == nil) }
    @Test func commandsAreShownAsTheyRun() { #expect(Gate.grave(Step(["do": "run", "command": "# tidy up\nrm -rf x"])) == "Run this command:\n# tidy up\nrm -rf x\n" + Gate.printed) }
    @Test func elsewhere() {
        #expect(Gate.reach([], on: "the send icon", playing: false) != nil && Gate.reach(["Post"], on: "blue button", playing: false) != nil && Gate.reach([], on: "a post button", playing: false) != nil)
        #expect(Gate.reach(["Pencil"], on: "the red pencil", playing: false) == nil)
    }
    @Test func commands() {
        #expect(Gate.grave(Step(["do": "run", "command": "ls\nrm x"]))?.contains("rm x") == true)
        for a in ["restart", "Shut Down", "log out", "empty trash", "wifi off", "sleep"] { #expect(Gate.grave(Step(["do": "pc", "act": a])) != nil, "\(a)") }
        #expect(Gate.grave(Step(["do": "pc", "act": "louder"])) == nil)
    }
}

@Suite(.serialized) struct RealKeys {
    private func made(_ t: Touch, stopAfter: Int? = nil) -> [CGEvent] {
        let old = Fingers.post; defer { Fingers.post = old }
        var all: [CGEvent] = []; Fingers.post = { all.append($0.copy()!) }
        try? Fingers.do(t) { if let n = stopAfter, all.count >= n { throw Halt() } }
        return all
    }
    @Test func stopBetweenHoverAndPressAndAfterMouseDown() throws {
        let old = Fingers.post
        defer { Fingers.post = old }
        let start = CGPoint(x: 130, y: 110)
        for stopAfter in [0, 1, 2, 3] {
            var events: [CGEvent] = []
            Fingers.post = { events.append($0.copy()!) }
            do {
                try Fingers.fallbackClick(at: .zero, from: start) {
                    if events.count >= stopAfter { throw Halt() }
                }
            } catch is Halt { #expect(stopAfter < 2) }
            let posts = events.map(\.type)
            if stopAfter == 0 { #expect(posts.isEmpty) }
            else if stopAfter == 1 { #expect(posts == [.mouseMoved, .mouseMoved]) }
            else { #expect(posts == [.mouseMoved, .leftMouseDown, .leftMouseUp, .mouseMoved]) }
            if !events.isEmpty { #expect(events.last?.location == start) }
            #expect(events.allSatisfy { $0.getIntegerValueField(.eventSourceUserData) == Fingers.mark })
        }
    }
    @Test func everythingComesUpAgain() {
        for (t, stop) in [(Touch.hold(["w", "shift"], seconds: 5), 2), (.click(.zero, right: false, times: 1, seconds: 5), 3), (.drag([.zero, CGPoint(x: 90, y: 0)], seconds: 5, right: false), 6), (.hold(["shift", "w"], seconds: 5), 1)] {
            let all = made(t, stopAfter: stop)
            func count(_ k: CGEventType) -> Int { all.filter { $0.type == k }.count }
            #expect(count(.keyDown) == count(.keyUp) && count(.leftMouseDown) == count(.leftMouseUp), "\(t)")
            #expect(all.filter { $0.type == CGEventType.flagsChanged }.last?.flags.contains(.maskShift) != true)
            #expect(all.allSatisfy { $0.getIntegerValueField(.eventSourceUserData) == Fingers.mark })
        }
    }
    /// What the helper would let go of if Terp ended after so many events.
    @Test func theHelperKnowsWhatIsDown() {
        func down(_ t: Touch, _ n: Int) -> [String] { var h = Grip.Held(); made(t).prefix(n).compactMap(Grip.line).forEach { h.hear($0) }; return h.keys }
        #expect(down(.hold(["w", "shift"], seconds: 0.05), 1) == ["k56"] && down(.hold(["w", "shift"], seconds: 0.05), 2) == ["k56", "k13"] && down(.hold(["w", "shift"], seconds: 0.05), 99) == [])
        #expect(down(.click(.zero, right: true, times: 1, seconds: 0), 3) == ["b1"] && down(.click(.zero, right: true, times: 1, seconds: 0), 99) == [] && down(.drag([.zero, CGPoint(x: 9, y: 9)], seconds: 0.1, right: false), 4) == ["b0"])
        var h = Grip.Held(); ["+k56", "+k13", "+b0", "junk", "+"].forEach { h.hear($0) }
        #expect(h.release.map(\.type) == [.leftMouseUp, .keyUp, .flagsChanged] && h.release.allSatisfy { !$0.flags.contains(.maskShift) })
    }
    @Test func shiftIsHeldBeside() {
        let all = made(.hold(["w", "shift"], seconds: 0.05)); #expect(all.map(\.type) == [.flagsChanged, .keyDown, .keyUp, .flagsChanged]); #expect(all[1].flags.contains(.maskShift))
    }
    @Test func twiceIsDouble() { #expect(made(.click(.zero, right: true, times: 2, seconds: 0)).filter { $0.type == .rightMouseDown }.map { $0.getIntegerValueField(.mouseEventClickState) } == [1, 2]) }
    @Test func turning() { let all = made(.turn(dx: 100, dy: -30)); #expect(all.map { $0.getIntegerValueField(.mouseEventDeltaX) }.reduce(0, +) == 100 && all.map { $0.getIntegerValueField(.mouseEventDeltaY) }.reduce(0, +) == -30) }
    @Test func names() { #expect(Fingers.keys("ArrowLeft") == ["left"] && Fingers.keys("space") == ["space"] && Fingers.keys("Enter") == ["return"] && Fingers.keys("w a s d q e") == nil) }
}

@Suite struct PlannedTyping {
    private func fields() -> Fake {
        // The field names, contents and window are identical. Only the control IDs differ.
        let s = Fake([Row(id: 1, kind: .field, label: "Note"), Row(id: 2, kind: .field, label: "Note"),
                      Row(id: 3, kind: .button, label: "Preview"), Row(id: 4, kind: .text, label: "Before planning")])
        s.at = 1
        return s
    }

    private final class DuringPlan: Brain, @unchecked Sendable {
        let name = "fixture", room = 48_000, sees = false
        let script: Script, change: () -> Void
        init(_ lines: [String], change: @escaping () -> Void) { script = Script(lines); self.change = change }
        func ask(_ text: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String {
            if script.asked.isEmpty { change() }   // the prompt is fixed, no step has arrived yet
            return try await script.ask(text, picture: picture, onText: onText)
        }
        func stop() {}
        func fresh() {}
    }

    private let write = #"{"do":"type","text":"Orchid"}"#
    private let clarify = #"{"do":"ask","say":"Which note?"}"#
    private let goal = "Put Orchid where the cursor is"

    @Test func changedOrUnknownFocusDropsTheWholeAnswerAndLooksAgain() async {
        let changes: [(Int?, Int?)] = [(1, 2), (1, nil), (nil, 2), (nil, nil)]
        for (before, after) in changes {
            let s = fields()
            s.at = before
            let b = DuringPlan([write + "\n" + #"{"do":"click","id":3}"#, clarify]) {
                s.at = after
                s.onRead = { $0.rows[3].label = "Fresh observation" }
            }
            let p = Pilot(desktop: Desk(s), services: nil, planner: { b }, thinker: { _ in b })
            let result = await p.run(goal)
            #expect(s.did.isEmpty && s.at == after)
            #expect(result?.status == .ask && b.script.asked.count == 2)
            #expect(b.script.asked.first?.contains("Before planning") == true)
            #expect(b.script.asked.last?.contains("Fresh observation") == true)
        }
    }

    @Test func aNewLookCannotAuthorizeARetryInTheOtherField() async {
        let s = fields()
        let b = DuringPlan([write, write + "\n" + clarify]) { s.at = 2 }
        let p = Pilot(desktop: Desk(s), services: nil, planner: { b }, thinker: { _ in b })
        let result = await p.run(goal)
        #expect(s.did.isEmpty && s.at == 2 && b.script.asked.count == 2)
        #expect(result?.status == .ask)
    }

    @Test func aPageChangeRevokesEvenTheSameFieldNumber() async {
        let s = fields()
        s.isBrowser = true; s.url = "https://notes.example/first"
        let b = DuringPlan([write, clarify]) { s.url = "https://notes.example/second" }
        let p = Pilot(desktop: Desk(s), services: nil, planner: { b }, thinker: { _ in b })
        let result = await p.run(goal)
        #expect(s.did.isEmpty && b.script.asked.count == 2 && result?.status == .ask)
    }

    @Test func unchangedFieldWritesOnce() async {
        let s = fields(), (p, b) = pilot(Desk(s), [write + "\n" + clarify])
        _ = await p.run(goal)
        #expect(s.did == ["type Orchid"] && s.at == 1 && b.asked.count == 1)
    }

    @Test(arguments: [false, true]) func approvalBelongsToOneField(_ moved: Bool) async {
        let s = fields(), questions = Notes()
        s.bundle = "com.apple.Terminal"
        let (p, b) = pilot(Desk(s), [write + "\n" + clarify, clarify])
        p.approve = { question in
            questions.add(question)
            if moved { s.at = 2 }
            return true
        }
        _ = await p.run(goal)
        #expect(questions.all.count == 1)
        #expect(s.did == (moved ? [] : ["type Orchid"]))
        #expect(b.asked.count == (moved ? 2 : 1))
    }
}

@Suite struct ButtonLocations {
    @Test(arguments: ["click", "point"])
    func gameModeStillChecksSecondaryActions(_ action: String) async {
        let s = blank(), n = Notes()
        s.rows = [Row(id: 1, kind: .button, label: "Options", hint: "Delete account",
                      frame: CGRect(x: room.midX - 20, y: room.midY - 10, width: 40, height: 20))]
        let command = action == "click" ? #"{"do":"click","id":1,"on":"Options"}"#
                                        : #"{"do":"point","x":500,"y":500,"on":"Options"}"#
        let (p, _) = pilot(Desk(s), [#"{"do":"play","goal":"win"}"#, command])
        p.sight = { _ in see([("Options", 500, 500)]) }
        p.approve = { n.add($0); return false }
        _ = await p.run("play this game for me")
        #expect(n.all.first?.contains("Delete account") == true)
        #expect(s.touched.isEmpty && s.did.isEmpty)
    }

    @Test func picturesDistinguishEndingAPlanFromBackingOut() {
        let s = blank()
        s.dialog = ["Cancel subscription?"]
        s.rows = [Row(id: 1, kind: .button, label: "Cancel"),
                  Row(id: 2, kind: .button, label: "Cancel subscription")]
        for play in [false, true] {
            #expect(Gate.reach(["Cancel"], on: "Cancel", playing: play, dialog: s.dialog, in: s) == nil)
            #expect(Gate.reach(["Cancel subscription"], on: "Options", playing: play) != nil)
        }
        s.rows[1].label = "Keep subscription"
        s.dialog = ["Review your subscription"]
        for play in [false, true] {
            #expect(Gate.reach(["Cancel"], on: "Cancel", playing: play, dialog: s.dialog, in: s) != nil)
        }
    }

    @Test func explicitRefusalAlsoCoversPictureClicks() async {
        let s = blank()
        s.rows = [Row(id: 1, kind: .button, label: "Options", hint: "Delete note",
                      frame: CGRect(x: room.midX - 20, y: room.midY - 10, width: 40, height: 20))]
        let (p, _) = pilot(Desk(s), [#"{"do":"point","x":500,"y":500,"on":"Options"}"#])
        p.sight = { _ in see([("Options", 500, 500)]) }
        var asked = false
        p.approve = { _ in asked = true; return true }
        _ = await p.run("Review it but don’t delete it", direct: true)
        #expect(!asked && s.touched.isEmpty)
    }
}

@Suite struct ByPicture {
    private final class Receipt: Brain, @unchecked Sendable {
        let name = "fixture", room = 48_000, sees: Bool
        var words = "", image: Data?
        init(sees: Bool) { self.sees = sees }
        func ask(_ text: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String {
            words = text; image = picture
            let answer = #"{"do":"fail","say":"No drawing tools."}"#
            onText(answer + "\n"); return answer
        }
        func stop() {}
        func fresh() {}
    }

    @Test(arguments: [false, true], [false, true]) func localWordsAndSharedPictures(_ pictures: Bool, _ sees: Bool) async {
        let b = Receipt(sees: sees)
        let p = Pilot(desktop: Desk(blank()), services: nil, planner: { b }, thinker: { _ in b })
        p.sight = { _ in
            var view = see([("Lamp off", 500, 500)])
            if !pictures { view.image = nil }
            return view
        }
        _ = await p.run("draw a cat")
        #expect(b.words.contains("Lamp off"))
        #expect(b.image == (pictures && sees ? Data([1]) : nil))
    }

    @Test func looksPressesAndProves() async {
        let s = blank(); var on = false; s.onTouch = { _, _ in on = true }
        let (p, b) = pilot(Desk(s), [#"{"do":"point","x":500,"y":500,"on":"the lamp"}"# + "\n" + #"{"do":"done","expect":[{"shows":"Lamp on"}],"say":"The lamp is on."}"#])
        p.sight = { _ in see([(on ? "Lamp on" : "Lamp off", 500, 500)], on ? 200 : 0) }
        let o = await p.run("switch on the lamp")
        #expect(o?.status == .done && s.touched.count == 1 && b.asked[0].contains(#""Lamp off" at 500,500"#))          // a window that tells nothing is looked at without being asked to
    }
    @Test func nothingChanged() async {
        let s = blank(), l = #"{"do":"point","x":500,"y":500,"on":"the lamp"}"# + "\n" + #"{"do":"done","expect":[{"changed":0}]}"#, (p, _) = pilot(Desk(s), [l, l, l, l])
        p.sight = { _ in see([("Lamp", 500, 500)]) }; let o = await p.run("switch on the lamp"); #expect(o?.status == .unproven)
    }
    @Test func asksAndDropsAYesThatCameTooLate() async {
        for changes in [false, true] {
            let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"point","x":500,"y":500,"on":"button"}"#]), n = Notes()
            p.sight = { _ in see([(n.all.isEmpty || !changes ? "Delete" : "Buy", 500, 500)]) }; p.approve = { n.add($0); return true }
            _ = await p.run("clean this up"); #expect(n.all.first == "Delete" && s.touched.isEmpty == changes)
        }
    }
    /// The switches that say what Terp may do are there. A place or a held key is no way around the question.
    @Test(arguments: [#"{"do":"point","x":500,"y":500,"on":"Pictures of windows"}"#, #"{"do":"drag","from":[500,500],"to":[520,500],"on":"Pictures of windows"}"#, #"{"do":"hold","keys":"space"}"#], [false, true]) func itsOwnWindowAsks(_ j: String, _ play: Bool) async {
        for (bundle, yes) in [("com.onlyterp.TerpPilot", false), ("com.onlyterp.TerpPilot", true), ("test.chess", false)] {
            let s = blank(), n = Notes(), lines = (play ? [#"{"do":"play","goal":"win"}"#] : []) + [j, j]; s.bundle = bundle
            let (p, _) = pilot(Desk(s), lines); p.sight = { _ in see([("Pictures of windows", 500, 500)]) }; p.approve = { n.add($0); return yes }
            _ = await p.run(play ? "play this game for me" : "switch on the pictures")
            if bundle == "test.chess" { #expect(!s.touched.isEmpty && n.all.isEmpty) }
            else { #expect(n.all.first?.contains("in my own window") == true); #expect(s.touched.isEmpty == !yes) }
        }
    }
    @Test func theUserSaidNotTo() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"point","x":500,"y":500,"on":"Send"}"#]); p.sight = { _ in see([("Send", 500, 500)]) }; p.approve = { _ in true }
        _ = await p.run("draw a cat but don't send it"); #expect(s.touched.isEmpty)
    }
    @Test func aMovedWindowIsStillRead() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"see"}"#, #"{"do":"point","x":500,"y":500,"on":"button"}"#]), n = Notes(); p.sight = { _ in let g = see([("Delete", 500, 500)]); s.place = room.offsetBy(dx: 300, dy: 90); return g }; p.approve = { n.add($0); return false }
        _ = await p.run("clean this up"); #expect(n.all == ["Delete"] && s.touched.isEmpty)
    }
    @Test func aMissIsNoSuccess() async {
        for check in [#"{"changed":0}"#, #"{"gone":"Lamp"}"#] {
            let s = Fake(form); s.place = room; let l = #"{"do":"point","x":500,"y":500,"on":"the lamp"}"# + "\n" + #"{"do":"done","expect":["# + check + "]}", (p, _) = pilot(Desk(s), [#"{"do":"see"}"#, l, l, l, l, l])
            p.sight = { _ in see([("Lamp", 500, 500)]) }; let o = await p.run("switch on the lamp"); #expect(o?.status != .done, "\(check)")
        }
    }
    @Test func notSentWithKeysEither() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"hold","keys":"return"}"#]); p.sight = { _ in see([]) }; p.approve = { _ in true }; _ = await p.run("write hello but don't send it"); #expect(s.touched.isEmpty)
        let t = blank(), (q, _) = pilot(Desk(t), [#"{"do":"point","x":500,"y":500,"on":"the blue button"}"#]); q.sight = { _ in see([("Send", 500, 500)]) }; q.approve = { _ in true }; _ = await q.run("write hello but don't send it"); #expect(t.touched.isEmpty)
    }
    @Test func withoutPermission() async {
        let s = blank(), (p, b) = pilot(Desk(s), [#"{"do":"see"}"#, #"{"do":"fail","say":"Switch it on."}"#]); let o = await p.run("draw a cat"); #expect(o?.status == .fail && b.asked.last?.contains("Screen Recording") == true)
        #expect(b.asked.last?.contains("window visibility") == true && b.asked.last?.contains("Pictures of windows") == false)
    }
    @Test func keysAreJudgedAsAlways() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"hold","keys":"cmd+q"}"#]), n = Notes(); p.sight = { _ in see([]) }; p.approve = { n.add($0); return false }
        let o = await p.run("make it go away"); #expect(o?.status == .declined && s.touched.isEmpty && n.all.count == 1)
    }
    @Test func aWatchIsEnough() async {
        for end in ["", "\n" + #"{"do":"look"}"#, "\n" + #"{"do":"see"}"#] { let s = Fake(form), (p, b) = pilot(Desk(s), [#"{"do":"watch","shows":"Order shipped"}"# + end]); let o = await p.run("tell me when the order is shipped"); #expect(o?.status == .done && b.asked.count == 1, "\(end)") }
    }
    @Test func laterMeansNotNow() async { let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"run","command":"ls"}"#, #"{"do":"hold","keys":"w"}"#, #"{"do":"ask","say":"What?"}"#]); p.sight = { _ in see([]) }; _ = await p.run("tell me when the download is finished"); #expect(s.touched.isEmpty) }
}

@Suite struct Playing {
    private let go = #"{"do":"play","how":"win"}"#
    private let previousGame: [(String, Double, Double)] = [
        ("Previous game", 950, 60), ("23. Rxd8+ Kxd8", 950, 220), ("1-0", 950, 130)
    ]

    @Test func aCounterCannotGiveUsTheOpponentsTurn() {
        func frame(_ n: Int, _ turn: String? = nil, x: Double = 300) -> Sight {
            var lines: [(String, Double, Double)] = []
            if let turn { lines.append((turn, 300, 100)) }
            lines.append(("Move \(n)", x, 150))
            return see(lines + previousGame)
        }
        var anchor = ChessMatch.Board(frame(2, "Your turn"), [])
        let opponent = ChessMatch.Board(frame(3, "Opponent’s turn"), [], tracking: anchor)
        #expect(opponent.waiting && opponent.advanced(from: anchor))
        anchor.rememberHistory(opponent)
        var progress = GameProgress(at: .zero, initial: [])
        for elapsed in 1...26 {
            let quiet = ChessMatch.Board(frame(3), [], tracking: anchor)
            let moved = quiet.advanced(from: opponent)
            let result = progress.observed(quiet.localResults(replacing: anchor), moved: moved, at: .seconds(elapsed))
            #expect(quiet.waiting && !quiet.lostTurn && !moved && result == nil)
            anchor.rememberHistory(quiet)
        }
        #expect(!progress.idle(at: .seconds(26)) && progress.idle(at: .seconds(3600)))
        for suspect in [frame(2), frame(23), frame(3, x: 910)] {
            let changed = ChessMatch.Board(suspect, [], tracking: anchor)
            #expect(changed.lostTurn && !changed.advanced(from: opponent))
        }
        let advanced = ChessMatch.Board(frame(4), [], tracking: anchor)
        #expect(advanced.advanced(from: opponent) && !advanced.lostTurn && !advanced.waiting)
        let ours = ChessMatch.Board(frame(3, "Your turn"), [], tracking: anchor)
        anchor.rememberHistory(ours)
        #expect(!ours.waiting && !ChessMatch.Board(frame(3), [], tracking: anchor).waiting)
        let plain = ChessMatch.Board(frame(3), [])
        #expect(!plain.waiting && ChessMatch.Board(frame(4), [], tracking: plain).advanced(from: plain))
    }

    @Test func aVerifiedReplyCanCompleteTheSameMoveNumber() {
        let counter = ("Move 3", 300.0, 150.0)
        let start = see([("Opponent’s turn", 300, 100), counter, ("3. Bb5", 300, 220)] + previousGame)
        let replied = see([counter, ("3. Bb5 a6", 300, 220)] + previousGame)
        let opponent = ChessMatch.Board(start, [], side: "white")
        let ours = ChessMatch.Board(replied, [], tracking: opponent)
        #expect(ours.advanced(from: opponent) && !ours.waiting && !ours.lostTurn)
        let unbound = ChessMatch.Board(see([counter, ("3... a6", 300, 220)] + previousGame), [], tracking: opponent)
        #expect(unbound.waiting && !unbound.advanced(from: opponent))
        let otherSide = ChessMatch.Board(start, [], side: "black")
        #expect(ChessMatch.Board(replied, [], tracking: otherSide).waiting)
    }

    @Test func aPartialReplyDoesNotReplaceTheMoveItMustFollow() {
        let counter = ("Move 3", 300.0, 150.0)
        var anchor = ChessMatch.Board(see([("Your turn", 300, 100), ("2. Nf3 Nc6", 300, 220)] + previousGame), [], side: "white")
        let opponent = ChessMatch.Board(see([("Opponent’s turn", 300, 100), counter, ("3. Bb5", 300, 220)] + previousGame), [], tracking: anchor)
        anchor.rememberHistory(opponent)
        func read(_ line: String, x: Double = 300) -> ChessMatch.Board {
            ChessMatch.Board(see([("Move 3", x, 150), (line, 300, 220)] + previousGame), [], tracking: anchor)
        }
        let partial = read("3... a6")
        #expect(partial.waiting && !partial.lostTurn && !partial.advanced(from: opponent))
        anchor.rememberHistory(partial)
        #expect(read("3. Bc4 a6").waiting)
        #expect(read("3. Bb5 b6").lostTurn)
        let reflow = ChessMatch.Board(see([counter, ("23. Rxd8+ Kxd8", 300, 220)]), [], tracking: anchor)
        #expect(reflow.lostTurn)
        let full = read("3. Bb5 a6")
        #expect(!full.waiting && !full.lostTurn && full.advanced(from: opponent))
        anchor.rememberHistory(full)
        let checked = read("3. Bb5 a6")
        #expect(!checked.waiting && !checked.lostTurn && !checked.advanced(from: full))
        #expect(read("3... a6").waiting)
        #expect(read("3. Bb5 a6", x: 950).lostTurn)
    }

    @Test(arguments: ["missing", "one ply late", "black"])
    func aDelayedLeadMustBeReadBeforeTheReply(_ mode: String) {
        let black = mode == "black"
        let counter = ("Move 3", 300.0, 150.0)
        var initial = [("Opponent’s turn", 300.0, 100.0), counter]
        if mode != "missing" { initial.append((black ? "3. Bb5" : "2. Nf3 Nc6", 300, 220)) }
        var anchor = ChessMatch.Board(see(initial + previousGame), [], side: black ? "black" : "white")
        let lead = black ? "3. Bb5 a6" : "3. Bb5"
        let partial = black ? "4. Ba4" : "3... a6"
        let pair = black ? "3. Bb5 a6 4. Ba4" : "3. Bb5 a6"
        func read(_ history: String, labelled: Bool = false) -> ChessMatch.Board {
            var lines = [counter, (history, 300.0, 220.0)]
            if labelled { lines.append(("Opponent’s turn", 300, 100)) }
            return ChessMatch.Board(see(lines + previousGame), [], tracking: anchor)
        }
        #expect(read(pair).waiting)
        let ours = read(lead)
        #expect(ours.waiting && !ours.lostTurn && !ours.advanced(from: anchor))
        anchor.rememberHistory(ours)
        let incomplete = read(partial)
        #expect(incomplete.waiting && !incomplete.lostTurn)
        anchor.rememberHistory(incomplete)
        let relabelled = read(partial, labelled: true)
        #expect(relabelled.waiting && !relabelled.lostTurn)
        anchor.rememberHistory(relabelled)
        let competing = black ? "3. Bb5 b6 4. Ba4" : "3. Bc4 a6"
        let changed = read(competing, labelled: true)
        anchor.rememberHistory(changed)
        #expect(read(competing).waiting)
        let verified = read(pair)
        #expect(!verified.waiting && !verified.lostTurn)
        anchor.rememberHistory(verified)
        let check = read(pair)
        #expect(!check.waiting && !check.lostTurn && !check.advanced(from: verified))
    }

    @Test func aDelayedLeadCannotComeFromAnOldPairOrAnotherBoard() {
        let counter = ("Move 3", 300.0, 150.0)
        let start = [("Opponent’s turn", 300.0, 100.0), counter]
        let old = ChessMatch.Board(see(start + [("2. Nf3", 300, 220)]), [], side: "white")
        let oldPair = ChessMatch.Board(see([counter, ("2. Nf3 Nc6", 300, 220)]), [], tracking: old)
        #expect(oldPair.waiting && !oldPair.advanced(from: old))
        let jumped = ChessMatch.Board(see([counter, ("3. Bb5", 300, 220)]), [], tracking: old)
        #expect(jumped.lostTurn)
        let sidebar = ChessMatch.Board(see(start + [("Previous game", 950, 60), ("3. Bb5", 950, 220)]), [], side: "white")
        let reflow = ChessMatch.Board(see([counter, ("3. Bb5", 300, 220)]), [], tracking: sidebar)
        #expect(reflow.lostTurn)
        let black = ChessMatch.Board(see(start + [("2. Nf3 Nc6", 300, 220)]), [], side: "black")
        let next = ChessMatch.Board(see([counter, ("2. Nf3 Nc6 3. Bb5", 300, 220)]), [], tracking: black)
        #expect(!next.lostTurn && !next.waiting && next.advanced(from: black))
    }

    @Test(arguments: ["white", "black"])
    func readingAnOlderPairTwoWaysDoesNotInvalidateThePinnedMove(_ side: String) {
        let counter = ("Move 3", 300.0, 150.0), turn = ("Opponent’s turn", 300.0, 100.0)
        let white = side == "white"
        let ours = white ? "3. Bb5" : "3. Bb5 a6"
        let reply = white ? "3. Bb5 a6" : "3. Bb5 a6 4. Ba4"
        let wrong = white ? "3. Bc4 a6" : "3. Bb5 b6 4. Ba4"
        let old = [("2. Nf3 Nc6", 300.0, 185.0), ("2. Nf3 Na6", 300.0, 185.0)]
        var anchor = ChessMatch.Board(see([turn, counter, (ours, 300, 220)] + previousGame), [], side: side)
        func read(_ extra: String) -> ChessMatch.Board {
            let now = [counter, (reply, 300, 220), (extra, 300, 220)] + old
            return ChessMatch.Board(see(now + previousGame), [], tracking: anchor)
        }
        let conflict = read(wrong)
        #expect(conflict.lostTurn || conflict.waiting)
        if !white {
            // Black's own move still matches, but it followed another White move.
            let changed = [counter, ("3. Bc4 a6 4. Nc3", 300.0, 220.0)]
            let other = ChessMatch.Board(see(changed + previousGame), [], tracking: anchor)
            #expect(other.lostTurn)
            let cropped = [counter, ("3... a6 4. Ba4", 300.0, 220.0)]
            let same = ChessMatch.Board(see(cropped + previousGame), [], tracking: anchor)
            #expect(!same.lostTurn && !same.waiting)
        }
        let next = read(reply)
        #expect(!next.lostTurn && !next.waiting)
        anchor.rememberHistory(next)
        let final = read(reply)
        #expect(!final.lostTurn && !final.waiting && !final.advanced(from: next))
    }

    @Test(arguments: ["white", "black", "black in two reads"])
    func onlyAnUnbrokenScoreCanCatchUpAtHandoff(_ mode: String) {
        let black = mode != "white"
        let counter = ("Move 3", 300.0, 150.0), turn = ("Opponent’s turn", 300.0, 100.0)
        let old = black ? "2. Nf3 Nc6" : "2. Nf3"
        var anchor = ChessMatch.Board(see([turn, counter, (old, 300, 220)] + previousGame), [], side: black ? "black" : "white")
        func read(_ line: String, labelled: Bool = false) -> ChessMatch.Board {
            var lines = [counter, (line, 300.0, 220.0)]
            if labelled { lines.append(turn) }
            return ChessMatch.Board(see(lines + previousGame), [], tracking: anchor)
        }
        let lead = black ? "2. Nf3 Nc6 3. Bb5 a6" : "2. Nf3 Nc6 3. Bb5"
        let reply = black ? "3. Bb5 a6 4. Ba4" : "3. Bb5 a6"
        let gap = read(black ? "3... a6" : "3. Bb5", labelled: black)
        #expect(gap.lostTurn)
        let changed = read(lead.replacingOccurrences(of: "Nf3", with: "Bc4"), labelled: black)
        #expect(changed.lostTurn)
        if black {
            var unlabelled = anchor
            let silent = read(lead)
            unlabelled.rememberHistory(silent)
            let after = ChessMatch.Board(see([counter, (reply, 300, 220)] + previousGame), [], tracking: unlabelled)
            #expect(silent.waiting && after.waiting)
        }
        if mode == "black in two reads" {
            let intervening = read("3. Bb5", labelled: true)
            #expect(intervening.waiting && !intervening.lostTurn)
            anchor.rememberHistory(intervening)
            #expect(read("3. Bc4 a6", labelled: true).lostTurn)
        }
        let fresh = read(mode == "black in two reads" ? "3... a6" : lead, labelled: black)
        #expect(fresh.waiting && !fresh.lostTurn)
        anchor.rememberHistory(fresh)
        if black { #expect(read("2. Nf3 Nc6 3. Bb5").lostTurn) }
        let full = read(reply)
        #expect(!full.lostTurn && !full.waiting && full.advanced(from: fresh))
        anchor.rememberHistory(full)
        let check = read(reply)
        #expect(!check.waiting && !check.lostTurn && !check.advanced(from: full))
    }

    @Test func matchingOpeningsNeedBothColumnsToStayVisible() {
        let counter = ("Move 1", 300.0, 150.0), lead = ("1. e4", 300.0, 220.0)
        let sidebar = [("Previous game", 950.0, 60.0), ("1. e4", 950.0, 220.0)]
        var anchor = ChessMatch.Board(see([("Opponent’s turn", 300, 100), counter] + sidebar), [], side: "white")
        let slid = ChessMatch.Board(see([counter, lead]), [], tracking: anchor)
        let moved = ChessMatch.Board(see([counter, lead, ("1. e4", 600, 220)]), [], tracking: anchor)
        #expect(slid.lostTurn && moved.lostTurn)
        let both = ChessMatch.Board(see([counter, lead] + sidebar), [], tracking: anchor)
        #expect(both.waiting && !both.lostTurn)
        anchor.rememberHistory(both)
        let reply = ChessMatch.Board(see([counter, ("1. e4 e5", 300, 220)] + sidebar), [], tracking: anchor)
        #expect(!reply.waiting && !reply.lostTurn && reply.advanced(from: both))
    }

    @Test(arguments: ["complete", "partial first", "history late", "score catches up", "changed before input"])
    func aCounterFirstSeenAtHandoffSurvivesThePreInputCheck(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        s.isBrowser = true; s.url = "https://lichess.org/first"
        let (p, brain) = pilot(Desk(s), [go, key, key])
        let sidebar = previousGame, counter = ("Move 3", 300.0, 150.0)
        let fullRead = ["partial first", "history late", "score catches up"].contains(mode) ? 3 : 2
        let opening = mode == "score catches up" ? "2. Nf3" : "2. Nf3 Nc6"
        var reads = 0, captures = 0
        p.sight = { _ in
            captures += 1
            if captures > 10 { p.halt() }
            if s.touched.isEmpty { return see([("Your turn", 300, 100), (opening, 300, 220)] + sidebar, 10) }
            if s.touched.count == 2 { return see([("White won", 300, 100), ("4. Ba4", 300, 220)] + sidebar, 180) }
            reads += 1
            if reads > fullRead + 1 { p.halt() }
            if reads == 1 {
                let line = mode == "history late" || mode == "score catches up" ? opening : "3. Bb5"
                return see([("Opponent’s turn", 300, 100), counter, (line, 300, 220)] + sidebar, 60)
            }
            if reads < fullRead {
                let line = mode == "score catches up" ? "2. Nf3 Nc6 3. Bb5" : mode == "history late" ? "3. Bb5" : "3... a6"
                return see([counter, (line, 300, 220)] + sidebar, 90)
            }
            if reads == fullRead { #expect(brain.asked.count == 2) }
            if reads == fullRead + 1 { #expect(brain.asked.count == 3) }
            let changed = mode == "changed before input" && reads > fullRead
            return see([counter, (changed ? "3. Bc4 a6" : "3. Bb5 a6", 300, 220)] + sidebar, 120)
        }
        let result = await p.run("Play chess as White")
        #expect(brain.asked.count == 3)
        if mode == "changed before input" {
            #expect(result?.status == .stopped && s.touched.count == 1 && reads == fullRead + 2)
        } else {
            #expect(result?.status == .done && result?.say.contains("White won") == true)
            #expect(s.touched.count == 2 && reads == fullRead + 1)
        }
    }

    @Test(arguments: ["resume", "stop", "page changed"])
    func counterOnlyDuringAnOpponentWaitDoesNotAskForAnotherMove(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        s.isBrowser = true; s.url = "https://lichess.org/first"
        let early = [#"{"do":"done","say":"I won."}"#] + Array(repeating: #"{"do":"look"}"#, count: 4)
        let (p, brain) = pilot(Desk(s), [go, key] + early)
        let sidebar = previousGame
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100), ("Move 2", 300, 150)] + sidebar) }
            if s.touched.count == 2 { return see([("White won", 300, 100)] + sidebar, 180) }
            reads += 1
            if reads > 4 { p.halt() }
            if reads == 1 { return see([("Opponent’s turn", 300, 100), ("Move 3", 300, 150)] + sidebar, 50) }
            if reads == 3 {
                if mode == "stop" { p.halt() }
                if mode == "page changed" { s.url = "https://lichess.org/another" }
            }
            if reads == 4 {
                #expect(brain.lines == early)
                brain.lines = [key]
                return see([("Your turn", 300, 100), ("Move 3", 300, 150)] + sidebar, 100)
            }
            return see([("Move 3", 300, 150)] + sidebar, 50)
        }
        let result = await p.run("Play a full game of chess for me")
        if mode == "resume" {
            #expect(result?.status == .done && result?.say.contains("White won") == true)
            #expect(reads == 4 && s.touched.count == 2 && brain.asked.count == 3)
        } else {
            #expect(result?.status == .stopped && reads == 3)
            #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines == early)
        }
    }

    private let choose = #"{"do":"click","id":2}"#, guess = #"{"do":"type","text":"CRANE"}"#
    private func wordGame() -> Fake {
        let s = blank()
        s.app = "Words"; s.bundle = "test.words"
        s.isBrowser = true; s.url = "https://game.example/one"
        s.rows = [Row(id: 1, kind: .field, label: "Player"), Row(id: 2, kind: .field, label: "Guess")]
        s.at = 1
        return s
    }

    @Test(arguments: ["same answer", "next answer", "already focused"])
    func gameTypesInTheVerifiedBox(_ when: String) async {
        let s = wordGame(), done = #"{"do":"done","say":"Finished."}"#
        if when == "same answer" { s.at = nil }
        if when == "already focused" { s.at = 2 }
        s.onPress = { game, row in game.at = row.id }
        let moves = when == "already focused" ? [guess] : when == "same answer" ? [choose + "\n" + guess] : [choose, guess]
        let (p, b) = pilot(Desk(s), [go] + moves + [done])
        p.sight = { _ in see([("Guess", 500, 500)], UInt8(s.did.count * 60)) }
        let result = await p.run("play this game for me")
        #expect(result?.status == .done && b.asked.count == moves.count + 2)
        #expect(s.at == 2 && s.did == (when == "already focused" ? ["type CRANE"] : ["press Guess", "type CRANE"]))
    }

    @Test(arguments: ["stable", "before click", "on click"])
    func gameNameFormNeedsAClickOnTheObservedPage(_ change: String) async {
        let s = wordGame(), start = s.url, form = "https://game.example/name"
        s.at = 2
        s.onTouch = { game, _ in
            game.url = form
            game.rows[1].label = "Player name"       // same ID on a different page
            if change == "before click" { game.at = nil }
        }
        s.onPress = { game, row in
            game.at = row.id
            if change == "on click" { game.url = start }
        }
        // Try typing into the inherited focus first. After a failed click
        // another look must not grant permission to type on the old page.
        let tail = change == "stable" ? [#"{"do":"done","say":"Finished."}"#] : [guess, #"{"do":"ask","say":"Which box?"}"#]
        let (p, b) = pilot(Desk(s), [go, #"{"do":"key","keys":"left"}"#, guess, choose + "\n" + guess] + tail)
        p.emit = {
            if case .touch(_, false) = $0, change == "before click", s.url == form { s.url = start }
        }
        p.sight = { _ in see([(s.rows[1].label, 500, 500)], s.touched.isEmpty ? 0 : 100) }
        let result = await p.run("play this game for me")
        #expect(result?.status == (change == "stable" ? .done : .ask))
        #expect(s.touched.count == 1 && b.asked.count == 4 + tail.count)
        #expect(s.url == (change == "stable" ? form : start))
        if change == "stable" { #expect(s.did == ["press Player name", "type CRANE"]) }
        else { #expect(s.did == (change == "before click" ? [] : ["press Player name"])) }
    }

    @Test(arguments: ["miss", "page on press", "page at dispatch", "focus at dispatch", "next focus", "next page", "stop"])
    func gameCannotRedirectTypingOrRetryElsewhere(_ change: String) async {
        let s = wordGame(), other = "https://game.example/two"
        let first = change.hasPrefix("next") ? choose : choose + "\n" + guess
        let (p, _) = pilot(Desk(s), [go, first, guess, #"{"do":"ask","say":"Which box?"}"#])
        p.emit = {
            if case .touch(_, false) = $0 {
                if change == "page at dispatch" { s.url = other }
                if change == "focus at dispatch" { s.at = nil }
            }
        }
        s.onPress = { [weak p] game, row in
            if change != "miss" { game.at = row.id }
            if change == "page on press" { game.url = other }
            if change == "stop" { p?.halt() }
        }
        p.sight = { _ in
            if !s.pressed.isEmpty {
                if change == "next focus" { s.at = 1 }
                if change == "next page" { s.url = other }
            }
            return see([("Guess", 500, 500)], s.pressed.isEmpty ? 0 : 100)
        }
        let result = await p.run("play this game for me")
        #expect(result?.status == (change == "stop" ? .stopped : .ask))
        #expect(s.did == (change.hasSuffix("at dispatch") ? [] : ["press Guess"]))
    }

    @Test func untilItIsOver() async {
        let s = blank(); var n = 0; s.onTouch = { _, _ in n += 1 }
        let (p, b) = pilot(Desk(s), [go, #"{"do":"note","text":"three presses win"}"# + "\n" + #"{"do":"key","keys":"space"}"#, #"{"do":"point","x":10,"y":10,"on":"Attack"}"# + "\n" + #"{"do":"done","say":"won"}"#, #"{"do":"key","keys":"left"}"#, #"{"do":"done","say":"I won."}"#])
        p.sight = { _ in see([("Score \(n)", 500, 100)], UInt8(n * 40)) }; p.approve = { _ in Issue.record("asked"); return false }
        let o = await p.run("play this game for me")
        #expect(o?.status == .done && o?.say == "I won." && s.touched.count == 3)          // "done" beside a move does not count: first it looks
        #expect(b.asked[2].contains("three presses win") && b.asked[1].contains("You are now playing") && !b.asked[2].contains("You are now playing"))
    }
    @Test func playPastAFalseEnding() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#, done = #"{"do":"done","say":"I won."}"#
        let (p, b) = pilot(Desk(s), [go, key, key, key, done] + Array(repeating: key, count: 6))
        p.sight = { _ in
            let n = s.touched.count
            let line = n == 9 ? "Black won by checkmate" : "Move \(n)"
            return see([(line, 200, 100)], UInt8(20 * n))
        }
        let o = await p.run("Play a game of chess for me")
        #expect(o?.status == .done && o?.say.contains("Black won by checkmate") == true)
        #expect(s.touched.count == 9 && b.asked.count == 11)
        #expect(b.asked[5].contains("no new game result"))
        #expect(b.asked[9].contains("You are now playing"))
    }

    @Test func chessResultNeedsTheBoard() async {
        let s = blank(), done = #"{"do":"done","say":"I won!"}"#
        let (p, b) = pilot(Desk(s), [go] + Array(repeating: done, count: 6))
        p.sight = { _ in see([("Checkmate in 3", 200, 100), ("Previous game 1-0", 200, 300)]) }
        let o = await p.run("Play chess for me")
        #expect(o?.status == .unproven && s.touched.isEmpty && b.asked.count == 5)
    }

    @Test func checkTheOpponentWithoutPrompting() async {
        let s = blank(), (p, brain) = pilot(Desk(s), [go, #"{"do":"key","keys":"left"}"#])
        var waits = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            waits += 1
            return see([(waits == 1 ? "Opponent’s turn" : "Opponent resigned", 200, 100)], 80)
        }
        let o = await p.run("Play chess for me")
        #expect(o?.status == .done && o?.say.contains("resigned") == true)
        #expect(waits == 2 && s.touched.count == 1 && brain.asked.count == 2)
    }

    @Test func resumeOnlyAfterTheOpponentOrStopDuringTheWait() async {
        for stop in [false, true] {
            let s = blank(), key = #"{"do":"key","keys":"left"}"#
            let (p, brain) = pilot(Desk(s), [go, key, key])
            var reads = 0
            p.sight = { _ in
                if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
                if s.touched.count == 2 { return see([("White won", 300, 100)], 160) }
                reads += 1
                if stop && reads == 2 { p.halt() }
                return see([(reads <= 2 ? "Opponent’s turn" : "Your turn", 300, 100)], 80)
            }
            let o = await p.run("Play chess for me")
            #expect(o?.status == (stop ? .stopped : .done))
            #expect(reads == (stop ? 2 : 3))
            #expect(s.touched.count == (stop ? 1 : 2))
            #expect(brain.asked.count == (stop ? 2 : 3))
        }
    }

    @Test func finalScoreCanArriveJustBeforeTheTurnLabelClears() async {
        for final in ["confirmed", "delayed", "punctuation", "moved", "gone", "conflict"] {
            let s = blank(), (p, brain) = pilot(Desk(s), [go, #"{"do":"key","keys":"left"}"#])
            var reads = 0
            p.sight = { _ in
                if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
                reads += 1
                if reads == 1 || final == "conflict" || (final == "delayed" && reads == 2) {
                    return see([(final == "punctuation" ? "Opponent resigned." : "Opponent resigned", 300, 100), ("Opponent’s turn", 300, 105)], 80)
                }
                if final == "gone" { return see([("Your turn", 300, 100)], 80) }
                return see([(final == "punctuation" ? "OPPONENT RESIGNED" : "Opponent resigned", final == "moved" ? 900 : 300, 100)], 80)
            }
            let outcome = await p.run("Play a game of chess for me until I say stop")
            if final == "confirmed" || final == "delayed" || final == "punctuation" {
                #expect(outcome?.status == .done && outcome?.say.contains("resigned") == true)
            } else {
                #expect(outcome?.status == .unproven)
            }
            let expectedReads = (final == "conflict" || final == "delayed") ? 3 : 2
            #expect(s.touched.count == 1 && reads == expectedReads && brain.asked.count == 2)
        }
    }

    @Test func moveNumbersCanAdvanceWithoutDifferentPixels() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go] + Array(repeating: key, count: 9))
        s.rows = [Row(id: 1, kind: .text, label: "Move 0")]
        s.onTouch = { _, _ in
            let n = s.touched.count
            s.rows[0].label = n < 9 ? "Move \(n)" : "White won by checkmate"
        }
        p.sight = { _ in see([("Chess", 790, 200)], 10) }
        let outcome = await p.run("Play chess until I say stop")
        #expect(outcome?.status == .done && outcome?.say.contains("White won") == true)
        #expect(s.touched.count == 9 && brain.asked.count == 10)
    }

    @Test func fullMatchOnly() {
        let d = blank()
        #expect(!ChessMatch.requested("Win or draw", in: d))
        for goal in ["Play chess", "Play a full game of chess and look for good moves", "Play chess and look for strong positional moves", "Play a full game of chess and think a few moves ahead",
                     "Play chess and think through move options", "Play chess and look through three candidate moves each turn",
                     "Play chess to the end", "Play chess until the game is over", "Play chess until I tell you to stop",
                     "Play a full game of chess and play the opening aggressively",
                     "Play a full game of chess and trade queens at the start of the middlegame",
                     "Play chess until checkmate in this game", "Play chess until the end of the game as Black",
                     "Play a full game of chess and look for mate in two",
                     "Play chess until the match is complete",
                     "Play chess until the game has finished",
                     "Play a full game of chess and move your pieces toward the center only if it is safe",
                     "Play chess and give control back to me after checkmate",
                     "Play chess and stop after checkmate. Tell me who won.",
                     "Play chess and stop after checkmate. Then report the result.",
                     "Play chess and give control back after checkmate. Tell me who won.",
                     "Play chess and stop when it ends. Explain your best move.",
                     "Play a full game of chess against the computer, but develop your knights earlier if possible",
                     "Play chess and castle sooner when it is safe",
                     "Play chess until we win or lose, whichever comes first",
                     "Play chess until we win or lose, whichever comes first. Tell me who won.",
                     "Play chess until we win or lose, whichever happens first. Then report the final score.",
                     "Play chess until we win or lose, whichever comes first, then show me the result.",
                     "Play chess until you win or draw, whichever comes first. Please tell me the winner.",
                     "Play chess until you win or draw whichever comes first.",
                     "Play chess against my coach and finish the game",
                     "Play a full game of chess against the computer. Don't coach me.",
                     "Play a full game of chess but please do not coach me.",
                     "Play chess and don't play too aggressively. Don’t coach me.",
                     "Play a full game of chess, but don’t play the game too aggressively",
                     "Play chess and win or draw. Don’t coach me.",
                     "Play chess until we win, or until we lose",
                     "Play chess till you win or till you draw, whichever comes first.",
                     "Play chess and tell me who won when I get back",
                     "Play chess. Report the final score upon my return.",
                     "Play chess. Tell me who won. Explain your best move.",
                     "Play chess until we win or until we draw and tell me the final score",
                     "Play chess. Don’t coach me. Tell me who won.",
                     "Play a full game of chess, but try not to play the game too aggressively",
                     "Play chess and explain your best move. Don’t coach me",
                     "Play a full game of chess. Start with e4, then play it. Explain your best move.",
                     "Play a full game of chess. Explain your best move. Start with e4, then play it.",
                     "Play a full game of chess. Explain your best move. Open with Nf3, and only then play it.",
                     "Play a full game of chess. Explain your best move, and play it safe.",
                     "Play a full game of chess. Recommend the best move and play it every turn.",
                     "Play a full game of chess. On each turn, show me the best move and then make it.",
                     "Play a full game of chess. Find the best move on every turn and play it.",
                     "Play a full game of chess. Don’t show me the best move, just play it.",
                     "Play a full game of chess. Don’t only recommend the best move.",
                     "Play a full game of chess. Don’t just make moves.",
                     "Play a full game of chess. Make your moves once you’ve checked for threats.",
                     "Play a full game of chess. Make your moves once it’s your turn.",
                     "Play chess and win or draw. On each turn, show me the best move and play it.",
                     "Play a full game of chess. Do not explain the best move. Just make it.",
                     "Play a full game of chess. Explain your best move, but don’t play it.",
                     "Play a full game of chess. Don’t move your queen early.",
                     "Play chess and tell me who won, and the final score when I get back. Don’t coach me.",
                     "Play chess. Tell me who won and the final score. Be careful.",
                     "Play chess. Tell me who won. Report the score when I get back.",
                     "Play chess. Report the score when I get back. Be careful. Tell me who won.",
                     "Play chess. Explain your best move when I return. Keep the king safe.",
                     "Play chess till we win or draw, whichever comes first.",
                     "Play chess and hand control back to me after the game ends",
                     "Play chess and pass control to me after stalemate",
                     "Play a full game of chess and leave the rest to me after checkmate",
                     "Play chess and move your knight only if it is safe",
                     "Play chess and use the Queen’s Gambit only if Black responds with d5",
                     "Play a full game of chess and use the Queen's Gambit unless Black plays e5",
                     "Play chess and move the white knight only if it is safe",
                     "Play chess and move the black bishop only if it is safe",
                     "Play chess and try the King's Indian only if White opens with d4",
                     "Play chess and choose the French Defense only if White opens with e4",
                      "Win or draw this chess game",
                      "Play a full game of chess and castle only if it is safe",
                     "Play a full game of chess and keep your king safe until you can castle",
                     "Play a full game of chess and use the Sicilian unless White opens with d4",
                     "Play a full game of chess, watch out for mate in two, and play it safe",
                     "Play a full game of chess and try to reach the end of the opening without losing a pawn",
                     "Play a full game of chess and look for mate in two every turn",
                     "Play chess until I say ‘stop’",
                     "Play chess until the game's over",
                     "Play chess for as long as it takes",
                     "Play chess until you reach the end of this game",
                     "Play a full game of chess and watch out for mate in one",
                     "Play chess until the end of our game", "Play chess until the end of this game please",
                     "Play chess and castle at the end of the opening",
                     "Play a full game of chess and go with the Sicilian Defense for the opening",
                     "Play chess until checkmate, then let me play the next game",
                     "Play a full game of chess and think about your last move before choosing the next one",
                     "Play chess with a plan for the opening", "Play chess and use the Italian opening", "Play chess and stop at checkmate",
                     "Play the full chess game and stop when it ends", "Play the full chess game, then hand control back",
                     "Play a full game of chess, but move your queen only on move 10",
                     "Continue playing chess, then hand control back", "Play a full game of chess and use the Sicilian Defense for the opening",
                     "Play chess and stop at checkmate, and on your fifth move develop a knight",
                     "Play a full game of chess, but on your fifth move develop a knight", "Play chess and on move 8 capture the rook",
                     "Play chess and castle only on move 5", "Play chess and develop the knight only on move 5", "Play a full game of chess and on your fifth move develop a knight",
                     "Play chess and don’t stop after the fifth move", "Play chess and don’t stop on move 3", "Play chess and look for tactics two moves ahead", "Play chess and look for three candidate moves each turn",
                     "Play a full game of chess and compare two candidate moves each turn", "Play chess and evaluate the best three moves each time", "Play chess and plan three moves ahead", "Play chess and don’t stop after twenty-five moves", "Play chess and don’t stop after three turns", "Play chess and think three turns ahead", "Finish this chess game", "Win a game of chess for me", "Play a game of chess and don’t stop after three moves"] {
            #expect(ChessMatch.requested(goal, in: d))
        }
        for goal in ["Play one move of chess", "Play chess for two minutes", "Play chess for twelve moves", "Play chess for a couple of moves", "Play chess for twenty-five moves", "Play chess for three more moves", "Play chess for two full moves",
                     "Play chess and play the opening aggressively, then stop", "Play chess but only play the opening aggressively",
                     "Play a game of chess then let me play the next move",
                     "Play chess and think about your last move but only play two moves",
                     "Play chess for the opening", "Play chess and use the Sicilian Defense for the opening, then stop after six moves",
                     "Play chess, but on your fifth move develop a knight, then pause", "Continue playing chess for one move",
                     "Play chess until you reach the end of the opening and think one move ahead",
                      "Play chess and look for mate in two but get mate in three",
                      "Play chess until you can castle",
                      "Play chess and move your pieces toward the center until Black castles, then leave the rest to me.",
                      "Play chess and castle only if it is safe, then leave the game to me",
                      "Play chess but after castling give control back to me",
                      "Play chess and play the opening aggressively, then I’ll take it from here",
                      "Play chess and give control back to me after opening",
                      "Play chess and give control back to me after checkmate or after move ten",
                      "Play chess and stop after checkmate. Before then if you’re losing.",
                     "Play chess until checkmate, or when I get back. Explain your best move.",
                     "Play chess as my coach and show me the best move",
                     "Play chess as a chess coach and explain the best move",
                     "Play chess and coach me, then show me the best move",
                     "Play chess, show me the best move, then play it",
                     "Play chess, show me the best move, and only then play it.",
                     "Play chess. Show me the best move. After that, please make it.",
                     "Play chess, show me the best move before playing it.",
                     "Play chess and recommend the winning move, then go ahead and execute it.",
                     "Play chess. Start with e4. Show me the best move, think it over, then play that move.",
                     "Play chess and show me the best move, then play the move. Tell me who won.",
                     "Play chess. Explain your best move. Make that move.",
                     "Play chess. Start with e4. Show me the best move and then please play it.",
                     "Play a full game of chess. Recommend the best move and play it once.",
                     "Play chess. Consider the clock every turn. Recommend the best move and play it.",
                     "Play chess. Consider the clock every turn, show me the best move and play it.",
                     "Play chess. Show me the best move and play it. Watch for a fork each turn.",
                     "Play chess. Don’t play it.",
                     "Play a full game of chess. Don’t play it.",
                     "Play a full game of chess. Don’t show me the best move, just play it once.",
                     "Play a full game of chess. Make your moves once.",
                     "Play a full game of chess. Make your moves once you’ve checked for threats but stop after three moves.",
                     "Play a full game of chess. Don’t only recommend the best move. Ask before playing it.",
                     "Play a full game of chess. Explain your best move, but don’t play any moves.",
                     "Explain your best move, but don’t play it.",
                     "Play chess. Show me the best move, but do not play it.",
                     "Play chess. Just recommend the best move.",
                     "Play chess. Recommend the best move, but don’t make any moves.",
                     "Play chess as my coach. Recommend the best move and play it every turn.",
                     "Play chess for two moves. Recommend the best move and play it on each turn.",
                     "Play chess. Don’t show me the best move, just play it until I get back.",
                     "Don’t play a full game of chess. Recommend the best move and play it each turn.",
                     "Play chess. Tell me who won. Stop after five moves. Report the score when I return.",
                     "Play chess until I get back. Report the score when I get back. Be careful.",
                     "Play chess and tell me who won when I return, but stop if I ask.",
                     "Don't play a full game of chess. Don't coach me.",
                     "I don’t want you to play chess. Don’t coach me.",
                     "I do not want you to start a chess game.",
                     "Please don't play the game too aggressively.",
                     "Play chess but don’t play the game until I return.",
                     "Play chess until we win, or until we lose a rook.",
                     "Play chess until we win, or until I get back.",
                     "Play chess when I get back and tell me who won.",
                     "Play chess while I'm away and tell me who won when I get back.",
                     "Try not to play the game of chess. Tell me who won.",
                     "Play chess, but try not to play the game until I return. Don’t coach me.",
                     "Play chess until move 10. Don’t coach me. Tell me who won.",
                     "Play chess and explain your best move, but stop if I return. Don’t coach me.",
                     "Play chess until we win or until we draw a rook. Tell me who won.",
                     "Play chess and tell me who won when I get back, or stop on move five.",
                     "Play chess for two moves. Don't coach me.",
                     "Play chess as my coach. Don't coach me.",
                     "Play chess only if I'm winning. Don't coach me.",
                     "Play chess while I’m away, or until we win or lose, whichever comes first. Tell me who won.",
                     "Play chess while I am away.",
                     "Play chess while we're gone, or till we win or draw, whichever happens first.",
                     "Play chess when I leave and finish by the time I get back.",
                     "Play chess only until I return. Don't coach me.",
                     "Play chess until we win or lose. Stop on my return.",
                     "Play chess when I'm back or until we win or lose, whichever comes first.",
                     "Play chess and stop when it ends, or stop before then",
                     "Play chess until we win or lose, or I come back, whichever comes first",
                     "Play chess until we win or lose, whichever comes first, or before then if I ask",
                     "Play chess until we win or lose or I come back, whichever comes first. Tell me who won.",
                     "Play chess until we win or lose, whichever comes first. Tell me who won, but stop if I come back.",
                     "Play chess until we win or lose, whichever comes first. Tell me who won or stop after move five.",
                     "Play chess until we win or lose, whichever comes first. Tell me who won and play again.",
                     "Play chess and stop when it ends, but earlier if possible",
                     "Play chess, develop your knights earlier if possible, but stop before then if I return",
                     "Play chess and castle sooner when it is safe, then stop after move ten",
                     "Play chess and stop at checkmate. Or once the bus arrives.",
                     "Play chess until the game ends. Earlier if the call starts.",
                     "Play chess until checkmate, or before my meeting.",
                     "Play chess and stop after checkmate. Or sooner if you start losing.",
                      "Play chess and give control back after checkmate. But earlier if my queen falls.",
                      "Play chess and give control back to me after checkmate, or if Black takes my queen",
                      "Play chess and give control back to me after checkmate, but sooner if I’m losing",
                      "Play chess and give control back to me after checkmate, or before then if my queen falls",
                      "Play chess, but hand it over to me after the first turn",
                      "Play chess and pass control to me after Black castles",
                      "Play chess but move only if White is losing",
                      "Play chess, but move your pieces only if your opponent blunders",
                      "Play chess and move a piece only if White plays d4",
                      "Play chess and move the pieces only if White plays d4",
                      "Play chess and move the white knight only if it is safe, then stop",
                      "Play chess and use the Queen’s Gambit unless Black plays e5, but stop after move 3",
                      "Play chess, use the mouse only if it is safe",
                      "Play chess, take your turn only if it is safe",
                      "Play chess only if White opens with d4",
                      "Play chess unless White opens with d4",
                      "Play chess and keep your king safe until you can castle, then stop",
                      "Play chess and castle only if it is safe, but play only while winning",
                      "Play chess and use the Sicilian unless White opens with d4, but stop after move ten",
                      "Play chess and look for a mate in two, then play it immediately",
                      "Play chess, but don’t move unless your opponent blunders",
                      "Play chess, but take control only if White is losing",
                     "Play chess until you spot mate in two",
                      "Play chess and look for a mate in two, then play it",
                      "Play chess but don't keep playing until you reach the end of the game. Leave me a winning position.",
                      "Play chess until the game ends as long as you're winning",
                      "Play chess only while winning",
                      "Play chess until my next meeting",
                      "Play chess unless someone calls",
                      "Play chess and do not play to the end",
                      "Play chess but quit if the position is lost",
                      "Play chess until checkmate in two", "Play chess for mate-in-3", "Play chess and get mate in one",
                      "Play chess until the end of the opening", "Play chess until the end of our game’s opening",
                     "Play chess to the middle of the game", "Play chess until the start of the game",
                     "Play chess through the beginning of the middle game", "Play chess to the end of my opening",
                      "Play chess through the end of the first phase",
                      "Play chess and play the opening aggressively, then I'll play the middlegame",
                      "Play chess but stop and evaluate your last move",
                      "Play chess and stop before the end of the opening",
                      "Play a full game of chess but stop if I take over",
                      "Play chess, I'll finish after ten minutes",
                      "Play chess for the opening and then let me play", "Play chess against the computer for the opening",
                     "Play chess, but on move five castle as your final move", "Play chess then let me finish",
                     "Play chess and stop at checkmate, or after move 10", "Play the opening of this chess game, then stop",
                      "Play chess, open with e4 and stop after it", "Play chess for just the opening",
                      "Play chess and stop before checkmate", "Play chess and stop when the opening is over",
                      "Play chess and move your queen only on move 10, then stop",
                      "Play chess and on your fifth move castle, then stop", "Play chess and on move 5 castle, then please pause",
                      "Play chess, but only on move 5. I’ll play the rest.", "Play chess only on move 5", "Play chess until move 3", "Play chess but stop right on the fifth move", "Play chess until we are on the fifth move",
                      "Play chess, don’t stop at move 5, but only at move 10", "Play chess and pause when you reach move 10", "Play chess and stop on your fifth move", "Play chess and pause on the 3rd move",
                      "Play chess and on your fifth move develop a knight but stop after eight moves", "Play chess through move #13", "Play chess through move 13th", "Play chess until the 22nd move", "Play chess through the fifth move", "Play chess, calculate one move and play it, then stop", "Play chess through move number twelve",
                     "Play chess for just one move in advance", "Play just one move in advance on Lichess", "Play chess and think two moves ahead but stop after five moves", "Play chess for two moves and plan three moves ahead", "Play chess, don’t stop after three moves but stop after eight moves", "How should I play chess?", "Play a chess puzzle", "Play this game", "Continue playing chess for three turns", "Play chess for another turn", "Play chess and stop after one turn", "Open Chess"] {
            #expect(!ChessMatch.requested(goal, in: d))
        }
        d.isBrowser = true; d.url = "https://lichess.org/example"
        #expect(ChessMatch.requested("Win or draw", in: d))
        #expect(!ChessMatch.requested("Win or draw a map", in: d))
        #expect(ChessMatch.requested("Keep playing", in: d))
        #expect(!ChessMatch.requested("Keep playing for the opening", in: d))
        let misleading = ["No checkmate", "Checkmate in 3", "White wins if you play e4", "Draw", "Previous game 1-0", "Can you win?"]
        let view = see(misleading.map { ($0, 1, 1) })
        #expect(ChessMatch.Board(view, [Row(id: 1, kind: .button, label: "Checkmate")]).results.isEmpty)
        #expect(ChessMatch.Board(view, [Row(id: 1, kind: .text, label: "Draw by repetition")]).results == ["Draw by repetition"])
        #expect(!ChessMatch.Board(see([("Opponent's turn", 1, 1), ("Your move", 2, 1)]), []).waiting)
        #expect(!ChessMatch.Board(see([("Opponent's turn", 1, 1), ("Playing White. Your turn. Click a piece.", 2, 1)]), []).waiting)
        #expect(ChessMatch.Board(see([("Opponent's turn", 1, 1), ("Wait for your turn.", 2, 1)]), []).waiting)
    }

    @Test func timingOfTheReportIsSeparateFromPermissionToPlay() {
        #expect(ChessMatch.stopAfterGame("Play chess and stop when it ends."))
        #expect(!ChessMatch.stopAfterGame("Play chess when it ends."))
        #expect(ChessMatch.wantsScore("Play chess. Tell me the final score."))
        #expect(ChessMatch.wantsScore("Play chess. Then report the score when I get back."))
        #expect(!ChessMatch.wantsScore("Play chess. Don't tell me the final score."))
        #expect(!ChessMatch.wantsScore("Play chess. Tell me who won."))
        #expect(ChessMatch.wantsScore("Play chess. Tell me who won and the final score."))
        #expect(ChessMatch.missingWinner("Play chess. Report the score and the winner.", "Game over"))
        #expect(ChessMatch.missingWinner("Play chess and tell me who won when I get back", "Game over: Checkmate"))
        #expect(ChessMatch.missingWinner("Play chess. Don’t coach me. Tell me who won.", "Game over"))
        #expect(ChessMatch.wantsRecap("Play chess and explain your best move. Don’t coach me"))
        #expect(!ChessMatch.wantsRecap("Play chess. Don’t explain your best move. Don’t coach me."))
        for goal in ["Tell me who won, and the final score", "Play chess. Report the score, and the winner.",
                     "Play chess. Tell me the final score. Don’t coach me. Tell me who won."] {
            #expect(ChessMatch.wantsScore(goal))
            #expect(ChessMatch.missingWinner(goal, "Game over"))
            #expect(!ChessMatch.reportOnReturnRequested(goal))
        }
        #expect(ChessMatch.reportOnReturnRequested("Play chess. Tell me who won when I get back."))
        #expect(ChessMatch.reportOnReturnRequested("Play chess. Tell me who won, and the final score, when I get back."))
        #expect(ChessMatch.reportOnReturnRequested("Play chess. Report the score upon my return. Explain your best move."))
        #expect(!ChessMatch.reportOnReturnRequested("Play chess when I get back and tell me who won."))
        #expect(!ChessMatch.reportOnReturnRequested("Play chess. Don’t tell me who won when I get back."))
        #expect(!ChessMatch.wantsScore("Play chess and tell me the final score of yesterday’s game."))
    }

    @Test func eachReportKeepsItsOwnDeliveryTime() {
        let answer = ChessMatch.reports("Play chess. Report the result. Be careful. Explain your best move when I get back.")
        #expect(answer.now.result && !answer.now.recap && answer.later.recap && !answer.later.result)
        let mixed = ChessMatch.reports("Play chess and tell me who won now, then report the score when I get back. Be careful.")
        #expect(mixed.now.winner && !mixed.now.score && !mixed.later.winner && mixed.later.score)
        let together = ChessMatch.reports("Play chess. Report the score and the winner when I return. Be careful.")
        #expect(together.now.isEmpty && together.later.winner && together.later.score)
        let denied = ChessMatch.reports("Play chess. Don't tell me who won. Avoid blunders. Don't report the score when I return.")
        #expect(denied.now.isEmpty && denied.later.isEmpty)
        #expect(!ChessMatch.wantsRecap("Play chess, show me the best move, then play it"))
        #expect(!ChessMatch.wantsRecap("Play chess, show me the best move, and only then play it."))
        #expect(ChessMatch.wantsRecap("Play a full game of chess. Explain your best move. Open with Nf3, and only then play it."))
        #expect(ChessMatch.wantsRecap("Play a full game of chess. Start with e4, then play it. Explain your best move."))
        #expect(!ChessMatch.wantsRecap("Play chess. Start with e4. Show me the best move and then please play it."))
        #expect(!ChessMatch.wantsRecap("Play a full game of chess. Don’t show me the best move, just play it."))
        #expect(!ChessMatch.wantsRecap("Play a full game of chess. On each turn, show me the best move and play it."))
        #expect(ChessMatch.wantsRecap("Play a full game of chess. Explain your best move, but don’t play it."))
        #expect(ChessMatch.wantsRecap("Play a full game of chess. Show me the best move and play it each turn. Explain your final move."))
        #expect(!ChessMatch.wantsScore("Play chess. Report the score of yesterday’s game. Be careful."))
    }

    @Test func gameResultMustReplaceALiveStatus() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 90)]), [])
        let winner = "Black won by checkmate"
        let beside = ChessMatch.Board(see([("1-0", 300, 90), (winner, 900, 800)]), [])
        #expect(!beside.confirms(winner, replacing: turn))
        #expect(!beside.confirms("1-0", replacing: turn))
        let contradictory = ChessMatch.Board(see([(winner, 300, 90), ("Your turn", 300, 100)]), [])
        #expect(!contradictory.confirms(winner, replacing: turn))
        let ended = ChessMatch.Board(see([(winner, 300, 90)]), [])
        #expect(ended.confirms(winner, replacing: turn))
        let clock = ChessMatch.Board(see([("Your turn", 300, 90), ("12:34", 720, 220)], 42), [])
        #expect(!clock.advanced(from: turn))
        let other = ChessMatch.Board(see([("Opponent's turn", 310, 95)], 42), [])
        #expect(other.advanced(from: turn) && !other.advanced(from: other))
        let first = ChessMatch.Board(see([("Your turn", 300, 90), ("Move 3", 100, 800)]), [])
        let chat = ChessMatch.Board(see([("Your turn", 300, 90), ("Move 4", 900, 200)]), [])
        #expect(!chat.advanced(from: first))
        let two = ChessMatch.Board(see([(winner, 300, 90), (winner, 900, 800)]), [])
        #expect(!two.candidate(winner, replacing: turn))
    }

    @Test func aHeaderAndTheActualResultCanShareTheStatusArea() {
        let prior = ChessMatch.Board(see([("Your turn", 300, 90)]), [])
        let ended = ChessMatch.Board(see([("Game over", 300, 90), ("White won by checkmate", 300, 114)]), [])
        #expect(ended.localResults(replacing: prior) == ["White won by checkmate"])
        #expect(ended.confirms("White won by checkmate", replacing: prior))
        let other = ChessMatch.Board(see([("Game over", 300, 90), ("White won", 890, 800)]), [])
        #expect(other.localResults(replacing: prior).isEmpty)
        let conflict = ChessMatch.Board(see([("White won", 300, 90), ("Black won", 300, 110)]), [])
        #expect(conflict.localResults(replacing: prior).isEmpty)
        let checkmate = "Game over: Checkmate"
        let mate = ChessMatch.Board(see([(checkmate, 300, 90), ("White won", 300, 110)]), [])
        #expect(mate.localResults(replacing: prior) == ["White won"])
        for other in ["Stalemate", "Game drawn", "Black won by time"] {
            let mixed = ChessMatch.Board(see([(checkmate, 300, 90), (other, 300, 110)]), [])
            #expect(mixed.localResults(replacing: prior).isEmpty)
        }
        let remote = ChessMatch.Board(see([(checkmate, 300, 90), ("White won", 800, 800)]), [])
        #expect(remote.localResults(replacing: prior).isEmpty)
    }

    @Test func aWinnerOrScoreCannotProveHowTheGameEnded() {
        let mate = "Play chess until checkmate", stale = "Play chess until stalemate"
        #expect(ChessMatch.requested(mate, in: nil) && ChessMatch.requested(stale, in: nil))
        for line in ["White won by timeout", "You won on time", "Your opponent resigned", "White won", "Game over"] {
            #expect(!ChessMatch.winShown(mate, line, score: "1-0"), "\(line)")
        }
        for line in ["Draw by agreement", "Game drawn", "Draw by repetition", "Game over"] {
            #expect(!ChessMatch.winShown(stale, line, score: "1/2-1/2"), "\(line)")
        }
        for line in ["Checkmate!", "Game over: Checkmate", "Checkmate. White won", "White won by checkmate"] {
            #expect(ChessMatch.winShown(mate, line, score: "1-0"), "\(line)")
            #expect(!ChessMatch.winShown(stale, line), "\(line)")
        }
        #expect(ChessMatch.winShown(stale, "Draw by stalemate", score: "1/2-1/2"))
        #expect(ChessMatch.winShown(stale, "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess till we reach checkmate.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and hand control back after stalemate.", "Draw by agreement"))
        #expect(!ChessMatch.winShown("Win this chess game as White until checkmate", "Black won by checkmate"))
        #expect(ChessMatch.winShown("Play chess and avoid stalemate", "White won by timeout"))
    }

    @Test func theCheckmateHeaderMustBelongToTheVerifiedResult() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 100)]), [])
        let line = "White won"
        let mate = ChessMatch.Board(see([("Checkmate", 300, 90), (line, 300, 120)]), [])
        let plain = ChessMatch.Board(see([(line, 300, 120)]), [])
        let aside = ChessMatch.Board(see([("Checkmate", 900, 810), (line, 300, 120)]), [])
        let stale = ChessMatch.Board(see([("Your turn", 300, 100), ("Checkmate", 300, 90)]), [])
        #expect(mate.confirmedEnding(line, replacing: turn, pending: mate) == .checkmate)
        #expect(mate.confirmedEnding(line, replacing: stale) == .unknown)
        #expect(plain.confirmedEnding(line, replacing: turn, pending: mate) == .unknown)
        #expect(mate.confirmedEnding(line, replacing: turn, pending: plain) == .unknown)
        #expect(aside.confirmedEnding(line, replacing: turn) == nil)
    }

    @Test func twoReadingsOfOneWinnerKeepTheLocalMethod() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 100)]), [])
        let line = "White won", full = "Checkmate. White won"
        func board(_ text: String, _ label: String, offset: CGFloat = 0, score: String = "") -> ChessMatch.Board {
            let sight = see([(text, 300, 100), (score, 300, 130)])
            let row = Row(id: 9, kind: .text, label: label, frame: sight.lines[0].at.offsetBy(dx: offset, dy: 0))
            return ChessMatch.Board(sight, [row])
        }
        let both = board(line, full), reversed = board(full, line)
        let stale = ChessMatch.Board(see([("Your turn", 300, 100), ("Checkmate", 300, 90)]), [])
        #expect(both.localResults(replacing: turn) == [line])
        #expect(both.confirmedEnding(line, replacing: turn, pending: reversed) == .checkmate)
        #expect(reversed.confirmedEnding(line, replacing: turn, pending: both) == .checkmate)
        #expect(board(line, line).confirmedEnding(line, replacing: turn, pending: both) == .unknown)
        #expect(both.confirmedEnding(line, replacing: stale) == .unknown)
        #expect(board(line, full, offset: 430).confirmedEnding(line, replacing: turn) == nil)
        #expect(board(line, full, score: "0-1").confirmedEnding(line, replacing: turn) == .unknown)
        for conflict in ["Black won", "White won by timeout", "Stalemate"] {
            #expect(board(full, conflict).localResults(replacing: turn).isEmpty)
        }
    }

    @Test func onlyFactsSharedByBothReadingsCanBeReported() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 100)]), [])
        func result(_ lines: [String]) -> ChessMatch.Board {
            ChessMatch.Board(see(lines.enumerated().map { ($0.element, 300.0, 90.0 + Double($0.offset) * 20) }), [])
        }
        let mate = "Checkmate", white = "White won", combined = "Checkmate. White won"
        let cases: [([String], [String], String, ChessMatch.Ending)] = [
            ([combined], [white], white, .unknown),
            ([white], [combined], white, .unknown),
            (["White won by checkmate!"], [white], white, .unknown),
            ([combined], ["CHECKMATE! WHITE WON!"], combined, .checkmate),
            ([combined], [mate, white], combined, .checkmate),
            ([white, combined], [combined, white], white, .checkmate),
            ([combined, white], [white], white, .unknown),
            ([mate], [mate, white], mate, .checkmate),
            ([white, mate], [mate], mate, .checkmate),
            (["Game over: Checkmate"], [combined], mate, .checkmate),
            ([combined], ["Checkmate!"], mate, .checkmate),
            (["Game over: White won"], [white], "Game over: White won", .unknown)
        ]
        for (before, after, quote, method) in cases {
            let first = result(before), last = result(after)
            let line = first.localResults(replacing: turn).first ?? ""
            let shared = last.sharedResult(line, ending: first.candidateEnding(line, replacing: turn),
                                           replacing: turn, pending: first)
            #expect(shared?.line == quote && shared?.ending == method, "\(before) then \(after)")
        }
        let first = result([combined])
        for after in [["Checkmate. Black won"], [mate, "Black won"], [mate, "White won by timeout"],
                      [mate, white, "Black won"], ["Stalemate"], ["Game over"]] {
            #expect(result(after).sharedResult(combined, ending: .checkmate, replacing: turn, pending: first) == nil)
        }
        let aside = ChessMatch.Board(see([(mate, 300, 90), (white, 860, 830)]), [])
        #expect(aside.sharedResult(mate, ending: .checkmate, replacing: turn, pending: result([mate])) == nil)
        let fading = result([mate, "Your turn"])
        let held = fading.sharedResult(combined, ending: .checkmate, replacing: turn, pending: first)
        #expect(held?.line == mate && fading.hasTurn)
        let last = first.sharedResult(held?.line ?? "", ending: held?.ending ?? .unknown, replacing: turn, pending: first)
        #expect(last?.line == mate && last?.ending == .checkmate)
    }

    @Test func aSparseLastReadCannotEraseADisagreementBetweenEarlierMoves() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 100)]), [])
        let line = "White won"
        func fading(_ opening: String) -> ChessMatch.Board {
            ChessMatch.Board(see([("Your turn", 300, 70), (line, 300, 100),
                                  (opening, 300, 220), ("2. Nf3", 300, 260)]), [], tracking: turn)
        }
        let first = fading("1. e4 e5"), conflict = fading("1. d4 e5")
        let last = ChessMatch.Board(see([(line, 300, 100), ("2. Nf3", 300, 260)]), [], tracking: turn)
        #expect(first.notation == ["1.e4 e5", "2.Nf3"] && conflict.notation == ["1.d4 e5", "2.Nf3"])
        #expect(last.recordedPly == 3 && last.notation.isEmpty)
        let stable = last.sharedResult(line, ending: .unknown, replacing: turn, pending: first,
                                       middle: fading("1. e4 e5"), requirePosition: true)
        #expect(stable?.line == line)
        #expect(last.sharedResult(line, ending: .unknown, replacing: turn, pending: first,
                                  middle: conflict, requirePosition: true) == nil)
    }

    @Test func onlyAFreshScoreBesideTheResultCanContradictIt() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 100)]), [])
        let stale = ChessMatch.Board(see([("Your turn", 300, 100), ("1-0", 300, 145)]), [])
        let line = "Checkmate. Black won"
        let clean = ChessMatch.Board(see([(line, 300, 165)]), [])
        let apart = ChessMatch.Board(see([(line, 300, 165), ("1-0", 300, 35)]), [])
        let close = ChessMatch.Board(see([(line, 300, 165), ("1-0", 300, 145)]), [])
        let bare = ChessMatch.Board(see([("Checkmate", 300, 100), ("1-0", 300, 35)]), [])
        #expect(apart.finalScore(line, replacing: turn) == nil)
        #expect(apart.confirmedEnding(line, replacing: turn, pending: clean) == .checkmate)
        #expect(clean.confirmedEnding(line, replacing: turn, pending: apart) == .checkmate)
        #expect(clean.confirmedEnding("Checkmate", replacing: turn, pending: bare) == .checkmate)
        #expect(close.confirmedEnding(line, replacing: stale, pending: clean) == .checkmate)
        #expect(clean.confirmedEnding(line, replacing: stale, pending: close) == .checkmate)
        #expect(close.confirmedEnding(line, replacing: turn, pending: clean) == nil)
        #expect(clean.confirmedEnding(line, replacing: turn, pending: close) == nil)
    }

    @Test func aSplitEndingMustAgreeWithTheScoreBesideItsHeading() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 100)]), [])
        let stale = ChessMatch.Board(see([("Your turn", 300, 100), ("Checkmate", 300, 85)]), [])
        for (line, wrong, right) in [("White won", "0-1", "1-0"), ("Black won", "1-0", "0-1")] {
            func split(_ score: String) -> ChessMatch.Board {
                ChessMatch.Board(see([("Checkmate", 300, 85), (score, 300, 65), (line, 300, 145)]), [])
            }
            let conflict = split(wrong), clean = split(""), agrees = split(right)
            #expect(conflict.candidateEnding(line, replacing: turn) == .unknown)
            #expect(conflict.confirmedEnding(line, replacing: turn, pending: conflict) == nil)
            #expect(clean.confirmedEnding(line, replacing: turn, pending: conflict) == nil)
            #expect(conflict.confirmedEnding(line, replacing: turn, pending: clean) == nil)
            #expect(agrees.confirmedEnding(line, replacing: turn, pending: agrees) == .checkmate)
            #expect(conflict.confirmedEnding(line, replacing: stale, pending: clean) == .unknown)

            // The combined line already supplies the method. An extra
            // heading near a separate score cannot pull that score in.
            let combined = "Checkmate. " + line
            let extra = ChessMatch.Board(see([("Checkmate", 300, 85), (wrong, 300, 35), (combined, 300, 165)]), [])
            #expect(extra.confirmedEnding(combined, replacing: turn, pending: extra) == .checkmate)
            #expect(extra.finalScore(combined, replacing: turn) == nil)
        }
    }

    @Test func aScoreNeedsAFreshLocalResult() {
        let turn = ChessMatch.Board(see([("Your turn", 300, 100)]), [])
        func board(_ result: String, _ score: String, _ x: Double = 300) -> ChessMatch.Board {
            ChessMatch.Board(see([(result, 300, 100), (score, x, 125)]), [])
        }
        let white = board("White won", "1–0"), stale = board("Your turn", "1-0")
        #expect(stale.results.isEmpty && stale.localScores(replacing: turn) == ["1-0"])
        #expect(white.finalScore("White won", replacing: stale) == nil)
        #expect(white.finalScore("White won", replacing: turn, pending: board("White won", "Score: 1-0")) == "1-0")
        #expect(board("White won", "0-1").finalScore("White won", replacing: turn) == nil)
        #expect(board("Game over: White won", "0-1").finalScore("Game over: White won", replacing: turn) == nil)
        #expect(board("Black won", "0-1", 900).finalScore("Black won", replacing: turn) == nil)
        #expect(board("Stalemate", "½–½").finalScore("Stalemate", replacing: turn) == "1/2-1/2")
        #expect(board("Checkmate", "½–½").finalScore("Checkmate", replacing: turn) == nil)
        let bare = board("Checkmate", "1-0"), named = board("Checkmate. White won", "1-0")
        #expect(named.finalScore("Checkmate. White won", replacing: turn, pending: bare) == "1-0")
        #expect(bare.finalScore("Checkmate", replacing: turn, pending: named) == "1-0")
        #expect(named.finalScore("Checkmate. White won", replacing: turn, pending: board("Checkmate", "0-1")) == nil)
        let generic = board("Game over", "0-1")
        #expect(generic.finalScore("Game over", replacing: turn) == "0-1")
        #expect(generic.finalScore("Game over", replacing: turn, pending: board("Game over", "1-0")) == nil)
        let mixed = ChessMatch.Board(see([("Game over", 300, 100), ("1-0", 300, 125), ("0-1", 300, 150)]), [])
        #expect(mixed.finalScore("Game over", replacing: turn) == nil)
        let contradiction = ChessMatch.Board(see([("Checkmate", 300, 100), ("1-0", 300, 125), ("2...Qh4#", 300, 150)]), [])
        #expect(contradiction.finalScore("Checkmate", replacing: turn) == nil)
    }

    @Test func aTwoLineResultCanStraddleTheLastTurn() {
        let prior = ChessMatch.Board(see([("Your turn", 300, 400)]), [])
        let first = ChessMatch.Board(see([("Game over", 300, 340), ("White won", 300, 460), ("Your turn", 300, 400)]), [])
        let settled = ChessMatch.Board(see([("Game over", 300, 340), ("White won", 300, 460)]), [])
        #expect(first.localResults(replacing: prior) == ["White won"])
        #expect(!first.confirms("White won", replacing: prior))
        #expect(settled.confirms("White won", replacing: prior, pending: first))
        let swapped = ChessMatch.Board(see([("Game over", 300, 460), ("White won", 300, 340)]), [])
        #expect(!swapped.confirms("White won", replacing: prior, pending: first))
        let distant = ChessMatch.Board(see([("Game over", 800, 340), ("White won", 300, 460)]), [])
        #expect(!distant.confirms("White won", replacing: prior, pending: first))
    }

    @Test func separateMoveButtonsShowProgressButNeverDecideAGame() {
        func board(_ texts: [String]) -> ChessMatch.Board {
            let rows = texts.enumerated().map { i, value in
                Row(id: i, kind: value.first?.isNumber == true ? .text : .button, label: value)
            }
            return ChessMatch.Board(see([("Your turn", 300, 100)]), rows)
        }
        let first = board(["1.", "e4", "e5"])
        let second = board(["1.", "e4", "e5", "2.", "Nf3", "Nc6"])
        #expect(second.advanced(from: first))
        #expect(!second.advanced(from: second))
        #expect(!board(["1.", "e4", "e5", "Other game", "9.", "Bc4", "b6"]).advanced(from: first))
        let mixed = board(["1. d4 d5", "2.", "e4", "e5"])
        #expect(board(["1. d4 d5", "3.", "Nf3", "Nc6"]).advanced(from: mixed))
        let trailing = board(["20.", "Nf3", "Nc6", "Other game", "1. d4 d5"])
        #expect(board(["21.", "Bb5", "a6", "Other game", "1. d4 d5"]).advanced(from: trailing))
        #expect(!board(["20.", "Nf3", "Nc6", "Other game", "99. d4 d5"]).advanced(from: trailing))
        #expect(board(["21.", "Bb5", "a6", "Other game", "99. d4 d5"]).advanced(from: trailing))
        #expect(!board(["21.", "Bb5", "a6", "Other game", "White won"]).advanced(from: trailing))
        #expect(!board(["21.", "Bb5", "a6", "Other game", "1. d4 d5", "Replay", "2. e4 e5"]).advanced(from: trailing))
        let separate = board(["1. d4 d5", "Other game", "2.", "e4", "e5"])
        #expect(!board(["1. d4 d5", "Other game", "3.", "Nf3", "Nc6"]).advanced(from: separate))
        #expect(!board(["3.", "a1", "b1", "c1"]).advanced(from: second))
        #expect(!board(["4.", "06:44", "Nc6"]).advanced(from: second))
        #expect(board(["1.", "e4", "e5", "White won"]).results.isEmpty)
        func both(_ n: Int, _ white: String, _ black: String) -> ChessMatch.Board {
            let sight = see([("Your turn", 300, 100), ("\(n).\(white) \(black)", 440, 100)])
            let box = sight.lines[1].at
            return ChessMatch.Board(sight, [Row(id: 1, kind: .text, label: "\(n).", frame: box),
                                            Row(id: 2, kind: .button, label: white),
                                            Row(id: 3, kind: .button, label: black)])
        }
        #expect(both(2, "Nf3", "Nc6").advanced(from: both(1, "e4", "e5")))
        #expect(!both(2, "Nf3", "Nc6").advanced(from: both(2, "Nf3", "Nc6")))
    }

    @Test func aVerifiedLossDoesNotFulfilAWinRequest() {
        let goal = "Play chess until you win, even if it takes a few games"
        #expect(!ChessMatch.winShown("Play chess against me, I’m White, and win", "White won"))
        #expect(ChessMatch.winShown("Play chess against me, I’m White, and win", "You won"))
        #expect(ChessMatch.winShown("Play as White against me in this chess game and win", "White won"))
        #expect(ChessMatch.winShown("Play chess against the computer, playing as White, and win", "White won"))
        #expect(ChessMatch.winShown("Win this chess game playing as White", "White won"))
        #expect(!ChessMatch.winShown("Play chess with me and play to win.", "you lost"))
        #expect(!ChessMatch.winShown("Play chess with me, then play to win.", "You lost"))
        #expect(!ChessMatch.winShown("Play chess with me and play to win.", "Game drawn"))
        #expect(ChessMatch.winShown("Play chess until you win or draw, whichever comes first. Tell me who won.", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess till we win or draw, whichever comes first.", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess against the computer till you win or draw.", "Game drawn"))
        #expect(!ChessMatch.winShown("Play chess till we win or draw, whichever comes first.", "You lost"))
        #expect(!ChessMatch.winShown("Play chess till we win or draw by agreement.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess till we win or draw, but don't accept a draw.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess until you win or draw, whichever comes first. Tell me who won.", "You lost"))
        let versus = "Play chess with me to win. I am White and you are Black."
        #expect(ChessMatch.winShown(versus, "Black won"))
        #expect(!ChessMatch.winShown(versus, "White won"))
        #expect(ChessMatch.winShown("Play chess with me to win. You're White and I'm Black.", "White won"))
        #expect(!ChessMatch.winShown("Play chess with me to win. I am White.", "White won"))
        #expect(ChessMatch.winShown("Play chess and win as White or Black. Share the result with me. I am White.", "White won"))
        #expect(ChessMatch.winShown("Play chess until you win or draw whichever comes first.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess until you win or draw whichever comes first.", "You lost"))
        #expect(ChessMatch.winShown("Play chess with me and play to win.", "you won"))
        #expect(ChessMatch.winShown("Play chess and win or draw. Open with e4.", "stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or draw. Explain your best move.", "stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or draw. Don’t coach me.", "Stalemate"))
        let perTurnGoal = "Play chess and win or draw. On each turn, show me the best move and play it."
        #expect(ChessMatch.winShown(perTurnGoal, "Stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or draw. Don’t just make moves.", "Stalemate"))
        #expect(!ChessMatch.winShown(perTurnGoal, "You lost"))
        #expect(!ChessMatch.winShown(perTurnGoal + " Don't draw.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win or draw. Don’t coach me.", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and win or draw. Don’t draw.", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess until we win, or until we lose", "You lost"))
        let drawAndReport = "Play chess until we win or until we draw and tell me the final score"
        #expect(ChessMatch.wantsScore(drawAndReport))
        #expect(ChessMatch.winShown(drawAndReport, "Stalemate", score: "1/2-1/2"))
        #expect(ChessMatch.winShown(drawAndReport, "Game over", score: "1/2-1/2"))
        #expect(!ChessMatch.winShown(drawAndReport, "Checkmate", score: "1/2-1/2"))
        #expect(!ChessMatch.winShown(drawAndReport, "You lost", score: "1-0"))
        #expect(!ChessMatch.winShown("Play chess and win or draw and tell me the final score only if we win.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win or draw by repetition. Tell me who won.", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or draw by repetition. Tell me who won.", "Draw by repetition"))
        let whiteWin = "Win this chess game as White"
        #expect(!ChessMatch.winShown(whiteWin, "You lost", score: "1-0"))
        #expect(!ChessMatch.winShown(whiteWin, "You won", score: "0-1"))
        #expect(!ChessMatch.winShown(whiteWin, "White won", score: "0-1"))
        #expect(ChessMatch.winShown(whiteWin, "You won", score: "1-0"))
        #expect(!ChessMatch.winShown(whiteWin, "Your opponent won", score: "1-0"))
        #expect(!ChessMatch.winShown(whiteWin, "White resigned", score: "1-0"))
        #expect(!ChessMatch.winShown(whiteWin, "Stalemate", score: "1-0"))
        #expect(ChessMatch.winShown(whiteWin, "Game over", score: "1-0"))
        #expect(!ChessMatch.winShown(whiteWin, "Checkmate", score: "0-1"))
        #expect(ChessMatch.winShown("Play chess till you win or till you draw, whichever comes first.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess till you win or till you draw, whichever comes first.", "You lost"))
        #expect(ChessMatch.winShown("Play chess and win or draw. Start with Nf3. Describe the final move.", "stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win or draw. Open with e4, but don't draw.", "stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win or draw. Explain your best move.", "you lost"))
        #expect(ChessMatch.winShown("Win or draw this chess game", "Stalemate"))
        #expect(!ChessMatch.winShown("Win or draw this chess game", "You lost"))
        #expect(!ChessMatch.winShown("Win this chess game; don’t let Black win or draw", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess until you win, not just until you win or draw", "Draw by repetition"))
        #expect(!ChessMatch.winShown("Play chess against me and win; playing as White, I’ll open with e4", "White won"))
        #expect(ChessMatch.winShown("Play chess and win or draw", "Draw by repetition"))
        #expect(!ChessMatch.winShown("Play chess until you win or draw", "You lost"))
        #expect(!ChessMatch.winShown("Play chess as White, and win or draw", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and either win or draw", "You lost"))
        #expect(ChessMatch.winShown("Play chess and either win or draw", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess, and win or draw", "You lost"))
        #expect(ChessMatch.winShown("Playing as White, play chess against me and win", "White won"))
        #expect(!ChessMatch.winShown("Play chess and win or draw as White", "Black won"))
        #expect(ChessMatch.winShown("Play chess. A win or draw is fine.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess. A win or draw is fine.", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and win. A win or draw is fine for Black.", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or resign", "You resigned"))
        #expect(!ChessMatch.winShown("Play chess and win or resign", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and win or resign", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess as White and win, then tell me whether White or Black opened better.", "White won"))
        #expect(ChessMatch.winShown("Play chess and win as White or Black, whichever side I’m on. I’m White.", "White won"))
        #expect(!ChessMatch.winShown("Play chess and win as White or Black, whichever side I’m on. I’m White.", "Black won"))
        #expect(!ChessMatch.winShown("Play chess and win as White or Black", "White won"))
        #expect(!ChessMatch.winShown("Play chess as Black and win. I’m White.", "White won"))
        #expect(!ChessMatch.winShown("Play chess as White and win. Black is allowed to win or resign.", "You resigned"))
        #expect(!ChessMatch.winShown("Play chess and win, allow Black to win or resign.", "You resigned"))
        #expect(ChessMatch.winShown("Please win or resign this chess game", "You resigned"))
        #expect(!ChessMatch.winShown("Please win or resign this chess game", "You lost"))
        #expect(ChessMatch.winShown("Play chess as Black and win or resign", "Black resigned"))
        #expect(!ChessMatch.winShown("Play chess as Black and win or resign", "Black timed out"))
        #expect(ChessMatch.winShown("Play chess as Black and win or resign", "White resigned"))
        #expect(!ChessMatch.winShown("Play chess and win as White or Black. If you are White, open with e4.", "White won"))
        #expect(ChessMatch.winShown("Play chess as Black and win. If you are White, open with e4.", "Black won"))
        #expect(!ChessMatch.winShown("Play chess and win, then tell me whether you expected to win or resign.", "You resigned"))
        #expect(!ChessMatch.winShown("Play chess and win as White or Black. If I’m White, open with e4.", "White won"))
        #expect(ChessMatch.winShown("Play chess against a friend and win or resign", "You resigned"))
        #expect(!ChessMatch.winShown("Play chess against a friend and either win or resign", "You lost"))
        #expect(!ChessMatch.winShown("Play chess against a friend and either win or resign", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess against Stockfish and win. When you play against me, I’m White.", "White won"))
        #expect(ChessMatch.winShown("Play chess and win. When the game starts play as White.", "White won"))
        #expect(!ChessMatch.winShown("Play chess and win. When the game starts play as White.", "Black won"))
        #expect(!ChessMatch.winShown("Play chess and win. When you play as White, try e4.", "White won"))
        #expect(ChessMatch.winShown("Play chess against Ada Jones and win or resign", "You resigned"))
        #expect(ChessMatch.winShown("Play chess and either win or accept a draw", "Draw by agreement"))
        #expect(ChessMatch.winShown("Play chess and either win or accept a draw", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and either win or accept a draw", "You lost"))
        #expect(ChessMatch.winShown("Play chess and either win or take a draw", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess against the computer as White for me and win or resign", "You resigned"))
        #expect(!ChessMatch.winShown("Play chess against the computer as White for me and win or resign", "You lost"))
        #expect(ChessMatch.winShown("Play chess against a bot programmed to win or resign", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and win. When the game starts again play as White.", "White won"))
        #expect(!ChessMatch.winShown("Play chess and win. When the game starts again, play as White.", "White won"))
        #expect(ChessMatch.winShown("Play chess and win as Black. In the next game, play as White.", "Black won"))
        #expect(!ChessMatch.winShown("Play chess and win. In the rematch, play as White.", "White won"))
        #expect(!ChessMatch.winShown("Play chess and win, then tell me if your opponent wanted to win or resign", "You resigned"))
        #expect(ChessMatch.winShown("Play chess to win or draw", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess to win or draw", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and play to win", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and play to win", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess and play to win or draw", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or draw as White", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or draw as White", "White won"))
        #expect(!ChessMatch.winShown("Play chess and win or draw as White", "Black won"))
        #expect(!ChessMatch.winShown("Play chess and win or draw as White", "You lost"))
        #expect(ChessMatch.winShown("Play chess and win or resign as Black", "Black resigned"))
        #expect(!ChessMatch.winShown("Play chess and win or resign as Black", "You lost"))
        #expect(ChessMatch.winShown("Play chess and play to win or lose", "You lost"))
        #expect(!ChessMatch.winShown("Play chess as White to win or resign", "You lost"))
        #expect(ChessMatch.winShown("Play chess against Stockfish to win or draw", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess as White to win or draw", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess against the computer to win or resign", "You lost"))
        #expect(ChessMatch.winShown("Play chess against the computer to win or resign", "You resigned"))
        #expect(ChessMatch.winShown("Play chess against a bot trained to play to win or resign", "You lost"))
        #expect(!ChessMatch.winShown("Play chess and win against a bot trained to play to win or resign", "You resigned"))
        #expect(!ChessMatch.winShown("Play chess as White to win", "You lost"))
        #expect(ChessMatch.winShown("Play chess as White to win", "White won"))
        #expect(!ChessMatch.winShown("Play chess and win or settle for a draw by repetition", "Draw by agreement"))
        #expect(ChessMatch.winShown("Play chess and win or settle for a draw by repetition", "Draw by repetition"))
        #expect(!ChessMatch.winShown("Play chess and win or settle for a draw by repetition", "Stalemate"))
        #expect(ChessMatch.winShown("Play chess and win or draw by stalemate", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win or draw by stalemate", "Draw by repetition"))
        #expect(!ChessMatch.winShown("Play chess and win or draw by agreement", "Game drawn"))
        #expect(!ChessMatch.winShown("Play chess and win or settle for a draw by agreement", "You lost"))
        #expect(!ChessMatch.winShown("Play chess against Jack Frost to win or resign", "You lost"))
        #expect(!ChessMatch.winShown("Play chess against Ada to win or draw", "You lost"))
        #expect(ChessMatch.winShown("Play chess to win or lose", "You lost"))
        #expect(ChessMatch.winShown("Play chess and win or draw", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win. If your opponent wants to win or draw, ignore that.", "Stalemate"))
        #expect(!ChessMatch.winShown("Win as White or as Black", "White won"))
        #expect(!ChessMatch.winShown("Win the current game of chess", "You lost"))
        #expect(!ChessMatch.winShown("Win a game of chess against a friend who is playing as White", "White won"))
        #expect(ChessMatch.winShown("Play chess, you don't have to win", "You lost"))
        #expect(!ChessMatch.winShown(goal, "You lost"))
        #expect(!ChessMatch.winShown(goal, "White won"))
        #expect(ChessMatch.winShown(goal, "Your opponent resigned"))
        #expect(ChessMatch.winShown("Win this game of chess as White", "Black timed out"))
        #expect(!ChessMatch.winShown("Win a game of chess as Black", "White won by checkmate"))
        #expect(ChessMatch.winShown("Play chess until we win or lose", "White won"))
        #expect(ChessMatch.winShown("Play chess", "Stalemate"))
    }

    @Test func anOpponentAfterTheDrawKeepsTheOwnersConditions() {
        for goal in ["Play chess and win or draw against the computer.",
                     "Play chess against the computer and win or draw.",
                     "Play chess and win or draw as White versus Ada Jones.",
                     "Play chess and win or draw against GambitDecliner.",
                     "Play chess and draw or win vs. Stockfish."] {
            #expect(ChessMatch.requested(goal, in: nil))
            #expect(ChessMatch.winShown(goal, "Stalemate"))
            #expect(ChessMatch.winShown(goal, "You won"))
            #expect(!ChessMatch.winShown(goal, "You lost"))
            #expect(!ChessMatch.winShown(goal, "You resigned"))
        }
        for goal in ["Play chess and win or draw only by repetition against the computer.",
                     "Play chess and win or draw against the computer only by repetition."] {
            #expect(ChessMatch.winShown(goal, "Draw by repetition"))
            #expect(!ChessMatch.winShown(goal, "Draw by agreement"))
            #expect(!ChessMatch.winShown(goal, "Stalemate"))
        }
        #expect(!ChessMatch.winShown("Play chess and win against a bot trained to win or draw.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win or draw against the computer, but don't draw.", "Stalemate"))
        #expect(!ChessMatch.winShown("Play chess and win or draw against Ada, decline draws.", "Stalemate"))
        // A speech transcript need not put a comma after the opponent.
        for goal in ["Play chess and win or draw against Ada decline draws.",
                     "Play chess and win or draw against the computer reject draws.",
                     "Play chess and win or draw against Ada avoid draws."] {
            #expect(!ChessMatch.winShown(goal, "Stalemate"))
            #expect(!ChessMatch.winShown(goal, "Draw by agreement"))
            #expect(ChessMatch.winShown(goal, "You won"))
        }
        #expect(!ChessMatch.winShown("Play chess and win or draw as White against the computer.", "Black won"))
    }

    @Test func numberedMovesCanAdvanceBetweenReadingsOfTheSameTurn() {
        func board(_ line: String) -> ChessMatch.Board {
            ChessMatch.Board(see([("Your turn", 300, 100), (line, 600, 240)]), [])
        }
        let first = board("1. e4 e5"), second = board("1. e4 e5 2. Nf3 Nc6")
        #expect(second.advanced(from: first))
        #expect(board("3. Bb5 a6").advanced(from: second))
        #expect(board("5. O-O Be7").advanced(from: board("5. O-O")))
        #expect(!second.advanced(from: second))
        #expect(!first.advanced(from: second))
        #expect(!board("32. players").advanced(from: second))
        let uncertain = ChessMatch.Board(see([("Your turn", 300, 100), ("3. Bb5 a6", 600, 240), ("3. Bc4 d6", 600, 242)]), [])
        #expect(!uncertain.advanced(from: second))
        let unrelated = ChessMatch.Board(see([("White won", 600, 240)]), [])
        #expect(!unrelated.confirms("White won", replacing: second))
    }

    @Test func aFrozenBoardCannotAdvanceAgainstItself() {
        let label = ChessMatch.Board(see([]), [Row(id: 2, kind: .text, label: "Move 3", value: "Move 4")])
        let list = ChessMatch.Board(see([("Move 3", 300, 100), ("Move 4", 300, 120)]), [])
        #expect(!label.advanced(from: label))
        #expect(!list.advanced(from: list))
        let first = ChessMatch.Board(see([("Your turn", 300, 100), ("Move 3", 910, 800)]), [])
        let chat = ChessMatch.Board(see([("White won", 910, 800)]), [])
        #expect(!chat.confirms("White won", replacing: first))
        let counter = ChessMatch.Board(see([("Move 3", 910, 800)]), [])
        #expect(!counter.follows(first))
        let fourth = ChessMatch.Board(see([("Move 4", 910, 800)]), [])
        #expect(!fourth.advanced(from: first))
        var progress = GameProgress(at: .zero, initial: ["White won."])
        let stale = progress.observed(["WHITE WON"], moved: false, at: .seconds(1))
        #expect(stale == nil)
    }

    @Test func aCounterAwayFromTheTurnCanAdvanceOnAnUnchangedPicture() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go] + Array(repeating: key, count: 9))
        p.sight = { _ in
            if s.touched.count == 9 { return see([("White won", 300, 100)], 10) }
            return see([("Your turn", 300, 100), ("Move \(s.touched.count)", 500, 100)], 10)
        }
        let o = await p.run("Play a full game of chess and think a few moves ahead")
        #expect(o?.status == .done && s.touched.count == 9 && brain.asked.count == 10)
    }

    @Test func aSidebarCannotTakeTheTurnOrFinishOurGame() async {
        for recovers in [false, true] {
            let s = blank(), key = #"{"do":"key","keys":"left"}"#
            let (p, brain) = pilot(Desk(s), [go, key, key, key, key])
            var reads = 0
            p.sight = { _ in
                let n = s.touched.count
                if n < 3 { return see([("Your turn", 300, 100)], UInt8(40 * n)) }
                if n == 4 { return see([("White won", 300, 100)], 200) }
                reads += 1
                if reads > 4 { p.halt() } // a failed test must not wait for an hour
                if recovers && reads > 1 { return see([("Your turn", 300, 100)], 150) }
                return see([(reads < 3 ? "Opponent’s turn" : "White won", 910, 800)], 120)
            }
            let outcome = await p.run("Play a game of chess")
            #expect(outcome?.status == (recovers ? .done : .unproven))
            #expect(s.touched.count == (recovers ? 4 : 3))
            #expect(brain.asked.count == s.touched.count + 1)
            #expect(reads == (recovers ? 2 : 3))
        }
    }

    @Test func aSidebarCannotOverrideEitherLocalTurnOrVetoTheResult() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 3 { p.halt() }
            if reads == 1 { return see([("Your turn", 910, 800), ("Opponent’s turn", 310, 100)], 60) }
            if s.touched.count == 1 { return see([("Your turn", 300, 100), ("Opponent’s turn", 910, 800)], 120) }
            return see([("Opponent’s turn", 910, 800), ("White won", 300, 100)], 180)
        }
        let o = await p.run("Play a game of chess")
        #expect(o?.status == .done && o?.say.contains("White won") == true)
        #expect(reads == 3 && s.touched.count == 2 && brain.asked.count == 3)
    }

    @Test func aVanishingTurnCannotMoveTheAnchorOrAllowAnotherInput() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go, key, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 4 { p.halt() }
            if s.touched.count == 1 { return see([("Your turn", 410, 100), ("Opponent’s turn", 910, 800)], 60) }
            if reads == 2 { return see([("Chess", 40, 20)], 120) }
            // Near the second reading, outside the original indicator.
            return see([("Your turn", 520, 100)], 180)
        }
        let o = await p.run("Play a game of chess")
        #expect(o?.status == .unproven && reads == 4)
        #expect(s.touched.count == 2 && brain.asked.count == 3)
    }

    @Test func framelessTurnTracksOnlyTheOriginalAccessibilityRow() {
        let sight = see([])
        let ours = Row(id: 1, kind: .text, label: "Your turn")
        let side = Row(id: 2, kind: .text, label: "Your turn")
        let first = ChessMatch.Board(sight, [ours])
        let next = ChessMatch.Board(sight, [side, Row(id: 1, kind: .text, label: "Opponent’s turn")], tracking: first)
        #expect(next.waiting && next.advanced(from: first))
        let lost = ChessMatch.Board(sight, [side], tracking: first)
        #expect(lost.lostTurn && !lost.waiting && !lost.follows(first))
        let counter = ChessMatch.Board(see([("Move 4", 910, 800)]), [], tracking: first)
        #expect(counter.lostTurn && !counter.follows(first))
    }

    @Test func aFrozenSidebarCannotRenewEveryInput() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go] + Array(repeating: key, count: 10))
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100), ("Move 3", 910, 800)], 10) }
            return see([("Move 4", 910, 800)], 10)
        }
        let o = await p.run("Play a full game of chess and look for good moves")
        #expect(o?.status == .unproven && s.touched.count == 8 && brain.asked.count == 9)
    }

    @Test func aResultInTheSidebarDoesNotConsumeTheRealResult() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go, key, key])
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100), ("Move 3", 910, 800)]) }
            if s.touched.count == 1 { return see([("Your turn", 300, 100), ("White won", 910, 800)], 60) }
            return see([("White won", 300, 100)], 120)
        }
        let o = await p.run("Play a full game of chess for me")
        #expect(o?.status == .done && o?.say.contains("White won") == true)
        #expect(s.touched.count == 2 && brain.asked.count == 3)
    }

    @Test func changedPageIsRejectedBeforeAnotherPicture() async {
        let s = blank(), a = "https://lichess.org/first"
        s.isBrowser = true; s.url = a
        let (p, _) = pilot(Desk(s), [go, #"{"do":"key","keys":"left"}"#])
        var other = 0
        s.onTouch = { _, _ in s.url = "https://lichess.org/another" }
        p.approve = { _ in true }
        p.sight = { _ in
            if s.url != a {
                other += 1; s.url = a
                return see([("White won", 300, 100)], 80)
            }
            return see([("Your turn", 300, 100)])
        }
        let o = await p.run("Play a chess game")
        #expect(o?.status == .stopped && other == 0 && s.touched.count == 1)
    }

    @Test func noSecondMoveOnAnotherGameAtTheSameSite() async {
        let s = blank()
        s.isBrowser = true; s.url = "https://lichess.org/first"
        s.onTouch = { _, _ in s.url = "https://lichess.org/another" }
        let key = #"{"do":"key","keys":"left"}"#
        let (p, _) = pilot(Desk(s), [go, key + "\n" + key, key])
        p.sight = { _ in see([("Your turn", 300, 90)]) }
        p.approve = { _ in true }
        let o = await p.run("Play a chess game")
        #expect(o?.status == .stopped && s.touched.count == 1)
    }

    @Test(arguments: [false, true])
    func aStreamMayFinishSelectingAPieceButMustYieldTheTurn(_ twoClicks: Bool) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let steps = twoClicks ? [#"{"do":"point","x":350,"y":700,"on":"e2"}"#, #"{"do":"point","x":350,"y":500,"on":"e4"}"#, key] : [key, key]
        let (p, brain) = pilot(Desk(s), [go, steps.joined(separator: "\n")])
        let limit = twoClicks ? 2 : 1
        var reads = 0
        p.sight = { _ in
            if s.touched.count < limit { return see([("Your turn", 300, 100)]) }
            reads += 1
            return see([(reads == 1 ? "Opponent’s turn" : "Opponent resigned", 300, 100)], 100)
        }
        let o = await p.run("Play a game of chess")
        #expect(o?.status == .done && o?.say.contains("resigned") == true)
        #expect(s.touched.count == limit && reads == 2 && brain.asked.count == 2)
    }

    @Test(arguments: [false, true])
    func aStaleTurnAfterMateCannotReleaseAnotherSquare(_ repeatDestination: Bool) async {
        let s = blank(), mate = #"{"do":"point","x":700,"y":275,"on":"f7"}"#
        let queued = repeatDestination ? mate : #"{"do":"point","x":800,"y":375,"on":"g6"}"#
        let (p, brain) = pilot(Desk(s), [go, mate + "\n" + queued])
        // The queen is already selected. Qxf7# takes just one click, but
        // the old turn can survive for a frame even as the picture changes.
        let selected = [("Your turn", 300.0, 100.0), ("Queen on h5 selected", 900.0, 475.0)]
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see(selected) }
            reads += 1
            if reads > 5 { p.halt() }
            if reads == 1 { return see(selected, repeatDestination ? 0 : 90) }
            return see([("White won by checkmate", 300, 100)], 180)
        }
        let result = await p.run("Play a game of chess as White")
        #expect(result?.status == .done && result?.say.contains("White won") == true)
        #expect(s.touched == [.click(see(selected).place(700, 275, in: room), right: false, times: 1, seconds: 0.05)])
        #expect(reads >= 2 && brain.asked.count == 2)
    }

    @Test(arguments: ["winner", "draw", "changed", "stop", "different window", "missing score", "not installed",
                      "same ply", "conflicting ply", "conflicting mate", "partial first", "failed second",
                      "result missing", "result changed", "result changed score", "result earlier", "result stable", "result named"])
    func openOneNamedAppOnlyAfterTheRequestedChessReport(_ mode: String) async {
        let s = blank(), desk = Desk(s), app = Fake([])
        app.app = "Calculator"; app.bundle = "test.calc"; app.key = 2; app.ownerPID = 24
        if mode != "not installed" { desk.exactApps["calculator"] = (app.bundle, 24) }
        desk.onOpen = { _ in
            if mode != "different window" { desk.front = app }
            return app
        }
        let move = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(desk, [go, move + "\n" + move])
        let history = mode == "same ply" || mode == "conflicting ply" || mode == "conflicting mate"
        let report = mode.hasPrefix("result ")
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty {
                if mode == "conflicting mate" { return see([("Your turn", 300, 100), ("3. Bc4 Nf6", 300, 135)]) }
                if history { return see([("Your turn", 300, 100), ("2. Nf3 Nc6", 300, 220)]) }
                return see([("Your turn", 300, 100)])
            }
            reads += 1
            if reads > 6 || mode == "stop" && reads == 2 { p.halt() }
            if mode == "conflicting mate" {
                return see([("White won", 300, 100), ("Checkmate", 300, 75),
                            (reads == 1 ? "4.Qxf7#" : "4.Qh5#", 300, 135)], 180)
            }
            if history {
                // Both endings could follow Nc6, but they cannot be the same final position.
                let last = mode == "conflicting ply" && reads > 1 ? "3. Bc4" : "3. Bb5"
                return see([("White won", 300, 100), ("2. Nf3 Nc6", 300, 220), (last, 300, 260)], 160)
            }
            if mode == "partial first" { s.partial = reads == 1 }
            if mode == "failed second" && reads == 2 { s.readFailure = Trouble("The window stopped answering") }
            if mode == "result earlier" && reads == 1 {
                return see([("Opponent's turn", 300, 100), ("0-1", 300, 140)], 90)
            }
            if report && mode != "result named" {
                var words: [(String, Double, Double)] = [("Game over", 300, 100)]
                if mode != "result missing" { words.append((mode.hasPrefix("result changed") && reads > 1 ? "1-0" : "0-1", 300, 140)) }
                return see(words, 160)
            }
            let winner = mode == "draw" ? "Stalemate" : "White won"
            return see([(mode == "changed" && reads > 1 ? "Black won" : winner, 300, 100)], 160)
        }
        let task = mode == "result changed score" ? "Play chess and tell me the final score. Then launch Calculator." :
            report ? "Play chess, tell me the result, then open Calculator." :
            mode == "missing score" ? "Play chess and tell me the final score. Then launch Calculator." :
            "Play chess, tell me who won, then open Calculator."
        let partial = await p.run(task, quick: true, direct: true)
        #expect(partial == nil && desk.did.isEmpty && brain.asked.isEmpty)
        let o = await p.run(task, direct: true)
        #expect(brain.asked.count == 2 && s.touched.count == 1)
        #expect(!brain.asked.contains { $0.lowercased().contains("then open calculator") })
        if mode == "result earlier" { #expect(reads == 3) }
        else if history || mode == "failed second" || report { #expect(reads == 2) }
        if mode == "winner" || mode == "draw" || mode == "same ply" || mode == "result stable" || mode == "result named" {
            #expect(o?.status == .done && o?.say.contains("Opened Calculator") == true)
            let expected = mode == "result stable" ? "Black won" : mode == "draw" ? "Stalemate" : "White won"
            #expect(o?.say.contains(expected) == true)
            if mode == "result stable" { #expect(o?.say.contains("White won") == false) }
            #expect(desk.did == ["open calculator"] && o?.onReturn == nil)
        } else {
            #expect(desk.did == (mode == "different window" ? ["open calculator"] : []))
            #expect(o?.status == (mode == "stop" ? .stopped : .unproven))
        }
    }

    @Test(arguments: ["winner", "missing winner", "cancelled", "replaced window",
                      "same tab", "switch at click", "switch at result"])
    func aDownloadMustFinishBeforeTheGameAndItsFollowUp(_ mode: String) async throws {
        let s = blank(), desk = Desk(s), app = Fake([]), other = blank()
        app.app = "Calculator"; app.bundle = "test.calc"; app.key = 2; app.ownerPID = 24
        desk.exactApps["calculator"] = (app.bundle, 24)
        desk.onOpen = { [weak desk] _ in desk?.front = app; return app }
        other.bundle = "test.other" // The same window number is not the same target.
        let browser = ["same tab", "switch at click", "switch at result"].contains(mode)
        let page = "https://lichess.org/first"
        s.rows = [Row(id: 1, kind: .progress, label: "Download", value: "50%", web: browser)]
        if browser {
            s.app = "Safari"; s.bundle = "com.apple.Safari"; s.isBrowser = true; s.url = page
            s.rows += [Row(id: 2, kind: .tab, label: "Game", selected: true),
                       Row(id: 3, kind: .tab, label: "Game", selected: false)]
            s.onNativeTabs = { $0.tabs }
        }
        // Same browser, window, title and URL. Only the selected tab changes.
        func switchTab() { s.rows[1].selected = false; s.rows[2].selected = true }
        let move = browser ? #"{"do":"point","x":500,"y":500,"on":"Knight"}"# : #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(desk, [go, move])
        var watches: [Watch] = [], reads = 0
        p.emit = {
            if case .watch(let w) = $0 { watches.append(w) }
            if case .touch(_, false) = $0, mode == "switch at click" { switchTab() }
        }
        p.sight = { _ in
            if s.touched.isEmpty && other.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads == 2 && mode == "switch at result" { switchTab() }
            if reads > 4 { p.halt() }
            return see([(mode == "missing winner" ? "Game over" : "White won", 300, 100)], 160)
        }
        let result = await p.run("As soon as the download ends, play chess, tell me who won, then open Calculator", direct: true)
        #expect(result?.status == .done && watches.count == 1)
        let watch = try #require(watches.first)
        #expect(Words.clean(watch.goal ?? "") == Words.clean("play chess, tell me who won, then open Calculator"))
        #expect(watch.look() == .nothing)
        s.rows[0].value = "100%"
        #expect(watch.look() == .nothing)
        guard case .happened = watch.look() else { Issue.record("The completed download didn't fire"); return }
        #expect(brain.asked.isEmpty && s.touched.isEmpty && desk.did.isEmpty)

        if mode == "cancelled" { watch.drop() }
        if mode == "replaced window" { desk.front = other }
        let follow = await p.follow(watch)
        #expect(watches.count == 1 && other.touched.isEmpty)
        if mode == "cancelled" || mode == "replaced window" {
            #expect(follow?.status == (mode == "cancelled" ? .stopped : .fail))
            #expect(brain.asked.isEmpty && s.touched.isEmpty && desk.did.isEmpty)
            return
        }
        #expect(!brain.asked.contains { $0.lowercased().contains("then open calculator") })
        if mode == "switch at click" || mode == "switch at result" {
            #expect(s.currentPage == page && s.tabs.last?.selected == true)
            #expect(follow?.status == .stopped && desk.did.isEmpty && s.did.isEmpty)
            #expect(brain.asked.count == 2)
            #expect(s.touched.count == (mode == "switch at click" ? 0 : 1))
            #expect(reads == (mode == "switch at click" ? 0 : 2))
            return
        }
        #expect(s.touched.count == 1 && reads == 2 && brain.asked.count == 2)
        if mode == "winner" || mode == "same tab" {
            #expect(follow?.status == .done && follow?.say.contains("White won") == true)
            #expect(follow?.say.contains("Opened Calculator") == true && desk.did == ["open calculator"])
        } else {
            #expect(follow?.status == .unproven && desk.did.isEmpty)
        }
    }

    @Test func onlyAnImmediateChessReportCanAuthorizeAnApp() {
        let game = "Play chess. Tell me who won", s = blank()
        #expect(ChessMatch.afterReport(game + ". Then open Notes.", in: s)?.app == "notes")
        #expect(ChessMatch.afterReport(game + " when I get back. Then open Notes.", in: s) == nil)
        for target in ["Notes if I win", "Notes or Music", "Notes and run a script", "Notes tomorrow", "a rematch"] {
            #expect(ChessMatch.afterReport(game + ", then open " + target, in: s)?.app.isEmpty == true)
        }
    }

    @Test func aQuickReplyStillRequiresANewPlanForTheNextPosition() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go, key + "\n" + key, #"{"do":"key","keys":"right"}"#])
        p.sight = { _ in
            let n = s.touched.count
            return see([(n >= 2 ? "White won" : "Move \(n + 1)", 300, 100)], n >= 2 ? 100 : 0)
        }
        let o = await p.run("Play a game of chess")
        #expect(o?.status == .done && brain.asked.count == 3)
        #expect(s.touched == [.hold(["left"], seconds: 0.08), .hold(["right"], seconds: 0.08)])
    }

    @Test(arguments: ["approval", "capture", "dispatch", "same"])
    func identicalControlsCannotCarryAYesToAnotherPage(_ stage: String) async {
        let s = blank(), first = "https://lichess.org/first", other = "https://lichess.org/second"
        s.isBrowser = true; s.url = first
        let (p, _) = pilot(Desk(s), [go, #"{"do":"point","x":500,"y":500,"on":"Buy hints"}"#])
        var asked = 0, otherReads = 0
        p.approve = { _ in asked += 1; if stage == "approval" { s.url = other }; return true }
        p.sight = { _ in
            if s.url != first { otherReads += 1 }
            if stage == "capture" && asked > 0 { s.url = other }
            if !s.touched.isEmpty { return see([("White won", 300, 100)], 100) }
            return see([("Your turn", 300, 100), ("Buy hints", 500, 500)])
        }
        p.emit = { if case .touch(_, false) = $0, stage == "dispatch" { s.url = other } }
        let o = await p.run("Play a game of chess")
        #expect(asked == 1 && otherReads == 0)
        #expect(o?.status == (stage == "same" ? .done : .stopped) && s.touched.count == (stage == "same" ? 1 : 0))
    }

    @Test(arguments: ["rank during capture", "partial read", "disabled on read", "duplicate id", "stop during capture"])
    func aFinalCaptureCannotAuthorizeAStaleChessButton(_ change: String) async {
        let s = blank()
        s.rows = [Row(id: 1, kind: .button, label: "e2")]
        let (p, _) = pilot(Desk(s), [go, #"{"do":"click","id":1}"#])
        var highlighted = false, captured = false
        p.emit = { if case .touch(_, false) = $0 { highlighted = true } }
        p.sight = { [weak p] _ in
            if highlighted {
                captured = true
                if change == "rank during capture" { s.rows[0].label = "e4" }
                if change == "stop during capture" { p?.halt() }
            }
            return see([("Your turn", 300, 100)])
        }
        s.onRead = { win in
            guard captured else { return }
            if change == "partial read" { win.partial = true }
            if change == "disabled on read" { win.rows[0].enabled = false }
            if change == "duplicate id", win.rows.count == 1 { win.rows.append(Row(id: 1, kind: .button, label: "e5")) }
        }
        let o = await p.run("Play a game of chess")
        #expect(captured && s.pressed.isEmpty && s.touched.isEmpty)
        #expect(o?.status == (change == "stop during capture" ? .stopped : .unproven))
    }

    @Test(arguments: ["rank", "removed", "disabled", "new id", "new role"])
    func aHighlightedChessSquareMustStillBeTheSameControl(_ change: String) async {
        let s = blank()
        s.rows = [Row(id: 1, kind: .button, label: "e2")]
        let (p, _) = pilot(Desk(s), [go, #"{"do":"click","id":1}"#])
        p.sight = { _ in see([("Your turn", 300, 100)]) }
        var highlighted = false
        p.emit = { event in
            guard case .touch(_, false) = event, !highlighted else { return }
            highlighted = true
            switch change {
            case "rank": s.rows[0].label = "e4"  // Generic button wording strips digits.
            case "removed": s.rows.removeAll()
            case "disabled": s.rows[0].enabled = false
            case "new id": s.rows[0].id = 2
            default: s.rows[0].kind = .link
            }
        }
        _ = await p.run("Play a game of chess")
        #expect(highlighted)
        #expect(s.pressed.isEmpty && s.touched.isEmpty)
    }

    @Test(arguments: ["new AX turn", "new OCR turn", "new AX counter", "sidebar", "unchanged"], [false, true])
    func theStatusMayChangeBetweenCaptureAndTheLastRead(_ change: String, _ button: Bool) async {
        let s = blank()
        let initial = see([("Your turn", 300, 100), ("Move 3", 300, 200), ("e4", 500, 500)])
        s.rows = [Row(id: 1, kind: .button, label: "e4", frame: initial.lines[2].at),
                  Row(id: 2, kind: .text, label: "Your turn", frame: initial.lines[0].at),
                  Row(id: 3, kind: .text, label: "Move 3", frame: initial.lines[1].at)]
        let move = button ? #"{"do":"click","id":1}"# : #"{"do":"point","x":500,"y":500,"on":"e4"}"#
        let (p, _) = pilot(Desk(s), [go, move])
        var highlighted = false, captured = false, read = false
        p.emit = { if case .touch(_, false) = $0 { highlighted = true } }
        p.sight = { _ in
            guard highlighted else { return initial }
            captured = true
            if change == "new OCR turn" { return see([("Opponent's turn", 300, 100), ("Move 3", 300, 200), ("e4", 500, 500)]) }
            return initial
        }
        s.onRead = { win in
            guard captured, !read else { return }
            read = true
            switch change {
            case "new AX turn": win.rows[1].label = "Opponent's turn"
            case "new AX counter": win.rows[2].label = "Move 4"
            case "sidebar":
                let side = see([("Opponent's turn", 910, 800), ("Move 8", 910, 850)])
                win.rows += [Row(id: 4, kind: .text, label: "Opponent's turn", frame: side.lines[0].at),
                             Row(id: 5, kind: .text, label: "Move 8", frame: side.lines[1].at)]
            default: break
            }
        }
        let outcome = await p.run("Play a game of chess")
        #expect(read)
        if change == "sidebar" || change == "unchanged" {
            #expect(s.pressed == (button ? [1] : []) && s.touched.count == (button ? 0 : 1))
        } else {
            #expect(outcome?.status == .unproven && s.pressed.isEmpty && s.touched.isEmpty)
        }
    }

    @Test(arguments: ["resign dialog", "different square", "unchanged"])
    func aHighlightedChessPointMustStillHitTheSameSquare(_ change: String) async {
        let s = blank(), point = CGPoint(x: room.midX, y: room.midY)
        let box = CGRect(x: point.x - 30, y: point.y - 10, width: 60, height: 20)
        s.rows = [Row(id: 1, kind: .button, label: "e4 White pawn", frame: box)]
        let (p, _) = pilot(Desk(s), [go, #"{"do":"point","x":500,"y":500,"on":"e4 White pawn"}"#])
        p.sight = { _ in see([("Your turn", 300, 100)]) }
        var highlighted = false
        p.emit = { event in
            guard case .touch(_, false) = event, !highlighted else { return }
            highlighted = true
            #expect(s.called(point) == "e4 White pawn")
            // The board and its turn label remain visible behind the sheet.
            if change == "resign dialog" {
                s.dialog = ["Resign this game?"]
                s.rows = [Row(id: 2, kind: .button, label: "Resign", frame: box)]
            } else if change == "different square" {
                s.rows[0].label = "e5 White pawn"
            }
        }
        _ = await p.run("Play a game of chess")
        #expect(highlighted && s.pressed.isEmpty)
        if change == "unchanged" {
            #expect(s.touched == [.click(point, right: false, times: 1, seconds: 0.05)])
        } else {
            #expect(s.touched.isEmpty)
        }
    }

    @Test(arguments: ["source", "destination", "unchanged"])
    func aNewOfferOverEitherEndOfAChessDragBlocksIt(_ change: String) async {
        let s = blank()
        let move = #"{"do":"drag","from":[350,700],"to":[350,500],"on":"e2 to e4"}"#
        let (p, _) = pilot(Desk(s), [go, move])
        var highlighted = false
        p.emit = { if case .touch(_, false) = $0 { highlighted = true } }
        p.sight = { _ in
            let source = highlighted && change == "source" ? "Buy hints" : "e2"
            let destination = highlighted && change == "destination" ? "Buy hints" : "e4"
            return see([("Your turn", 300, 100), (source, 350, 700), (destination, 350, 500)])
        }
        _ = await p.run("Play a game of chess")
        #expect(highlighted && s.pressed.isEmpty)
        #expect(s.touched.count == (change == "unchanged" ? 1 : 0))
    }

    @Test(arguments: ["click", "point", "drag"], [false, true])
    func aResultAtTheFinalCueBlocksTheMoveButATickingClockDoesNot(_ kind: String, _ mate: Bool) async {
        let s = blank()
        s.rows = [Row(id: 1, kind: .button, label: "e2")]
        let move: String
        switch kind {
        case "click": move = #"{"do":"click","id":1}"#
        case "point": move = #"{"do":"point","x":350,"y":700,"on":"e2"}"#
        default: move = #"{"do":"drag","from":[350,700],"to":[350,500],"on":"e2 to e4"}"#
        }
        let (p, _) = pilot(Desk(s), [go, move])
        var highlighted = false
        p.emit = { if case .touch(_, false) = $0 { highlighted = true } }
        p.sight = { _ in
            // Only the picture reports the result. App, window and AX square stay the same.
            let status = highlighted && mate ? "White won by checkmate" : "Your turn"
            return see([(status, 300, 100), (highlighted ? "03:58" : "03:59", 720, 220)], highlighted ? 100 : 0)
        }
        _ = await p.run("Play a game of chess")
        #expect(highlighted)
        #expect(s.pressed == (!mate && kind == "click" ? [1] : []))
        #expect(s.touched.count == (!mate && kind != "click" ? 1 : 0))
    }

    @Test(arguments: [#"{"do":"click","id":1}"#, #"{"do":"point","x":500,"y":500,"on":"Knight"}"#,
                      #"{"do":"drag","from":[350,700],"to":[350,500],"on":"e2 to e4"}"#])
    func stopAtTheLastCuePreventsTheMove(_ move: String) async {
        let s = blank()
        s.rows = [Row(id: 1, kind: .button, label: "Knight")]
        let (p, _) = pilot(Desk(s), [go, move])
        p.sight = { _ in see([("Your turn", 300, 100)]) }
        p.emit = { [weak p] in if case .touch(_, false) = $0 { p?.halt() } }
        let o = await p.run("Play a game of chess")
        #expect(o?.status == .stopped && s.pressed.isEmpty && s.touched.isEmpty)
    }

    @Test func aTurnPerReplyIsNotALimit() {
        for request in ["Play chess and take a turn whenever the opponent moves",
                        "Play chess. Make a move every time it's my turn.",
                        "Play a full game of chess. Whenever the opponent moves, take a turn.",
                        "Play chess and take a turn whenever the opponent moves until checkmate.",
                        "Play chess and take a turn whenever the opponent moves, then tell me who won",
                        "Play chess as White and make a move every time it's my turn. Report the score when I get back.",
                        "Play a game of chess. Whenever the opponent moves, take a turn. Show me the winner."] {
            #expect(ChessMatch.requested(request, in: nil))
        }
        for request in ["Play chess and take a turn when the opponent moves",
                        "Play chess and make a move whenever it is my turn, but stop after three turns.",
                        "Play chess and take a turn whenever the opponent moves until I return.",
                        "Play chess and take a turn whenever the opponent moves, then tell me who won, but stop after three turns.",
                        "Play chess and take a turn whenever the opponent moves until I return. Tell me who won.",
                        "Play chess and take a turn whenever the opponent moves, but ask me first. Tell me who won.",
                        "Play chess and take a turn whenever the opponent moves, but ask me first."] {
            #expect(!ChessMatch.requested(request, in: nil))
        }
    }

    @Test func unattendedGameDoesNotWaiveASeparateApprovalRequest() {
        let s = blank()
        for request in ["Play chess without asking me first", "Play a full game of chess without asking me first.",
                        "Please play a game of chess for me, without asking."] {
            #expect(!ChessMatch.requiresApproval(request, in: s))
            #expect(ChessMatch.requested(request, in: s))
        }
        for request in ["Don't play chess without asking me first.", "Play chess. Do not move without asking.",
                        "Play chess without asking me first, but wait for my approval before each move."] {
            #expect(ChessMatch.requiresApproval(request, in: s))
            #expect(!ChessMatch.requested(request, in: s))
        }
    }

    @Test func aRequestedSuggestionCannotDispatchAnAction() async {
        let goal = "Show me the best chess move, but ask before playing it."
        let valid = #"{"do":"answer","say":"g1f3"}"#
        for answer in [valid, go, #"{"do":"answer","say":"g1g1"}"#,
                       #"{"do":"answer","say":"g1f3","do":"play"}"#,
                       valid + "\n" + #"{"do":"key","keys":"left"}"#] {
            let s = blank()
            s.bundle = "com.apple.Chess"
            let (p, brain) = pilot(Desk(s), [answer, go])
            p.sight = { _ in see([("Your turn", 300, 90), ("1. e4 e5", 310, 140), ("private chat", 900, 70)]) }
            let result = await p.run(goal)
            #expect(result?.status == .ask && result?.say.contains("g1 to f3") == (answer == valid))
            #expect(brain.asked.count == 1 && brain.asked.first?.contains("private chat") == false)
            p.forgetOpenedApp(keepPlan: true) // Ordinary push-to-talk dismissal.
            for confirmation in ["yes", "yes please", "play it", "please play it", "yes, please play it", "play it now", "play the move"] {
                let no = await p.run(confirmation)
                #expect(no?.status == .ask && brain.asked.count == 1)
            }
            #expect(s.pressed.isEmpty && s.touched.isEmpty)
        }
    }

    @Test func adviceUsesCompleteAccessibilityHistoryWithoutAPicture() async {
        for change in ["none", "different", "partial"] {
            let s = blank(), frame = CGRect(x: 120, y: 210, width: 90, height: 30)
            s.bundle = "com.apple.Chess"
            var scans = 0, pictures = 0
            s.onRead = { win in
                scans += 1
                win.partial = change == "partial"
                let line = change == "different" && scans >= 3 ? "1. d4 d5" : "1. e4 e5 2. Nf3 Nc6"
                win.rows = [Row(id: 1, kind: .text, label: "Your turn", frame: frame),
                            Row(id: 2, kind: .text, label: line, frame: frame.offsetBy(dx: 0, dy: 45)),
                            Row(id: 3, kind: .text, label: "private message")]
            }
            let (p, brain) = pilot(Desk(s), [#"{"do":"answer","say":"f1b5"}"#])
            p.sight = { _ in pictures += 1; return nil }
            let result = await p.run("Show me the best chess move, but ask before playing it.")
            #expect(result?.status == .ask && result?.say.contains("f1 to b5") == (change == "none"))
            #expect(pictures == 0 && s.pressed.isEmpty && s.touched.isEmpty)
            if change == "partial" { #expect(brain.asked.isEmpty) }
            else {
                #expect(brain.asked.count == 1)
                #expect(brain.asked.first?.contains("1.e4 e5 2.Nf3 Nc6") == true)
                #expect(brain.asked.first?.contains("private message") == false)
            }
        }
    }

    @Test func aBrowserGridWithOneAdjacentTableCanSupplyAdviceWithoutAnImage() async {
        let s = blank()
        s.isBrowser = true; s.url = "https://lichess.org/first"; s.title = "Chess"
        s.rows = [Row(id: 0, kind: .text, label: "Your turn", frame: see([("Your turn", 300, 100)]).lines[0].at)]
            + splitChessRows(room)
        let (p, brain) = pilot(Desk(s), [#"{"do":"answer","say":"f1b5"}"#])
        var pictures = 0
        p.sight = { _ in pictures += 1; return nil }
        let result = await p.run("Show me the best chess move, but ask before playing it.")
        #expect(result?.status == .ask && result?.say.contains("f1 to b5") == true)
        #expect(brain.asked.count == 1 && brain.asked.first?.contains("1.e4 e5 2.Nf3 d6") == true)
        #expect(pictures == 0 && s.pressed.isEmpty && s.touched.isEmpty)
    }

    @Test func noSuggestionForAGuestOrAnOutdatedPosition() async {
        for guest in [true, false] {
            let s = blank()
            s.bundle = "com.apple.Chess"
            let (p, brain) = pilot(Desk(s), [#"{"do":"answer","say":"g1f3"}"#])
            var reads = 0
            p.sight = { _ in
                reads += 1
                return see([("Your turn", 300, 90), (reads > 2 ? "2. Nf3 Nc6" : "1. e4 e5", 310, 140)])
            }
            let result = await p.run("Play a full game of chess. Show me the best move, but don’t play it without asking me first.", guest: guest)
            #expect(result?.status == .ask && result?.say.contains("g1 to f3") == false)
            #expect(reads == (guest ? 0 : 3) && brain.asked.count == (guest ? 0 : 1))
            #expect(s.pressed.isEmpty && s.touched.isEmpty)
        }
    }

    @Test func previousGameCannotSetTheLiveMoveNumber() {
        let view = see([("White to move", 190, 100), ("2. Nf3 Nc6", 180, 220), ("23. Rxd8+ Kxd8", 920, 240)])
        let first = ChessMatch.Board(view, [], goal: "Play chess as White")
        #expect(first.recordedPly == 4 && !first.waiting)
        #expect(ChessMatch.Board(view, []).needsSide)
        let changed = ChessMatch.Board(see([("White to move", 190, 100), ("2. Nf3 Nc6", 180, 220),
                                           ("24. Qg4", 920, 240)]), [], tracking: first)
        #expect(!changed.advanced(from: first))
        for score in ["1-0", "White won"] {
            let next = ChessMatch.Board(see([("Black to move", 190, 100), ("3. Bb5", 180, 220),
                                            ("23. Rxd8+ Kxd8", 920, 240), (score, 910, 110)]), [], tracking: first)
            #expect(next.recordedPly == 5 && next.waiting && next.advanced(from: first))
            #expect(next.localResults(replacing: first).isEmpty)
            let transient = ChessMatch.Board(see([("Black to move", 190, 100), ("24. Qg4", 920, 240)]), [], tracking: next)
            #expect(transient.recordedPly == 0)
        }
        let last = ChessMatch.Board(see([("White won", 190, 100), ("4. Qxf7#", 180, 135)]), [], tracking: first)
        #expect(last.confirms("White won", replacing: first))
        #expect(last.matingMove("White won", replacing: first, after: 5) != nil)
    }

    @Test func shiftingAHistoryIntoTheLiveColumnIsNotProgress() {
        let first = ChessMatch.Board(see([("Your turn", 190, 100), ("2. Nf3 Nc6", 180, 220),
                                          ("23. Rxd8+ Kxd8", 950, 220)]), [])
        let next = ChessMatch.Board(see([("Opponent's turn", 190, 100), ("3. Bb5", 180, 220)]), [], tracking: first)
        let scoreOnly = ChessMatch.Board(see([("White won", 120, 100), ("1-0", 120, 130)]), [], tracking: next)
        #expect(scoreOnly.lostTurn && scoreOnly.localResults(replacing: next).isEmpty)
        #expect(scoreOnly.localScores(replacing: next).isEmpty)
        let shifted = ChessMatch.Board(see([("Your turn", 120, 100), ("23... Kxd8", 120, 220),
                                            ("White won", 120, 110), ("1-0", 120, 130)]), [], tracking: next)
        let exact = ChessMatch.Board(see([("Black resigned", 193, 102)]), [], tracking: next)
        #expect(exact.confirmAtAnchor && exact.localResults(replacing: next) == ["Black resigned"])
        let early = ChessMatch.Board(see([("Black resigned", 190, 100)]), [], tracking: first)
        #expect(early.lostTurn && early.localResults(replacing: first).isEmpty)
        let moved = ChessMatch.Board(see([("Black resigned", 120, 100)]), [], tracking: next)
        #expect(moved.lostTurn && moved.localResults(replacing: next).isEmpty)
        #expect(shifted.lostTurn && !shifted.advanced(from: next) && !shifted.follows(next))
        #expect(shifted.recordedPly == 0 && shifted.localScores(replacing: next).isEmpty)
        #expect(shifted.localResults(replacing: next).isEmpty && !shifted.canSuggest)
        let bare = ChessMatch.Board(see([("White won", 120, 100)]), [], tracking: shifted)
        #expect(bare.localResults(replacing: next).isEmpty)
        let back = ChessMatch.Board(see([("Your turn", 190, 100), ("3. Bb5 a6", 180, 220)]), [], tracking: bare)
        #expect(back.follows(next) && back.advanced(from: next) && back.recordedPly == 6)
        // The same opening in two panels is not a reflow when both remain.
        let start = ChessMatch.Board(see([("Your turn", 190, 100), ("1. e4 e5", 180, 220),
                                          ("2. Nf3 Nc6", 950, 220)]), [])
        let both = ChessMatch.Board(see([("Your turn", 190, 100), ("2. Nf3 Nc6", 180, 220),
                                         ("2. Nf3 Nc6", 950, 220)]), [], tracking: start)
        #expect(both.follows(start) && both.advanced(from: start))
    }

    @Test(arguments: [true, false])
    func thePrintedPairAndTheAccessibilityReplyMustAgree(_ printedPair: Bool) {
        let prior = ChessMatch.Board(see([("Opponent's turn", 190, 100), ("2. Nf3", 180, 220)]), [])
        func next(_ reply: String) -> ChessMatch.Board {
            let pair = "2. Nf3 Nc6", black = "2... \(reply)"
            let view = see([("Your turn", 190, 100), (printedPair ? pair : black, 180, 220)])
            let row = Row(id: 2, kind: .text, label: printedPair ? black : pair, frame: view.lines[1].at.offsetBy(dx: 3, dy: 1))
            return ChessMatch.Board(view, [row], tracking: prior)
        }
        let agreed = next("Nc6")
        #expect(agreed.follows(prior) && agreed.canSuggest && agreed.recordedPly == 4)
        #expect(agreed.advanced(from: prior))
        let conflict = next("d6")
        #expect(conflict.lostTurn && !conflict.canSuggest && !conflict.advanced(from: prior))
    }

    @Test(arguments: [true, false])
    func anOlderDisagreementBlocksAdviceButNotTheLiveReply(_ agreeOnFour: Bool) async {
        func read(_ white: String, replied: Bool) -> (Sight, [Row]) {
            let moves = ["1. e4 e5", "2. d4 d6", "3. Nc3 Nf6", "4. Be2 Be7", "5. h3 O-O",
                         "6. \(white)" + (replied ? " Nc6" : "")]
            let lines: [(String, Double, Double)] = moves.enumerated().map { i, move in
                (move, 180, 160 + Double(i) * 40)
            }
            var view = see([(replied ? "Your turn" : "Opponent's turn", 190, 100)] + lines)
            view.image = nil  // No independent picture to advise from.
            // Only OCR saw the turn. The advice path must compare both histories.
            let rows = moves.enumerated().map { i, move in
                var label = i == 3 && !agreeOnFour ? "4. Bd3 Be7" : move
                if i == 5 && replied { label = "6. \(white) 6... Nc6" }
                return Row(id: i + 1, kind: .text, label: label, frame: view.lines[i + 1].at)
            }
            return (view, rows)
        }
        let (start, before) = read("Nf3", replied: false)
        let prior = ChessMatch.Board(start, before)
        #expect(prior.hasBoundHistory && prior.waiting && prior.recordedPly == 11)
        let (view, rows) = read("Nf3", replied: true)
        let next = ChessMatch.Board(view, rows, tracking: prior)
        #expect(next.follows(prior) && next.advanced(from: prior) && next.recordedPly == 12)
        #expect(next.notation.count == (agreeOnFour ? 6 : 0))

        // Even if both readings agree on Nc6, they cannot replace the bound Nf3.
        let (other, altered) = read("a3", replied: true)
        let changed = ChessMatch.Board(other, altered, tracking: prior)
        #expect(changed.lostTurn && !changed.advanced(from: prior) && !changed.canSuggest)

        let s = blank()
        s.bundle = "com.apple.Chess"; s.rows = rows
        let (p, brain) = pilot(Desk(s), [#"{"do":"answer","say":"d4d5"}"#])
        p.sight = { _ in view }
        let answer = await p.run("Show me the best chess move, but ask before playing it.")
        #expect(answer?.status == .ask && answer?.say.contains("d4 to d5") == agreeOnFour)
        #expect(brain.asked.count == (agreeOnFour ? 1 : 0))
        #expect(s.pressed.isEmpty && s.touched.isEmpty)
    }

    @Test func theLivePairMustCarryOurMoveWhenTheOtherPanelDisappears() {
        let prior = ChessMatch.Board(see([("Opponent's turn", 190, 100), ("2. Nf3", 180, 220),
                                          ("Previous game", 950, 60), ("2... Nc6", 950, 220)]), [])
        #expect(prior.waiting && prior.recordedPly == 3)
        func next(_ row: String) -> ChessMatch.Board {
            ChessMatch.Board(see([("Your turn", 190, 100), (row, 180, 220)]), [], tracking: prior)
        }
        let continued = next("2. Nf3 Nc6")
        #expect(continued.follows(prior) && continued.canSuggest && continued.advanced(from: prior))
        #expect(continued.recordedPly == 4)
        for row in ["2. Bc4 Nc6", "2... Nc6"] {
            let displaced = next(row)
            #expect(displaced.lostTurn && !displaced.canSuggest && !displaced.advanced(from: prior))
        }
    }

    @Test func aDetachedResultCanGrowFromEitherEdgeOfTheLiveTurn() {
        let frame = CGRect(x: 0, y: 0, width: 1000, height: 1000)
        let turn = CGRect(x: 190, y: 100, width: 70, height: 20)
        func board(_ lines: [Sight.Line], after prior: ChessMatch.Board? = nil) -> ChessMatch.Board {
            ChessMatch.Board(Sight(image: nil, lines: lines, frame: frame), [], tracking: prior)
        }
        let list = turn.offsetBy(dx: 0, dy: 120)
        let first = board([.init("Your turn", turn), .init("2. Nf3 Nc6", list),
                           .init("23. Rxd8+ Kxd8", list.offsetBy(dx: 700, dy: 0))])
        let live = board([.init("Your turn", turn), .init("3. Bb5 a6", list)], after: first)
        #expect(live.advanced(from: first) && live.follows(first))
        func ending(_ x: CGFloat, _ y: CGFloat = 100) -> Sight.Line {
            Sight.Line("Black resigned", CGRect(x: x, y: y, width: 110, height: 20))
        }
        for x in [turn.minX, turn.maxX - 110] {
            let label = ending(x)
            let result = board([label], after: live)
            #expect(result.confirmAtAnchor && result.localResults(replacing: live) == ["Black resigned"])
            // Alignment alone never authorizes a result before independent progress.
            #expect(board([label], after: first).localResults(replacing: first).isEmpty)
        }
        for label in [ending(120), ending(190, 130), ending(860)] {
            let displaced = board([label], after: live)
            #expect(!displaced.confirmAtAnchor && displaced.localResults(replacing: live).isEmpty)
        }
    }

    @Test(arguments: ["score", "winner", "heading", "turn", "recover one", "recover two"])
    func anOldPanelReplacingTheGameCannotSupplyAResultOrAnotherTurn(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        s.isBrowser = true; s.url = "https://lichess.org/first"
        let (p, brain) = pilot(Desk(s), [go, key + "\n" + key, key])
        let sidebar: [(String, Double, Double)] = [("Previous game", 950, 60), ("23. Rxd8+ Kxd8", 950, 220), ("1-0", 950, 130)]
        let recover = mode == "recover one" ? 1 : mode == "recover two" ? 2 : 0
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("White to move", 190, 100), ("2. Nf3 Nc6", 180, 220)] + sidebar) }
            reads += 1
            if reads > 8 { p.halt() }
            if reads == 1 { return see([("Black to move", 190, 100), ("3. Bb5", 180, 220)] + sidebar, 50) }
            if recover > 0 && reads > 1 + recover {
                if s.touched.count == 1 { return see([("White to move", 190, 100), ("3. Bb5 a6", 180, 220)], 150) }
                return see([("White won", 190, 100), ("4. Qxf7#", 180, 135), ("1-0", 190, 150)], 200)
            }
            var panel: [(String, Double, Double)] = [("1-0", 120, 130)]
            panel.append((mode == "heading" ? "Previous game" : "23. Rxd8+ Kxd8", 120, mode == "heading" ? 60 : 220))
            if mode != "score" { panel.append((mode == "turn" ? "White to move" : "White won", 120, 100)) }
            return see(panel, 100)
        }
        let result = await p.run("Play chess as White. Tell me the final score. Explain your best move.")
        let say = result?.say ?? ""
        if recover > 0 {
            #expect(result?.status == .done && say.contains("White won") && say.contains("1-0") && say.contains("4.Qxf7#"))
            #expect(s.touched.count == 2 && brain.asked.count == 3)
        } else {
            #expect(result?.status == .unproven && !say.contains("White won") && !say.contains("1-0"))
            #expect(reads == 4 && s.touched.count == 1 && brain.asked.count == 2)
        }
    }

    @Test(arguments: ["1. d4 d5", "3. Bc4 Nf6", ""]) func aFreshGameInTheSameTabCannotReceiveTheFirstPlannedMove(_ moves: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        s.isBrowser = true; s.url = "https://lichess.org/first"
        let (p, brain) = pilot(Desk(s), [go, key, key])
        var changed = 0
        p.sight = { _ in
            if brain.asked.count < 2 { return see([("Your turn", 190, 100), ("3. Bb5 a6", 180, 220)]) }
            changed += 1
            if changed > 3 { p.halt() }
            return see([("Your turn", 190, 100), (moves, 180, 220)], 100)
        }
        let result = await p.run("Play a game of chess")
        #expect(result?.status == .unproven && changed == 3)
        #expect(s.touched.isEmpty && brain.asked.count == 2)
    }

    @Test(arguments: ["planning", "highlight"], [false, true])
    func aShiftedHistoryLineCanShowAnotherTurnBeforeTheClick(_ stage: String, _ advanced: Bool) async {
        let s = blank(), move = #"{"do":"point","x":700,"y":800,"on":"d2"}"#
        s.isBrowser = true; s.url = "https://lichess.org/first"
        let (p, brain) = pilot(Desk(s), [go, move])
        let opening = "1. e4 e5 2. Nf3 Nc6"
        var highlighted = false, shifted = false
        p.emit = { if case .touch(_, false) = $0 { highlighted = true } }
        p.sight = { _ in
            // A whole move pair can arrive between frames. It is still White's
            // turn and the same pawn is still on d2 in both positions.
            if stage == "planning" ? brain.asked.count >= 2 : highlighted { shifted = true }
            let line = shifted && advanced ? opening + " 3. Bb5 a6" : opening
            return see([("Your turn", 300, 100), (line, 300, shifted ? 350 : 220), ("d2", 700, 800)])
        }
        _ = await p.run("Play chess as White")
        #expect(shifted && s.pressed.isEmpty)
        if stage == "highlight" { #expect(highlighted) }
        #expect(s.touched.count == (advanced ? 0 : 1))
    }

    @Test(arguments: ["unchanged", "different opening", "replay", "partial", "gone"])
    func aSideTableMustStillBelongToTheSameGameBeforeTheFirstClick(_ change: String) async {
        let s = blank(), point = #"{"do":"point","x":350,"y":700,"on":"e2"}"#
        s.isBrowser = true; s.url = "https://lichess.org/first"
        let (p, brain) = pilot(Desk(s), [go, point + "\n" + point])
        var reads = 0
        p.sight = { _ in
            s.rows = splitChessRows(room)
            if brain.asked.count < 2 { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 4 { p.halt() }
            if !s.touched.isEmpty { return see([("Opponent resigned", 300, 100)], 100) }
            // Same URL, count, last move and turn. Only the first move differs.
            if change == "different opening" { s.rows[65].label = "d4" }
            if change == "gone" { s.rows.removeLast(6) }
            if change == "partial" { s.partial = true }
            if change == "replay" { return see([("Your turn", 300, 100), ("Previous game", 660, 150)]) }
            return see([("Your turn", 300, 100)])
        }
        let result = await p.run("Play a game of chess")
        #expect(brain.asked.count == 2 && reads > 0)
        if change == "unchanged" {
            #expect(result?.status == .done && s.touched.count == 1)
        } else {
            #expect(result?.status == .unproven && s.touched.isEmpty && s.pressed.isEmpty)
        }
    }

    @Test func aResizedChessboardNeedsFreshTargetsBeforeTheFirstClick() async {
        let s = blank(), old = #"{"do":"point","x":350,"y":700,"on":"e2"}"#
        let fresh = #"{"do":"point","x":500,"y":500,"on":"f4"}"#
        s.isBrowser = true; s.url = "https://lichess.org/first"
        let (p, brain) = pilot(Desk(s), [go, old, fresh])
        let larger = CGRect(x: room.minX, y: room.minY, width: 1000, height: 750)
        var reads = 0
        p.sight = { _ in
            if brain.asked.count < 2 {
                s.rows = splitChessRows(room)
                return see([("Your turn", 300, 100)])
            }
            reads += 1
            if reads > 5 { p.halt() }
            s.place = larger
            s.rows = splitChessRows(larger)
            let text = s.touched.isEmpty ? "Your turn" : "Opponent resigned"
            let turn = Sight.Line(text, CGRect(x: larger.minX + 270, y: larger.minY + 65, width: 60, height: 20))
            return Sight(image: Data([1]), lines: [turn], frame: larger)
        }
        let result = await p.run("Play a game of chess")
        #expect(result?.status == .done && brain.asked.count == 3)
        #expect(s.touched == [.click(CGPoint(x: larger.midX, y: larger.midY), right: false, times: 1, seconds: 0.05)])
    }

    @Test func sideAnswerResumesOnlyTheWaitingGame() async {
        for change in ["none", "draw", "page", "window", "position", "turn", "indirect"] {
            let s = blank()
            s.isBrowser = true; s.url = "https://lichess.org/first"
            let (p, brain) = pilot(Desk(s), [go, #"{"do":"key","keys":"left"}"#])
            let outcome = change == "draw" ? "Stalemate" : "Black resigned"
            let request = change == "draw" ? "Play chess and win or draw" : "Play a game of chess for me"
            var changed = false
            p.sight = { _ in
                if !s.touched.isEmpty { return see([(outcome, 190, 100)]) }
                let turn = changed && change == "turn" ? "Black to move" : "White to move"
                let moves = changed && change == "position" ? "1. d4 d5" : "1. e4 e5"
                return see([(turn, 190, 100), (moves, 190, 180)])
            }
            let question = await p.run(request, direct: true)
            #expect(question?.status == .ask && question?.say.contains("White or Black") == true)
            #expect(brain.asked.count == 1 && s.touched.isEmpty)
            p.forgetOpenedApp(keepPlan: true)
            changed = true
            if change == "window" { s.key += 1 }
            if change == "page" { s.url = "https://lichess.org/second" }
            let quick = await p.run("White", quick: true, direct: true)
            #expect(quick == nil && brain.asked.count == 1)
            let result = await p.run("White", direct: change != "indirect")
            if change == "none" || change == "draw" {
                #expect(result?.status == .done && result?.say.contains(outcome) == true)
                #expect(s.touched.count == 1 && brain.asked.count == 2)
                #expect(brain.asked.last?.contains(request) == true)
                #expect(brain.asked.last?.contains("picked white as our side") == true)
            } else {
                #expect(result?.status == .ask && brain.asked.count == 1 && s.touched.isEmpty)
            }
        }
    }

    @Test func aChangeOfColourStopsTheRestOfAPlannedSequence() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go, key + "\n" + key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("White to move", 190, 100), ("2. Nf3 Nc6", 180, 220), ("23. Rxd8+ Kxd8", 920, 240)]) }
            reads += 1
            if reads == 1 { return see([("Black to move", 190, 100), ("3. Bb5", 180, 220), ("White won", 920, 240)]) }
            return see([("Black resigned", 190, 100)])
        }
        let result = await p.run("Play a game of chess as White")
        #expect(result?.status == .done && result?.say.contains("Black resigned") == true)
        #expect(reads >= 3)
        #expect(s.touched.count == 1 && brain.asked.count == 2)
    }

    @Test func anAnchoredResignationMustSurviveTheConfirmation() async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [go, key + "\n" + key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("White to move", 190, 100), ("2. Nf3 Nc6", 180, 220), ("23. Rxd8+ Kxd8", 920, 240)]) }
            reads += 1
            if reads == 1 { return see([("Black to move", 190, 100), ("3. Bb5", 180, 220)]) }
            return see([("Black resigned", reads == 2 ? 190 : 120, 100)])
        }
        let result = await p.run("Play a game of chess as White")
        #expect(result?.status == .unproven && result?.say.contains("Black resigned") == false)
        #expect(s.touched.count == 1 && brain.asked.count == 2)
    }

    @Test func moveApprovalPrecedesBothKindsOfPlay() async {
        for goal in ["Play a full game of chess. Show me the best move, but don’t play it without asking me first.",
                     "Play chess. Let me approve each move.",
                     "Play chess. Wait for my approval before playing.",
                     "Play a full game of chess. Ask each turn.",
                     "Play a full game of chess. Only move when I say so.",
                     "Play a full game of chess. Show me the best move, but don't play it without asking.",
                     "Play a full game of chess. Wait for me to approve each move.",
                     "Play a full game of chess. Make your moves once I confirm.",
                     "Play a full game of chess. Make your moves once I give the go-ahead.",
                     "Play chess. Don’t play without my permission.",
                     "Ask before each move."] {
            let s = blank()
            s.bundle = "com.apple.Chess"
            #expect(!ChessMatch.requested(goal, in: s))
            #expect(!ChessMatch.requiresApproval("Ask me before playing a song.", in: s))
            for response in [go, #"{"do":"key","keys":"left"}"#] {
                let (p, brain) = pilot(Desk(s), [response])
                let o = await p.run(goal)
                #expect(o?.status == .ask && s.touched.isEmpty && s.pressed.isEmpty && brain.asked.isEmpty)
            }
        }
        #expect(!ChessMatch.requiresApproval("Ask me before playing a song.", in: nil))
    }

    @Test func thinkingCannotEndAnUnplayedMatch() async {
        let s = blank()
        let (p, b) = pilot(Desk(s), [#"{"do":"think","needs":"nothing"}"#, #"{"do":"ask","say":"Which board?"}"#])
        p.sight = { _ in see([("Your turn", 300, 90)]) }
        let o = await p.run("Play a chess game")
        #expect(o?.status == .ask && b.asked.last?.contains("Use play") == true)
    }

    @Test func aGuestCannotRequestAutomaticPicturesOfASparseWindow() async {
        for guest in [true, false] {
            let s = blank(), seen = Notes()
            let (p, b) = pilot(Desk(s), [#"{"do":"ask","say":"Which item?"}"#])
            p.sight = { _ in seen.add("camera"); return see([("private pixels", 200, 100)]) }
            _ = await p.run("Inspect the visible controls for this request", guest: guest)
            #expect(!b.asked.isEmpty)
            #expect(seen.all.isEmpty == guest)
            #expect(b.asked.contains(where: { $0.contains("private pixels") }) == !guest)
        }
    }

    @Test func oneHourWithoutProgressIsDifferentFromOneHourOfPlay() {
        var game = GameProgress(at: .zero, initial: ["1-0"])
        let old = game.observed(["1-0"], moved: true, at: .seconds(3590))
        #expect(old == nil && !game.idle(at: .seconds(3601)))
        _ = game.observed([], moved: false, at: .seconds(5000))
        let stale = game.observed(["1-0"], moved: false, at: .seconds(7189))
        #expect(stale == nil && game.idle(at: .seconds(7190)))
    }

    @Test func moneyIsNoMove() async {
        let s = blank(), n = Notes(), (p, _) = pilot(Desk(s), [go, #"{"do":"point","x":500,"y":500,"on":"continue"}"#]); p.sight = { _ in see([("Buy 100 gems", 500, 500)]) }; p.approve = { n.add($0); return false }
        let o = await p.run("play this game for me"); #expect(o?.status == .declined && s.touched.isEmpty && n.all == ["Buy 100 gems"])
    }
    @Test func onlyInThatWindow() async {
        let s = blank(), d = Desk(s), other = Fake(form); other.key = 9; other.app = "Mail"; other.bundle = "test.mail"; s.onTouch = { _, _ in d.front = other }
        let (p, _) = pilot(d, [go, #"{"do":"key","keys":"left"}"# + "\n" + #"{"do":"key","keys":"right"}"#]); p.sight = { _ in see([("x", 1, 1)]) }
        let o = await p.run("play this game for me"); #expect(o?.status == .stopped && s.touched.count == 1 && other.touched.isEmpty)
    }
    @Test func notInAnotherBrowserWindow() async {
        let s = blank(), d = Desk(s), bank = blank(); s.isBrowser = true; bank.isBrowser = true; bank.key = 9; s.onTouch = { _, _ in d.front = bank }
        let (p, _) = pilot(d, [go, #"{"do":"key","keys":"left"}"#, #"{"do":"key","keys":"left"}"#]); p.sight = { _ in see([("x", 1, 1)]) }
        let o = await p.run("play this game for me")
        #expect(o?.status == .stopped)
        #expect(s.touched.count == 1)
        #expect(bank.touched.isEmpty)
    }
    @Test(arguments: [false, true]) func losingTheGameDuringCaptureIsDifferentFromCaptureFailure(switchWindow: Bool) async {
        let s = blank(), d = Desk(s), bank = blank()
        s.isBrowser = true; bank.isBrowser = true; bank.key = 9
        let (p, _) = pilot(d, [go, #"{"do":"key","keys":"left"}"#, #"{"do":"key","keys":"left"}"#])
        p.sight = { _ in
            if !s.touched.isEmpty {
                guard switchWindow else { return nil }
                d.front = bank
            }
            return see([("x", 1, 1)])
        }
        let o = await p.run("play this game for me")
        #expect(o?.status == (switchWindow ? .stopped : .fail))
        #expect(s.touched.count == 1)
        #expect(bank.touched.isEmpty)
    }
    @Test func waitingIsNotLooking() async {
        let s = blank(), (p, b) = pilot(Desk(s), [go, #"{"do":"wait","seconds":0.1}"# + "\n" + #"{"do":"done","say":"won"}"#, #"{"do":"done","say":"won now"}"#]); p.sight = { _ in see([("x", 1, 1)]) }
        let o = await p.run("play this game for me"); #expect(o?.say == "won now" && b.asked.count == 3)
    }
    @Test func neverInATerminal() async { let s = blank(); s.bundle = "com.apple.Terminal"; let (p, _) = pilot(Desk(s), [go]); p.sight = { _ in see([("$", 1, 1)]) }; let o = await p.run("play this game for me"); #expect(o?.status == .fail && s.touched.isEmpty) }
    @Test func isToldToPlayOn() async {
        let s = blank(), (p, b) = pilot(Desk(s), [#"{"do":"point","x":5,"y":5,"on":"tile 1"}"# + "\n" + #"{"do":"see"}"#, go, #"{"do":"done","say":"won"}"#]); p.sight = { _ in see([("x", 5, 5)]) }
        let o = await p.run("play this game for me"); #expect(o?.say == "won" && b.asked[1].contains("you have begun") && b.asked[2].contains("You are now playing"))
    }
    @Test func onlyTheUserStartsIt() async {
        for (goal, bundle) in [("summarize this page", "test.browser"), ("put a video of cats on", "test.browser"), ("play this game for me", "com.apple.mail"), ("play this game for me", "com.tinyspeck.slackmacgap")] {
            let s = blank(); s.bundle = bundle; let (p, _) = pilot(Desk(s), [go, #"{"do":"point","x":5,"y":5,"on":"Archive"}"#]), n = Notes(); p.sight = { _ in see([("Archive", 5, 5)]) }; p.approve = { n.add($0); return false }
            let o = await p.run(goal); #expect(o?.status == .declined && s.touched.isEmpty && n.all.first?.hasPrefix("Play in") == true, "\(goal) \(bundle)")
        }
    }
    @Test func noKeysOnTheWholeScreen() async {
        let s = blank(), d = Desk(s), (p, b) = pilot(d, [#"{"do":"see","of":"screen"}"#, #"{"do":"hold","keys":"cmd+v"}"#, #"{"do":"fail","say":"no"}"#]); d.all = Display(1, room, Closed()); p.sight = { _ in see([("x", 5, 5)]) }; p.approve = { _ in true }
        _ = await p.run("paste it"); #expect(s.touched.isEmpty && b.asked.last?.contains("no keys while you look") == true)
    }
    @Test func needsEyes() async {
        let s = blank(), (p, _) = pilot(Desk(s), [go]); let o = await p.run("play this game for me")
        #expect(o?.status == .fail && o?.say.contains("Settings") == true)
        #expect(o?.say.contains("Screen Recording") == true && o?.say.contains("Pictures of windows") == false)
    }
    @Test(.timeLimit(.minutes(1))) func stop() async {
        let s = blank(), (p, _) = pilot(Desk(s), [go] + (0..<200).map { _ in #"{"do":"wait","seconds":10}"# }); p.sight = { _ in see([("x", 1, 1)]) }
        // Counted from the stop itself: all tests begin at once, and on a small machine this one may wait for its turn.
        let stop = Task { () -> Date in try? await Task.sleep(for: .milliseconds(200)); let at = Date(); p.halt(); return at }
        let o = await p.run("play this game for me"), over = Date(), asked = await stop.value; #expect(o?.status == .stopped && over.timeIntervalSince(asked) < 3)
    }
    @Test(arguments: ["play this game for me", "play chess for me", "play the game", "keep playing"]) func isNoShortCommand(_ t: String) { #expect(reflex(t, blank()) == nil) }
}

@Suite struct Commands {
    private func services() -> MacServices { let s = MacServices(store: temporary()); return s }
    @Test func tellsWhatItPrinted() throws {
        let s = services(); #expect(try s.run("echo hello; echo there >&2").contains("hello") && s.run("echo there >&2").contains("there")); let e = #expect(throws: Failed.self) { try s.run("echo hello; exit 3") }; #expect(e?.printed == "hello" && e?.description.contains("hello") == false)
        #expect(try s.run("yes | head -c 300000").count < 4000); #expect(throws: Trouble.self) { try s.run("echo x && sudo ls") }; #expect(throws: Trouble.self) { try s.run("  ") }
        for c in ["/usr/bin/sudo ls", "\\sudo ls", "'sudo' ls", "SUDO ls", "ls \u{202E}x", String(repeating: "a", count: 3001)] { #expect(throws: Trouble.self, "\(c.prefix(20))") { try s.run(c) } }
        #expect(try s.run("pwd").contains(NSHomeDirectory()))
    }
    @Test func ends() {
        let s = services(), from = Date(); #expect(throws: Unsure.self) { try s.run("sleep 30 & sleep 30", 0.3) }; s.stopped = { true }; #expect(throws: Halt.self) { try s.run("sleep 30") }; #expect(Date().timeIntervalSince(from) < 5)
    }
    @Test func nothingIsLeftBehind() throws {
        let s = services(), mark = "3\(Int.random(in: 1000...9999)).25"
        #expect(throws: Unsure.self) { try s.run("trap '' TERM; (sleep \(mark)) & sleep \(mark) | cat", 0.4) }
        Thread.sleep(forTimeInterval: 0.2)
        let p = Process(), o = Pipe(); p.executableURL = URL(fileURLWithPath: "/usr/bin/pgrep"); p.arguments = ["-f", "^sleep \(mark)"]; p.standardOutput = o; try p.run(); p.waitUntilExit()
        #expect(o.fileHandleForReading.readDataToEndOfFile().isEmpty)
    }
    @Test func aYesForEachOne() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), [#"{"do":"run","command":"touch /tmp/never"}"#]), n = Notes(); p.approve = { n.add($0); return false }
        let o = await p.run("run touch /tmp/never"); #expect(o?.status == .declined && n.all.first?.contains("touch /tmp/never") == true)
    }
    @Test func wifi() { #expect(MacServices.wifi("Hardware Port: Ethernet\nDevice: en1\n\nHardware Port: Wi-Fi\nDevice: en0\nEthernet Address: x") == "en0") }
}

@Suite struct Digits {
    @Test func threeAreOne() { #expect(Eyes.third("777") == "7" && Eyes.third("16 16 16") == "16" && Eyes.third("128128128") == "128" && Eyes.third("778") == nil && Eyes.third("77") == nil && Eyes.third("") == nil) }
}

@Suite struct OwnWindow {
    @Test func recognisesOwnProcess() {
        #expect(AX.isSelf(AXUIElementCreateApplication(getpid())))
        #expect(!AX.isSelf(AXUIElementCreateApplication(1)))
    }
}

@Suite struct ChessRecaps {
    @Test(arguments: ["opposite", "reverse", "name then score", "score then name", "two scores", "agree", "sidebar"])
    func aBareFirstReadingCannotHideConflictingWinners(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 3 { p.halt() }
            if reads == 1 { return see([("Checkmate", 300, 100)], 180) }
            let middle = reads == 2
            var words: [(String, Double, Double)] = []
            if middle { words.append(("Your turn", 300, 120)) }
            if mode == "two scores" || (middle ? mode == "score then name" : mode == "name then score") {
                words.append(("Checkmate", 300, 100))
                words.append((middle ? "1-0" : "0-1", 300, 140))
            } else {
                let white = mode == "agree" || mode == "sidebar" || (mode == "reverse" ? !middle : middle)
                words.append((white ? "Checkmate. White won" : "Checkmate. Black won", 300, 100))
                if middle && mode == "sidebar" { words.append(("0-1", 910, 800)) }
            }
            return see(words, 180)
        }
        let result = await p.run("Play chess until checkmate.")
        let say = result?.say ?? ""
        #expect(reads == 3 && s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        #expect(!say.contains("White") && !say.contains("Black"))
        if mode == "agree" || mode == "sidebar" {
            #expect(result?.status == .done && say.contains("“Checkmate”"))
        } else {
            #expect(result?.status == .unproven && !say.contains("“Checkmate"))
        }
    }

    @Test(arguments: ["Checkmate. White won", "Black won by checkmate", "Checkmate"])
    func aWithheldPartialResultCannotSupplyTheRequestedWinner(_ line: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 1 { p.halt() }
            s.partial = true
            return see([(line, 300, 100)], 180)
        }
        let result = await p.run("Play chess until checkmate. Tell me who won.")
        let say = result?.say ?? ""
        #expect(reads == 1 && s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        #expect(result?.status == .unproven && !say.contains("The board says"))
        #expect(say.contains("couldn't verify who won") && say.contains("couldn't verify checkmate"))
        #expect(!say.contains("White") && !say.contains("Black"))
    }

    @Test(arguments: ["lost method", "late winner", "early winner", "requested winner", "stable"])
    func quoteOnlyTheConfirmedPartOfTheEnding(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 2 { p.halt() }
            if mode == "lost method" || mode == "stable" {
                return see([(mode == "stable" || reads == 1 ? "Checkmate. White won" : "White won", 300, 100)], 180)
            }
            var words: [(String, Double, Double)] = [("Checkmate", 300, 90)]
            if reads == (mode == "early winner" ? 1 : 2) { words.append(("White won", 300, 110)) }
            return see(words, 180)
        }
        let goal = "Play chess until checkmate." + (mode == "requested winner" ? " Tell me who won." : "")
        let result = await p.run(goal)
        let say = result?.say ?? ""
        #expect(reads == 2 && s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        switch mode {
        case "lost method":
            #expect(result?.status == .unproven && say.contains("“White won”") && say.contains("couldn't verify checkmate"))
            #expect(!say.contains("“Checkmate"))
        case "stable":
            #expect(result?.status == .done && say.contains("“Checkmate. White won”"))
        default:
            #expect(say.contains("“Checkmate”") && !say.contains("White"))
            if mode == "requested winner" {
                #expect(result?.status == .unproven && say.contains("couldn't verify who won"))
            } else { #expect(result?.status == .done) }
        }
    }

    @Test(arguments: ["stable", "different", "absent", "partial first", "partial last", "lost header", "flicker"])
    func aFadingTurnKeepsOnlyACorroboratedMatingMove(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play","how":"play one game"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100), ("3. Bc4 Nf6", 300, 135)]) }
            reads += 1
            if reads > 3 { p.halt() }
            let first = reads == 1
            s.partial = mode == "partial first" && first || mode == "partial last" && !first
            var words: [(String, Double, Double)] = [("White won", 300, 100)]
            if first || mode == "flicker" && reads == 2 { words.append(("Your turn", 300, 110)) }
            if reads != 2 || (mode != "lost header" && mode != "flicker") { words.append(("Checkmate", 300, 75)) }
            if first || mode != "absent" {
                words.append((mode == "different" && !first ? "4.Qh5#" : "4.Qxf7#", 300, 135))
            }
            return see(words, 180)
        }
        let out = await p.run("Play chess until checkmate. Explain your best move.")
        let say = out?.say ?? ""
        #expect(reads == (mode == "flicker" ? 3 : 2))
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        #expect(say.contains("White won") && !say.contains("Qh5"))
        if mode == "stable" {
            #expect(out?.status == .done && say.contains("4.Qxf7#") && say.contains("no legal escape"))
        } else {
            #expect(!say.contains("Qxf7") && !say.contains("no legal escape"))
            #expect(out?.status == (mode == "different" || mode == "absent" ? .done : .unproven))
        }
    }

    @Test(arguments: [false, true]) func aCombinedAccessibilityHeaderMustPersist(_ persists: Bool) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 2 { p.halt() }
            let view = see([("White won", 300, 100)], 180)
            s.rows = persists || reads == 1 ? [Row(id: 9, kind: .text, label: "Checkmate. White won", frame: view.lines[0].at)] : []
            return view
        }
        let out = await p.run("Play chess until checkmate.")
        #expect(out?.status == (persists ? .done : .unproven))
        #expect(reads == 2 && s.touched.count == 1 && brain.asked.count == 2)
    }

    @Test(arguments: ["timeout", "agreement", "mate", "stalemate", "header", "vanished"])
    func oneGameStopsEvenWhenTheRequestedEndingIsMissing(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play","how":"play one game"}"#, key, key])
        let draw = mode == "stalemate" || mode == "agreement"
        let requested = draw ? "stalemate" : "checkmate"
        let score = draw ? "1/2-1/2" : "1-0"
        let result = ["timeout": "White won by timeout", "agreement": "Draw by agreement",
                      "stalemate": "Stalemate", "mate": "Checkmate"][mode] ?? "White won"
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 3 { p.halt() }
            var words: [(String, Double, Double)] = [(result, 300, 100), (score, 300, 130)]
            if mode == "header" || mode == "vanished" && reads == 1 { words.append(("Checkmate", 300, 75)) }
            return see(words, 180)
        }
        let response = await p.run("Play chess until \(requested). Tell me the final score.")
        let say = response?.say ?? ""
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        #expect(reads == 2 && say.contains(result) && say.contains(score))
        if ["mate", "stalemate", "header"].contains(mode) {
            #expect(response?.status == .done)
        } else {
            #expect(response?.status == .unproven && say.contains("couldn't verify \(requested)"))
            #expect(!say.contains("verify a win"))
        }
    }

    @Test(arguments: ["generic", "named", "draw", "ordinary", "no report"])
    func theEndAndTheWinnerAreDifferentClaims(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play","how":"play one game"}"#, key + "\n" + key, key])
        let line = mode == "named" ? "Black won" : mode == "draw" ? "Stalemate" : "Game over"
        p.sight = { _ in
            s.touched.isEmpty ? see([("Your turn", 300, 100)]) : see([(line, 300, 100)], 180)
        }
        let goal = mode == "ordinary" ? "Play a full game of chess." :
            mode == "no report" ? "Play chess. Don't tell me who won." :
            mode == "draw" ? "Play chess till we win or draw, whichever comes first. Tell me who won." :
            "Play chess until we win or lose, whichever comes first. Tell me who won."
        let o = await p.run(goal)
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        if mode == "generic" {
            #expect(o?.status == .unproven && o?.say.contains("Game over") == true && o?.say.contains("couldn't verify who won") == true)
        } else {
            #expect(o?.status == .done && o?.say == "The board says “\(line)”.")
        }
    }

    @Test func aBareEndDoesNotIdentifyTheWinner() {
        #expect(ChessMatch.missingWinner("Play chess and report the winner.", "Game over!"))
        #expect(ChessMatch.missingWinner("Play chess. Then show me who won.", "Checkmate"))
        #expect(!ChessMatch.missingWinner("Play chess. Tell me the result.", "Game over"))
        #expect(!ChessMatch.missingWinner("Play chess. Tell me who won.", "Checkmate. White won"))
        #expect(!ChessMatch.missingWinner("Play chess. Do not report the winner.", "Game over"))
    }

    @Test(arguments: ["mate", "plain", "stale", "changed", "missing", "partial", "sidebar", "conflict", "opposite", "stop", "unproven"])
    func aRecapDoesNotReopenPlay(_ mode: String) async {
        let s = blank(), go = #"{"do":"play","how":"play one game"}"#, key = #"{"do":"key","keys":"left"}"#
        let boast = #"{"do":"note","text":"My best move was e4."}"#
        let (p, brain) = pilot(Desk(s), [go, [boast, key, key].joined(separator: "\n"), key])
        // "Win" alone still requires permission to start playing.
        let approval = "Play in Chess. I then make moves there without asking before each one"
        var asked: [String] = []
        p.approve = { question in
            asked.append(question)
            return mode == "unproven" && question == approval
        }
        let result = mode == "opposite" ? "White won" : "Black won by checkmate"
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty {
                return see([("Your turn", 300, 100), (mode == "stale" ? "2. g4 Qh4#" : "2. g4", 300, 145)])
            }
            reads += 1
            if reads > 4 || mode == "stop" && reads == 2 { p.halt() }
            s.partial = mode == "partial"
            var words: [(String, Double, Double)] = [(result, 300, 100)]
            if mode == "sidebar" { words.append(("2. g4 Qh4#", 910, 800)) }
            else if mode != "missing" { words.append((mode == "changed" && reads > 1 ? "2... Qg5#" : "2. g4 Qh4#", 300, 145)) }
            if mode == "conflict" { words.append(("2... Qg5#", 300, 150)) }
            return see(words, 180)
        }
        let goal = mode == "unproven" ? "Win this chess game as White" : "Play chess and stop when it ends"
        let o = await p.run(goal + (mode == "plain" ? "." : ". Explain your best move."))
        let say = o?.say ?? ""
        #expect(asked == (mode == "unproven" ? [approval] : []))
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        #expect(!say.contains("e4") && !say.contains("Qg5"))
        switch mode {
        case "stop", "unproven":
            #expect(o?.status == (mode == "stop" ? .stopped : .unproven))
            #expect(!say.contains("Qh4") && !say.contains("rank"))
        case "plain":
            #expect(o?.status == .done && say == "The board says “\(result)”.")
        case "mate":
            #expect(o?.status == .done && say.contains(result) && reads == 2)
            #expect(say.contains("2...Qh4#") && say.contains("no legal escape") && say.contains("can't rank"))
        default:
            #expect(o?.status == .done && say.contains(result))
            #expect(!say.contains("Qh4") && say.contains("couldn't verify"))
        }
    }

    @Test func refusingPermissionToPlayStillStopsBeforeAMove() async {
        let s = blank(), (p, brain) = pilot(Desk(s), [#"{"do":"play"}"#, #"{"do":"key","keys":"left"}"#])
        var questions: [String] = []
        p.approve = { questions.append($0); return false }
        let result = await p.run("Win this chess game as White. Explain your best move.")
        #expect(questions == ["Play in Chess. I then make moves there without asking before each one"])
        #expect(result?.status == .declined && s.touched.isEmpty && brain.asked.count == 1)
    }

    @Test(arguments: ["Play chess when the download ends.", "When it ends, play chess and stop.",
                      "When the download ends, play chess and stop when it ends."])
    func aSeparateTriggerStillWaitsBeforePlaying(_ goal: String) async {
        let s = blank(), (p, brain) = pilot(Desk(s), [])
        s.rows = [Row(id: 1, kind: .progress, label: "Download", value: "50%")]
        var watch: Watch?
        p.emit = { if case .watch(let w) = $0 { watch = w } }
        let result = await p.run(goal)
        let expected = goal.hasPrefix("When the") ? "play chess and stop when it ends" :
            goal.hasPrefix("When it") ? "play chess and stop" : "play chess"
        #expect(result?.status == .done && watch?.goal?.lowercased() == expected)
        #expect(s.touched.isEmpty && brain.asked.isEmpty)
    }

    @Test(arguments: ["fresh", "changed", "stale", "conflict"])
    func aVerifiedMoveSurvivesAMissingWinner(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play","how":"play one game"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100), (mode == "stale" ? "2...Qh4#" : "2. g4", 300, 145)]) }
            reads += 1
            if reads > 3 { p.halt() }
            var words: [(String, Double, Double)] = [("Checkmate", 300, 100),
                (mode == "changed" && reads > 1 ? "2...Qg5#" : "2...Qh4#", 300, 145)]
            if mode == "conflict" { words.append(("1-0", 300, 175)) }
            return see(words, 180)
        }
        let result = await p.run("Play chess. Tell me who won. Explain your best move.")
        let say = result?.say ?? ""
        #expect(result?.status == .unproven && say.contains("Checkmate") && say.contains("couldn't verify who won"))
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        #expect(!say.contains("I won") && !say.contains("best move") && !say.contains("Qg5"))
        if mode == "fresh" {
            #expect(reads == 2 && say.contains("2...Qh4#") && say.contains("no legal escape") && say.contains("can't rank"))
        } else { #expect(!say.contains("Qh4")) }
    }

    @Test func queuedReturnBelongsToTheSpeaker() {
        let entry = Record(goal: "Play chess", say: "White won.", status: .done, steps: [], ms: 1, usedModel: true, app: "Game")
        let examples: [(Tongue, String)] = [(.en, "I’m back."), (.es, "Ya volví"), (.de, "Ich bin wieder da"),
                                            (.pt, "Já voltei"), (.fr, "Je suis de retour"), (.it, "Sono tornata")]
        for (tongue, text) in examples {
            var queue = [Turn(goal: text, due: true), Turn(goal: text, of: 1), Turn(goal: text), Turn(goal: "Open Notes")]
            var report = ChessReport()
            report.remember(entry.id)
            let due = report.take(queue.removeFirst(), from: [entry], tongue: tongue)
            let routine = report.take(queue.removeFirst(), from: [entry], tongue: tongue)
            let own = report.take(queue.removeFirst(), from: [entry], tongue: tongue)
            let repeated = report.take(Turn(goal: text), from: [entry], tongue: tongue)
            #expect(due == nil && routine == nil)
            #expect(own == entry.say && repeated == nil)
            #expect(queue == [Turn(goal: "Open Notes")])
        }
    }

    @Test(arguments: ["Stalemate", "Black won"])
    func aVerifiedDrawOrDeferredLossEndsOneMatch(_ result: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play"}"#, key, key])
        let lost = result == "Black won"
        let goal = lost ? "Play chess and win as White. Tell me who won when I get back." :
            "Play chess and win or draw against the computer."
        var reads = 0
        p.sight = { _ in
            reads += 1
            if reads > 6 { p.halt() }
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            return see([(result, 300, 100)], 180)
        }
        let outcome = await p.run(goal)
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        if !lost {
            #expect(outcome?.status == .done && outcome?.say.contains(result) == true)
            #expect(outcome?.onReturn == nil)
            return
        }
        #expect(outcome?.status == .unproven && outcome?.say == ChessReport.ready)
        #expect(outcome?.resultSpeech(redirected: false) == nil && outcome?.kept == nil)
        let deferred = outcome?.onReturn ?? ""
        #expect(deferred.contains(result) && !deferred.contains("White won"))
        let saved = ChessReport.history(outcome?.say ?? "", later: deferred)
        let entry = Record(goal: goal, say: saved, status: .unproven, steps: [], ms: 1, usedModel: true, app: "Game")
        var report = ChessReport()
        report.remember(entry.id, deferred: deferred)
        let first = report.take("I'm back", from: [entry])
        let again = report.take("I'm back", from: [entry])
        #expect(first == deferred && again == nil)
    }

    @Test(arguments: ["winner first", "score first", "advice"])
    func reportTimingDoesNotMoveOtherRequests(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play","how":"play one game"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 3 { p.halt() }
            return see([("Game over", 300, 100), ("0-1", 300, 140)], 180)
        }
        let goal = mode == "winner first" ? "Play chess. Tell me who won. Report the score when I get back." :
            mode == "score first" ? "Play chess. Report the score. Tell me who won when I get back." :
            "Play chess. Tell me who won and the final score. Be careful."
        let result = await p.run(goal)
        let now = result?.say ?? "", later = result?.onReturn ?? ""
        #expect(result?.status == .done && reads == 2)
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        if let deferred = result?.onReturn {
            let saved = ChessReport.history(now, later: deferred)
            #expect(saved.contains("Black won") && saved.contains("0-1"))
            let record = Record(goal: goal, say: saved, status: .done, steps: [], ms: 1, usedModel: true, app: "Game")
            var waiting = ChessReport()
            waiting.remember(record.id, deferred: deferred)
            let reply = waiting.take("I'm back", from: [record])
            #expect(reply == deferred)
        }
        if mode == "winner first" {
            #expect(now.contains("Black won") && !now.contains("0-1"))
            #expect(later.contains("0-1") && !later.contains("Black won"))
        } else if mode == "score first" {
            #expect(now.contains("0-1") && !now.contains("Black won"))
            #expect(later.contains("Black won") && !later.contains("0-1"))
        } else {
            #expect(now.contains("Black won") && now.contains("0-1") && result?.onReturn == nil)
        }
    }

    @Test(arguments: ["missing", "fresh", "winner", "changed", "earlier", "sidebar", "later", "lost"])
    func finalScoreNeedsFreshStableLocalNumbers(_ mode: String) async {
        let s = blank(), key = #"{"do":"key","keys":"left"}"#
        let (p, brain) = pilot(Desk(s), [#"{"do":"play","how":"play one game"}"#, key, key])
        var reads = 0
        p.sight = { _ in
            if s.touched.isEmpty { return see([("Your turn", 300, 100)]) }
            reads += 1
            if reads > 4 { p.halt() }
            if mode == "earlier", reads == 1 { return see([("Opponent's turn", 300, 100), ("0-1", 300, 140)], 90) }
            var words: [(String, Double, Double)] = [(mode == "lost" ? "You lost" : "Game over", 300, 100)]
            if mode != "missing" { words.append((mode == "changed" && reads > 1 ? "1-0" : "0-1", mode == "sidebar" ? 900 : 300, 140)) }
            return see(words, 180)
        }
        let goal = mode == "later" ? "Play chess. Report the final score upon my return." :
            mode == "lost" ? "Play chess and win as Black. Report the score." :
            "Play chess. Tell me the final score." + (mode == "winner" ? " Tell me who won." : "")
        let result = await p.run(goal)
        let say = result?.say ?? ""
        #expect(s.touched.count == 1 && brain.asked.count == 2 && brain.lines.count == 1)
        if mode == "later" {
            #expect(result?.status == .done && result?.aloud == false && result?.voice == nil)
            #expect(!say.contains("0-1") && say.contains("History"))
            let report = result?.onReturn ?? ""
            #expect(report.contains("0-1"))
            #expect(ChessReport.history(say, later: report) == report)
            let entry = Record(goal: goal, say: report, status: .done, steps: [], ms: 1, usedModel: true, app: "Game")
            var waiting = ChessReport()
            waiting.remember(entry.id)
            let other = waiting.take("Tell Pat I'm back", from: [entry])
            let first = waiting.take("I’m back.", from: [entry])
            let repeatAnswer = waiting.take("I'm back", from: [entry])
            #expect(other == nil && first == report && repeatAnswer == nil)
            waiting.remember(entry.id)
            let erased = waiting.take("I'm back", from: [])
            waiting.remember(entry.id)
            waiting.cancel()
            let stopped = waiting.take("I'm back", from: [entry])
            #expect(erased == nil && stopped == nil)
            return
        }
        if mode == "lost" {
            #expect(result?.status == .unproven && say.contains("You lost") && say.contains("couldn't verify a win"))
            return
        }
        #expect(say.contains("Game over") && result?.onReturn == nil)
        if mode == "fresh" || mode == "winner" {
            #expect(result?.status == .done && reads == 2 && say.contains("0-1"))
            if mode == "winner" { #expect(say.contains("Black won") && !say.contains("I won")) }
        } else {
            #expect(result?.status == .unproven && say.contains("couldn't verify the final score"))
            #expect(!say.contains("1-0") && !say.contains("0-1"))
        }
    }

    @Test func theSamePrintedMateCanBeReadTwice() {
        let live = ChessMatch.Board(see([("Your turn", 300, 100), ("3. Bc4 Nf6", 300, 135)]), [])
        let sight = see([("White won", 300, 100), ("4. Qxf7#", 300, 130)])
        func mate(_ label: String, x: CGFloat = 0, y: CGFloat = 0) -> String? {
            let row = Row(id: 4, kind: .text, label: label, frame: sight.lines[1].at.offsetBy(dx: x, dy: y))
            let board = ChessMatch.Board(sight, [row])
            return board.matingMove("White won", replacing: live, after: live.recordedPly)
        }
        #expect(mate("4. Qxf7#") == "4.Qxf7#")
        #expect(mate("4.Qxf7#", x: 2, y: 1) == "4.Qxf7#")
        #expect(mate("4. Qh5#") == nil)
        #expect(mate("4. Qxf7+") == nil)
        #expect(mate("4. Qxf7#", y: 20) == nil)
        #expect(mate("4. Qxf7#", x: 480) == nil)
    }

    @Test func onlyTheLatestLocalMoveCanExplainTheFinish() {
        let live = ChessMatch.Board(see([("Your turn", 300, 100), ("3. Bc4 Nf6", 300, 135)]), [])
        func mate(_ line: String, extra: String = "") -> String? {
            let board = ChessMatch.Board(see([("White won", 300, 100), (line, 300, 130), (extra, 300, 150)]), [])
            return board.matingMove("White won", replacing: live, after: live.recordedPly)
        }
        #expect(mate("4. Qxf7#") == "4.Qxf7#")
        #expect(mate("4. Qxf7+") == nil)
        #expect(mate("4. Qxf7#", extra: "Move 10") == nil)
        #expect(mate("4. Qxf7#", extra: "4. Qxf7 Ke7") == nil)
        #expect(mate("3. Qxf7#") == nil)
        #expect(mate("4. Qxf7#", extra: "4. Qh5#") == nil)
        let left = ChessMatch.Board(see([("White won", 300, 100), ("4. Qxf7#", 175, 130)]), [])
        let right = ChessMatch.Board(see([("White won", 300, 100), ("4. Qxf7#", 425, 130)]), [])
        #expect(right.matingMove("White won", replacing: live, after: live.recordedPly, pending: left) == nil)
    }
}

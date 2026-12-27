import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

// The grid over a window without buttons, and what a number can do besides a click.

private final class GridLog: @unchecked Sendable {
    private let lock = NSLock(); private var all: [[CGRect]] = [], q: [String] = []
    init(_ p: Pilot, yes: Bool = true) {
        p.emit = { [self] e in if case .grid(let c) = e { lock.withLock { all.append(c) } } }
        p.approve = { [self] t in lock.withLock { q.append(t) }; return yes }
    }
    var grids: [Int] { lock.withLock { all.map(\.count) } }
    var last: [CGRect] { lock.withLock { all.last ?? [] } }
    var asked: [String] { lock.withLock { q } }
}
private let pane = CGRect(x: 100, y: 200, width: 900, height: 540)
private func drawn(_ words: [(String, CGFloat, CGFloat)] = [], _ shade: UInt8 = 0) -> Sight { Sight(image: nil, lines: words.map { Sight.Line($0.0, CGRect(x: $0.1 - 30, y: $0.2 - 10, width: 60, height: 20)) }, frame: pane, small: [shade, shade]) }
private func canvas(_ rows: [Row] = []) -> Fake { let s = Fake(rows); s.app = "Sketch"; s.bundle = "test.sketch"; s.place = pane; return s }
private func spots(_ s: Fake) -> [CGPoint] { s.touched.flatMap(\.places) }
private let four = CGPoint(x: 250, y: 470)          // the middle of square 4

@Suite struct GridPlaces {
    @Test func likeAPhone() {
        let g = Grid(CGRect(x: 0, y: 0, width: 300, height: 90))
        #expect(g.cells.count == 9 && g.cells[0] == CGRect(x: 0, y: 0, width: 100, height: 30) && g.cells[5] == CGRect(x: 200, y: 30, width: 100, height: 30) && g.cells[6].minX == 0)
    }
    @Test func inAndBack() {
        var g = Grid(CGRect(x: 0, y: 0, width: 900, height: 900))
        #expect(g.into([4, 2]) && g.now == CGRect(x: 100, y: 300, width: 100, height: 100) && g.middle == CGPoint(x: 150, y: 350))
        #expect(g.back() && g.now.width == 900 && !g.back() && g.now.width == 900)
        #expect(g.into([]) && g.path.count == 1 && !g.into([0]) && !g.into([10]))
    }
    @Test func thereIsAnEnd() {
        var g = Grid(CGRect(x: 0, y: 0, width: 900, height: 270))
        #expect(!g.into([5, 5, 5, 5]) && g.path.count == 1)          // all of it or nothing
        #expect(g.into([5, 5, 5]) && g.cells == [g.now] && g.now.height == 10 && !g.into([1]))
    }
}

@Suite struct GridWords {
    @Test(arguments: ["show grid", "Show the grid.", "show me the grid", "please put a grid on", "mouse grid", "show the mouse grid", "grid"]) func shows(_ t: String) { #expect(reflex(t, canvas()) == .grid) }
    @Test(arguments: ["show grid lines", "grid view", "show the power grid on the map", "open the grid app", "snap to grid", "what is a grid"]) func isNoGrid(_ t: String) { #expect(reflex(t, canvas()) != .grid) }
    @Test func aButtonOfThatName() { let s = canvas([Row(id: 1, kind: .button, label: "Grid")]); #expect(reflex("grid", s) == .click(s.rows[0]) && reflex("show grid", s) == .grid && reflex("show grid", nil) == nil) }
    @Test(arguments: ["hide the grid", "grid off", "take away the grid", "hide the numbers", "clear the screen", "hide numbers"]) func hides(_ t: String) { #expect(reflex(t, canvas()) == .unmark) }

    @Test(arguments: [("four", [4]), ("4", [4]), ("for", [4]), ("to", [2]), ("42", [4, 2]), ("four two", [4, 2]), ("forty two", [4, 2]), ("4, 2, 5", [4, 2, 5]), ("number seven", [7]), ("go into square five", [5]), ("zoom in to 3", [3]), ("okay, nine please", [9])])
    func goesIn(_ t: String, _ way: [Int]) { #expect(Reflexes.onGrid(t) == .into(way)) }
    @Test(arguments: [("click", [], "click"), ("Click it.", [], "click"), ("click here", [], "click"), ("click on it", [], "click"), ("press five", [5], "click"), ("click on square 42", [4, 2], "click"), ("double-click", [], "double"), ("right click 5", [5], "right"),
                      ("hover", [], "hover"), ("hover over 4", [4], "hover"), ("move the mouse there", [], "hover"), ("five and click", [5], "click"), ("five click", [5], "click"), ("three two then double click", [3, 2], "double"), ("one and click", [1], "click")])
    func presses(_ t: String, _ way: [Int], _ how: String) { #expect(Reflexes.onGrid(t) == .press(way, how)) }
    @Test(arguments: ["back", "go back", "zoom out", "one step back", "back one step"]) func back(_ t: String) { #expect(Reflexes.onGrid(t) == .back) }
    @Test(arguments: ["", "ten", "zero", "40", "half", "max", "a hundred", "1234567", "don't click", "no", "cancel", "stop", "click send", "press play", "one click", "click for", "type four", "four minutes", "back to the start", "go back to four windows", "scroll down", "what is four", "play 4", "nine to five", "click five times", "set a timer for 4"])
    func isNotForIt(_ t: String) { #expect(Reflexes.onGrid(t) == nil) }
}

@Suite struct GridDeeds {
    @Test(arguments: [("right-click 5", 4, "right"), ("right click on number five", 4, "right"), ("double-click 3", 2, "double"), ("double tap three", 2, "double"), ("hover over 4", 3, "hover"), ("move the mouse to 7", 6, "hover"), ("hover over the last one", 19, "hover")])
    func byMouse(_ t: String, _ i: Int, _ how: String) { #expect(Reflexes.deed(t, of: 20) == .mouse(i, how)) }
    @Test(arguments: [("type hello into 7", 6, "hello"), ("Type Hello World into seven.", 6, "Hello World"), ("please enter 14 into number 12", 11, "14"), ("write see you in Rome in 3", 2, "see you in Rome"), ("put “Ada” in box 3, please", 2, "Ada"), ("choose Monday in 5", 4, "Monday"),
                      ("set 7 to hello there", 6, "hello there"), ("fill twenty with Zoë", 19, "Zoë"), ("change number 2 to 9.", 1, "9")])
    func filling(_ t: String, _ i: Int, _ v: String) { #expect(Reflexes.deed(t, of: 20) == .fill(i, v)) }
    @Test(arguments: ["", "right click", "right click 21", "right-click send", "hover over the menu", "click 5", "five", "type hello", "type hello into 21", "type hello into 0", "type hello into the box", "put it in 3", "write a poem into 7", "write something about cats in 7", "don't right click 5", "no type hello into 7",
                      "set volume to 30", "set 21 to hello", "set a timer for 5 minutes", "tell me what is in 7", "type hello into half", "open mail in 5", "type hello into 7 and send it"])
    func isNone(_ t: String) { #expect(Reflexes.deed(t, of: 20) == nil) }
}

@Suite struct GridAtWork {
    @Test func inThenClick() async {
        let s = canvas(), (p, b) = pilot(Desk(s), []), log = GridLog(p)
        p.sight = { _ in drawn([("Lamp", 250, 470)]) }
        #expect(await p.run("show grid", quick: true)?.status == .ask)
        #expect(await p.run("four")?.status == .done); #expect(log.last[0] == CGRect(x: 100, y: 380, width: 100, height: 60) && s.touched.isEmpty)
        #expect(await p.run("back")?.status == .done); #expect(log.last[0].width == 300)
        _ = await p.run("4", quick: true)
        let o = await p.run("click"); #expect(o?.status == .done && o?.steps == ["Clicked Lamp"])
        #expect(spots(s) == [four] && log.grids == [9, 9, 9, 9, 0] && log.asked.isEmpty && b.asked.isEmpty && !p.onGrid("click"))
    }
    @Test func theOtherButtons() async {
        for (t, touch) in [("right click 4", Touch.click(four, right: true, times: 1, seconds: 0.05)), ("double click four", .click(four, right: false, times: 2, seconds: 0.05)), ("hover over 4", .hover(four))] {
            let s = canvas(), (p, _) = pilot(Desk(s), []); p.sight = { _ in drawn([("Lamp", 250, 470)]) }
            _ = await p.run("show grid", quick: true); #expect(await p.run(t)?.status == .done); #expect(s.touched == [touch], "\(t)")
        }
    }
    /// A place is no yes: the words that are drawn there decide, and those of the control.
    @Test func theSameGate() async {
        for (words, rows) in [([("Delete all", 250, 470)], []), ([], [Row(id: 1, kind: .button, label: "Send", frame: CGRect(x: 200, y: 450, width: 100, height: 40))]), ([], [Row(id: 1, kind: .checkbox, label: "Firewall", selected: true, frame: CGRect(x: 200, y: 450, width: 100, height: 40))]), ([], [])] as [([(String, CGFloat, CGFloat)], [Row])] {
            let s = canvas(rows), (p, _) = pilot(Desk(s), []), log = GridLog(p, yes: false); p.sight = { _ in drawn(words) }
            _ = await p.run("show grid", quick: true)
            #expect(await p.run("click 4")?.status == .declined); #expect(s.touched.isEmpty && log.asked.count == 1, "\(words) \(rows)")
        }
        let s = canvas([Row(id: 1, kind: .button, label: "Send", frame: CGRect(x: 200, y: 450, width: 100, height: 40))]), (p, _) = pilot(Desk(s), []), log = GridLog(p); p.sight = { _ in drawn() }
        _ = await p.run("show grid", quick: true); _ = await p.run("click 4"); #expect(spots(s) == [four] && log.asked == ["Send"])
    }
    @Test func okInADialog() async {
        let s = canvas(), (p, _) = pilot(Desk(s), []), log = GridLog(p, yes: false); s.dialog = ["This will permanently erase the disk"]; p.sight = { _ in drawn([("OK", 250, 470)]) }
        _ = await p.run("show grid", quick: true); #expect(await p.run("click 4")?.status == .declined); #expect(s.touched.isEmpty && log.asked.first?.contains("erase the disk") == true)
    }
    @Test func aTerminal() async {
        let s = canvas(), (p, _) = pilot(Desk(s), []), log = GridLog(p, yes: false); s.bundle = "com.apple.Terminal"; p.sight = { _ in drawn([("ls", 250, 470)]) }
        _ = await p.run("show grid", quick: true); #expect(await p.run("right click 4")?.status == .declined); #expect(s.touched.isEmpty && log.asked.count == 1)
    }
    @Test func aYesIsForWhatWasThere() async {
        let s = canvas([Row(id: 1, kind: .area, label: "Body", value: "Hi"), Row(id: 2, kind: .button, label: "Send", frame: CGRect(x: 200, y: 450, width: 100, height: 40))]), (p, _) = pilot(Desk(s), []); p.sight = { _ in drawn() }
        p.approve = { _ in s.rows[0].value = "Something else"; return true }
        _ = await p.run("show grid", quick: true); #expect(await p.run("click 4")?.status == .fail); #expect(s.touched.isEmpty)
    }
    @Test func notWithoutSeeing() async {
        let s = canvas(), (p, _) = pilot(Desk(s), []), log = GridLog(p)
        _ = await p.run("show grid", quick: true); let o = await p.run("click 4")
        #expect(o?.status == .fail && o?.say.contains("System Settings") == true && s.touched.isEmpty && log.asked.isEmpty)
    }
    @Test func private_() async {
        let s = canvas(), (p, _) = pilot(Desk(s), []), log = GridLog(p); s.cover = Shut(name: "Sketch"); p.sight = { _ in drawn([("Lamp", 250, 470)]) }
        #expect(await p.run("show grid", quick: true)?.status == .fail); #expect(log.last.isEmpty)
        s.cover = nil; _ = await p.run("show grid", quick: true); s.cover = Shut(name: "Sketch")
        #expect(await p.run("click 4")?.status == .fail); #expect(s.touched.isEmpty)
    }
    @Test func onlyWhereItWas() async {
        for moved in [true, false] {
            let s = canvas(), d = Desk(s), (p, _) = pilot(d, []), log = GridLog(p); p.sight = { _ in drawn([("Lamp", 250, 470)]) }
            _ = await p.run("show grid", quick: true)
            if moved { s.place = pane.offsetBy(dx: 40, dy: 0) } else { let o = canvas(); o.key = 2; d.front = o }
            #expect(await p.run("click 4")?.status == .fail); #expect(s.touched.isEmpty && log.last.isEmpty && !p.onGrid("click"))
        }
    }
    @Test func goesByItself() async throws {
        let s = canvas(), d = Desk(s), (p, _) = pilot(d, []), log = GridLog(p)
        _ = await p.run("show grid", quick: true); let o = canvas(); o.key = 2; d.front = o; p.lookAgain(); #expect(log.grids == [9, 0])
        d.front = nil; _ = await p.run("show grid", quick: true); s.place = pane.offsetBy(dx: 0, dy: 90)
        for _ in 0..<60 where p.onGrid("click") { try await Task.sleep(for: .milliseconds(100)) }
        #expect(log.grids == [9, 0, 9, 0])
    }
    @Test func stopAndOtherThings() async {
        let s = canvas(), (p, _) = pilot(Desk(s), []), log = GridLog(p)
        _ = await p.run("show grid", quick: true); p.halt(); p.dropChoice(); #expect(log.grids == [9, 0] && !p.onGrid("click"))
        _ = await p.run("show grid", quick: true); #expect(await p.run("the unicorn", quick: true) == nil); #expect(p.onGrid("click") && p.mayChoose("four") && !p.chooses("four") && !p.mayChoose("scroll down"))          // half a sentence leaves it
        _ = await p.run("hide the grid", quick: true); #expect(!p.onGrid("click") && log.last.isEmpty)
        _ = await p.run("show grid", quick: true); _ = await p.run("scroll down", quick: true); #expect(!p.onGrid("click"))
        #expect(!Pilot(desktop: Desk(s), services: nil, planner: { Script([]) }, thinker: { _ in Script([]) }).onGrid("click"))
    }
    @Test func noNumbersNoButtons() async { let (p, _) = pilot(Desk(canvas()), []), log = GridLog(p); #expect(await p.run("show numbers", quick: true)?.status == .ask); #expect(log.grids == [9]) }

    private let desk = [Row(id: 1, kind: .field, label: "Name", frame: CGRect(x: 120, y: 220, width: 200, height: 30)), Row(id: 2, kind: .button, label: "Lamp", frame: CGRect(x: 120, y: 300, width: 100, height: 30)), Row(id: 3, kind: .button, label: "Delete", frame: CGRect(x: 120, y: 380, width: 100, height: 30))]
    @Test func byNumber() async {
        let s = canvas(desk), (p, b) = pilot(Desk(s), []), log = GridLog(p, yes: false); p.sight = { _ in drawn() }
        func say(_ t: String) async -> Pilot.Status? { _ = await p.run("show numbers", quick: true); return await p.run(t)?.status }
        #expect(await say("type Hello Ada into 1") == .done); #expect(s.did == ["set Name=Hello Ada"])
        #expect(await say("type hello into 2") == .fail); #expect(await say("right-click 2") == .done)
        #expect(s.touched == [.click(CGPoint(x: 170, y: 315), right: true, times: 1, seconds: 0.05)] && log.asked.isEmpty)
        #expect(await say("double-click 3") == .declined); #expect(await say("hover over 3") == .done)
        #expect(s.touched.count == 2 && s.touched.last == .hover(CGPoint(x: 170, y: 395)) && log.asked == ["Delete"] && b.asked.isEmpty && s.did.count == 1)
        _ = await p.run("show numbers", quick: true); s.rows[1].frame.origin.y = 500; #expect(await p.run("double-click 2")?.status == .fail); #expect(s.touched.count == 2)
    }
    @Test func aLongTextStays() async {
        let s = canvas([Row(id: 1, kind: .area, label: "Letter", value: String(repeating: "word ", count: 20))]), (p, _) = pilot(Desk(s), []); s.rows[0].frame = CGRect(x: 120, y: 220, width: 300, height: 200)
        _ = await p.run("show numbers", quick: true); _ = await p.run("type bye into 1"); #expect(s.rows[0].value.hasPrefix("word word") && s.rows[0].value.hasSuffix("bye"))
    }
}

import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

// A room of plain values: a laptop with a menu bar and a Dock, and a bigger screen to the right of it.

private func box(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> CGRect { CGRect(x: x, y: y, width: w, height: h) }
private let laptop = LayoutsScreen(name: "Built-in Display", whole: box(0, 0, 1500, 1000), free: box(0, 40, 1500, 880), main: true, own: true)
private let desk = LayoutsScreen(name: "Studio", whole: box(1500, -400, 2560, 1440), free: box(1500, -375, 2560, 1415))
private let above = LayoutsScreen(name: "TV", whole: box(0, -1080, 1920, 1080), free: box(0, -1080, 1920, 1080))

private final class LayoutsFakeRoom: LayoutsRoom, @unchecked Sendable {
    var all = [laptop], open: [LayoutsWindow] = [], installed: [String: [LayoutsWindow]] = [:], least: [Int: CGSize] = [:], fixed: Set<Int> = [], slow = 0
    var did: [String] = [], coming: [(Int, LayoutsWindow)] = [], ticks = 0, onWait: (LayoutsFakeRoom) -> Void = { _ in }
    func screens() -> [LayoutsScreen] { all }
    func windows() -> [LayoutsWindow] { open }
    func move(_ id: Int, to r: CGRect) throws -> CGRect {
        guard let i = open.firstIndex(where: { $0.id == id }), !fixed.contains(id) else { throw Trouble("that window does not let itself be moved") }
        let l = least[id] ?? .zero
        open[i].at = CGRect(origin: r.origin, size: CGSize(width: max(r.width, l.width), height: max(r.height, l.height)))
        did.append("move \(id)"); return open[i].at
    }
    func set(_ id: Int, small: Bool) { if let i = open.firstIndex(where: { $0.id == id }) { open[i].small = small } }
    func set(_ id: Int, full: Bool) { if let i = open.firstIndex(where: { $0.id == id }) { open[i].full = full } }
    func raise(_ id: Int) { did.append("raise \(id)") }
    func open(_ bundle: String, _ app: String) -> Bool {
        did.append("open \(app)")
        guard let w = installed[bundle] else { return false }
        coming += w.map { (ticks + slow, $0) }; return true
    }
    func wait(_ s: Double) { ticks += 1; open += coming.filter { $0.0 < ticks }.map(\.1); coming.removeAll { $0.0 < ticks }; onWait(self) }
    func at(_ id: Int) -> CGRect? { open.first { $0.id == id }?.at }
}
private func win(_ id: Int, _ app: String, _ at: CGRect, _ title: String = "", small: Bool = false, browser: Bool = false) -> LayoutsWindow {
    LayoutsWindow(id: id, pid: Int32(id), app: app, bundle: "test." + app.lowercased(), title: title, at: at, small: small, browser: browser)
}
private final class LayoutsUndo { var all: [() throws -> Void] = []; func back() throws { for f in all.reversed() { try f() }; all = [] } }
private func scene(_ r: LayoutsFakeRoom, _ store: Store = temporary(), front: Fake? = nil, hidden: Set<String> = [], stopped: @escaping () -> Bool = { false }) -> (LayoutsKnack, Moment, LayoutsUndo) {
    let u = LayoutsUndo()
    return (LayoutsKnack(room: { r }), Moment(screen: front, store: store, isPrivate: { hidden.contains($0) }, stopped: stopped, keep: { u.all.append($0) }), u)
}
private func says(_ t: String) -> [String: String]? { LayoutsKnack().asked(Reflexes.plain(t), t) }
private func layoutStep(_ to: String, _ name: String = "streaming") -> Step { Step(["do": "layout", "to": to, "name": name]) }

@Suite struct LayoutsHeard {
    @Test(arguments: [("Save this layout as my streaming setup.", "save", "streaming"), ("save this layout as streaming", "save", "streaming"), ("Can you remember this setup as OBS please?", "save", "OBS"), ("save my window layout under late work", "save", "late work"),
                      ("call this my editing layout", "save", "editing"), ("save the windows as writing", "save", "writing"), ("save this layout and call it podcast", "save", "podcast"),
                      ("Put up my streaming setup", "use", "streaming"), ("put up the streaming layout", "use", "streaming"), ("open my streaming setup", "use", "streaming"), ("switch back to my work layout", "use", "work"), ("restore the work window layout", "use", "work"), ("put my work setup back up", "use", "work"),
                      ("delete the layout streaming", "delete", "streaming"), ("forget my streaming setup", "delete", "streaming"), ("delete the streaming layout", "delete", "streaming"), ("remove the layout called late work", "delete", "late work")])
    func names(_ t: String, _ to: String, _ name: String) { let s = says(t); #expect(s?["do"] == "layout" && s?["to"] == to && s?["name"] == name, "\(t): \(s ?? [:])") }
    @Test(arguments: ["what layouts do I have?", "which layouts are there", "show my layouts", "list my window layouts", "what are my saved layouts", "what setups do I have", "what window layouts have I saved"])
    func lists(_ t: String) { #expect(says(t)?["to"] == "list", "\(t)") }
    @Test(arguments: ["save this layout", "save this layout as", "save this layout as my", "save this layout as a template", "save this layout as PDF", "save this", "save this as my report", "open the page layout tab", "switch to the German keyboard layout", "open my keyboard layout", "show the layout", "open the setup",
                      "delete the table layout", "delete this layout", "put up a poster", "set up a meeting", "what is a good layout for streaming?", "save this layout as streaming and open OBS", "put up my streaming setup and start the music", "don't save this layout as streaming", "save this layout as stop",
                      "open layouts", "open settings", "restore my window layout", "remember that my setup is a mess", "write a note about my streaming setup", "close the window", "search for window layouts", "show my windows"])
    func notLayouts(_ t: String) { #expect(says(t)?["do"] != "layout", "\(t): \(says(t) ?? [:])") }

    @Test(arguments: [("put this in the top left corner", "top left", ""), ("move this window to the bottom right", "bottom right", ""), ("put this window in the upper right hand corner", "top right", ""), ("left third", "left third", ""), ("right two thirds", "right two thirds", ""), ("the right 2/3", "right two thirds", ""),
                      ("center this", "center", ""), ("centre this window", "center", ""), ("center the window on my second screen", "center", "second"), ("put this window in the middle", "center", ""), ("move it to the middle of the screen", "center", ""),
                      ("put this on the left half of my second screen", "left half", "second"), ("put this on the left of the right monitor", "left half", "right"), ("put this in the top half", "top half", ""), ("put this in the middle third", "middle third", ""),
                      ("make this window bigger", "bigger", ""), ("make the window a bit smaller", "smaller", ""), ("make this window wider", "wider", ""), ("move this to my other screen", "", "other"), ("send this to screen two", "", "second"), ("throw it on the left monitor", "", "left"),
                      ("move the window over to the next display", "", "next"), ("put this window on my laptop screen", "", "own"), ("make this window fill the screen", "full", ""), ("maximize this on my second screen", "full", "second"), ("top left corner of the main screen", "top left", "main"), ("fill my 2nd monitor with this window", "full", "second")])
    func places(_ t: String, _ at: String, _ screen: String) {
        let s = says(t)
        #expect(s?["do"] == "place" && s?["at"] ?? "" == at && s?["screen"] ?? "" == screen && s?["app"] == nil, "\(t): \(s ?? [:])")
    }
    @Test(arguments: [("put Safari in the top left corner", "safari", "top left"), ("move the notes window to the bottom right corner", "notes", "bottom right"), ("make the Safari window bigger", "safari", "bigger"), ("put Safari on my second screen", "safari", "")])
    func others(_ t: String, _ app: String, _ at: String) { let s = says(t); #expect(s?["app"] == app && s?["at"] ?? "" == at && s?["maybe"] != nil, "\(t): \(s ?? [:])") }
    @Test(arguments: ["move it to the top left corner", "put it in the middle", "center it", "center this text", "center the heading", "make it bigger", "make this bigger", "make the text bigger", "make the window title bigger", "put the title in the top left corner", "move the slider to the middle", "top left", "middle", "center",
                      "click the top left corner", "what is on my second screen?", "put this file on my other screen and open it", "put this file in the top left corner", "take a screenshot of my second screen", "record my left screen", "open Safari on the left half of my second screen", "draw a circle in the middle of the screen",
                      "scroll to the middle", "go to the home screen", "full screen", "maximize this", "turn right", "the left third of voters", "left two third", "move this to the right", "put a window in the middle of the house", "share my screen", "lock the screen", "make a window", "minimize the window", "make me a bigger window", "put half of it on the left", "close the left window"])
    func notPlaces(_ t: String) { #expect(says(t) == nil, "\(t): \(says(t) ?? [:])") }
    /// What was understood before stays with whoever understood it.
    @Test(arguments: ["put this on the left half", "put this window on the right side", "safari left notes right", "put safari on the left third of the screen", "put safari and notes side by side", "safari on the left two thirds and notes on the right"])
    func stay(_ t: String) { #expect(says(t) == nil && Reflexes.arrange(Reflexes.plain(t)) != nil, "\(t)") }

    @Test func questions() {
        let k = LayoutsKnack()
        #expect(k.question(layoutStep("delete"), spoken: "delete the layout streaming")?.contains("streaming") == true)
        #expect(k.question(layoutStep("save"), spoken: "save this layout as my streaming setup") == nil)
        #expect(k.question(layoutStep("save", "work"), spoken: "read this page to me")?.contains("work") == true)
        #expect(k.question(layoutStep("use"), spoken: "") == nil && k.question(Step(["do": "place", "at": "top left"]), spoken: "") == nil)
    }
    @Test func brainsOwnWords() {
        #expect(LayoutsKnack.at("top-left corner") == "top left" && LayoutsKnack.at("Left") == "left half" && LayoutsKnack.at("maximize") == "full" && LayoutsKnack.at("centre") == "center" && LayoutsKnack.at("moon") == "moon")
        #expect(LayoutsKnack.screen("my second screen") == "second" && LayoutsKnack.screen("screen 2") == "second" && LayoutsKnack.screen("primary") == "main" && LayoutsKnack.screen("") == "")
    }
}

@Suite struct LayoutsGeometry {
    @Test func everyPlaceIsInside() throws {
        for s in [laptop, desk, above] {
            for p in LayoutsPlan.places { let r = try LayoutsPlan.frame(p, now: box(100, 100, 700, 500), free: s.free); #expect(s.free.insetBy(dx: -0.5, dy: -0.5).contains(r) && r.width > 100 && r.height > 100, "\(p) \(r)") }
        }
        #expect(throws: Trouble.self) { try LayoutsPlan.frame("moon", now: laptop.free, free: laptop.free) }
    }
    @Test func partsMeet() throws {
        let odd = box(-1367, 25, 1367, 743)
        func f(_ p: String) throws -> CGRect { try LayoutsPlan.frame(p, now: .zero, free: odd) }
        #expect(try f("left half").maxX == f("right half").minX); #expect(try f("left third").maxX == f("middle third").minX); #expect(try f("left two thirds").maxX == f("right third").minX)
        #expect(try f("top left").maxY == f("bottom left").minY); #expect(try f("right two thirds").maxX == 0 && f("left third").minX == -1367 && f("bottom right").maxY == 768)
    }
    @Test func center() throws {
        #expect(try LayoutsPlan.frame("center", now: box(0, 40, 700, 480), free: laptop.free) == box(400, 240, 700, 480))
        let r = try LayoutsPlan.frame("center", now: laptop.free, free: laptop.free)          // one that fills everything gets smaller, or nothing would be seen
        #expect(r.width == 1050 && r.height == 748 && abs(r.midX - 750) <= 1)
    }
    @Test func sizes() throws {
        let a = laptop.free
        #expect(try LayoutsPlan.resized("bigger", much: false, now: box(500, 200, 500, 400), free: a) == box(450, 160, 600, 480))
        #expect(try LayoutsPlan.resized("wider", much: false, now: box(1000, 40, 500, 880), free: a) == box(900, 40, 600, 880))          // it stays at the right edge
        #expect(try LayoutsPlan.resized("bigger", much: true, now: box(0, 40, 1200, 800), free: a) == a)
        #expect(try LayoutsPlan.resized("smaller", much: false, now: a, free: a) == box(125, 114, 1250, 733))
        #expect(throws: Trouble.self) { try LayoutsPlan.resized("bigger", much: false, now: a, free: a) }
        #expect(throws: Trouble.self) { try LayoutsPlan.resized("smaller", much: false, now: box(0, 40, 300, 150), free: a) }
        let off = try LayoutsPlan.resized("bigger", much: false, now: box(1400, 800, 500, 400), free: a)          // it hung over the edge
        #expect(a.contains(off))
    }
    @Test func land() {
        let half = box(0, 40, 750, 880), there = LayoutsPlan.land(half, from: laptop.free, to: desk.free)
        #expect(there == box(1500, -375, 1280, 1415)); #expect(LayoutsPlan.land(there, from: desk.free, to: laptop.free) == half)
        #expect(LayoutsPlan.land(laptop.free, from: laptop.free, to: desk.free) == desk.free)
        let free = LayoutsPlan.land(box(400, 260, 700, 440), from: laptop.free, to: desk.free)
        #expect(free.size == CGSize(width: 700, height: 440) && abs(free.midX - desk.free.midX) <= 1 && abs(free.midY - desk.free.midY) <= 1)
        #expect(laptop.free.contains(LayoutsPlan.land(box(1700, -300, 2200, 1300), from: desk.free, to: laptop.free)))
        for r in [box(-300, -200, 900, 700), box(1400, 900, 500, 500), box(0, 0, 9000, 9000)] { #expect(desk.free.contains(LayoutsPlan.land(r, from: laptop.free, to: desk.free)), "\(r)") }
    }
    @Test func settled() {
        let a = laptop.free
        #expect(LayoutsPlan.settled(box(750, 480, 900, 440), want: box(750, 480, 750, 440), free: a) == box(600, 480, 900, 440))          // too wide for the right half
        #expect(LayoutsPlan.settled(box(750, 40, 400, 880), want: box(750, 40, 750, 880), free: a) == box(1100, 40, 400, 880))           // one that cannot grow
        #expect(LayoutsPlan.settled(box(0, 40, 750, 875), want: box(0, 40, 750, 880), free: a) == box(0, 40, 750, 875))                 // a terminal goes by whole lines
        #expect(LayoutsPlan.settled(box(0, 40, 2000, 880), want: box(0, 40, 1500, 880), free: a).minX == 0)
    }
    @Test func whichScreen() throws {
        let two = [laptop, desk], three = [laptop, desk, LayoutsScreen(name: "Old", whole: box(-1280, 0, 1280, 1024), free: box(-1280, 0, 1280, 1024))]
        func w(_ all: [LayoutsScreen], _ now: Int, _ t: String) throws -> Int { try LayoutsPlan.which(all, now: now, t) }
        #expect(try w(two, 0, "second") == 1 && w(two, 1, "main") == 0 && w(two, 1, "first") == 0 && w(two, 0, "right") == 1 && w(two, 1, "right") == 1 && w(two, 1, "left") == 0 && w(two, 0, "other") == 1 && w(two, 1, "other") == 0)
        #expect(try w(two, 1, "own") == 0 && w(two, 0, "external") == 1 && w(two, 1, "") == 1 && w(two, 1, "here") == 1)
        #expect(try w(three, 0, "left") == 2 && w(three, 0, "middle") == 0 && w(three, 0, "second") == 2 && w(three, 0, "third") == 1 && w(three, 0, "next") == 1 && w(three, 1, "next") == 2 && w(three, 0, "previous") == 2)
        #expect(try w([laptop, above], 0, "top") == 1 && w([laptop, above], 1, "bottom") == 0)
        for (all, t) in [(two, "third"), (two, "top"), (two, "middle"), ([laptop, above], "left"), ([laptop], "other"), ([laptop], "second"), ([laptop], "left"), ([laptop], "external"), ([desk], "own"), (three, "external"), (two, "purple"), ([], "main")] { #expect(throws: Trouble.self, "\(t)") { try w(all, 0, t) } }
    }
    @Test func onWhich() {
        #expect(LayoutsPlan.on([laptop, desk], box(1400, 100, 300, 200)) == 1 && LayoutsPlan.on([laptop, desk], box(1200, 100, 400, 200)) == 0)
        #expect(LayoutsPlan.on([laptop, desk], box(-900, 100, 300, 200)) == 0 && LayoutsPlan.on([laptop, desk], box(5000, 100, 300, 200)) == 1)          // left behind where no screen is now
        #expect(LayoutsPlan.on([laptop, above], box(100, -300, 300, 200)) == 1)
    }
    @Test func shares() {
        for s in [laptop, desk, above] { for r in [box(s.free.minX, s.free.minY, 500, 400), s.free, box(s.free.minX + 333, s.free.minY + 77, 411, 303)] { #expect(LayoutsPlan.share(LayoutsPlan.shares(r, of: s.free), of: s.free) == r) } }
        #expect(LayoutsPlan.share([0, 1], of: desk.free) == desk.free && LayoutsPlan.share([.infinity, 0, 1, 1], of: desk.free) == desk.free)
    }
    private func row(_ s: LayoutsScreen, _ n: Int, _ b: [Double] = [0, 0, 0.5, 1]) -> LayoutsRow { LayoutsRow(app: "A", bundle: "a", screen: s.name, number: n, main: s.main, whole: s.whole, box: b) }
    @Test func theScreenItWasOn() {
        let r = row(desk, 1)
        #expect(LayoutsPlan.again(r, [laptop, desk]) == (1, true) && LayoutsPlan.again(r, [desk, laptop]) == (0, true))
        #expect(LayoutsPlan.again(r, [laptop]) == (0, false))
        var moved = desk; moved.whole.origin.x = -2560; moved.free.origin.x = -2560
        #expect(LayoutsPlan.again(r, [laptop, moved]) == (1, true))
        #expect(LayoutsPlan.again(r, [laptop, above]) == (1, false))
        #expect(LayoutsPlan.again(row(laptop, 0), [LayoutsScreen(name: "TV", whole: above.whole, free: above.free, main: true), desk]) == (0, false))
        let twin1 = LayoutsScreen(name: "LG", whole: box(1500, 0, 1920, 1080), free: box(1500, 25, 1920, 1055)), twin2 = LayoutsScreen(name: "LG", whole: box(3420, 0, 1920, 1080), free: box(3420, 25, 1920, 1055))
        #expect(LayoutsPlan.again(row(twin2, 2), [laptop, twin1, twin2]) == (2, true) && LayoutsPlan.again(row(twin2, 2), [laptop, twin2, twin1]) == (1, true))
    }
    @Test func reachable() {
        let tiny = LayoutsScreen(name: "S", whole: box(0, 0, 800, 600), free: box(0, 25, 800, 500), main: true)
        for b in [[0, 0, 0.05, 0.05], [0.9, 0.9, 1.4, 1.5], [-0.5, -0.2, 0.1, 0.1], [0.5, 0.5, 0.5, 0.5], [0, 0, 1, 1]] { let t = LayoutsPlan.target(row(desk, 1, b), tiny); #expect(tiny.free.contains(t) && t.width >= 240 && t.height >= 140, "\(b) \(t)") }
    }
    @Test func stack() {
        let a = win(1, "A", box(0, 0, 100, 100)), b = win(2, "B", box(0, 0, 200, 100)), c = win(3, "C", box(5, 5, 100, 100), small: true)
        #expect(LayoutsPlan.stacked([c, a, b], [(9, box(0, 0, 100, 100)), (2, box(0, 0, 200, 101)), (1, box(0, 0, 100, 100))]).map(\.id) == [2, 1, 3])
    }
}
private func == (a: (screen: Int, same: Bool), b: (Int, Bool)) -> Bool { a.screen == b.0 && a.same == b.1 }

@Suite struct LayoutsAtWork {
    private func full() -> LayoutsFakeRoom {
        let r = LayoutsFakeRoom(); r.all = [laptop, desk]
        r.open = [win(1, "OBS", box(0, 40, 750, 880)), win(2, "Chat", box(1500, -375, 1280, 1415)), win(3, "Notes", box(300, 300, 400, 300), small: true)]
        return r
    }
    @Test func thereAndBack() throws {
        let r = full(), (k, m, u) = scene(r)
        #expect(try k.serve(layoutStep("save"), m) == "Saved streaming: OBS and Chat, on 2 screens.")          // what is in the Dock stands nowhere
        #expect(k.facts(m) == "Saved window layouts: streaming")
        u.all = []
        let messy = [box(700, 500, 400, 300), box(20, 60, 900, 700)]
        r.open[0].at = messy[0]; r.open[1].at = messy[1]; r.open[1].small = true
        #expect(try k.serve(layoutStep("use", "my Streaming setup"), m) == "Streaming is up.")
        #expect(r.at(1) == box(0, 40, 750, 880) && r.at(2) == box(1500, -375, 1280, 1415) && r.open[1].small == false && r.open[2].small)
        #expect(r.did.last == "raise 1")                    // the one that was in front is in front
        try u.back()
        #expect(r.at(1) == messy[0] && r.at(2) == messy[1] && r.open[1].small)
    }
    @Test func opensWhatIsMissing() throws {
        let r = full(), (k, m, u) = scene(r); _ = try k.serve(layoutStep("save"), m)
        r.open.removeAll { $0.id != 1 }; r.slow = 3
        r.installed["test.chat"] = [win(8, "Chat", box(50, 50, 500, 500))]
        #expect(try k.serve(layoutStep("use"), m) == "Streaming is up."); #expect(r.at(8) == box(1500, -375, 1280, 1415) && r.did.filter { $0.hasPrefix("open") } == ["open Chat"])
        r.open.removeAll { $0.id == 1 }; try u.back()          // a closed one is no reason to stop
    }
    @Test func anAppThatMovesItselfAfterwards() throws {
        let r = full(), (k, m, _) = scene(r); _ = try k.serve(layoutStep("save"), m)
        r.open.removeAll { $0.id == 2 }; r.installed["test.chat"] = [win(8, "Chat", box(50, 50, 500, 500))]
        r.onWait = { r in if r.ticks == 2, let i = r.open.firstIndex(where: { $0.id == 8 }) { r.open[i].at = box(90, 90, 500, 500) } }
        _ = try k.serve(layoutStep("use"), m); #expect(r.at(8) == box(1500, -375, 1280, 1415))
    }
    @Test func saysWhatItCouldNot() throws {
        let r = full(), (k, m, _) = scene(r); _ = try k.serve(layoutStep("save"), m)
        r.open.removeAll { $0.id == 2 }
        #expect(try k.serve(layoutStep("use"), m) == "Streaming is up, but Chat is not on this Mac.")
        r.installed["test.chat"] = []
        #expect(try k.serve(layoutStep("use"), m) == "Streaming is up, but Chat showed no window in time.")
        r.installed["test.chat"] = [win(8, "Chat", box(50, 50, 500, 500))]; r.fixed = [8]
        #expect(try k.serve(layoutStep("use"), m) == "Streaming is up, but Chat did not let me move it.")
        r.fixed = []; r.least[1] = CGSize(width: 1000, height: 300)
        #expect(try k.serve(layoutStep("use"), m) == "Streaming is up, but OBS does not go as small.")
        r.fixed = [1, 8]
        #expect(throws: Trouble.self) { try k.serve(layoutStep("use"), m) }
    }
    @Test func twoOfOneApp() throws {
        let r = LayoutsFakeRoom(), (k, m, _) = scene(r)
        r.open = [win(1, "Notes", box(0, 40, 750, 880), "Plan"), win(2, "Notes", box(750, 40, 750, 880), "Script")]
        _ = try k.serve(layoutStep("save"), m)
        r.open = [win(5, "Notes", box(0, 40, 750, 880), "Script"), win(6, "Notes", box(750, 40, 750, 880), "Plan"), win(7, "Notes", box(100, 100, 300, 300), "Other")]
        _ = try k.serve(layoutStep("use"), m)
        #expect(r.at(6)?.minX == 0 && r.at(5)?.minX == 750 && r.at(7) == box(100, 100, 300, 300))
        r.open = [win(9, "Notes", box(700, 40, 750, 880), "New")]          // the nearest place, and nothing is started for the other
        r.did = []
        #expect(try k.serve(layoutStep("use"), m) == "Streaming is up, but Notes had more windows then."); #expect(r.at(9)?.minX == 750 && !r.did.contains("open Notes"))
    }
    @Test func screenIsGone() throws {
        let r = full(), (k, m, _) = scene(r); _ = try k.serve(layoutStep("save"), m)
        r.all = [laptop]; r.open[1].at = box(100, 100, 600, 500)
        let said = try k.serve(layoutStep("use"), m)
        #expect(said.hasPrefix("Streaming is up.") && said.contains("not connected") && r.at(2) == box(0, 40, 750, 880))
    }
    @Test func dockCameUp() throws {
        let r = full(), (k, m, _) = scene(r); _ = try k.serve(layoutStep("save"), m)
        r.all[0].free = box(90, 40, 1410, 960)
        #expect(try k.serve(layoutStep("use"), m) == "Streaming is up."); #expect(r.at(1) == box(90, 40, 705, 960))
    }
    @Test func onlyWhatIsNeededIsKept() throws {
        let r = LayoutsFakeRoom(), store = temporary(), (k, m, _) = scene(r, store, hidden: ["Diary"])
        r.open = [win(1, "Diary", box(0, 40, 500, 500), "secret one"), win(2, "Diary", box(500, 40, 500, 500), "secret two"), win(3, "Safari", box(0, 540, 500, 300), "a page", browser: true), win(4, "Safari", box(500, 540, 500, 300), "bank page", browser: true),
                  win(5, "Preview", box(1000, 40, 400, 300), "Chase statement.pdf"), win(6, "Preview", box(1000, 340, 400, 300), "Map.pdf"), win(7, "Mail", box(1000, 640, 400, 200), "Inbox of Ada")]
        store.save("private", [Shut(name: "Chase")])
        _ = try k.serve(layoutStep("save"), m)
        let kept = try String(contentsOf: store.folder.appendingPathComponent("layouts.json"), encoding: .utf8)
        for t in ["secret", "page", "Chase", "Inbox"] { #expect(!kept.contains(t), "\(t)") }
        #expect(kept.contains("Map.pdf") && kept.contains("Diary"))
    }
    @Test func theList() throws {
        let r = full(), (k, m, u) = scene(r)
        #expect(try k.serve(layoutStep("list"), m).contains("no saved layouts")); #expect(k.facts(m) == "")
        #expect(throws: Trouble.self) { try k.serve(layoutStep("delete"), m) }
        #expect(throws: Trouble.self) { try k.serve(layoutStep("use"), m) }
        #expect(throws: Pass.self) { try k.serve(Step(["do": "layout", "to": "use", "name": "printer", "maybe": "yes"]), m) }
        _ = try k.serve(layoutStep("save"), m); _ = try k.serve(layoutStep("save", "work"), m)
        #expect(try k.serve(layoutStep("list"), m) == "You have 2 layouts: streaming and work.")
        u.all = []
        #expect(try k.serve(layoutStep("save", "the streaming layout"), m).hasPrefix("Replaced streaming"))
        r.open = []; #expect(throws: Trouble.self) { try k.serve(layoutStep("save", "empty"), m) }
        #expect(try k.serve(layoutStep("delete"), m) == "Deleted the layout streaming."); #expect(LayoutsKnack.book(m).layouts.map(\.name) == ["work"])
        try u.back(); #expect(Set(LayoutsKnack.book(m).layouts.map(\.name)) == ["streaming", "work"])
    }
    @Test func stopIsStop() throws {
        let r = full(); var n = 0
        let store = temporary(); _ = try scene(r, store).0.serve(layoutStep("save"), scene(r, store).1)
        let (k, m, u) = scene(r, store, stopped: { n += 1; return n > 1 })
        r.open[0].at = box(5, 45, 300, 300); r.open[1].at = box(9, 49, 300, 300)
        #expect(throws: Halt.self) { try k.serve(layoutStep("use"), m) }
        try u.back(); #expect(r.at(1) == box(5, 45, 300, 300) && r.at(2) == box(9, 49, 300, 300))
    }
    @Test func theWindowInFront() throws {
        let r = full(), s = Fake([]), (k, m, u) = scene(r, front: s); s.place = box(200, 200, 600, 400)
        func go(_ t: String) throws -> String { try k.serve(Step(#require(says(t), "\(t)")), m) }
        #expect(try go("put this in the bottom right corner") == ""); #expect(s.place == box(750, 480, 750, 440))
        try u.back(); #expect(s.place == box(200, 200, 600, 400))
        _ = try go("put this on the left half of my second screen"); #expect(s.place == box(1500, -375, 1280, 1415))
        _ = try go("move this to my other screen"); #expect(s.place == box(0, 40, 750, 880))
        #expect(throws: Trouble.self) { try go("move this to the left screen") }
        _ = try go("left third"); #expect(s.place == box(0, 40, 500, 880))
        _ = try go("make this window wider"); #expect(s.place == box(0, 40, 600, 880))
        s.selection = "a heading"; #expect(throws: Pass.self) { try go("center this") }
        _ = try go("center this window"); #expect(s.place?.midX == 750)
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "place", "at": "moon"]), m) }
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "place"]), m) }
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "place", "at": "center"]), scene(r).1) }          // no window at all
    }
    @Test func anotherApp() throws {
        let r = full(), (k, m, u) = scene(r); r.open.append(win(4, "Google Chrome", box(100, 100, 500, 500))); r.least[4] = CGSize(width: 900, height: 200)
        #expect(try k.serve(Step(["do": "place", "app": "chrome", "at": "top right"]), m).contains("does not go any smaller")); #expect(r.at(4) == box(600, 40, 900, 440) && r.did.last == "raise 4")
        try u.back(); #expect(r.at(4)?.minX == 100)
        #expect(throws: Pass.self) { try k.serve(Step(#require(says("put milk in the top left corner"))), m) }
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "place", "app": "Notes", "at": "center"]), m) }          // it is in the Dock
    }
    @Test func practiceTouchesNothing() { #expect(throws: Trouble.self) { try LayoutsKnack().serve(Step(["do": "place", "at": "center"]), Moment(screen: Fake([]), store: temporary())) } }
}

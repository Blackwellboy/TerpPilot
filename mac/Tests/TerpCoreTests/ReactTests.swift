import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

// "As soon as it says Uploaded, open Twitch": what is understood, what is not, and that nothing runs before its time.

private func heard(_ t: String) -> Wait? { if case .wait(let w)? = Reflexes.react(t) { w } else { nil } }
private func waits(_ u: Until?, _ said: String, _ goal: String?) -> Wait { Wait(until: u, said: said, goal: goal) }
private func text(_ id: Int, _ t: String, _ x: CGFloat = 0, _ y: CGFloat = 0) -> Row { Row(id: id, kind: .text, label: t, frame: x + y == 0 ? .zero : CGRect(x: x, y: y, width: 80, height: 20)) }
private func key(_ id: Int, _ t: String, on: Bool = true) -> Row { Row(id: id, kind: .button, label: t, enabled: on) }
private func gone(_ n: Watch.News) -> String? { if case .lost(let t) = n { t } else { nil } }
private func came(_ n: Watch.News) -> String? { if case .happened(let t) = n { t } else { nil } }

private final class Awaited: @unchecked Sendable {
    private let lock = NSLock(); private var all: [Watch] = []
    init(_ p: Pilot) { p.emit = { [self] e in if case .watch(let w) = e { lock.withLock { all.append(w) } } } }
    var watches: [Watch] { lock.withLock { all } }
}

@Suite struct ReactWords {
    @Test func theGoalIsTheirs() {
        #expect(heard("As soon as it says Uploaded, open Twitch.") == waits(.shows("Uploaded"), "it says Uploaded", "open Twitch"))
        #expect(heard("as soon as it says uploaded open twitch") == waits(.shows("uploaded"), "it says uploaded", "open twitch"))
        #expect(heard("Open Twitch when it says Uploaded") == waits(.shows("Uploaded"), "it says Uploaded", "Open Twitch"))
        #expect(heard("Tell me when it says Ready and open Calculator") == waits(.shows("Ready"), "it says Ready", "open Calculator"))
        #expect(heard("when the build is done, play a sound") == waits(.bar, "the build is done", nil))
        #expect(heard("when the build is done, tell me and pause the music") == waits(.bar, "the build is done", "pause the music"))
        #expect(heard("when it's finished, open Twitch and play a sound")?.goal == "open Twitch")
        #expect(heard("when it no longer says Loading, open Twitch")?.until == .gone("Loading"))
        #expect(heard("when the stream goes live, open Twitch") == waits(nil, "the stream goes live", "open Twitch"))
        #expect(heard("pause the music when it says On Air and open Notes")?.goal == "pause the music and open Notes")
    }
    @Test func changesAndNumbers() {
        #expect(heard("tell me when it changes")?.until == .changes(nil)); #expect(heard("let me know when something changes")?.until == .changes(nil))
        #expect(heard("tell me when the score changes")?.until == .changes("score"))
        #expect(heard("tell me when the price is below 50")?.until == .number("price", .below, 50)); #expect(heard("tell me when the price drops below $49.99")?.until == .number("price", .below, 49.99))
        #expect(heard("tell me when it's under fifty dollars")?.until == .number("", .below, 50)); #expect(heard("when the battery is above eighty percent, open Notes")?.until == .number("battery%", .above, 80))
        #expect(heard("tell me when the count reaches two hundred")?.until == .number("count", .reaches, 200))
    }
    @Test func presses() {
        for t in ["press Claim the moment it appears", "Please click the Claim button as soon as it's there", "when Claim appears, press it", "hit Claim when it can be clicked"] { #expect(heard(t)?.until == .there("Claim"), "\(t)"); #expect(heard(t)?.goal == nil) }
        #expect(heard("press Start when it says Go") == waits(.shows("Go"), "it says Go", "press Start"))
        if case .no? = Reflexes.react("press Claim every time it appears") {} else { Issue.record("again and again") }
        #expect(heard("when it says ready to play open Twitch")?.until == .shows("ready to play"))
        if case .no? = Reflexes.react("when it says press start open Twitch") {} else { Issue.record("guessed where the words end") }
    }
    @Test(arguments: ["open Twitch", "when is the next train", "tell me when this is done", "tell me when it says build complete", "when I say tea, open Notes", "what does it mean when it says error", "write a note that says call me when it is done",
                      "search for what happens when it changes", "tell me a story", "send Ada a message that I'll come when it says ready", "when you're done, close it", "press it when it appears", "press enter when it appears", "click next", "tell me what to do when it changes",
                      "open GitHub and tell me when it says Merged", "once the page loads, press Sign in", "tell me when the next train goes", "press the moment", "type call me when it says ready", "when was the page updated", "tell me when it shows up", "tell me when there are less than 5 orders"])
    func notThese(_ t: String) { #expect(Reflexes.react(t) == nil, "\(t)") }
    @Test func aboutThatWindow() {
        for t in ["close it", "press Merge", "refresh the page", "then type hello"] { #expect(Reflexes.needsWindow(t), "\(t)") }
        for t in ["open Twitch", "pause the music", "mute", "start stream mode"] { #expect(!Reflexes.needsWindow(t), "\(t)") }
    }
}

@Suite struct ReactFigures {
    @Test func written() {
        for (t, n) in [("1,299.50", 1299.5), ("1.299,50", 1299.5), ("49,99", 49.99), ("1,299", 1299), ("1.5k", 1500), ("-3", -3), ("0.5", 0.5)] { #expect(Figures.value(t) == n, "\(t)") }
        #expect(Figures.value("1.299", euro: true) == 1299)
        #expect(Figures.all("Was 80, now $45.00 (10% off)").map(\.0) == [45]); #expect(Figures.all("12:30 on 2026-12-25").isEmpty); #expect(Figures.all("45GB free").map(\.0) == [45])
        for (t, n) in [("fifty", 50.0), ("$49.99", 49.99), ("a hundred", 100), ("two thousand five hundred", 2500), ("one hundred and five", 105)] { #expect(Figures.said(t) == n, "\(t)") }
        for t in ["half", "the moon", "", "hundred moons"] { #expect(Figures.said(t) == nil, "\(t)") }
    }
    @Test func besideTheWords() {
        #expect(Figures.read("price", [text(1, "Price: $45")]).hit?.n == 45)
        #expect(Figures.read("price", [text(1, "Price"), text(2, "$45")]).hit?.n == 45)
        #expect(Figures.read("price", [text(1, "Price", 10, 10), text(2, "$9", 10, 300), text(3, "$45", 120, 11), text(4, "$7", 10, 34)]).hit?.n == 45)          // the same line goes before the one below
        #expect(Figures.read("price", [text(1, "Lamp"), text(2, "$45")]).hit?.n == 45)
        #expect(Figures.read("price", [text(1, "Price drops to 12 soon"), text(2, "Price $45")]).hit?.n == nil || Figures.read("price", [text(1, "Our price of 12"), text(2, "Price $45")]).hit?.n == 45)
        let two = Figures.read("price", [text(1, "Price $45"), text(2, "Price $60")]); #expect(two.hit == nil && two.many)
        #expect(Figures.read("price", [text(1, "Price $45"), text(2, "Price $60")], id: 2).hit?.n == 60)
        #expect(Figures.read("price", [text(1, "Price $59 $49")]).hit == nil)                // which one counts?
        #expect(Figures.read("price", [text(1, "Pricey 45")]).hit == nil)
    }
}

@Suite struct ReactWatches {
    @Test func below() throws {
        let s = Fake([text(1, "Price: $60.00"), text(2, "Rating 4.5")]), w = try Watch(s, .number("price", .below, 50))
        #expect(w.what.contains("60.00") && w.look() == .nothing); s.rows[0].label = "Price: $50.00"; _ = w.look(); #expect(w.look() == .nothing)
        s.rows[0].label = "Price: $49.50"; #expect(w.look() == .nothing); #expect(came(w.look())?.contains("49.50") == true)
        #expect(throws: (any Error).self) { try Watch(s, .number("price", .below, 50)) }; #expect(throws: (any Error).self) { try Watch(s, .number("weight", .below, 50)) }
    }
    @Test func reaches() { #expect(Watch.holds(51, .reaches, 50, from: 40) && Watch.holds(49, .reaches, 50, from: 60) && !Watch.holds(45, .reaches, 50, from: 40) && Watch.holds(50, .reaches, 50, from: 40)) }
    @Test func aChange() throws {
        let s = Fake([text(1, "Order open"), text(2, "0:01"), text(3, "Tick 1")]), w = try Watch(s, .changes(nil))
        for i in 2..<8 { s.rows[1].label = "0:0\(i)"; s.rows[2].label = "Tick \(i)"; #expect(w.look() == .nothing) }
        s.rows[0].label = "Order shipped"; #expect(w.look() == .nothing); #expect(came(w.look())?.contains("Order shipped") == true)
    }
    @Test func scrollingIsNoChange() throws {
        let s = Fake((1...6).map { text($0, "Line \($0)", 5, CGFloat($0) * 30) }), w = try Watch(s, .changes(nil)); for _ in 0..<4 { _ = w.look() }
        s.rows = (3...8).map { text($0, "Line \($0)", 5, CGFloat($0) * 30 - 60) }; _ = w.look(); #expect(w.look() == .nothing)
    }
    @Test func besideAName() throws {
        let s = Fake([text(1, "Status: open"), text(2, "Visitors: 5")]), w = try Watch(s, .changes("status")); s.rows[1].label = "Visitors: 6"; _ = w.look(); #expect(w.look() == .nothing)
        s.rows[0].label = "Status: closed"; _ = w.look(); #expect(came(w.look())?.contains("closed") == true)
    }
    @Test func aCancelledBarDoesNotGoOn() throws {
        let bar = Row(id: 9, kind: .progress, label: "Copying", value: "12%"), s = Fake([bar]), w = try Watch(s, .bar, goal: "open Twitch"); s.rows = []; _ = w.look()
        #expect(gone(w.look())?.contains("open Twitch") == true)
        let t = Fake([bar]), v = try Watch(t, .bar, goal: "open Twitch"); t.rows[0].value = "100%"; _ = v.look(); #expect(came(v.look()) != nil)
    }
    @Test func anotherSiteDoesNotCount() throws {
        let s = Fake([text(1, "Loading")]); s.isBrowser = true; s.url = "https://shop.example/a"
        let w = try Watch(s, .gone("Loading"), goal: "open Twitch"), p = try Watch(s, .there("Claim"))
        s.url = "https://other.example/"; s.rows = [key(5, "Claim")]
        for _ in 0..<3 { #expect(w.look() == .nothing && p.look() == .nothing) }; #expect(s.pressed.isEmpty)
        s.url = "https://shop.example/b"; #expect(came(p.look()) != nil && s.pressed == [5])
    }
}

@Suite struct ReactPresses {
    private func shop(_ name: String = "Claim", allowed: Bool = false) throws -> (Fake, Watch) { let s = Fake([text(1, "Soon")]); s.onPress = { s, _ in s.rows.append(text(77, "Thanks")) }; return (s, try Watch(s, .there(name), allowed: allowed)) }
    @Test func once() throws {
        let (s, w) = try shop(); #expect(w.look() == .nothing); s.rows.append(key(4, "Claim", on: false)); #expect(w.look() == .nothing && s.pressed.isEmpty)
        s.rows[1].enabled = true; #expect(came(w.look()) == "I pressed “Claim” in Notes"); #expect(w.look() == .nothing && s.pressed == [4])
    }
    @Test(arguments: ["Claim later", "Unclaim", "Claim all", "Reclaim", "Claim reward"]) func onlyThatName(_ n: String) throws { let (s, w) = try shop(); s.rows.append(key(4, n)); #expect(w.look() == .nothing && s.pressed.isEmpty) }
    @Test func notOneOfTwo() throws { let (s, w) = try shop(); s.rows += [key(4, "Claim"), key(5, "Claim")]; #expect(gone(w.look()) != nil && s.pressed.isEmpty) }
    @Test func wordsAreNoButton() throws { let (s, w) = try shop(); s.rows.append(text(4, "Claim")); #expect(w.look() == .nothing && s.pressed.isEmpty) }
    @Test func theGateDecides() throws {
        let (s, w) = try shop("Send"); s.rows.append(key(4, "Send")); #expect(gone(w.look())?.contains("needs your yes") == true && s.pressed.isEmpty)
        let (t, v) = try shop("Send", allowed: true); t.rows.append(key(4, "Send")); #expect(came(v.look()) != nil && t.pressed == [4])
        let (u, x) = try shop("Send", allowed: true); u.rows += [Row(id: 3, kind: .area, label: "Message", value: "Something else"), key(4, "Send")]; #expect(gone(x.look()) != nil && u.pressed.isEmpty)          // the yes was not for this text
        let (d, y) = try shop("OK", allowed: true); d.dialog = ["Delete all files?"]; d.rows.append(key(4, "OK")); #expect(gone(y.look()) != nil && d.pressed.isEmpty)
    }
    @Test func dropped() throws { let (s, w) = try shop(); w.drop(); s.rows.append(key(4, "Claim")); #expect(w.look() == .nothing && s.pressed.isEmpty) }
    @Test func nothingHappened() throws { let (s, w) = try shop(); s.onPress = { _, _ in }; s.rows.append(key(4, "Claim")); #expect(came(w.look())?.contains("nothing in the window changed") == true) }
    @Test func thereAlready() { #expect(throws: (any Error).self) { try Watch(Fake([key(4, "Claim")]), .there("Claim")) } }
}

private final class CloseWindow: Services {
    var pressed: () -> Void = {}
    func facts() -> String { "" }
    func serve(_ step: Step, _ screen: Screen?) throws -> String {
        guard step.act == "pc", step.string("act") == "close", let screen else { throw Trouble("unexpected step") }
        try screen.window("close")
        pressed()
        return ""
    }
}

@Suite struct ReactJobs {
    @Test(arguments: ["closed", "save sheet", "focus only", "failed", "stop", "partial", "ambiguous", "sibling", "scroll", "extra"])
    func onlyConfirmedCloseCanLeadToAnIndependentOpen(_ change: String) async throws {
        let s = Fake([]), d = Desk(s), close = CloseWindow(), (p, brain) = pilot(d, [], close), log = Awaited(p)
        s.app = "Uploader"; s.bundle = "test.uploader"; s.stuck = change == "failed"
        let other = Fake([]), notes = Fake([])
        other.key = 2; notes.key = 3
        d.apps.formUnion(["notes", "note"])     // ordinary opening accepts a partial match
        if change != "ambiguous" { d.exactApps["notes"] = ("test.notes", 1) }
        close.pressed = { [weak p] in
            if change == "save sheet" { s.dialog = ["Save changes?", "Save", "Cancel"]; return }
            d.front = other
            if change != "focus only" { d.invalidWindows.insert(s.key) }
            if change == "stop" { p?.halt() }
        }
        d.onOpen = { [weak d] _ in d?.front = change == "sibling" ? other : notes; return notes }
        let next = switch change {
        case "scroll": "scroll down"
        case "partial": "open Note"
        case "extra": "open Notes and scroll down"
        default: "open Notes"
        }
        p.approve = { _ in true }
        let result = await p.run("When it says Uploaded, close this window and " + next)
        #expect(result?.status == .done && s.did.isEmpty && d.did.isEmpty)
        let w = try #require(log.watches.first)
        s.rows.append(text(3, "Uploaded"))
        #expect(w.look() == .nothing && came(w.look()) != nil)
        let out = await p.follow(w)
        #expect(s.did == ["window close"] && brain.asked.isEmpty)
        #expect(other.did.isEmpty && notes.did.isEmpty)
        #expect(d.did == (["closed", "sibling"].contains(change) ? ["open notes"] : []))
        #expect(out?.status == (change == "closed" ? .done : change == "stop" ? .stopped : .fail))
    }

    @Test(arguments: ["localized", "wrong bundle", "wrong process", "unknown owner", "stale window", "front bundle", "front process"])
    func localizedOpenAfterCloseChecksTheActualLaunch(_ change: String) async throws {
        let s = Fake([]), d = Desk(s), close = CloseWindow(), (p, brain) = pilot(d, [], close)
        s.app = "Uploader"; s.bundle = "test.uploader"
        d.apps.insert("preview")
        d.exactApps["preview"] = ("com.apple.Preview", 42)
        let target = Fake([]), front = Fake([])
        target.app = "Aperçu"; target.key = 2
        target.bundle = change == "wrong bundle" ? "test.lookalike" : "com.apple.Preview"
        target.ownerPID = change == "wrong process" ? 43 : change == "unknown owner" ? nil : 42
        front.app = target.app; front.key = change == "stale window" ? 3 : target.key
        front.bundle = change == "front bundle" ? "test.other" : target.bundle
        front.ownerPID = change == "front process" ? 43 : target.ownerPID
        close.pressed = { d.invalidWindows.insert(s.key) }
        d.onOpen = { [weak d] _ in d?.front = front; return target }
        p.approve = { _ in true }
        let w = try Watch(s, .shows("Uploaded"), goal: "close this window and open Preview")
        let result = await p.follow(w)
        #expect(s.did == ["window close"] && d.did == ["open preview"] && brain.asked.isEmpty)
        #expect(target.did.isEmpty && front.did.isEmpty)
        #expect(result?.status == (change == "localized" ? .done : .fail))
        #expect((result?.steps.last == "Opened Aperçu") == (change == "localized"))
    }

    @Test(arguments: ["finder", "sibling", "wrong bundle", "folder", "no window"])
    func finderCanTakeTheScrollButNeverQuitIt(_ change: String) async throws {
        let s = Fake([key(1, "Done")]), d = Desk(s), (p, brain) = pilot(d, [])
        let finder = Fake([]), sibling = Fake([])
        finder.key = change == "no window" ? 0 : 2; sibling.key = 3
        finder.app = "Finder"; finder.bundle = change == "wrong bundle" ? "test.lookalike" : "com.apple.finder"
        sibling.app = "Finder"; sibling.bundle = "com.apple.finder"
        s.onPress = { view, _ in view.rows = [] }
        let name = change == "folder" ? "downloads" : "finder"
        d.apps.insert(name)
        d.onOpen = { [weak d] _ in d?.front = change == "sibling" ? sibling : finder; return finder }
        let w = try Watch(s, .shows("Uploaded"), goal: "click Done and open \(name) and scroll down")
        p.approve = { _ in true }
        let out = await p.follow(w)
        #expect(s.pressed == [1] && sibling.did.isEmpty && brain.asked.isEmpty)
        #expect(finder.did == (change == "finder" ? ["scroll down"] : []))
        #expect(out?.status == (change == "finder" ? .done : .fail))
        let quit = await p.run("quit it")
        #expect(quit?.status == .ask && d.did == ["open \(name)"])
    }

    @Test(arguments: ["requested", "sibling", "wrong app", "original", "browser", "stop"])
    func aNamedAppTakesOnlyItsOwnRemainingClauses(_ change: String) async throws {
        let s = Fake([key(1, "Done")]), d = Desk(s), (p, brain) = pilot(d, []), log = Awaited(p)
        s.app = "Uploader"; s.bundle = "test.uploader"
        s.onPress = { view, _ in view.rows = [key(4, "New Note")] }
        let notes = Fake([key(2, "New Note")]), sibling = Fake(notes.rows)
        notes.key = 2; sibling.key = 3
        if change == "wrong app" { notes.app = "Notepad"; notes.bundle = "test.notepad" }
        if change == "browser" { notes.isBrowser = true; notes.url = "https://other.example" }
        notes.onPress = { view, _ in view.rows = [] }
        d.apps.insert("notes")
        d.onOpen = { [weak d, weak p] _ in
            if change == "original" { return s }
            d?.front = change == "sibling" ? sibling : notes
            if change == "stop" { p?.halt() }
            return notes
        }
        p.approve = { _ in true }
        let result = await p.run("When it says Uploaded, click Done and open Notes and press New Note")
        #expect(result?.status == .done && s.did.isEmpty && d.did.isEmpty)
        let w = try #require(log.watches.first)
        s.rows.append(text(3, "Uploaded"))
        #expect(w.look() == .nothing && came(w.look()) != nil)
        let out = await p.follow(w)
        #expect(s.pressed == [1] && d.did.map { $0.lowercased() } == ["open notes"])
        #expect(sibling.did.isEmpty && brain.asked.isEmpty)
        if change == "requested" {
            #expect(notes.pressed == [2] && out?.status == .done)
        } else {
            #expect(notes.did.isEmpty && out?.status != .done)
        }
    }

    @Test func anApprovalDoesNotMoveToTheOpenedApp() async throws {
        let s = Fake([key(1, "Send")]), d = Desk(s), (p, _) = pilot(d, [])
        s.app = "Mail"; s.bundle = "test.mail"
        let notes = Fake([key(1, "Send")]); notes.key = 2
        d.apps.insert("notes")
        d.onOpen = { [weak d] _ in d?.front = notes; return notes }
        s.onPress = { view, _ in view.rows = [] }
        let w = try Watch(s, .shows("Uploaded"), goal: "press Send and open Notes and press Send")
        var asked = 0
        p.approve = { _ in asked += 1; return asked == 1 }
        let result = await p.follow(w)
        #expect(result?.status == .declined && asked == 2)
        #expect(s.pressed == [1] && notes.did.isEmpty)
    }

    @Test(arguments: ["native", "sheet", "other app", "other site", "another tab"])
    func delayedSaveChecksOnlyItsOwnDialog(_ change: String) async throws {
        let s = Fake([key(1, "Save")]), d = Desk(s), (p, _) = pilot(d, [])
        let alert = Fake([text(9, "The disk is full.")])
        alert.key = 2; alert.dialog = ["The disk is full."]
        if change == "other app" { alert.bundle = "test.other" }
        if change == "other site" || change == "another tab" {
            s.isBrowser = true; s.url = "https://files.example/"
            alert.isBrowser = true; alert.url = "https://other.example/"
        }
        var reads = 0
        alert.onRead = { _ in reads += 1 }
        s.onPress = { [weak d] view, _ in
            if change == "sheet" { view.dialog = alert.dialog }
            else if change == "another tab" {
                view.url = alert.url; view.dialog = alert.dialog; view.onRead = { _ in reads += 1 }
            } else { d?.front = alert }
        }
        p.approve = { _ in true }
        let w = try Watch(s, .shows("Uploaded"), goal: "press Save")
        let out = await p.follow(w)
        #expect(s.pressed == [1] && alert.did.isEmpty)
        if change == "native" || change == "sheet" {
            #expect(out?.status == .unproven && out?.say.contains("disk is full") == true)
        } else {
            #expect(reads == 0 && out?.say.contains("disk is full") == false)
        }
    }

    @Test func pressClockStartsWhenThereIsRoom() async throws {
        let s = Fake([text(1, "Soon")]), (p, _) = pilot(Desk(s), []), log = Awaited(p)
        var approved = Date.distantFuture, reserved = Date.distantFuture
        p.approve = { _ in approved = Date(); return true }
        p.room = { _ in reserved = Date(); return true }
        let result = await p.run("press Submit the moment it appears")
        let w = try #require(log.watches.first)
        #expect(result?.status == .done && w.presses)
        #expect(approved <= reserved && reserved <= w.since && w.since <= Date())
        #expect(Watch.pressing == 600)
    }

    @Test(arguments: ["site", "window", "unknown", "already there", "same site"])
    func approvalKeepsItsOriginalWatch(_ change: String) async throws {
        let s = Fake([text(1, "Soon")]), d = Desk(s), (p, _) = pilot(d, []), log = Awaited(p)
        s.isBrowser = true; s.url = "https://shop.example/first"
        let other = Fake(s.rows); other.key = 8; other.isBrowser = true; other.url = s.url
        var questions = 0
        p.approve = { _ in
            questions += 1
            switch change {
            case "site": s.url = "https://other.example/first"
            case "window": d.front = other
            case "unknown": s.url = ""
            case "already there": s.rows.append(key(2, "Submit"))
            default: s.url = "https://shop.example/second"
            }
            return true
        }
        let out = await p.run("press Submit the moment it appears")
        #expect(questions == 1 && s.pressed.isEmpty && other.pressed.isEmpty)
        if change != "same site" {
            #expect(out?.status == .fail && log.watches.isEmpty)
            return
        }
        #expect(out?.status == .done && log.watches.count == 1)
        let w = try #require(log.watches.first)
        s.onPress = { view, _ in view.rows.append(text(3, "Done")) }
        s.rows.append(key(2, "Submit"))
        s.url = "https://other.example/second"
        #expect(w.look() == .nothing && s.pressed.isEmpty)
        s.url = "https://shop.example/third"
        #expect(came(w.look()) != nil && s.pressed == [2])
        #expect(w.look() == .nothing && s.pressed == [2])
    }

    @Test(arguments: ["site", "window"])
    func changedWhileReserving(_ change: String) async throws {
        let s = Fake([text(1, "Soon")]), d = Desk(s), (p, _) = pilot(d, []), log = Awaited(p)
        s.isBrowser = true; s.url = "https://shop.example/"
        var waiting: Watch?
        p.approve = { _ in true }
        p.room = { w in
            waiting = w
            if change == "site" { s.url = "https://other.example/" } else { s.key = 2 }
            return true
        }
        let out = await p.run("press Submit the moment it appears")
        #expect(out?.status == .fail && log.watches.isEmpty)
        let dropped = try #require(waiting)
        s.url = "https://shop.example/"; s.key = 1; s.rows.append(key(2, "Submit"))
        #expect(dropped.cancelled && dropped.look() == .nothing && s.pressed.isEmpty)
    }

    @Test func siteChangeDuringTheLastRead() throws {
        let s = Fake([text(1, "Soon")])
        s.isBrowser = true; s.url = "https://shop.example/"
        let w = try Watch(s, .there("Submit"), allowed: true)
        s.rows.append(key(2, "Submit"))
        var reads = 0
        s.onRead = { view in
            reads += 1
            if reads == 2 { view.url = "https://other.example/" }
        }
        #expect(w.look() == .nothing && reads == 2 && s.pressed.isEmpty)
    }

    @Test func aReceiptDoesNotReadOutTheNextSite() throws {
        let s = Fake([text(1, "Soon")])
        s.isBrowser = true; s.url = "https://shop.example/"
        let w = try Watch(s, .there("Submit"), allowed: true)
        s.rows.append(key(2, "Submit"))
        s.onPress = { view, _ in
            view.url = "https://other.example/"
            view.rows = [text(3, "Error: unrelated page")]
        }
        #expect(came(w.look()) == "I pressed “Submit” in Notes")
        #expect(s.pressed == [2])
        let other = try Watch(s, .there("Submit"), allowed: true)
        #expect(!w.same(as: other))
    }

    @Test(arguments: ["queued", "approval", "window", "same site"])
    func queuedActionKeepsItsSite(_ change: String) async throws {
        let s = Fake(form), d = Desk(s), (p, _) = pilot(d, []), log = Awaited(p)
        s.isBrowser = true; s.url = "https://mail.example/draft"
        let other = Fake(form); other.key = 9; other.isBrowser = true; other.url = s.url
        _ = await p.run("when it says Uploaded, press Send")
        let w = try #require(log.watches.first)
        s.rows.append(text(10, "Uploaded"))
        #expect(w.look() == .nothing && came(w.look()) != nil)
        s.url = change == "queued" ? "https://other.example/" : "https://mail.example/compose"
        s.onPress = { view, _ in view.rows.append(text(11, "Sent")) }
        var questions = 0
        p.approve = { _ in
            questions += 1
            if change == "approval" { s.url = "https://other.example/" }
            if change == "window" { d.front = other }
            return true
        }
        let result = await p.follow(w)
        #expect(questions == (change == "queued" ? 0 : 1) && other.pressed.isEmpty)
        if change == "same site" {
            #expect(result?.status == .done && s.pressed == [2])
        } else {
            #expect(result?.status == .fail && s.pressed.isEmpty)
        }
    }

    @Test func stopDuringTheFinalReading() async throws {
        let s = Fake(form), d = Desk(s), (p, _) = pilot(d, [])
        let w = try Watch(s, .shows("Uploaded"), goal: "open Calculator")
        let reminder = try Watch(s, .shows("Uploaded"))
        #expect(w.canAct && !reminder.canAct)
        s.rows.append(text(301, "Uploaded"))
        #expect(w.look() == .nothing && reminder.look() == .nothing)
        s.onRead = { _ in w.drop() }
        #expect(w.look() == .nothing && w.cancelled)
        #expect(came(reminder.look()) != nil)
        #expect(await p.follow(w)?.status == .stopped)
        #expect(d.did.isEmpty && s.did.isEmpty)
    }
    @Test func stopWhileReservingSpace() async {
        for goal in ["when it says Uploaded, open Calculator", "when the stream goes live, open Calculator", "press Claim the moment it appears"] {
            let s = Fake(form), d = Desk(s)
            let (p, _) = pilot(d, [#"{"do":"watch","shows":"LIVE"}"# + "\n" + #"{"do":"done"}"#]), log = Awaited(p)
            p.room = { [weak p] _ in p?.halt(); return true }
            let out = await p.run(goal)
            #expect(out?.status == .stopped && log.watches.isEmpty)
            #expect(s.did.isEmpty && d.did.isEmpty)
            p.room = { _ in true }
            #expect(await p.run("when it says Uploaded, open Calculator")?.status == .done)
            #expect(log.watches.count == 1)
        }
    }
    @Test func aDroppedPressCannotRetry() throws {
        let s = Fake(form), w = try Watch(s, .there("Claim"))
        #expect(w.canAct)
        s.rows.append(key(301, "Claim"))
        s.onRead = { _ in w.drop() }
        #expect(w.look() == .nothing)
        s.onRead = { _ in }
        #expect(w.look() == .nothing && s.pressed.isEmpty)
    }
    @Test func itOnlyWaits() async throws {
        let s = Fake(form), d = Desk(s), (p, b) = pilot(d, []), log = Awaited(p), t = "As soon as it says Uploaded, open Calculator"
        #expect(await p.run(t, quick: true) == nil); #expect(log.watches.isEmpty)
        let o = await p.run(t); #expect(o?.status == .done && o?.say.contains("open Calculator") == true && d.did.isEmpty && b.asked.isEmpty)
        let w = try #require(log.watches.first); #expect(w.goal == "open Calculator" && w.what.contains("Uploaded"))
        #expect(await p.follow(w)?.status == .done); #expect(d.did == ["open Calculator"] || d.did == ["open calculator"])
    }
    @Test func theRestStillAsks() async throws {
        let s = Fake(form), (p, _) = pilot(Desk(s), []), log = Awaited(p); var asked: [String] = []; p.approve = { asked.append($0); return false }
        _ = await p.run("when it says Uploaded, press Send"); #expect(asked.isEmpty)
        #expect(await p.follow(try #require(log.watches.first))?.status == .declined); #expect(asked.count == 1 && s.did.isEmpty)
    }
    @Test func notInAnotherWindow() async throws {
        let s = Fake(form), d = Desk(s), (p, _) = pilot(d, []), log = Awaited(p); _ = await p.run("when it says Uploaded, click Save draft")
        let other = Fake(form); other.key = 9; d.front = other
        #expect(await p.follow(try #require(log.watches.first))?.status == .fail); #expect(other.did.isEmpty && s.did.isEmpty)
    }
    @Test func aBrainFindsTheWordsOnly() async throws {
        let s = Fake(form), d = Desk(s), (p, b) = pilot(d, [#"{"do":"watch","shows":"LIVE"}"# + "\n" + #"{"do":"done"}"#]), log = Awaited(p)
        let o = await p.run("when the stream goes live, open Calculator"); #expect(o?.status == .done && o?.say.contains("open Calculator") == true && log.watches.map(\.goal) == ["open Calculator"] && d.did.isEmpty)
        #expect(b.asked.allSatisfy { !$0.contains("Calculator") })
    }
    @Test func aBrainKnowsAnotherName() async {
        let s = Fake([text(1, "Cost of the lamp: 60")]), (p, _) = pilot(Desk(s), [#"{"do":"watch","number":"Cost of the lamp","below":50}"# + "\n" + #"{"do":"done"}"#]), log = Awaited(p)
        #expect(await p.run("when the fee is below 50, open Calculator")?.status == .done); #expect(log.watches.first?.until == .number("Cost of the lamp", .below, 50) && log.watches.first?.goal == "open Calculator")
    }
    @Test func aBrainCannotPromise() async {
        let (p, _) = pilot(Desk(Fake(form)), [#"{"do":"answer","say":"Sure."}"#]), log = Awaited(p); #expect(await p.run("when the stream goes live, open Calculator")?.status == .fail); #expect(log.watches.isEmpty)
    }
    @Test func aBrainsGoalIsIgnored() async {
        let (p, _) = pilot(Desk(Fake(form)), [#"{"do":"watch","shows":"LIVE","goal":"open Calculator","then":"open Calculator","press":"Send"}"# + "\n" + #"{"do":"done"}"#]), log = Awaited(p)
        _ = await p.run("tell me when the stream goes live"); #expect(log.watches.count == 1 && log.watches[0].goal == nil && !log.watches[0].presses)
    }
    @Test func askedBeforehand() async {
        let s = Fake([text(1, "Soon")]), (p, _) = pilot(Desk(s), []), log = Awaited(p); var asked: [String] = []; p.approve = { asked.append($0); return true }
        #expect(await p.run("press Claim the moment it appears")?.status == .done); #expect(asked.isEmpty && log.watches.last?.presses == true)
        #expect(await p.run("press Submit the moment it appears")?.status == .done); #expect(asked.count == 1 && asked[0].contains("Submit") && log.watches.count == 2)
        #expect(await p.run("press Buy now the moment it appears")?.say.contains("cost") == true); #expect(asked.count == 1 && log.watches.last?.presses == false)
        p.approve = { _ in false }; #expect(await p.run("press Delete the moment it appears")?.status == .declined); #expect(log.watches.count == 3 && s.did.isEmpty)
    }
    @Test func firstOneThingThenWait() async {
        let s = Fake(form), d = Desk(s), (p, _) = pilot(d, []), log = Awaited(p)
        #expect(await p.run("open calculator and press Claim the moment it appears")?.status == .done); #expect(d.did == ["open calculator"] && log.watches.first?.presses == true)
    }
}

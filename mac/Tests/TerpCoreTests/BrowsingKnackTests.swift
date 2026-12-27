import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

private func browser(_ parts: [(Kind, String)], url: String = "https://shop.example/") -> Fake {
    let s = Fake(parts.enumerated().map { i, p in Row(id: i + 1, kind: p.0, label: p.1, frame: CGRect(x: 10, y: 40 * i, width: 100, height: 30), web: true) })
    s.app = "Safari"; s.bundle = "com.apple.Safari"; s.isBrowser = true; s.url = url
    return s
}
/// Whatever is pressed takes the notice away.
private func closing(_ s: Fake) -> Fake { s.onPress = { s, _ in s.rows.removeAll { $0.kind != .area } }; return s }
@discardableResult private func browse(_ act: String, _ s: Fake?, text: String = "", keep: @escaping (@escaping () throws -> Void) -> Void = { _ in }) throws -> String {
    try BrowsingKnack().serve(Step(["do": "browse", "act": act, "text": text]), Moment(screen: s, store: temporary(), keep: keep))
}
private func browseAct(_ t: String) -> String? { Knacks.asked(t).flatMap { $0["do"] == "browse" ? $0["act"] : nil } }
private func trouble(_ job: () throws -> Void) -> String { do { try job(); return "" } catch { return "\(error)" } }

@Suite struct BrowsingWords {
    @Test(arguments: ["no cookies", "No cookies, please.", "reject the cookies", "Reject all cookies", "decline these stupid cookies", "don't accept the cookies", "get rid of the cookie banner", "only necessary cookies", "could you close the cookie notice", "hey terp, no cookies on this site"])
    func cookies(_ t: String) { #expect(browseAct(t) == "no cookies", "\(t)") }
    @Test(arguments: ["close this popup", "Close the pop-up.", "dismiss that overlay", "get rid of this newsletter popup"]) func popups(_ t: String) { #expect(browseAct(t) == "close popup", "\(t)") }
    @Test(arguments: [("zoom in", "zoom in"), ("zoom in a little bit more", "zoom in"), ("make the page bigger", "zoom in"), ("zoom out again", "zoom out"), ("reset the zoom", "zoom reset"), ("zoom to 100 percent", "zoom reset"),
                      ("how many tabs do I have open?", "count tabs"), ("how many tabs are open", "count tabs"), ("reopen the closed tab", "reopen tab"), ("bring back the last closed tab", "reopen tab"),
                      ("open a private window", "private window"), ("open a new incognito window", "private window"), ("copy the link of this page", "copy address"), ("copy the url", "copy address"),
                      ("bookmark this", "bookmark"), ("bookmark this page please", "bookmark"), ("add this page to my favorites", "bookmark")] as [(String, String)])
    func others(_ t: String, _ act: String) { #expect(browseAct(t) == act, "\(t)") }
    @Test func aTab() {
        #expect(Knacks.asked("go to the tab with the invoice") == ["do": "browse", "act": "tab", "text": "invoice"])
        #expect(Knacks.asked("switch back to my tab about flights to Lisbon")?["text"] == "flights to lisbon")
    }
    @Test(arguments: ["cookies", "accept the cookies", "accept all cookies", "clear my cookies", "delete the cookies", "get rid of my cookies", "search for cookies", "find me a recipe for cookies", "there are no cookies left in the jar", "no cookies for the kids tonight",
                      "zoom", "open zoom", "zoom in on the chart", "join the zoom call", "make the text bigger", "close the window", "close this tab", "next tab", "new tab", "go to the youtube tab", "open the last tab", "go to the tab with the", "go to the tab with the invoice and print it",
                      "this window is private", "send a private message", "copy the link", "copy this link", "click copy link", "copy that", "bookmark this tweet", "open bookmarks", "open the address book", "write a note that the banner is too big", "close the deal", "how many tablets do I have"])
    func notThese(_ t: String) { #expect(browseAct(t) == nil, "\(t)") }
    @Test func findingOnThePageIsLeftAlone() {
        #expect(Knacks.asked("find refund policy on this page") == nil)
        #expect(reflex("find refund policy on this page") == .seek("refund policy", false))
    }
    @Test func aTabByItsNameStillWorks() {
        let s = Fake([Row(id: 1, kind: .tab, label: "YouTube"), Row(id: 2, kind: .tab, label: "Mail")]); s.isBrowser = true
        #expect(reflex("go to the youtube tab", s) == .click(s.rows[0]))
    }
}

private final class TabServices: Services {
    var did: [String] = []
    var failure: Error?
    var onAction: (Step) -> Void = { _ in }
    func serve(_ step: Step, _ screen: Screen?) throws -> String {
        did.append(step.string("act") ?? step.act)
        onAction(step)
        if let failure { throw failure }
        return ""
    }
    func facts() -> String { "" }
}

@Suite struct BrowserDestination {
    @Test(arguments: ["short", "long"])
    func anotherSafariDocumentPausesTheWatchUntilWeReturn(_ scan: String) async throws {
        let s = browser([]), service = TabServices(), (p, brain) = pilot(Desk(s), [], service)
        s.title = "Upload"; s.scrollAnchor = 100
        let w = try Watch(s, .shows("Uploaded"), goal: "switch to the next tab")
        try w.beforeArming()
        let trigger = Row(id: 1, kind: .text, label: "Uploaded", web: true)
        s.rows = [trigger]
        #expect(w.look() == .nothing) // A sighting before leaving must not count when we return.
        let other = [Row(id: 2, kind: .tab, label: "Upload", selected: false),
                     Row(id: 3, kind: .tab, label: "Upload", selected: true)]
        // Same window, URL and titles. Only the second tab's web area differs.
        s.onRead = { page in
            page.partial = true; page.scrollAnchor = scan == "short" ? 101 : nil
            page.rows = [trigger] + other
        }
        s.onReadAll = { $0.scrollAnchor = 101 }
        s.onNativeTabs = { $0.tabs }
        #expect(throws: Trouble.self) { try w.beforeArming() }
        for _ in 0..<7 { #expect(w.look() == .nothing) }
        #expect(throws: Trouble.self) { try w.requireTabSource() }
        let refused = await p.follow(w)
        #expect(refused?.status == .fail && service.did.isEmpty && brain.asked.isEmpty)

        s.onRead = { _ in }; s.onReadAll = { _ in }
        s.partial = false; s.scrollAnchor = 100
        s.rows[1].selected = true; s.rows[2].selected = false
        #expect(w.look() == .nothing)
        guard case .happened = w.look() else { Issue.record("The original document did not resume"); return }
        service.onAction = { _ in s.rows = [trigger] + other }
        let resumed = await p.follow(w)
        #expect(resumed?.status == .done && service.did == ["next tab"] && brain.asked.isEmpty)
    }

    @Test(arguments: ["together", "long only", "split", "no area", "no selected button",
                      "missing strip", "empty strip", "short conflict", "long conflict", "different selection"])
    func partialSafariPageAndStripMustIdentifyTheSameTab(_ mode: String) async throws {
        let s = browser([]), service = TabServices(), (p, brain) = pilot(Desk(s), [], service)
        s.title = "Upload"; s.scrollAnchor = 100
        let w = try Watch(s, .shows("Uploaded"), goal: "switch to the next tab")
        let pending = try Watch(s, .shows("Finished"), goal: "switch to the next tab")
        try w.beforeArming()
        let trigger = Row(id: 1, kind: .text, label: "Uploaded", web: true)
        let first = Row(id: 2, kind: .tab, label: "Upload", selected: true)
        let second = Row(id: 3, kind: .tab, label: "Upload", selected: false)
        let third = Row(id: 4, kind: .tab, label: "Other", selected: false)
        let strip = [first, second, third]
        var moved = strip
        moved[0].selected = false; moved[1].selected = true
        s.onRead = { page in
            if !service.did.isEmpty { page.partial = false; page.rows = moved; return }
            page.partial = true
            page.scrollAnchor = ["together", "split"].contains(mode) ? 100 : nil
            page.rows = [trigger, second]
            if mode == "together" { page.rows = [trigger, first, second] }
            if mode == "short conflict" { page.rows = [trigger, third, second] }
            if mode == "empty strip" { page.rows = [trigger] }
        }
        s.onReadAll = { page in
            // The longer scan still misses part of the strip. Do not combine
            // a web area from the first read with a button from the second.
            page.partial = true
            page.scrollAnchor = ["split", "no area"].contains(mode) ? nil : 100
            page.rows = [trigger, first, second]
            if mode == "no selected button" { page.rows = [trigger, second] }
            if mode == "empty strip" { page.rows = [trigger] }
            if mode == "long conflict" { page.rows[2].id = 99 }
            if mode == "different selection" { page.rows = [trigger] + moved }
        }
        s.onNativeTabs = { _ in
            if mode == "missing strip" { return nil }
            if mode == "empty strip" { return [] }
            return service.did.isEmpty ? strip : moved
        }
        let allowed = mode == "together" || mode == "long only"
        // The page can grow before the reservation finishes, or while a
        // different watch on the same document is already polling.
        if allowed {
            try pending.beforeArming()
            try pending.requireTabSource(expectedHidden: false)
        } else { #expect(throws: Trouble.self) { try pending.beforeArming() } }
        #expect(w.look() == .nothing)
        let news = w.look()
        if allowed {
            guard case .happened = news else { Issue.record("A verified partial page did not trigger"); return }
        } else {
            #expect(news == .nothing)
            #expect(throws: Trouble.self) { try w.requireTabSource() }
        }
        let result = await p.follow(w)
        #expect(result?.status == (allowed ? .done : .fail))
        #expect(service.did == (allowed ? ["next tab"] : []) && s.did.isEmpty && brain.asked.isEmpty)
    }

    @Test(arguments: ["confirmed", "partial text only", "late strip", "lost receipt", "stop"])
    func hiddenSafariRechecksTheWholePageBeforeActing(_ mode: String) async throws {
        let s = browser([]), service = TabServices(), (p, brain) = pilot(Desk(s), [], service)
        s.title = "Upload"; s.scrollAnchor = 100
        var uploaded = false, queued = false, complete = 0, clock = ContinuousClock.now
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        s.onRead = { page in
            if !service.did.isEmpty, mode != "lost receipt" {
                page.partial = false
                page.rows = [Row(id: 2, kind: .tab, label: "Upload", selected: false),
                             Row(id: 3, kind: .tab, label: "New Tab", selected: true)]
            } else {
                page.partial = true; page.scrollAnchor = nil
                page.rows = [Row(id: 1, kind: .text, label: uploaded ? "Uploaded" : "Uploading", web: true)]
            }
        }
        // After dispatch starts, one watch read and two preflight scans
        // agree. The last check before sending sees a new background tab.
        let revealed = [Row(id: 2, kind: .tab, label: "Upload", selected: true),
                        Row(id: 3, kind: .tab, label: "Upload", selected: false)]
        s.onNativeTabs = { _ in mode == "late strip" && complete == 7 ? revealed : [] }
        s.onReadAll = { page in
            complete += 1
            page.partial = false; page.scrollAnchor = 100
            if mode == "late strip", complete == 8 { page.rows += revealed }
            if mode == "partial text only" { page.rows = [] }
            if queued && mode == "stop" { p.halt() }
        }
        let w = try Watch(s, .shows("Uploaded"), goal: "open a new tab")
        try w.beforeArming()
        #expect(complete == 2)
        uploaded = true
        #expect(w.look() == .nothing)
        let news = w.look()
        #expect(complete == 4 && service.did.isEmpty)
        if mode == "partial text only" { #expect(news == .nothing); return }
        guard case .happened = news else { Issue.record("The complete Safari page did not trigger"); return }
        queued = true
        let result = await p.follow(w)
        #expect(brain.asked.isEmpty && s.did.isEmpty)
        if mode == "late strip" { #expect(complete == 8 && result?.status == .fail && service.did.isEmpty) }
        else if mode == "stop" { #expect(result?.status == .stopped && service.did.isEmpty) }
        else {
            #expect(service.did == ["new tab"])
            #expect(result?.status == (mode == "confirmed" ? .done : .unproven))
        }
    }

    @Test(arguments: ["partial", "missing", "error", "no identity", "new document", "new URL",
                      "short conflict", "native conflict", "selection changed"])
    func incompleteSafariReadsCannotProveTheHiddenTab(_ mode: String) async throws {
        let s = browser([]), service = TabServices(), (p, brain) = pilot(Desk(s), [], service)
        s.title = "Upload"; s.scrollAnchor = 100
        let w = try Watch(s, .shows("Uploaded"), goal: "open a new tab")
        let tabs = [Row(id: 2, kind: .tab, label: "Upload", selected: true),
                    Row(id: 3, kind: .tab, label: "Upload", selected: false)]
        s.onRead = { page in
            page.partial = true
            page.rows = [Row(id: 1, kind: .text, label: "Uploaded", web: true)]
            if mode == "short conflict" { page.rows += tabs }
        }
        s.onNativeTabs = { _ in
            if mode == "missing" { return nil }
            if mode == "error" { throw Trouble("unreadable strip") }
            return ["native conflict", "selection changed"].contains(mode) ? tabs : []
        }
        s.onReadAll = { page in
            page.partial = mode == "partial"
            if mode == "new URL" { page.url = "https://shop.example/elsewhere" }
            if mode == "no identity" { page.scrollAnchor = nil }
            if mode == "new document" { page.scrollAnchor = 101 }
            if mode == "selection changed" {
                page.rows += tabs; page.rows[1].selected = false; page.rows[2].selected = true
            }
        }
        #expect(throws: Trouble.self) { try w.beforeArming() }
        #expect(w.look() == .nothing && w.look() == .nothing)
        let result = await p.follow(w)
        #expect(result?.status == .fail && service.did.isEmpty && s.did.isEmpty && brain.asked.isEmpty)
    }

    @Test func identicalWatchesOnlyReplaceTheSameTab() throws {
        let s = browser([])
        s.rows = [Row(id: 1, kind: .tab, label: "Upload", selected: true),
                  Row(id: 2, kind: .tab, label: "Upload", selected: false)]
        func watch(_ page: Fake) throws -> Watch {
            try Watch(page, .shows("Uploaded"), goal: "switch to the next tab")
        }
        let first = try watch(s), duplicate = try watch(s)
        #expect(first.same(as: duplicate))
        s.rows[0].selected = false; s.rows[1].selected = true
        let second = try watch(s)
        #expect(!first.same(as: second) && !second.same(as: first))
        // A fresh reader can assign the very same numbers to different controls.
        let otherReader = browser([])
        otherReader.rows = s.rows
        let unrelated = try watch(otherReader)
        #expect(!second.same(as: unrelated))
        #expect(throws: Trouble.self) { try first.requireTabSource() }
        try second.requireTabSource()
        #expect(throws: Trouble.self) { try watch(browser([])) } // No tab or document identity.
    }

    @Test(arguments: ["background", "queued", "changed document", "unknown", "stale", "strip only", "changed selection"])
    func safariRevealsTheOriginalTabOnlyWithLiveDocumentProof(_ mode: String) async throws {
        let s = browser([(.text, "Uploading")]), service = TabServices(), (p, brain) = pilot(Desk(s), [], service)
        s.title = "Upload"; s.scrollAnchor = 100
        let w = try Watch(s, .shows("Uploaded"), goal: "switch to the next tab")
        try w.beforeArming()
        s.rows.append(Row(id: 2, kind: .text, label: "Uploaded", web: true))
        let queued = mode == "queued" || mode == "stale"
        if queued {
            #expect(w.look() == .nothing)
            guard case .happened = w.look() else { Issue.record("The single tab did not trigger"); return }
        }
        s.rows.append(Row(id: 3, kind: .tab, label: "Upload", selected: true))
        s.rows.append(Row(id: 4, kind: .tab, label: "Upload", selected: false))
        s.onNativeTabs = { $0.tabs }
        if mode == "changed document" { s.scrollAnchor = 101 }
        if mode == "unknown" { s.scrollAnchor = nil }
        if mode == "stale" { s.onRead = { $0.scrollAnchor = 101 } }
        if mode == "strip only" {
            let detached = s.tabs
            s.rows.removeLast(2); s.partial = true
            s.onNativeTabs = { _ in detached }
        }
        if !queued {
            #expect(w.look() == .nothing)
            if mode == "changed selection" { s.rows[2].selected = false; s.rows[3].selected = true }
            let news = w.look()
            if mode == "background" {
                guard case .happened = news else { Issue.record("A background tab stalled the original watch"); return }
            } else { #expect(news == .nothing) }
        }
        service.onAction = { _ in
            guard s.rows.count == 4 else { return }
            s.rows[2].selected = false; s.rows[3].selected = true
        }
        let result = await p.follow(w)
        let allowed = mode == "background" || mode == "queued"
        #expect(service.did == (allowed ? ["next tab"] : []) && brain.asked.isEmpty && s.did.isEmpty)
        #expect(result?.status == (allowed ? .done : .fail))
    }

    @Test(arguments: ["edge", "safari", "chrome", "history", "missing", "other bundle", "unchanged", "unselected", "stop"])
    func watchedNewTabMustBeTheBrowsersOwnCommand(_ mode: String) async throws {
        let s = browser([]), service = TabServices(), (p, brain) = pilot(Desk(s), [], service)
        if mode != "safari" { s.app = "Microsoft Edge"; s.bundle = "com.microsoft.edgemac" }
        if mode == "other bundle" { s.bundle = "test.lookalike" }
        if mode == "chrome" { s.app = "Google Chrome"; s.bundle = "com.google.Chrome" }
        s.menus = [["File", "New Tab"]]
        if mode != "missing" { s.commands["cmd+t"] = mode == "history" ? "History/New Tab" : "File/New Tab" }
        s.rows = [Row(id: 1, kind: .tab, label: "Original", selected: true)]
        let w = try Watch(s, .shows("Uploaded"), goal: "open a new tab")
        var clock = ContinuousClock.now
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        s.onRead = { page in
            guard page.rows.count == 1, !service.did.isEmpty || !page.chromePaths.isEmpty else { return }
            if mode == "unchanged" { return }
            page.rows[0].selected = mode == "unselected"
            page.rows.append(Row(id: 2, kind: .tab, label: "New Tab", selected: mode != "unselected"))
        }
        if mode == "stop" { s.onNativeTabs = { page in p.halt(); return page.tabs } }
        let result = await p.follow(w)
        let sent = ["edge", "safari", "unchanged", "unselected"].contains(mode)
        #expect(service.did == (sent ? ["new tab"] : []))
        #expect(s.did == (mode == "chrome" ? ["Chrome New Tab"] : []) && brain.asked.isEmpty)
        if ["edge", "safari", "chrome"].contains(mode) { #expect(result?.status == .done) }
        else {
            #expect(result?.steps.isEmpty == true)
            if sent { #expect(result?.status == .unproven) }
            else if mode == "stop" { #expect(result?.status == .stopped) }
            else { #expect(result?.status == .fail) }
        }
    }

    @Test(arguments: ["cached", "same URL", "same site", "before click", "while waiting", "during reservation"])
    func theWatchedTabComesFromTheFreshArmingRead(_ mode: String) async throws {
        let s = browser([]), service = TabServices(), (p, brain) = pilot(Desk(s), [], service)
        s.rows = [Row(id: 1, kind: .tab, label: "A", selected: true),
                  Row(id: 2, kind: .tab, label: "B", selected: false)]
        var live = 1
        s.onRead = { page in
            page.rows[0].selected = live == 0
            page.rows[1].selected = live == 1
        }
        let goal = mode == "before click" ? "click Done and switch to the next tab" : "switch to the next tab"
        let w = try Watch(s, .shows("Uploaded"), goal: goal)
        if mode == "during reservation" {
            live = 0
            #expect(throws: Trouble.self) { try w.beforeArming() }
            return
        }
        try w.beforeArming()
        if mode == "while waiting" {
            live = 0
            s.rows.append(Row(id: 3, kind: .text, label: "Uploaded", web: true))
            #expect(w.look() == .nothing && w.look() == .nothing)
            return
        }
        if mode == "same URL" { live = 0 }
        if mode == "before click" {
            live = 0
            s.rows.append(Row(id: 3, kind: .button, label: "Done", web: true))
        }
        if mode == "same site" { s.url = "https://shop.example/another" }
        s.rows[0].selected = true; s.rows[1].selected = false // Old cache, independent of the live tab.
        service.onAction = { _ in live = 0 }
        let result = await p.follow(w)
        #expect(service.did == (mode == "cached" ? ["next tab"] : []) && brain.asked.isEmpty && s.did.isEmpty)
        #expect(result?.status == (mode == "cached" ? .done : .fail))
    }

    @Test(arguments: ["open", "click", "type", "extra", "unconfirmed", "stop", "ambiguous"])
    func onlyAnIndependentOpenCanFollowAWatchedTabChange(_ mode: String) async throws {
        let s = browser([]), desk = Desk(s), service = TabServices(), (p, brain) = pilot(desk, [], service)
        s.rows = [Row(id: 1, kind: .tab, label: "A", selected: true),
                  Row(id: 2, kind: .tab, label: "B", selected: false)]
        let notes = Fake([])
        notes.key = 3; desk.apps.insert("notes")
        if mode != "ambiguous" { desk.exactApps["notes"] = ("test.notes", 1) }
        desk.onOpen = { [weak desk] _ in desk?.front = notes; return notes }
        var clock = ContinuousClock.now
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        service.onAction = { _ in
            guard mode != "unconfirmed" else { return }
            s.rows[0].selected = false; s.rows[1].selected = true
            s.rows.append(Row(id: 4, kind: .button, label: "Done", web: true))
            if !["click", "type"].contains(mode) { s.url = "https://destination.example/" }
            if mode == "stop" { p.halt() }
        }
        let next = switch mode {
        case "click": "click Done"
        case "type": "type hello"
        case "extra": "open Notes and click Done"
        default: "open Notes"
        }
        let queued = Locked<Watch?>(wrappedValue: nil)
        p.emit = { if case .watch(let w) = $0 { queued.wrappedValue = w } }
        let armed = await p.run("When it says Uploaded, switch to the next tab and " + next)
        #expect(armed?.status == .done && service.did.isEmpty && desk.did.isEmpty)
        let w = try #require(queued.wrappedValue)
        s.rows.append(Row(id: 3, kind: .text, label: "Uploaded", web: true))
        #expect(w.look() == .nothing)
        guard case .happened = w.look() else { Issue.record("The upload did not trigger the watch"); return }
        let result = await p.follow(w)
        #expect(service.did == ["next tab"] && brain.asked.isEmpty && s.did.isEmpty && notes.did.isEmpty)
        #expect(desk.did == (mode == "open" ? ["open notes"] : []))
        if mode == "open" { #expect(result?.status == .done && result?.steps.count == 2) }
        else if mode == "unconfirmed" { #expect(result?.status == .unproven) }
        else if mode == "stop" { #expect(result?.status == .stopped) }
        else { #expect(result?.status == .fail) }
    }

    @Test func relativeTabsBelongToTheWatchedWindow() {
        for goal in ["next tab", "go one more tab to the left", "go to the last tab", "next tab in Safari",
                     "switch to the next tab and open Notes", "open a new tab"] {
            #expect(Reflexes.needsWindow(goal), "\(goal)")
        }
        for goal in ["open Notes", "open a new Chrome tab", "open a new tab in Safari",
                     "open Notes and switch to the next tab"] {
            #expect(!Reflexes.needsWindow(goal), "\(goal)")
        }
    }

    @Test(arguments: ["same", "queued", "window", "site", "page", "selection", "late", "stopped", "unconfirmed"])
    func delayedTabSwitchRequiresTheOriginalSource(_ mode: String) async throws {
        let safari = browser([]), other = browser([]), desk = Desk(safari), service = TabServices()
        safari.rows = [Row(id: 1, kind: .tab, label: "First", selected: true),
                       Row(id: 2, kind: .tab, label: "Second", selected: false),
                       Row(id: 3, kind: .tab, label: "Third", selected: false)]
        other.key = 2; other.rows = safari.rows
        let (p, brain) = pilot(desk, [], service)
        let w = try Watch(safari, .shows("Uploaded"), goal: mode == "queued" ? "Switch to the next tab" : "Go one tab to the right")
        #expect(w.needsWindow)
        if mode == "queued" { desk.front = other }
        var clock = ContinuousClock.now, reads = 0
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        safari.partial = true
        safari.onNativeTabs = { page in
            let strip = page.tabs
            reads += 1
            if reads == 1 {
                switch mode {
                case "window": desk.front = other
                case "site": page.url = "https://another.invalid/"
                case "page": page.url = "https://shop.example/another"
                case "selection": page.rows[0].selected = false; page.rows[2].selected = true
                case "stopped": p.halt()
                default: break
                }
            } else if reads == 2, mode == "late" {
                // The original strip still looks right but a fresh foreground read disagrees.
                desk.front = browser([], url: "https://another.invalid/")
            }
            return strip
        }
        service.onAction = { _ in
            guard mode != "unconfirmed" else { return }
            safari.rows[0].selected = false; safari.rows[1].selected = true
            safari.url = "https://destination.example/" // A verified switch can take us to a different site.
        }
        let result = await p.follow(w)
        #expect(brain.asked.isEmpty && safari.did.isEmpty && other.did.isEmpty)
        #expect(service.did == (["same", "unconfirmed"].contains(mode) ? ["next tab"] : []))
        if mode == "same" { #expect(result?.status == .done && result?.steps.count == 1) }
        else {
            #expect(result?.steps.isEmpty == true)
            if mode == "unconfirmed" { #expect(result?.status == .unproven) }
            else if mode == "stopped" { #expect(result?.status == .stopped) }
            else { #expect(result?.status == .fail) }
        }
    }

    @Test(arguments: ["Go one tab to the right", "Go one more tab to the left", "Switch to the next tab", "Go to the previous tab"])
    func directionalShortcutsWaitForTheBrowserName(_ prefix: String) async {
        let chrome = browser([]), safari = browser([]), service = TabServices()
        chrome.bundle = "com.google.Chrome"; chrome.app = "Google Chrome"
        safari.key = 2
        for page in [chrome, safari] {
            page.rows = [Row(id: 1, kind: .tab, label: "First", selected: true),
                         Row(id: 2, kind: .tab, label: "Second", selected: false)]
        }
        let desk = Desk(chrome), (p, brain) = pilot(desk, [], service)
        #expect(!Reflexes.shaped(prefix))
        #expect(await p.run(prefix, quick: true) == nil)
        #expect(await p.run("next tab", quick: true) == nil)
        #expect(service.did.isEmpty && brain.asked.isEmpty && chrome.did.isEmpty)
        desk.front = safari
        service.onAction = { _ in safari.rows[0].selected = false; safari.rows[1].selected = true }
        let result = await p.run(prefix + " in Safari")
        let left = prefix.contains("left") || prefix.contains("previous")
        #expect(result?.status == .done && service.did == [left ? "previous tab" : "next tab"])
        #expect(brain.asked.isEmpty && chrome.did.isEmpty)
    }

    @Test(arguments: ["before", "after", "both", "missing", "truncated", "conflict", "web", "wrong window",
                      "stopped", "lost after", "stale selection", "unsupported command"])
    func partialPagesNeedAnIndependentCompleteStrip(_ mode: String) async {
        let safari = browser([]), desk = Desk(safari), service = TabServices()
        safari.rows = [Row(id: 1, kind: .tab, label: "First", selected: true),
                       Row(id: 2, kind: .tab, label: "Second", selected: false),
                       Row(id: 3, kind: .tab, label: "Third", selected: false),
                       Row(id: 4, kind: .text, label: "Long document", web: true)]
        safari.partial = mode != "after"
        if mode == "unsupported command" { safari.commands["ctrl+tab"] = "Verlauf/Nächsten Tab anzeigen" }
        let (p, brain) = pilot(desk, [], service)
        var clock = ContinuousClock.now, reads = 0
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        safari.onNativeTabs = { page in
            reads += 1
            var strip = page.tabs
            switch mode {
            case "missing": return nil
            case "truncated": strip.removeLast()
            case "conflict": strip.swapAt(1, 2)
            case "web": strip[1].web = true
            case "wrong window": desk.front = Fake(form)
            case "stopped": p.halt()
            case "lost after" where !service.did.isEmpty: return nil
            default: break
            }
            return strip
        }
        service.onAction = { _ in
            safari.partial = mode != "before"
            if mode != "stale selection" { safari.rows[0].selected = false; safari.rows[1].selected = true }
        }
        let result = await p.run("Go one tab to the right in Safari")
        let success = ["before", "after", "both"].contains(mode)
        let sent = success || mode == "lost after" || mode == "stale selection"
        #expect(service.did == (sent ? ["next tab"] : []) && brain.asked.isEmpty)
        if success {
            #expect(result?.status == .done && reads == (mode == "both" ? 2 : 1))
        } else if sent { #expect(result?.status == .unproven) }
        else if mode == "stopped" { #expect(result?.status == .stopped) }
        else { #expect(result?.status != .done) }
    }

    @Test(arguments: [
        #"{"do":"pc","act":"close tab"}"#,
        #"{"do":"key","keys":"cmd+w"}"#,
        #"{"do":"menu","path":["Shell","Close Tab"]}"#,
        #"{"do":"click","id":1}"#
    ])
    func plannedCloseCannotLandInAnotherApp(_ step: String) async {
        for s in [Fake([Row(id: 1, kind: .button, label: "Close Tab")]), browser([(.tab, "Other")])] {
            if !s.isBrowser { s.app = "Terminal"; s.bundle = "com.apple.Terminal"; s.commands["cmd+w"] = "Shell/Close Tab" }
            let desk = Desk(s), service = TabServices()
            let (p, b) = pilot(desk, [step], service)
            p.approve = { _ in true }
            let answer = await p.run("Please close this tab in Chrome.")
            #expect(b.asked.count == 1)
            #expect(answer?.status == .ask)
            #expect(service.did.isEmpty && desk.did.isEmpty && s.did.isEmpty)
        }
    }

    @Test func noRestrictionOnTheRightBrowserOrAnUnqualifiedTab() async {
        let s = browser([(.tab, "Current"), (.tab, "Second")])
        let service = TabServices()
        let (p, b) = pilot(Desk(s), [], service)
        let first = await p.run("Close this tab in Safari")
        let second = await p.run("Close the tab")
        #expect(first?.status == .done && second?.status == .done)
        #expect(service.did == ["close tab", "close tab"] && b.asked.isEmpty)
        #expect(Reflexes.browserScope("Type close this tab in Chrome") == nil)
    }

    @Test(arguments: ["selected", "other", "page", "duplicate", "private", "background"])
    func namedReloadNeedsTheSelectedNativeTab(_ state: String) async {
        let s = browser([(.tab, "Mail"), (.tab, "Second")])
        s.rows[0].web = state == "page"
        s.rows[1].web = false
        s.rows[0].selected = state != "other"
        s.rows[1].selected = state == "other"
        if state == "duplicate" { s.rows[1].label = "Mail" }
        if state == "private" { s.rows[0].label = "private tab" }
        let desk = Desk(s), service = TabServices()
        if state == "background" { desk.front = Fake(form) }
        let (p, brain) = pilot(desk, [#"{"do":"pc","act":"reload"}"# + "\n" + #"{"do":"done"}"#], service)
        let result = await p.run("Reload in the Mail tab")
        #expect(brain.asked.count == 1)
        #expect(result?.status == (state == "selected" ? .done : .ask))
        #expect(service.did == (state == "selected" ? ["reload"] : []))
        #expect(desk.did.isEmpty && s.did.isEmpty)
    }

    @Test func closingTheRequestedWindowDoesNotRequireItToStayInFront() async {
        let s = browser([(.tab, "Mail")]), desk = Desk(s), service = TabServices()
        service.onAction = { _ in desk.front = Fake(form) }
        let (p, brain) = pilot(desk, [#"{"do":"pc","act":"close"}"# + "\n" + #"{"do":"done"}"#], service)
        p.approve = { _ in true }
        let result = await p.run("Close the current window in Safari")
        #expect(result?.status == .done && brain.asked.count == 1)
        #expect(service.did == ["close"] && desk.front?.app == "Notes")
    }

    @Test(arguments: ["open", "window", "early", "out of order", "wrong", "ambiguous", "unrelated", "no switch", "no action", "red save", "red invoice"])
    func twoBrowsersRequireAnOrderedSwitch(_ mode: String) async {
        let red = mode.hasPrefix("red ")
        let safari = red ? browser([(.button, "Invoice"), (.button, "Save")]) : browser([(.button, "Settings"), (.button, "Other")])
        let chrome = browser([(.button, "Start"), (.button, "Back")])
        chrome.key = 2
        chrome.app = "Google Chrome"
        chrome.bundle = mode == "wrong" ? "com.apple.Terminal" : "com.google.Chrome"
        let desk = Desk(safari), service = TabServices()
        desk.possible = [safari, chrome]
        if mode == "ambiguous" {
            let extra = browser([])
            extra.key = 3; extra.bundle = chrome.bundle
            desk.possible.append(extra)
        }
        let id = mode == "unrelated" || mode == "red save" ? 2 : 1
        let click = #"{"do":"click","id":\#(id)}"#
        let bring = mode == "window" ? #"{"do":"window","window":2}"# : #"{"do":"open","app":"Chrome","say":"Ready"}"#
        let reload = #"{"do":"pc","act":"reload"}"#
        let first = mode == "out of order" ? reload : mode == "early" ? bring : click + "\n" + (mode == "no switch" ? reload : bring)
        let done = #"{"do":"done","expect":"Refreshed"}"#
        let second = mode == "no action" ? done : reload + "\n" + done
        service.onAction = { _ in chrome.rows[0].label = "Refreshed" }
        let (p, _) = pilot(desk, [first, second, #"{"do":"ask","say":"Which window?"}"#], service)
        p.approve = { _ in true }
        let target = red ? "red Save" : "settings"
        let result = await p.run("Click the \(target) button below the invoice in Safari, then reload in Chrome")
        let yes = mode == "open" || mode == "window" || mode == "red save"
        #expect(safari.pressed == (["early", "out of order"].contains(mode) ? [] : [id]))
        #expect(service.did == (yes ? ["reload"] : []))
        #expect(desk.did == (yes || mode == "no action" ? ["window 2"] : []))
        #expect(chrome.did.isEmpty)
        if yes { #expect(result?.status == .done) }
        else { #expect(result?.status != .done) }
    }

    @Test(arguments: [1, 2])
    func theInvoiceLocatesSettingsButIsNotTheRequestedButton(_ id: Int) async {
        let s = browser([(.button, "Invoice"), (.button, "Settings")]), service = TabServices()
        let desk = Desk(s)
        let click = #"{"do":"click","id":\#(id)}"#
        let dismiss = #"{"do":"browse","act":"close popup"}"#
        let done = #"{"do":"done","expect":"Popup dismissed"}"#
        service.onAction = { _ in
            #expect(s.pressed == [2])
            s.rows.append(Row(id: 3, kind: .text, label: "Popup dismissed"))
        }
        let (p, brain) = pilot(desk, [[click, dismiss, done].joined(separator: "\n"), #"{"do":"ask","say":"Which button?"}"#], service)
        p.approve = { _ in true }
        let result = await p.run("Click the Settings button below the invoice in Safari, then close the popup in Safari")
        #expect(!brain.asked.isEmpty && desk.did.isEmpty)
        #expect(service.did == (id == 2 ? ["close popup"] : []))
        if id == 2 { #expect(s.pressed == [2] && result?.status == .done) }
        else { #expect(result?.status != .done) }
    }

    // Desk.open normally returns the same screen. A handoff needs a real
    // change of front window, including when the planner later says done.
    private final class Handoff: Desktop {
        let desk: Desk, notes = Fake([Row(id: 10, kind: .text, label: "All Notes"), Row(id: 11, kind: .area, label: "Draft")])
        init(_ safari: Fake) {
            desk = Desk(safari); desk.apps.insert("notes"); desk.possible = [safari]
            notes.key = 2; notes.bundle = "com.apple.Notes"
        }
        func current() -> Screen? { desk.current() }
        func windows() -> [WindowInfo] { desk.windows() }
        func view(_ n: Int) throws -> Screen { try desk.view(n) }
        func peek(_ n: Int) throws -> Screen { try desk.peek(n) }
        func open(_ app: String) throws -> Screen {
            let name = app.lowercased()
            desk.did.append("open " + name)
            guard name == "notes" else { throw Trouble("unexpected app") }
            desk.front = notes; desk.possible.append(notes)
            return notes
        }
        func go(_ url: String, from: Screen?) throws -> Screen { try desk.go(url, from: from) }
        func has(_ app: String) -> Bool { desk.has(app) }
        func named(_ name: String) -> (name: String, bundle: String)? {
            name == "notes" ? ("Notes", "com.apple.Notes") : nil
        }
        func isRunning(_ app: String) -> Bool { desk.isRunning(app) }
        func quit(_ app: String) throws { try desk.quit(app) }
    }

    private func buttonPlan(_ desktop: Handoff, _ lines: [String], _ services: TabServices? = nil, revealing label: String? = "Save") -> (Pilot, Script) {
        let brain = Script(lines), safari = desktop.desk.s!
        let p = Pilot(desktop: desktop, services: services, planner: { brain }, thinker: { _ in brain })
        // Reveal the target after the shortcut lookup, in the planner's first view.
        p.emit = { if case .thinking = $0, let label, safari.row(3) == nil { safari.rows.append(Row(id: 3, kind: .button, label: label, web: true)) } }
        p.approve = { _ in true }
        return (p, brain)
    }

    @Test(arguments: ["after save", "early", "other app", "confirm", "skip confirm"])
    func onlyTheNamedAppMayFollowSave(_ mode: String) async {
        let needsConfirm = mode.hasSuffix("confirm")
        let safari = browser([(.text, "Invoice"), (.button, needsConfirm ? "Confirm" : "Preview")]), desktop = Handoff(safari)
        let save = #"{"do":"click","id":3}"#
        let open = mode == "other app" ? #"{"do":"open","app":"Music"}"# : #"{"do":"open","app":"Notes"}"#
        let done = #"{"do":"done","expect":["All Notes",{"changed":0}]}"#
        var first = mode == "early" ? [] : [save]
        if mode == "confirm" { first.append(#"{"do":"click","id":2}"#) }
        first.append(open)
        let (p, brain) = buttonPlan(desktop, [first.joined(separator: "\n"), done, #"{"do":"ask","say":"Which app?"}"#])
        let result = await p.run(needsConfirm ? "Click Save in Safari, then click Confirm, then open Notes" : "Click Save in Safari then open Notes")
        let presses = mode == "early" ? [] : mode == "confirm" ? [3, 2] : [3]
        #expect(!brain.asked.isEmpty && safari.pressed == presses)
        if mode == "after save" || mode == "confirm" {
            #expect(result?.status == .done && brain.asked.count == 2)
            #expect(desktop.desk.did == ["open notes"] && desktop.current()?.key == desktop.notes.key)
        } else {
            #expect(result?.status != .done && desktop.desk.did.isEmpty && desktop.current()?.key == safari.key)
        }
    }

    @Test(arguments: [
        ("switch to the next tab", "next tab", true), ("switch to the next tab", "previous tab", false),
        ("switch to the previous tab", "previous tab", true), ("switch to the previous tab", "next tab", false),
        ("go to the last tab", "previous tab", true), ("go to the last tab", "next tab", false)
    ])
    func onlyTheRequestedTabDirectionReleasesNotes(_ request: String, _ action: String, _ correct: Bool) async {
        let safari = browser([(.tab, "First"), (.tab, "Second")]), desktop = Handoff(safari), service = TabServices()
        safari.rows[0].web = false; safari.rows[1].web = false
        safari.rows[0].selected = true; safari.rows[1].selected = false
        service.onAction = { _ in
            #expect(safari.pressed == [3] && desktop.current()?.key == safari.key)
            // Either direction lands on Second. The action must still be the one requested.
            safari.rows[0].selected = false; safari.rows[1].selected = true
        }
        let first = [#"{"do":"click","id":3}"#, #"{"do":"pc","act":"\#(action)"}"#, #"{"do":"open","app":"Notes"}"#]
        let done = #"{"do":"done","expect":["All Notes",{"changed":0}]}"#
        let (p, _) = buttonPlan(desktop, [first.joined(separator: "\n"), done], service)
        let result = await p.run("Click Save in Safari, then \(request), then open Notes")
        #expect(safari.pressed == [3])
        #expect(service.did == (correct ? [action] : []))
        #expect(desktop.desk.did == (correct ? ["open notes"] : []))
        #expect((result?.status == .done) == correct)
    }

    @Test func aShortcutWithoutATabChangeDoesNotReleaseTheNextApp() async {
        let safari = browser([(.tab, "First"), (.tab, "Second")]), desktop = Handoff(safari), service = TabServices()
        safari.rows[0].web = false; safari.rows[1].web = false
        safari.rows[0].selected = true; safari.rows[1].selected = false
        let first = [#"{"do":"click","id":3}"#, #"{"do":"pc","act":"next tab"}"#, #"{"do":"open","app":"Notes"}"#]
        let (p, _) = buttonPlan(desktop, [first.joined(separator: "\n")], service)
        var clock = ContinuousClock.now
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        let result = await p.run("Click Save in Safari, then switch to the next tab, then open Notes")
        #expect(service.did == ["next tab"] && desktop.desk.did.isEmpty)
        #expect(result?.status == .unproven)
    }

    @Test func aNewSafariTabCanPrecedeTheAppHandoff() async {
        let safari = browser([(.tab, "First"), (.text, "Editing")]), desktop = Handoff(safari), service = TabServices()
        safari.rows[0].web = false; safari.rows[0].selected = true
        service.onAction = { _ in
            #expect(safari.pressed == [3] && desktop.current()?.key == safari.key)
            safari.rows[0].selected = false
            safari.rows.append(Row(id: 4, kind: .tab, label: "Start Page", selected: true))
        }
        let first = [#"{"do":"click","id":3}"#, #"{"do":"pc","act":"new tab"}"#, #"{"do":"open","app":"Notes"}"#]
        let done = #"{"do":"done","expect":["All Notes",{"changed":0}]}"#
        let (p, _) = buttonPlan(desktop, [first.joined(separator: "\n"), done], service)
        let result = await p.run("Click Save in Safari, then open a new tab, then open Notes")
        #expect(service.did == ["new tab"] && desktop.desk.did == ["open notes"])
        #expect(result?.status == .done)
    }

    @Test(arguments: ["opened", "German", "unchanged", "old selected", "other title", "ambiguous", "page only",
                      "partial", "other window", "no title", "remapped", "history", "failed command"])
    func aHiddenSafariTabNeedsTheOriginalPageAndANewSelection(_ mode: String) async {
        let safari = browser([(.text, "Editing")]), desktop = Handoff(safari), service = TabServices()
        safari.title = mode == "no title" ? "" : "Invoice"
        safari.commands["cmd+t"] = mode == "remapped" ? "File/Close Window" : "File/New Tab"
        if mode == "German" || mode == "history" {
            safari.menus = [["Ablage", "Neuer Tab"], ["Verlauf", "Neuer Tab"]]
            safari.commands["cmd+t"] = mode == "German" ? "Ablage/Neuer Tab" : "Verlauf/Neuer Tab"
        }
        service.onAction = { _ in
            #expect(safari.pressed == [3] && desktop.current()?.key == safari.key)
            if mode == "unchanged" { return }
            if mode == "other window" { desktop.desk.front = desktop.notes }
            safari.partial = mode == "partial"
            safari.title = "Start Page"
            let old = mode == "other title" ? "Mail" : "Invoice"
            safari.rows += [Row(id: 4, kind: .tab, label: old, selected: mode == "old selected", web: mode == "page only"),
                            Row(id: 5, kind: .tab, label: mode == "ambiguous" ? old : "Start Page", selected: mode != "old selected", web: mode == "page only")]
        }
        if mode == "failed command" { service.failure = Trouble("the key may already have been sent") }
        let tab = #"{"do":"pc","act":"new tab"}"#
        let first = [#"{"do":"click","id":3}"#, tab, #"{"do":"open","app":"Notes"}"#]
        let done = #"{"do":"done","expect":["All Notes",{"changed":0}]}"#
        let opened = mode == "opened" || mode == "German"
        let (p, _) = buttonPlan(desktop, [first.joined(separator: "\n"), opened ? done : tab], service)
        var clock = ContinuousClock.now
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        let result = await p.run("Click Save in Safari, then open a new tab, then open Notes")
        let blocked = ["no title", "remapped", "history"].contains(mode)
        #expect(safari.pressed == [3] && service.did == (blocked ? [] : ["new tab"]))
        #expect(desktop.desk.did == (opened ? ["open notes"] : []))
        if blocked { #expect(result?.status != .done) }
        else { #expect(result?.status == (opened ? .done : .unproven)) }
    }

    @Test func localizedTabCommandsRequireTheRightMenuAndShortcut() {
        let safari = browser([])
        for path in AXScreen.newTabMenus {
            safari.commands = ["cmd+t": path.joined(separator: "/")]
            let key = Step(["do": "key", "keys": "cmd+t"])
            #expect(Reflexes.BrowserScope.tabAction(key, safari) == "new tab")
            #expect(Reflexes.BrowserScope.tabCommand(["History", path[1]], in: safari.bundle) == nil)
        }
        for label in ["Nächsten Tab anzeigen", "Nächsten Tab einblenden", "Vorherigen Tab anzeigen", "Vorherigen Tab einblenden"] {
            let next = label.hasPrefix("Nächsten"), path = ["Fenster", label]
            let menu = Step(["do": "menu", "path": path])
            #expect(Reflexes.BrowserScope.tabAction(menu, safari) == (next ? "next tab" : "previous tab"))
            let wrong = next ? "ctrl+shift+tab" : "ctrl+tab"
            safari.commands = [wrong: path.joined(separator: "/")]
            #expect(Reflexes.BrowserScope.tabAction(Step(["do": "key", "keys": wrong]), safari) == nil)
            #expect(Reflexes.BrowserScope.tabCommand(["Fenster", "Tabs", label], in: safari.bundle) == nil)
        }
    }

    @Test(arguments: ["right", "left", "wrong direction", "stalled", "local right", "local left", "local stalled"])
    func oneMoreTabIsASeparateVerifiedSwitch(_ mode: String) async {
        let safari = browser([]), desk = Desk(safari), service = TabServices()
        let local = mode.hasPrefix("local"), left = mode.hasSuffix("left")
        desk.possible = [safari]
        if !local { desk.front = Fake(form); desk.front?.key = 2 }
        safari.rows = [Row(id: 1, kind: .tab, label: "First", selected: true),
                       Row(id: 2, kind: .tab, label: "Second", selected: false),
                       Row(id: 3, kind: .tab, label: "Third", selected: false)]
        safari.commands = ["ctrl+tab": "Fenster/Nächsten Tab anzeigen", "ctrl+shift+tab": "Fenster/Vorherigen Tab anzeigen"]
        let direction = left ? "previous" : "next", side = left ? "left" : "right"
        let action = "\(direction) tab"
        var selections: [Int] = []
        service.onAction = { step in
            guard let index = safari.rows.firstIndex(where: { $0.selected == true }) else { return }
            selections.append(index)
            if mode.hasSuffix("stalled") && selections.count == 2 { return }
            safari.rows[index].selected = false
            safari.rows[(index + (step.string("act") == "next tab" ? 1 : 2)) % 3].selected = true
        }
        let bring = #"{"do":"open","app":"Safari"}"#
        let change = #"{"do":"pc","act":"\#(action)"}"#
        let second = mode == "wrong direction" ? #"{"do":"pc","act":"previous tab"}"# : change
        let steps = [change, second, #"{"do":"done"}"#].joined(separator: "\n")
        let (p, brain) = pilot(desk, local ? [] : [bring, steps], service)
        var clock = ContinuousClock.now
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        let result = await p.run("Switch to the \(direction) tab in Safari, then go one more tab to the \(side)")
        #expect(brain.asked.isEmpty == local)
        #expect(desk.did == (local ? [] : ["window 1"]))
        if mode == "wrong direction" {
            #expect(service.did == [action] && result?.status == .ask)
        } else {
            #expect(service.did == [action, action] && selections == [0, left ? 2 : 1])
            if mode.hasSuffix("stalled") { #expect(result?.status == .unproven) }
            else { #expect(result?.status == .done && safari.rows[left ? 1 : 2].selected == true) }
        }
    }

    @Test(arguments: ["next", "previous", "shortcut", "standalone", "wrong direction", "wrong menu", "missing",
                      "unchanged", "wrong selection", "replacement", "duplicate"])
    func theRequestedSafariMenuSwitchIsVerifiedAfterRaisingTheWindow(_ mode: String) async {
        let safari = browser([]), desktop = Handoff(safari), service = TabServices()
        desktop.desk.front = desktop.notes
        safari.rows = [Row(id: 1, kind: .tab, label: "First", selected: true),
                       Row(id: 2, kind: .tab, label: "Second", selected: false),
                       Row(id: 3, kind: .tab, label: "Third", selected: false)]
        let direction = mode == "previous" ? "previous" : "next"
        let command = mode == "previous" || mode == "wrong direction" ? "Show Previous Tab" : "Show Next Tab"
        let menu = mode == "wrong menu" ? "History" : "Window"
        if mode != "missing" { safari.menus = [[menu, command]] }
        safari.commands["ctrl+tab"] = "Window/Show Next Tab"
        safari.onRead = { page in
            guard !page.did.isEmpty, mode != "unchanged" else { return }
            page.rows[0].selected = false
            page.rows[mode == "previous" || mode == "wrong selection" ? 2 : 1].selected = true
            if mode == "replacement" { page.rows[1] = Row(id: 4, kind: .tab, label: "Second", selected: true) }
        }
        let bring = #"{"do":"open","app":"Safari"}"#
        let choose = mode == "shortcut" ? #"{"do":"key","keys":"ctrl+tab"}"# : #"{"do":"menu","path":["\#(menu)","\#(command)"]}"#
        let open = #"{"do":"open","app":"Notes"}"#
        let done = #"{"do":"done","expect":["All Notes",{"changed":0}]}"#
        let standalone = mode == "standalone" || mode == "duplicate"
        let next = mode == "duplicate" ? #"{"do":"pc","act":"next tab"}"# : standalone ? #"{"do":"done"}"# : open
        let steps = [choose, next].joined(separator: "\n")
        let (p, _) = buttonPlan(desktop, [bring, steps, done], service, revealing: nil)
        var clock = ContinuousClock.now
        p.chromeNow = { clock = clock.advanced(by: .seconds(2)); return clock }
        let result = await p.run("Switch to the \(direction) tab in Safari" + (standalone ? "" : ", then open Notes"))
        let handoff = ["next", "previous", "shortcut"].contains(mode)
        let sent = !["wrong direction", "wrong menu", "missing"].contains(mode)
        let action = mode == "shortcut" ? "key ctrl+tab" : "menu \(menu)/\(command)"
        #expect(safari.did == (sent ? [action] : []) && service.did.isEmpty)
        #expect(desktop.desk.did == (handoff ? ["window 1", "open notes"] : ["window 1"]))
        #expect((result?.status == .done) == (handoff || mode == "standalone"))
    }

    @Test(arguments: ["target", "landmark", "collapsed", "literal"])
    func topStoriesIsNotStories(_ mode: String) async {
        let safari = browser([(.button, "Stories"), (.text, "News")]), desktop = Handoff(safari)
        safari.onPress = { page, row in
            if row.id == 1, page.row(3) == nil { page.rows.append(Row(id: 3, kind: .button, label: "Top Stories", web: true)) }
        }
        let id = mode == "target" ? 3 : 1
        let first = #"{"do":"click","id":\#(id)}"# + "\n" + #"{"do":"open","app":"Notes"}"#
        let done = #"{"do":"done","expect":["All Notes",{"changed":0}]}"#
        let (p, _) = buttonPlan(desktop, [first, done], revealing: mode == "collapsed" ? nil : "Top Stories")
        let whereToLook = mode == "literal" ? "" : " below Stories"
        let result = await p.run("Click Top Stories\(whereToLook) in Safari, then open Notes")
        #expect(safari.pressed == [id] && safari.row(3)?.label == "Top Stories")
        #expect(desktop.desk.did == (id == 3 ? ["open notes"] : []))
        #expect((result?.status == .done) == (id == 3))
    }

    @Test(arguments: [false, true])
    func openTheInvoiceUsesTheLinkInSafari(_ launch: Bool) async {
        let safari = browser([(.link, "Invoice"), (.text, "Editing")]), desktop = Handoff(safari)
        safari.onPress = { page, row in if row.id == 1 { page.rows[1].label = "Invoice details" } }
        let open = launch ? #"{"do":"open","app":"Invoice"}"# : #"{"do":"click","id":1}"#
        let plan = [#"{"do":"click","id":3}"#, open, #"{"do":"done","expect":"Invoice details"}"#]
        let (p, _) = buttonPlan(desktop, [plan.joined(separator: "\n"), #"{"do":"ask","say":"Which invoice?"}"#])
        let result = await p.run("Click Save in Safari, then open the invoice")
        #expect(desktop.desk.did.isEmpty && desktop.current()?.key == safari.key)
        #expect(safari.pressed == (launch ? [3] : [3, 1]))
        #expect((result?.status == .done) == !launch)
    }

    @Test func returningToABrowserReleasesTheNotesWindow() async {
        let safari = browser([(.text, "Invoice"), (.text, "Editing")]), desktop = Handoff(safari)
        let chrome = browser([(.button, "Retry"), (.text, "Pending")]), service = TabServices()
        chrome.key = 3; chrome.app = "Google Chrome"; chrome.bundle = "com.google.Chrome"
        desktop.desk.possible.append(chrome)
        service.onAction = { _ in
            #expect(desktop.current()?.key == chrome.key && chrome.pressed.isEmpty)
            chrome.rows[1].label = "Reloaded"
        }
        chrome.onPress = { page, _ in page.rows[1].label = "Retried" }
        let first = #"{"do":"click","id":3}"# + "\n" + #"{"do":"open","app":"Notes"}"#
        let last = [#"{"do":"pc","act":"reload"}"#, #"{"do":"click","id":1}"#, #"{"do":"done","expect":"Retried"}"#]
        let (p, _) = buttonPlan(desktop, [first, #"{"do":"open","app":"Chrome"}"#, last.joined(separator: "\n")], service)
        let result = await p.run("Click Save in Safari, then open Notes, then reload in Chrome, then click Retry")
        #expect(desktop.desk.did == ["open notes", "window 3"] && desktop.current()?.key == chrome.key)
        #expect(safari.pressed == [3] && desktop.notes.did.isEmpty && chrome.pressed == [1])
        #expect(service.did == ["reload"] && result?.status == .done)
    }

    @Test(arguments: ["none", "down", "bottom"])
    func aScrollToFindSaveDoesNotCountAsTheScrollAfterIt(_ way: String) async {
        let s = browser([(.text, "Invoice"), (.text, "Editing")]), desk = Desk(s)
        s.onScroll = { page in
            if page.row(3) == nil { page.rows.append(Row(id: 3, kind: .button, label: "Save", web: true)) }
            else { page.rows.append(Row(id: 4, kind: .text, label: page.did.last == "scroll bottom" ? "End of invoice" : "More rows")) }
        }
        s.onPress = { page, _ in page.rows[1].label = "Saved" }
        let find = #"{"do":"scroll","way":"down"}"# + "\n" + #"{"do":"look"}"#
        var next = [#"{"do":"click","id":3}"#]
        if way != "none" { next.append(#"{"do":"scroll","way":"\#(way)"}"#) }
        // Each check is fresh and true. Only the bottom scroll fulfills the goal.
        let proof = way == "bottom" ? "End of invoice" : way == "down" ? "More rows" : "Saved"
        next.append(#"{"do":"done","expect":"\#(proof)"}"#)
        let (p, brain) = pilot(desk, [find, next.joined(separator: "\n"), #"{"do":"ask","say":"Continue?"}"#])
        p.approve = { _ in true }
        let result = await p.run("click Save in Safari then scroll to the bottom in Safari")
        #expect(brain.asked.count >= 2 && desk.did.isEmpty)
        #expect(s.did == ["scroll down", "press Save"] + (way == "none" ? [] : ["scroll " + way]))
        #expect((result?.status == .done) == (way == "bottom"))
    }

    @Test func terminalCannotTakeChromesCloseShortcut() async {
        let s = Fake([Row(id: 1, kind: .tab, label: "Shell")])
        s.app = "Terminal"; s.bundle = "com.apple.Terminal"; s.commands["cmd+w"] = "Shell/Close Tab"
        let desk = Desk(s), (p, b) = pilot(desk, [#"{"do":"ask","say":"Which Chrome window?"}"#])
        let goal = "close the tab in Chrome"
        #expect(await p.run(goal, quick: true) == nil)
        #expect(b.asked.isEmpty && s.did.isEmpty)
        let result = await p.run(goal)
        #expect(result?.status == .ask && b.asked.count == 1)
        #expect(b.asked.first?.contains(goal) == true)
        #expect(s.did.isEmpty && desk.did.isEmpty)
        #expect(reflex("close this tab", s) == .step(["do": "pc", "act": "close tab"]))
        #expect(reflex("open a new tab in Chrome", s) == .chromeTab)
    }

    @Test(arguments: ["close the tab in Chrome", "Please close this tab on Google Chrome, thanks.",
                      "next tab from Chrome", "switch to the previous tab using Chrome", "close this window with Chrome",
                      "reload in Chrome", "scroll down in Chrome", "reopen the closed tab in Chrome", "zoom in on Chrome",
                      "close this tab in my browser", "open a new tab in Safari", "next tab in the Mail tab"])
    func anotherWindow(_ text: String) {
        let s = Fake([Row(id: 1, kind: .button, label: "Close")])
        s.app = "Terminal"; s.bundle = "com.apple.Terminal"
        #expect(reflex(text, s) == nil)
        #expect(reflex(text, nil) == nil)
    }

    @Test func matchTheActiveBrowserAndWindow() {
        let s = browser([]), d = Desk(s)
        let close = Reflex.step(["do": "pc", "act": "close tab"])
        #expect(reflex("close the tab in Safari", s) == close)
        #expect(reflex("close the tab in the browser", s) == close)
        #expect(reflex("close the tab in Chrome", s) == nil)
        s.app = "Google Chrome"
        #expect(reflex("close the tab in Chrome", s) == nil)
        s.bundle = "com.google.Chrome"
        #expect(reflex("close the tab in Google Chrome please", s) == close)
        #expect(reflex("close the tab in Safari", s) == nil)
        #expect(reflex("close the tab in Chrome in Safari", s) == nil)
        #expect(reflex("next tab in the Mail tab", s) == nil)
        #expect(reflex("No, open a new tab in Chrome", s) == nil)
        let other = browser([])
        other.bundle = s.bundle; other.key = s.key + 1
        d.front = other
        #expect(Reflexes.find("close the tab in Chrome", screen: s, desktop: d, rows: { [] }) == nil)
    }
}

@Suite struct NewChromeTab {
    private func chrome() -> Fake {
        let s = Fake([Row(id: 1, kind: .tab, label: "Existing", selected: true)])
        s.bundle = "com.google.Chrome"; s.app = "Google Chrome"; s.isBrowser = true; s.key = 42
        s.menus = [["File", "New Tab"]]
        return s
    }

    @Test func delayedExplicitChromeLaunchIsIndependent() async throws {
        let source = browser([]), target = chrome(), desk = Desk(Fake([])), (p, brain) = pilot(desk, [])
        desk.others["chrome"] = target
        let w = try Watch(source, .shows("Uploaded"), goal: "Open a new tab in Chrome")
        target.onRead = { s in
            if !s.did.isEmpty, s.rows.count == 1 {
                s.rows[0].selected = false
                s.rows.append(Row(id: 2, kind: .tab, label: "Untitled", selected: true))
            }
        }
        let result = await p.follow(w)
        #expect(result?.status == .done && brain.asked.isEmpty && source.did.isEmpty)
        #expect(desk.did == ["open Chrome"] && target.did == ["Chrome New Tab"])
    }

    @Test(arguments: ["Open a new Chrome tab", "Open a new tab in Chrome.", "New Google Chrome tab", "Could you open a new tab in Google Chrome, please?"])
    func fromAnotherApp(_ text: String) async {
        let other = Fake([]), target = chrome(), desk = Desk(other), (p, b) = pilot(desk, [])
        desk.others["chrome"] = target
        // Allow one retry even when a loaded test runner suspends this task.
        let pressed = ContinuousClock.now
        var reads = 0
        p.chromeNow = { pressed.advanced(by: .seconds(reads)) }
        target.onRead = { s in
            if !s.did.isEmpty {
                reads += 1
                if reads == 2 { s.rows[0].selected = false; s.rows.append(Row(id: 2, kind: .tab, label: "Untitled", selected: true)) }
            }
        }
        let result = await p.run(text)
        #expect(result?.status == .done && b.asked.isEmpty && reads == 2)
        #expect(desk.did == ["open Chrome"] && target.did == ["Chrome New Tab"] && other.did.isEmpty)
    }

    @Test(arguments: ["complete", "incomplete", "selection changed", "another window", "conflicting strip", "stopped"])
    func fullerReadingBeforeOpeningChromeTab(_ mode: String) async {
        let s = chrome(), desk = Desk(s), (p, b) = pilot(desk, [])
        var full = 0
        s.partial = true
        s.onNativeTabs = { page in
            if mode == "conflicting strip" { return [Row(id: 2, kind: .tab, label: "Different", selected: true)] }
            return nil
        }
        s.onReadAll = { page in
            full += 1
            page.partial = mode == "incomplete"
            if mode == "selection changed" { page.rows[0].selected = false }
            if mode == "another window" { desk.front = Fake([]) }
            if mode == "stopped" { p.halt() }
        }
        s.onRead = { page in
            guard !page.did.isEmpty, page.rows.count == 1 else { return }
            page.rows[0].selected = false
            page.rows.append(Row(id: 2, kind: .tab, label: "New", selected: true))
        }
        let result = await p.run("Open a new tab in Chrome")
        #expect(full == (mode == "conflicting strip" ? 0 : 1) && b.asked.isEmpty)
        #expect(s.did == (mode == "complete" ? ["Chrome New Tab"] : []))
        #expect((result?.status == .done) == (mode == "complete"))
    }

    @Test func noSecondPressOrLateProofWhenChromeTimesOut() async {
        let s = chrome(), d = Desk(s), (p, b) = pilot(d, [])
        let pressed = ContinuousClock.now
        var reads = 0
        p.chromeNow = { pressed.advanced(by: .milliseconds(1600 * reads)) }
        s.onRead = { s in
            guard !s.did.isEmpty else { return }
            reads += 1
            if reads == 2 { s.rows[0].selected = false; s.rows.append(Row(id: 2, kind: .tab, label: "New", selected: true)) }
        }
        let result = await p.run("Open a new tab in Chrome")
        #expect(result?.status == .unproven && b.asked.isEmpty && reads == 1)
        #expect(s.did == ["Chrome New Tab"] && d.did.isEmpty)
    }

    @Test func waitForTheWholeRequestInChrome() async {
        let s = chrome(), d = Desk(s), (p, b) = pilot(d, [])
        s.onRead = { s in if !s.did.isEmpty { s.rows[0].selected = false; s.rows.append(Row(id: 2, kind: .tab, label: "New", selected: true)) } }
        for prefix in ["Open a new tab", "Open a new tab in Chrome"] {
            let early = await p.run(prefix, quick: true)
            #expect(early == nil && s.did.isEmpty)
        }
        let result = await p.run("Open a new Chrome tab")
        #expect(result?.status == .done && d.did.isEmpty && b.asked.isEmpty && s.did == ["Chrome New Tab"])
        #expect(reflex("new tab", s) == .step(["do": "pc", "act": "new tab"]))
    }

    @Test(arguments: ["Don't open a new Chrome tab", "No, open a new tab in Chrome", "“Open a new tab in Chrome”", "Type open a new Chrome tab", "Open a new Chrome tab and search for cats", "Open an incognito tab in Chrome"])
    func noShortcut(_ text: String) {
        let hit = reflex(text)
        #expect(hit != .chromeTab && hit != .step(["do": "pc", "act": "new tab"]))
    }

    @Test(arguments: ["wrong app", "private", "no menu", "partial", "focus changed", "missing", "stop"])
    func noBlindPress(_ reason: String) async {
        let s = chrome(), other = Fake([]), d = Desk(other), (p, b) = pilot(d, [])
        if reason != "missing" { d.others["chrome"] = s }
        if reason == "wrong app" { s.bundle = "com.apple.Safari" }
        if reason == "private" { s.cover = Shut(name: "private") }
        if reason == "no menu" { s.menus = [["History", "New Tab"]] }
        if reason == "partial" { s.partial = true }
        if reason == "focus changed" { s.onRead = { _ in d.front = other } }
        if reason == "stop" { s.onRead = { _ in p.halt() } }
        let result = await p.run("Open a new tab in Chrome")
        #expect(result?.status == (reason == "stop" ? .stopped : .fail))
        #expect(s.did.isEmpty && other.did.isEmpty && b.asked.isEmpty)
    }

    @Test func exactLiveMenuTitlesOnly() throws {
        let titles = ["File", "History", "New Tab"]
        #expect(try AXScreen.exactMenuItem("File", in: titles, named: { $0 }) == "File")
        for name in ["File", "New Tab"] {
            #expect(throws: Trouble.self) { _ = try AXScreen.exactMenuItem(name, in: titles + [name], named: { $0 }) }
            #expect(throws: Trouble.self) { _ = try AXScreen.exactMenuItem(name, in: [name.lowercased(), name + "…"], named: { $0 }) }
        }
    }

    @Test func localizedChromeMenuIsPressedOnce() async {
        let s = chrome(), d = Desk(s), (p, b) = pilot(d, [])
        let path = ["Ablage", "Neuer Tab"]
        s.menus = [path, ["Verlauf", "Neuer Tab"]]
        s.commands = ["cmd+t": "Ablage/Neuer Tab"]
        s.onRead = { s in
            if !s.did.isEmpty {
                s.rows[0].selected = false
                s.rows.append(Row(id: 2, kind: .tab, label: "Neuer Tab", selected: true))
            }
        }
        let result = await p.run("Open a new tab in Chrome")
        #expect(result?.status == .done && b.asked.isEmpty && d.did.isEmpty)
        #expect(s.chromePaths == [path] && s.did == ["Chrome New Tab"])
    }

    @Test(arguments: ["remapped", "unbound", "wrong modifiers", "duplicate", "submenu", "private window"])
    func noLocalizedGuess(_ reason: String) async {
        let s = chrome(), d = Desk(s), (p, b) = pilot(d, [])
        let path = ["Ablage", "Neuer Tab"]
        s.menus = [path]
        s.commands = ["cmd+t": "Ablage/Neuer Tab"]
        switch reason {
        case "remapped": s.commands = ["cmd+t": "Verlauf/Neuer Tab"]
        case "unbound": s.commands = [:]
        case "wrong modifiers": s.commands = ["shift+cmd+t": "Ablage/Neuer Tab"]
        case "duplicate": s.menus.append(path)
        case "submenu": s.menus = [["Ablage", "Weitere", "Neuer Tab"]]
        default: s.menus = [["Ablage", "Neues Inkognitofenster"]]; s.commands = ["cmd+t": "Ablage/Neues Inkognitofenster"]
        }
        let result = await p.run("Open a new tab in Chrome")
        #expect(result?.status == .fail && b.asked.isEmpty && d.did.isEmpty && s.did.isEmpty)
    }

    @Test func localizedCommandMustStillHaveTheExactShortcut() {
        let path = ["Ablage", "Neuer Tab"]
        #expect(AXScreen.chromeTabShortcut(path, char: "T", modifiers: 0))
        #expect(!AXScreen.chromeTabShortcut(path, char: "t", modifiers: nil))
        #expect(!AXScreen.chromeTabShortcut(path, char: "n", modifiers: 0))
        #expect(!AXScreen.chromeTabShortcut(path, char: nil, modifiers: nil))
        for mods in [1, 2, 4, 8, 16] {
            #expect(!AXScreen.chromeTabShortcut(path, char: "t", modifiers: mods))
        }
    }

    @Test func onlyHomeCanReturnToTheSameChromeWindow() throws {
        var front: Int32 = 11, selected = 42, activations = 0, presses = 0
        func attempt(_ afterActivation: Int, _ afterLookup: Int32? = nil) throws {
            try AXScreen.prepareChrome(10, window: 42, home: 11, front: { front }, selected: {
                if let afterLookup { front = afterLookup }
                return selected
            }) {
                activations += 1
                front = 10; selected = afterActivation
            }
            try AXScreen.pressInChrome(10, window: 42, front: { front }, focused: { selected }) { presses += 1 }
        }
        front = 12
        #expect(throws: Trouble.self) { try attempt(42) }
        front = 11; selected = 43
        #expect(throws: Trouble.self) { try attempt(42) }
        selected = 42
        #expect(throws: Trouble.self) { try attempt(42, 12) }
        #expect(activations == 0 && presses == 0)
        front = 11
        #expect(throws: Trouble.self) { try attempt(43) }    // Chrome selected a different profile's window
        #expect(activations == 1 && presses == 0)
        front = 11; selected = 42
        try attempt(42)
        #expect(activations == 2 && presses == 1)
        try attempt(42)                                     // already in front
        #expect(activations == 2 && presses == 2)
    }

    @Test func focusMustStayOnTheExactWindowUntilPress() throws {
        var presses = 0
        func attempt(_ app: Int32?, _ focus: Int?, _ after: Int32?) throws {
            var front = app
            try AXScreen.pressInChrome(10, window: 42, front: { front }, focused: { front = after; return focus }) { presses += 1 }
        }
        #expect(throws: Trouble.self) { try attempt(nil, 42, 10) }
        #expect(throws: Trouble.self) { try attempt(20, 42, 10) }
        #expect(throws: Trouble.self) { try attempt(10, nil, 10) }
        #expect(throws: Trouble.self) { try attempt(10, 41, 10) }
        #expect(throws: Trouble.self) { try attempt(10, 42, 20) }
        #expect(presses == 0)
        try attempt(10, 42, 10)
        #expect(presses == 1)
    }

    @Test(arguments: ["page only", "partial", "two selected", "unknown selection", "old selected", "duplicate id"])
    func incompleteOrAmbiguousProofNeverRetries(_ reason: String) async {
        let s = chrome(), d = Desk(s), (p, b) = pilot(d, [])
        s.onRead = { s in
            guard !s.did.isEmpty else { return }
            s.title = "New Tab"
            s.partial = reason == "partial"
            s.rows = [Row(id: 1, kind: .tab, label: "Changed", selected: reason == "two selected" || reason == "old selected"),
                      Row(id: 2, kind: .tab, label: "New Tab", selected: reason != "old selected", web: reason == "page only")]
            if reason == "duplicate id" { s.rows.append(Row(id: 2, kind: .tab, label: "Duplicate", selected: false)) }
            if reason == "unknown selection" { s.rows[0].selected = nil }
        }
        let result = await p.run("Open a new Chrome tab")
        #expect(result?.status == .unproven && b.asked.isEmpty)
        #expect(s.did == ["Chrome New Tab"] && d.did.isEmpty)
    }
}

@Suite struct BrowsingButtons {
    @Test(arguments: ["Reject all", "Reject All Cookies", "Decline", "Deny", "Use necessary cookies only", "Allow only necessary cookies", "Only essential", "Continue without accepting →", "Do not consent", "I do not accept",
                      "Alle ablehnen", "Ablehnen", "Nur notwendige Cookies verwenden", "Nur erforderliche Cookies erlauben", "Ohne Einwilligung fortfahren",
                      "Tout refuser", "Refuser tous les cookies", "Continuer sans accepter", "Uniquement les cookies nécessaires", "Rechazar todo", "Rechazar todas las cookies", "Denegar", "Usar solo cookies necesarias", "Continuar sin aceptar", "Rifiuta tutti", "Alles weigeren"])
    func aNo(_ t: String) { #expect(BrowsingKnack.does(t) == .no, "\(t)") }
    @Test(arguments: ["Accept all", "Accept", "Allow all", "Accept selected", "I agree", "OK", "Alle akzeptieren", "Alle Cookies zulassen", "Zustimmen", "Tout accepter", "J'accepte", "Aceptar todo", "Aceptar", "Confirm My Choices", "Auswahl erlauben"])
    func aYes(_ t: String) { #expect(BrowsingKnack.does(t) == .yes, "\(t)") }
    @Test(arguments: ["Cookies Settings", "Manage options", "More options", "Customize", "Show details", "Einstellungen", "Weitere Optionen", "Cookie-Einstellungen", "Anpassen", "Personnaliser", "Paramétrer les cookies", "Plus d'options", "Configurar", "Más opciones", "Gestionar las preferencias"])
    func more(_ t: String) { #expect(BrowsingKnack.does(t) == .more, "\(t)") }
    @Test(arguments: ["Reject and subscribe", "Reject all for €3.99 a month", "Ablehnen und abonnieren", "Refuser et s'abonner", "Rechazar y suscribirse", "Strictly necessary cookies", "Cookie policy", "Refusal of delivery", "No-bake cookies", "Reject invitation and block", "Decline offer"])
    func neitherNor(_ t: String) { let d = BrowsingKnack.does(t); #expect(d != .no && d != .more, "\(t)") }
}

@Suite struct BrowsingNotices {
    static let banners: [(String, [(Kind, String)], String)] = [
        ("OneTrust", [(.text, "By clicking “Accept All Cookies”, you agree to the storing of cookies on your device to enhance site navigation, analyze site usage, and assist in our marketing efforts."), (.link, "Cookie Policy"), (.button, "Cookies Settings"), (.button, "Reject All"), (.button, "Accept All Cookies"), (.button, "Close")], "Reject All"),
        ("OneTrust de", [(.text, "Wenn Sie auf „Alle Cookies akzeptieren“ klicken, stimmen Sie der Speicherung von Cookies auf Ihrem Gerät zu. Wir verwenden Cookies, um die Navigation zu verbessern."), (.button, "Cookie-Einstellungen"), (.button, "Alle ablehnen"), (.button, "Alle Cookies akzeptieren")], "Alle ablehnen"),
        ("OneTrust fr", [(.button, "Continuer sans accepter"), (.text, "Nous utilisons, avec nos partenaires, des cookies pour mesurer l'audience."), (.button, "Paramètres des cookies"), (.button, "Autoriser tous les cookies")], "Continuer sans accepter"),
        ("Cookiebot", [(.text, "This website uses cookies"), (.text, "We use cookies to personalise content and ads, to provide social media features and to analyse our traffic."), (.checkbox, "Necessary"), (.checkbox, "Preferences"), (.checkbox, "Statistics"), (.checkbox, "Marketing"), (.button, "Show details"), (.button, "Use necessary cookies only"), (.button, "Allow selection"), (.button, "Allow all cookies")], "Use necessary cookies only"),
        ("Cookiebot de", [(.text, "Diese Webseite verwendet Cookies"), (.text, "Wir verwenden Cookies, um Inhalte und Anzeigen zu personalisieren."), (.button, "Ablehnen"), (.button, "Auswahl erlauben"), (.button, "Alle zulassen")], "Ablehnen"),
        ("Cookiebot es", [(.text, "Esta página web usa cookies"), (.text, "Las cookies de este sitio web se usan para personalizar el contenido."), (.button, "Denegar"), (.button, "Personalizar"), (.button, "Permitir todas")], "Denegar"),
        ("Google", [(.text, "Before you continue to Google"), (.popup, "en"), (.link, "Sign in"), (.text, "We use cookies and data to"), (.text, "Deliver and maintain Google services"), (.text, "If you choose to “Reject all,” we will not use cookies for these additional purposes."), (.button, "Reject all"), (.button, "Accept all"), (.link, "More options")], "Reject all"),
        ("Google de", [(.text, "Bevor Sie zu Google weitergehen"), (.text, "Wir verwenden Cookies und Daten, um"), (.button, "Alle ablehnen"), (.button, "Alle akzeptieren"), (.link, "Weitere Optionen")], "Alle ablehnen"),
        ("Google fr", [(.text, "Avant d'accéder à Google"), (.text, "Nous utilisons des cookies et d'autres données pour"), (.button, "Tout refuser"), (.button, "Tout accepter"), (.link, "Plus d'options")], "Tout refuser"),
        ("Google es", [(.text, "Antes de ir a Google"), (.text, "Utilizamos cookies y datos para lo siguiente:"), (.button, "Rechazar todo"), (.button, "Aceptar todo"), (.link, "Más opciones")], "Rechazar todo"),
        ("Usercentrics", [(.text, "Privacy Settings"), (.text, "This site uses third-party website tracking technologies to provide and continually improve our services."), (.link, "Privacy Policy"), (.button, "More Information"), (.button, "Deny"), (.button, "Accept All")], "Deny"),
        ("Usercentrics de", [(.text, "Privatsphäre-Einstellungen"), (.text, "Diese Seite nutzt Website-Tracking-Technologien und Cookies von Dritten, um ihre Dienste anzubieten."), (.button, "Einstellungen"), (.button, "Ablehnen"), (.button, "Alles akzeptieren")], "Ablehnen"),
        ("Usercentrics fr", [(.text, "Paramètres de confidentialité"), (.text, "Ce site utilise des cookies et des technologies de suivi."), (.button, "Refuser"), (.button, "Tout accepter")], "Refuser")
    ]
    @Test func theNoIsPressedAndNothingElse() throws {
        for (name, parts, no) in Self.banners {
            let s = closing(browser([(.link, "Home"), (.button, "Menu")] + parts + [(.link, "Imprint")]))
            #expect(throws: Never.self, "\(name)") { try browse("no cookies", s) }
            #expect(s.did == ["press \(no)"], "\(name)")
        }
    }
    @Test func inADialogThatSpeaksOfAgreeing() throws {
        let b = Self.banners[0], s = closing(browser(b.1)); s.dialog = b.1.filter { $0.0 == .text }.map(\.1)
        #expect(try browse("no cookies", s).contains("Reject All")); #expect(s.did == ["press Reject All"])
    }
    @Test func theSettingsOnce() throws {
        let s = browser([(.text, "We value your privacy"), (.text, "We and our partners store and access information on a device, such as cookies."), (.button, "MORE OPTIONS"), (.button, "AGREE")])
        s.onPress = { s, r in
            if r.label == "MORE OPTIONS" { s.rows = ["REJECT ALL", "ACCEPT ALL", "SAVE & EXIT"].enumerated().map { Row(id: 20 + $0, kind: .button, label: $1, web: true) } } else { s.rows = [] }
        }
        let said = try browse("no cookies", s)
        #expect(s.did == ["press MORE OPTIONS", "press REJECT ALL"]); #expect(said.contains("settings"))
    }
    @Test func settingsWithoutANo() throws {
        let s = browser([(.text, "We use cookies"), (.button, "Settings"), (.button, "Accept all")])
        s.onPress = { s, _ in s.rows = [Row(id: 20, kind: .text, label: "Your cookie preferences", web: true), Row(id: 21, kind: .checkbox, label: "Marketing", selected: true, web: true), Row(id: 22, kind: .button, label: "Settings", web: true), Row(id: 23, kind: .button, label: "Accept all", web: true)] }
        let said = try browse("no cookies", s)
        #expect(s.did == ["press Settings"]); #expect(said.contains("accepted nothing"))
    }
    @Test func neverAYes() {
        for parts in [[(Kind.text, "We use cookies"), (.button, "Accept all"), (.link, "Learn more")], [(.text, "Wir verwenden Cookies"), (.button, "Alle akzeptieren"), (.button, "Ablehnen und abonnieren")], [(.text, "This site uses cookies"), (.button, "OK"), (.button, "Close")]] {
            let s = closing(browser(parts)); #expect(trouble { try browse("no cookies", s) }.contains("no button to reject")); #expect(s.did.isEmpty)
        }
    }
    @Test func noNoticeNoPress() {
        for parts in [[(Kind.text, "Grandma's oatmeal cookies"), (.text, "Bake the cookies for ten minutes"), (.button, "No thanks"), (.button, "OK")], [(.text, "Ada wants to be your friend"), (.button, "Accept"), (.button, "Decline")]] {
            let s = closing(browser(parts)); #expect(trouble { try browse("no cookies", s) }.contains("no cookie notice")); #expect(s.did.isEmpty)
        }
    }
    @Test func aLinkToAnotherPageIsNoButton() {
        let s = closing(browser([(.text, "We use cookies"), (.link, "Reject all"), (.button, "Accept")])); s.rows[1].url = "https://other.example/reject"
        #expect(trouble { try browse("no cookies", s) }.contains("no button to reject")); #expect(s.did.isEmpty)
        s.rows[1].url = "https://shop.example/#"; #expect(trouble { try browse("no cookies", s) } == "" && s.did == ["press Reject all"])
    }
    @Test func severalPartners() {
        let s = closing(browser([(.text, "We use cookies"), (.button, "Reject"), (.button, "Reject"), (.button, "Accept")]))
        #expect(trouble { try browse("no cookies", s) }.contains("2 buttons")); #expect(s.did.isEmpty)
    }
    @Test func itStays() { let s = browser(Self.banners[0].1); #expect(trouble { try browse("no cookies", s) }.contains("still there")); #expect(s.pressed.count == 1) }
    @Test func theGateIsAsked() {
        let s = browser([(.button, "Allow all"), (.button, "Allow only necessary cookies"), (.button, "Reject all"), (.link, "Reject all"), (.button, "Send"), (.button, "Settings")]); s.rows[3].url = "https://shop.example/unsubscribe"
        s.dialog = ["By going on you agree to our terms"]
        #expect(s.rows.map { BrowsingKnack.allowed($0, s) } == [false, true, true, false, false, true])
    }
}

@Suite struct BrowsingPopups {
    private let letter: [(Kind, String)] = [(.text, "Get 10% off your first order"), (.field, "Email address"), (.button, "Subscribe"), (.button, "No thanks"), (.button, "×")]
    @Test func theCross() throws { let s = closing(browser(letter)); s.dialog = ["Subscribe to our newsletter"]; try browse("close popup", s); #expect(s.did == ["press ×"]) }
    @Test func noThanks() throws { let s = closing(browser(Array(letter.dropLast()))); try browse("close popup", s); #expect(s.did == ["press No thanks"]) }
    @Test func aCookieNoticeIsTurnedDown() throws { let s = closing(browser(BrowsingNotices.banners[0].1)); try browse("close popup", s); #expect(s.did == ["press Reject All"]) }
    @Test func two() { let s = closing(browser([(.button, "Close"), (.text, "Hello"), (.button, "Close")])); #expect(trouble { try browse("close popup", s) }.contains("2 buttons")); #expect(s.did.isEmpty) }
    @Test func whatIsWrittenStays() { let s = closing(browser(letter)); s.rows[1].value = "ada@example.com"; #expect(trouble { try browse("close popup", s) }.contains("written")); #expect(s.did.isEmpty) }
    @Test func nothingThere() { let s = browser([(.button, "Close account"), (.button, "Subscribe")]); #expect(throws: Pass.self) { try browse("close popup", s) }; #expect(s.did.isEmpty) }
}

@Suite struct BrowsingTheBrowser {
    private func tabs() -> Fake {
        let s = browser([(.text, "Page")])
        s.rows = ["Inbox - Mail", "Invoice 2041 - Hosting - Memory usage - 120 MB", "Flights to Lisbon", "Lisbon hotels"].enumerated().map { Row(id: $0 + 1, kind: .tab, label: $1, selected: $0 == 0) } + [Row(id: 9, kind: .tab, label: "Invoice", web: true)]
        s.onPress = { s, r in for i in s.rows.indices { s.rows[i].selected = s.rows[i].id == r.id } }
        return s
    }
    @Test func theTab() throws {
        let s = tabs(); var back: [() throws -> Void] = []
        try browse("tab", s, text: "invoice") { back.append($0) }; #expect(s.pressed == [2])
        try back.first?(); #expect(s.pressed == [2, 1])
        #expect(trouble { try browse("tab", s, text: "lisbon") }.contains("2 tabs")); #expect(s.pressed.count == 2)
        try browse("tab", s, text: "lisbon flight"); #expect(s.pressed.last == 3)
        #expect(throws: Pass.self) { try browse("tab", s, text: "memory usage") }
        #expect(throws: Pass.self) { try browse("tab", s, text: "voice") }
    }
    @Test func counted() throws { #expect(try browse("count tabs", tabs()).contains("4 tabs")); #expect(try browse("count tabs", browser([])).contains("just this one")) }
    @Test func theMenu() throws {
        let s = browser([(.text, "Page")]), all = [["File", "New Private Window"], ["History", "Reopen Last Closed Tab"], ["Bookmarks", "Add Bookmark…"], ["View", "Zoom In"], ["View", "Zoom Out"], ["View", "Actual Size"]]
        s.menus = all; var back: [() throws -> Void] = []
        #expect(try browse("private window", s).contains("New Private Window"))
        #expect(try browse("reopen tab", s).contains("no tab that came back"))
        try browse("bookmark", s); try browse("zoom in", s) { back.append($0) }; try browse("zoom reset", s); try back.first?()
        #expect(s.did == ["menu File/New Private Window", "menu History/Reopen Last Closed Tab", "menu Bookmarks/Add Bookmark…", "menu View/Zoom In", "menu View/Actual Size", "menu View/Zoom Out"])
    }
    @Test func aMenuInAnotherLanguage() throws {
        let s = browser([(.text, "Seite")]); s.menus = [["Ablage", "Neues Fenster"]]; s.commands = ["shift+cmd+n": "Neues privates Fenster"]
        #expect(try browse("private window", s).contains("Neues privates Fenster")); try browse("zoom in", s)
        #expect(s.did == ["key shift+cmd+n", "key cmd+="])
        s.bundle = "app.zen-browser.zen"; #expect(throws: Pass.self) { try browse("private window", s) }
    }
    @Test func aPageCalledLikeACommand() { let s = browser([]); s.menus = [["File", "New Private Window"], ["History", "New Private Window"]]; #expect(throws: Pass.self) { try browse("private window", s) }; #expect(s.did.isEmpty) }
    @Test func elsewhere() throws {
        let s = Fake(form); s.menus = [["View", "Zoom In"]]
        try browse("zoom in", s); #expect(s.did == ["menu View/Zoom In"])
        for a in ["no cookies", "close popup", "bookmark", "zoom out"] { #expect(throws: Pass.self) { try browse(a, s) } }
        #expect(throws: Pass.self) { try browse("private window", nil) }; #expect(s.did.count == 1)
    }
    @Test func addresses() {
        #expect(BrowsingKnack.address("https://a.example/x?y=1") != nil)
        for u in ["", "about:blank", "javascript:alert(1)", "file:///etc/passwd", "favorites://"] { #expect(BrowsingKnack.address(u) == nil) }
        #expect(trouble { try browse("copy address", browser([])) }.contains("clipboard"))
    }
}

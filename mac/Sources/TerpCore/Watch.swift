import CoreGraphics
import Foundation

/// Looks at one window now and then until something in it has happened. It only looks, with one exception: a button that the user named and wants pressed once, the moment it is there.
/// What they want to happen then is carried along in their own words (`goal`). It is run like anything else they say, so what needs a yes still asks.
public final class Watch: Identifiable, @unchecked Sendable {
    /// Nothing is called that here. A brain may know what the window calls it.
    struct Missing: Error, CustomStringConvertible { let description: String }
    public enum News: Equatable, Sendable { case nothing, happened(String), lost(String) }
    public let id = UUID(), app: String, key: Int
    @Locked public private(set) var since = Date()
    /// What it waits for, in a few words.
    public let what: String
    /// What the user wants then.
    public let goal: String?
    // Captured from an explicit user request before asking a planner
    // what to watch. A generated goal cannot add an application launch.
    let handoff: ChessMatch.Handoff?
    let until: Until
    private let screen: Screen, bar: Int?, home: String, bundle: String, browser: Bool, allowed: Bool
    private enum Identity: Equatable {
        case native(AXScreen.WatchIdentity)
        case local(ObjectIdentifier, Int)
    }
    private struct TabSource: Equatable {
        let page: String, hidden: Bool, identity: Identity
    }
    @Locked private var tabSource: TabSource? = nil
    private var missed = 0, sure = 0, last = "", unseen = 0
    var whole = Date()                                  // when all of it was read last
    private var mark: (id: Int, n: Double, text: String)?              // the number, or what stood beside the words, at the beginning
    private var first: [Int: String] = [:], before: [Int: String] = [:], tops: [Int: CGFloat] = [:], turns: [Int: Int] = [:], looks = 0
    private let lock = NSLock()
    private var over = false, dropped = false, looked = Date.distantPast
    static let longest = 6 * 3600.0, pressing = 600.0

    /// `shows`, `gone`: words that will be there, or not be there any more. Neither: the one progress bar in this window that is still moving.
    convenience init(_ s: Screen, shows: String? = nil, gone: String? = nil) throws { try self.init(s, shows.map(Until.shows) ?? gone.map(Until.gone) ?? .bar) }
    /// `allowed`: the user has said yes to this very press.
    init(_ s: Screen, _ until: Until, goal: String? = nil, allowed: Bool = false,
         handoff: ChessMatch.Handoff? = nil) throws {
        screen = s.twin(); app = s.app; key = s.key; bundle = s.bundle; browser = s.isBrowser
        self.until = until; self.goal = goal; self.allowed = allowed; self.handoff = handoff
        // The live page is not the cached host of the last accessibility scan.
        let page = s.isBrowser ? s.currentPage : ""
        let original = Shut.site(page)
        try screen.read()
        if screen.partial { try screen.readAll() }
        if case .there = until { home = original } else { home = goal == nil ? screen.host : original }
        let rows = screen.rows, app = app
        var id: Int?, name = ""
        switch until {
        case .shows(let w):
            guard !Words.clean(w).isEmpty else { throw Trouble("say which words will show up") }
            if Watch.there(w, screen) { throw Trouble("the window already says \(w.json)") }
            name = "“\(w.cut(40))” in \(app)"
        case .gone(let w):
            guard !Words.clean(w).isEmpty, Watch.there(w, screen) else { throw Trouble("the window does not say \(w.json) now") }
            name = "“\(w.cut(40))” to go from \(app)"
        case .bar:
            let bars = rows.filter { $0.kind == .progress && $0.value != "100%" }
            guard bars.count == 1 else { throw Trouble(bars.isEmpty ? "I see no progress bar in \(app)" : "there are \(bars.count) progress bars in \(app)") }
            id = bars[0].id; last = bars[0].value
            name = (bars[0].label.isEmpty ? "the progress bar" : bars[0].label.cut(40)) + " in \(app)"
        case .there(let n):
            if Watch.buttons(n, rows).contains(where: \.enabled) { throw Trouble("“\(n.cut(40))” is there already, so I did not wait. Say “press \(n.cut(40))” if you want that now") }
            name = "“\(n.cut(40))” in \(app), to press it once"
        case .number(let w, let side, let limit):
            let r = Figures.read(w, rows), called = Watch.called(w)
            if r.many { throw Trouble("I see more than one number for \(called) in \(app), so I can't tell which you mean") }
            guard let hit = r.hit else { throw Missing(description: w.isEmpty ? "I can't tell which number in \(app) you mean. Say what it is called" : "I see no number beside \(called) in \(app)") }
            if Watch.holds(hit.n, side, limit, from: nil) { throw Trouble("\(called) is \(hit.text) already") }
            mark = hit; last = hit.text
            name = "\(called) in \(app) to be \(side == .reaches ? "at" : side.rawValue) \(Watch.figure(limit)), now \(hit.text)"
        case .changes(let w?):
            let hits = Figures.beside(w, rows, numeric: false)
            if hits.isEmpty { throw Missing(description: "I see nothing beside “\(w.cut(40))” in \(app)") }
            guard Set(hits.map(\.text)).count == 1 else { throw Trouble("“\(w.cut(40))” is there more than once in \(app), so I can't tell which you mean") }
            mark = (hits[0].id, 0, hits[0].text); last = hits[0].text.cut(40)
            name = "a change of “\(w.cut(40))” in \(app), now “\(last)”"
        case .changes(nil):
            name = "a change in \(app)"
        }
        bar = id; what = name + (goal.map { ", then: \($0.cut(80))" } ?? "")
        if browser, needsWindow, let goal, handoff != nil || Reflexes.parts(goal).contains(where: Reflexes.relativeTab) {
            let selected = try selectionAfterRead()
            guard let pin = identity(selected) else { throw Trouble("I couldn't identify the watched tab") }
            tabSource = TabSource(page: page, hidden: selected == nil, identity: pin)
        }
        if canAct { try requireTarget(screen) }
        if until == .changes(nil) { first = Watch.texts(screen); before = first; tops = Watch.places(screen) }
    }
    /// What a brain asks for. It can only look: a press and what comes afterwards are never its own.
    static func until(_ step: Step) throws -> Until {
        if let w = step.string("shows") { return .shows(w) }
        if let w = step.string("gone") { return .gone(w) }
        if let w = step.string("number") {
            if let n = step.double("below") { return .number(w, .below, n) }
            if let n = step.double("above") { return .number(w, .above, n) }
            throw Trouble("watch with a number needs \"below\" or \"above\"")
        }
        if let w = step.raw["changes"] as? String { return .changes(w) }
        return step.bool("changes") ? .changes(nil) : .bar
    }
    public var presses: Bool { if case .there = until { true } else { false } }
    /// Time spent waiting for permission or a free slot is not part of the promised ten minutes.
    func startPressClock() { if presses { since = Date() } }
    /// A follow-up can act without pressing anything in this window.
    public var canAct: Bool { presses || goal != nil }
    public var cancelled: Bool { lock.withLock { dropped } }
    /// Is it about the window that is watched? By then another one may be in front.
    var needsWindow: Bool { handoff != nil || (goal.map(Reflexes.needsWindow) ?? false) }
    /// Brings that window up, for a goal that is about it.
    func raise() { if !cancelled && matches(screen) { screen.raise() } }
    /// What is said when the waiting begins.
    var vow: String { presses ? "Okay, I'll press it once, as soon as it is there. I wait ten minutes at most" : goal.map { "Okay, I'm waiting for that. Then: \($0.cut(120))" } ?? Pilot.promise }
    /// Nobody waits for it any more. After this nothing is pressed, also when a look is under way.
    public func drop() { lock.withLock { dropped = true; over = true } }
    /// Every other second. What is to be pressed is looked for more often.
    public func isDue() -> Bool { lock.withLock { guard !over, presses || Date().timeIntervalSince(looked) > 2 else { return false }; looked = Date(); return true } }

    private static func called(_ w: String) -> String { let n = w.hasSuffix("%") ? String(w.dropLast()) : w; return n.isEmpty ? "it" : "“\(n.cut(40))”" }
    private static func figure(_ n: Double) -> String { n == n.rounded() && abs(n) < 1e15 ? String(Int(n)) : String(n) }
    /// `from`: the number at the beginning. "Reaches 50" is met from either side.
    static func holds(_ n: Double, _ side: Until.Side, _ limit: Double, from: Double?) -> Bool {
        switch side {
        case .below: n < limit
        case .above: n > limit
        case .atMost: n <= limit
        case .atLeast: n >= limit
        case .reaches: n == limit || from.map { ($0 < limit) == (n > limit) } ?? false
        }
    }
    private static let sign = Rule(#"(?<!\w)[+−–-](?=\d)"#)
    /// Exactly this name, and "+1" is not "-1".
    static func buttons(_ name: String, _ rows: [Row]) -> [Row] {
        func signs(_ t: String) -> [String] { sign.all(t).compactMap { $0[0] }.map { $0 == "+" ? "+" : "-" } }
        return rows.filter { $0.kind.pressable && Words.joined($0.label) == Words.joined(name) && signs($0.label) == signs(name) }
    }
    // A clock and "2 minutes ago" move on by themselves.
    private static let clock = Rule(#"\b\d{1,2}:\d\d(?::\d\d)?(?: ?[ap]\.?m\b\.?)?|\b(?:\d+|an?) ?(?:s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?)(?: ago)\b|\bjust now\b"#, .caseInsensitive)
    /// What there is to read, without the fields, where the user writes.
    private static func texts(_ s: Screen) -> [Int: String] {
        var out = Dictionary(s.rows.filter { $0.kind != .field }.map { ($0.id, clock.replace($0.label + " " + ($0.kind == .area ? String(s.whole($0).suffix(2000)) : $0.value), "").flat) }.filter { !$0.1.isEmpty }, uniquingKeysWith: { a, _ in a })
        out[Int.min] = clock.replace(s.title, "").flat
        return out
    }
    private static func places(_ s: Screen) -> [Int: CGFloat] { Dictionary(s.rows.map { ($0.id, $0.frame.minY) }, uniquingKeysWith: { a, _ in a }) }

    /// Exactly these words, one after the other: "build not complete" is not "build complete".
    static func there(_ want: String, _ s: Screen) -> Bool {
        let w = " " + Words.joined(want) + " "
        // Of a long text, such as the log in a terminal, the end counts. What stands in a field was written by the user.
        return s.rows.contains { (" " + Words.joined($0.label) + " " + ($0.kind == .field ? "" : Words.joined($0.kind == .area ? String(s.whole($0).suffix(6000)) : $0.value)) + " ").contains(w) }
    }
    nonisolated(unsafe) static var pause = 10.0
    public func same(as o: Watch) -> Bool {
        key == o.key && until == o.until && goal == o.goal && bar == o.bar &&
            (!canAct || bundle == o.bundle && browser == o.browser && home == o.home && tabSource == o.tabSource)
    }
    public var progress: String { last }
    #if DEBUG
    /// For pictures only: it never sees anything.
    public init(picture what: String, _ app: String, goal: String? = nil) { screen = Nowhere(); self.app = app; key = 0; self.what = what; until = .shows(what); self.goal = goal; handoff = nil; home = ""; bundle = ""; browser = false; allowed = false; bar = nil }
    private final class Nowhere: Screen {
        let app = "", bundle = "", title = "", url = "", key = 0, rows: [Row] = [], isBrowser = false, frame = CGRect.zero
        func read() throws { throw Trouble("nothing here") }
        func press(_ r: Row) throws {}
        func set(_ r: Row, _ v: String, add: Bool) throws {}
        func type(_ t: String) throws {}
        func key(_ c: String) throws {}
        func scroll(_ w: String) throws {}
        func menu(_ p: [String]) throws {}
        func menuCommands() -> [[String]] { [] }
        func focused() -> Row? { nil }
        func window(_ a: String) throws {}
    }
    #endif

    private func matches(_ s: Screen) -> Bool {
        guard s.key == key, s.bundle == bundle, s.isBrowser == browser, !s.isClosed else { return false }
        guard browser else { return true }
        guard !home.isEmpty else { return false }
        if let tabSource { return s.currentPage == tabSource.page }
        return Shut.site(s.currentPage) == home
    }

    private func selectionAfterRead() throws -> Int? {
        let strip: [Row]
        if screen.partial {
            guard let native = try screen.readNativeTabs(), !native.isEmpty, agrees(screen.tabs, with: native)
            else { throw Trouble("I couldn't verify the watched tab") }
            strip = native
        } else { strip = screen.tabs }
        return try selectedTab(strip)
    }

    private func selectedTab(_ strip: [Row]) throws -> Int? {
        if strip.isEmpty, bundle == "com.apple.Safari" { return nil } // One tab can have a hidden strip.
        let selected = strip.filter { $0.selected == true }
        guard selected.count == 1, strip.allSatisfy({ !$0.web && $0.kind == .tab && $0.selected != nil }),
              Set(strip.map(\.id)).count == strip.count else { throw Trouble("I couldn't verify the watched tab") }
        return selected[0].id
    }

    private func identity(_ selected: Int?, on reader: Screen? = nil) -> Identity? {
        let reader = reader ?? screen
        if let ax = reader as? AXScreen { return ax.watchIdentity(selected: selected).map(Identity.native) }
        // Row numbers on other readers are local to that particular reader.
        guard let id = selected ?? reader.scrollAnchor else { return nil }
        return .local(ObjectIdentifier(reader), id)
    }

    private func sameSelection(_ selected: Int?) -> Bool {
        guard let source = tabSource else { return true }
        if !source.hidden { return selected != nil && identity(selected) == source.identity }
        // A background tab may reveal Safari's strip. Pin the newly visible
        // button only if this fresh read still shows the original web area.
        guard identity(nil) == source.identity else { return false }
        if let selected {
            // A partial page scan followed by a separate strip scan must
            // have seen this selection alongside the web area as well.
            guard screen.tabs.contains(where: { $0.id == selected && $0.selected == true }),
                  let button = identity(selected) else { return false }
            tabSource = TabSource(page: source.page, hidden: false, identity: button)
        }
        return true
    }

    /// Only a watch already pinned to Safari's single document can use a
    /// complete page scan as evidence that the strip is still hidden.
    func readSourceTabs(_ s: Screen, retryAll: Bool = false) throws -> [Row] {
        guard let source = tabSource, source.hidden else { return try s.readTabs(retryAll: retryAll) }
        try requireTarget(s)
        try s.read()
        guard let strip = try safariTabs(s, source) else { throw Trouble("the watched page changed") }
        return strip
    }

    private func agrees(_ seen: [Row], with native: [Row]) -> Bool {
        let ids = Set(seen.map(\.id))
        return native.filter { ids.contains($0.id) }.elementsEqual(seen, by: { $0.id == $1.id && $0.selected == $1.selected })
    }

    /// nil means another document is in front. Wait for the original during a
    /// poll, but never arm or act on the other page. Missing evidence is an error.
    private func safariTabs(_ s: Screen, _ source: TabSource) throws -> [Row]? {
        try requireTarget(s)
        if let document = identity(nil, on: s), document != source.identity { return nil }
        if s.partial {
            let seen = s.tabs
            guard let native = try s.readNativeTabs(), agrees(seen, with: native)
            else { throw Trouble("I couldn't verify the watched tab") }
            let selected = try selectedTab(native)
            try requireTarget(s)
            try s.readAll()
            try requireTarget(s)
            if let document = identity(nil, on: s), document != source.identity { return nil }
            if s.partial {
                // An empty strip needs a complete page. A visible selection
                // must occur in the same scan as the original web area.
                let rows = s.tabs
                guard let selected, identity(nil, on: s) == source.identity,
                      rows.contains(where: { $0.id == selected && $0.selected == true }), agrees(rows, with: native)
                else { throw Trouble("I couldn't verify the watched tab") }
                return native
            }
            guard native.elementsEqual(s.tabs, by: { $0.id == $1.id && $0.selected == $1.selected })
            else { throw Trouble("I couldn't verify the watched tab") }
        }
        guard identity(nil, on: s) == source.identity else { throw Trouble("I couldn't verify the watched page") }
        return s.tabs
    }

    func requireTabSource(expectedHidden: Bool? = nil) throws {
        guard let tabSource else { return }
        // A native strip scan alone would leave the old web area cached.
        let strip: [Row]
        if tabSource.hidden { strip = try readSourceTabs(screen) }
        else {
            try requireTarget(screen)
            strip = try screen.readNativeTabs() ?? screen.readTabs()
            try requireTarget(screen)
        }
        // The final send must use the same visible/hidden receipt as its
        // preflight. A late strip cannot be adopted as a new starting point.
        if let expectedHidden, expectedHidden != strip.isEmpty { throw Trouble("the watched tab changed") }
        guard try sameSelection(selectedTab(strip)) else { throw Trouble("the watched tab changed") }
    }

    func requireTarget(_ s: Screen?) throws {
        guard !cancelled else { throw Halt() }
        guard let s, matches(s) else { throw Trouble("the window or site changed, so I didn't go ahead with that watch") }
    }

    /// Approval and making room can both take time. Do not turn a button already there into a later press.
    func beforeArming() throws {
        try requireTarget(screen)
        try requireTabSource()
        if allowed, case .there(let n) = until {
            try screen.read()
            if screen.partial { try screen.readAll() }
            try requireTarget(screen)
            if Watch.buttons(n, screen.rows).contains(where: \.enabled) {
                throw Trouble("“\(n.cut(40))” is there already, so I did not wait. Say “press \(n.cut(40))” if you want that now")
            }
        }
    }

    /// Is it on the wrong page? Then nothing there counts, and the user may come back. For plain words it does not matter where they show up.
    private var away: Bool {
        if canAct { return !matches(screen) }
        if case .shows = until { return false }
        if case .bar = until { return false }
        return screen.host != home
    }
    /// Has an ordinary look already seen what there is to see?
    private var sees: Bool {
        switch until {
        case .shows(let w), .gone(let w): Watch.there(w, screen)
        case .bar: screen.row(bar) != nil
        case .there(let n): !Watch.buttons(n, screen.rows).isEmpty
        case .number(let w, _, _): Figures.read(w, screen.rows, id: mark?.id).hit != nil
        case .changes(let w?): !Figures.beside(w, screen.rows, numeric: false).isEmpty
        case .changes(nil): false
        }
    }

    /// One look. Asked every few seconds, never on the main thread.
    public func look() -> News {
        if lock.withLock({ over }) { return .nothing }
        if Date().timeIntervalSince(since) > (presses ? Watch.pressing : Watch.longest) { return .lost("I stopped waiting for \(what) after \(presses ? "ten minutes" : "six hours")") }
        do {
            try screen.read()
            if away { sure = 0; return .nothing }
            // In a large window the ordinary look ends before all of it was read. Then a long one now and then, and at once to be sure of something.
            var verifiedStrip: [Row]?
            let missing = screen.partial && !sees
            if missing || (screen.partial && tabSource?.hidden == true) {
                guard !missing || sure > 0 || Date().timeIntervalSince(whole) >= (presses ? min(2, Watch.pause) : Watch.pause) else { return .nothing }
                whole = Date()          // also after one that failed, the next waits its turn
                if let source = tabSource, source.hidden {
                    guard let strip = try safariTabs(screen, source) else {
                        missed = 0; sure = 0; return .nothing
                    }
                    verifiedStrip = strip
                } else { try screen.readAll() }
                if away { sure = 0; return .nothing }
            }
            if tabSource != nil {
                let selected: Int?
                if let verifiedStrip { selected = try selectedTab(verifiedStrip) }
                else { selected = try selectionAfterRead() }
                guard !away, sameSelection(selected) else { missed = 0; sure = 0; return .nothing }
            }
            missed = 0
        } catch { missed += 1; sure = 0; return missed > (presses ? 25 : 4) ? .lost("I can't see \(app) any more, so I don't know whether it finished") : .nothing }
        if cancelled { return .nothing }
        if case .there(let n) = until { return strike(n) }
        let done: String?
        var doubt = false
        switch until {
        case .shows(let w): done = Watch.there(w, screen) ? "\(app) now says “\(w.cut(60))”" : nil
        case .number(let w, let side, let limit):
            guard let hit = Figures.read(w, screen.rows, id: mark?.id).hit else {
                if !screen.partial { unseen += 1 }
                sure = 0; return unseen > 30 ? .lost("I can't find \(Watch.called(w)) in \(app) any more, so I stopped waiting for it") : .nothing
            }
            unseen = 0; last = hit.text
            done = Watch.holds(hit.n, side, limit, from: mark?.n) ? "\(Watch.called(w).capital) in \(app) is \(hit.text) now" : nil
        case .changes(let w?):
            let hits = Figures.beside(w, screen.rows, numeric: false)
            guard let now = hits.first(where: { $0.id == mark?.id }) ?? (hits.count == 1 ? hits[0] : nil) else { sure = 0; return .nothing }
            done = now.text == mark?.text ? nil : "“\(w.cut(40))” in \(app) is “\(now.text.cut(60))” now"
        case .changes(nil):
            if screen.partial { sure = 0; return .nothing }
            done = change()
        default:
            if screen.partial, !sees { sure = 0; return .nothing }         // what is missing may only not have been read
            if case .gone(let w) = until { done = Watch.there(w, screen) ? nil : "“\(w.cut(60))” is gone from \(app)" }
            else if let b = screen.row(bar) { last = b.value; done = b.value == "100%" ? "It's done in \(app)" : nil }
            else {
                let near = (Int(last.dropLast()) ?? 100) > 80           // cancelled looks the same
                doubt = !near || last.isEmpty
                done = "The progress bar in \(app) is gone" + (last.isEmpty ? "" : ". It was at \(last)") + (near ? ". That looks finished, but have a look" : ". Please check it")
            }
        }
        sure = done == nil ? 0 : sure + 1           // twice in a row, or a window that is just being drawn anew would count
        guard sure > 1, let done else { return .nothing }
        if doubt, let goal { return .lost("\(done). So I did not go on with “\(goal.cut(60))”") }
        return .happened(done)
    }

    /// Something in the window is different. What moves all the time does not count, and neither does scrolling.
    private func change() -> String? {
        let now = Watch.texts(screen), at = Watch.places(screen)
        looks += 1
        for (id, t) in now where before[id] != nil && before[id] != t { turns[id, default: 0] += 1 }
        before = now
        let both = first.keys.filter { now[$0] != nil && $0 != Int.min }, other = both.filter { first[$0] != now[$0] && turns[$0, default: 0] < 2 }
        let shifted = both.filter { abs((tops[$0] ?? 0) - (at[$0] ?? 0)) > 1 }.count
        if other.isEmpty, shifted * 2 > both.count { first = now; tops = at; return nil }
        guard looks > 3 else { return nil }             // by then it is known what moves by itself
        let title = first[Int.min] != now[Int.min] && turns[Int.min, default: 0] < 2, new = screen.rows.filter { now[$0.id] != nil && first[$0.id] == nil && before[$0.id] != nil }, gone = first.keys.contains { now[$0] == nil }
        guard !other.isEmpty || !new.isEmpty || gone || title else { return nil }
        let says = other.sorted().first.flatMap { now[$0] } ?? new.first.flatMap { now[$0.id] } ?? (title ? now[Int.min] : nil) ?? ""
        return "\(app) has changed" + (says.isEmpty ? "" : ": “\(says.cut(80))”")
    }

    // MARK: the one press

    private var tries = 0
    private func strike(_ name: String) -> News {
        guard Watch.buttons(name, screen.rows).contains(where: \.enabled) else { return .nothing }
        do {
            try screen.readAll()                        // what it means stands around it, and that came up along with it
            guard !away else { return .nothing }
            let hits = Watch.buttons(name, screen.rows).filter(\.enabled)
            guard let r = hits.first else { return .nothing }
            guard hits.count == 1 else { return .lost("There are \(hits.count) called “\(name.cut(40))” in \(app) now, so I pressed none of them") }
            // The yes was for a button of this name and nothing else. With a dialog, a text or a list behind it, it is another question.
            if let why = Gate.risk(Step(["do": "click", "id": r.id]), screen, typed: nil), !(allowed && why == r.name.flat.cut(200)) {
                return .lost("“\(name.cut(40))” is there in \(app) now. I did not press it, because that needs your yes. Say “press \(name.cut(40))”")
            }
            let was = Press(Step(["do": "click", "id": r.id]), r, screen)
            guard !away else { return .nothing }
            guard lock.withLock({ let go = !over; over = true; return go }) else { return .nothing }
            do { try screen.press(r) } catch let t as Trouble {          // it did not happen: something may only be sliding in
                tries += 1
                if tries > 8 { return .lost("“\(name.cut(40))” is there in \(app), but I could not press it: \(t)") }
                lock.withLock { over = dropped }; return .nothing  // a failed press cannot undo Stop
            }
            let end = Date().addingTimeInterval(0.8)
            repeat {
                guard !away, (try? screen.read()) != nil, !away else { return .happened("I pressed “\(name.cut(40))” in \(app)") }          // it closed or went elsewhere
                if let what = was.complaint(screen), Press.bad(what) { return .happened("I pressed “\(name.cut(40))”, and the window says: “\(what)”") }
                if was.moved(screen) { return .happened("I pressed “\(name.cut(40))” in \(app)") }
                Thread.sleep(forTimeInterval: 0.05)
            } while Date() < end
            return .happened("I pressed “\(name.cut(40))” in \(app), but nothing in the window changed")
        } catch let u as Unsure { return .lost("I pressed “\(name.cut(40))”, but \(u). Please check it") }
        catch { return .nothing }
    }
}
extension Watch: Equatable { public static func == (a: Watch, b: Watch) -> Bool { a === b } }

import Foundation

/// A visible count can disprove "done". Only one checked press moving that
/// count past its previous high point can also earn another stretch of work.
struct BatchProgress {
    private static let job = Rule(#"(?i)(?:please )?(?:(?:can|could|would|will) you (?:please )?)?(?:(?:finish|continue|keep) )?(render(?:ing)?|review(?:ing)?|scan(?:ning)?) (?:(another |(?:the )?next )|(?:all (?:of )?)?(?:the )?)([1-9][0-9]{0,7}) (more )?(layer|frame|page|row|file|document)s?(?: in (?:["“]([^"”]+)["”]|([^"“”]+?)))?[.!?]?"#)
    fileprivate enum Count: Equatable { case absent, conflict, item(Int), amount(Int, of: Int? = nil) }

    fileprivate enum Tab: Equatable { case native, standalone, selected(Int) }

    // The in-memory form pause already checks the window, document and expiry.
    // Retain no page text or prior press, and start with a fresh turn budget.
    fileprivate struct Counter: Equatable {
        let id: Int, kind: Kind, group: Int?
    }
    struct Checkpoint {
        fileprivate let tab: Tab?
        fileprivate let high: Int
        fileprivate let known: Bool, afterLaunch: Bool
        fileprivate let starting: Count?
        fileprivate let source: Counter?
    }
    var checkpoint: Checkpoint { Checkpoint(tab: tab, high: high, known: known, afterLaunch: afterLaunch, starting: starting, source: source) }

    private let tab: Tab?
    private let key: Int, bundle: String, url: String, title: String
    private let requestedTitle: String?
    private let afterLaunch: Bool
    private var starting: Count?
    private var total: Int
    private let unit: String, report: Rule, amountFirst: Rule, controls: Set<String>
    private var source: Counter?
    private var current = Count.absent
    private var high = 0, prompted = 0
    private(set) var known = false
    private(set) var last = 0

    init?(_ goal: String, on screen: Screen?, resuming prior: Checkpoint? = nil, afterLaunch: Bool = false) {
        guard goal.count <= 300, let s = screen, !s.isClosed,
              let m = Self.job.full(goal.flat.lowercased()), let action = m[1],
              let number = m[3], let total = Int(number), let unit = m[5] else { return nil }
        let named = m[6] ?? m[7]
        if named != nil && m[2] == nil && m[4] == nil { return nil }
        self.afterLaunch = afterLaunch || prior?.afterLaunch == true
        requestedTitle = named
        key = s.key
        tab = prior == nil ? Self.selectedTab(s) : prior?.tab
        bundle = s.bundle
        url = s.url
        title = s.title
        self.total = total
        self.unit = unit
        let verb = action.hasPrefix("scan") ? "scan" : (action.hasPrefix("render") ? "render" : "review")
        let result = verb == "scan" ? "scanned" : verb + "ed"
        report = Rule(#"\#(result) \#(unit)s? #?([0-9]{1,8})(?:(?: of | */ *)([0-9]{1,8}))?[.!]?"#)
        amountFirst = Rule(#"\#(result) ([0-9]{1,8})(?: of | */ *)([0-9]{1,8}) \#(unit)s?[.!]?"#)
        controls = ["adjust", "advance", "next", "next \(unit)", "\(verb) next \(unit)"]
        source = prior?.source
        let reading = observed(s), first = reading.count
        source = source ?? reading.source
        if first == .absent && source == nil {
            // A placeholder can turn into a counter after the first press.
            // Keep its identity even when the next read is a preview.
            let pending = s.rows.filter { row in
                if row.kind == .progress { return true }
                guard row.kind == .text && !row.isHeading else { return false }
                let label = row.label.flat.lowercased().trimmingCharacters(in: CharacterSet(charactersIn: ".…"))
                return ["ready", "not started", "starting", "preparing", "rendering",
                        "scanning", "reviewing", "processing", "in progress"].contains(label)
            }
            if pending.count == 1, let row = pending.first {
                source = Counter(id: row.id, kind: row.kind, group: row.passageGroup)
            }
        }
        if m[2] != nil || m[4] != nil {
            // Resume at the old target. A new reading cannot turn another
            // three layers into another three on top of earlier work.
            let origin = prior?.starting ?? first
            starting = origin
            if case let .amount(n, _) = origin { self.total += n }
        }
        current = checked(first)
        known = prior?.known == true || current != .absent
        high = prior?.high ?? 0
        if case let .amount(n, _) = current { high = max(high, n) }
    }

    /// A tab's title and even its URL may match the one next to it.
    private static func selectedTab(_ s: Screen) -> Tab? {
        guard s.isBrowser else { return .native }
        let seen = s.tabs
        guard let strip = try? s.readNativeTabs() else { return nil }
        if strip.isEmpty && seen.isEmpty { return .standalone }
        let selected = strip.filter { $0.selected == true }
        guard selected.count == 1, Set(strip.map(\.id)).count == strip.count,
              strip.allSatisfy({ $0.kind == .tab && !$0.web && $0.selected != nil }),
              seen.allSatisfy({ row in strip.contains { $0.id == row.id && $0.selected == row.selected } })
        else { return nil }
        return .selected(selected[0].id)
    }

    /// An explicit app launch may locate a job before any action or
    /// count. A named relative job gets its baseline only upon arrival.
    func canOpen(_ app: String, from s: Screen) -> Bool {
        guard !app.isEmpty, s.key == key, s.bundle == bundle, s.url == url, s.title == title,
              !s.isClosed, !s.partial, s.dialog == nil else { return false }
        if let requestedTitle {
            guard requestedTitle == app.flat.lowercased(), requestedTitle != title.flat.lowercased() else { return false }
            return !s.rows.contains { row in
                let label = row.label.flat.lowercased()
                return report.full(label) != nil || amountFirst.full(label) != nil
            }
        }
        return !known && same(s) && read(s) == .absent
    }

    var oneLeft: Bool { current == .amount(total - 1) && high < total }

    func same(_ s: Screen) -> Bool {
        s.key == key && s.bundle == bundle && s.url == url && s.title == title && !s.isClosed
            && (requestedTitle == nil || requestedTitle == s.title.flat.lowercased())
            && tab != nil && tab == Self.selectedTab(s)
            && (!s.isBrowser || !url.isEmpty && s.currentPage == url)
    }

    private func observed(_ s: Screen) -> (count: Count, source: Counter?) {
        guard same(s) else { return (.conflict, nil) }
        var count = Count.absent, found: Counter?, item: Int?
        for row in s.rows where row.kind == .text || row.kind == .progress {
            let label = row.label.flat.lowercased()
            guard let m = report.full(label) ?? amountFirst.full(label),
                  let value = m[1], let n = Int(value) else { continue }
            if label.contains("#") { item = n; continue }  // A layer ID is not a completed count.
            let here = Counter(id: row.id, kind: row.kind, group: row.passageGroup)
            // An identical line elsewhere (for example in a chat) cannot
            // take over a missing status field, including after Continue.
            guard found == nil, source == nil || source == here,
                  !s.partial, s.dialog == nil else { return (.conflict, nil) }
            found = here
            count = .amount(n, of: m[2].flatMap { Int($0) })
        }
        if found == nil, let item { return (.item(item), nil) }
        return (count, found)
    }

    private func checked(_ value: Count) -> Count {
        if let starting {
            guard case let .amount(origin, capacity) = starting,
                  case let .amount(n, limit) = value, limit == capacity,
                  n >= origin, n <= total, (limit ?? total) >= total else { return .conflict }
            return .amount(n)
        }
        guard case let .amount(n, limit) = value else { return value }
        guard n <= total, (limit ?? total) == total else { return .conflict }
        return .amount(n)
    }

    private func read(_ s: Screen) -> Count { checked(observed(s).count) }

    func unchanged(_ s: Screen) -> Bool {
        if !known { return read(s) == .absent }
        if case .item = current, high == 0, starting == nil { return read(s) == current }
        // Once reached, a redraw below the target cannot reopen the job.
        guard high < total, case let .amount(n, _) = current, n < total else { return false }
        return read(s) == current
    }

    mutating func observe(_ s: Screen, control: String, turn: Int) {
        let old = current
        let reading = observed(s)
        source = source ?? reading.source
        current = checked(reading.count)
        known = known || current != .absent
        if case let .amount(n, _) = current {
            if controls.contains(control), old == .amount(n - 1), n > high { last = turn }
            // A jump earns no turn, but revisiting it cannot count as new work.
            high = max(high, n)
        }
    }

    var gap: String? {
        // Opening an app is not evidence for a batch. A new counter may
        // still appear on the first press in that window.
        guard known || afterLaunch, current != .amount(total) else { return nil }
        if case .item = current { return "The window shows an item number. I couldn't verify how many were finished." }
        guard case let .amount(n, _) = current else {
            return "I couldn't verify a single count for the requested total in the original window."
        }
        return "The window shows \(unit) \(n) of \(total). I couldn't verify the rest."
    }

    mutating func canContinue(after turn: Int, acted: Bool) -> Bool {
        guard last > prompted, current == .amount(high), last == turn || !acted && last == turn - 1 else { return false }
        prompted = last
        return true
    }
}

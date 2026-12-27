import Foundation

/// A visible count can disprove "done". Only one checked press moving that
/// count past its previous high point can also earn another stretch of work.
struct BatchProgress {
    private static let job = Rule(#"(?i)(?:please )?(?:(?:can|could|would|will) you (?:please )?)?(?:(?:finish|continue|keep) )?(render(?:ing)?|review(?:ing)?|scan(?:ning)?) (?:all (?:of )?)?(?:the )?([1-9][0-9]{0,7}) (layer|frame|page|row|file|document)s?[.!]?"#)
    private enum Count: Equatable { case absent, conflict, amount(Int) }

    private let key: Int, bundle: String, url: String, title: String
    private let total: Int, unit: String, report: Rule, controls: Set<String>
    private var current = Count.absent
    private var high = 0, prompted = 0
    private(set) var known = false
    private(set) var last = 0

    init?(_ goal: String, on screen: Screen?) {
        guard goal.count <= 300, let s = screen, !s.partial, !s.isClosed,
              let m = Self.job.full(goal.flat.lowercased()), let action = m[1],
              let number = m[2], let total = Int(number), let unit = m[3] else { return nil }
        key = s.key
        bundle = s.bundle
        url = s.url
        title = s.title
        self.total = total
        self.unit = unit
        let verb = action.hasPrefix("scan") ? "scan" : (action.hasPrefix("render") ? "render" : "review")
        let result = verb == "scan" ? "scanned" : verb + "ed"
        report = Rule(#"\#(result) \#(unit)s? #?([0-9]{1,8})(?:(?: of | */ *)([0-9]{1,8}))?[.!]?"#)
        controls = ["adjust", "advance", "next", "next \(unit)", "\(verb) next \(unit)"]
        current = read(s)
        known = current != .absent
        if case let .amount(n) = current { high = n }
    }

    func same(_ s: Screen) -> Bool {
        s.key == key && s.bundle == bundle && s.url == url && s.title == title && !s.isClosed
            && (!s.isBrowser || !url.isEmpty && s.currentPage == url)
    }

    private func read(_ s: Screen) -> Count {
        guard same(s), !s.partial, s.dialog == nil else { return .absent }
        var count = Count.absent
        for row in s.rows where row.kind == .text || row.kind == .progress {
            guard let m = report.full(row.label.flat.lowercased()), let value = m[1], let n = Int(value) else { continue }
            if n > total { return .conflict }
            if let stated = m[2], Int(stated) != total { return .conflict }
            if count != .absent && count != .amount(n) { return .conflict }
            count = .amount(n)
        }
        return count
    }

    func unchanged(_ s: Screen) -> Bool {
        if !known { return read(s) == .absent }
        guard case let .amount(n) = current, n < total else { return false }
        return read(s) == current
    }

    mutating func observe(_ s: Screen, control: String, turn: Int) {
        let old = current
        current = read(s)
        known = known || current != .absent
        if controls.contains(control), case let .amount(n) = current,
           old == .amount(n - 1), n > high {
            high = n
            last = turn
        }
    }

    var gap: String? {
        guard known, current != .amount(total) else { return nil }
        guard case let .amount(n) = current else {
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

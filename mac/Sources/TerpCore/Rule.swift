import Foundation

/// A regular expression, compiled once, when it is first needed: there are hundreds, and most sentences touch a few. `full` must cover the whole text, `find` may stand anywhere.
public final class Rule: @unchecked Sendable {
    private let pattern: String, options: NSRegularExpression.Options, lock = NSLock()
    private var loose: NSRegularExpression?, tight: NSRegularExpression?

    public init(_ pattern: String, _ options: NSRegularExpression.Options = []) { self.pattern = pattern; self.options = options }

    // Patterns are constants in this package, and the tests go through them.
    private var any: NSRegularExpression {
        lock.lock(); defer { lock.unlock() }
        if let r = loose { return r }
        let r = try! NSRegularExpression(pattern: pattern, options: options)
        loose = r
        return r
    }
    private var whole: NSRegularExpression {
        lock.lock(); defer { lock.unlock() }
        if let r = tight { return r }
        let r = try! NSRegularExpression(pattern: "^(?:" + pattern + ")$", options: options)
        tight = r
        return r
    }

    public struct Match {
        public let range: Range<String.Index>
        public let groups: [String?]
        public subscript(_ i: Int) -> String? { i < groups.count ? groups[i] : nil }
        /// The first group that caught something.
        public var first: String? { groups.dropFirst().compactMap { $0 }.first }
    }

    private static func match(_ r: NSTextCheckingResult, _ s: String) -> Match? {
        guard let range = Range(r.range, in: s) else { return nil }
        return Match(range: range, groups: (0..<r.numberOfRanges).map { i in Range(r.range(at: i), in: s).map { String(s[$0]) } })
    }

    public func full(_ s: String) -> Match? {
        whole.firstMatch(in: s, range: NSRange(s.startIndex..., in: s)).flatMap { Self.match($0, s) }
    }

    public func find(_ s: String) -> Match? {
        any.firstMatch(in: s, range: NSRange(s.startIndex..., in: s)).flatMap { Self.match($0, s) }
    }

    public func all(_ s: String) -> [Match] {
        any.matches(in: s, range: NSRange(s.startIndex..., in: s)).compactMap { Self.match($0, s) }
    }

    public func has(_ s: String) -> Bool { find(s) != nil }

    /// Only at the very beginning, as Python's `match`.
    public func start(_ s: String) -> Match? { find(s).flatMap { $0.range.lowerBound == s.startIndex ? $0 : nil } }

    public func replace(_ s: String, _ with: String) -> String {
        any.stringByReplacingMatches(in: s, range: NSRange(s.startIndex..., in: s), withTemplate: with)
    }

    public func split(_ s: String) -> [String] {
        var out: [String] = [], at = s.startIndex
        for m in all(s) { out.append(String(s[at..<m.range.lowerBound])); at = m.range.upperBound }
        out.append(String(s[at...]))
        return out
    }
}

/// How alike two strings are, 0 to 1: twice what they share, divided by both lengths. The same measure as Python's difflib.
public func alike(_ a: String, _ b: String) -> Double {
    let x = Array(a), y = Array(b)
    if x.isEmpty && y.isEmpty { return 1 }
    func shared(_ a0: Int, _ a1: Int, _ b0: Int, _ b1: Int) -> Int {
        var best = 0, ai = a0, bi = b0
        var run = [Int](repeating: 0, count: b1 - b0 + 1)
        guard a0 < a1, b0 < b1 else { return 0 }
        for i in a0..<a1 {
            var before = 0
            for j in b0..<b1 {
                let old = run[j - b0 + 1]
                run[j - b0 + 1] = x[i] == y[j] ? before + 1 : 0
                if run[j - b0 + 1] > best { best = run[j - b0 + 1]; ai = i - best + 1; bi = j - best + 1 }
                before = old
            }
        }
        return best == 0 ? 0 : best + shared(a0, ai, b0, bi) + shared(ai + best, a1, bi + best, b1)
    }
    return 2 * Double(shared(0, x.count, 0, y.count)) / Double(x.count + y.count)
}

public extension String {
    /// One line, no doubled spaces.
    var flat: String { split(whereSeparator: \.isWhitespace).joined(separator: " ") }
    func cut(_ n: Int) -> String { count > n ? String(prefix(n - 1)).trimmingCharacters(in: .whitespaces) + "…" : self }
    /// The string as JSON, quotes included. Everything that comes off the screen reaches a model this way.
    var json: String {
        (try? JSONSerialization.data(withJSONObject: self, options: [.fragmentsAllowed, .withoutEscapingSlashes])).flatMap { String(data: $0, encoding: .utf8) } ?? "\"\""
    }
    var capital: String { prefix(1).uppercased() + dropFirst() }
}

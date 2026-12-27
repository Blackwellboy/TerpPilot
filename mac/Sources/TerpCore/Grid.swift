import CoreGraphics
import Foundation

/// Nine numbered squares over a window that shows no buttons. A number goes into its square, and "click" presses the middle.
/// Only places and words. The pressing is in Pilot.swift, and goes through the same gate as everything else.
public struct Grid: Equatable, Sendable {
    /// The squares that were gone into, the whole window first.
    private(set) var path: [CGRect]
    init(_ window: CGRect) { path = [window] }
    /// Points. In less than that no number can be read, and no mouse needs it finer.
    static let small: CGFloat = 9

    var now: CGRect { path.last ?? .zero }
    var middle: CGPoint { CGPoint(x: now.midX, y: now.midY) }
    private static func parts(_ r: CGRect) -> Bool { min(r.width, r.height) / 3 >= small }
    /// What is drawn: nine squares, or the last one alone.
    var cells: [CGRect] { Self.parts(now) ? (1...9).map { Self.cell(now, $0) } : [now] }
    /// One of the nine, counted like the keys of a phone.
    static func cell(_ r: CGRect, _ k: Int) -> CGRect {
        let w = r.width / 3, h = r.height / 3
        return CGRect(x: r.minX + CGFloat((k - 1) % 3) * w, y: r.minY + CGFloat((k - 1) / 3) * h, width: w, height: h)
    }
    /// "42": the second square in the fourth. False if that would be too small to see; then nothing changes.
    mutating func into(_ way: [Int]) -> Bool {
        var r = now
        for k in way { guard (1...9).contains(k), Self.parts(r) else { return false }; r = Self.cell(r, k) }
        if !way.isEmpty { path.append(r) }
        return true
    }
    /// One step back. False if this is the whole window already.
    mutating func back() -> Bool { guard path.count > 1 else { return false }; path.removeLast(); return true }

    /// What one says while it is up. The way is the squares to go into first; how is click, double, right or hover, as the step "point" has it.
    enum Said: Equatable { case into([Int]), press([Int], String), back }
}

extension Reflexes {
    static let gridding = Rule(#"(?:show|put|turn on|give)(?: me)?(?: up)? (?:the |a )?(?:mouse )?grid(?: on| again| here)?|(?:the )?mouse grid"#)
    static let ungrid = #"(?:hide|remove|clear|turn off|get rid of|take away|close)(?: the| that| this)? (?:mouse )?grid|(?:grid|numbers) off|(?:turn off|take away) (?:the )?numbers"#

    private static let how = #"(right ?click|secondary click|double ?(?:click|tap)|hover|mouse over|move the mouse|click|press|tap|hit)"#
    private static func way(_ verb: String) -> String { verb.hasPrefix("right") || verb.hasPrefix("secondary") ? "right" : verb.hasPrefix("double") ? "double" : verb == "hover" || verb.contains("mouse") ? "hover" : "click" }
    private static let there = "(?: (?:on )?(?:it|this|that|here|there|in there|the middle))?"
    private static let presses = Rule(how + there + #"(?: (?:(?:on|over|at|in|to) )?(?:the )?(?:(?:number|square|cell|box) )?([a-z0-9 ]+))?"#)
    private static let after = Rule(#"([a-z0-9 ]+?)( and then| and| then)? "# + how + there)
    private static let goes = Rule(#"(?:(?:go|zoom|move)(?: in)? (?:to|into|in|on) |zoom |into |in |on )?(?:the )?(?:(?:number|square|cell|box) )?([a-z0-9 ]+)"#)
    private static let steps = Rule(#"(?:go )?back(?: (?:out|one|(?:one|a) step))?|zoom (?:back )?out|(?:go )?(?:one|a) step back|bigger"#)
    private static let sounds = ["to": 2, "too": 2, "for": 4, "won": 1, "ate": 8]

    /// "Four two", "42" and "forty two" are the same two squares. A zero is none.
    static func squares(_ text: String) -> [Int]? {
        let t = text.split(separator: " ").map(String.init)
        var out = "", i = 0
        while i < t.count {
            if t[i].allSatisfy({ $0.isASCII && $0.isNumber }) { out += t[i]; i += 1 }
            else if ["half", "halfway", "max", "full", "hundred"].contains(t[i]) { return nil }
            else if i + 1 < t.count, let n = number(t[i] + " " + t[i + 1]) { out += String(n); i += 2 }
            else if let n = number(t[i]) { out += String(n); i += 1 }
            else { return nil }
        }
        let all = out.compactMap(\.wholeNumberValue)
        return (1...6).contains(all.count) && !all.contains(0) ? all : nil
    }
    /// What these words mean while the grid is up, or nothing. All of them have to be understood.
    static func onGrid(_ text: String) -> Grid.Said? {
        guard !Words.against.contains(Words.clean(text).first ?? "") else { return nil }
        let t = plain(text)
        if steps.full(t) != nil { return .back }
        if let n = sounds[t] { return .into([n]) }
        if let m = presses.full(t), let v = m[1] {
            guard let to = m[2] else { return .press([], way(v)) }
            if let s = squares(to) { return .press(s, way(v)) }
        }
        // "One click" is no first square.
        if let m = after.full(t), let to = m[1], let v = m[3], m[2] != nil || !["one", "1"].contains(to), let s = squares(to) { return .press(s, way(v)) }
        return goes.full(t)?[1].flatMap(squares).map { .into($0) }
    }

    // MARK: more than a click, by number

    /// While numbers are up: "right-click 5", "type hello into 7". Which one is counted from 0.
    enum Deed: Equatable { case mouse(Int, String), fill(Int, String) }
    private static let other = Rule(#"(right ?click|secondary click|double ?(?:click|tap)|hover|mouse over|move the mouse)(?: (?:on|over|at|to))? (.+)"#)
    private static let which = #"(?:the )?(?:(?:number|box|field) )?(\d{1,3}|[a-z]+(?:[ -][a-z]+)?)"#
    private static let lead = #"\W*(?:(?:please|now|and|then|ok|okay|hey|terp|just|can you|could you),? )*"#
    private static let writes = Rule(lead + #"(type|write|enter|put|choose|select|pick) (.+?),? (?:in|into|in to) "# + which + #"\W*(?:please\W*)?"#, .caseInsensitive)
    private static let sets = Rule(lead + "(?:set|change|fill|fill in) " + which + #" (?:to|with) (.+?)[\s.]*"#, .caseInsensitive)
    // "Write a poem into 7": those are not the words themselves.
    private static let described = Rule(#"^(?:an?|some|something|the|my|me|about)\b"#, .caseInsensitive)

    static func deed(_ text: String, of n: Int) -> Deed? {
        guard n > 0, !Words.against.contains(Words.clean(text).first ?? "") else { return nil }
        if let m = other.full(plain(text)), let v = m[1], let i = m[2].flatMap({ pick($0, of: n, sure: true) }) { return .mouse(i, way(v)) }
        func fill(_ at: String?, _ what: String?) -> Deed? {
            guard let at = at.map(Words.joined), !["half", "halfway", "max", "full", "hundred", "a hundred"].contains(at), let i = number(at), (1...n).contains(i) else { return nil }
            let v = (what ?? "").trimmingCharacters(in: CharacterSet(charactersIn: " \"“”"))
            return v.isEmpty || itself.contains(Words.joined(v)) ? nil : .fill(i - 1, v)
        }
        let t = text.flat
        if let m = writes.full(t) {
            if ["write", "put"].contains(m[1]?.lowercased() ?? ""), described.has(m[2] ?? "") { return nil }
            return fill(m[3], m[2])
        }
        return sets.full(t).flatMap { fill($0[1], $0[2]) }
    }
}

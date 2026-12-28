import Foundation

/// Sums as they are spoken: "12 times 17 plus 3", "15 percent of 80", "the square root of 2". Nothing unless every word of it belongs to the sum.
enum QuickSums {
    // MARK: numbers

    private static let small: [String: Int] = Dictionary(uniqueKeysWithValues: "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(separator: " ").enumerated().map { (String($1), $0) })
    private static let tens: [String: Int] = Dictionary(uniqueKeysWithValues: "twenty thirty forty fifty sixty seventy eighty ninety".split(separator: " ").enumerated().map { (String($1), 10 * ($0 + 2)) })
    private static let scales: [String: Decimal] = ["thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000]
    fileprivate static let posix = Locale(identifier: "en_US_POSIX")

    static func isNumber(_ word: String) -> Bool { digits(word) || small[word] != nil || tens[word] != nil }
    static func digits(_ s: String) -> Bool { !s.isEmpty && s.count < 16 && s.allSatisfy { $0.isASCII && $0.isNumber } }

    /// The number that begins at word `i`, and where it ends. "five six" is not one number, so it ends after the five.
    static func number(_ w: [String], _ i: Int = 0) -> (value: Decimal, end: Int)? {
        guard i < w.count else { return nil }
        var j = i, value = Decimal(0), fraction = false, scaled = false
        if digits(w[j]) {
            value = Decimal(string: w[j], locale: posix) ?? 0; j += 1
        } else if w[j] == "point" {
            guard decimals(w, j) != nil else { return nil }
        } else if let (v, end) = words(w, j) { value = v; j = end; scaled = ["hundred", "thousand", "million", "billion"].contains(w[end - 1]) } else { return nil }
        if j < w.count, w[j] == "point" {
            guard let (d, end) = decimals(w, j) else { return nil }
            value += d; j = end; fraction = true; scaled = false
        }
        if j < w.count, !scaled, let s = w[j] == "hundred" ? Decimal(100) : scales[w[j]] { value *= s; j += 1; scaled = true }
        if !fraction, !scaled, j + 2 < w.count, w[j] == "and", w[j + 1] == "a", let part = ["half": Decimal(5) / 10, "quarter": Decimal(25) / 100][w[j + 2]] { value += part; j += 3 }
        return (value, j)
    }
    static func whole(_ w: [String], _ i: Int = 0) -> (value: Int, end: Int)? {
        guard let (v, end) = number(w, i), v == rounded(v, 0), abs(v) < 1_000_000_000 else { return nil }
        return (NSDecimalNumber(decimal: v).intValue, end)
    }
    static func whole(_ text: String) -> Int? {
        let w = text.split(separator: " ").map(String.init)
        return whole(w).flatMap { $0.end == w.count ? $0.value : nil }
    }

    /// "point one four" and "point 14".
    private static func decimals(_ w: [String], _ i: Int) -> (Decimal, Int)? {
        var j = i + 1, s = ""
        if j < w.count, digits(w[j]) { s = w[j]; j += 1 } else { while j < w.count, let d = small[w[j]], d < 10, s.count < 15 { s += String(d); j += 1 } }
        return s.isEmpty ? nil : Decimal(string: "0." + s, locale: posix).map { ($0, j) }
    }

    private enum Last { case none, unit, tens, hundred, scale }
    private static func words(_ w: [String], _ i: Int) -> (Decimal, Int)? {
        var total = Decimal(0), group = 0, last = Last.none, j = i, limit = Decimal(1_000_000_000_000)
        if w[i] == "a" || w[i] == "an" {
            guard i + 1 < w.count, w[i + 1] == "hundred" || scales[w[i + 1]] != nil else { return nil }
            group = 1; last = .unit; j += 1
        }
        while j < w.count {
            let x = w[j]
            if x == "and" {
                guard last == .hundred || last == .scale, j + 1 < w.count, (small[w[j + 1]] ?? tens[w[j + 1]] ?? 0) > 0 else { break }
                j += 1; continue
            }
            if let n = small[x] {
                if n == 0 { if last == .none { return (0, j + 1) }; break }
                guard last == .none || last == .hundred || last == .scale || last == .tens && n < 10 else { break }
                group += n; last = .unit
            } else if let n = tens[x] {
                guard last == .none || last == .hundred || last == .scale else { break }
                group += n; last = .tens
            } else if x == "hundred" {
                guard last == .unit || last == .tens, group > 0, group < 100 else { break }
                group *= 100; last = .hundred
            } else if let s = scales[x] {
                guard group > 0, s < limit else { break }
                total += Decimal(group) * s; group = 0; limit = s; last = .scale
            } else { break }
            j += 1
        }
        return last == .none ? nil : (total + Decimal(group), j)
    }

    // MARK: saying one

    static func rounded(_ v: Decimal, _ places: Int) -> Decimal { var a = v, b = Decimal(); NSDecimalRound(&b, &a, places, .plain); return b }

    /// "1,234.5", and whether that is all of it. Nothing for what nobody can listen to.
    static func said(_ v: Decimal, places: Int = 2, german: Bool = false) -> (text: String, exact: Bool)? {
        guard !v.isNaN, abs(v) < 1_000_000_000_000_000 else { return nil }
        let clean = rounded(v, 20), size = abs(clean)          // a third times three is one
        var out = rounded(clean, 4), exact = out == clean
        if places < 2, exact, out != rounded(clean, places) { exact = false }
        if !exact {
            guard size >= Decimal(1) / 1000 else { return nil }
            out = rounded(clean, size >= 1 || places < 2 ? places : size >= Decimal(1) / 10 ? 3 : size >= Decimal(1) / 100 ? 4 : 5)
        }
        let s = NSDecimalNumber(decimal: abs(out)).description(withLocale: posix).split(separator: ".").map(String.init)
        guard let front = s.first else { return nil }
        var t = ""
        let sep = german ? "." : ","
        for (n, c) in front.enumerated() {
            if n > 0, (front.count - n) % 3 == 0, !german || front.count >= 5 { t += sep }
            t.append(c)
        }
        if s.count > 1 { t += (german ? "," : ".") + s[1] }
        return (out < 0 ? "minus " + t : t, exact)
    }

    // MARK: sums

    private struct No: Error {}
    private struct ByZero: Error {}

    private static let share = Rule(#"(?:what )?percent(?:age)? of (.+) is (.+)"#), share2 = Rule(#"(.+) is what percent(?:age)? of (.+)"#)
    private static let signs = Rule(#"\b(?:plus|minus|times|multiplied|divided|percent|percentage|squared|cubed|power|root|half|third|thirds|quarter|quarters|slash)\b"#)

    /// `said` is without "what is".
    static func answer(_ said: String, tongue: Tongue = .en) -> String? {
        guard signs.has(said) else { return nil }
        let de = tongue == .de
        func plain(_ t: String?) -> Decimal? { let w = (t ?? "").split(separator: " ").map(String.init); return number(w).flatMap { $0.end == w.count ? $0.value : nil } }
        if let m = share.full(said) ?? share2.full(said) {
            let first = said.hasPrefix("what") || said.hasPrefix("percent")
            guard let all = plain(first ? m[1] : m[2]), let part = plain(first ? m[2] : m[1]), all > 0 else { return nil }
            return Self.said(part / all * 100, german: de).map {
                de ? ($0.exact ? "Das sind " : "Das sind ungefähr ") + $0.text + " Prozent."
                   : ($0.exact ? "That's " : "That's about ") + $0.text + " percent."
            }
        }
        do {
            let w = said.split(separator: " ").map(String.init)
            guard let r = Self.said(try value(w), german: de) else { return nil }
            return de ? (r.exact ? "Das ist " : "Das ist ungefähr ") + r.text + "."
                      : (r.exact ? "That's " : "That's about ") + r.text + "."
        } catch is ByZero { return de ? "Man kann nicht durch null teilen." : "You can't divide by zero." } catch { return nil }
    }

    private static func value(_ w: [String]) throws -> Decimal {
        // "80 plus 15 percent" means 15 percent of the 80. In anything longer it is not clear of what.
        if w.last == "percent", let (a, i) = number(w), i < w.count, ["plus", "minus"].contains(w[i]), let (p, end) = number(w, i + 1), end == w.count - 1 {
            let part: Decimal = a * p / 100
            return w[i] == "plus" ? a + part : a - part
        }
        if let (p, i) = number(w), i + 2 < w.count, w[i] == "percent", w[i + 1] == "off", let (a, end) = number(w, i + 2), end == w.count { return a * (1 - p / 100) }
        var p = Parser(w: w)
        let v = try p.sum()
        guard p.i == w.count, p.did else { throw No() }
        return v
    }

    private struct Parser {
        let w: [String]; var i = 0, did = false, depth = 0
        init(w: [String]) { self.w = w }

        private mutating func take(_ phrase: String...) -> Bool {
            for p in phrase {
                let x = p.split(separator: " ").map(String.init)
                if i + x.count <= w.count, Array(w[i..<(i + x.count)]) == x { i += x.count; return true }
            }
            return false
        }
        private func checked(_ v: Decimal) throws -> Decimal { if v.isNaN || abs(v) > Decimal(sign: .plus, exponent: 30, significand: 1) { throw No() }; return v }

        mutating func sum() throws -> Decimal {
            var v = try product()
            while i < w.count {
                if take("plus") { v = try checked(v + product()) } else if take("minus") { v = try checked(v - product()) } else { break }
                did = true
            }
            return v
        }
        private mutating func product() throws -> Decimal {
            var v = try signed()
            while i < w.count {
                if take("times", "multiplied by") { v = try checked(v * signed()) }
                else if take("divided by") { let d = try signed(); if d == 0 { throw ByZero() }; v = try checked(v / d) } else { break }
                did = true
            }
            return v
        }
        private mutating func signed() throws -> Decimal {
            guard take("minus", "negative") else { return try power() }
            let at = i, v = try power()
            if w[at..<i].contains(where: { ["squared", "cubed", "power"].contains($0) }) { throw No() }          // is "minus two squared" four or minus four?
            return -v
        }
        private mutating func power() throws -> Decimal {
            let at = i, v = try part(), shared = w[at..<i].contains("of")          // half of "ten squared" or "half of ten" squared?
            var n: Int?
            if take("squared") { n = 2 } else if take("cubed") { n = 3 } else if take("to the power of") {
                guard let (e, end) = QuickSums.whole(w, i), end >= w.count || !["squared", "cubed", "to", "percent"].contains(w[end]) else { throw No() }
                n = e; i = end
            }
            guard let n else { return v }
            guard n <= 200, v != 0 || n > 0, !shared else { throw No() }
            did = true
            var r = Decimal(1)
            for _ in 0..<n { r = try checked(r * v) }
            return r
        }
        private mutating func part() throws -> Decimal {
            depth += 1; defer { depth -= 1 }
            guard depth < 6 else { throw No() }
            if take("the square root of", "square root of") {
                let v = try part(); did = true
                guard v >= 0, v < 1_000_000_000_000 else { throw No() }
                let r = NSDecimalNumber(decimal: v).doubleValue.squareRoot()
                guard let d = Decimal(string: String(format: "%.8f", r), locale: QuickSums.posix) else { throw No() }
                return QuickSums.rounded(d, 4) * QuickSums.rounded(d, 4) == v ? QuickSums.rounded(d, 4) : d
            }
            if take("a half of", "one half of", "half of") { did = true; return try part() / 2 }
            if take("a third of", "one third of") { did = true; return try part() / 3 }
            if take("two thirds of") { did = true; return try part() * 2 / 3 }
            if take("a quarter of", "one quarter of") { did = true; return try part() / 4 }
            if take("three quarters of") { did = true; return try part() * 3 / 4 }
            guard let (v, end) = QuickSums.number(w, i) else { throw No() }
            i = end
            if take("percent of") { did = true; return try part() * v / 100 }
            if take("slash") {
                guard let (d, e) = QuickSums.number(w, i), d > 0 else { throw No() }
                i = e
                guard take("of") else { throw No() }
                did = true; return try part() * v / d
            }
            return v
        }
    }
}

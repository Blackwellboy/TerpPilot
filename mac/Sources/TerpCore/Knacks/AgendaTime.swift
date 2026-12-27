import Foundation

/// Clock times in the user's own words, without a model: "at half past six", "every weekday at a quarter to nine", "on March 3 at noon". The Mac's `when.py`.
///
/// It is read word by word. Whatever is not all about time gives nothing, and the brain takes it.
enum AgendaTime {
    static let days = "monday tuesday wednesday thursday friday saturday sunday".split(separator: " ").map(String.init)
    static let months = "january february march april may june july august september october november december".split(separator: " ").map(String.init)
    static let spans: [String: [Int]] = ["daily": [0, 1, 2, 3, 4, 5, 6], "weekdays": [0, 1, 2, 3, 4], "weekends": [5, 6]]
    private static let firsts = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(separator: " ").map(String.init)
    private static let parts: Set<String> = ["morning", "afternoon", "evening", "night"]

    struct Time: Equatable {
        var h: Int, m: Int
        /// Which half of the day was said: "am", "pm", "morning", "afternoon", "evening", "night", "midnight" or "".
        var part = ""
        /// The hour can only be one.
        var sure = false
        /// The word in front: "at", "around", "for" or "".
        var lead = "", noon = false, oclock = false
        /// "This morning" and "tonight" also say which day.
        var today = false
    }
    enum Day: Equatable { case near(Int), week(Int), date(Int, Int?, Int?), after(Int) }
    struct When: Equatable {
        var time: Time?, day: Day?, every: [Int]?, often: Int?
        /// "Tomorrow morning", "every evening".
        var of = ""
    }

    /// "7 a.m." and "6:45pm" as they are read here.
    static func tokens(_ text: String) -> [String] {
        var out: [String] = []
        for w in text.split(separator: " ").map(String.init) {
            if (w == "m" || w == "m's"), let a = out.last, ["a", "p"].contains(a), out.count > 1, isNumber(out[out.count - 2]) { out[out.count - 1] = a + "m"; continue }
            if w.count > 2, w.hasSuffix("am") || w.hasSuffix("pm"), Int(w.dropLast(2)) != nil { out += [String(w.dropLast(2)), String(w.suffix(2))]; continue }
            out.append(w)
        }
        return out
    }
    private static func isNumber(_ w: String) -> Bool { w == "o'clock" || w == "clock" || number(w) != nil }
    /// Digits or a word, and never "half" or "max".
    private static func number(_ w: String) -> Int? { Int(w) != nil || !["max", "full", "half", "halfway", "hundred"].contains(w) ? Reflexes.number(w) : nil }

    // MARK: reading

    /// The day and the time in these words, if they are nothing else. `tail`: at the end of what it is about, where a bare number is no time, and "for four" is one only for an alarm.
    static func read(_ t: [String], tail: String = "") -> When? {
        var got = When(), i = 0
        guard !t.isEmpty else { return nil }
        while i < t.count {
            if got.often == nil, let (n, j) = often(t, i) { got.often = n; i = j; continue }
            if got.every == nil, let (d, of, j) = every(t, i) { got.every = d; if !of.isEmpty { got.of = of }; i = j; continue }
            if got.day == nil, let (d, of, j) = day(t, i) { got.day = d; if !of.isEmpty { got.of = of }; i = j; continue }
            if got.time == nil, let (x, j) = time(t, i), tail.isEmpty || x.noon || x.oclock || !x.part.isEmpty || !x.lead.isEmpty && (x.lead != "for" || tail == "alarm") { got.time = x; i = j; continue }
            return nil
        }
        let kinds = [got.often != nil, got.every != nil, got.day != nil].filter { $0 }.count
        return kinds < 2 && !(got.often != nil && got.time != nil) ? got : nil
    }

    private static func often(_ t: [String], _ i: Int) -> (Int, Int)? {
        guard t[i] == "every", i + 1 < t.count else { return nil }
        let rest = Array(t[(i + 1)...])
        if rest.starts(with: ["half", "an", "hour"]) { return (30, i + 4) }
        if rest.starts(with: ["half", "hour"]) { return (30, i + 3) }
        for k in 0...2 where k < rest.count {
            guard let unit = ["minute": 1, "minutes": 1, "hour": 60, "hours": 60][rest[k]] else { continue }
            guard let n = k == 0 ? 1 : k == 1 ? number(rest[0]) : Reflexes.number(rest[0] + " " + rest[1]), n > 0 else { return nil }
            return (n * unit, i + k + 2)
        }
        return nil
    }

    private static func ofDay(_ t: [String], _ i: Int) -> (String, Int) {
        if i < t.count, parts.contains(t[i]) { return (t[i], i + 1) }
        if i + 2 < t.count, t[i] == "in", t[i + 1] == "the", parts.contains(t[i + 2]) { return (t[i + 2], i + 3) }
        return ("", i)
    }

    private static func every(_ t: [String], _ i: Int) -> ([Int], String, Int)? {
        func at(_ k: Int) -> String { k < t.count ? t[k] : "" }
        func done(_ d: [Int], _ j: Int) -> ([Int], String, Int) { let (of, k) = ofDay(t, j); return (d, of, k) }
        var j = i
        let each = ["every", "each"].contains(at(i))
        if ["everyday", "daily"].contains(at(i)) { return done(spans["daily"]!, i + 1) }
        if each {
            if at(i + 1) == "single", at(i + 2) == "day" { return done(spans["daily"]!, i + 3) }
            if at(i + 1) == "day" { return done(spans["daily"]!, i + 2) }
            if parts.contains(at(i + 1)) { return (spans["daily"]!, at(i + 1), i + 2) }
            if at(i + 1) == "work", at(i + 2) == "day" { return done(spans["weekdays"]!, i + 3) }
        }
        if each || at(i) == "on" || at(i) == "all" || at(i) == "from" { j += 1 }
        if ["weekday", "weekdays", "workday", "workdays"].contains(at(j)) { return done(spans["weekdays"]!, j + 1) }
        if ["weekend", "weekends"].contains(at(j)) { return done(spans["weekends"]!, j + 1) }
        // "Every Monday and Thursday", "on Tuesdays", "Monday to Friday"
        func name(_ k: Int) -> (Int, Bool)? { let w = at(k); if let n = days.firstIndex(of: w) { return (n, false) }; return w.hasSuffix("s") ? days.firstIndex(of: String(w.dropLast())).map { ($0, true) } : nil }
        guard let first = name(j) else { return nil }
        if ["to", "through", "till", "until"].contains(at(j + 1)), let last = name(j + 2), last.0 != first.0 {
            return done((0...6).map { (first.0 + $0) % 7 }.prefix { $0 != (last.0 + 1) % 7 }.sorted(), j + 3)
        }
        guard each || first.1 else { return nil }          // "on Monday" is one day
        var all: Set<Int> = [first.0]
        j += 1
        while true {
            var k = j
            while ["and", "on", "every", "each"].contains(at(k)) { k += 1 }
            guard let n = name(k) else { break }
            all.insert(n.0); j = k + 1
        }
        return done(all.sorted(), j)
    }

    private static func ordinal(_ t: [String], _ i: Int) -> (Int, Int)? {
        guard i < t.count else { return nil }
        let w = t[i]
        if let n = firsts.firstIndex(of: w) { return (n + 1, i + 1) }
        if w == "thirtieth" { return (30, i + 1) }
        if let ten = ["twenty": 20, "thirty": 30][w], i + 1 < t.count, let n = firsts.prefix(9).firstIndex(of: t[i + 1]), ten + n + 1 < 32 { return (ten + n + 1, i + 2) }
        let digits = ["st", "nd", "rd", "th"].contains(String(w.suffix(2))) ? String(w.dropLast(2)) : w
        return digits.count < 3 ? Int(digits).flatMap { (1...31).contains($0) ? ($0, i + 1) : nil } : nil
    }

    private static func day(_ t: [String], _ i: Int) -> (Day, String, Int)? {
        func at(_ k: Int) -> String { k < t.count ? t[k] : "" }
        func done(_ d: Day, _ j: Int) -> (Day, String, Int) { let (of, k) = ofDay(t, j); return (d, of, k) }
        if t[i...].starts(with: ["the", "day", "after", "tomorrow"]) { return done(.near(2), i + 4) }
        if at(i) == "today" { return done(.near(0), i + 1) }
        if at(i) == "tomorrow" { return done(.near(1), i + 1) }
        if at(i) == "tonight" { return (.near(0), "night", i + 1) }
        if at(i) == "this", ["morning", "afternoon", "evening"].contains(at(i + 1)) { return (.near(0), at(i + 1), i + 2) }
        if at(i) == "in" {
            for k in 1...2 {
                guard let unit = ["day": 1, "days": 1, "week": 7, "weeks": 7][at(i + k + 1)] else { continue }
                guard let n = k == 2 ? Reflexes.number(at(i + 1) + " " + at(i + 2)) : at(i + 1) == "a" ? 1 : number(at(i + 1)), n > 0 else { return nil }
                return (.after(n * unit), "", i + k + 2)
            }
            return nil
        }
        var j = i
        let on = at(j) == "on"; if on { j += 1 }
        if let n = days.firstIndex(of: at(at(j) == "this" ? j + 1 : j)) { return done(.week(n), at(j) == "this" ? j + 2 : j + 1) }
        let the = at(j) == "the"; if the { j += 1 }
        var hit: (d: Int, month: Int, j: Int)?
        if let m = months.firstIndex(of: at(j)), let (d, k) = ordinal(t, at(j + 1) == "the" ? j + 2 : j + 1) { hit = (d, m + 1, k) }
        else if let (d, k) = ordinal(t, j) {
            if let m = months.firstIndex(of: at(at(k) == "of" ? k + 1 : k)) { hit = (d, m + 1, at(k) == "of" ? k + 2 : k + 1) }
            else if on, the { return (.date(d, nil, nil), "", k) }
        }
        guard let hit else { return nil }
        if at(hit.j).count == 4, let y = Int(at(hit.j)), (2020...2099).contains(y), !["am", "pm"].contains(at(hit.j + 1)) { return (.date(hit.d, hit.month, y), "", hit.j + 1) }
        return (.date(hit.d, hit.month, nil), "", hit.j)
    }

    private static func hour(_ w: String) -> Int? { w.allSatisfy(\.isNumber) ? (w.count < 3 ? Int(w) : nil) : number(w).flatMap { (1...12).contains($0) ? $0 : nil } }
    private static func minute(_ t: [String], _ i: Int) -> (Int, Int)? {
        guard i < t.count else { return nil }
        if ["oh", "o"].contains(t[i]) { return i + 1 < t.count ? number(t[i + 1]).flatMap { (1...9).contains($0) ? ($0, i + 2) : nil } : nil }
        if t[i].allSatisfy(\.isNumber) { return t[i].count == 2 ? Int(t[i]).flatMap { $0 < 60 ? ($0, i + 1) : nil } : nil }
        if i + 1 < t.count, let n = Reflexes.number(t[i] + " " + t[i + 1]), n < 60 { return (n, i + 2) }
        return number(t[i]).flatMap { (10...59).contains($0) ? ($0, i + 1) : nil }
    }

    static func time(_ t: [String], _ i: Int) -> (Time, Int)? {
        func at(_ k: Int) -> String { k < t.count ? t[k] : "" }
        var j = i, out: Time?
        let lead = ["at", "around", "for"].contains(at(i)) ? at(i) : ""
        if !lead.isEmpty { j += 1 }
        if at(j) == "midnight" { return (Time(h: 0, m: 0, part: "midnight", sure: true, lead: lead, noon: true), j + 1) }
        if ["noon", "midday"].contains(at(j)) { return (Time(h: 12, m: 0, sure: true, lead: lead, noon: true), j + 1) }
        // "Half past six", "a quarter to seven", "ten minutes after eight"
        var k = j, off: Int?
        if at(k) == "half" { off = 30; k += 1 } else if at(k) == "quarter" { off = 15; k += 1 } else if at(k) == "a", at(k + 1) == "quarter" { off = 15; k += 2 }
        else if let n = Reflexes.number(at(k) + " " + at(k + 1)), n < 60 { off = n; k += 2 } else if let n = number(at(k)), (1...59).contains(n) { off = n; k += 1 }
        if let off, off > 0 {
            if ["minutes", "minute"].contains(at(k)) { k += 1 }
            let way = at(k), past = ["past", "after"].contains(way)
            if past || ["to", "till", "before", "of"].contains(way) && at(j) != "half", let h = hour(at(k + 1)), h <= 12, h > 0 { out = past ? Time(h: h, m: off) : Time(h: h > 1 ? h - 1 : 12, m: 60 - off); j = k + 2 }
        }
        if out == nil {
            if let h = hour(at(j)), h < 24 {
                if let (m, k) = minute(t, j + 1) { out = Time(h: h, m: m, sure: h > 12 || h == 0 || at(j).hasPrefix("0")); j = k } else { out = Time(h: h, m: 0, sure: h > 12 || h == 0); j += 1 }
            } else if (3...4).contains(at(j).count), at(j).allSatisfy(\.isNumber), let h = Int(at(j).dropLast(2)), let m = Int(at(j).suffix(2)), h < 24, m < 60 { out = Time(h: h, m: m, sure: h > 12 || h == 0 || at(j).hasPrefix("0")); j += 1 }
        }
        guard var x = out else { return nil }
        x.lead = lead
        if at(j) == "o'clock" || at(j) == "oclock" { x.oclock = true; j += 1 } else if at(j) == "o", at(j + 1) == "clock" { x.oclock = true; j += 2 }
        if x.oclock, x.h > 12 { return nil }
        if ["am", "pm"].contains(at(j)) { x.part = at(j); j += 1 }
        if at(j) == "in", at(j + 1) == "the", ["morning", "afternoon", "evening"].contains(at(j + 2)) { if x.part.isEmpty { x.part = at(j + 2) }; j += 3 }
        else if at(j) == "at", at(j + 1) == "night" { if x.part.isEmpty { x.part = "night" }; j += 2 }
        else if at(j) == "tonight" { if x.part.isEmpty { x.part = "night" }; x.today = true; j += 1 }
        else if at(j) == "this", ["morning", "afternoon", "evening"].contains(at(j + 1)) { if x.part.isEmpty { x.part = at(j + 1) }; x.today = true; j += 2 }
        return (x, j)
    }

    // MARK: what is meant

    /// Nobody said which half of the day: what people mean by it on some other day.
    private static func usual(_ h: Int, _ alarm: Bool) -> Int { h == 12 || h < 12 && h >= (alarm ? 4 : 7) ? h : h + 12 }
    /// The moment on the wall clock. On the night that has no 2:30 it is the one after the jump.
    static func stamp(_ day: Date, _ h: Int, _ m: Int, _ cal: Calendar) -> Date? {
        var c = cal.dateComponents([.year, .month, .day], from: day); c.hour = h; c.minute = m
        return cal.date(from: c)
    }
    static func plus(_ n: Int, _ day: Date, _ cal: Calendar) -> Date { cal.date(byAdding: .day, value: n, to: day) ?? day.addingTimeInterval(Double(n) * 86400) }
    /// Monday is 0.
    static func weekday(_ d: Date, _ cal: Calendar) -> Int { (cal.component(.weekday, from: d) + 5) % 7 }
    static func iso(_ d: Date, _ cal: Calendar) -> String { let c = cal.dateComponents([.year, .month, .day], from: d); return String(format: "%04d-%02d-%02d", c.year ?? 0, c.month ?? 0, c.day ?? 0) }
    static func date(_ iso: String, _ cal: Calendar) -> Date? {
        let p = iso.split(separator: "-").compactMap { Int($0) }
        return p.count == 3 ? exact(p[0], p[1], p[2], cal) : nil
    }
    private static func exact(_ y: Int, _ m: Int, _ d: Int, _ cal: Calendar) -> Date? {
        guard let x = cal.date(from: DateComponents(year: y, month: m, day: d)), cal.component(.day, from: x) == d, cal.component(.month, from: x) == m else { return nil }
        return x          // there is no February 30
    }
    private static func on(_ d: Day, _ today: Date, _ cal: Calendar) -> Date? {
        switch d {
        case .near(let n), .after(let n): return plus(n, today, cal)
        case .week(let n): return plus((n - weekday(today, cal) + 7) % 7, today, cal)
        case .date(let d, let month, let year):
            let y = cal.component(.year, from: today), m = cal.component(.month, from: today)
            for k in 0..<48 {          // the next one there is: the 31st, or February 29
                let hit = month.map { exact(year ?? y + k, $0, d, cal) } ?? exact(y + (m - 1 + k) / 12, (m - 1 + k) % 12 + 1, d, cal)
                if let hit, hit >= today { return hit }
            }
            return nil
        }
    }

    /// The step for what was read, or nothing when only somebody who thinks can tell. `wake`: "wake me", so that it is the next morning rather than the evening.
    static func meant(_ got: When, alarm: Bool, wake: Bool, now: Date, _ cal: Calendar) -> [String: String]? {
        if let n = got.often { return alarm ? nil : ["every": String(n)] }
        let today = cal.startOfDay(for: now)
        var t: Time
        if let x = got.time { t = x }
        else if alarm { return nil }
        else if !got.of.isEmpty { t = Time(h: ["morning": 9, "afternoon": 14, "evening": 19][got.of] ?? 20, m: 0, sure: true) }          // it is said back, so a wrong guess is heard
        else {
            switch got.day {
            case .after: t = Time(h: cal.component(.hour, from: now), m: cal.component(.minute, from: now), sure: true)
            case .week, .date: t = Time(h: 9, m: 0, sure: true)
            default: return nil          // "tomorrow", "every day": when exactly?
            }
        }
        let part = t.part, of = got.time == nil ? "" : got.of
        func early(_ p: String) -> Bool { ["am", "morning"].contains(p) }
        if !part.isEmpty, !of.isEmpty, part != "midnight", early(part) != early(of), !(of == "night" && part == "am" && t.h % 12 < 5) { return nil }          // "tomorrow morning at 7 pm"
        let half = part.isEmpty ? of : part, night = part == "night" || of == "night"
        if !half.isEmpty, !t.sure {
            var late = !early(half)
            if night || half == "evening" && t.h == 12 { late = false }
            if night, !early(part), 5 <= t.h, t.h < 12 { late = true }
            t.h = t.h % 12 + (late ? 12 : 0); t.sure = true
        } else if !half.isEmpty, part != "midnight", (t.h < 12) != early(half), !(night && t.h < 5) { return nil }          // "15:00 in the morning"
        let late = night && t.h < 5          // the night goes on after midnight
        func at(_ h: Int) -> String { String(format: "%02d:%02d", h, t.m) }
        if let every = got.every {
            if part == "midnight", every.count < 7 { return nil }          // Friday at midnight: the night before or the one after?
            return ["at": at(t.sure ? t.h : usual(t.h, alarm)), "days": written(every.map { ($0 + (late ? 1 : 0)) % 7 }.sorted())]
        }
        if got.day != nil || t.today {
            guard var date = got.day == nil ? today : on(got.day!, today, cal) else { return nil }
            if part == "midnight", date != today { return nil }
            if late, !(date == today && (stamp(date, t.h, t.m, cal) ?? now) > now) { date = plus(1, date, cal) }
            let hours = t.sure ? [t.h] : date == today ? [t.h % 12, t.h % 12 + 12] : [usual(t.h, alarm)]
            var hit = hours.first { (stamp(date, $0, t.m, cal) ?? now) > now }
            if hit == nil, case .week? = got.day { date = plus(7, date, cal); hit = t.sure ? t.h : usual(t.h, alarm) }          // it is Friday, and they mean the next one
            return hit.map { ["at": at($0), "on": iso(date, cal)] }
        }
        func next(_ h: Int) -> Date { [0, 1, 2].compactMap { stamp(plus($0, today, cal), h, t.m, cal) }.first { $0 > now } ?? now }
        let two = (t.sure ? [t.h] : [t.h % 12, t.h % 12 + 12]).map { (h: $0, at: next($0)) }.sorted { $0.at < $1.at }
        var pick = two[0]
        if two.count > 1 {          // "wake me at seven", said in the evening, is the morning; "remind me at five" is not the middle of the night
            let hours = pick.at.timeIntervalSince(now) / 3600
            if alarm ? (17..<23).contains(pick.h) && !(cal.component(.hour, from: now) < 18 && hours <= (wake ? 2 : 8)) : pick.h < 6 && hours > 4 { pick = two[1] }
        }
        return ["at": at(pick.h), "on": iso(pick.at, cal)]
    }
    static func written(_ d: [Int]) -> String { spans.first { $0.value == d }?.key ?? d.map { String(days[$0].prefix(3)) }.joined(separator: ",") }

    // MARK: in words

    /// How many midnights are between them. Counted in rounded days: where the clocks change at midnight, a day begins at one, and the one after it is only 23 hours away.
    static func days(_ a: Date, _ b: Date, _ cal: Calendar) -> Int { Int((cal.startOfDay(for: b).timeIntervalSince(cal.startOfDay(for: a)) / 86400).rounded()) }

    static func clock(_ h: Int, _ m: Int) -> String { "\(h % 12 == 0 ? 12 : h % 12):\(String(format: "%02d", m)) \(h < 12 ? "AM" : "PM")" }
    /// "At 6:10 PM", with the day if that is not today.
    static func said(_ at: Date, now: Date, _ cal: Calendar) -> String {
        let c = cal.dateComponents([.year, .month, .day, .hour, .minute], from: at), time = "at " + clock(c.hour ?? 0, c.minute ?? 0)
        let n = days(now, at, cal)
        if n == 0 { return time }
        if n == 1 { return "tomorrow " + time }
        if n == -1 { return "yesterday " + time }
        if abs(n) < 7 { return "on \(days[weekday(at, cal)].capital) " + time }
        return "on \(months[(c.month ?? 1) - 1].capital) \(c.day ?? 0)" + (c.year == cal.component(.year, from: now) ? " " : ", \(c.year ?? 0) ") + time
    }
}

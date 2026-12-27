import Foundation

/// "Friday afternoon", "next week", "the 5th at three": which time that is, and how a time is said. No clock is read here, whoever asks brings the time.
struct CalendarWhen: Equatable {
    enum Kind: Equatable { case span, moment, hours }          // a day or more, one moment, from one hour to another
    var label: String, since: Date, until: Date, days = 1, kind = Kind.span
    var isMoment: Bool { kind == .moment }

    static let week = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    static let months = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
    private static let order = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth"]
    private static let parts: [String: (Int, Int)] = ["morning": (5, 12), "afternoon": (12, 18), "evening": (17, 24), "night": (18, 28)]

    private static let aHour = #"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"#
    private static let aTime = "(?:noon|midnight|(?:half past |quarter past |quarter to )?\(aHour)(?: (?:\\d\\d|fifteen|thirty|forty five))?(?: o'?clock)?(?: ?[ap] ?m\\b)?)"
    private static let aDay = week.joined(separator: "|"), aMonth = months.joined(separator: "|")
    private static let aDate = #"(?:\d{1,2}(?:st|nd|rd|th)?|"# + order.joined(separator: "|") + "|(?:twenty|thirty) (?:" + order.prefix(9).joined(separator: "|") + ")|thirtieth)"
    private static let hours: [(String, Rule)] = [
        ("between", Rule("\\b(?:from|between) (\(aTime)) (?:to|and|until|till) (\(aTime))(?=$| )")), ("after", Rule("\\b(?:after|from) (\(aTime))(?: on)?(?=$| )")),
        ("before", Rule("\\b(?:before|until|till) (\(aTime))(?=$| )")), ("at", Rule("\\b(?:at|around) (\(aTime))(?=$| )"))]
    private static let clock = Rule("(half past |quarter past |quarter to )?(\(aHour))(?: (\\d\\d|fifteen|thirty|forty five))?(?: o'?clock)?(?: ?([ap]) ?m)?")
    private static let part = Rule(#"\b(?:in the |this |on the )?(morning|afternoon|evening|night)(?: of)?\b"#), tonight = Rule(#"\btonight\b"#)
    private static let ahead = Rule(#"in (\w+) (day|week)s?"#), little = Rule(#"^(?:(?:on|for|in|over|during|this|the|my|of|coming|about)(?: |$))+"#)
    private static let inNext = Rule("next week (?:on )?(\(aDay))|(\(aDay)) next week"), weekday = Rule("(next )?(\(aDay))")
    private static let named = Rule("(\(aMonth)) (?:the )?(\(aDate))|(?:the )?(\(aDate)) (?:of )?(\(aMonth))"), alone = Rule(aDate), iso = Rule(#"(\d{4}) (\d{1,2}) (\d{1,2})"#)
    private static let long = Rule("(next )?(week|weekend)|rest of (?:the |my |this )?(week)")

    /// Minutes since midnight for "half past three". Without a.m. or p.m. it is the one that people have appointments at. `floor`: today it is later than this already.
    private static func minutes(_ text: String, _ part: String, floor: Int? = nil) -> Int? {
        if text == "noon" { return 720 }
        if text == "midnight" { return 1440 }
        guard let m = clock.full(text), var h = m[2].flatMap(Reflexes.number) else { return nil }
        var more = ["half past ": 30, "quarter past ": 15, "quarter to ": -15][m[1] ?? ""] ?? 0
        if let s = m[3] { more += s == "forty five" ? 45 : Reflexes.number(s) ?? 0 }
        guard h <= 24, more <= 59 else { return nil }
        let late = part == "night" && h % 12 < 5          // "at 12 tonight", "friday night at 1": after midnight, so it is the next day
        if let half = m[4] {
            guard h <= 12 else { return nil }
            h = h % 12 + (half == "p" ? 12 : late ? 24 : 0)
        } else if h > 0, h <= 12, part != "morning" {
            let at = 60 * h + more, over = floor.map { at < $0 && $0 < at + 720 } ?? false
            if h < 7 || !part.isEmpty || over { h = h % 12 + (late ? 24 : 12) }
        }
        return 60 * h + more
    }
    private static func nth(_ t: String) -> Int? {
        let digits = t.prefix { $0.isNumber }
        if !digits.isEmpty { return Int(digits) }
        if t == "thirtieth" { return 30 }
        let w = t.split(separator: " ").map(String.init)
        guard let last = w.last, let i = order.firstIndex(of: last) else { return nil }
        return (w.count == 2 ? w[0] == "twenty" ? 20 : 30 : 0) + i + 1
    }
    static func midnight(_ day: Date, _ n: Int, _ c: Calendar) -> Date { c.startOfDay(for: c.date(byAdding: .day, value: n, to: c.startOfDay(for: day)) ?? day) }
    /// So many minutes after midnight as the clock on the wall shows them, also on the two days a year that are not 24 hours long.
    static func at(_ day: Date, _ minutes: Int, _ c: Calendar) -> Date {
        let d = midnight(day, minutes / 1440, c), m = minutes % 1440
        return m == 0 ? d : c.date(bySettingHour: m / 60, minute: m % 60, second: 0, of: d) ?? d.addingTimeInterval(Double(60 * m))
    }
    /// That date, or nothing for February 31.
    static func date(_ y: Int, _ m: Int, _ d: Int, _ c: Calendar) -> Date? {
        guard let t = c.date(from: DateComponents(year: y, month: m, day: d)) else { return nil }
        let p = c.dateComponents([.year, .month, .day], from: t)
        return p.year == y && p.month == m && p.day == d ? c.startOfDay(for: t) : nil
    }
    static func between(_ a: Date, _ b: Date, _ c: Calendar) -> Int { AgendaTime.days(a, b, c) }
    /// 0 is Monday.
    static func weekdayOf(_ d: Date, _ c: Calendar) -> Int { (c.component(.weekday, from: d) + 5) % 7 }

    /// The time these plain words mean, or nothing if there is a word in them that is not about time.
    static func find(_ said: String, now: Date, _ c: Calendar) -> CalendarWhen? {
        var text = said.replacingOccurrences(of: "'s", with: "").flat, how = "", a = "", b: String?, part = ""
        func cut(_ m: Rule.Match) -> String { (String(text[..<m.range.lowerBound]) + " " + String(text[m.range.upperBound...])).flat }
        for (kind, rule) in hours { if let m = rule.find(text) { how = kind; a = m[1] ?? ""; b = m[2]; text = cut(m); break } }
        if let m = Self.part.find(text) { part = m[1] ?? ""; text = cut(m) } else if let m = tonight.find(text) { part = "night"; text = cut(m) }
        if ahead.full(text) == nil { text = little.replace(text, "") }
        if let m = inNext.full(text), let d = m.first { text = "next " + d }
        let bare = how.isEmpty && part.isEmpty, today = c.startOfDay(for: now), index = weekdayOf(now, c)
        if ["now", "right now", "at the moment", "moment"].contains(text), bare { return CalendarWhen(label: "right now", since: now, until: now, kind: .moment) }
        var day = today
        if ["", "today", "rest of day", "rest of the day", "rest of today", "day", "later", "later today"].contains(text) {
            if text.isEmpty, bare { return nil }
            if how.isEmpty, text.isEmpty, let p = parts[part], now >= at(today, 60 * p.1, c) { day = midnight(today, 1, c) }          // "in the morning", said in the evening
        } else if text == "tomorrow" { day = midnight(today, 1, c)
        } else if text == "day after tomorrow" { day = midnight(today, 2, c)
        } else if let m = weekday.full(text), let i = m[2].flatMap({ week.firstIndex(of: $0) }) {
            let gap = (i - index + 7) % 7
            day = midnight(today, m[1] != nil ? 7 - index + i : gap == 0 && !said.hasPrefix("this ") ? 7 : gap, c)
        } else if let m = named.full(text), let month = (m[1] ?? m[4]).flatMap({ months.firstIndex(of: $0) }), let n = (m[2] ?? m[3]).flatMap(nth) {
            let year = c.component(.year, from: now)
            guard let d = (year..<year + 9).lazy.compactMap({ date($0, month + 1, n, c) }).first(where: { $0 >= today }) else { return nil }
            day = d
        } else if let m = iso.full(text), let d = date(Int(m[1] ?? "") ?? 0, Int(m[2] ?? "") ?? 0, Int(m[3] ?? "") ?? 0, c) { day = d
        } else if alone.full(text) != nil, Int(text) == nil, let n = nth(text) {
            let y = c.component(.year, from: now), m = c.component(.month, from: now) - 1
            guard let d = (0..<4).lazy.compactMap({ date(y + (m + $0) / 12, (m + $0) % 12 + 1, n, c) }).first(where: { $0 >= today }) else { return nil }
            day = d
        } else if let m = ahead.full(text), let n = m[1] == "a" ? 1 : m[1].flatMap(Reflexes.number) { day = midnight(today, n * (m[2] == "week" ? 7 : 1), c)
        } else if bare, let m = long.full(text) {
            let end = midnight(today, 7 - index + (m[1] != nil ? 7 : 0), c), n = m[2] == "weekend" ? 2 : 7          // the night to Monday
            return CalendarWhen(label: "\(m[1] != nil ? "next" : "this") \(m[2] ?? "week")", since: max(midnight(end, -n, c), now), until: end, days: n)
        } else { return nil }

        let (from, to) = parts[part] ?? (0, 24)
        var label = name(day, now, c, part), since = at(day, 60 * from, c), until = at(day, 60 * to, c)
        if !how.isEmpty {
            let floor = day == today ? Int(now.timeIntervalSince(day) / 60) : nil
            guard let x = minutes(a, part, floor: floor) else { return nil }
            let t = at(day, x, c)
            switch how {
            case "at": return CalendarWhen(label: "\(label) at \(hour(t, c))", since: t, until: t, kind: .moment)
            case "between":
                guard var y = b.flatMap({ minutes($0, part, floor: x) }) else { return nil }
                if y <= x { y += x < y + 720 ? 720 : 1440 }          // "from ten to two"
                let u = at(day, y, c)
                return CalendarWhen(label: "\(label) \(hours(t, u, c))", since: since <= now && t < now && now < u ? now : t, until: u, kind: .hours)
            case "after": since = t; until = max(until, t.addingTimeInterval(3600))
            default: since = min(since, t); until = t
            }
            label += " \(how) \(hour(t, c))"
        }
        return CalendarWhen(label: label, since: since <= now && now < until ? now : since, until: until)
    }

    // MARK: how it is said

    /// "3 PM", "9:30 AM".
    static func hour(_ t: Date, _ c: Calendar) -> String {
        let h = c.component(.hour, from: t), m = c.component(.minute, from: t)
        if m == 0, h % 12 == 0 { return h == 0 ? "midnight" : "noon" }
        return "\(h % 12 == 0 ? 12 : h % 12)\(m == 0 ? "" : m < 10 ? ":0\(m)" : ":\(m)") \(h > 11 ? "PM" : "AM")"
    }
    /// "from 3 to 4 PM".
    static func hours(_ a: Date, _ b: Date, _ c: Calendar) -> String {
        let x = hour(a, c), y = hour(b, c), same = x.hasSuffix("M") && x.suffix(3) == y.suffix(3)
        return "from \(same ? String(x.dropLast(3)) : x) to \(y)"
    }
    static func dayName(_ d: Date, _ c: Calendar) -> String { week[weekdayOf(d, c)].capital }
    /// "tomorrow afternoon", "on Friday", "on Friday, January 8": with the date as soon as the name of the day alone could be another one.
    static func name(_ day: Date, _ now: Date, _ c: Calendar, _ part: String = "") -> String {
        let n = between(now, day, c), more = part.isEmpty ? "" : " " + part
        if n == 0 { return part.isEmpty ? "today" : part == "night" ? "tonight" : "this" + more }
        if n == 1 { return "tomorrow" + more }
        return "on \(dayName(day, c))\(more)" + ((1..<7).contains(n) ? "" : ", " + month(day, now, c))
    }
    /// "January 8", with the year when it is not this one and not near.
    static func month(_ day: Date, _ now: Date, _ c: Calendar) -> String {
        let p = c.dateComponents([.year, .month, .day], from: day), far = p.year != c.component(.year, from: now) && !(0...180).contains(between(now, day, c))
        return "\(months[(p.month ?? 1) - 1].capital) \(p.day ?? 1)" + (far ? ", \(p.year ?? 0)" : "")
    }
    static func list(_ some: [String]) -> String { some.count > 1 ? some.dropLast().joined(separator: ", ") + " and " + some[some.count - 1] : some.first ?? "" }
}

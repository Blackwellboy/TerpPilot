import Foundation

/// The day a reminder is due, with or without a time. As text it is "2027-01-01" or "2027-01-01 17:00", which is also how a brain writes it.
struct ApplesWhen: Equatable {
    var year: Int, month: Int, day: Int, minute: Int?

    private static let shape = Rule(#"(\d{4})-(\d\d?)-(\d\d?)(?:[ T](\d\d?):(\d\d)(?::\d\d)?)?"#)
    init?(_ text: String) {
        guard let m = Self.shape.full(text.trimmingCharacters(in: .whitespaces)), let y = m[1].flatMap({ Int($0) }), let mo = m[2].flatMap({ Int($0) }), let d = m[3].flatMap({ Int($0) }) else { return nil }
        year = y; month = mo; day = d; minute = nil
        if let h = m[4].flatMap({ Int($0) }), let i = m[5].flatMap({ Int($0) }) { guard h < 24, i < 60 else { return nil }; minute = h * 60 + i }
        // The thirtieth of February is no day.
        let c = Calendar(identifier: .gregorian)
        guard let at = c.date(from: parts), c.component(.day, from: at) == d, c.component(.month, from: at) == mo else { return nil }
    }
    init(_ at: Date, _ c: Calendar, timed: Bool) {
        let p = c.dateComponents([.year, .month, .day, .hour, .minute], from: at)
        year = p.year ?? 0; month = p.month ?? 0; day = p.day ?? 0; minute = timed ? (p.hour ?? 0) * 60 + (p.minute ?? 0) : nil
    }
    var parts: DateComponents { DateComponents(year: year, month: month, day: day, hour: minute.map { $0 / 60 }, minute: minute.map { $0 % 60 }) }
    var text: String { String(format: "%04d-%02d-%02d", year, month, day) + (minute.map { String(format: " %02d:%02d", $0 / 60, $0 % 60) } ?? "") }

    /// "today", "tomorrow at 5 PM", "Friday 1 January".
    func spoken(_ now: Date, _ c: Calendar) -> String {
        guard let at = c.date(from: DateComponents(year: year, month: month, day: day)) else { return text }
        let far = AgendaTime.days(now, at, c)
        var s = ["yesterday", "today", "tomorrow"].indices.contains(far + 1) ? ["yesterday", "today", "tomorrow"][far + 1] : ""
        if s.isEmpty {
            s = Self.days[(c.component(.weekday, from: at) + 5) % 7].capital + " \(day) " + Self.months[month - 1].capital
            if year != c.component(.year, from: now) { s += " \(year)" }
        }
        guard let minute else { return s }
        let h = minute / 60, i = minute % 60
        return s + " at \((h + 11) % 12 + 1)" + (i > 0 ? String(format: ":%02d", i) : "") + (h < 12 ? " AM" : " PM")
    }

    // MARK: from words

    static let days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    static let months = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
    private static let nth: [String: Int] = {
        let low = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth"]
        var all: [String: Int] = [:]
        for (i, w) in low.enumerated() { all[w] = i + 1 }
        for i in 1...9 { all["twenty " + low[i - 1]] = 20 + i }
        all["thirtieth"] = 30; all["thirty first"] = 31
        for i in 1...31 { for end in ["st", "nd", "rd", "th"] { all["\(i)" + end] = i } }
        return all
    }()

    /// The end of these words, if it is a day or a time: "pay rent on the first" is "pay rent", due on the first.
    static func cut(_ said: String, _ now: Date, _ c: Calendar) -> (rest: String, due: ApplesWhen?) {
        let w = said.split(separator: " ").map(String.init)
        guard w.count > 1 else { return (said, nil) }
        for i in max(1, w.count - 10)..<w.count {
            if let d = heard(w[i...].joined(separator: " "), now, c) { return (w[..<i].joined(separator: " "), d) }
        }
        return (said, nil)
    }

    /// All of the words have to be about when.
    static func heard(_ words: String, _ now: Date, _ c: Calendar) -> ApplesWhen? {
        let s = Rule(#"^(?:which is |that's |it's )?due "#).replace(words, "")
        if s.hasPrefix("in "), let far = Reflexes.seconds(String(s.dropFirst(3))), far >= 60, far <= 86400 * 2 { return ApplesWhen(now.addingTimeInterval(far), c, timed: true) }
        if let d = day(s, now, c) {
            var out = ApplesWhen(d.at, c, timed: false); out.minute = d.part.flatMap { [9, 15, 18, 20].indices.contains($0) ? [9, 15, 18, 20][$0] * 60 : nil }
            return out
        }
        if let t = time(s, nil) {
            var out = ApplesWhen(now, c, timed: false); out.minute = t
            if let at = c.date(from: out.parts), at <= now, let next = c.date(byAdding: .day, value: 1, to: now) { out = ApplesWhen(next, c, timed: false); out.minute = t }
            return out
        }
        let w = s.split(separator: " ").map(String.init)
        guard w.count > 1 else { return nil }
        for i in 1..<w.count {
            let a = w[..<i].joined(separator: " "), b = w[i...].joined(separator: " ")
            for (x, y) in [(a, b), (b, a)] {
                guard let d = day(x, now, c), var t = time(y, d.part), let at = t < 1440 ? d.at : c.date(byAdding: .day, value: 1, to: d.at) else { continue }
                var out = ApplesWhen(at, c, timed: false); out.minute = t % 1440; t %= 1440
                // "Today at eight", said at ten in the morning.
                if d.part == nil, t < 720, c.isDate(at, inSameDayAs: now), !half.has(y), let past = c.date(from: out.parts), past <= now { out.minute = t + 720 }
                return out
            }
        }
        return nil
    }

    private static let lead = Rule(#"^(?:by|on|for) "#)
    private static let part = Rule(#"(.+?)(?: (?:in the|at))? (morning|afternoon|evening|night)"#)
    private static let inDays = Rule(#"in (\w+(?: \w+)?) (day|week)s?"#)
    private static let dated = Rule(#"(?:the )?([\w ]+?) of (\w+)|(\w+) (?:the )?([\w ]+)"#)
    /// `part`: 0 morning, 1 afternoon, 2 evening, 3 night.
    private static func day(_ words: String, _ now: Date, _ c: Calendar) -> (at: Date, part: Int?)? {
        let s = lead.replace(words, ""), today = c.startOfDay(for: now)
        func ahead(_ n: Int) -> Date? { c.date(byAdding: .day, value: n, to: today) }
        if s == "tonight" { return (today, 3) }
        if let m = part.full(s), let p = ["morning", "afternoon", "evening", "night"].firstIndex(of: m[2] ?? "") {
            if m[1] == "this" { return (today, p) }
            return day(m[1] ?? "", now, c).flatMap { $0.part == nil ? ($0.at, p) : nil }
        }
        switch s {
        case "today": return (today, nil)
        case "tomorrow": return ahead(1).map { ($0, nil) }
        case "the day after tomorrow", "day after tomorrow": return ahead(2).map { ($0, nil) }
        case "next week": return ahead(7).map { ($0, nil) }
        default: break
        }
        if let m = inDays.full(s), let n = m[1] == "a" || m[1] == "one" ? 1 : Reflexes.number(m[1] ?? ""), n > 0 { return ahead(m[2] == "week" ? 7 * n : n).map { ($0, nil) } }
        let next = s.hasPrefix("next "), name = Rule("^(?:this|next) ").replace(s, "")
        if let want = days.firstIndex(of: name) {
            let is_ = (c.component(.weekday, from: today) + 5) % 7
            // "Next Friday" is the one of next week. Without it, the first one that comes.
            let far = next ? 7 - is_ + want : (want - is_ + 6) % 7 + 1
            return ahead(far).map { ($0, nil) }
        }
        if s.hasPrefix("the "), let n = nth[String(s.dropFirst(4))] { return coming(n, nil, today, c).map { ($0, nil) } }
        if let m = dated.full(s) {
            if let n = nth[m[1] ?? ""], let mo = months.firstIndex(of: m[2] ?? "") { return coming(n, mo + 1, today, c).map { ($0, nil) } }
            if let mo = months.firstIndex(of: m[3] ?? ""), let n = nth[m[4] ?? ""] ?? Reflexes.number(m[4] ?? "") { return coming(n, mo + 1, today, c).map { ($0, nil) } }
        }
        return nil
    }
    /// The next day with that number, in that month or in any that has it.
    private static func coming(_ n: Int, _ month: Int?, _ today: Date, _ c: Calendar) -> Date? {
        let y = c.component(.year, from: today), m = c.component(.month, from: today)
        for i in 0..<60 {
            let at = m - 1 + i, mo = at % 12 + 1
            if let month, mo != month { continue }
            guard let d = c.date(from: DateComponents(year: y + at / 12, month: mo, day: n)), c.component(.day, from: d) == n, c.component(.month, from: d) == mo, d >= today else { continue }
            return d
        }
        return nil
    }

    private static let past = Rule(#"(half past|(?:a )?quarter past|(?:a )?quarter to) (\w+)"#)
    private static let clock = Rule(#"(at |by |around )?(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?: (\d\d|ten|fifteen|twenty|thirty|forty|fifty|(?:twenty|thirty|forty|fifty) five))?( o'clock)?(?: ?([ap]) ?m)?"#)
    private static let half = Rule(#"[ap] ?m$|^(?:at |by |around )?0"#)
    /// Minutes since midnight, and more than a day of them after a night's end: "tonight at one". Without "am" or "pm" it is a time at which people are up. `part` as above, if it was said.
    private static func time(_ words: String, _ part: Int?) -> Int? {
        let led = Rule("^(?:at|by|around) ").replace(words, "")
        if led == "noon" || led == "midday" { return 720 }
        func up(_ h: Int) -> Int {
            if h == 0 { return part == 3 ? 24 : 0 }
            guard h <= 12 else { return h }
            switch part {
            case 0: return h % 12
            case 1: return h % 12 + 12
            case 2: return h + 12
            case 3: return h == 12 ? 24 : h < 5 ? h + 24 : h + 12
            default: return h < 7 ? h + 12 : h
            }
        }
        if led != words, let m = past.full(led), let h = Reflexes.number(m[2] ?? ""), (1...12).contains(h) {
            return m[1] == "half past" ? up(h) * 60 + 30 : (m[1] ?? "").hasSuffix("past") ? up(h) * 60 + 15 : up(h > 1 ? h - 1 : 12) * 60 + 45
        }
        guard let m = clock.full(words), let h = Reflexes.number(m[2] ?? ""), h < 24, m[1] != nil || m[4] != nil || m[5] != nil else { return nil }
        let i = m[3].flatMap { Reflexes.number($0) } ?? 0
        guard i < 60 else { return nil }
        guard let half = m[5] else { return up(h) * 60 + i }
        guard (1...12).contains(h) else { return nil }
        return (h % 12 + (half == "p" ? 12 : part == 3 && h % 12 < 5 ? 24 : 0)) * 60 + i
    }
}

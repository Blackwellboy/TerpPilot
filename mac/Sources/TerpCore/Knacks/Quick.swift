import Foundation

/// What a clock, a calendar, a pocket calculator or a coin can answer: at once, without a model and without the internet.
/// It only answers when every word is understood and there is one right answer. Money, facts and what stands in the window are for the brain.
struct QuickKnack: Knack {
    var now: @Sendable () -> Date = { Date() }
    // Asked each time: somebody may travel, or change to 24 hours, while this runs.
    var locale: @Sendable () -> Locale = { .autoupdatingCurrent }
    var zone: @Sendable () -> TimeZone = { .autoupdatingCurrent }
    var chance: @Sendable (ClosedRange<Int>) -> Int = { Int.random(in: $0) }

    let acts: Set<String> = ["quick"]

    func asked(_ said: String, _ text: String) -> [String: String]? { reply(text) == nil ? nil : ["do": "quick", "ask": text] }
    func told(_ step: Step) -> String { "Answered at once" }
    func serve(_ step: Step, _ m: Moment) throws -> String {
        guard let r = reply(step.string("ask") ?? "", tongue: m.tongue) else { throw Pass() }
        return r()
    }

    // MARK: what was heard

    /// The signs as words, because everything else here only looks at words. Nothing if there are signs that mean something else: money, addresses, "9-11".
    static func heard(_ text: String) -> String? {
        let t = swaps.reduce(text.lowercased().replacingOccurrences(of: "’", with: "'")) { $1.0.replace($0, $1.1) }
        guard !strange.has(t) else { return nil }
        return tail.replace(Reflexes.civil(t), "")
    }
    private static let swaps: [(Rule, String)] = [
        (#"(?<=\d),(?=\d{3}(?!\d))"#, ""), (#"(?<=\d)\.(?=\d)"#, " point "), (#"(?<![\w.])\.(?=\d)"#, "0 point "),
        (#"\bkm/h\b"#, "kmh"), (#"\bm/s\b"#, "meters per second"), (#"(?<=\d)/(?=\d+ of\b)"#, " slash "),
        (#"(?<=\d)\s*[x×*]\s*(?=\d)"#, " times "), (#"(?<=\d)\s*%"#, " percent"), (#"(?<=\d|\bpercent)\s*\+\s*(?=\d)"#, " plus "),
        (#"(?<=\d)(?:\s*÷\s*|\s+/\s+)(?=\d)"#, " divided by "), (#"(?<=\d|\bpercent)\s+[-−–]\s+(?=\d)"#, " minus "), (#"(?<!\S)[-−](?=\d)"#, "minus "),
        (#"°"#, " degrees "), (#"(?<=\d)(?=(?:km|kg|cm|mm|ml|lbs?|oz|ft|mph|kmh)\b)"#, " "),
    ].map { (Rule($0.0), $0.1) }
    private static let strange = Rule(#"[$€£¥₹¢()\[\]{}+*/\\^=<>@&_|~#%]|\d\s?[-−–:]\s?\d|\d point \d+ point|\b0x"#)
    private static let tail = Rule(#"(?: (?:bro|man|dude|then|again|currently|at the moment|real quick))+$"#)

    private static let openers: Set<String> = ["what", "what's", "whats", "how", "how's", "which", "tell", "do", "time", "today's", "when", "when's", "spell", "flip", "toss", "heads", "roll", "throw", "pick", "choose", "think", "give", "say", "generate",
                                               "calculate", "compute", "work", "convert", "a", "an", "the", "half", "minus", "negative", "square", "point", "three", "two", "one", "percent"]

    /// How to answer, or nothing. What is left to chance is only drawn when it is told.
    func reply(_ text: String, tongue: Tongue = .en) -> (() -> String)? {
        guard text.count < 160, let w = Self.heard(text), let first = w.split(separator: " ").first.map(String.init), Self.openers.contains(first) || QuickSums.isNumber(first) else { return nil }
        if let s = clock(w, tongue: tongue) ?? day(w, tongue: tongue) ?? weekday(w, tongue: tongue) ?? count(w, tongue: tongue) ?? Self.spelled(w, text, tongue: tongue) { return { s } }
        if let r = random(w, tongue: tongue) { return r }
        let bare = Self.lead(w)
        if let s = QuickSums.answer(bare, tongue: tongue) ?? QuickUnits.answer(bare, region: region, tongue: tongue) { return { s } }
        return nil
    }

    private static let leads = Rule(#"^(?:what's|whats|what is|what are|how much is|how much are|calculate|compute|work out|convert)(?: the result of)? "#)
    private static let around = Rule(#"what (?:does|do|would) (.+) (?:make|equal|come to|be)|(?:tell me )?what (.+) (?:is|makes?|equals?)"#), equals = Rule(#" (?:equals?|is)$"#), telling = Rule(#"^tell me (?=what's |what is |how many |how much )"#)
    private static func lead(_ w: String) -> String {
        let t = telling.replace(w, "")
        if leads.has(t) { return equals.replace(leads.replace(t, ""), "") }
        return around.full(t)?.first ?? t
    }

    private var region: String { locale().region?.identifier ?? "" }
    private var calendar: Calendar { var c = Calendar(identifier: .gregorian); c.timeZone = zone(); return c }

    // MARK: the clock

    private static let time = Rule(#"(?:(?:what|tell me what|do you know what) time (?:is it|it is)|(?:what's|whats|what is|tell me|do you have|do you know) the (?:current |exact |local )?time|time)(?: (?:right )?now)?(?: in (.+))?"#)
    private static let theirs = Rule(#"(?:what|tell me what|do you know what) (?:day|date) (?:is it|it is)(?: (?:right )?now)? in (.+)"#)

    private func clock(_ w: String, tongue: Tongue) -> String? {
        let de = tongue == .de
        if let m = Self.theirs.full(w), let p = m[1].flatMap({ QuickPlaces.find($0, tongue: tongue) }) {
            let d = parts(now(), p.zone)
            return de ? "In \(p.name) ist heute \(Self.deDays[d.weekday - 1]), \(date(d, year: false, tongue: tongue))."
                      : "It's \(Self.days[d.weekday - 1]), \(date(d, year: false)) in \(p.name)."
        }
        guard let m = Self.time.full(w) else { return nil }
        guard let there = m[1] else {
            if w == "time" { return nil }
            return de ? "Es ist \(hour(now(), zone(), tongue: tongue))." : "It's \(hour(now(), zone()))."
        }
        guard let p = QuickPlaces.find(there, tongue: tongue) else { return nil }
        let a = parts(now(), zone()), b = parts(now(), p.zone)
        let ahead = (b.year, b.month, b.day) > (a.year, a.month, a.day)
        if de {
            let other = a.day == b.day ? "" : ", \(ahead ? "schon" : "noch") \(Self.deDays[b.weekday - 1])"
            return "In \(p.name) ist es \(hour(now(), p.zone, tongue: tongue))\(other)."
        }
        let other = a.day == b.day ? "" : ", \(ahead ? "already" : "still") \(Self.days[b.weekday - 1])"
        return "It's \(hour(now(), p.zone)) in \(p.name)\(other)."
    }
    private func hour(_ d: Date, _ z: TimeZone, tongue: Tongue = .en) -> String {
        let p = parts(d, z), min = p.minute < 10 ? "0\(p.minute)" : "\(p.minute)"
        if tongue == .de { return "\(p.hour):\(min) Uhr" }
        let shape = DateFormatter.dateFormat(fromTemplate: "j", options: 0, locale: locale()) ?? "h"
        if shape.contains("H") || shape.contains("k") { return "\(p.hour):\(min)" }
        let h = (p.hour + 11) % 12 + 1, side = p.hour < 12 ? "AM" : "PM"
        return p.minute == 0 ? "\(h) \(side)" : "\(h):\(min) \(side)"
    }

    // MARK: the calendar

    struct Parts { let year: Int, month: Int, day: Int, weekday: Int, hour: Int, minute: Int }
    private func parts(_ d: Date, _ z: TimeZone? = nil) -> Parts {
        var c = calendar; if let z { c.timeZone = z }
        let p = c.dateComponents([.year, .month, .day, .weekday, .hour, .minute], from: d)
        return Parts(year: p.year ?? 0, month: p.month ?? 1, day: p.day ?? 1, weekday: p.weekday ?? 1, hour: p.hour ?? 0, minute: p.minute ?? 0)
    }
    static let days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    static let deDays = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"]
    static let months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    static let deMonths = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
    static func nth(_ n: Int) -> String { "\(n)" + ((11...13).contains(n % 100) ? "th" : [1: "st", 2: "nd", 3: "rd"][n % 10] ?? "th") }

    /// "December 25th, 2026" in America, "the 25th of December 2026" elsewhere.
    private func date(_ p: Parts, year: Bool, tongue: Tongue = .en) -> String {
        if tongue == .de { return "der \(p.day). \(Self.deMonths[p.month - 1])" + (year ? " \(p.year)" : "") }
        let m = Self.months[p.month - 1]
        if region == "US" { return "\(m) \(Self.nth(p.day))" + (year ? ", \(p.year)" : "") }
        return "the \(Self.nth(p.day)) of \(m)" + (year ? " \(p.year)" : "")
    }
    private var today: Date { calendar.startOfDay(for: now()) }
    private func plus(_ n: Int, _ d: Date) -> Date { calendar.date(byAdding: .day, value: n, to: d) ?? d }
    private func between(_ a: Date, _ b: Date) -> Int { AgendaTime.days(a, b, calendar) }
    /// Nothing for the 30th of February.
    private func make(_ y: Int, _ m: Int, _ d: Int) -> Date? {
        guard let x = calendar.date(from: DateComponents(year: y, month: m, day: d)) else { return nil }
        let p = parts(x); return (p.year, p.month, p.day) == (y, m, d) ? x : nil
    }

    private static let what = #"(?:what's|whats|what is|what was|tell me|do you know)"#
    private static let which: Rule = Rule("\(what) (?:the |today's )(?:current )?(date|day)(?: (?:is )?(today|tomorrow|yesterday))?|(?:tell me )?what (day|date|day of the week)(?: is it| it is| was it| is| was)(?: (today|tomorrow|yesterday))?|\(what) (tomorrow|yesterday)'?s (date)|what(?:'s|s| is) (today)|(today's date)")
    private static let onDay = Rule(#"(?:what (?:date|day of the month) is(?: it on)?|(?:what's|whats|what is) the date(?: on)?) (?:this )?(sunday|monday|tuesday|wednesday|thursday|friday|saturday)"#)
    private static let year = Rule(#"what (year|month|week)(?: number| of the year)? (?:is it|it is|are we in)(?: (?:today|now))?|what(?:'s|s| is) the (?:current )?(year|month|week number)"#)

    private func day(_ w: String, tongue: Tongue) -> String? {
        let de = tongue == .de
        if let m = Self.which.full(w) {
            if w.contains(" was"), !w.contains("yesterday") { return nil }
            guard !w.hasSuffix(" is") && !w.hasSuffix(" was") || w.hasSuffix("it is") else { return nil }
            let dated = m.groups.contains("date") || w.contains("today's date"), off = w.contains("tomorrow") ? 1 : w.contains("yesterday") ? -1 : 0, p = parts(plus(off, today))
            if de {
                let start = ["Gestern war", "Heute ist", "Morgen ist"][off + 1]
                return "\(start) \(Self.deDays[p.weekday - 1]), \(date(p, year: dated, tongue: tongue))."
            }
            let start = ["Yesterday was", "It's", "Tomorrow is"][off + 1]
            return "\(start) \(Self.days[p.weekday - 1]), \(date(p, year: dated))."
        }
        if let d = Self.onDay.full(w)?[1], let i = Self.days.firstIndex(of: d.capital) {
            let x = plus((i + 1 - parts(today).weekday + 6) % 7 + 1, today)
            return de ? "Der nächste \(Self.deDays[i]) ist \(date(parts(x), year: false, tongue: tongue))."
                      : "The next \(Self.days[i]) is \(date(parts(x), year: false))."
        }
        guard let what = Self.year.full(w)?.first else { return nil }
        let p = parts(today)
        if what == "year" { return de ? "Wir haben \(p.year)." : "It's \(p.year)." }
        if what == "month" { return de ? "Wir haben \(Self.deMonths[p.month - 1])." : "It's \(Self.months[p.month - 1])." }
        var c = calendar; c.firstWeekday = region == "US" && !de ? 1 : 2; c.minimumDaysInFirstWeek = region == "US" && !de ? 1 : 4
        let k = c.dateComponents([.weekOfYear, .yearForWeekOfYear], from: today)
        guard let n = k.weekOfYear, let y = k.yearForWeekOfYear else { return nil }
        if de { return "Wir haben Kalenderwoche \(n)" + (y == p.year ? "." : " von \(y).") }
        return "It's week \(n)" + (y == p.year ? "." : " of \(y).")
    }

    // MARK: a day somebody names

    struct Named { let name: String?, month: Int, day: Int, year: Int? }
    private static let feasts: [(Rule, String, Int, Int)] = [
        (#"(?:christmas|xmas)(?: day)?"#, "Christmas", 12, 25), (#"(?:christmas|xmas) eve"#, "Christmas Eve", 12, 24), (#"boxing day"#, "Boxing Day", 12, 26), (#"(?:the )?new year'?s?(?: day)?"#, "New Year's Day", 1, 1),
        (#"new year'?s? eve"#, "New Year's Eve", 12, 31), (#"halloween"#, "Halloween", 10, 31), (#"valentine'?s?(?: day)?"#, "Valentine's Day", 2, 14), (#"saint patrick'?s day|st patrick'?s day"#, "Saint Patrick's Day", 3, 17),
    ].map { (Rule($0.0), $0.1, $0.2, $0.3) }
    private static let nths: [String: Int] = {
        let low = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth"]
        var out: [String: Int] = ["thirtieth": 30, "thirty first": 31]
        for (i, n) in low.enumerated() { out[n] = i + 1; if i < 9 { out["twenty " + n] = i + 21 } }
        return out
    }()
    private static let suffix = Rule(#"(\d{1,2})(?:st|nd|rd|th)"#)

    private static func ordinal(_ t: String) -> Int? { (nths[t] ?? suffix.full(t)?[1].flatMap { Int($0) }).flatMap { (1...31).contains($0) ? $0 : nil } }
    private static func dayNumber(_ t: String) -> Int? { ordinal(t) ?? QuickSums.whole(t).flatMap { (1...31).contains($0) ? $0 : nil } }

    /// "2027", "twenty twenty seven", "this year". Before 1583 there was another calendar.
    private func yearNumber(_ t: String) -> Int? {
        let this = parts(today).year
        if t == "this year" { return this }
        if t == "next year" { return this + 1 }
        if t == "last year" { return this - 1 }
        let w = t.split(separator: " ").map(String.init)
        if let n = QuickSums.whole(t) { return (1583...9999).contains(n) ? n : nil }
        guard w.count > 1, let a = QuickSums.whole(w[0]), let b = QuickSums.whole(w.dropFirst().joined(separator: " ")), (16...29).contains(a), (10...99).contains(b) else { return nil }
        return 100 * a + b
    }

    private func named(_ t: String) -> Named? {
        for (rule, name, m, d) in Self.feasts {
            if rule.full(t) != nil { return Named(name: name, month: m, day: d, year: nil) }
            for tail in ["this year", "next year", "last year"] where t.hasSuffix(" " + tail) && rule.full(String(t.dropLast(tail.count + 1))) != nil { return yearNumber(tail).map { Named(name: name, month: m, day: d, year: $0) } }
        }
        var w = t.split(separator: " ").map(String.init)
        if w.first == "the" { w.removeFirst() }
        guard let at = w.firstIndex(where: { Self.months.contains($0.capital) }), let m = Self.months.firstIndex(of: w[at].capital) else { return nil }
        func made(_ d: Int, _ rest: ArraySlice<String>) -> Named? {
            if rest.isEmpty { return Named(name: nil, month: m + 1, day: d, year: nil) }
            return yearNumber((rest.first == "in" ? rest.dropFirst() : rest).joined(separator: " ")).map { Named(name: nil, month: m + 1, day: d, year: $0) }
        }
        if at > 0 {
            var before = Array(w[..<at]); if before.last == "of" { before.removeLast() }
            return Self.dayNumber(before.joined(separator: " ")).flatMap { made($0, w[(at + 1)...]) }
        }
        var rest = w[1...]; if rest.first == "the" { rest = rest.dropFirst() }
        for k in [2, 1] where rest.count >= k { if let d = Self.dayNumber(rest.prefix(k).joined(separator: " ")), let n = made(d, rest.dropFirst(k)) { return n } }
        return nil
    }
    /// Without a year it is the next one, or the last one for "was" and "since".
    private func find(_ n: Named, past: Bool) -> Date? {
        if let y = n.year { return make(y, n.month, n.day) }
        let this = parts(today).year
        for k in 0...8 { if let d = make(past ? this - k : this + k, n.month, n.day), past ? d <= today : d >= today { return d } }
        return nil
    }

    private static let falls = Rule(#"(?:tell me )?(?:what|which) (?:day|weekday)(?: of the week)? (?:(is|was) (?:it on )?(.+)|(?:does|will|did) (.+) (?:fall|be)(?: on)?|(.+) (?:falls on|falls|is))|(?:when is|when's|when was|what (?:date|day) is) (.+)"#)

    private func weekday(_ w: String, tongue: Tongue) -> String? {
        guard let m = Self.falls.full(w) else { return nil }
        let past = m[1] == "was" || w.contains(" did ") || w.hasPrefix("when was"), de = tongue == .de
        guard let t = m[2] ?? m[3] ?? m[4] ?? m[5] else { return nil }
        if m[5] == nil, t.hasPrefix("the "), let d = Self.ordinal(String(t.dropFirst(4))) {
            let p = parts(today), k = past ? (d <= p.day ? 0 : -1) : (d >= p.day ? 0 : 1), n = p.month - 1 + k
            return make(p.year + (n < 0 ? -1 : n / 12), (n + 12) % 12 + 1, d).map { falling($0, tongue: tongue) }
        }
        guard let n = named(t), let d = find(n, past: past) else { return nil }
        guard let name = n.name else { return m[5] == nil ? falling(d, tongue: tongue) : nil }
        let p = parts(d)
        if de {
            let deName = Self.deFeast(name), deDay = Self.deDays[p.weekday - 1]
            if d == today { return "\(deName) ist heute, \(deDay)." }
            return "\(deName) \(d < today ? "war" : "ist") am \(deDay), \(date(p, year: p.year != parts(today).year, tongue: tongue))."
        }
        let verb = d < today ? "was" : "is"
        if d == today { return "\(name) is today, \(Self.days[p.weekday - 1])." }
        return "\(name) \(verb) on \(Self.days[p.weekday - 1]), \(date(p, year: p.year != parts(today).year))."
    }
    private func falling(_ d: Date, tongue: Tongue = .en) -> String {
        let p = parts(d)
        if tongue == .de { return "\(date(p, year: p.year != parts(today).year, tongue: tongue).capital) \(d < today ? "war" : "ist") ein \(Self.deDays[p.weekday - 1])." }
        return "\(date(p, year: p.year != parts(today).year).capital) \(d < today ? "was" : "is") a \(Self.days[p.weekday - 1])."
    }

    private static let until = Rule(#"(?:tell me )?how (many days|many weeks|many sleeps|long)(?: (?:is it|are there|are left|left|is there|do we have|do i have))?(?: left)? (until|till|til|to|before|since) (.+)"#)
    private static func deFeast(_ name: String) -> String {
        ["Christmas": "Weihnachten", "Christmas Eve": "Heiligabend", "Boxing Day": "der zweite Weihnachtstag",
         "New Year's Day": "Neujahr", "New Year's Eve": "Silvester", "Halloween": "Halloween",
         "Valentine's Day": "Valentinstag", "Saint Patrick's Day": "Saint Patrick's Day"][name] ?? name
    }

    private func count(_ w: String, tongue: Tongue) -> String? {
        guard let m = Self.until.full(w), let unit = m[1], let way = m[2], let t = m[3] else { return nil }
        if way == "to", unit == "long" { return nil }
        let since = way == "since", de = tongue == .de
        if !since, let i = Self.days.firstIndex(of: (t.hasPrefix("this ") ? String(t.dropFirst(5)) : t).capital) {
            let n = (i + 1 - parts(today).weekday + 7) % 7
            if de {
                let dName = Self.deDays[i]
                return n == 0 ? "Heute ist \(dName). Der nächste ist in 7 Tagen." : n == 1 ? "\(dName) ist morgen." : "Noch \(n) Tage bis \(dName)."
            }
            return n == 0 ? "Today is \(Self.days[i]). The next one is in 7 days." : n == 1 ? "\(Self.days[i]) is tomorrow." : "There are \(n) days until \(Self.days[i])."
        }
        guard let n = named(t), let d = find(n, past: since) else { return nil }
        let k = between(today, d)
        if de {
            let what = n.name.map { Self.deFeast($0) + (n.year.map { " \($0)" } ?? "") } ?? date(parts(d), year: n.year != nil, tongue: .de)
            let far = Self.stretch(abs(k), weeks: unit == "many weeks", german: true)
            if k == 0 {
                if since || n.year != nil { return "\(what) ist heute." }
                let next = make(parts(d).year + 1, n.month, n.day).map { " Bis zum nächsten sind es noch \(Self.stretch(between(today, $0), weeks: unit == "many weeks", german: true))." } ?? ""
                return "\(what) ist heute.\(next)"
            }
            if since { return k < 0 ? "Seit \(what) sind \(far) vergangen." : nil }
            if k < 0 { return "\(what) war vor \(far)." }
            return k == 1 ? "\(what) ist morgen." : "Noch \(far) bis \(what)."
        }
        let what = n.name.map { $0 + (n.year.map { " \($0)" } ?? "") } ?? date(parts(d), year: n.year != nil), far = Self.stretch(abs(k), weeks: unit == "many weeks")
        if k == 0 {
            if since || n.year != nil { return "\(what.capital) is today." }
            let next = make(parts(d).year + 1, n.month, n.day).map { " The next one is in \(Self.stretch(between(today, $0), weeks: unit == "many weeks"))." } ?? ""
            return "\(what.capital) is today.\(next)"
        }
        if since { return k < 0 ? "It has been \(far) since \(what)." : nil }
        if k < 0 { return "\(what.capital) was \(far) ago." }
        return k == 1 ? "\(what.capital) is tomorrow." : "There \(far == "1 week" ? "is" : "are") \(far) until \(what)."
    }
    static func stretch(_ days: Int, weeks: Bool, german: Bool = false) -> String {
        if german {
            func many(_ n: Int, _ one: String, _ more: String) -> String { "\(QuickSums.said(Decimal(n), german: true)?.text ?? "\(n)") \(n == 1 ? one : more)" }
            guard weeks, days >= 7 else { return many(days, "Tag", "Tage") }
            return many(days / 7, "Woche", "Wochen") + (days % 7 == 0 ? "" : " und " + many(days % 7, "Tag", "Tage"))
        }
        func many(_ n: Int, _ s: String) -> String { "\(QuickSums.said(Decimal(n))?.text ?? "\(n)") \(s)\(n == 1 ? "" : "s")" }
        guard weeks, days >= 7 else { return many(days, "day") }
        return many(days / 7, "week") + (days % 7 == 0 ? "" : " and " + many(days % 7, "day"))
    }

    // MARK: chance

    private static let coin = Rule(#"(?:flip|toss) (?:me )?a coin|heads or tails"#)
    private static let dice = Rule(#"(?:roll|throw) (?:me )?(?:(a|an|one|two|three|four|five|six|\d) )?(?:(\d{1,3}|[a-z]+)(?: |-)sided )?(die|dice|d(?:4|6|8|10|12|20|100))"#)
    private static let between = Rule(#"(?:(?:pick|choose|think of|say|tell me|generate|what's|what is)(?: me)?|give me) (?:a|any|one) (?:random )?(?:whole )?number (?:between|from) (.+)"#)
    private static let ends = Rule(#" (?:and|to) "#)

    private static func sides(_ kind: String, _ many: String?) -> Int? {
        if kind.hasPrefix("di") { return many == nil ? 6 : QuickSums.whole(many ?? "") }
        return many == nil ? Int(kind.dropFirst()) : nil
    }
    private func random(_ w: String, tongue: Tongue) -> (() -> String)? {
        let chance = chance, de = tongue == .de
        if Self.coin.full(w) != nil { return { chance(0...1) == 0 ? (de ? "Kopf." : "Heads.") : (de ? "Zahl." : "Tails.") } }
        if let m = Self.dice.full(w), let kind = m[3], let many = m[1] {
            guard let n = ["a", "an"].contains(many) ? 1 : QuickSums.whole(many), n > 0, let sides = Self.sides(kind, m[2]), sides > 1 else { return nil }
            if n > 1, kind == "die" { return nil }
            return {
                let r: [Int] = (0..<n).map { _ in chance(1...sides) }
                if de {
                    return n == 1 ? "Du hast eine \(r[0]) gewürfelt." : "Du hast \(r.dropLast().map(String.init).joined(separator: ", ")) und \(r[n - 1]) gewürfelt, zusammen \(r.reduce(0, +))."
                }
                let all: [String] = r.map { [8, 11, 18].contains($0) || (80...89).contains($0) ? "an \($0)" : "a \($0)" }
                return n == 1 ? "You rolled \(all[0])." : "You rolled \(all.dropLast().joined(separator: ", ")) and \(all[n - 1]), \(r.reduce(0, +)) in all."
            }
        }
        guard let t = Self.between.full(w)?[1] else { return nil }
        for cut in Self.ends.all(t) {
            guard let a = QuickSums.whole(String(t[..<cut.range.lowerBound])), let b = QuickSums.whole(String(t[cut.range.upperBound...])), a != b else { continue }
            return { (QuickSums.said(Decimal(chance(min(a, b)...max(a, b))), german: de)?.text ?? "") + "." }
        }
        return nil
    }

    // MARK: spelling

    private static let spell = Rule(#"(?:spell|how do (?:you|i) spell|how is|how's)(?: the word)? (\p{L}{2,30})( spelled| spelt)?"#)
    private static let unclear: Set<String> = ["it", "that", "this", "these", "those", "them", "him", "her", "his", "my", "your", "out", "check", "checker", "checking", "everything", "something", "name", "again", "word", "words", "the",
                                               "their", "there", "theyre", "to", "too", "two", "for", "four", "youre", "its", "here", "hear", "by", "buy", "bye", "right", "write", "rite", "no", "know", "one", "won", "where", "wear", "ware",
                                               "which", "witch", "weather", "whether", "whose", "than", "affect", "effect", "see", "sea", "son", "sun", "peace", "piece", "week", "weak", "principal", "principle", "stationary", "stationery"]
    private static func spelled(_ w: String, _ text: String, tongue: Tongue = .en) -> String? {
        guard let m = spell.full(w), let word = m[1], w.hasPrefix("how is") || w.hasPrefix("how's") ? m[2] != nil : m[2] == nil, !unclear.contains(word) else { return nil }
        let real = Words.original(word, in: text).trimmingCharacters(in: CharacterSet.letters.inverted)
        let letters = real.uppercased().map(String.init).joined(separator: ", ")
        return tongue == .de ? "\(real.capital) buchstabiert man \(letters)." : "\(real.capital) is spelled \(letters)."
    }
}

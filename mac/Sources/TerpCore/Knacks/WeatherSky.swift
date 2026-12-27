import Foundation

/// How numbers are said to this user.
struct WeatherUnits: Equatable, Sendable {
    var fahrenheit = false, miles = false, noon = false
    /// `chosen`: the temperature unit from System Settings, which goes before what is usual in the region.
    init(_ l: Locale, chosen: String? = nil) {
        let us = l.measurementSystem == .us, region = l.region?.identifier ?? ""
        fahrenheit = chosen.map { $0.lowercased().hasPrefix("f") } ?? (us || ["US", "PR", "GU", "VI", "BS", "BZ", "KY", "PW"].contains(region))
        miles = us || l.measurementSystem == .uk
        noon = DateFormatter.dateFormat(fromTemplate: "j", options: 0, locale: l)?.contains("a") ?? false
    }
    init(fahrenheit: Bool = false, miles: Bool = false, noon: Bool = false) { self.fahrenheit = fahrenheit; self.miles = miles; self.noon = noon }
    static var current: WeatherUnits { WeatherUnits(.current, chosen: UserDefaults.standard.string(forKey: "AppleTemperatureUnit")) }
}

/// One forecast, and what can be said about it. Everything it holds is in Celsius and kilometers.
/// Its times are what the clocks in that town show, kept as if they were Greenwich time, so that a day is always 24 hours from midnight.
struct WeatherSky {
    struct Answer: Decodable {
        struct Now: Decodable { var temperature_2m: Double, apparent_temperature: Double?, weather_code: Double?, wind_speed_10m: Double? }
        struct Hours: Decodable { var time: [String], temperature_2m: [Double?], apparent_temperature: [Double?], precipitation_probability: [Double?], weather_code: [Double?], wind_speed_10m: [Double?] }
        struct Days: Decodable { var time: [String], sunrise: [String?], sunset: [String?] }
        var utc_offset_seconds: Double, current: Now, hourly: Hours, daily: Days
    }
    struct Hour { var at: Date, warm: Double, feels: Double, chance: Double, code: Int, wind: Double }
    /// Which hours are meant. `days`: told one by one.
    struct Span: Equatable { var label: String, since: Date, until: Date, days = false }

    static let ahead = 14, day: TimeInterval = 86_400
    static let week = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    static let parts: [(String, Double, Double)] = [("morning", 6, 12), ("afternoon", 12, 18), ("evening", 18, 24), ("night", 20, 30)]
    private static let skies = [0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy"], snows: Set<Int> = [71, 73, 75, 77, 85, 86]

    let town: WeatherPlace, units: WeatherUnits, shift: TimeInterval, hours: [Hour], current: Hour, sun: [Date: (rise: Date?, set: Date?)]

    init?(_ a: Answer, _ town: WeatherPlace, _ units: WeatherUnits) {
        let h = a.hourly, n = h.time.count
        guard n > 0, [h.temperature_2m.count, h.apparent_temperature.count, h.precipitation_probability.count, h.weather_code.count, h.wind_speed_10m.count].allSatisfy({ $0 == n }), a.daily.sunrise.count == a.daily.time.count, a.daily.sunset.count == a.daily.time.count else { return nil }
        // A number that no weather has would stop the whole app as soon as it is made a whole one.
        func odd(_ x: Double?) -> Bool { x.map { !(abs($0) < 100_000) } ?? false }
        let now = a.current, many = h.temperature_2m + h.apparent_temperature + h.precipitation_probability + h.weather_code + h.wind_speed_10m
        guard !many.contains(where: odd), ![now.temperature_2m, now.apparent_temperature, now.weather_code, now.wind_speed_10m, a.utc_offset_seconds].contains(where: odd) else { return nil }
        self.town = town; self.units = units; shift = a.utc_offset_seconds
        var all: [Hour] = []
        for i in 0..<n {
            guard let warm = h.temperature_2m[i], let at = Self.time(h.time[i]) else { continue }
            let code = Int(h.weather_code[i] ?? 0), chance = h.precipitation_probability[i] ?? (code > 50 ? 70 : 0)
            all.append(Hour(at: at, warm: warm, feels: h.apparent_temperature[i] ?? warm, chance: chance, code: code, wind: h.wind_speed_10m[i] ?? 0))
        }
        guard !all.isEmpty else { return nil }
        hours = all
        let c = a.current
        current = Hour(at: .distantPast, warm: c.temperature_2m, feels: c.apparent_temperature ?? c.temperature_2m, chance: 0, code: Int(c.weather_code ?? 0), wind: c.wind_speed_10m ?? 0)
        var sun: [Date: (rise: Date?, set: Date?)] = [:]
        for i in a.daily.time.indices { if let d = Self.time(a.daily.time[i]) { sun[d] = (a.daily.sunrise[i].flatMap(Self.time), a.daily.sunset[i].flatMap(Self.time)) } }
        self.sun = sun
    }

    // MARK: time

    private static let calendar: Calendar = { var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(secondsFromGMT: 0) ?? c.timeZone; return c }()
    /// "2026-12-25T14:00" or "2026-12-25".
    static func time(_ s: String) -> Date? {
        let n = s.split(whereSeparator: { "-T:".contains($0) }).map { Int($0) }
        guard n.count >= 3, !n.contains(nil), let y = n[0], let m = n[1], let d = n[2], (1900...2999).contains(y), (1...12).contains(m), (1...31).contains(d) else { return nil }
        return calendar.date(from: DateComponents(year: y, month: m, day: d, hour: n.count > 3 ? n[3] : 0, minute: n.count > 4 ? n[4] : 0))
    }
    static func midnight(_ d: Date) -> Date { Date(timeIntervalSince1970: (d.timeIntervalSince1970 / day).rounded(.down) * day) }
    static func hour(_ d: Date) -> Double { d.timeIntervalSince(midnight(d)) / 3600 }
    /// Monday is 0. The first of January 1970 was a Thursday.
    static func weekday(_ d: Date) -> Int { (Int((d.timeIntervalSince1970 / day).rounded(.down)) + 3) % 7 }
    private static func named(_ d: Date) -> String { week[weekday(d)].capital }

    private static let lead = Rule("^(?:(?:on|for|over|at|in|during|the|coming) )+"), several = Rule(#"(?:this |all )?week|(?:next )?(?:(\w+) |couple of )?days"#), coming = Rule("^(this|next) coming "), inThe = Rule(" in the ")
    private static let numbers = ["two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10]

    /// `now`: what the clock says in that town.
    static func span(_ asked: String, _ now: Date) throws -> Span {
        let iso = time(asked.trimmingCharacters(in: .whitespaces)).map(midnight)
        var said = inThe.replace(Words.joined(asked), " ")
        let loose = ["in the ", "during the ", "the "].contains { said.hasPrefix($0) }
        said = coming.replace(lead.replace(said, ""), "$1 ")
        let zero = midnight(now), this = zero.addingTimeInterval(hour(now).rounded(.down) * 3600)
        func later(_ days: Double) -> Date { zero.addingTimeInterval(days * day) }
        if ["now", "right now", "currently", "moment"].contains(said) { return Span(label: "now", since: this, until: later(1)) }
        if said.isEmpty || said == "today" { return Span(label: "today", since: this, until: later(1)) }
        if said.hasPrefix("later") { return Span(label: "later today", since: this, until: later(1)) }
        if said == "next week" { let monday = Double(7 - weekday(now)); return Span(label: said, since: later(monday), until: later(monday + 7), days: true) }
        if let m = several.full(said) {
            let n = said.contains("week") ? 7 : min(max(m[1].flatMap { Int($0) ?? numbers[$0] } ?? 3, 1), ahead)
            return Span(label: n == 1 ? "today" : "the next \(n) days", since: this, until: later(Double(n)), days: n > 1)
        }
        if ["weekend", "this weekend", "next weekend"].contains(said) {
            let sunday = Double(6 - weekday(now) + (said == "next weekend" ? 7 : 0))
            return Span(label: said == "weekend" ? "this weekend" : said, since: max(this, later(sunday - 1)), until: later(sunday + 1), days: true)
        }
        if ["tonight", "this night", "today night", "night"].contains(said) {
            return hour(now) < 5 ? Span(label: "tonight", since: this, until: later(0.25)) : Span(label: "tonight", since: max(this, later(0.75)), until: later(1.25))
        }
        var words = said.split(separator: " ").map(String.init), from = 0.0, to = 24.0, part = "", days = 0
        if let last = words.last, let p = parts.first(where: { $0.0 == last }) { part = p.0; from = p.1; to = p.2; words.removeLast() }
        let base = words.joined(separator: " "), name = words.last ?? ""
        if let iso { days = Int((iso.timeIntervalSince(zero) / day).rounded()); part = ""; from = 0; to = 24 }
        else if base.isEmpty, !part.isEmpty { days = loose && hour(now) >= to ? 1 : 0 }                          // "in the morning", said in the evening
        else if base == "this" || base == "today" { days = 0 }
        else if base == "tomorrow" { days = 1 }
        else if let i = week.firstIndex(of: name), words.count == 1 || words.count == 2 && ["next", "this"].contains(words[0]) {
            days = words[0] == "next" ? 7 - weekday(now) + i : (i - weekday(now) + 7) % 7                          // "next Friday" is the one of the week after this one
        } else { throw Trouble("I do not know which day “\(asked.cut(40))” is") }
        let at = later(Double(days)), of = calendar.component(.day, from: at)
        var label = days == 0 ? (part.isEmpty ? "today" : "this") : days == 1 && !week.contains(name) ? "tomorrow" : named(at) + (days < 7 ? "" : " the " + nth(of))
        if !part.isEmpty { label += " " + part }
        let until = at.addingTimeInterval(to * 3600)
        if until <= now { throw Trouble("\(days < 0 ? asked.cut(40) : label) is over already") }
        return Span(label: label, since: max(this, at.addingTimeInterval(from * 3600)), until: until)
    }
    static func nth(_ n: Int) -> String { "\(n)" + ((11...13).contains(n) ? "th" : [1: "st", 2: "nd", 3: "rd"][n % 10] ?? "th") }

    // MARK: how numbers are said

    /// "9 degrees", or "7 to 12 degrees".
    func degrees(_ c: Double..., tongue: Tongue = .en) -> String {
        var n: [Int] = []
        for x in c { let v = Int((units.fahrenheit ? x * 1.8 + 32 : x).rounded()); if !n.contains(v) { n.append(v) } }
        if tongue == .de {
            return n.map { $0 < 0 ? "minus \(-$0)" : "\($0)" }.joined(separator: " bis ") + " Grad"
        }
        return n.map { $0 < 0 ? "minus \(-$0)" : "\($0)" }.joined(separator: " to ") + (n == [1] || n == [-1] ? " degree" : " degrees")
    }
    func fast(_ kmh: Double, tongue: Tongue = .en) -> String {
        if tongue == .de { return units.miles ? "\(Int((kmh / 1.609).rounded())) Meilen pro Stunde" : "\(Int(kmh.rounded())) Kilometer pro Stunde" }
        return units.miles ? "\(Int((kmh / 1.609).rounded())) miles an hour" : "\(Int(kmh.rounded())) kilometers an hour"
    }
    func clock(_ d: Date, tongue: Tongue = .en) -> String {
        let all = Int((Self.hour(d) * 60).rounded()), h = all / 60, m = all % 60, two = (m < 10 ? "0" : "") + "\(m)"
        if tongue == .de { return "\(h):\(two) Uhr" }
        if units.noon { return "\(h % 12 == 0 ? 12 : h % 12)" + (m == 0 ? "" : ":" + two) + (h < 12 ? " am" : " pm") }
        return (h < 10 ? "0" : "") + "\(h):" + two
    }
    static func listed(_ all: [String], tongue: Tongue = .en) -> String {
        all.count < 2 ? all.first ?? "" : all.dropLast().joined(separator: ", ") + (tongue == .de ? " und " : " and ") + (all.last ?? "")
    }

    // MARK: what the hours come to

    static func called(_ code: Int, tongue: Tongue = .en) -> String {
        if tongue == .de {
            let deSkies = [0: "klar", 1: "überwiegend klar", 2: "teilweise bewölkt", 3: "bewölkt", 45: "neblig", 48: "neblig"]
            return deSkies[code] ?? (snows.contains(code) ? "es schneit" : code >= 95 ? "gewittrig" : code < 60 ? "nieselig" : "es regnet")
        }
        return skies[code] ?? (snows.contains(code) ? "snowing" : code >= 95 ? "stormy" : code < 60 ? "drizzling" : "raining")
    }
    private static func what(_ h: Hour, tongue: Tongue = .en) -> String {
        if tongue == .de { return snows.contains(h.code) ? "Schnee" : "Regen" }
        return snows.contains(h.code) ? "snow" : "rain"
    }
    /// Those when people are up, if there are any.
    private static func up(_ all: [Hour]) -> [Hour] { let a = all.filter { (7..<22).contains(hour($0.at)) }; return a.isEmpty ? all : a }
    /// The sky most of the time, by day if there is any day in it. Rain is told apart.
    private static func mostly(_ all: [Hour], tongue: Tongue = .en) -> String {
        let day = up(all), dry = day.compactMap { skies[$0.code] }
        guard 2 * dry.count >= day.count else { return tongue == .de ? "grau" : "gray" }
        var best = "gray", most = 0, bestCode = 3
        for h in day where skies[h.code] != nil {
            let n = dry.filter { $0 == skies[h.code] }.count
            if n > most { best = skies[h.code]!; bestCode = h.code; most = n }
        }
        return tongue == .de ? called(bestCode, tongue: .de) : best
    }
    /// How likely it is, in steps of ten, and the hour it is most likely in. The night only counts when the day is dry. `snow`: only that.
    private static func wet(_ all: [Hour], snow: Bool = false) -> (Int, Hour?) {
        var top: Hour?
        for some in [up(all), all] {
            top = nil
            for h in some where !snow || snows.contains(h.code) { if h.chance > top?.chance ?? -1 { top = h } }
            if let t = top, t.chance >= 25 { break }
        }
        return (Int(((top?.chance ?? 0) / 10).rounded()) * 10, top)
    }
    /// Around which hour today, in which part of a day further off.
    private func when(_ h: Hour, _ now: Date, tongue: Tongue = .en) -> String {
        if tongue == .de {
            if Self.midnight(h.at) == Self.midnight(now) { return h.at <= now ? "gerade" : "gegen \(clock(h.at, tongue: .de))" }
            let t = Self.hour(h.at)
            return t < 6 ? "in der Nacht" : t < 12 ? "am Vormittag" : t < 18 ? "am Nachmittag" : "am Abend"
        }
        if Self.midnight(h.at) == Self.midnight(now) { return h.at <= now ? "right now" : "around \(clock(h.at))" }
        let t = Self.hour(h.at)
        return t < 6 ? "during the night" : "in the " + (t < 12 ? "morning" : t < 18 ? "afternoon" : "evening")
    }
    /// "rain likely around 3 pm", "a 40 percent chance of rain in the evening", or "" when it stays dry. `alone`: as a sentence.
    private func rain(_ all: [Hour], _ now: Date, when timed: Bool = true, alone: Bool = false, tongue: Tongue = .en) -> String {
        let (chance, top) = Self.wet(all)
        guard chance >= 30, let top else { return "" }
        let what = Self.what(top, tongue: tongue), at = timed ? " " + when(top, now, tongue: tongue) : ""
        if tongue == .de {
            if chance >= 60 { return alone ? "Wahrscheinlich gibt es\(at) \(what)." : "wahrscheinlich \(what)\(at)" }
            return alone ? "Es gibt eine \(chance)-Prozent-Chance auf \(what)\(at)." : "einer \(chance)-Prozent-Chance auf \(what)\(at)"
        }
        if chance >= 60 { return alone ? "\(what.capital) is likely\(at)." : "\(what) likely\(at)" }
        return alone ? "There is a \(chance) percent chance of \(what)\(at)." : "a \(chance) percent chance of \(what)\(at)"
    }

    private static let deWeek = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
    private static func deSpanLabel(_ label: String) -> String {
        var out = label
        let reps: [(String, String)] = [
            ("right now", "gerade"), ("now", "jetzt"), ("later today", "später heute"),
            ("tonight", "heute Abend"), ("today", "heute"), ("tomorrow", "morgen"),
            ("this weekend", "am Wochenende"), ("next weekend", "nächstes Wochenende"),
            ("next week", "nächste Woche"), ("the next ", "die nächsten "),
            (" days", " Tage"), ("this morning", "heute Morgen"), ("this afternoon", "heute Nachmittag"),
            ("this evening", "heute Abend"), ("this night", "heute Nacht"), ("this", "heute"),
            (" morning", " Vormittag"), (" afternoon", " Nachmittag"), (" evening", " Abend"), (" night", " Nacht"),
        ]
        for (en, de) in reps { out = out.replacingOccurrences(of: en, with: de, options: .caseInsensitive) }
        for (i, w) in week.enumerated() {
            out = out.replacingOccurrences(of: w.capital, with: deWeek[i]).replacingOccurrences(of: w, with: deWeek[i])
        }
        return out
    }

    // MARK: saying it

    /// One or two sentences. `full`: with the state or the country.
    func say(_ day: String, _ about: String, at clocked: Date, full: Bool = false, tongue: Tongue = .en) throws -> String {
        let now = clocked.addingTimeInterval(shift), there = " in " + (full ? town.full : town.name), to = try Self.span(day, now)
        let hours = self.hours.filter { to.since <= $0.at && $0.at < to.until }
        guard let first = hours.first else { throw Trouble("the forecast only goes \(Self.ahead) days ahead") }
        if to.days, !["sunrise", "sunset"].contains(about) { return each(hours, to.label, there, about, now, tongue: tongue) }

        let de = tongue == .de
        let label = to.label, cur = current, today = to.since <= now
        let part = label == "tonight" || Self.parts.contains { label.hasSuffix(" " + $0.0) }
        let deLabel = Self.deSpanLabel(label)
        let on = de
            ? (label == "now" ? "gerade" : Self.week.contains(label.split(separator: " ")[0].lowercased()) ? "am " + deLabel : deLabel)
            : (label == "now" ? "right now" : Self.week.contains(label.split(separator: " ")[0].lowercased()) ? "on " + label : label)

        if about == "sunrise" || about == "sunset" {
            let up = about == "sunrise"
            var date = Self.midnight(to.since)
            if up, day.isEmpty, let rose = sun[date]?.rise, rose < now { date += Self.day }
            let times = sun[date]
            guard let at = up ? times?.rise : times?.set, Self.midnight(at) == date, Self.hour(at) > 0 else { throw Trouble("the sun does not rise and set there that day") }
            if de {
                let spoken = date == Self.midnight(now) ? "heute" : date == Self.midnight(now).addingTimeInterval(Self.day) ? "morgen" : "am " + Self.deWeek[Self.weekday(date)]
                let past = at < now
                return "Die Sonne \(past ? "ging" : "geht") \(spoken)\(there) um \(clock(at, tongue: .de)) \(up ? "auf" : "unter")."
            }
            let spoken = date == Self.midnight(now) ? "today" : date == Self.midnight(now).addingTimeInterval(Self.day) ? "tomorrow" : "on " + Self.named(date)
            let past = at < now
            return "The sun \(up ? past ? "rose" : "rises" : past ? "set" : "sets") at \(clock(at)) \(spoken)\(there)."
        }
        if ["rain", "snow", "umbrella"].contains(about) {
            let snow = about == "snow"
            if de {
                let take = about == "umbrella" ? "nimm einen mit: " : ""
                if today, snow ? Self.snows.contains(cur.code) : cur.code > 50 { return "Ja, \(take)\(there.trimmingCharacters(in: .whitespaces)) \(snow ? "schneit es" : "regnet es") gerade." }
                if label == "now" {
                    let next = snow ? "" : rain(hours, now, alone: true, tongue: .de)
                    return "Nein,\(there) \(snow ? "schneit es" : "regnet es") gerade nicht." + (next.isEmpty ? "" : " " + next)
                }
                let (chance, top) = Self.wet(hours, snow: snow)
                guard chance >= 30, let top else { return "Nein,\(there) ist \(on) \(snow ? "kein Schnee in Sicht" : "es voraussichtlich trocken")." }
                let whatW = Self.what(top, tongue: .de)
                let start = chance >= 60 ? "Ja, \(take)es gibt \(on) wahrscheinlich \(whatW)" : "Vielleicht: \(chance) Prozent Wahrscheinlichkeit für \(whatW) \(on)"
                return start + "\(there)" + (part && !today ? "" : ", " + when(top, now, tongue: .de)) + "."
            }
            let take = about == "umbrella" ? "take one: " : ""
            if today, snow ? Self.snows.contains(cur.code) : cur.code > 50 { return "Yes, \(take)it is \(Self.called(cur.code))\(there) right now." }
            if label == "now" {
                let next = snow ? "" : rain(hours, now, alone: true)
                return "No, it is not \(snow ? "snowing" : "raining")\(there) right now." + (next.isEmpty ? "" : " " + next)
            }
            let (chance, top) = Self.wet(hours, snow: snow)
            guard chance >= 30, let top else { return "No, \(snow ? "no snow in sight" : "it should stay dry")\(there) \(on)." }
            let start = chance >= 60 ? "Yes, \(take)\(Self.what(top)) is likely" : "Maybe: there is a \(chance) percent chance of \(Self.what(top))"
            return start + "\(there) \(on)" + (part && !today ? "" : ", " + when(top, now)) + "."
        }
        let out = Self.up(hours)
        if about == "coat" {
            var low = out.map(\.feels).min() ?? first.feels
            if today { low = min(low, cur.feels) }
            if de {
                let rec = low < 7 ? "Ja, eine warme Jacke" : low < 16 ? "Ja, eine leichte Jacke" : "Nein, es geht auch ohne"
                return "\(rec). Gefühlt wird es am kältesten \(degrees(low, tongue: .de))\(there) \(on)."
            }
            return "\(low < 7 ? "Yes, a warm one" : low < 16 ? "Yes, a light one" : "No, you will be fine without"). It feels like \(degrees(low)) at the coldest\(there) \(on)."
        }
        if about == "wind" {
            let top = label == "now" ? cur.wind : out.map(\.wind).max() ?? first.wind
            if de {
                let w = top < 12 ? "Kaum Wind" : top < 29 ? "Leichter Wind" : top < 50 ? "Ziemlich windig" : "Sehr windig"
                return "\(w)\(there) \(on), bis zu \(fast(top, tongue: .de))."
            }
            return "\(top < 12 ? "Hardly any wind" : top < 29 ? "A light wind" : top < 50 ? "Quite windy" : "Very windy")\(there) \(on), up to \(fast(top))."
        }
        let low = hours.map(\.warm).min() ?? first.warm, high = hours.map(\.warm).max() ?? first.warm, warm = about == "warm"
        if de {
            if label == "now" || label == "today" {
                let feels = abs(cur.feels - cur.warm) >= 4 ? ", gefühlt wie \(degrees(cur.feels, tongue: .de))" : ""
                let line = "In \(full ? town.full : town.name) sind es \(degrees(cur.warm, tongue: .de))\(warm ? "" : ", " + Self.called(cur.code, tongue: .de))\(feels)."
                let goes = label == "now" ? "" : high >= cur.warm + 2 ? "Später bis zu \(degrees(high, tongue: .de))" : low <= cur.warm - 3 ? "Später bis auf \(degrees(low, tongue: .de))" : ""
                if warm || label == "now" { return goes.isEmpty ? line : "\(line) \(goes)." }
                if cur.code > 50 { return goes.isEmpty ? line : "\(line) \(goes)." }
                let wet = rain(hours, now, tongue: .de)
                if goes.isEmpty { return line + " " + (wet.isEmpty ? "Es bleibt trocken." : rain(hours, now, alone: true, tongue: .de)) }
                return "\(line) \(goes)" + (wet.isEmpty ? " und es bleibt trocken." : ", mit \(wet).")
            }
            let lead = "\(on.capital)\(there): \(degrees(low, high, tongue: .de))"
            if warm { return lead + "." }
            let wet = rain(hours, now, when: !part || today, tongue: .de)
            return "\(lead), \(Self.mostly(hours, tongue: .de))" + (wet.isEmpty ? " und trocken." : ", mit \(wet).")
        }
        if label == "now" || label == "today" {
            let feels = abs(cur.feels - cur.warm) >= 4 ? ", but it feels like \(degrees(cur.feels))" : ""
            let line = "It is \(degrees(cur.warm))\(warm ? "" : " and " + Self.called(cur.code))\(there)\(feels)."
            let goes = label == "now" ? "" : high >= cur.warm + 2 ? "It gets up to \(degrees(high)) later" : low <= cur.warm - 3 ? "It goes down to \(degrees(low)) later" : ""
            if warm || label == "now" { return goes.isEmpty ? line : "\(line) \(goes)." }
            if cur.code > 50 { return goes.isEmpty ? line : "\(line) \(goes)." }
            let wet = rain(hours, now)
            if goes.isEmpty { return line + " " + (wet.isEmpty ? "It stays dry." : rain(hours, now, alone: true)) }
            return "\(line) \(goes)" + (wet.isEmpty ? " and stays dry." : ", with \(wet).")
        }
        let lead = on.capital + there + ": " + degrees(low, high)
        if warm { return lead + "." }
        let wet = rain(hours, now, when: !part || today)
        return "\(lead), \(Self.mostly(hours))" + (wet.isEmpty ? " and dry." : ", with \(wet).")
    }

    /// Several days: one by one if they are few, else from the coldest to the warmest, and the days with rain.
    private func each(_ hours: [Hour], _ label: String, _ there: String, _ about: String, _ now: Date, tongue: Tongue = .en) -> String {
        let days = Dictionary(grouping: hours) { Self.midnight($0.at) }.sorted { $0.key < $1.key }, de = tongue == .de
        func name(_ d: Date) -> String { d == Self.midnight(now) ? (de ? "heute" : "today") : (de ? Self.deWeek[Self.weekday(d)] : Self.named(d)) }
        func both(_ h: [Hour]) -> String { degrees(h.map(\.warm).min() ?? 0, h.map(\.warm).max() ?? 0, tongue: tongue) }
        let lead = (de ? Self.deSpanLabel(label).capital : label.capital) + there + ": "
        if ["rain", "snow", "umbrella"].contains(about) {
            let chances = days.map { (name($0.key), Self.wet($0.value, snow: about == "snow").0) }, what = about == "snow" ? (de ? "Schnee" : "snow") : (de ? "Regen" : "rain")
            let sure = chances.filter { $0.1 >= 60 }.map(\.0), may = chances.filter { (30..<60).contains($0.1) }.map(\.0)
            if de {
                if sure.isEmpty { return lead + (may.isEmpty ? "kein \(what) in Sicht." : "\(what) möglich \(Self.listed(may, tongue: .de)).") }
                return lead + "\(what) wahrscheinlich \(Self.listed(sure, tongue: .de))" + (may.isEmpty ? "." : ", möglich \(Self.listed(may, tongue: .de)).")
            }
            if sure.isEmpty { return lead + (may.isEmpty ? "no \(what) in sight." : "\(what) is possible \(Self.listed(may)).") }
            return lead + "\(what) is likely \(Self.listed(sure))" + (may.isEmpty ? "." : ", and possible \(Self.listed(may)).")
        }
        if days.count <= 3 {
            return lead + days.map { d, h -> String in
                let (chance, top) = Self.wet(h)
                if de {
                    if chance >= 30, let top { return "\(name(d)) \(both(h)), \(Self.what(top, tongue: .de)) \(chance >= 60 ? "wahrscheinlich" : "möglich")" }
                    return "\(name(d)) \(both(h)), \(Self.mostly(h, tongue: .de)) und trocken"
                }
                if chance >= 30, let top { return "\(name(d)) \(both(h)), \(Self.what(top)) \(chance >= 60 ? "likely" : "possible")" }
                return "\(name(d)) \(both(h)), \(Self.mostly(h)) and dry"
            }.joined(separator: "; ") + "."
        }
        let likely = days.filter { Self.wet($0.value).0 >= 60 }
        if de {
            if likely.isEmpty { return lead + both(hours) + ". Kein Tag mit viel Regen." }
            let snow = likely.allSatisfy { d in Self.wet(d.value).1.map { Self.what($0) == "snow" } ?? false }
            return lead + both(hours) + ". \(snow ? "Schnee" : "Regen") wahrscheinlich " + (likely.count > days.count - 2 ? "fast jeden Tag." : "am \(Self.listed(likely.map { Self.deWeek[Self.weekday($0.key)] }, tongue: .de)).")
        }
        if likely.isEmpty { return lead + both(hours) + ". No day with much rain." }
        let snow = likely.allSatisfy { d in Self.wet(d.value).1.map { Self.what($0) == "snow" } ?? false }
        return lead + both(hours) + ". \(snow ? "Snow" : "Rain") is likely " + (likely.count > days.count - 2 ? "nearly every day." : "on \(Self.listed(likely.map { Self.named($0.key) })).")
    }
}

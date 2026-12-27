import Foundation

/// The weather without a model: "do I need an umbrella tomorrow?", "will it rain in Oslo on Friday?", "when is sunset?"
///
/// It comes from Open-Meteo.com: no key, no account. It gets the name of a town or its position, and only when the user asks. Their own town
/// is told once and stays in weather.json. The brain is not told about it, and no message of ours to anybody else holds it.
struct WeatherKnack: Knack {
    /// One request. A test gives its own.
    typealias Fetch = @Sendable (URL, Moment) throws -> Data
    var fetch: Fetch? = nil, clock: @Sendable () -> Date = { Date() }, units: @Sendable () -> WeatherUnits = { .current }

    let acts: Set<String> = ["weather"]
    let guide = #"""
    {"do":"weather","town":"Oslo","day":"friday","about":"rain"}  the forecast. Give only the town and day they named. "day": now, today, tonight, tomorrow morning, a weekday, weekend, week or 2026-12-31. "about": rain, snow, umbrella, coat, warm, wind, sunrise or sunset
    {"do":"weather","home":"Oslo"}  keeps the town they live in, only when they say which it is
    """#

    // MARK: what is kept

    struct Kept: Codable, Equatable {
        /// As they said it, and where that is once it had to be looked up.
        var home = "", place: WeatherPlace?
        /// What they asked before their town was known.
        var want: [String: String] = [:], asked: Date?
    }
    static let file = "weather"
    static let patience: TimeInterval = 90

    // MARK: what they say

    private static let week = WeatherSky.week.joined(separator: "|")
    private static let weekday = "(?:(?:on|for|next|this|coming) )*(?:" + week + ")", part = "(?:morning|afternoon|evening|night)"
    private static let day = Rule(#"\b(?:right now|now|currently|at the moment|(?:for )?tonight|at night|(?:in|during) the "# + part + "|(?:for )?(?:this|tomorrow|today|" + weekday + ")(?: in the)? " + part
        + "|(?:for )?(?:today|tomorrow)|later(?: on)?(?: today)?|" + weekday + #"|(?:(?:over|on|at|for|this|the|next|coming) )*weekend|(?:(?:over|for|in|this|the|next|coming|all) )*week|(?:(?:over|for|in|the) )*(?:next|coming) (?:few |couple of |\w+ )?days)\b"#)
    private static let owned = Rule(#"\b(today|tomorrow|tonight|weekend|week|"# + week + #")'s\b"#)
    private static let be = "(?: (?:is|be|been|like|look|looks|looking|going to|gonna|will|doing|still|get|getting|supposed to|likely to|it|there|any|a chance of|some|start|expected|too|very|really|to))*"
    private static let ask = "(?:(?:tell me|give me|check|get me|look up|do you know|let me know) )?(?:(?:what's|what is|whats|what|how's|how is|hows|how|what will|how will|what does|how does|if|whether) )?(?:the )?"
    private static let carry = "(?:do|will|would|should|shall) i (?:(?:have to|need to|want to|need|want|take|bring|wear|carry|pack|grab|be wearing|better) )+(?:(?:a|an|my|the|some|any) )?(?:(?:warm|light|winter|thick|big) )?"
    private static let sun = "(?:when's|when is|what time is|what time's|when does|what time does|when will|what time will) (?:the )?"
    /// The words, what they are about, and whether that is enough. The others want a day or "outside" as well: "how hot is it" may be the graphics card.
    private static let rules: [(Rule, String, Bool)] = [
        (ask + "(?:weather forecast|weather report|weather|forecast)" + be, "", true),
        ("(?:what's|what is|what will|how's|how is) it" + be + " like", "", false),
        ("(?:is it|will it|does it look like|is there|will there be|any|what's the chance of|what are the chances of|when will it|when is it going to)" + be + " (?:rain|raining|rainy|pouring|drizzling|showers)(?: (?:coming|expected))?", "rain", true),
        (carry + "(?:umbrella|rain ?coat|rain jacket)(?: with me)?", "umbrella", true),
        ("(?:is it|will it|does it look like|is there|will there be|any|when will it|when is it going to)" + be + " (?:snow|snowing)(?: (?:coming|expected))?", "snow", true),
        (carry + "(?:coat|jacket|sweater|hoodie|jumper)(?: with me)?", "coat", true),
        (ask + "(?:temperature|temp)" + be, "warm", true),
        ("how (?:warm|hot|cold|chilly) (?:is|will|does|it)" + be + "|(?:is it|will it)" + be + " (?:warm|hot|cold|freezing|chilly)", "warm", false),
        ("(?:is it|will it)" + be + " (?:nice|sunny|cloudy|foggy|dry)", "", false),
        ("how windy (?:is|will|does|it)" + be + "|(?:is it|will it)" + be + " windy", "wind", true),
        (sun + "(?:sun rise|sun come up|sunrise|sun up)|when (?:does|will) it get light", "sunrise", true),
        (sun + "(?:sun set|sun go down|sunset|sun down|sundown)|when (?:does|will) it get dark", "sunset", true),
    ].map { (Rule($0.0), $0.1, $0.2) }
    /// The cheap look first: nearly nothing that is said gets past it.
    private static let about = Rule(#"weather|forecast|\brain|pouring|drizzl|shower|umbrella|snow|coat|jacket|sweater|hoodie|jumper|\btemp|windy|\bsun|\bget (?:dark|light)\b|\bit\b.*\b(?:like|warm|hot|cold|freezing|chilly|nice|cloudy|foggy|dry)\b|\bhow (?:warm|hot|cold|chilly)|\blive in\b|\b(?:town|city)\b"#)
    private static let within = Rule("(.+?) (?:(?:over|down|up|out) )?(?:in|for|at|near|around) (.+)")
    private static let outside = Rule(" (?:outside|out there|outdoors|here)\\b"), degrees = Rule(" in (?:degrees )?(celsius|fahrenheit)\\b")
    private static let nameless = Rule("(?:the )?(?:weather|forecast|temp).*"), present = Rule("is it (?:still )?(?:raining|pouring|drizzling|snowing)")
    private static let here: Set<String> = ["here", "me", "home", "town", "my town", "our town", "my city", "my area", "the city", "this area", "my place", "my house"]

    private static let set = Rule("(?:(?:change|set|switch) (?:my |the )?(?:weather )?(?:town|city)(?: for the weather)? to|(?:my|our) (?:town|city)(?: for the weather)? is(?: now)?(?: called)?|(?:i|we) (?:now )?live in) (.+)|use (.+) for the weather")
    private static let drop = Rule("forget (?:my|which|what) (?:town|city)(?: (?:i live in|i'm in|it is))?|forget where i live"), which = Rule("(?:what's|what is|which is) my (?:town|city)|(?:which|what) (?:town|city) do i live in|where do i live")

    /// "On this page" and "there" are cut off as politeness before it gets here. With them it is not about the weather at home.
    private static let elsewhere = Rule(#"\b(?:page|screen|site|website|tab|browser|chrome|safari)$|(?<!\bout) there$"#)
    /// Another sentence behind the town. "St. Louis" is none.
    private static let more = Rule(#"[?!;:]\s+\S|(?<!\b[SsMmFf]t)\.\s+\S"#)

    func asked(_ said: String, _ text: String) -> [String: String]? { Self.meant(said, text) }

    static func meant(_ said: String, _ text: String) -> [String: String]? {
        guard said.count < 140, about.has(said) else { return nil }
        if drop.full(said) != nil { return ["do": "weather", "forget": "yes"] }
        if which.full(said) != nil { return ["do": "weather", "which": "yes"] }
        if let t = set.full(said)?.first { return isPlace(t) && !loose(t, text) ? ["do": "weather", "home": Words.original(t, in: text)] : nil }
        guard !elsewhere.has(Reflexes.civil(text)) else { return nil }

        var line = owned.replace(said, "$1"), out = ["do": "weather"]
        if let d = degrees.find(line) { out["unit"] = d[1]; line = degrees.replace(line, "") }
        let days = day.all(line).map { String(line[$0.range]) }
        guard days.count < 2 else { return nil }
        let bare = day.replace(line, " ").flat, open = outside.has(" " + bare), rest = outside.replace(bare, "")
        var tries: [(String, String?)] = [(rest, nil)]
        if let m = within.full(rest), let a = m[1], let b = m[2] { tries.append((a, b)) }
        for (words, name) in tries {
            guard let (_, what, alone) = rules.first(where: { $0.0.full(words) != nil }) else { continue }
            let town = name.flatMap { here.contains($0) ? nil : $0 }
            if let town {
                guard isPlace(town), !loose(town, text) else { return nil }
                if !words.contains("weather"), rest.contains("forecast for ") { return nil }              // "the forecast for Tesla" may be about money
            }
            let narrowed = !days.isEmpty || open || town != nil && !what.isEmpty
            if !alone, !narrowed { return nil }
            if !narrowed, name == nil, nameless.full(words) != nil { return nil }                          // "weather" alone is a button on many pages
            if let town { out["town"] = Words.original(town, in: text) }
            if !what.isEmpty { out["about"] = what }
            if let d = days.first { out["day"] = d } else if present.full(words) != nil { out["day"] = "now" } else if words.hasPrefix("when will it "), ["rain", "snow"].contains(what) || words.hasPrefix("when is it going") { out["day"] = "week" }
            return out
        }
        return nil
    }

    private static let never: Set<String> = Set("""
    and or but then if when because please with without that this these those my your his her our their i i'm we you it it's is are was to from a an here there me us him them while during after before so also not no who what what's where how why which something somewhere someone general \
    open go tell show click play send write search close set remind celsius fahrenheit degrees outside today tomorrow tonight morning afternoon evening night second seconds minute minutes hour hours day days week weeks month months year years once case \
    screen tab window mode browser chrome safari brave firefox edge arc word excel outlook numbers pages keynote spotify music discord youtube slack notes mail calendar app game games video picture movie document file folder background english \
    work school church lunch dinner breakfast football golf work running
    """.split(separator: " ").map(String.init))
    /// What a town or a life is said to be, and the first half of a name. "Great Falls" is a town, "great" is none.
    private static let states: Set<String> = Set("fear denial hell chaos poverty peace pain harmony sin hope trouble great nice small big tiny huge boring quiet loud noisy ugly dirty clean beautiful pretty lovely amazing awesome dead old safe dangerous flooded crowded terrible wonderful cool bad good really very too apartments long key fort port north south east west".split(separator: " ").map(String.init))
    /// No town ends there: more is about to be said.
    private static let begun: Set<String> = ["san", "new", "los", "las", "el", "st", "saint", "santa", "de", "of", "the", "upon", "am"]
    private static let the: Set<String> = ["hague", "woodlands", "dalles", "villages", "bronx"]

    /// Could this be the name of a town? Whether it is one, the service knows.
    static func isPlace(_ name: String) -> Bool {
        let w = Words.clean(name)
        guard let first = w.first, let last = w.last, w.count < 6, name.count < 50, never.isDisjoint(with: w), !begun.contains(last), w.count > 1 || !states.contains(first), !["very", "really", "too", "so", "pretty", "constant", "total"].contains(first) else { return false }
        if first == "the", w.count != 2 || !the.contains(last) { return false }
        if w.contains(where: { $0.contains(where: \.isNumber) }) { return w.count == 1 && first.count == 5 && Int(first) != nil }              // a ZIP code
        return first.count > 1
    }
    private static func loose(_ town: String, _ text: String) -> Bool {
        guard let first = Words.clean(town).first, let at = text.range(of: first, options: [.caseInsensitive, .diacriticInsensitive]) else { return false }
        return more.has(String(text[at.lowerBound...]))
    }

    // MARK: before and after

    /// A name that the user did not say goes out only with their yes: a page can want that, too. What stands behind a comma never goes out.
    func question(_ step: Step, spoken: String) -> String? {
        let heard = Set(Words.clean(spoken))
        func strange(_ k: String) -> String? {
            guard let name = step.string(k)?.flat, !name.isEmpty else { return nil }
            let front = String(name.prefix { $0 != "," }), w = Words.clean(k == "home" ? name : front)
            return !w.isEmpty && Set(w).isSubset(of: heard) ? nil : (k == "home" ? name : front).cut(60)
        }
        if let n = strange("home") { return "Keep “\(n)” as your town for the weather" }
        return strange("town").map { "Look up the weather in “\($0)”. That name goes to Open-Meteo.com" }
    }

    /// The service wants to be named beside what it gives.
    func told(_ step: Step) -> String {
        if step.string("home") != nil { return "Kept your town" }
        return step.string("forget") != nil ? "Forgot your town" : step.string("which") != nil ? "Looked up your town" : "Weather data by Open-Meteo.com"
    }

    // MARK: the answer

    func serve(_ step: Step, _ m: Moment) throws -> String {
        try m.check()
        let de = m.tongue == .de
        var kept = m.store.load(Self.file, Kept())
        if step.string("forget") != nil {
            guard !kept.home.isEmpty else { return de ? "Ich kenne deinen Wohnort nicht." : "I don't know your town." }
            try save(Kept(), was: kept, m)
            return de ? "Okay, ich habe deinen Wohnort vergessen." : "Okay, I forgot your town."
        }
        if step.string("which") != nil {
            if kept.home.isEmpty {
                return de ? "Ich kenne deinen Wohnort noch nicht. Sag zum Beispiel: „Ich wohne in Berlin“." : "I don't know your town. Say, for example, “I live in Oslo”."
            }
            return de ? "Dein Wohnort ist \(kept.place?.full ?? kept.home)." : "Your town is \(kept.place?.full ?? kept.home)."
        }
        if let home = step.string("home")?.flat, !home.isEmpty {
            guard home.count <= 60 else { throw Trouble("that is too long for the name of a town") }
            if let wide = Self.state(home) { throw wide }
            let waits = kept.asked.map { abs(clock().timeIntervalSince($0)) < Self.patience } ?? false, want = kept.want
            let name = Words.joined(home) == home ? home.capitalized : home                 // speech recognition may write it small
            let new = Kept(home: name)
            try save(new, was: kept, m)
            let okay = de ? "Okay, dein Wohnort ist \(name)." : "Okay, your town is \(name)."
            // Nothing is sent for this, unless they were asked for the town because they wanted the weather.
            return waits ? okay + " " + (try tell(want, new, m)) : okay
        }
        var want: [String: String] = [:]
        for k in ["town", "day", "about", "unit"] { if let v = step.string(k)?.flat, !v.isEmpty { want[k] = String(v.prefix(60)) } }
        if want["town"] == nil, kept.home.isEmpty {
            kept.want = want; kept.asked = clock()
            m.store.save(Self.file, kept)                    // if that fails, they only have to ask once more
            return de ? "In welchem Ort wohnst du? Sag zum Beispiel: „Ich wohne in Berlin“." : "Which town do you live in? Say, for example, “I live in Oslo”."
        }
        return try tell(want, kept, m)
    }

    private func save(_ new: Kept, was: Kept, _ m: Moment) throws {
        guard m.store.save(Self.file, new) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
        let store = m.store
        m.keep { guard store.save(Self.file, Kept(home: was.home, place: was.place)) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") } }
    }

    private func tell(_ want: [String: String], _ kept: Kept, _ m: Moment) throws -> String {
        guard fetch != nil || !m.practice else { throw Trouble("the weather is not looked up here") }
        let service = WeatherService(fetch: fetch ?? WeatherService.web), place: WeatherPlace
        if let town = want["town"] { place = try service.find(town, m) }
        else if let known = kept.place { place = known }
        else {
            place = try service.find(kept.home, m)
            var now = m.store.load(Self.file, Kept())
            if now.home == kept.home { now.place = place; m.store.save(Self.file, now) }             // so that its name need not be sent again
        }
        var units = self.units()
        if let u = want["unit"]?.lowercased() { units.fahrenheit = u.hasPrefix("f") }
        let sky = try service.sky(place, units, m)
        return try sky.say(want["day"] ?? "", want["about"]?.lowercased() ?? "", at: clock(), full: want["town"] != nil && place.rare, tongue: m.tongue)
    }

    /// The service does not know them, only hamlets of that name.
    private static let regions: Set<String> = Set("alabama alaska arizona arkansas california colorado connecticut delaware florida hawaii idaho illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri montana nebraska nevada ohio oklahoma oregon pennsylvania tennessee texas utah vermont virginia wisconsin wyoming".split(separator: " ").map(String.init))
        .union(["new hampshire", "new jersey", "new mexico", "north carolina", "north dakota", "rhode island", "south carolina", "south dakota", "west virginia"])
    static func state(_ name: String) -> Trouble? { regions.contains(WeatherService.fold(name)) ? Trouble("\(name.capitalized) is a whole state, so say which town") : nil }
}

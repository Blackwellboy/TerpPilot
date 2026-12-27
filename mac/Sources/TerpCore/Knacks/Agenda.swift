import Foundation

/// Something for a moment on the clock: an alarm, a reminder, or a request that is done then. It may come back.
struct Plan: Codable, Identifiable, Equatable, Sendable {
    enum Kind: String, Codable, Sendable { case alarm, reminder, run }
    var id = UUID(), kind: Kind, what: String
    /// The next time.
    var at: Date
    /// By the clock on the wall: nine stays nine when the clocks change. Nothing for "in twenty minutes".
    var hour: Int?, minute: Int?
    /// Monday is 0.
    var days: [Int]?
    /// Minutes.
    var every: Int?
    /// Where the clock on the wall was when `at` was worked out.
    var zone = ""
    var comesBack: Bool { days != nil || every != nil }
}
struct PlanBook: Codable, Equatable, Sendable {
    var plans: [Plan] = []
    /// For "snooze".
    var rang: Plan?, rangAt: Date?
}

/// Alarms, reminders and requests at a clock time, once or again and again, and how long a timer still has.
/// "In ten minutes" is a timer, and belongs to `Reflexes.clock`.
public struct AgendaKnack: Knack {
    var now: @Sendable () -> Date = { Date() }
    var calendar: @Sendable () -> Calendar = { var c = Calendar(identifier: .gregorian); c.timeZone = .current; return c }
    public init() {}
    init(now: @escaping @Sendable () -> Date, calendar: @escaping @Sendable () -> Calendar) { self.now = now; self.calendar = calendar }

    public let acts: Set<String> = ["alarm"]
    public let guide = """
    {"do":"alarm","at":"06:30","days":"weekdays"}  an alarm at a clock time. "days": daily, weekdays, weekends or mon,thu; or "on":"2026-03-05" for one day. A reminder: {"do":"alarm","kind":"reminder","at":"09:00","on":"2026-03-05","for":"to call Sam"}, or "every":45 (minutes) instead of a time. Something to do then: "kind":"run","for":"open my calendar", in the user's own words. Use this, not timer, for clock times and for what comes back. {"do":"alarm","cancel":"6:45"} drops one, {"do":"alarm","list":"all"} tells them
    """

    // MARK: the words

    private static let called: Set<String> = ["to", "about", "that", "for", "called", "named", "labeled"]
    private static let speaks = Rule(#"\b(?:wake|get me up|alarms?|remind|reminders?|reminding|waking|snooze)\b"#)
    private static let go = #"(?:(?:set|make|create|add|give me|start|put on) )?(?:up )?(?:(?:me )?(?:an?|another|the|my) )?"#
    private static let named = #"(?:to|about|that|for|called|named|labeled)"#
    private static let hasRest = [(true, Rule(#"(?:wake|get) me(?: up)? (.+)"#)), (true, Rule(go + #"(?:([a-z]+) )?alarm(?: clock)? (.+)"#)), (false, Rule(#"remind me (.+)"#)), (false, Rule(go + #"()reminder(?: for me)? (.+)"#))]
    private static let hasWhen = [(true, Rule(go + "(.+?) alarm(?: clock)?(?: (" + named + " .+))?")), (true, Rule(#"(.+) (?:wake|get) me(?: up)?(?: ((?:to|for) .+))?"#)), (false, Rule(#"(.+?) remind me ((?:to|about|that) .+)"#))]
    private static let begun = Rule(#"^(?:set|make|create|add|give me|start|put on|an?|another|my) "#)
    private static let noLabel: Set<String> = ["cancel", "delete", "remove", "clear", "stop", "change", "move", "turn", "snooze", "skip", "no", "not", "recurring", "repeating", "that", "this", "next", "which", "what", "every", "each", "is", "open", "on", "off", "first", "last", "one"]
    private static let vague = Rule(#"\b(?:this|these|those|every|each|next|weekly|monthly|yearly)\b|\b(?:to|about) (?:that|it)\b|^(?:that|it)$"#)          // a brain sees what is meant and can write it down
    private static let open = Rule(#" (?:in the (?:morning|afternoon|evening)|this (?:morning|afternoon|evening)|at night)$"#)
    private static let theirs = Rule(#"^to (?:(?:my|the|our|apple|apple's) )+calendar\b| (?:in|on|to|into) (?:(?:my|the|our|apple|apple's) )*calendar(?: app)?$"#)          // Apple's Calendar is meant
    private static let wakes = Rule(#"\b(?:wake me|get me up)\b"#)

    // What can be asked for at a time. "Add", "create" and "write" are not here: "tomorrow at nine, add a meeting" is about the calendar now.
    private static let doing = "open|launch|start|play|pause|resume|close|quit|mute|unmute|turn|switch|tell|read|give|check|refresh|reload|run|bring|pull|go|send|show|find|search|look|summarize|empty|lock"
    private static let verbs = Set(doing.split(separator: "|").map(String.init))
    private static let unclear: Set<String> = ["show", "find", "search", "look", "check", "tell", "give", "read"]          // "on Friday at three show me flights": when is that about?
    private static let more = Rule("\\b(?:and|then|but)(?: (?:then|also|please|can you))* (?:\(doing)|set|remind|wake)\\b")
    private static let polite = Rule(#"^(?:(?:please|can you|could you|i want you to|just|then|also) )+"#)
    private static let again = Rule(#"\b(?:every|each|everyday|daily|weekdays?|weekends?|[a-z]+days)\b"#)

    private static let kinds = "(alarm|reminder)s?"
    private static let lists = [#"(?:what|which) (?:other )?"# + kinds + #"(?: (?:do i have|have i got|did i set|are (?:set|on|there|coming up)|have i set))?(?: (?:set|on|coming up|left|today|tomorrow))?"#, #"(?:what are|list|show me|tell me|read me|read)(?: all)?(?: of)? (?:my|the) "# + kinds,
                                #"(?:do i have|are there|have i got) (?:any|an|a) "# + kinds + #"(?: (?:set|on|coming up))?"#, #"(?:when is|what time is|when's) (?:my|the)(?: next)? (alarm|reminder)(?: set(?: for)?)?"#, #"(?:when does|what time does) (?:my|the)(?: next)? (alarm) (?:ring|go off)"#].map { Rule($0) }
    private static let drop = "(?:cancel|delete|remove|clear|get rid of|turn off|switch off)"
    private static let drops = [Rule(drop + " (?:(?:the|my|that|this) )?(?:(.+?) )?(alarm|reminder)(?: (.+))?")], dropAll = Rule(drop + "(?: all(?: of)?)?(?: (?:my|the))? (alarm|reminder)s")
    private static let joined = Rule(#"\b(?:and|then|but|page|screen|app|button)\b"#), follows = Rule(#"^(?:to|about|that|for|called|named|at|on|every|each|tomorrow|tonight|today|from|in)\b"#)
    private static let ends = Rule(#"(?:stop|quit|don't|do not) ([a-z]+)(?: (.+?))?(?: any ?more)?"#)
    private static let snooze = Rule("snooze(?: (?:it|that|this|(?:the |my )?(?:alarm|reminder)))?(?: (?:for |in )?(?:another )?(.+))?")
    private static let left = [Rule(#"how (?:long|much time|much longer|many minutes)(?: (?:is|are|do i have|have i got))?(?: there)?(?: still)?(?: left| to go| remaining)?(?: (?:on|for|of|until|till|in))? (?:(?:the|my) )?(?:(.+?) )?timer(?: (?:is done|is up|is over|is finished|goes off|rings|ends|has left|left))?(?: for (?:the |my )?(.+))?"#),
                               Rule(#"how (?:long|much time)(?: is)?(?: still)? left(?: for (?:the|my) (.+))?"#), Rule(#"(?:what|which) timers(?: (?:do i have|are (?:running|on|set)|have i got))?(?: (?:running|set|on))?"#)]

    public func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count <= 200 else { return nil }
        // Most of what is said has nothing to do with a time.
        let words = said.split(separator: " ").map(String.init), first = words.first ?? ""
        let speaks = Self.speaks.has(said)
        if !speaks {
            if first == "how" || first == "what" || first == "which" { return Self.timeLeft(said) }
            guard ["at", "tomorrow", "tonight", "on", "today", "this", "in", "the", "stop", "quit", "don't", "do"].contains(first) || Self.again.has(said) else { return nil }
        }
        if Reflexes.clock(said) != nil { return nil }          // "remind me in ten minutes"
        let t = AgendaTime.tokens(said)
        if speaks { return Self.telling(said) ?? speaking(t.joined(separator: " "), text) }
        return Self.stopping(t.joined(separator: " ")) ?? request(t, text)
    }

    private static func timeLeft(_ said: String) -> [String: String]? {
        // "How long is left" may be about a film. Only one that says "timer" is surely about that.
        left.lazy.compactMap { $0.full(said) }.first.map { ["do": "alarm", "left": $0.first ?? (said.contains("timer") ? "timer" : "")] }
    }

    /// "What alarms do I have", "cancel the 6:45 alarm", "snooze".
    private static func telling(_ said: String) -> [String: String]? {
        if let m = lists.lazy.compactMap({ $0.full(said) }).first { return ["do": "alarm", "list": m.first ?? "all"] }
        if let m = dropAll.full(said) { return ["do": "alarm", "cancel": "all", "kind": m[1] ?? ""] }
        if let m = drops[0].full(said) {
            let name = [m[1], m[3]].compactMap { $0 }.joined(separator: " ")
            // "Delete the paragraph about the alarm", "remove the reminder icon": something on the screen.
            guard !joined.has(name), m[3].map({ follows.start($0) != nil }) ?? true else { return nil }
            if let before = m[1], case let (_, rest) = peel(AgendaTime.tokens(before)), rest.count > 2 || !bound.isDisjoint(with: rest) { return nil }
            return ["do": "alarm", "cancel": name.isEmpty ? "it" : name, "kind": m[2] ?? ""]
        }
        if let m = snooze.full(said) {
            guard let span = m[1] else { return ["do": "alarm", "snooze": "600"] }
            return Reflexes.seconds(span).flatMap { (60...86400).contains($0) ? ["do": "alarm", "snooze": String(Int($0))] : nil }
        }
        return stopping(said)
    }

    /// "Opening" is "open", "muting" is "mute", "running" is "run".
    private static let gerunds: [String: String] = {
        var all: [String: String] = [:]
        for v in verbs.union(["remind", "wake"]) {
            all[v] = v
            if v.hasSuffix("e") { all[v.dropLast() + "ing"] = v } else { all[v + "ing"] = v; all[v + String(v.suffix(1)) + "ing"] = v }
        }
        return all
    }()
    /// "Stop opening my calendar every weekday". Without the "every" it may be about what is going on right now.
    private static func stopping(_ said: String) -> [String: String]? {
        guard let m = ends.full(said), let v = gerunds[m[1] ?? ""] else { return nil }
        let rest = m[2] ?? ""
        switch v {
        case "remind": return rest.hasPrefix("me ") && !rest.hasPrefix("me before ") ? ["do": "alarm", "cancel": String(rest.dropFirst(3)), "kind": "reminder"] : nil
        case "wake":
            guard rest == "me" || rest.hasPrefix("me ") else { return nil }
            let when = Rule(#"^me(?: up)? ?"#).replace(rest, "")
            return when.isEmpty || AgendaTime.read(AgendaTime.tokens(when)) != nil ? ["do": "alarm", "cancel": when.isEmpty ? "it" : when, "kind": "alarm"] : nil
        default:
            guard again.has(rest), !rest.isEmpty, case let (when, name) = peel(AgendaTime.tokens(rest)), when?.every != nil || when?.often != nil, !name.isEmpty else { return nil }
            return ["do": "alarm", "cancel": v + " " + rest, "kind": "run"]
        }
    }

    /// An alarm or a reminder. Two things at once, or anything that is not clear, is for the brain.
    private func speaking(_ said: String, _ text: String) -> [String: String]? {
        let wake = Self.wakes.has(said)
        func finish(_ alarm: Bool, _ got: AgendaTime.When, _ name: String, _ label: String) -> [String: String]? {
            var got = got, name = name
            if ["daily", "weekday", "weekend"].contains(label) {
                guard got.day == nil, got.every == nil, got.often == nil else { return nil }
                got.every = AgendaTime.spans[label == "daily" ? label : label + "s"]
            } else if !label.isEmpty, label != "new" { if name.isEmpty { name = label } }
            if let t = got.time, t.part.isEmpty, !t.noon, Self.open.has(name) { return nil }          // "at nine to call Ana in the evening": is that nine in the evening, or what the call is?
            guard alarm || !name.isEmpty, !Self.vague.has(name), !Self.theirs.has(name), !Self.speaks.has(name), !Self.more.has(name), let when = AgendaTime.meant(got, alarm: alarm, wake: wake, now: now(), calendar()) else { return nil }
            var step = when; step["do"] = "alarm"; step["kind"] = alarm ? "alarm" : "reminder"
            if !name.isEmpty { step["for"] = Self.asHeard(name, text) }
            return step
        }
        for (alarm, rule) in Self.hasRest {
            guard let m = rule.full(said), let rest = m.groups.last ?? nil else { continue }
            let label = m.groups.count > 2 ? m[1] ?? "" : ""
            if !label.isEmpty, Self.noLabel.contains(label) || Self.begun.start(said) == nil && !["daily", "weekday", "weekend"].contains(label) { continue }
            if alarm, label.isEmpty || label == "new", let s = Self.span.full(rest)?[1].flatMap(Reflexes.seconds) { return (60...86400).contains(s) ? ["do": "alarm", "kind": "alarm", "seconds": String(Int(s))] : nil }          // "wake me in twenty minutes"
            let r = rest.split(separator: " ").map(String.init)
            var hit = Self.split(r, alarm)
            if hit == nil, r.count > 1, r[0] == "for" || r[0] == "to" && alarm { hit = Self.split(Array(r.dropFirst()), alarm) }          // "for tomorrow at seven"
            if let (got, name) = hit, let step = finish(alarm, got, name, label) { return step }
        }
        for (alarm, rule) in Self.hasWhen {
            guard let m = rule.full(said), let when = m[1], let got = AgendaTime.read(when.split(separator: " ").map(String.init)) else { continue }
            return finish(alarm, got, Self.name((m[2] ?? "").split(separator: " ").map(String.init)), "")
        }
        return nil
    }
    private static let span = Rule("(?:in|for) " + Reflexes.spans + "(?: from now)?")

    /// The words as they were heard, with their capitals. What was read as "6 pm" may have been "6pm", so without them if they are not there.
    private static func asHeard(_ name: String, _ text: String) -> String { Words.original(name, in: text) }

    /// What it is for, without the word in front. Only "to call mom" keeps it, because it is told as "Time to call mom".
    private static func name(_ t: [String]) -> String {
        guard t.count > 1, called.contains(t[0]) else { return "" }
        return (t[0] == "to" ? t : Array(t.dropFirst())).joined(separator: " ")
    }
    /// When, and what for, in either order, or the day in front and the time behind.
    private static func split(_ t: [String], _ alarm: Bool) -> (AgendaTime.When, String)? {
        if let got = AgendaTime.read(t) { return (got, "") }
        for i in t.indices.reversed() where i > 0 && i + 1 < t.count && called.contains(t[i]) {          // "at a quarter to seven to call mom"
            guard var got = AgendaTime.read(Array(t[..<i])) else { continue }
            let (what, behind) = tail(Array(t[(i + 1)...]), alarm)
            guard let behind else { return (got, name(Array(t[i...]))) }
            let dated = got.day != nil || got.every != nil
            if got.time != nil, behind.day != nil || behind.every != nil, behind.time == nil, !dated { return nil }          // "at five to get ready for the meeting on Friday": whose Friday is it?
            guard behind.time != nil, behind.day == nil, behind.every == nil, behind.often == nil, got.time == nil, got.often == nil else { return (got, name(Array(t[i...]))) }
            got.time = behind.time
            return (got, name([t[i]] + what))
        }
        guard called.contains(t[0]), case let (what, got?) = tail(t, alarm) else { return nil }
        return (got, name(what))
    }
    private static let bound: Set<String> = ["for", "by", "on", "of", "at", "to", "the", "before", "after", "until", "from", "since", "next", "last", "about", "with", "and"]
    /// What it is about, and the time at the end of it. "A ticket for Friday" has none.
    private static func tail(_ t: [String], _ alarm: Bool) -> ([String], AgendaTime.When?) {
        for i in t.indices.dropFirst() where i == 1 || !bound.contains(t[i - 1]) {
            if let got = AgendaTime.read(Array(t[i...]), tail: alarm ? "alarm" : "reminder") { return (Array(t[..<i]), got) }
        }
        return (t, nil)
    }

    /// "Every weekday at nine, open my calendar". One with "every" may have it at the end, too.
    private func request(_ t: [String], _ text: String) -> [String: String]? {
        func finish(_ got: AgendaTime.When, _ goal: String) -> [String: String]? {
            guard !Self.vague.has(goal), goal.contains(" "), Reflexes.clock(goal) == nil, var step = AgendaTime.meant(got, alarm: false, wake: false, now: now(), calendar()) else { return nil }
            step["do"] = "alarm"; step["kind"] = "run"; step["for"] = Self.asHeard(goal, text)
            return step
        }
        if t[0] == "for" { return nil }
        for k in t.indices.dropFirst().reversed() {
            guard let got = AgendaTime.read(Array(t[..<k])) else { continue }
            let goal = Self.polite.replace(t[k...].joined(separator: " "), ""), verb = String(goal.prefix { $0 != " " }), back = got.every != nil || got.often != nil
            guard Self.verbs.contains(verb), back ? got.often != nil || got.time != nil || !got.of.isEmpty : got.time != nil && (!got.time!.lead.isEmpty || got.day != nil) && !Self.unclear.contains(verb) else { return nil }
            return finish(got, goal)
        }
        guard Self.verbs.contains(t[0]), !["find", "search", "look", "send", "go"].contains(t[0]) else { return nil }
        for k in t.indices.dropFirst() where ["every", "each", "everyday", "daily", "on"].contains(t[k]) {
            guard let got = AgendaTime.read(Array(t[k...])), got.every != nil || got.often != nil, got.often != nil || got.time != nil || !got.of.isEmpty else { continue }
            let goal = t[..<k].joined(separator: " ")
            return Self.more.has(goal) ? nil : finish(got, goal)          // "open Mail and play music every day at nine": both of them?
        }
        return nil
    }

    // MARK: from a step to a plan

    static func plan(_ step: Step, now: Date, _ cal: Calendar) throws -> Plan {
        guard let kind = Plan.Kind(rawValue: step.string("kind") ?? "alarm") else { throw Trouble("that is no alarm, no reminder and no request") }
        let what = (step.string("for") ?? "").flat
        guard what.count <= 300 else { throw Trouble("that is too long to keep for later") }
        guard !what.unicodeScalars.contains(where: { [.control, .format].contains($0.properties.generalCategory) }) else { throw Trouble("there are characters in it that nobody can see") }
        if kind == .run {
            guard !what.isEmpty, !Words.isStop(what), Words.verdict(what) == nil else { throw Trouble("it needs something to do at that time") }
            // One that sets more of them would never end.
            guard !speaks.has(Words.joined(what)), Reflexes.clock(what) == nil, AgendaKnack().asked(Words.joined(what), what) == nil else { throw Trouble("a request for later can't set another one") }
        }
        if kind == .reminder, what.isEmpty { throw Trouble("a reminder needs to say what it is about") }
        var p = Plan(kind: kind, what: what, at: now, zone: cal.timeZone.identifier)
        if let s = step.double("seconds") {
            guard s >= 60, s <= 30 * 86400 else { throw Trouble("that is not a time I can set") }
            p.at = now.addingTimeInterval(s.rounded()); return p
        }
        if let n = step.double("every") {
            guard n >= (kind == .run ? 5 : 1), n <= 60 * 24 * 60 else { throw Trouble(n < 5 && n > 0 ? "that is too often. Every five minutes is the most" : "that is not a time I can set") }
            p.every = Int(n); p.at = now.addingTimeInterval(60 * Double(Int(n))); return p
        }
        guard let m = time.full((step.string("at") ?? "").trimmingCharacters(in: .whitespaces)), var h = Int(m[1] ?? ""), let minute = Int(m[2] ?? ""), minute < 60 else { throw Trouble("it needs a time, such as 18:30") }
        if let half = m[3] { guard (1...12).contains(h) else { throw Trouble("it needs a time, such as 18:30") }; h = h % 12 + (half.lowercased() == "p" ? 12 : 0) }
        guard h < 24 else { throw Trouble("it needs a time, such as 18:30") }
        p.hour = h; p.minute = minute
        let named = step.strings("days")
        if !named.isEmpty {
            var set = Set<Int>()
            for w in named.flatMap({ Words.clean($0.replacingOccurrences(of: ",", with: " ")) }) {
                if let s = AgendaTime.spans[w] { set.formUnion(s) } else if w.count > 2, let n = AgendaTime.days.firstIndex(where: { $0.hasPrefix(w) || w == $0 + "s" }) { set.insert(n) } else { throw Trouble("it needs days, such as daily, weekdays or mon") }
            }
            guard !set.isEmpty else { throw Trouble("it needs days, such as daily, weekdays or mon") }
            p.days = set.sorted()
            guard let next = following(p, after: now, cal) else { throw Trouble("that is not a time I can set") }
            p.at = next; return p
        }
        if let on = step.string("on"), !on.isEmpty {
            guard let d = AgendaTime.date(on, cal), let at = AgendaTime.stamp(d, h, minute, cal) else { throw Trouble("that is not a date") }
            guard at > now else { throw Trouble("that time is already over") }
            guard at.timeIntervalSince(now) < 5 * 366 * 86400 else { throw Trouble("that is too far away") }
            p.at = at; return p
        }
        var once = p; once.days = AgendaTime.spans["daily"]
        guard let next = following(once, after: now, cal) else { throw Trouble("that is not a time I can set") }
        p.at = next; return p
    }
    private static let time = Rule(#"(\d\d?):(\d\d)(?::00)?(?: ?([ap])\.?m\.?)?"#, .caseInsensitive)

    // MARK: when it is due

    /// The next time a plan that comes back is due, after this moment.
    static func following(_ p: Plan, after: Date, _ cal: Calendar) -> Date? {
        if let n = p.every, n > 0 { let step = Double(n) * 60; return p.at.addingTimeInterval(step * ((max(0, after.timeIntervalSince(p.at)) / step).rounded(.down) + 1)) }
        guard let days = p.days, let h = p.hour, let m = p.minute else { return nil }
        let today = cal.startOfDay(for: after)
        for k in 0..<9 { let d = AgendaTime.plus(k, today, cal); if days.contains(AgendaTime.weekday(d, cal)), let x = AgendaTime.stamp(d, h, m, cal), x > after { return x } }
        return nil
    }
    /// The last moment at which a plan that is due should have rung, however long the Mac was off.
    static func last(_ p: Plan, now: Date, _ cal: Calendar) -> Date {
        if let n = p.every, n > 0 { let step = Double(n) * 60; return p.at.addingTimeInterval(step * (now.timeIntervalSince(p.at) / step).rounded(.down)) }
        guard let days = p.days, let h = p.hour, let m = p.minute else { return p.at }
        let today = cal.startOfDay(for: now)
        for k in 0..<8 { let d = AgendaTime.plus(-k, today, cal); if days.contains(AgendaTime.weekday(d, cal)), let x = AgendaTime.stamp(d, h, m, cal), x <= now, x >= p.at { return x } }
        return p.at
    }
    /// Later than this it is not done any more, and not rung as if it were on time.
    static let grace = 180.0

    /// What is due now, and the book without it. Each at most once: what comes back moves on to its next time, however many it has missed.
    static func turn(_ book: PlanBook, now: Date, _ cal: Calendar) -> (PlanBook, [(plan: Plan, at: Date)]) {
        var book = book, hit: [(plan: Plan, at: Date)] = []
        let zone = cal.timeZone.identifier
        for i in book.plans.indices where book.plans[i].hour != nil && book.plans[i].zone != zone {          // in another country, half past six is half past six there
            let p = book.plans[i]
            var old = cal; old.timeZone = TimeZone(identifier: p.zone) ?? cal.timeZone
            let day = old.dateComponents([.year, .month, .day], from: p.at)
            if let y = day.year, let m = day.month, let d = day.day, let at = cal.date(from: DateComponents(year: y, month: m, day: d, hour: p.hour, minute: p.minute)) { book.plans[i].at = at }
            book.plans[i].zone = zone
        }
        for p in book.plans where p.at <= now {
            hit.append((p, last(p, now: now, cal)))
            let next = p.comesBack ? following(p, after: now, cal) : nil
            if let next, let i = book.plans.firstIndex(where: { $0.id == p.id }) { book.plans[i].at = next } else { book.plans.removeAll { $0.id == p.id } }
        }
        if let r = hit.last(where: { $0.plan.kind != .run && now.timeIntervalSince($0.at) <= grace }) { book.rang = r.plan; book.rangAt = now }
        return (book, hit)
    }
    static func news(_ hit: [(plan: Plan, at: Date)], now: Date, _ cal: Calendar) -> [Due] {
        var out: [Due] = [], missed: [String] = [], left: [String] = []
        for (p, at) in hit {
            let c = cal.dateComponents([.hour, .minute], from: at), when = AgendaTime.clock(c.hour ?? 0, c.minute ?? 0)
            if now.timeIntervalSince(at) <= grace {
                switch p.kind {
                case .run: out.append(.run(p.what))
                case .alarm: out.append(.ring("It's \(when)" + (p.what.isEmpty ? "" : p.what.hasPrefix("to ") ? ", time \(yours(p.what))" : ". \(yours(p.what).capital)")))
                case .reminder: out.append(.ring(p.what.hasPrefix("to ") ? "Time \(yours(p.what))" : "Reminder: \(yours(p.what))"))
                }
            } else if p.every == nil {          // one that comes every hour is back soon enough
                let said = AgendaTime.said(at, now: now, cal)
                if p.kind == .run { left.append("“\(p.what.cut(80))” \(said)") } else { missed.append((p.kind == .alarm ? "your alarm " : "a reminder ") + said + about(p)) }
            }
        }
        func list(_ all: [String]) -> String { all.count < 2 ? all.first ?? "" : (all.count > 4 ? "\(all.prefix(4).joined(separator: ", ")) and \(all.count - 4) more" : all.dropLast().joined(separator: ", ") + " and " + all.last!) }
        if !missed.isEmpty { out.append(.say("The Mac was asleep or I was closed, so you missed " + list(missed))) }
        if !left.isEmpty { out.append(.say("I did not do this, because the Mac was asleep or I was closed: " + list(left))) }
        return out
    }

    private static let lock = NSRecursiveLock()
    /// What has rung since the start. If the disk is full the file cannot say so, and it would ring again every other second.
    nonisolated(unsafe) private static var rung = Set<String>()
    static let file = "agenda"

    public func due(_ m: Moment) -> [Due] {
        Self.lock.lock(); defer { Self.lock.unlock() }
        let book = m.store.load(Self.file, PlanBook())
        guard !book.plans.isEmpty else { return [] }
        let t = now(), cal = calendar(), (new, hit) = Self.turn(book, now: t, cal)
        guard new != book else { return [] }
        m.store.save(Self.file, new)          // before anything is done, so that it is done once even if this program ends in the middle
        return Self.news(hit.filter { Self.rung.insert("\($0.plan.id) \(Int($0.at.timeIntervalSince1970))").inserted }, now: t, cal)
    }

    // MARK: in words

    private static func often(_ p: Plan) -> String {
        if let n = p.every { return n == 60 ? "every hour" : n == 1 ? "every minute" : n % 60 == 0 ? "every \(n / 60) hours" : "every \(n) minutes" }
        guard let d = p.days else { return "" }
        if d.count == 7 { return "every day" }
        if d == AgendaTime.spans["weekdays"] { return "every weekday" }
        let names = d.map { AgendaTime.days[$0].capital }
        return "every " + (names.count < 2 ? names.first ?? "" : names.dropLast().joined(separator: ", ") + " and " + names.last!)
    }
    static func moment(_ p: Plan, now: Date, _ cal: Calendar) -> String {
        guard p.comesBack else { return AgendaTime.said(p.at, now: now, cal) }
        return often(p) + (p.hour.map { " at " + AgendaTime.clock($0, p.minute ?? 0) } ?? "")
    }
    private static func about(_ p: Plan) -> String { p.what.isEmpty ? "" : p.what.hasPrefix("to ") ? " \(yours(p.what))" : ": \(yours(p.what))" }
    static func named(_ p: Plan, now: Date, _ cal: Calendar) -> String {
        let when = moment(p, now: now, cal)
        switch p.kind {
        case .alarm: return "an alarm \(when)" + about(p)
        case .reminder: return "a reminder \(when)" + about(p)
        case .run: return "“\(p.what.cut(80))” \(when)"
        }
    }
    /// Their words, said back to them: "to call my mom" is "to call your mom".
    static func yours(_ what: String) -> String {
        let turn = ["my": "your", "i": "you", "i'm": "you're", "i've": "you've", "i'll": "you'll", "me": "you", "mine": "yours", "myself": "yourself"]
        return iAm.replace(what, "you are").split(separator: " ").map { turn[$0.lowercased().replacingOccurrences(of: "’", with: "'")] ?? String($0) }.joined(separator: " ")
    }
    private static let iAm = Rule(#"\bi am\b"#, .caseInsensitive)

    public func told(_ step: Step) -> String {
        if step.string("cancel") != nil { return "Cancelled it" }
        if step.string("list") != nil { return "Looked at the alarms" }
        if step.string("left") != nil { return "Looked at the timers" }
        if step.string("snooze") != nil { return "Snoozed it" }
        return ["reminder": "Set a reminder", "run": "Planned it"][step.string("kind") ?? ""] ?? "Set an alarm"
    }

    // MARK: what needs a yes

    private static let timely = Rule(#"\b(?:every|each|everyday|daily|[a-z]+days?|today|tomorrow|tonight|noon|midnight|morning|afternoon|evening|night|later|o'clock|at|in|on|wake|remind\w*|alarms?)\b"#)
    private static let takes = Rule(#"\b(?:cancel|delete|remove|clear|get rid of|turn off|switch off|stop|drop|don't|do not|no longer|forget|change|move)\b"#)
    private static let small: Set<String> = ["the", "a", "an", "my", "your", "and", "then", "in", "on", "to", "it", "of", "for", "at", "is", "me", "with"]
    /// A page could talk a model into a request that is done tomorrow, when nobody remembers where it came from. Every word of such a one has to be the user's own.
    public func question(_ step: Step, spoken: String) -> String? {
        let said = Set(Words.clean(spoken)), all = Words.joined(spoken)
        for k in ["list", "left", "snooze"] where step.string(k) != nil { return nil }
        if let c = step.string("cancel") { return Self.takes.has(all) ? nil : "Cancel the \(step.string("kind") == "reminder" ? "reminder" : "alarm") “\(c.flat.cut(80))”" }
        guard let p = try? Self.plan(step, now: now(), calendar()) else { return nil }          // it will not be set either
        let own = Set(Words.clean(p.what)).subtracting(Self.small), new = own.subtracting(said)
        let timely = Self.timely.has(all) && (!p.comesBack || Self.again.has(all))
        let when = Self.moment(p, now: now(), calendar())
        if p.kind == .run { return new.isEmpty && timely ? nil : "Do this \(when): “\(p.what)”" }
        return timely && new.count <= own.count / 3 ? nil : "Set \(p.kind == .alarm ? "an alarm" : "a reminder") \(when)" + (p.what.isEmpty ? "" : ": “\(p.what)”")
    }

    // MARK: the doing

    public func serve(_ step: Step, _ m: Moment) throws -> String {
        try m.check()
        Self.lock.lock(); defer { Self.lock.unlock() }
        let t = now(), cal = calendar(), store = m.store
        if let name = step.string("left") { return try Self.remaining(store.load("timers", [Alarm]()), name, now: t) }
        var book = store.load(Self.file, PlanBook())
        if let kind = step.string("list") { return Self.told(book.plans, store.load("timers", [Alarm]()), Plan.Kind(rawValue: kind), now: t, cal) + (kind == "reminder" ? Self.apple : "") }
        func save() throws { guard store.save(Self.file, book) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") } }
        if let c = step.string("cancel") {
            guard c.count <= 300 else { throw Trouble("that name is too long") }          // every part of it is tried as a time
            let kind = Plan.Kind(rawValue: step.string("kind") ?? "")
            let hit = Self.find(c, kind, book.plans, now: t, cal), all = Words.joined(c) == "all"
            if hit.isEmpty {          // what was asked for with "in ten minutes" is a timer, and the brain can drop that
                if kind != .alarm, kind != .run, !store.load("timers", [Alarm]()).isEmpty { throw Pass() }
                let some = kind == nil ? book.plans : book.plans.filter { $0.kind == kind }, one = kind == .reminder ? "reminder" : kind == .run ? "request" : "alarm"
                throw Trouble(some.isEmpty ? "there is no \(one) set" : "I have no \(one) like that. There is " + some.prefix(3).map { Self.named($0, now: t, cal) }.joined(separator: ", ") + (some.count > 3 ? " and more" : ""))
            }
            guard all || hit.count == 1 else { throw Trouble("there are \(hit.count) of them: " + hit.prefix(4).map { Self.named($0, now: t, cal) }.joined(separator: ", ") + ". Say which one") }
            book.plans.removeAll { p in hit.contains { $0.id == p.id } }
            try save(); m.keep { try put(hit, store) }
            return hit.count == 1 ? "Cancelled \(Self.named(hit[0], now: t, cal))." : "Cancelled all \(hit.count)."
        }
        var p: Plan
        if let s = step.double("snooze") {
            guard (60...86400).contains(s) else { throw Trouble("that is not a time I can set") }
            guard let r = book.rang, let at = book.rangAt, t.timeIntervalSince(at) < 1800 else { throw Pass() }          // nothing rang: it is a button on the screen
            p = Plan(kind: r.kind, what: r.what, at: t.addingTimeInterval(s)); book.rang = nil
            book.plans.append(p); try save(); m.keep { try drop(p.id, store) }
            return "Okay, again in \(Reflexes.lasting(Int(s)))."
        }
        p = try Self.plan(step, now: t, cal)
        if let same = book.plans.first(where: { $0.kind == p.kind && $0.what.lowercased() == p.what.lowercased() && $0.days == p.days && $0.every == p.every && $0.hour == p.hour && $0.minute == p.minute && (p.comesBack || abs($0.at.timeIntervalSince(p.at)) < 1) }) { return "That is already set: \(Self.named(same, now: t, cal))." }
        guard book.plans.count < 100 else { throw Trouble("there are a hundred of them already. Cancel some first") }
        book.plans.append(p); try save()
        let id = p.id; m.keep { try drop(id, store) }
        let when = Self.moment(p, now: t, cal)
        switch p.kind {
        // The clock of a sleeping Mac rings nothing, so whoever relies on it has to know.
        case .alarm: return "Okay, the alarm rings \(when)" + Self.about(p) + ". Keep the Mac awake and me running for it."
        case .reminder: return "Okay, I'll remind you \(when)" + Self.about(p) + "."
        case .run: return "Okay, \(when) I'll do this: \(Self.yours(p.what))."
        }
    }
    func drop(_ id: UUID, _ store: Store) throws {
        Self.lock.lock(); defer { Self.lock.unlock() }
        var book = store.load(Self.file, PlanBook())
        guard book.plans.contains(where: { $0.id == id }) else { throw Trouble("that is over already") }
        book.plans.removeAll { $0.id == id }
        guard store.save(Self.file, book) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
    }
    /// Back again. Nothing whose time has passed in the meantime rings for it.
    private func put(_ old: [Plan], _ store: Store) throws {
        Self.lock.lock(); defer { Self.lock.unlock() }
        var book = store.load(Self.file, PlanBook())
        let t = now(), cal = calendar()
        let back = old.compactMap { p -> Plan? in var p = p; if p.at <= t { guard let next = Self.following(p, after: t, cal) else { return nil }; p.at = next }; return p }
        guard !back.isEmpty else { throw Trouble("its time is over already") }
        book.plans += back
        guard store.save(Self.file, book) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
    }

    /// The longest part of the words that is about a time, and what is left.
    private static func peel(_ t: [String]) -> (AgendaTime.When?, [String]) {
        for n in stride(from: t.count, to: 0, by: -1) { for i in 0...(t.count - n) { if let w = AgendaTime.read(Array(t[i..<(i + n)])) { return (w, Array(t[..<i] + t[(i + n)...])) } } }
        return (nil, t)
    }
    private static let idle: Set<String> = ["the", "my", "a", "an", "for", "at", "on", "about", "to", "that", "called", "named", "one", "it", "timer", "timers", "alarm", "reminder", "me", "from", "and", "please"]
    /// Which ones are meant by "6:45", "laundry" or "to call Sam every day".
    static func find(_ name: String, _ kind: Plan.Kind?, _ plans: [Plan], now: Date, _ cal: Calendar) -> [Plan] {
        let some = plans.filter { kind == nil || $0.kind == kind }, said = Words.joined(name)
        if ["all", "it", ""].contains(said) { return some }
        func fits(_ p: Plan, _ when: AgendaTime.When?, _ rest: [String]) -> Bool {
            guard Set(rest).subtracting(idle).isSubset(of: Set(Words.clean(p.what))) else { return false }
            guard let when else { return true }
            if let t = when.time {
                let c = cal.dateComponents([.hour, .minute], from: p.at), h = p.hour ?? c.hour ?? 0
                guard t.m == p.minute ?? c.minute, t.h % 12 == h % 12, !t.sure || t.h == h, t.part.isEmpty || t.part == "midnight" || t.part == "night" || ["am", "morning"].contains(t.part) == (h < 12) else { return false }
            }
            if let d = when.every, p.days != d { return false }
            if let n = when.often, p.every != n { return false }
            switch when.day {
            case .week(let n)?: return p.days?.contains(n) ?? (AgendaTime.weekday(p.at, cal) == n)
            case .near(let n)?, .after(let n)?: return cal.isDate(p.at, inSameDayAs: AgendaTime.plus(n, now, cal))
            case .date(let d, let m, _)?: return cal.component(.day, from: p.at) == d && (m == nil || cal.component(.month, from: p.at) == m)
            case nil: return true
            }
        }
        let t = AgendaTime.tokens(said), whole = some.filter { fits($0, nil, t) }          // "to be home at six" is a name
        if !whole.isEmpty, !Set(t).isSubset(of: idle) { return whole }
        let (when, rest) = peel(t)
        return when == nil ? [] : some.filter { fits($0, when, rest) }
    }

    /// There are two places for reminders, and these are not all of them.
    static let apple = " Apple's Reminders app has its own. For those, ask what's in Reminders."
    static func told(_ plans: [Plan], _ timers: [Alarm], _ kind: Plan.Kind?, now: Date, _ cal: Calendar) -> String {
        var some = plans.filter { kind == nil || $0.kind == kind }.sorted { $0.at < $1.at }.map { named($0, now: now, cal) }
        if kind != .alarm { some += timers.filter { $0.at > now && ($0.what.hasPrefix("to ") || kind == nil) }.map { "a reminder \(AgendaTime.said($0.at, now: now, cal))" + ($0.what.isEmpty ? "" : $0.what.hasPrefix("to ") ? " \(yours($0.what))" : ": \($0.what)") } }
        let one = kind == .reminder ? "reminder" : kind == .run ? "request" : "alarm"
        guard !some.isEmpty else {
            let others = plans.sorted { $0.at < $1.at }
            return "No \(one) is set." + (others.isEmpty ? "" : " There is " + others.prefix(2).map { named($0, now: now, cal) }.joined(separator: " and ") + ".")
        }
        if some.count == 1 { return "You have \(some[0])." }
        let shown = some.prefix(5)
        return "You have \(some.count): " + (some.count > 5 ? shown.joined(separator: ", ") + ", and \(some.count - 5) more." : shown.dropLast().joined(separator: ", ") + ", and \(shown.last!).")
    }

    static func remaining(_ timers: [Alarm], _ name: String, now: Date) throws -> String {
        let run = timers.filter { $0.at > now }.sorted { $0.at < $1.at }, want = Set(Words.clean(name)).subtracting(idle)
        guard !run.isEmpty else { if name.hasPrefix("timer") { return "No timer is running." }; throw Pass() }
        let hit = want.isEmpty ? run : run.filter { want.isSubset(of: Words.clean($0.what)) }
        guard !hit.isEmpty else { throw Pass() }          // "how long is left for the download"
        func long(_ a: Alarm) -> String { let s = max(1, Int(a.at.timeIntervalSince(now).rounded())); return Reflexes.lasting(s > 600 ? (s + 30) / 60 * 60 : s) }
        if hit.count == 1 { return long(hit[0]) + " left" + (hit[0].what.isEmpty ? "." : hit[0].what.hasPrefix("to ") ? " \(yours(hit[0].what))." : " for \(hit[0].what).") }
        return hit.prefix(4).map { ($0.what.isEmpty ? "The timer" : $0.what.hasPrefix("to ") ? "The one \(yours($0.what))" : "\($0.what.capital)") + " has \(long($0)) left" }.joined(separator: ". ") + (hit.count > 4 ? ". And there are \(hit.count - 4) more." : ".")
    }

    public func facts(_ m: Moment) -> String {
        let t = now(), cal = calendar(), all = m.store.load(Self.file, PlanBook()).plans.sorted { $0.at < $1.at }
        return all.isEmpty ? "" : "Alarms and plans: " + all.prefix(12).map { "\($0.kind.rawValue) \(Self.moment($0, now: t, cal))" + ($0.what.isEmpty ? "" : " \($0.what.cut(80).json)") }.joined(separator: ", ")
    }
}

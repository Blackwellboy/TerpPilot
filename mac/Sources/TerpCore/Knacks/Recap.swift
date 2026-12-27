import Foundation

/// What was asked and done before, from the history the app keeps; what one can say here; and what is new in the window in front.
///
/// The history is only read, and only when somebody asks: it can hold 500 entries.
struct RecapKnack: Knack {
    let acts: Set<String> = ["recap", "copyanswer", "tips", "whatchanged"]
    let guide = """
    {"do":"recap","of":"did","when":"yesterday"}   the history, only when they ask about it. "of": just (the last thing you did), again (what you said last), mine (what they said last), asked, did, or used (how often). "when", for the last three: today, yesterday, this morning, last night, last hour, this week, or none for everything
    {"do":"copyanswer"}  puts your last answer on the clipboard, if they ask
    {"do":"tips"}  for "what can you do?"
    {"do":"whatchanged"}  what is new in this window since they last asked
    """

    // MARK: the words

    private static let first: Set<String> = ["what", "what's", "whats", "say", "repeat", "copy", "how", "help", "show", "come"]
    private static let when = #"(?:(?:so far |earlier )?today|today so far|yesterday|this (?:morning|afternoon|evening|week)|tonight|last night|(?:in |over |during |within )?the (?:last|past) hour)"#
    private static let rules: [(Rule, [String: String])] = [
        (#"what (?:did you (?:just |last )?do(?: just)?|have you just done|was the last thing (?:that )?you did)"#, ["do": "recap", "of": "just"]),
        (#"(?:say|repeat) (?:(?:that|it|this) )?(?:again|once more|one more time)|repeat (?:that|what you(?: just)? said|your (?:last )?(?:answer|reply))|what did you(?: just)? say|come again"#, ["do": "recap", "of": "again"]),
        (#"what (?:did i (?:just|last) (?:ask(?: you)?|say|tell you)|was the last thing (?:that )?i (?:asked|told|said to) you)"#, ["do": "recap", "of": "mine"]),
        (#"what (?:did i ask|have i asked)(?: (?:you|for|you for|you to do))?(?: (WHEN))?"#, ["do": "recap", "of": "asked"]),
        (#"what (?:did you do|have you done|did you get done|all did you do)(?: (WHEN))"#, ["do": "recap", "of": "did"]),
        (#"how (?:much|often|many times) (?:(?:have|did) i (?:used?|asked?|talk(?:ed)? to) you)(?: (WHEN))?|how many (?:things|questions|times) (?:have|did) i ask(?:ed)? you(?: (WHEN))?"#, ["do": "recap", "of": "used"]),
        (#"copy (?:that answer|your (?:last )?(?:answer|reply|response)|what you(?: just)? said)(?: to (?:the |my )?clipboard)?"#, ["do": "copyanswer"]),
        (#"help|(?:show me )?what (?:all |else )?(?:can you|you can) do(?: here| (?:in|with) this (?:app|window))?|what (?:all |else )?can i (?:say|ask you|say to you|ask you to do)(?: here| in this (?:app|window))?"#, ["do": "tips"]),
        (#"what(?:'s|s| is| has|'s been| has been)? (?:changed|new|different)(?: here| in (?:this|the) (?:window|app))? since (?:(?:i|we|you) (?:last|have last) (?:looked|checked|asked)(?: here| at (?:it|this|this window))?|(?:the |my )?last (?:time|look)(?: (?:i|we|you) (?:looked|checked|asked))?)|what(?:'s|s| is| has)? changed (?:here|in this window)"#, ["do": "whatchanged"]),
    ].map { (Rule($0.0.replacingOccurrences(of: "WHEN", with: when)), $0.1) }

    func asked(_ said: String, _ text: String) -> [String: String]? { Self.step(said) }
    static func step(_ said: String) -> [String: String]? {
        guard let w = said.split(separator: " ", maxSplits: 1).first, first.contains(String(w)), said.count < 100 else { return nil }
        for (rule, raw) in rules {
            guard let m = rule.full(said) else { continue }
            guard let w = m.first else { return raw }
            return raw.merging(["when": w]) { $1 }
        }
        return nil
    }

    // MARK: before and after

    private static let past = Rule(#"\b(?:did|have|has|what|when|everything|anything|things?) (?:have )?(?:you|we) (?:\w+ )?(?:do|done|did|say|said|tell|told|answer|answered)\b|\bi(?:'ve)? (?:\w+ )?(?:ask|asked|say|said|tell|told|use|used) (?:you|terp)\b|\b(?:did|have) i (?:\w+ )?(?:ask|asked|say|said|tell|told|use|used)\b|\byour (?:last )?(?:answer|reply)\b|\bour (?:talk|history)\b"#), copies = Rule(#"\b(?:copy|clipboard|copied)\b"#)
    /// A page may have talked a model into it. What was said before is nobody's business, and the clipboard may hold something.
    func question(_ step: Step, spoken: String) -> String? {
        let said = Words.joined(spoken)
        if Self.step(Reflexes.plain(spoken))?["do"] == step.act { return nil }
        switch step.act {
        case "recap": return Self.past.has(said) ? nil : "Look up what you asked me before?"
        case "copyanswer": return Self.copies.has(said) ? nil : "Put my last answer on the clipboard, in place of what is there?"
        default: return nil
        }
    }
    func quiet(_ step: Step) -> Bool { step.act == "whatchanged" }
    func told(_ step: Step) -> String {
        switch step.act {
        case "copyanswer": "Copied my answer"
        case "tips": "Gave three examples"
        case "whatchanged": "Compared the window with the last look"
        default: "Looked in the history"
        }
    }
    func serve(_ step: Step, _ m: Moment) throws -> String {
        switch step.act {
        case "tips": return Self.tips(m)
        case "whatchanged": return try Self.changed(m)
        case "copyanswer":
            let answer = try Self.last(m) { !Self.echoes($0) && !$0.say.isEmpty && [.done, .answer, .ask, .unproven].contains($0.status) }.say
            guard !m.practice else { throw Trouble("the clipboard is not touched in practice") }
            #if canImport(AppKit)
            try RecapMac.copy(answer)
            return "Copied: “\(answer.flat.cut(60))”"
            #else
            throw Trouble("that only works on a Mac")
            #endif
        default: return try Self.recap(step.string("of") ?? "just", step.string("when") ?? "", m)
        }
    }

    // MARK: the history

    private static func own(_ r: Record) -> [String: String]? { step(Reflexes.plain(r.goal)) }
    /// "Say that again" and "copy that answer" are about what was said before them.
    private static func echoes(_ r: Record) -> Bool { own(r).map { $0["do"] == "copyanswer" || $0["of"] == "again" } ?? false }

    /// The newest that fits. If it is from something private, that is said, and no older one is taken for it.
    private static func last(_ m: Moment, _ fits: (Record) -> Bool) throws -> Record {
        for r in m.store.load("history", [Record]()) {
            try m.check()
            guard fits(r) else { continue }
            if m.isPrivate(r.app) { throw Trouble("the last one was in something you keep private") }
            return r
        }
        throw Trouble("there is nothing in my history yet")
    }

    static func recap(_ of: String, _ when: String, _ m: Moment, now: Date = Date(), calendar: Calendar = .current) throws -> String {
        switch of {
        case "again": return try last(m) { !echoes($0) && !$0.say.isEmpty }.say
        case "mine":
            let r = try last(m) { own($0) == nil }
            return "You said “\(r.goal.flat.cut(120))”, \(ago(r.at, now, calendar))."
        case "just": return deed(try last(m) { own($0) == nil }, now, calendar)
        case "asked", "did", "used":
            guard let span = span(when, now, calendar) else { throw Trouble("I can only look up today, yesterday, this week, last night, the last hour, or a part of today") }
            let all = m.store.load("history", [Record]())
            var here: [Record] = []
            for r in all {
                try m.check()
                guard span.time.contains(r.at), of == "used" || !m.isPrivate(r.app) && own(r) == nil else { continue }
                here.append(r)
            }
            // It keeps only so many. Then the beginning may be missing, and a number is not the whole one.
            let short = all.count >= 500 && all.last.map { $0.at > span.time.start } ?? false
            return of == "used" ? used(here, span.name, short, calendar) : of == "did" ? did(here, span.name, short) : asked(here, span.name, short)
        default: throw Trouble("I don't know what to look up in the history")
        }
    }

    /// The time these words mean, and how to begin a sentence with it. No words: everything.
    static func span(_ words: String, _ now: Date, _ calendar: Calendar) -> (time: DateInterval, name: String)? {
        let w = Words.clean(words), day = calendar.startOfDay(for: now)
        // By the clock on the wall, also on the two days a year that have no 24 hours.
        func at(_ hour: Int, _ of: Date) -> Date { hour == 24 ? calendar.date(byAdding: .day, value: 1, to: of) ?? of : calendar.date(bySettingHour: hour, minute: 0, second: 0, of: of) ?? of }
        func part(_ a: Int, _ b: Int, _ name: String) -> (time: DateInterval, name: String) { (DateInterval(start: at(a, day), end: max(at(a, day), at(b, day).addingTimeInterval(-0.001))), name) }
        guard let before = calendar.date(byAdding: .day, value: -1, to: day) else { return nil }
        if w.isEmpty { return (DateInterval(start: .distantPast, end: .distantFuture), "") }
        if w.contains("hour") { return (DateInterval(start: now.addingTimeInterval(-3600), end: now), "In the last hour") }
        if w.contains("night"), w.contains("last") { return (DateInterval(start: at(18, before), end: at(5, day)), "Last night") }
        if w.contains("yesterday") { return w.count == 1 ? (DateInterval(start: before, end: day.addingTimeInterval(-0.001)), "Yesterday") : nil }
        if w.contains("morning") { return part(0, 12, "This morning") }
        if w.contains("afternoon") { return part(12, 18, "This afternoon") }
        if w.contains("evening") || w.contains("tonight") { return part(18, 24, "This evening") }
        if w.contains("week") { return w.contains("last") ? nil : calendar.dateInterval(of: .weekOfYear, for: now).map { ($0, "This week") } }
        return w.contains("today") ? part(0, 24, "Today") : nil
    }

    static func ago(_ d: Date, _ now: Date, _ calendar: Calendar) -> String {
        let s = Int(now.timeIntervalSince(d))
        if s < 60 { return "just now" }
        if s < 3600 { return s < 120 ? "a minute ago" : "\(s / 60) minutes ago" }
        if s < 12 * 3600 { return s < 7200 ? "an hour ago" : "\(s / 3600) hours ago" }
        if calendar.isDate(d, inSameDayAs: now) { return "earlier today" }
        if let y = calendar.date(byAdding: .day, value: -1, to: now), calendar.isDate(d, inSameDayAs: y) { return "yesterday" }
        return "on " + date(d, calendar)
    }
    private static func date(_ d: Date, _ calendar: Calendar) -> String {
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.calendar = calendar; f.timeZone = calendar.timeZone; f.dateFormat = "MMMM d"
        return f.string(from: d)
    }
    /// "a", "a and b", "a, b and c".
    static func list(_ l: [String], _ word: String = "and") -> String { l.count < 2 ? l.first ?? "" : l.dropLast().joined(separator: ", ") + " \(word) " + l.last! }
    private static func many(_ n: Int, _ one: String, _ more: String? = nil) -> String { n == 1 ? "one \(one)" : "\(n) \(more ?? one + "s")" }
    private static func ended(_ s: String) -> String { s.last.map { ".!?…”".contains($0) } ?? true ? s : s + "." }

    /// The last thing: what was asked, each step, and how it ended.
    static func deed(_ r: Record, _ now: Date, _ calendar: Calendar) -> String {
        var s = "You asked “\(r.goal.flat.cut(80))”, \(ago(r.at, now, calendar))."
        let steps = r.steps.map { $0.flat.cut(60) }
        if !steps.isEmpty { s += " What I did: " + (steps.count > 4 ? steps.prefix(3).joined(separator: ", ") + " and \(steps.count - 3) more steps" : list(steps)) + "." }
        let say = r.say.flat
        // "Volume 30" once is enough.
        if !say.isEmpty, !(r.steps.count == 1 && Words.joined(r.steps[0]) == Words.joined(say)) { s += (steps.isEmpty ? " I said: " : " Then I said: ") + ended(say.cut(160)) }
        return s
    }
    private static func latest(_ l: [Record]) -> String {
        var seen: Set<String> = []
        let three = l.filter { seen.insert(Words.joined($0.goal)).inserted }.prefix(3).map { "“\($0.goal.flat.cut(60))”" }
        return list(three.reversed())
    }
    private static let cutOff = " My history does not go back further, so there may have been more."
    static func asked(_ l: [Record], _ name: String, _ short: Bool = false) -> String {
        guard !l.isEmpty else { return nothing(name) }
        let begin = name.isEmpty ? "You" : name + " you"
        return begin + " asked me " + (l.count == 1 ? "one thing: \(latest(l))." : l.count <= 3 ? "\(l.count) things: \(latest(l))." : "\(l.count) things. The last were \(latest(l)).") + (short ? cutOff : "")
    }
    static func did(_ l: [Record], _ name: String, _ short: Bool = false) -> String {
        guard !l.isEmpty else { return nothing(name) }
        let done = l.filter { $0.status == .done }, told = l.filter { $0.status == .answer }.count, open = l.filter { ![.done, .answer, .ask].contains($0.status) }.count
        var parts: [String] = []
        if !done.isEmpty { parts.append("did " + many(done.count, "thing") + " for you") }
        if told > 0 { parts.append("answered " + many(told, "question")) }
        var s = (name.isEmpty ? "I " : name + " I ") + (parts.isEmpty ? "finished nothing" : parts.joined(separator: " and ")) + "."
        if !done.isEmpty { s += (done.count > 3 ? " The last were " : done.count == 1 ? " It was " : " They were ") + latest(done) + "." }
        if open > 0 { s += " " + (open == 1 ? "One was" : "\(open) were") + " not finished, or I could not confirm it." }
        return s + (short ? cutOff : "")
    }
    static func used(_ l: [Record], _ name: String, _ short: Bool, _ calendar: Calendar) -> String {
        guard let first = l.last else { return nothing(name) }
        let begin = name.isEmpty ? "Since \(date(first.at, calendar)) you" : name + " you"
        let quick = l.filter { !$0.usedModel }.count, s = l.reduce(0) { $0 + max(0, $1.ms) } / 1000
        let work = s < 1 ? "less than a second" : s < 60 ? many(s, "second") : s < 3600 ? many(s / 60, "minute") : "\(many(s / 3600, "hour"))" + (s % 3600 >= 60 ? " and " + many(s % 3600 / 60, "minute") : "")
        return begin + " asked me \(many(l.count, "thing")). " + (quick == l.count ? "None needed a model" : quick == 0 ? "All went to a model" : "\(quick == 1 ? "One" : String(quick)) of them needed no model") + ", and I worked for \(work)." + (short ? cutOff : "")
    }
    private static func nothing(_ name: String) -> String { name.isEmpty ? "There is nothing in my history yet." : "I have nothing in my history for \(name.prefix(1).lowercased() + name.dropFirst())." }

    // MARK: what one can say here

    enum Place: Hashable, Sendable { case browser, video, mail, files, editor, terminal, music, any }
    static func place(_ s: Screen?) -> Place {
        guard let s else { return .any }
        let b = s.bundle.lowercased(), h = s.host
        if s.isBrowser {
            if h == "youtube.com" || h.hasSuffix(".youtube.com") { return s.url.contains("/watch") ? .video : .browser }
            return h == "mail.google.com" || h.hasPrefix("outlook.") ? .mail : .browser
        }
        func one(_ names: String...) -> Bool { names.contains { b.hasPrefix($0) } }
        if one("com.apple.finder") { return .files }
        if one("com.apple.mail", "com.microsoft.outlook", "com.readdle.smartemail", "org.mozilla.thunderbird") { return .mail }
        if one("com.apple.terminal", "com.googlecode.iterm2", "com.mitchellh.ghostty", "dev.warp", "net.kovidgoyal.kitty", "org.alacritty") { return .terminal }
        if one("com.apple.music", "com.spotify.client", "com.apple.podcasts") { return .music }
        if one("com.apple.textedit", "com.apple.notes", "com.apple.iwork.pages", "com.apple.pages", "com.microsoft.word", "com.microsoft.vscode", "com.apple.dt.xcode", "com.sublimetext", "com.todesktop", "com.barebones.bbedit", "md.obsidian") { return .editor }
        return .any
    }
    /// Only what the manual promises, and nothing that needs a permission beyond the usual two.
    static let examples: [Place: [String]] = [
        .browser: ["what is this page about?", "scroll down until you see the prices", "where is the search field?", "search YouTube for lofi", "show numbers", "new tab"],
        .video: ["skip ahead 30 seconds", "jump to 2:30", "skip the ad", "go back a minute", "start it over", "full screen"],
        .mail: ["what does this mail say?", "where is the search field?", "remind me in one hour to answer this", "how do I print this?"],
        .files: ["open Downloads", "how do I rename this?", "find the budget PDF", "how much space is left on my disk?"],
        .editor: ["start dictation", "how do I export this?", "what is this text about?", "show numbers"],
        .terminal: ["what does this error mean?", "tell me when it says finished", "scroll to the top", "how much space is left on my disk?"],
        .music: ["pause", "next song", "turn the volume to 30", "quieter"],
        .any: ["open Notes", "set a timer for ten minutes", "turn on dark mode", "turn the volume to 30", "open Downloads", "louder"],
    ]
    private static let everywhere = ["remember that my locker is 12", "Safari left, Notes right", "when I say tea time, open Music and turn the volume to 20", "remind me in ten minutes to call mom"]
    /// These belong to other knacks. One is only named if a knack here really understands it.
    private static let others = ["what's the weather today?", "add milk to my shopping list", "what's on my calendar today?", "set an alarm for 7 am", "what's the newest file in my downloads?", "what did you just do?"]

    static func tips(_ m: Moment) -> String {
        let shut = m.screen.map { hidden($0, m) } ?? false, s = shut ? nil : m.screen
        let p = place(s), extra = others.filter { Knacks.asked($0) != nil }
        // One of each kind in turn, so that the new things come up as well.
        var more: [String] = []
        for i in 0..<max(everywhere.count, extra.count) { if i < extra.count { more.append(extra[i]) }; if i < everywhere.count { more.append(everywhere[i]) } }
        let l = pick(examples[p] ?? [], more, Seen.shared.turn()).map { "“\($0)”" }
        let app = s?.app.flat.cut(30) ?? ""
        return (p == .any || app.isEmpty ? "Try " : "In \(app), try ") + list(l, "or") + ". Ask again for more."
    }
    /// Two that fit here, one that works everywhere, and the next ones the next time.
    static func pick(_ here: [String], _ more: [String], _ turn: Int) -> [String] {
        guard here.count > 1, !more.isEmpty else { return Array((here + more).prefix(3)) }
        return [here[2 * turn % here.count], here[(2 * turn + 1) % here.count], more[turn % more.count]]
    }

    // MARK: what is new in this window

    private static func hidden(_ s: Screen, _ m: Moment) -> Bool { s.isClosed || m.isPrivate(s.app) || (!s.host.isEmpty && m.isPrivate(s.host)) }

    /// One look at a window: a number for each line, and none of the words. Hasher counts differently in every start of the app, so they say nothing to anybody else.
    struct Look { let at: Date, lines: Set<Int> }
    /// In memory only, and gone when the app quits.
    final class Seen: @unchecked Sendable {
        static let shared = Seen()
        private let lock = NSLock()
        private var looks: [Int: Look] = [:], turns = -1
        func turn() -> Int { lock.withLock { turns = (turns + 1) % 60_000; return turns } }
        /// Keeps this look, and gives the one before it.
        func swap(_ key: Int, _ new: Look) -> Look? {
            lock.withLock {
                let old = looks.updateValue(new, forKey: key)
                if looks.count > 12, let k = looks.min(by: { $0.value.at < $1.value.at })?.key { looks[k] = nil }
                return old
            }
        }
    }
    private static func number(_ r: Row) -> Int { var h = Hasher(); h.combine(r.kind.rawValue); h.combine(r.label); h.combine(r.value); return h.finalize() }
    /// A window, and in a browser the page: another tab is no news. What stands after # is only a place in the page.
    private static func key(_ s: Screen) -> Int { var h = Hasher(); h.combine(s.key); h.combine(s.bundle); if s.isBrowser { h.combine(s.url.components(separatedBy: "#")[0]) }; return h.finalize() }

    static func changed(_ m: Moment, now: Date = Date(), seen: Seen = .shared) throws -> String {
        guard let s = m.screen else { throw Trouble("there is no window in front") }
        guard !hidden(s, m) else { throw Trouble("that is private, so I stay out of it") }
        try s.read()
        if s.partial { try m.check(); try s.readAll() }
        // The page may have become another one meanwhile.
        guard !hidden(s, m) else { throw Trouble("that is private, so I stay out of it") }
        try m.check()
        let rows = s.rows.filter { !$0.name.isEmpty }, app = s.app.flat.cut(30)
        guard !rows.isEmpty else { throw Trouble("I can't read anything in \(app)") }
        let lines = Set(rows.map(number))
        guard let old = seen.swap(key(s), Look(at: now, lines: lines)) else { return "I have not looked at this \(s.isBrowser ? "page" : "window") before, so I can't tell. I have now, so ask me again later." }
        return told(rows, lines, old, now, s.partial)
    }
    static func told(_ rows: [Row], _ lines: Set<Int>, _ old: Look, _ now: Date, _ partial: Bool) -> String {
        let when = ago(old.at, now, .current), since = when == "just now" ? "Since a moment ago" : "Since I looked \(when)"
        let gone = old.lines.subtracting(lines).count, tail = partial ? " I could not read all of it." : ""
        var said: Set<String> = []
        let new = rows.filter { !old.lines.contains(number($0)) }.map(words).filter { !$0.isEmpty && said.insert($0).inserted }
        if new.isEmpty && gone == 0 { return "\(since), nothing I can read here has changed." + tail }
        // It only sees what is visible, so scrolling looks the same as news.
        if old.lines.count > 4, old.lines.intersection(lines).count * 5 < old.lines.count { return "\(since), almost everything here is different, or it was scrolled. Now it says " + list(new.prefix(3).map { "“\($0)”" }) + "." + tail }
        var s = since + ", "
        if new.isEmpty { s += "nothing is new" } else { s += (new.count == 1 ? "one line is" : "\(new.count) lines are") + " new or different" + (new.count > 3 ? ", such as " : ": ") + list(new.prefix(3).map { "“\($0)”" }) }
        if gone > 0 { s += ". " + (gone == 1 ? "One line" : "\(gone) lines") + " from before " + (gone == 1 ? "is" : "are") + " not there any more" }
        return s + "." + tail
    }
    /// The words of a line. A long text is told by its end, where the news is.
    private static func words(_ r: Row) -> String {
        let v = r.value.flat, l = r.label.flat
        if r.kind == .area { return v.isEmpty ? l.cut(60) : v.count > 60 ? "…" + v.suffix(59) : v }
        return (l.isEmpty ? v.isEmpty ? r.hint.flat : v : v.isEmpty || v == l ? l : "\(l): \(v)").cut(60)
    }
}

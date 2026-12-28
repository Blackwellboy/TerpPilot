import Foundation

/// Short commands about what is on the screen, done at once and without a model.
///
/// "Go home" on X means the Home button in front of the user, not a new tab. The words are matched against the controls
/// that are visible right now. Anything longer, unclear or risky gives nothing here, and the brain takes it instead.
public enum Reflex: Equatable {
    case click(Row)
    case step([String: String])             // one of the services: sound, windows, playing
    case page(String)                       // back, forward, reload
    case scroll(String)
    case app(String)
    case chromeTab
    case go(String, String)                 // an address and what to call it
    case search(Row?, String, String?)      // the page's own box, the words, the results address
    case quit(String)
    case menu([String])
    case erase
    case roll(String, Bool)                 // scrolls by itself: which way, and slowly?
    case pace(Bool)                         // faster?
    case mark(Row)
    case unmark
    case choose([Row])                      // several have that name
    case numbers
    case grid
    case seek(String, Bool)                 // the words, and upwards?
    case onward
    case arrange([Reflexes.Spot])
    case aloud
    case watch(String?)                     // the words that will show up, or a progress bar
    case unwatch
    case how(String, [String])              // asked for, and the menu command
    case film(Film)                         // a YouTube video: ahead, back, to a moment, or past an advert
}

public enum Reflexes {
    private static let start = Rule(#"^(?:(?:hey|hi|okay|ok|alright|all right|cool|perfect|nice|great|now|and|then|so|yo|please|terp ?pilot|terp|just|also|here|man|bro|dude|actually|uh|um|uhm|er|hmm|oh|well|thanks|thank you|gotcha|got it|sorry|my bad|no|yeah|yep|yes|can you|could you|would you|will you|i want you to|i need you to|i want to|let's|lets|go ahead and|try to|try and) )+"#)
    private static let target = #"(?:in|on) (?:the|my|that) (?:\w+ )?(tab)|(?:in|on|from|using|with) (?:google )?(chrome|safari)|(?:in|on|from|using) (?:the|my) (browser)"#
    private static let destination = Rule(#" (?:\#(target))\b"#)
    private static let end = Rule(#"(?: (?:please|too|as well|for me|now|right now|real quick|quickly|thanks|thank you|bro|man|dude|terp ?pilot|terp|on (?:the|this|that) (?:page|screen|site|website)|\#(target)|on here|right there|over there|there|up there))+$"#)
    private static let verb = #"(?:open|go|close|click|play|search|scroll|switch|turn|pause|show|move|drag|put|bring|refresh|reload)"#
    private static let again = Rule("^(" + verb + #")\b(?: (?!and\b|then\b|but\b)[\w']+){0,3}? (?=\1\b(?! (?:box|bar|field)\b))"#)      // "go to the, um, go to the YouTube tab": started over
    private static let misheard = Rule(#"\bvolume (?:but|too|two) (?=\w)"#)

    private static let thanks = Rule(#"(?: (?:please|for me|now|right now|real quick|quickly|thanks|thank you|terp ?pilot|terp))+$"#)
    /// Without the politeness, but still with where: "on this page" is no politeness.
    static func civil(_ text: String) -> String { withoutTrailingCourtesy(start.replace(Words.joined(text), "")) }
    static func withoutTrailingCourtesy(_ joined: String) -> String { thanks.replace(joined, "") }

    // Match the whole request, including where to show it. plain() would
    // strip "on the screen" and could drop a qualification such as "in Safari".
    private static let displayCount = Rule(#"(?:(?:hey terp|terp|please|can you|could you|would you|will you|and) )*(?:write|show|display|draw|put) (?:that|it|the count|those numbers|the answer) (?:on|onto) (?:(?:my|the|this) )?screen(?: so (?:that )?i can (?:see|read) (?:it|them))?(?: please)?"#)
    public static func wantsCountOnScreen(_ text: String) -> Bool { displayCount.full(Words.joined(text)) != nil }

    // "How about …" can be a question. Only these complete, reversible
    // shortcuts get the same local route as the bare command.
    private static let suggested = Rule(#"(?:how|what) about (scroll (?:up|down)|(?:go to|open) apple music)"#)
    private static let suggest = "(?:how|what) about ", timerSuggestion = "(?:set |start )?a timer for"
    private static let suggestedTimer = Rule(suggest + "(" + timerSuggestion + " .+)")

    /// The command without the politeness around it, and without a false start.
    public static func plain(_ text: String) -> String { shortened(text).0 }

    private static func shortened(_ text: String, matchingName: Bool = false) -> (String, String) {
        var t = misheard.replace(matchingName ? Words.targetName(text) : Words.joined(text), "volume to ")
        t = start.replace(t + " ", "").trimmingCharacters(in: .whitespaces)
        let polite = thanks.replace(t, "")
        if let short = suggested.full(polite)?[1] { return (short, "") }
        if let timer = suggestedTimer.full(polite)?[1], clock(timer) != nil { return (timer, "") }
        let told = things.replace(t, "")
        if told != t { t = start.replace(told + " ", "").trimmingCharacters(in: .whitespaces) }
        while let m = again.start(t) { t = String(t[m.range.upperBound...]) }
        guard let tail = end.find(t) else { return (t, "") }
        return (String(t[..<tail.range.lowerBound]), tail[0] ?? "")
    }

    /// "Two things. One, go mute the radio": how it is counted is no part of it.
    private static let things = Rule(#"^(?:i (?:need|want|have|got) (?:you to do )?)?(?:two|three|a few|a couple(?: of)?|\d) things(?: for you)?(?: (?:one|first|number one|first of all))? (?=\w)"#)

    // MARK: fixed phrases

    private static let song = #"(?: (?:it|this|that|the (?:music|song|video|track|stream|podcast|movie|show)|my music|music|(?:this|that) (?:song|video|stream)))?"#
    private static let it = #"(?: (?:it|this|that|the window|this window))?"#
    private static let bit = #"(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?"#
    private static let loudness = #"(?:it|that|this|(?:the |my )?(?:(?:mac|computer|system) )?(?:volume|music|sound|video))"#

    private static let fixed: [(Rule, Reflex)] = [
        (#"(?:go |take me |navigate )?back(?: (?:a|one) page| to the (?:last|previous) page)?"#, .page("back")),
        (#"(?:go |take me |navigate )?forward(?: (?:a|one) page)?"#, .page("forward")),
        (#"(?:refresh|reload)(?: (?:it|this|that|the page|this page|the tab|this tab))?"#, .page("reload")),
        (#"(?:scroll|keep scrolling|page|go)(?: down| further down)"# + bit + "|scroll", .scroll("down")),
        (#"(?:scroll|page|go)(?: back)? up"# + bit, .scroll("up")),
        (#"(?:scroll |go )?(?:all the way |back )?(?:up )?to the (?:very )?top(?: of (?:the|this) page)?|(?:scroll |go )all the way (?:back )?up"#, .scroll("top")),
        (#"(?:scroll |go )?(?:all the way )?(?:down )?to the (?:very )?bottom(?: of (?:the|this) page)?|(?:scroll |go )all the way down"#, .scroll("bottom")),
        (#"(?:next|skip)(?: (?:to the )?(?:next )?(?:song|track))|skip(?: this| this one| that)?"#, pc("next")),
        (#"(?:previous|last) (?:song|track)|go back a (?:song|track)"#, pc("previous")),
        ("pause" + song, pc("pause")), ("(?:resume|unpause)" + song + "|play(?: (?:it|music|the music|my music))", pc("play")),
        (#"mute(?: (?:it|this|that|the (?:sound|volume|mac|computer|video|stream|music)))?"#, pc("mute")),
        (#"unmute(?: (?:it|this|that|the (?:sound|volume|mac|computer|video|stream|music)))?"#, pc("unmute")),
        ("(?:turn " + loudness + " up|turn up(?: the (?:volume|music|sound))|volume up|louder)" + bit, pc("louder")),
        ("(?:turn " + loudness + " down|turn down(?: the (?:volume|music|sound))|volume down|quieter)" + bit, pc("quieter")),
        ("(?:minimize|minimise)" + it, pc("minimize")),
        ("(?:maximize|maximise|full ?size|zoom)" + it, pc("maximize")),
        (#"(?:make |put |get )?(?:it |this |that |the video )?(?:in |on |into |to |go )?full ?screen(?: (?:it|this|that|mode))?"#, pc("full screen")),
        (#"(?:exit|leave|get out of|end|close)(?: the)? full ?screen(?: mode)?"#, pc("leave full screen")),
        (#"close (?:this|that|the) tab"#, pc("close tab")), (#"close (?:it|this|that|the window|this window)"#, pc("close")),
        (#"(?:go to (?:the )?|switch to (?:the )?|the )?next tab"#, pc("next tab")),
        (#"(?:go to (?:the )?|switch to (?:the )?|the )?(?:previous|last) tab"#, pc("previous tab")),
        (#"(?:go|switch) (?:one|1)(?: more)? tab (?:to the )?right"#, pc("next tab")),
        (#"(?:go|switch) (?:one|1)(?: more)? tab (?:to the )?left"#, pc("previous tab")),
        (#"(?:open (?:a )?)?new tab"#, pc("new tab")),
        (#"(?:turn on |switch to |go |enable )?dark mode(?: on)?"#, pc("dark mode")), (#"(?:turn on |switch to |go |enable )?light mode(?: on)?|turn off dark mode"#, pc("light mode")),
        (#"(?:take (?:a )?)?screen ?shot(?: (?:this|that|it))?"#, pc("screenshot")), (#"lock (?:the |my )?(?:screen|mac|computer)"#, pc("lock")),
        (#"(?:erase|clear|delete|remove|scratch)(?: all)?(?: of)? (?:the text|that text|what (?:you|i)(?: just)? (?:wrote|typed|said))"#, .erase),
        (#"undo(?: (?:it|that|this|everything|all of (?:it|that)))?(?: again)?|take (?:it|that) back|put (?:it|them|that|everything) back(?: (?:the way|how) (?:it was|they were))?"#, .step(["do": "undo"])),
        (#"(?:clear|remove|erase|get rid of|hide) (?:the )?(?:marks?|circles?|drawings?|arrows?|numbers|hints|labels)|clear (?:it|that|the screen)|"# + ungrid, .unmark),
    ].map { (Rule($0.0), $0.1) }

    private static func pc(_ act: String) -> Reflex { .step(["do": "pc", "act": act]) }

    // MARK: numbers

    private static let small: [String: Int] = Dictionary(uniqueKeysWithValues: "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(separator: " ").enumerated().map { (String($1), $0) })
    private static let tens: [String: Int] = Dictionary(uniqueKeysWithValues: "twenty thirty forty fifty sixty seventy eighty ninety".split(separator: " ").enumerated().map { (String($1), 10 * ($0 + 2)) })

    /// "Forty seven", "47", "half", "max": 0 to 100, or nothing.
    public static func number(_ text: String) -> Int? {
        if ["max", "full", "a hundred", "one hundred", "hundred"].contains(text) { return 100 }
        if ["half", "halfway"].contains(text) { return 50 }
        let p = text.split(separator: " ").map(String.init)
        var n: Int?
        if p.count == 1 { n = Int(p[0]) ?? small[p[0]] ?? tens[p[0]] }
        else if p.count == 2, let t = tens[p[0]], let s = small[p[1]], (1...9).contains(s) { n = t + s }
        return n.flatMap { (0...100).contains($0) ? $0 : nil }
    }

    private static let level = Rule(#"(?:(?:set|turn|put) )?(?:the |my )?(?:(?:whole |entire )?(?:mac|computer|system)(?:'s|s)? )?(?:volume|sound) (?:up |down |back )?(?:to |at )?([a-z0-9 ]+?)(?: percent)?|turn (?:it|that|this|the (?:volume|sound|music|video|song|stream)) (?:up |down |back )?(?:to |at )([a-z0-9 ]+?)(?: percent)?"#)

    // MARK: timers

    private static let span = #"(?:[\w.]+(?: [\w.]+)? and a half (?:hours?|minutes?|mins?)|(?:half an|an?|[\d.]+|\w+(?: \w+)?) (?:hours?|minutes?|mins?|seconds?|secs?)(?: and a half)?)"#
    static let spans = "(\(span)(?:(?: and)? \(span)){0,2})"
    private static let oneSpan = Rule(span), allSpans = Rule(spans), dashed = Rule(#"(?<=\w)-(?=(?:hour|minute|min|second|sec))"#)
    private static let timerVerb = "(?:set|start|make|put on|give me|add|create) "
    private static let begin = "(?:" + timerVerb + ")?(?:me )?", named = "(?: (?:for|called|named|labeled) (?:the |my |an? )?(.+))?"
    private static let timerObject = "(?:(?:an?|another|the|my) )?(?:([a-z]+(?: [a-z]+)?) )?timer (?:for|of|to)"
    // A pause needs an explicit request. Without the verb, the optional label could be “write a”.
    private static let timerHead = Rule(timerVerb + "(?:me )?" + timerObject + "|" + suggest + timerSuggestion)
    static func awaitingDuration(_ text: String) -> Bool { timerHead.full(civil(text)) != nil }

    // Only the first span decides whether to join. The whole request still has to pass clock().
    // Otherwise “for Minute” in “ten minutes for Minute Rice” looks like a second span.
    static func startsDuration(_ text: String) -> Bool {
        guard let first = oneSpan.start(text), first.range.upperBound == text.endIndex || text[first.range.upperBound] == " " else { return false }
        return seconds(String(text[first.range])) != nil
    }

    /// Each with the time, and before or after it what it is for.
    private static let clocks = [
        begin + timerObject + " " + spans + named,
        begin + "(?:(?:an?|another) )?" + spans + " timer" + named,
        begin + "(?:(?:an?|another) )?timer " + spans + named,
        "remind me in " + spans + " ((?:to|about|that) .+)", "remind me ((?:to|about) .+) in " + spans,
    ].map { Rule($0) }
    private static let reminds = Rule("^remind me ")
    // The fast path can only start a countdown now. A condition after a label belongs to the request.
    private static let delayed = Rule(#"\b(?:if|unless|when|whenever|once|while|after|before|until|as soon as|later|tomorrow|tonight|starting|at (?:\d+(?:am|pm)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon|midnight))\b"#)
    private static let twice = Rule("\\b(?:timer|and|then|but|\(span))\\b")

    /// "Set a ten minute timer for the pasta": how many seconds, and what for. Nothing unless every word of it is understood.
    static func clock(_ text: String) -> (seconds: Int, what: String)? {
        let said = dashed.replace(text, " ")
        guard let m = clocks.lazy.compactMap({ $0.full(said) }).first, let i = m.groups.indices.dropFirst().first(where: { m[$0].map { allSpans.full($0) != nil } ?? false }) else { return nil }
        guard let total = seconds(m[i]!) else { return nil }
        var what = m.groups.indices.dropFirst().filter { $0 != i }.compactMap { m[$0] }.first ?? ""
        if what.hasPrefix("about ") || what.hasPrefix("that ") { what = Rule(#"^(?:about|that) (?:the |my |an? )?"#).replace(what, "") }
        guard (1...86400).contains(total), !twice.has(what) else { return nil }          // two of them, or something else as well: that is for the brain
        if !reminds.has(said), delayed.has(what) { return nil }
        return (Int(total.rounded()), what)
    }
    /// "An hour and ten minutes", in seconds. Nothing unless all of it is such a time.
    static func seconds(_ text: String) -> Double? {
        let text = dashed.replace(text, " ")
        guard allSpans.full(text) != nil else { return nil }
        var total = 0.0
        for x in oneSpan.all(text) {
            var s = String(text[x.range])
            let more = s.contains(" and a half") ? 0.5 : 0
            s = s.replacingOccurrences(of: " and a half", with: "")
            guard let cut = s.lastIndex(of: " ") else { return nil }
            var n = String(s[..<cut]); if n.hasPrefix("and ") { n.removeFirst(4) }
            guard let many = n == "half an" ? 0.5 : n == "a" || n == "an" ? 1 : Double(n) ?? number(n).map(Double.init) else { return nil }
            total += (many + more) * (["h": 3600, "m": 60, "s": 1][s[s.index(after: cut)]] ?? 0)
        }
        return total
    }
    /// 90 is "1 minute 30 seconds".
    static func lasting(_ s: Int, tongue: Tongue = .en) -> String {
        if tongue == .de {
            return [(s / 3600, "Stunde", "Stunden"), (s % 3600 / 60, "Minute", "Minuten"), (s % 60, "Sekunde", "Sekunden")].filter { $0.0 > 0 }.map { "\($0.0) \($0.0 == 1 ? $0.1 : $0.2)" }.joined(separator: " ")
        }
        return [(s / 3600, "hour"), (s % 3600 / 60, "minute"), (s % 60, "second")].filter { $0.0 > 0 }.map { "\($0.0) \($0.1)\($0.0 == 1 ? "" : "s")" }.joined(separator: " ")
    }

    // MARK: naming a thing

    private static let aim = Rule(#"(?:(click|press|tap|hit|push)(?: on)?|(?:go|take me|bring me|get me|get)(?: back)?(?: over)? (?:to|on)|(?:go)|open(?: up)?|show(?: me)?|switch(?: back| over)? to|check|pull up|bring up|launch|start|select|choose) (?:(?:the|my|that|this|a) )?(.+)"#)
    private static let point = Rule(#"(?:circle|highlight|mark|point (?:at|to)|underline|show me where|where(?:'s| is)|find me)(?: (?:the|my|that|this))? (.+?)(?: is)?"#)
    private static let close = Rule(#"(?:quit|exit|close|shut down)(?: out of)? (?:the |my |this |that )?(.+?)(?: (?:app|window|program))?"#)
    private static let kindWord = Rule(#" (button|link|icon|page|section|option|menu|feed|timeline|screen|tab|field|box|checkbox)$"#)
    private static let joinedUp = Rule(#"\b(?:and|then|but)\b"#)
    private static let unfinished: Set<String> = ["the", "a", "an", "my", "to", "on", "of", "in", "for", "at", "with", "this", "that", "new", "um", "uh", "like"]
    private static let files: Set<String> = ["file", "folder", "document", "picture", "photo", "image", "video", "screenshot", "recording", "pdf"]
    static let itself: Set<String> = ["it", "this", "that", "this window", "that window", "window", "this one", "that one", "everything", "all"]

    private static let same: [Set<String>] = [["home", "homepage", "home page"], ["messages", "dms", "direct messages", "my dms", "chat", "inbox"], ["notifications", "notifs", "alerts"],
                                              ["settings", "preferences"], ["profile", "account", "my profile"], ["explore", "search and explore"], ["subs", "subscriptions"], ["trash", "bin"]]
    private static let noise: Set<String> = ["unread", "new", "items", "item"]
    private static let count = Rule(#"\d+[kmb]?"#)
    private static let unread = Rule(#"\(\s*\d[\d,.]*[kmb+]*(?:\s+(?:unread|new|notifications?|messages?|items?|mentions?|updates?|requests?|alerts?))*\s*\)"#, .caseInsensitive)

    /// "Notifications (3 unread)" is the Notifications button. "new" on its own is a name.
    static func label(_ row: Row) -> String {
        let said = Words.clean(unread.replace(row.label, " "))
        let left = said.filter { count.full($0) == nil }
        let bare = left.filter { !noise.contains($0) }
        return (left.count < said.count && !bare.isEmpty ? bare : left).joined(separator: " ")
    }

    /// The name itself, where a control says more than that: "Robin (direct message), Offline".
    private static let pieces = Rule(#"\s*[(,]\s*"#)
    static func lead(_ row: Row) -> String {
        pieces.split(row.label).map(Words.joined).first { !Set($0.split(separator: " ").map(String.init)).subtracting(noise).isEmpty && count.full($0) == nil } ?? ""
    }

    /// The same name in another spelling. Not "follow" and "unfollow", "subscribe" and "subscribed", "on" and "off".
    static func nearly(_ want: String, _ name: String) -> Bool {
        let a = want.split(separator: " ").map(String.init), b = name.split(separator: " ").map(String.init)
        return !a.isEmpty && a.count == b.count && zip(a, b).allSatisfy { x, y in
            x == y || min(x.count, y.count) > 4 && x.first == y.first && !x.hasPrefix(y) && !y.hasPrefix(x) && alike(x, y) >= 0.84
        }
    }

    /// The one visible control with that name. Two different ones are the brain's business.
    static func named(_ want: String, _ rows: [Row], going: Bool = false, any: Bool = false) -> Row? { let c = candidates(want, rows, going: going, any: any); return c.count == 1 ? c[0] : nil }
    /// Everything with that name, each place once.
    static func candidates(_ want: String, _ rows: [Row], going: Bool = false, any: Bool = false) -> [Row] {
        var wanted: Set<String> = [want, want.replacingOccurrences(of: " ", with: "")]
        for group in same where group.contains(want) { wanted.formUnion(group) }
        let able = rows.filter { ($0.kind.pressable || any && $0.kind != .other) && ($0.enabled || any) && !$0.label.isEmpty }
        var hits = able.filter { Words.targetName($0.label) == want }
        if hits.isEmpty && want.utf8.allSatisfy({ $0 < 128 }) {
            // A similar spelling in another script can name a different target.
            let eligible = able.filter { Words.joined($0.label).utf8.allSatisfy { $0 < 128 } && Words.numbersMatch(want, $0.label) }
            hits = eligible.filter { wanted.contains(label($0)) }
            if hits.isEmpty { hits = eligible.filter { lead($0) == want } }
            if hits.isEmpty { hits = eligible.filter { nearly(want, label($0)) || nearly(want, lead($0)) } }
        }
        let links = hits.filter { $0.kind == .link }
        if going && !links.isEmpty { hits = links }
        if any, let press = Optional(hits.filter { $0.kind.pressable || $0.kind.holdsText }), !press.isEmpty { hits = press }
        var places = Set<String>()
        return hits.filter { places.insert($0.kind == .link && !$0.url.isEmpty ? $0.url : String($0.id)).inserted }
    }

    // MARK: places on the web

    static let engines: [String: String] = ["youtube": "https://www.youtube.com/results?search_query=", "twitter": "https://x.com/search?q=", "x": "https://x.com/search?q=",
                                            "google": "https://www.google.com/search?q=", "reddit": "https://www.reddit.com/search/?q=", "github": "https://github.com/search?q=",
                                            "twitch": "https://www.twitch.tv/search?term=", "amazon": "https://www.amazon.com/s?k=", "wikipedia": "https://en.wikipedia.org/w/index.php?search="]
    static let homes: [String: String] = [
        "twitter": "x.com/home", "x": "x.com/home", "youtube": "www.youtube.com", "gmail": "mail.google.com", "reddit": "www.reddit.com", "github": "github.com", "hacker news": "news.ycombinator.com",
        "chatgpt": "chatgpt.com", "claude": "claude.ai", "twitch": "www.twitch.tv", "netflix": "www.netflix.com", "google": "www.google.com", "tiktok": "www.tiktok.com", "instagram": "www.instagram.com",
        "excalidraw": "excalidraw.com", "tldraw": "www.tldraw.com", "figma": "www.figma.com", "canva": "www.canva.com", "notion": "www.notion.so", "linear": "linear.app", "vercel": "vercel.com/dashboard",
        "stack overflow": "stackoverflow.com", "wikipedia": "en.wikipedia.org", "amazon": "www.amazon.com", "ebay": "www.ebay.com", "facebook": "www.facebook.com", "linkedin": "www.linkedin.com",
        "pinterest": "www.pinterest.com", "whatsapp": "web.whatsapp.com", "telegram": "web.telegram.org", "discord": "discord.com/channels/@me", "spotify": "open.spotify.com", "soundcloud": "soundcloud.com",
        "google docs": "docs.google.com/document/", "google sheets": "docs.google.com/spreadsheets/", "google slides": "docs.google.com/presentation/", "google drive": "drive.google.com",
        "google maps": "www.google.com/maps", "google calendar": "calendar.google.com", "google translate": "translate.google.com", "youtube music": "music.youtube.com", "gemini": "gemini.google.com",
        "perplexity": "www.perplexity.ai", "hugging face": "huggingface.co", "openai": "openai.com", "anthropic": "www.anthropic.com", "product hunt": "www.producthunt.com", "icloud": "www.icloud.com",
    ].mapValues { "https://" + $0 }

    private static let whereTo = engines.keys.sorted { $0.count > $1.count }.joined(separator: "|")
    private static let inBox = "(?: (?:in|on|with|using) (?:the |this |that )?search (?:box|bar|field))?", boxed = Rule(#"\bsearch (?:box|bar|field)\b"#)
    private static let trails = Rule(#"(?:\.\.+|…)\W*$|\b(?:for|some|a|an|the|to|and|or|like|uh|um|uhm)\W*$"#, .caseInsensitive)
    private static let hunt = Rule("(?:search|look)(?: up)?(?: (?:on )?(\(whereTo)))?\(inBox) for (.+?)\(inBox)(?: on (\(whereTo)))?|search(?: up)? (?!for\\b)(.+?)\(inBox)(?: on (\(whereTo)))?|look up (.+?) on (\(whereTo))|(google) (.+)")
    // "Project Atlas logs for X" and "X in my logs from yesterday" have
    // a local source. "Lectures on databases" is an ordinary search topic.
    private static let localSource = "(?:logs?|files?|documents?|folders?|downloads|(?:desktop|finder|(?:file|windows) explorer)|bookmarks?|notes?|notebooks?|history|vaults?|chats?|"
        + "(?:e ?)?mails?|messages?|inbox|databases?|clipboard|contacts?|calendar|repositories|repository|repo|codebase|"
        + "obsidian|one ?note|notion|evernote|notepad(?: plus plus)?)"
    // An inbox can be a search source. Its name alone can also be a web topic.
    private static let sourceOrInbox = "(?:\(localSource)|g ?mail|outlook|hotmail)"
    private static let sourceName = #"(?:(?!(?:for|in|on|from|to|about|inside|through|across|or|and) )[\w'’]+ ){0,10}"#
    private static let sourceFirst = "^(?:here for )?(?:(?:in|inside|through|across|on) )?"
    private static let sourceIn = #"\b(?:in|inside|from|through|across|within|under) "#
    // A leading "search for" already introduces the topic, as in
    // "search for piano notes for beginners".
    private static let searchWithin = Rule(#"\#(sourceFirst)\#(sourceName)\#(sourceOrInbox)(?: (?:from|since|before|after|dated|yesterday|today|last)(?: (?!for\b)[\w'’]+){0,5})? for\b"#)
    // A named site disambiguates "indexing in databases", never "in my databases".
    private static let unspecifiedScope = Rule(#"\bin databases$|\bon (?:apple notes|(?:microsoft )?one ?note|obsidian|evernote|notion|notepad(?: plus plus)?)\b"#)
    private static let fileManager = "(?:finder|(?:file|windows) explorer|file manager|nautilus|dolphin|thunar)"
    private static let appLesson = Rule(#"(?:tips|tutorials?|a tutorial) on (?:\#(fileManager)|apple notes|(?:microsoft )?one ?note|obsidian|evernote|notion|notepad(?: plus plus)?)(?: for beginners)?"#)
    // An engine is a destination, not permission to publish a personal source.
    // Bare topics ("saved notes", "downloads for Windows") are still public.
    private static let collection = "(?:\(sourceOrInbox)|pictures|photos|images|pdfs?|dropbox|icloud|slack|workspace|receipts?|passwords?|password manager|home directory|drive|conversations?|local storage|apple mail|drafts?|journal|archive|library|spreadsheets?)"
    private static let personalSource = Rule(
        #"\b\#(collection) (?:(?:that|which) )?(?:i|we|you)(?:['’](?:ve|d))? (?:just |have |recently ){0,2}(?:downloaded|took|typed|jotted|saved|copied|wrote|made|created|edited|received)\b|"#
        + #"\b(?:my|our|this|these|those) \#(sourceName)\#(collection)\b|"#
        + #"\#(sourceIn)(?:the )?(?:home directory|password manager|local storage|downloaded \#(collection)|inbox|g ?mail|outlook|apple mail)\b|"#
        + #"\b(?:in|inside|on|through|using|via|with) (?:the )?\#(fileManager)$|"#
        + #"\#(sourceFirst)(?:the )?\#(fileManager) for\b|\b(?:in|on) (?:the )?(?:desktop|downloads)$|"#
        + #"^(?:the |my |our )?(?:system |crash |app |server |error )?logs? for\b|"#
        + #"\b(?:(?:mein(?:e[mnrs]?)?|unser(?:e[mnrs]?)?) (?:datei(?:en)?|ordner|dokument(?:e|en)?|notiz(?:en)?|nachricht(?:en)?)|"#
        + #"(?:mis?|nuestr[oa]s?) (?:archivos?|carpetas?|documentos?|notas?|correos?|mensajes?)|"#
        + #"(?:mon|ma|mes|nos|notre) (?:fichiers?|dossiers?|documents?|notes?|courriels?|messages?)|"#
        + #"(?:meus?|minhas?|noss[oa]s?) (?:arquivos?|ficheiros?|pastas?|documentos?|notas?|mensage(?:m|ns))|"#
        + #"(?:mi[oaie]|miei|nostr[oaie]) (?:file|cartell[ae]|document[oi]|not[ae]|messaggi(?:o)?))\b"#)

    private static let searchStart = Rule(#"\b(?:search|look|google)\b"#)
    private static let engineThen = Rule(#"\bon (?:\#(whereTo)) (?:and|then)\b"#)
    private static let namedCollection = Rule(#"(?!\bin databases$)\#(sourceIn)(?!history$)\#(sourceName)\#(sourceOrInbox)\b"#)
    private static func privateTopic(_ topic: String) -> Bool {
        if appLesson.full(topic) != nil || mediaTitle.full(topic) != nil { return false }
        return personalSource.has(topic) || namedCollection.has(topic)
    }
    /// Check the whole instruction before an earlier clause, a helper or the
    /// planner can run. Only a quote covering the entire topic is literal.
    public static func conflictingSearch(_ text: String) -> Bool {
        guard searchStart.has(Words.joined(text)) else { return false }
        let command = plain(searchLiteral.replace(text, " \(stand) "))
        let quotedOnce = searchLiteral.all(text).count == 1
        for start in searchStart.all(command) {
            let clause = String(command[start.range.lowerBound...])
            guard let m = hunt.full(clause), [1, 3, 5, 7, 8].contains(where: { m[$0] != nil }) || engineThen.has(clause),
                  let topic = [m[2], m[4], m[6], m[9]].compactMap({ $0 }).first else { continue }
            if quotedOnce && topic == stand { return false }
            if appLesson.full(topic) != nil || mediaTitle.full(topic) != nil { return false }
            if privateTopic(topic) || (topic.contains(stand) && privateTopic(plain(text))) { return true }
        }
        return false
    }

    // A declined shortcut is still a constraint on the model's later steps.
    static func localSearch(_ text: String) -> Bool {
        let said = plain(text)
        guard let m = hunt.full(said), [1, 3, 5, 7, 8].allSatisfy({ m[$0] == nil }),
              let topic = m[2] ?? m[4], appLesson.full(topic) == nil else { return false }
        if searchLiteral.all(text).count == 1,
           hunt.full(plain(searchLiteral.replace(text, " \(stand) ")))?.groups.contains(stand) == true { return false }
        if boxed.has(said) && category.full(topic) != nil { return false }
        return personalSource.has(topic) || localQuery.has(topic) || unspecifiedScope.has(topic) || m[4] != nil && searchWithin.has(topic)
    }

    static func wouldPublishSearch(_ action: String, inBrowser: Bool) -> Bool {
        action == "go" || inBrowser && !["ask", "fail", "look", "think", "answer", "done", "open", "window"].contains(action)
    }
    private static let category = Rule(localSource)
    // Ordinary titles already pass. Only this title needs to disambiguate a
    // source word. An article alone must not make "the inbox" a public topic.
    private static let mediaTitle = Rule(#"(?:songs?|music|soundtracks?|scenes?|clips?|trailers?|quotes?) from the notebook"#)
    // A personal clause identifies the source before the query, as in "the files I downloaded for X".
    private static let localQuery = Rule(
        #"\#(sourceFirst)\#(sourceName)\#(sourceOrInbox) (?:(?:(?:that|which) )?(?:i|we|you)(?:['’](?:ve|d))?|on (?:my|our|this))\b|"#
        + #"\bon (?:the )?(?:desktop|finder|(?:file|windows) explorer)\b|"#
        + #"(?!\bin databases$)\#(sourceIn)(?!history$)\#(sourceName)\#(sourceOrInbox)\b|"#
        + #"(?:\#(sourceFirst)|\bon )(?:(?:all|any|some|most|both|each)(?: of)? )?(?:my|our|this|that|these|those|local|saved|private) \#(sourceName)\#(sourceOrInbox)\b|"#
        + #"\#(sourceFirst)(?:(?:the|all|of|current|browser|browsing|chat|search|command|system|terminal|error|crash|server|app|recent|one ?note|obsidian) ){0,5}"#
        + #"\#(localSource)(?:$| (?:for|from|since|before|after|dated|without|yesterday|today|last)\b)"#)
    private static let odd = Rule(#"[+#@$%&/\\*=<>]"#)           // "C++" does not survive being cut to plain words
    private static let question = Rule(#"^(?:what|who|how|why|where|when|which|is|are|do|does|did|can|could|will|would|should|tell|read)\b"#)
    private static let spelledOut = Rule(#"^\W*(?:(?:hey|terp|can you|could you|please|just|now|ok|okay)[ ,]+)*(?:open|go to|take me to|bring up|pull up)(?: up)? ((?:[a-z0-9-]+(?:\.| dot ))+(?:com|org|net|io|ai|gg|dev|app|fun|tv|xyz|co|so|us|uk|edu|gov))(?: (?:for me|please))*\W*$"#, .caseInsensitive)

    /// "Go to tradingview dot com": the address itself, or nothing.
    static func spelled(_ text: String) -> String? {
        spelledOut.find(text.trimmingCharacters(in: .whitespaces))?[1].map { "https://" + $0.replacingOccurrences(of: " dot ", with: ".", options: .caseInsensitive).lowercased() + "/" }
    }

    static func query(_ s: String) -> String {
        var ok = CharacterSet.alphanumerics; ok.insert(charactersIn: "-_.~ ")
        return (s.addingPercentEncoding(withAllowedCharacters: ok) ?? s).replacingOccurrences(of: " ", with: "+")
    }

    private static func searchBox(_ rows: [Row]) -> Row? {
        let hits = rows.filter { $0.kind == .field && $0.enabled && Rule(#"^\W*search\b"#, .caseInsensitive).has($0.label.isEmpty ? $0.hint : $0.label) && !Rule(#"\b(?:message|chat|reply|comment|ask|post)\b"#, .caseInsensitive).has($0.label + " " + $0.hint) }
        return hits.count == 1 ? hits[0] : nil
    }

    // MARK: more than one thing in a sentence

    /// One of what was found: "pick a song", "choose the second one". But "compare and choose a laptop" is all one search.
    private static let aResult = #"(?:(?:the|a|an|any|some|me|one of) )*(?:\w+ )?(?:ones?|songs?|videos?|results?|links?|tracks?|playlists?|albums?|mix|something|whatever|first|second|third|last)\b"#
    // Apostrophes inside a word stay in the search topic.
    private static let searchLiteral = Rule(#"["“”]([^"“”]+)["“”]|(?<!\w)['‘]((?:[^'‘’\r\n]|(?<=\w)['’](?=\w))+)[’'](?!\w)"#)
    private static let quoted = Rule(#"["“”]([^"“”]+)["“”]"#), hums = Rule(#"(?<![\w'’])(?:[Uu]m+|[Uu]h+m*|[Ee]rm+|[Hh]mm+)(?![\w'’])\s*"#)
    private static let then = Rule(#"[\s,.;]*\b(?:and then|and|then)\b,?\s+(?=(?:(?:can|could) you |please |also |just |go ahead and |maybe )*((?:hit|press) (?:play|pause|enter|return)|(?:pick|choose|select)(?= "# + aResult + #")|rewind|fast forward|unmute|unpause|tell|open|go|click|play|search|scroll|refresh|reload|pause|read|write|close|quit|show|find|type|press|turn|what|give|like|check|look|summarize|explain|mute|skip|drag|move|switch|let me know|see|describe|full ?screen|maximize|minimize|put|make|set|start|post|send|reply|delete|buy|follow)\b)"#, .caseInsensitive)
    private static let sentence = Rule(#"[.!;]+\s+(?=(?:(?:can|could) you |please |also |just |then |now )*(open|go to|click|play|pause|search|scroll|close|switch|mute|refresh|reload|tell me|read|show me|press)\b)"#, .caseInsensitive)
    private static let firm = Rule(#"^(?:open|go to|go back|click|play|pause|search|scroll|close|switch to|mute|unmute|refresh|reload)\b"#)
    private static let more = Rule(#"(?:\b(?:and|then)\b|,)(?: (?:and|then|also|please|just|there|in it|can you|could you))* (?:draw|sketch|paint|write|type|jot|put|add|make|create|set|start|play|pause|search|find|look|go|open|close|click|press|scroll|read|tell|show|send|post|save|copy|paste|fill|turn|move|change|rename|delete|remove|pick|select|calculate|check|give|summarize|explain)\b"#, .caseInsensitive)
    private static let hello = Rule(#"^\W*(?:(?:no|nah|nope|okay|ok|yes|yeah|wait|actually|hey|alright|cool|so|and|then|just|please|instead)\b\W*)+"#, .caseInsensitive)
    /// "Open Notes and write hello in it": there is more to do once the window is up.
    static func goesOn(_ text: String) -> Bool {
        let t = hello.replace(text, "")
        return more.find(t).map { Words.clean(String(t[..<$0.range.lowerBound])).count > 1 } ?? false          // "No, just open the folder" is one thing
    }
    private static let afterSearch: Set<String> = ["tell", "open", "click", "play", "read", "scroll", "what", "summarize", "explain", "give", "pick", "choose", "select", "hit play", "press play"]
    // Ignore apostrophes inside words. Capture an opener, a possible possessive,
    // or a straight quote with no word on either side. The last can face either way.
    private static let singleMarks = Rule(#"(?<!\w)(‘|'(?=\w))|(?<=s)(['’])(?=\s+(?!(?:and|then|skills?|by)\b)\w)|(?<!\w)(')|['’](?!\w)"#, .caseInsensitive)
    // Pair each opener with its own closer so an inner title cannot borrow
    // the opening quote of the next command.
    // A straight quote immediately after a number (27" monitor) can
    // close a title, but must not start one across another quoted title.
    private static let otherTitles = Rule(#"(?<!\d)"[^"]+"|“[^”]+”|„[^“]+“|«[^»]+»"#)
    private static func quotedParts(_ text: String) -> [Range<String.Index>] {
        var ranges = otherTitles.all(text).map(\.range)
        // A year in “Invoices for '26” cannot open a single-quoted title
        // that closes on an apostrophe in the next command.
        var titles = ranges[...]
        let marks = singleMarks.all(text).filter { mark in
            while let first = titles.first, first.upperBound <= mark.range.lowerBound { titles = titles.dropFirst() }
            return titles.first?.contains(mark.range.lowerBound) != true
        }
        // If the previous title might already have closed ('Books' hardcover),
        // reserve complete padded pairs to its right before deciding. A possible
        // possessive on its own is never evidence of a new pair.
        var padded = Set<String.Index>(), closing = false
        for mark in marks.reversed() where mark[0] == "'" && mark[2] == nil {
            if mark[1] != nil { closing = false }
            else if mark[3] != nil && closing {
                padded.insert(mark.range.lowerBound)
                closing = false
            } else { closing = true }
        }
        for (left, right) in [("'", "'"), ("‘", "’")] {
            var start: String.Index?, possible: String.Index?
            func finish(_ end: String.Index?) {
                if let start, let end { ranges.append(start..<end) }
                start = nil; possible = nil
            }
            for mark in marks {
                let opens = start == nil || (possible != nil && padded.contains(mark.range.lowerBound))
                if mark[1] == left || (mark[3] == left && opens) {
                    finish(possible)
                    start = mark.range.lowerBound
                } else if start != nil, mark[0] == right {
                    // In ‘James’ travels’ the final quote is clear. In ‘Books’ by
                    // Alice ... James’ notes, the second possessive cannot extend it.
                    if mark[2] != nil { possible = possible ?? mark.range.upperBound }
                    else { finish(mark.range.upperBound) }
                }
            }
            finish(possible)
        }
        return ranges.sorted { $0.lowerBound < $1.lowerBound }
    }

    // Two speech segments can arrive in one receipt. Keep the entire tail for
    // verification instead of splitting "shut" out of searches or dictation.
    private static let openAndShut = Rule(
        #"(?:(?:please|can you|could you|would you|i want you to),? )*((?:go to|open|launch) [\p{L}\p{N}]+(?:[ -][\p{L}\p{N}]+){0,4}?)(?:[,.!;]? | *(?:…|\.{3}|[—–]) *)(?:(?:and then|and|then),? )?((?:please )?shut it down\b.*)"#, .caseInsensitive)
    static func openThenQuit(_ text: String) -> (command: String, tail: String)? {
        guard let pair = openAndShut.full(text.flat), let command = pair[1], let tail = pair[2] else { return nil }
        return (command, tail)
    }

    /// Bind "it" to the whole named subject. Ordinary navigation can drop
    /// "in Chrome" or restart at a second "open". Neither is safe for a quit.
    static func appForQuit(_ command: String, screen: Screen?, desktop: Desktop, selectApp: (String) -> Bool, rows: () -> [Row]) -> String? {
        let original = Words.targetName(command)
        let said = withoutTrailingCourtesy(start.replace(original, ""))
        guard let want = aim.full(said)?[2], !joinedUp.has(want),
              let full = aim.full(original)?[2] else { return nil }
        let explicit = want.hasSuffix(" app")
        let subject = explicit ? String(want.dropLast(4)) : want
        guard !itself.contains(subject), !subject.hasSuffix(" folder"), !subject.hasSuffix(" app") else { return nil }
        // Courtesy words can be part of a real name ("Music Now, please").
        // Check each longer subject before using a shorter name or an alias.
        let name = subject == "apple music" ? "music" : subject
        guard matchesApp(name, subject: subject, full: full, desktop: desktop) else { return nil }
        // "Home" can mean a control. "The Home app" explicitly names an app.
        if explicit, same.contains(where: { $0.contains(subject) }) {
            return selectApp(subject) ? subject : nil
        }
        return find(command, screen: screen, desktop: desktop, rolling: false, selectApp: selectApp, rows: rows) == .app(name) ? name : nil
    }

    // A separate follow-up must use the same whole-name check as a joined quit.
    static func conflictingMusicApp(_ text: String, desktop: Desktop) -> Bool {
        let (command, tail) = shortened(text)
        guard !destination.has(tail), let match = aim.full(command), match[1] == nil,
              let want = match[2], ["music", "apple music", "music app", "apple music app"].contains(want),
              let full = aim.full(start.replace(Words.joined(text), ""))?[2] else { return false }
        let subject = want.hasSuffix(" app") ? String(want.dropLast(4)) : want
        return !matchesApp("music", subject: subject, full: full, desktop: desktop)
    }

    private static func matchesApp(_ name: String, subject: String, full: String, desktop: Desktop) -> Bool {
        let words = full.split(separator: " ")
        let start = subject.split(separator: " ").count
        guard start > 0, start <= words.count else { return false }
        for n in start...words.count {
            let exact = words.prefix(n).joined(separator: " ")
            if exact != name, let alternative = desktop.named(exact),
               alternative.bundle != desktop.named(name)?.bundle { return false }
        }
        return true
    }

    static func outsideQuotes(_ text: String) -> String {
        var answer = "", cursor = text.startIndex
        for range in quotedParts(text) {
            if range.lowerBound >= cursor {
                answer += text[cursor..<range.lowerBound]
                answer += "…"
            }
            cursor = max(cursor, range.upperBound)
        }
        answer += text[cursor...]
        return answer
    }

    // "Count" can be part of a title, search or dictation. Only detach a
    // whole local question following a separate navigation or fixed command.
    private static let countJoin = Rule(#"(?:[\s,.;]*\b(?:and then|and|then)\b,?|[.!;]+)\s+(?=(?:(?:can|could|would|will) you |please |also |just |now )*(?:count|(?:tell me )?how many)\b)"#, .caseInsensitive)
    private static let literalCount = Rule(#"["“”‘’'«»`]|\b(?:called|named|titled|saying|says)\b"#, .caseInsensitive)
    private static func withCount(_ text: String) -> [String] {
        guard let join = countJoin.find(text), !literalCount.has(text) else { return [text] }
        let first = String(text[..<join.range.lowerBound]), last = String(text[join.range.upperBound...])
        let command = plain(first)
        let navigation = (firm.has(command) || command.hasPrefix("launch ")) && (aim.full(command) != nil || close.full(command) != nil)
        guard !joinedUp.has(command), navigation || fixed.contains(where: { $0.0.full(command) != nil }),
              FilesKnack.isCount(Knacks.asked(last)) else { return [text] }
        return [first, last]
    }

    /// "Open Hacker News and tell me the top story" is two requests, "search for salt and pepper" is one.
    public static func parts(_ text: String) -> [String] {
        if arrange(plain(text))?.count == 2 { return [text] }          // "put Safari left and move Notes right": both or none
        if Knacks.asked(text) != nil { return [text] }                 // one knack has understood all of it
        if reminds.has(plain(text)) { return [text] }                  // "remind me in ten minutes to check the page and tell Ada": all of it is for then
        var out: [String] = [], at = text.startIndex, hunting = hunt.start(plain(text)) != nil
        // "Open Discord. Click general." The first has to be a command: "my sister moves on Monday. Write her a card" is one request.
        let ends = firm.has(plain(text)) ? sentence.all(text) : []
        var titles = quotedParts(text)[...]
        for m in (then.all(text) + ends).sorted(by: { $0.range.lowerBound < $1.range.lowerBound }) where m.range.lowerBound > at {
            while let first = titles.first, first.upperBound <= m.range.lowerBound { titles = titles.dropFirst() }
            if titles.first?.contains(m.range.lowerBound) == true { continue }
            if hunting, out.isEmpty, !afterSearch.contains((m[1] ?? "").lowercased()) { continue }
            out.append(String(text[at..<m.range.lowerBound]))
            at = m.range.upperBound
            hunting = hunt.start(plain(String(text[at...]))) != nil
        }
        let all = (out + [String(text[at...])]).filter { !plain($0).isEmpty }.flatMap(withCount)
        // "How many files are on my desktop and put them in a folder": the number has to be said, and "them" are the files that were counted.
        return all.dropLast().contains { FilesKnack.isCount(Knacks.asked($0)) } ? [text] : all
    }

    private static let rollStart = Rule(#"^(?=(?:scroll|keep|continue|start|begin|auto ?scroll|slowly|automatically|continuously|go)\b)(?=.*\b(?:auto ?)?scroll(?:ing)?\b)(?=.*(?:\b(?:keep|continue|start|begin|auto|autoscroll|automatically|continuous|continuously|constantly|slowly|smoothly|non ?stop|forever)\b|\buntil (?:i|you hear)\b|\b(?:by itself|on (?:its|your) own)\b)).+$"#)
    private static let rollNot = Rule(#"\b(?:and|then|but|find|see|look|tell|don't)\b"#)
    private static let paces = Rule(#"(?:(?:go|scroll|make it(?: go)?|keep going) )?(?:a (?:little|bit|little bit) |much |way |even )?(faster|slower|quicker)(?: (?:a (?:little|bit)|a little bit))?|(speed|slow)(?: (?:it|this|that))? (?:up|down)|slow it down"#)

    static func rolls(_ said: String) -> Bool {
        let w = said.split(separator: " ")
        return rollStart.start(said) != nil && w.count <= 18 && !unfinished.contains(String(w.last ?? "")) && !rollNot.has(said)
    }

    /// Do these words look like a finished short command? Then it can be tried without waiting for a longer pause.
    public static func shaped(_ text: String) -> Bool {
        if wantsCountOnScreen(text) { return false }
        let said = plain(text), w = said.split(separator: " ").map(String.init)
        if said.isEmpty { return false }
        // "Go one tab to the right" may still end in "in Safari".
        if said.hasPrefix("go ") || said.hasPrefix("switch "), case .step = fixedNavigation(said) { return false }
        if let k = Knacks.asked(text) { return !FilesKnack.isCount(k) && !unfinished.contains(w.last!) && !Knacks.open(k, said) }
        if Film.complete(said) || spelled(text) != nil || rolls(said) || paces.full(said) != nil { return true }
        if fixed.contains(where: { $0.0.full(said) != nil }) || longer(said) { return true }
        if let a = arrange(said) { return a.count == 2 }               // after one window there may come another
        if parts(text).count > 1 || w.count > 6 || joinedUp.has(said) || unfinished.contains(w.last!) || hunt.full(said) != nil { return false }
        if let l = level.full(said)?.first { return number(l) != nil }
        return aim.full(said) != nil || point.full(said) != nil || close.full(said) != nil
    }

    /// An exact installed name can still be the first syllable of a different app.
    static func mayLaunchApp(_ text: String) -> Bool {
        guard let match = aim.full(plain(text)) else { return false }
        return match[1] == nil      // click, press, tap, hit and push target controls
    }

    // MARK: things to keep

    private static let note = Rule(#"^(?:(?:hey|ok|okay|please|terp|and|also),? )*(?:remember|keep in mind|don['’]t forget|make a note)(?: that|:|,)? (?!to\b|me\b|when\b|how\b|what\b|where\b|who\b|the time\b)(.+?)[.!]*$"#, .caseInsensitive)
    private static let phrase = Rule(#"^(?:(?:hey|ok|okay|please|terp|and|also),? )*(?:when|whenever|every time|if) i say ["“'‘]?([^,"”“:]{2,40}?)["”'’]?[,:]["”]? *(?:then |please |you should |i want you to |do this:? )*(.+?)[.!]*$"#, .caseInsensitive)
    private static let between = Rule(#"[,;]? (?:and then|then|and) (?=VERB\b)|[,;] *(?=VERB\b)"#.replacingOccurrences(of: "VERB", with: #"(?:open|go|close|click|press|play|pause|search|scroll|switch|set|turn|mute|unmute|show|start|stop|quit|tell|read|write|type|find|take|lock|make|put|check|bring|minimi[sz]e|maximi[sz]e|enable|disable|launch|resume|refresh|give|remind)"#), .caseInsensitive)

    // What Terp stays out of. "Never" is meant for good; "don't look at the price" may only be about now, so that counts for an app or a site.
    private static let lead = #"(?:(?:please|hey|ok|okay|and|also|terp),? )*"#, tail = #"(?:,? (?:again|any ?more|ever|please|from now on|thanks|thank you))*[.!]*"#
    private static let shut = Rule(lead + #"(?:(never(?: ever)?|(?:don['’]?t|do not) ever) look (?:at|into|inside)|(?:don['’]?t|do not|stop) look(?:ing)? (?:at|into|inside)|(?:stay|keep) out of) (.+?)("# + tail + ")", .caseInsensitive)
    private static let kept1 = Rule(lead + #"(?:(this (?:window|app|site|website|page|tab)) is private|keep (this (?:window|app|site|website|page|tab)) private)"# + tail, .caseInsensitive)
    private static let reopen = Rule(lead + #"(?:you (?:can|may)|you['’]re allowed to|you are allowed to|it['’]?s (?:ok|okay|fine) to) look (?:at|into|inside) (.+?),? again[.!]*|"# + lead + #"(.+?) (?:is not|isn['’]?t) private(?: any ?more)?[.!]*"#, .caseInsensitive)
    private static let shutList = Rule(#"what(?:'s| is| do you keep) private|what (?:do you stay out of|don't you look at|do you not look at|are you not looking at|are you not allowed to look at)"#)
    private static let noName: Set<String> = ["me", "him", "her", "them", "us", "you", "screen", "display", "everything", "anything", "all", "way", "up", "down", "trouble", "touch", "sight", "reach", "mind", "window", "app", "site", "page"]
    private static func thing(_ t: String) -> String? {
        var n = Rule(#"^(?:the |my |our )|(?: (?:app|website|site|web site|page|window|windows))$"#, .caseInsensitive).replace(t.trimmingCharacters(in: CharacterSet(charactersIn: " \"“”")), "").trimmingCharacters(in: .whitespaces)
        n = Rule(#" dot (?=[a-z]{2,}$)"#, .caseInsensitive).replace(n, ".")
        let w = Words.clean(n)
        if ["this", "that", "it", "here"].contains(w.first ?? ""), w.count < 3 { return Words.clean(t).contains("app") ? "this app" : "this" }
        return w.isEmpty || w.count > 5 || w.joined().count < 3 || w.count == 1 && noName.contains(w[0]) ? nil : n
    }
    private static func privacy(_ t: String) -> Step? {
        if shutList.full(Words.joined(t)) != nil { return Step(["do": "private", "list": true]) }
        guard !t.contains("?") else { return nil }
        if let m = kept1.full(t), let n = m.first.flatMap(thing) { return Step(["do": "private", "name": n, "sure": true]) }
        // "My account is not private" is only a remark, unless that name is on the list.
        if let m = reopen.full(t), let n = m.first.flatMap(thing) { return Step(["do": "private", "name": n, "off": true, "sure": m[1] != nil && !n.hasPrefix("this")]) }
        guard let m = shut.full(t), let n = m[2].flatMap(thing) else { return nil }
        let sure = m[1] != nil || n.hasPrefix("this") || Shut.isSite(n) || Rule(#"\b(?:again|any ?more|ever|from now on)\b"#, .caseInsensitive).has(m[3] ?? "") || Rule(#" (?:app|website|site)$"#, .caseInsensitive).has(m[2] ?? "")
        return Step(["do": "private", "name": n, "sure": sure])
    }
    public static func sensitiveMemory(_ text: String) -> Bool {
        guard let value = note.full(text.flat)?[1] else { return false }
        return secretNote(value)
    }

    private static let credential = Rule(#"\b(?:password|passcode|passphrase|pin|secret key|api key|access token)\s*(?:is\b|:|=)\s*\S+"#, .caseInsensitive)
    static func secretNote(_ value: String) -> Bool {
        credential.has(value) || ListsWords.isSecret(value) || SnippetsKnack.secret(value) != nil
    }

    /// "Remember that ..." and "when I say ..., do ...": both have a fixed shape, so they need no model. Only for finished sentences.
    public static func kept(_ text: String) -> Step? {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if let p = privacy(t) { return p }
        if let m = phrase.full(t), let name = m[1].map({ Words.joined($0) }), let rest = m[2] {
            // An explanation rejected by the vocabulary editor is still
            // an explanation, not a request to install a routine.
            let meaning = Words.joined(rest)
            guard meaning != "i mean", !meaning.hasPrefix("i mean ") else { return nil }
            guard !name.isEmpty, name.split(separator: " ").count <= 5, !Words.isStop(name), Words.verdict(name) == nil else { return nil }
            let goals = between.split(rest).map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
            return goals.isEmpty ? nil : Step(["do": "routine", "name": name, "goals": goals])
        }
        if !t.contains("?"), Knacks.asked(t) == nil, parts(t).count == 1, let n = note.full(t)?[1] { return Step(["do": "remember", "note": n.capital]) }
        return nil
    }

    // MARK: finding the one thing to do

    /// What to do for these words in this window, or nothing. `rows` is only asked for when the words are about something in it.
    static func isErase(_ text: String) -> Bool { fixed.contains { $0.1 == .erase && $0.0.full(plain(text)) != nil } }
    private static let anySong = Rule(#"(?:(?:hey|terp ?pilot|terp|please|now|and|can you|could you|would you|i want you to) )*(?:(?:how about )?(?:play|put on)|(?:how|what) about (?:playing|putting on))(?: me)? (?:a song|a track|some music|any song)(?: (?:on|in|from) (?:apple )?music)?(?: (?:please|for me|now))*"#)
    // Preserve titles before normalization turns “A Song” into a request for anything.
    // An apostrophe within a word is not a quotation mark.
    static let songQuotes = Rule(#"["“”„‟‘‚‛«»‹›「」『』｢｣《》〈〉〝〞〟`＂]|(?<!\p{L})['’]|['’](?!\p{L})"#)
    // Only the player can lose its quotes. A title may itself be called “Music”.
    private static let player = Rule(#"(?i)\b((?:on|in|from|with|using|resume|unpause|continue)\s+(?:the\s+)?)(\S)(apple music|spotify|music app|music)(\S)(?=\s|[.,!?]|$)"#)
    private static let playerQuotes: Set<String> = ["\"\"", "''", "“”", "‘’", "„“", "‚‘", "«»", "‹›", "「」", "『』", "｢｣", "《》", "〈〉", "〝〞", "〝〟", "＂＂", "``"]
    static func unquotePlayer(_ text: String) -> String {
        guard songQuotes.has(text), let m = player.find(text),
              let lead = m[1], let open = m[2], let name = m[3], let close = m[4],
              playerQuotes.contains(open + close) else { return text }
        return text.replacingCharacters(in: m.range, with: lead + name)
    }
    static func wantsSong(_ text: String) -> Bool {
        let command = unquotePlayer(text)
        return anySong.full(Words.joined(command)) != nil && !songQuotes.has(command)
    }

    // plain() drops "in Chrome" and leading "no". Match the complete request before either is lost.
    private static let chromeTab = Rule(#"(?:(?:hey|terp ?pilot|terp|please|can you|could you|would you),?\s+)*(?:open\s+(?:a\s+)?)?new\s+(?:(?:google\s+)?chrome\s+tab|tab\s+(?:in|on)\s+(?:google\s+)?chrome)(?:,?\s+please)?[.!?]?"#, .caseInsensitive)
    static func wantsChromeTab(_ text: String) -> Bool {
        chromeTab.full(text.trimmingCharacters(in: .whitespacesAndNewlines)) != nil
    }

    /// A trailing destination is part of the order. A name on a window or a matching menu shortcut cannot identify the app.
    // A shortcut miss doesn't release the named destination. Only window
    // commands carry this requirement, not text like "type ... in Chrome".
    private static let browserControl = Rule(#"^(?:close|reopen|restore|refresh|reload|zoom|scroll|go back|go forward|switch to|next tab|previous tab|click|press|tap|select|choose)\b"#)
    private static let tabName = Rule(#" (?:in|on) (?:the|my|that) (\w+) tab\b"#)

    // Use the same whole phrases as find(). “Go to the last tab” and
    // “switch to the previous tab” both require the previous-tab action.
    private static func fixedNavigation(_ command: String) -> Reflex? {
        guard let hit = fixed.first(where: { $0.0.full(command) != nil })?.1 else { return nil }
        switch hit {
        case .page, .scroll: return hit
        case .step(let args) where args["do"] == "pc" && ["next tab", "previous tab", "new tab"].contains(args["act"] ?? ""):
            return hit
        default: return nil
        }
    }

    /// Relative directions start at the watched tab. An explicit request for
    /// a new tab in a named browser can start independently of that window.
    static func relativeTab(_ text: String) -> Bool {
        let (command, tail) = shortened(text)
        guard case .step(let args) = fixedNavigation(command) else { return false }
        if args["act"] != "new tab" { return true }
        return !destination.all(tail).contains { ["chrome", "safari"].contains($0.first ?? "") }
    }

    struct BrowserScope {
        let command: String, tail: String

        // A named app after a browser command is an explicit handoff,
        // never permission to open an arbitrary app or window.
        var application: (name: String, bundle: String)? = nil

        func here(_ screen: Screen?, _ desktop: Desktop) -> Bool {
            application == nil && Reflexes.here(tail, screen, desktop, planned: true)
        }

        // A switch can only raise an existing window of the requested browser.
        // An app with a similar name, a different bundle or an ambiguous window is not enough.
        func window(for step: Step, on desktop: Desktop) -> Int? {
            let targets = destination.all(tail)
            guard targets.count == 1, let name = targets[0].first, ["chrome", "safari"].contains(name) else { return nil }
            let bundle = name == "chrome" ? "com.google.Chrome" : "com.apple.Safari"
            let choices: [Int]
            if step.act == "window", let n = step.int("window") { choices = [n] }
            else if step.act == "open" {
                let app = (step.string("app") ?? "").trimmingCharacters(in: .whitespaces).lowercased()
                guard app == name || (name == "chrome" && app == "google chrome") else { return nil }
                choices = desktop.windows().map(\.number)
            } else { return nil }
            let matches = choices.filter { n in
                guard let s = try? desktop.peek(n) else { return false }
                return s.key == n && s.bundle == bundle && s.isBrowser && !s.isClosed
            }
            return matches.count == 1 ? matches.first : nil
        }

        var requiredTab: String? {
            guard application == nil, case .step(let args) = fixedNavigation(command) else { return nil }
            return args["act"]
        }

        // A page control or a similarly named item under History is not a
        // native tab command. Resolve the full path, including its browser.
        static func tabCommand(_ path: [String], in bundle: String) -> String? {
            guard path.count == 2 else { return nil }
            if bundle == "com.microsoft.edgemac", path == ["File", "New Tab"] { return "new tab" }
            if ["com.apple.Safari", "com.google.Chrome"].contains(bundle), AXScreen.newTabMenus.contains(path) {
                return "new tab"
            }
            switch (bundle, path[0], path[1]) {
            case ("com.apple.Safari", "Window", "Show Next Tab"),
                 ("com.apple.Safari", "Fenster", "Nächsten Tab anzeigen"),
                 ("com.apple.Safari", "Fenster", "Nächsten Tab einblenden"),
                 ("com.google.Chrome", "Tab", "Select Next Tab"): return "next tab"
            case ("com.apple.Safari", "Window", "Show Previous Tab"),
                 ("com.apple.Safari", "Fenster", "Vorherigen Tab anzeigen"),
                 ("com.apple.Safari", "Fenster", "Vorherigen Tab einblenden"),
                 ("com.google.Chrome", "Tab", "Select Previous Tab"): return "previous tab"
            default: return nil
            }
        }

        static let tabKeys = ["new tab": Chord([.cmd], "t"), "next tab": Chord([.ctrl], "tab"),
                              "previous tab": Chord([.ctrl, .shift], "tab")]
        static func tabAction(_ step: Step, _ screen: Screen?) -> String? {
            if step.act == "pc" { return step.string("act") }
            guard let s = screen, s.isBrowser, !s.isClosed else { return nil }
            if step.act == "menu", let path = step.raw["path"] as? [String] {
                return tabCommand(path, in: s.bundle)
            }
            guard step.act == "key", let chord = Chord(step.string("keys") ?? ""),
                  let path = s.command(chord), let act = tabCommand(path, in: s.bundle) else { return nil }
            // The shortcut and its menu item must agree on the same direction.
            if chord == tabKeys[act] || (act == "next tab" && chord == Chord([.cmd, .shift], "]"))
                || (act == "previous tab" && chord == Chord([.cmd, .shift], "[")) { return act }
            return nil
        }

        // Only a successful effect belonging to this clause can release the
        // next destination. Looking, switching windows or a failed click cannot.
        func matches(_ step: Step, _ screen: Screen?) -> Bool {
            guard application == nil else { return false }
            let verb = command.split(separator: " ").first
            let act = step.act == "pc" ? step.string("act") : nil
            let chord = step.act == "key" ? Chord(step.string("keys") ?? "") : nil
            let menu = step.act == "menu" ? step.strings("path").last.map(Words.joined) : nil
            if let expected = Knacks.asked(command), expected["do"] == "browse" {
                // In particular, closing a popup is not closing a window.
                return step.act == "browse" && expected["act"] == step.string("act")
                    && (expected["text"] == nil || expected["text"] == step.string("text").map(Words.joined))
            }
            switch fixedNavigation(command) {
            case .step(let args):
                return Self.tabAction(step, screen) == args["act"]
            case .page(let page) where page != "reload": return act == page
            case .scroll(let way): return step.act == "scroll" && (step.string("way") ?? "down") == way
            default: break
            }
            switch verb {
            case "click", "press", "tap", "select", "choose", "open":
                guard let object = aim.full(command)?[2] else { return false }
                // "below the invoice" locates Settings. Invoice itself can
                // be clicked to expand it, but that cannot advance the plan.
                let target = relativeTo.replace(object, "")
                let row = step.act == "click" ? screen?.row(step.id) : nil
                guard let name = menu ?? row.map({ Words.joined($0.name) }), !name.isEmpty else { return false }
                let bare = kindWord.replace(target, "")
                if target == name || bare == name { return true }
                // “Top” can be part of “Top Stories”. Prefer a full label,
                // and never shorten the target to the landmark used to find it.
                let label = qualifier.replace(target, "")
                guard label == name || kindWord.replace(label, "") == name else { return false }
                if let landmark = relativeTo.find(object)?[0], (landmark + " ").contains(" \(name) ") { return false }
                return screen?.rows.contains { row in
                    let full = Words.joined(row.name)
                    return full == target || full == bare
                } == false
            case "reload", "refresh":
                return act == "reload" || chord == Chord("cmd+r") || menu == "reload page" || menu == "reload"
            case "close":
                let tab = command.split(separator: " ").contains("tab")
                return act == (tab ? "close tab" : "close") || chord == Chord("cmd+w") || menu == (tab ? "close tab" : "close window")
            case "scroll":
                guard step.act == "scroll" else { return false }
                let way = step.string("way") ?? "down"
                if let edge = Reflexes.toEdge(command) { return way == edge }
                return way == (command.split(separator: " ").contains("up") ? "up" : "down")
            default: return false
            }
        }
    }

    private static let qualifier = Rule(#"^(?:(?:red|green|blue|yellow|orange|purple|gray|grey|black|white|first|second|third|last|top|bottom|left|right) )+"#)
    private static let relativeTo = Rule(#" (?:above|below|under|beneath|beside|near|next to|to the (?:left|right) of|in front of|behind|inside|within) .+$"#)
    private static let openApp = Rule(#"(?:open|launch) (?:the )?([a-z0-9]+(?: [a-z0-9]+){0,5}?)(?: app)?"#)

    static func browserSequence(_ requests: [String], after done: Int, on desktop: Desktop) -> [BrowserScope] {
        var result: [BrowserScope] = []
        var previous: BrowserScope?
        for (i, text) in requests.enumerated() {
            let command = civil(text)
            let next: BrowserScope
            if let scope = browserScope(text) { next = scope }
            else if let previous {
                if let name = openApp.full(command)?[1], let app = desktop.named(name), !app.bundle.isEmpty {
                    next = BrowserScope(command: "", tail: "", application: (name, app.bundle))
                } else if previous.application == nil, browserControl.has(command) || command.hasPrefix("open ") || fixedNavigation(command) != nil {
                    // “Click Confirm” or “open the invoice” still belongs
                    // to the same browser, even after a local shortcut.
                    next = BrowserScope(command: command, tail: previous.tail)
                } else { continue }
            } else { continue }
            previous = next
            if i >= done { result.append(next) }
        }
        return result
    }

    static func browserScope(_ text: String) -> BrowserScope? {
        let (command, tail) = shortened(text)
        guard destination.has(tail), browserControl.has(command) || fixed.contains(where: { $0.0.full(command) != nil }) else { return nil }
        return BrowserScope(command: command, tail: tail)
    }

    private static func here(_ tail: String, _ screen: Screen?, _ desktop: Desktop?, planned: Bool = false) -> Bool {
        let targets = destination.all(tail)
        if targets.isEmpty { return true }
        guard targets.count == 1, let s = screen, s.isBrowser, !s.isClosed,
              let now = desktop?.current(), now.isBrowser, !now.isClosed,
              now.bundle == s.bundle, now.key == s.key else { return false }
        switch targets[0].first {
        case "chrome": return s.bundle == "com.google.Chrome"
        case "safari": return s.bundle == "com.apple.Safari"
        case "browser": return true
        case "tab":
            // Page controls and window titles cannot speak for the tab strip.
            guard planned, let name = tabName.find(tail)?[1], name != "private",
                  (try? now.read()) != nil, !now.isClosed else { return false }
            let tabs = now.tabs
            let matches = tabs.filter { Words.joined($0.label) == name }
            return matches.count == 1 && matches[0].selected == true && tabs.filter { $0.selected == true }.count == 1
        default: return false
        }
    }

    public static func find(_ text: String, screen: Screen?, desktop: Desktop?, rolling: Bool = false, rows look: () -> [Row]) -> Reflex? {
        find(text, screen: screen, desktop: desktop, rolling: rolling, selectApp: { desktop?.has($0) == true }, rows: look)
    }

    static func find(_ text: String, screen: Screen?, desktop: Desktop?, rolling: Bool, selectApp: (String) -> Bool, rows look: () -> [Row]) -> Reflex? {
        var (said, tail) = shortened(text)
        let w = said.split(separator: " ").map(String.init)
        if said.isEmpty { return nil }
        if wantsChromeTab(text) { return .chromeTab }
        if said.hasSuffix("new tab"), Words.clean(text).contains("chrome") { return nil }
        guard here(tail, screen, desktop) else { return nil }
        if wantsSong(text) { return pc("play song") }
        if let url = spelled(text) { return .go(url, String(url.dropFirst(8).dropLast())) }
        if numbering.full(said) != nil { return screen == nil ? nil : .numbers }
        if gridding.full(said) != nil { return screen == nil ? nil : .grid }
        if ["grid", "the grid"].contains(said), screen != nil, named("grid", look()) == nil, screen.flatMap({ menuMatch("grid", $0) }) == nil { return .grid }          // many apps have a button of that name
        if enough2.full(said) != nil { return .unwatch }
        if let k = Knacks.asked(text) { return .step(k) }
        if aloud.full(said) != nil { return screen?.selection == nil ? nil : .aloud }
        if screen != nil, let e = toEdge(text) { return .scroll(e) }
        if screen != nil, let (what, up) = seek(text) { return .seek(what, up) }
        if screen != nil, let w = waits(said) { return .watch(w) }
        if let a = arrange(said), a.allSatisfy({ itself.contains($0.name) ? screen != nil : desktop?.has($0.name) == true || desktop?.isRunning($0.name) == true }) { return .arrange(a) }
        if let want = asksHow(said), let s = screen, let path = command(want, s.menuCommands()) { return .how(want, path) }
        if desktop?.has(said) != true, let url = homes[said], said.contains(" ") { return .go(url, said) }          // "Google Maps" is a place, not a search for maps
        if screen != nil, ponders(text) { return nil }
        if let s = screen, s.isBrowser, let f = Film.asked(said) {
            let rows = look()                               // first, or the address is the one of the tab before
            if Film.isOpen(s.url) { return .film(f) }
            if f == .ad, let r = Film.skipButton(rows) { return .click(r) }
        }
        let quotes = searchLiteral.all(text)
        if quotes.count == 1, let q = quotes[0][1] ?? quotes[0][2], let m = hunt.full(plain(searchLiteral.replace(text, " \(stand) "))), m.groups.contains(stand) { return hunting(m, text, screen, look, exactly: q) }
        if let m = hunt.full(said) { return hunting(m, text, screen, look) }
        if let (seconds, what) = clock(said) { return .step(["do": "timer", "seconds": String(seconds), "for": what]) }
        if screen != nil, rolls(said) { return .roll(Rule(#"\bup\b"#).has(said) ? "up" : "down", said.contains("slow")) }
        if w.count > 9 || joinedUp.has(said) { return nil }
        if paces.full(said) != nil { return rolling ? .pace(!said.contains("slow")) : nil }
        for (rule, what) in fixed where rule.full(said) != nil {
            if what == pc("play"), songQuotes.has(text) { return nil }
            if case .page = what, screen?.isBrowser != true { return screen.flatMap { menuMatch(said, $0) } }
            if case .scroll(let way) = what { return screen == nil ? nil : rolling && ["up", "down"].contains(way) ? .roll(way, false) : what }
            return what
        }
        if let l = level.full(said)?.first, let n = number(l) { return .step(["do": "pc", "act": "volume", "to": String(n)]) }
        if !said.utf8.allSatisfy({ $0 < 128 }) { said = shortened(text, matchingName: true).0 }
        if let want = point.full(said)?[1] {
            let rows = look()
            if let r = named(want, rows, any: true) ?? named(kindWord.replace(want, ""), rows, any: true) { return .mark(r) }
            return screen.flatMap { s in command(want, s.menuCommands()).map { .how(want, $0) } }          // not in the window, but in a menu
        }
        if let m = close.full(said), let name = m[1], !itself.contains(name) {
            let app = name == "apple music" ? "music" : name
            if app == "music", destination.has(tail) { return nil }
            if let d = desktop, d.isRunning(app) {
                if !said.hasSuffix(" window") { return .quit(app) }
                return screen.map { Words.targetName($0.app) == app || Words.targetName($0.app) == MacDesktop.plain(app) } == true ? pc("close") : nil          // one window, not the whole app
            }
            if said.hasPrefix("close "), let r = named(said, look()) { return .click(r) }
            return screen.flatMap { menuMatch(said, $0) }
        }
        guard let m = aim.full(said) else {             // just "notifications", or "no, the home button", or a menu command by its name
            let alone = kindWord.replace(Rule(#"^(?:the|my) "#).replace(said, ""), "")
            if alone.split(separator: " ").count <= 3, let r = named(alone, look()) { return .click(r) }
            return screen.flatMap { menuMatch(said, $0) }
        }
        let press = m[1] != nil, want = m[2] ?? "", bare = kindWord.replace(want, "")
        if itself.contains(want) { return nil }
        // "Open that file" means one of the user's, not the File menu. "Click file" does mean the menu.
        let theirs = !press && files.contains(want)
        if theirs, Rule(#"\b(?:the|my|that|this|a) \w+$"#).has(said) { return nil }
        if !press {
            let name = Rule(#" (?:app|website|site|tab)$"#).replace(want, "")
            if let s = screen, homes[name] != nil || want.hasSuffix(" tab"), s.isBrowser, case _ = look(), let t = tab(name, s.tabs) { return .click(t) }
            let local = same.contains { $0.contains(name) }
            if let desktop, name == "apple music" || name == "music" {
                guard !conflictingMusicApp(text, desktop: desktop) else { return nil }
                guard !destination.has(tail), !want.hasSuffix(" tab"), !want.hasSuffix(" site"), !want.hasSuffix(" website") else { return nil }
                // Capture the system player too. Keep an unavailable player on the
                // explicit clarification path instead of sending it to the planner.
                _ = selectApp("music")
                return .app("music")
            }
            if !local, selectApp(name) { return .app(name) }
            if !local, let url = homes[name] { return .go(url, name) }
        }
        if theirs { return nil }
        let rows = look()
        if press, let other = ["play": "pause", "pause": "play"][want], named(want, rows) == nil {          // "hit play": the button of the video, or else whatever is playing
            func button(_ w: String) -> Row? { rows.first { $0.kind.pressable && $0.enabled && Rule("\(w)(?: video)?(?: \\(\\w+\\))?", .caseInsensitive).full($0.label) != nil } }
            if let r = button(want) { return .click(r) }
            return button(other) == nil && candidates(want, rows).isEmpty ? pc(want) : nil          // it plays already, and the key would stop it
        }
        if let r = named(want, rows, going: !press) ?? named(bare, rows, going: !press) { return .click(r) }
        let several = [want, bare].lazy.map { candidates($0, rows, going: !press) }.first { $0.count > 1 } ?? [], which = (2...9).contains(several.count) ? Reflex.choose(inOrder(several)) : nil
        return press && which != nil ? which : screen.flatMap { menuMatch(said, $0) ?? menuMatch(want, $0) } ?? which
    }

    /// The one open tab of that name.
    private static func tab(_ want: String, _ tabs: [Row]) -> Row? {
        let esc = NSRegularExpression.escapedPattern(for: want)
        let rule = Rule("^\(esc)\\b|\\b\(esc)$")
        let hits = tabs.filter { want.count > 0 && rule.has(Words.joined($0.label)) }
        return hits.count == 1 ? hits[0] : nil
    }

    /// A menu command said by its name: "new folder", "show sidebar". Only the exact words, and only when there is one of them.
    static func menuMatch(_ want: String, _ screen: Screen) -> Reflex? {
        guard want.count > 2 else { return nil }
        let hits = screen.menuCommands().filter { $0.count > 1 && Words.joined($0.last!) == want }
        return hits.count == 1 ? .menu(hits[0]) : nil
    }

    private static let stand = "quotedwords", entered = Rule(" and (?:hit|press) (?:enter|return)$")
    /// `exactly`: these words stood in quotation marks, so they are taken as they are.
    private static func hunting(_ m: Rule.Match, _ text: String, _ screen: Screen?, _ look: () -> [Row], exactly: String? = nil) -> Reflex? {
        if parts(text).count > 1 || exactly == nil && (odd.has(text) || trails.has(text)) { return nil }          // "search for some...": the rest is still to come
        guard let what = exactly ?? [m[2], m[4], m[6], m[9]].compactMap({ $0 }).first.map({ hums.replace(Words.original(entered.replace($0, ""), in: text), "").trimmingCharacters(in: .whitespaces) }), !what.isEmpty else { return nil }
        let site = [m[1], m[3], m[5], m[7], m[8]].compactMap { $0 }.first
        if exactly == nil, privateTopic(Words.joined(what)) { return nil }
        if exactly == nil, m[1] == nil, m[8] == nil {
            let topic = Words.joined(what)
            // Only a bare category can use this shortcut. Keep "in my notebooks" local.
            let inBox = boxed.has(Words.joined(text)) && category.full(topic) != nil
            let title = site != nil && mediaTitle.full(topic) != nil
            if !inBox && !title && appLesson.full(topic) == nil,
               localQuery.has(topic) || (site == nil && unspecifiedScope.has(topic)) || m[4] != nil && searchWithin.has(topic) { return nil }
        }
        if exactly == nil, question.has(Words.joined(what)) || what.split(separator: " ").count > 12 || itself.contains(Words.joined(what)) { return nil }      // an answer is wanted, not results
        let rows = screen == nil ? [] : look()               // first, or the address is the one of the tab before
        let host = screen.flatMap { URL(string: $0.url)?.host } ?? ""
        let here = engines.first { URL(string: $0.value)?.host.map { host == $0 || ("." + host).hasSuffix("." + $0.replacingOccurrences(of: "www.", with: "")) } ?? false }?.key
        if let site, site != here { return .search(nil, what, engines[site]! + query(what)) }
        let address = here.map { engines[$0]! + query(what) }
        let box = screen == nil ? nil : searchBox(rows)
        if box == nil, boxed.has(Words.joined(text)) { return nil }          // the one that was meant is not to be found so easily
        if box != nil || address != nil { return .search(box, what, address) }
        return .search(nil, what, engines["google"]! + query(what))
    }
}

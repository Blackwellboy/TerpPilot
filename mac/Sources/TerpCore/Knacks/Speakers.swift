import Foundation

/// One thing that sound comes out of or goes into, as macOS lists it.
struct SoundDevice: Equatable, Sendable {
    enum Way: Sendable { case builtIn, bluetooth, usb, hdmi, displayPort, airPlay, made, other }
    let uid: String, name: String, way: Way
    var isOn = false
}
/// What the knack does to the Mac's sound. `mic` is true for microphones. The tests put a made-up desk here.
struct SoundRig: Sendable {
    var list: @Sendable (_ mic: Bool) throws -> [SoundDevice]
    var use: @Sendable (_ uid: String, _ mic: Bool) throws -> Void
    /// 0 to 100, or nothing if this microphone does not say.
    var level: @Sendable (_ uid: String) -> Int?
    /// False if this microphone does not let anybody change it.
    var setLevel: @Sendable (_ uid: String, _ to: Int) -> Bool
}

struct SpeakersKnack: Knack {
    var rig: SoundRig?
    init(rig: SoundRig? = nil) { self.rig = rig }

    let acts: Set<String> = ["sound"]
    let guide = """
    {"do":"sound","act":"play","to":"headphones"}   where the Mac's sound comes out: a name or a kind (speakers, AirPods, TV). "act":"mic" with "to" is which microphone is used, "act":"level" with "to":70 the microphone's own volume. "act":"list" or "mics" tells what there is and what is used now
    """

    // MARK: the words

    private static let mic = "(?:mic|mics|microphone|microphones)", micWord = Rule(#"\b(?:mic|mics|microphones?|input|mikrofon\w*|mikro|eingang)\b"#)
    private static let ears = #"(?:head ?phones?|head ?sets?|ear ?phones?|ear ?buds?|air ?pods?|(?:loud ?)?speakers?|sound ?bar|home ?pods?)(?: (?:pro|max|mini))?"#
    private static let near = Rule(#"\b(?:sound|audio|output|input|mic|mics|microphones?|speakers?|loudspeakers?|sound ?bar|head ?phones?|head ?sets?|ear ?phones?|ear ?buds?|air ?pods?|home ?pods?|ton|lautsprecher\w*|kopfhorer|mikrofon\w*|mikro|ausgabe|eingang)\b"#)

    private static let moves = Rule(#"(?:switch|change|set|move|put|send|route|play|direct|redirect|transfer|get) (?:all )?(?:of )?(?:the |my |this |any )?(?:(?:mac|computer|system)(?:'s|s)? )?(?:(?:sound|audio) output|sounds?|audio|output|speakers?)(?: device)?(?: back)?(?: over)? (?:to|through|on|onto|out of|over|via) (.+)"#)
    private static let uses = Rule(#"(?:use|switch (?:over |back )?to|change (?:over |back )?to|(?:play|put) (?:it|this|that|everything) (?:back )?(?:through|on|over|to)) ((?:[\w'-]+ ){0,4}"# + ears + ")")
    private static let mics = [
        Rule("(?:use|switch (?:over |back )?to|change (?:over |back )?to|listen (?:through|with|on)) (.+?) \(mic)"),
        Rule("(?:switch|change|set) (?:the |my )?(?:\(mic)|(?:sound |audio )?input)(?: input)?(?: device)?(?: back)?(?: over)? to (.+)"),
        Rule("use (.+?) (?:as|for) (?:the |my |a )?(?:\(mic)|(?:sound |audio )?input)"),
    ]

    private static let gain = "(?:volume|level|gain|input level|input volume|sensitivity)"
    private static let itsLevel = "(?:the |my )?(?:\(mic)(?:'s)?(?: \(gain))?|(?:sound |audio )?input \(gain)|\(gain) (?:of|on|for) (?:the |my )?\(mic))"
    private static let levels = Rule("(?:(?:set|turn|put|change|bring) )?\(itsLevel) (?:up |down |back )?(?:to |at )?([a-z0-9 ]+?)(?: percent)?")
    private static let bit = "(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?"
    private static let louder = Rule("(?:turn|bring) \(itsLevel) up\(bit)|turn up \(itsLevel)\(bit)|make \(itsLevel) (?:louder|higher|more sensitive)|(?:raise|increase) \(itsLevel)\(bit)")
    private static let quieter = Rule("(?:turn|bring) \(itsLevel) down\(bit)|turn down \(itsLevel)\(bit)|make \(itsLevel) (?:quieter|softer|lower|less sensitive)|(?:lower|reduce|decrease) \(itsLevel)\(bit)")
    private static let howLoud = Rule("(?:what's|what is) (?:the |my )?(?:\(mic)(?:'s)? \(gain)|(?:sound |audio )?input \(gain))(?: at| set to)?|how (?:loud|sensitive) is (?:the |my )?\(mic)(?: set)?")

    private static let gear = "(?:(?:sound|audio|output)(?: output)? (?:devices?|outputs?)|speakers?|loudspeakers?|output|headphones)"
    private static let who = "(?:am i|are we|are you|is (?:my|the|this) (?:mac|computer|sound|audio))"
    private static let what = "(?:what|which)", whatIs = "(?:what's|what is|which is|tell me)"
    private static let there = "(?:do i have|have i got|are(?: there)?|are (?:connected|available|plugged in)|can i (?:use|choose|pick|choose from|pick from|switch to))"
    private static let asksOut = [
        Rule("\(what) \(gear) \(who) (?:using|on|playing (?:on|through|from|over)|coming (?:out of|from|through))(?: at the moment| currently)?"),
        Rule("\(what) \(gear) (?:is|are) (?:in use|being used|active|selected|on|playing)"),
        Rule("where(?:'s| is| does) (?:the |my )?(?:sound|audio)(?: (?:playing|play|coming|come|going|go))?(?: (?:out|out of|from|to|on|through))?"),
        Rule("\(whatIs) (?:the |my )?(?:current |selected )?(?:(?:sound|audio) (?:output|device|output device)|output device)"),
        Rule("(?:what|where|which speakers) (?:can|could) i play (?:the |my |some )?(?:sounds?|audio|music)(?: (?:on|through|to|from))?"),
        Rule("\(what) (?:(?:sound|audio|output)(?: output)? (?:devices|outputs)|(?:loud)?speakers) \(there)"),
        Rule("(?:list|show me|read me|tell me)(?: all)?(?: of)?(?: the| my)? (?:(?:sound|audio|output)(?: output)? (?:devices|outputs))"),
    ]
    private static let asksMic = [
        Rule("\(what) \(mic) (?:am i|are we|are you|is (?:my|the|this) (?:mac|computer)) (?:using|on|listening (?:on|with|through|to))(?: at the moment| currently)?"),
        Rule("\(what) \(mic) (?:is|are) (?:in use|being used|active|selected|on)"),
        Rule("\(whatIs) (?:the |my )?(?:current |selected )?(?:(?:sound|audio) input|input device|(?:sound|audio) input device)"),
        Rule("\(what) (?:\(mic)|(?:sound |audio )?(?:input devices|inputs)) \(there)"),
        Rule("(?:list|show me|read me|tell me)(?: all)?(?: of)?(?: the| my)? (?:microphones|mics|(?:sound |audio )?input devices)"),
    ]

    // With one of these inside, it is a longer sentence and no name.
    private static let glue: Set<String> = ["and", "then", "or", "but", "with", "for", "from", "of", "is", "are", "that", "where", "if", "when", "because", "so", "while", "until", "tab", "page", "window", "site", "website", "app", "file", "slide", "in", "on", "to", "as", "at", "not", "don't", "volume", "settings", "sound", "audio", "sample", "clip"]
    // "Put the sound on mute": something else is wanted.
    private static let noName: Set<String> = ["", "it", "this", "that", "one", "mute", "unmute", "muted", "loud", "louder", "low", "lower", "high", "higher", "quiet", "quieter", "silent", "pause", "play", "repeat", "loop", "off", "zero", "minimum", "maximum", "normal", "default", "something", "something else", "another", "different", "new", "which", "what", "any"]
    private static func name(_ words: String?, _ text: String) -> String? {
        guard let words else { return nil }
        let w = words.split(separator: " ").map(String.init), bare = Self.bare(words).joined(separator: " ")
        guard w.count <= 6, glue.isDisjoint(with: w), !noName.contains(bare), Reflexes.number(words.replacingOccurrences(of: " percent", with: "")) == nil else { return nil }
        return Words.original(words, in: text)
    }

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard Self.near.has(said), said.count < 120 else { return nil }
        if Self.micWord.has(said) {
            if Self.asksMic.contains(where: { $0.full(said) != nil }) { return ["do": "sound", "act": "mics"] }
            if Self.howLoud.full(said) != nil { return ["do": "sound", "act": "level"] }
            if Self.louder.full(said) != nil { return ["do": "sound", "act": "level", "to": "louder"] }
            if Self.quieter.full(said) != nil { return ["do": "sound", "act": "level", "to": "quieter"] }
            if let m = Self.levels.full(said), let n = m[1].flatMap(Reflexes.number) { return ["do": "sound", "act": "level", "to": String(n)] }
            for r in Self.mics { if let n = Self.name(r.full(said)?[1], text) { return ["do": "sound", "act": "mic", "to": n, "heard": "yes"] } }
            return nil
        }
        if Self.asksOut.contains(where: { $0.full(said) != nil }) { return ["do": "sound", "act": "list"] }
        // Whether there is one of that name is only known later. If not, a brain gets it: "change the audio to Spanish" is about a film.
        if let n = Self.name(Self.moves.full(said)?[1] ?? Self.uses.full(said)?[1], text) { return ["do": "sound", "act": "play", "to": n, "heard": "yes"] }
        return nil
    }

    // MARK: which one is meant

    // Two words or one, and other words for the same.
    private static let spelt: [(Rule, String)] = [
        (#"\bair pods?\b"#, "airpods"), (#"\bhead (phone|set)"#, "head$1"), (#"\bear (phone|bud)"#, "ear$1"), (#"\bhome pod"#, "homepod"), (#"\bsound bar"#, "soundbar"), (#"\bloud ?speaker"#, "speaker"),
        (#"\bmac book"#, "macbook"), (#"\bbuilt in\b"#, "builtin"), (#"\bblue tooth\b"#, "bluetooth"), (#"\b(?:television|t v|telly)\b"#, "tv"), (#"\bdisplay port\b"#, "displayport"),
    ].map { (Rule($0.0), $0.1) }
    private static let empty: Set<String> = ["the", "my", "a", "an", "our", "your", "this", "that", "device", "output", "input", "back", "mic", "mics", "microphone", "microphones", "sound", "audio", "own", "itself"]
    static func tokens(_ name: String) -> [String] { spelt.reduce(Words.joined(name)) { $1.0.replace($0, $1.1) }.split(separator: " ").map(String.init) }
    private static func one(_ w: String) -> String { w.count > 3 && w.hasSuffix("s") && !w.hasSuffix("ss") ? String(w.dropLast(w.hasSuffix("'s") ? 2 : 1)) : w }
    /// What the user called it, without the small words.
    static func bare(_ want: String) -> [String] { tokens(want).filter { !empty.contains($0) } }

    private static let onHead = Rule(#"\b(?:head(?:phone|set)s?|ear(?:phone|bud)s?|airpods?|buds|beats(?! pill)|powerbeats|w[hf] ?\d|quietcomfort|qc ?\d|jabra|arctis|hyperx|momentum)"#)
    private static let loud = Rule(#"\b(?:speakers?|soundbar|homepods?|sonos|beats pill|soundlink|megaboom|boom ?\d|flip ?\d|charge ?\d)\b"#), tv = Rule(#"\b(?:tv|hdmi|bravia|roku|vizio)\b"#), shown = Rule(#"\b(?:display|monitor)\b"#)
    /// Does this word name a kind of device? Nothing if it is only a part of a name. `loosely`: it could be one, and nothing says so.
    private static func kind(_ word: String, _ d: SoundDevice, _ loosely: Bool) -> Bool? {
        let name = tokens(d.name).joined(separator: " "), head = onHead.has(name)
        switch one(word) {
        case "headphone", "headset", "earphone", "earbud": return head || loosely && d.way == .bluetooth && !loud.has(name)
        case "speaker": return !head && (loud.has(name) || d.way == .builtIn || loosely && d.way != .made)
        case "macbook", "mac", "laptop", "computer", "builtin", "internal", "imac": return d.way == .builtIn && !head
        case "tv": return tv.has(name) || loosely && [.hdmi, .airPlay, .displayPort].contains(d.way)
        case "monitor", "display", "screen": return shown.has(name) || [.hdmi, .displayPort].contains(d.way) && !tv.has(name) || loosely && d.way == .hdmi
        case "hdmi": return d.way == .hdmi || name.contains("hdmi")
        case "displayport": return d.way == .displayPort
        case "bluetooth", "wireless": return d.way == .bluetooth || name.contains(word)
        case "usb": return d.way == .usb || name.contains("usb")
        case "airplay": return d.way == .airPlay
        case "external": return d.way != .builtIn && d.way != .made || name.contains("external")
        default: return nil
        }
    }
    private static func named(_ word: String, _ d: SoundDevice) -> Bool {
        tokens(d.name).contains { t in
            if one(t) == one(word) && t.hasSuffix("'s") == word.hasSuffix("'s") { return true }
            // The beginning of a name is enough, but "Ada" is not "Ada's AirPods".
            return word.count > 3 && t.hasPrefix(word) && !t.contains("'")
        }
    }
    /// The devices these words fit: by the whole name, then by every word, then by what it could be, then by how it sounds.
    static func fits(_ want: String, _ all: [SoundDevice]) -> [SoundDevice] {
        let w = bare(want)
        if ["other", "other one"].contains(w.joined(separator: " ")) { let rest = all.filter { !$0.isOn }; return all.count == 2 && rest.count == 1 ? rest : [] }
        let whole = all.filter { tokens($0.name) == tokens(want) }
        if !whole.isEmpty { return whole }
        guard !w.isEmpty else { return [] }
        let exactly = all.filter { d in w.allSatisfy { kind($0, d, false) ?? named($0, d) } }
        if !exactly.isEmpty { return exactly }
        let maybe = all.filter { d in w.allSatisfy { kind($0, d, true) ?? named($0, d) } }
        if !maybe.isEmpty { return maybe }
        guard !isKind(want) else { return [] }
        // "Aida's AirPods", "the yetti". A kind is never guessed, and "Robby" is still not "Robby's AirPods".
        let near = all.filter { d in w.allSatisfy { x in kind(x, d, false) ?? (named(x, d) || x.count > 3 && tokens(d.name).contains { alike(x, $0) >= 0.75 && $0.hasSuffix("'s") == x.hasSuffix("'s") }) } }
        if !near.isEmpty { return near }
        let heard = w.joined()
        return heard.count < 5 || !kinds.isDisjoint(with: w.map(one)) ? [] : all.filter { alike(heard, bare($0.name).joined()) >= 0.8 }
    }
    private static let kinds: Set<String> = ["headphone", "headset", "earphone", "earbud", "airpod", "speaker", "macbook", "mac", "laptop", "computer", "builtin", "internal", "imac", "tv", "monitor", "display", "screen", "hdmi", "displayport", "bluetooth", "wireless", "usb", "airplay", "external", "other", "soundbar", "homepod"]
    /// Nothing but kinds, so that no brain knows better than the list of devices.
    static func isKind(_ want: String) -> Bool { let w = bare(want); return !w.isEmpty && w.allSatisfy { kinds.contains(one($0)) } }

    static func listed(_ n: [String]) -> String { n.count < 2 ? n.first ?? "" : n.dropLast().joined(separator: ", ") + " and " + n.last! }

    static func choose(_ want: String, _ all: [SoundDevice], mic: Bool, heard: Bool) throws -> SoundDevice {
        guard !all.isEmpty else { throw Trouble(mic ? "this Mac has no microphone right now" : "this Mac has nothing to play sound on right now") }
        let hits = fits(want, all)
        if hits.count == 1 { return hits[0] }
        if hits.count > 1 {
            if Set(hits.map(\.name)).count == 1 { throw Trouble("there are \(hits.count) devices called \(hits[0].name), and I can't tell them apart. Choose one in System Settings, Sound") }
            throw Trouble("more than one fits: \(listed(hits.map(\.name))). Which one? Say its whole name")
        }
        if heard, !isKind(want) { throw Pass() }
        let away = Set(bare(want).map(one)).isDisjoint(with: ["tv", "airplay", "homepod"]) ? "Something on Bluetooth has to be connected first" : "Something on AirPlay has to be chosen in Control Center first"
        throw Trouble("I see no \(want.flat.cut(40)) here, only \(listed(all.map(\.name))). \(away)")
    }

    // MARK: asking first, telling

    /// A page can write "sound" too. What the user did not speak of is asked.
    func question(_ step: Step, spoken: String) -> String? {
        let to = step.string("to") ?? "", act = step.string("act") ?? "play"
        guard !to.isEmpty, ["play", "mic", "level"].contains(act) else { return nil }
        let said = Set(Self.tokens(spoken).map(Self.one)), words = Set(Self.bare(to).map(Self.one))
        if act == "level" { return Self.micWord.has(Words.joined(spoken)) ? nil : "Change the volume of the microphone: \(to.flat.cut(40))" }
        if !words.isEmpty, words.isSubset(of: said) { return nil }
        if act == "mic" { return Self.micWord.has(Words.joined(spoken)) ? nil : "Use another microphone: \(to.flat.cut(60))" }
        return Self.near.has(Words.joined(spoken)) ? nil : "Play the sound on \(to.flat.cut(60))"
    }
    func told(_ step: Step) -> String {
        switch step.string("act") ?? "play" {
        case "mic": "Chose the microphone"
        case "level": step.string("to") == nil ? "Looked at the microphone's volume" : "Changed the microphone's volume"
        case "list": "Looked at the sound devices"
        case "mics": "Looked at the microphones"
        default: "Chose where the sound plays"
        }
    }

    // MARK: doing it

    func serve(_ step: Step, _ m: Moment) throws -> String {
        let rig = try self.rig ?? Self.real(m), to = (step.string("to") ?? "").flat
        switch step.string("act") ?? (to.isEmpty ? "list" : "play") {
        case "list": return try Self.around(rig, mic: false, tongue: m.tongue)
        case "mics": return try Self.around(rig, mic: true, tongue: m.tongue)
        case "play": return to.isEmpty ? try Self.around(rig, mic: false, tongue: m.tongue) : try Self.change(to, false, step.string("heard") != nil, rig, m)
        case "mic": return to.isEmpty ? try Self.around(rig, mic: true, tongue: m.tongue) : try Self.change(to, true, step.string("heard") != nil, rig, m)
        case "level": return try Self.level(to, rig, m)
        case let other: throw Trouble("there is no \(other.cut(30).json) for sound")
        }
    }
    private static func real(_ m: Moment) throws -> SoundRig {
        guard !m.practice else { throw Trouble("sound devices are not available here") }
        #if canImport(AppKit)
        return SpeakersMac.rig
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }

    static func around(_ rig: SoundRig, mic: Bool, tongue: Tongue = .en) throws -> String {
        let all = try rig.list(mic), rest = all.filter { !$0.isOn }.map(\.name), de = tongue == .de
        if de {
            guard !all.isEmpty else { return mic ? "Dieser Mac hat gerade kein Mikrofon." : "Dieser Mac hat gerade kein Audiogerät." }
            let now = all.first { $0.isOn }.map { mic ? "Das aktive Mikrofon ist \($0.name)." : "Der Ton läuft über \($0.name)." } ?? (mic ? "Es ist kein Mikrofon gewählt." : "Es ist kein Ausgabegerät gewählt.")
            return now + (rest.isEmpty ? " Es gibt kein weiteres Gerät." : " Verfügbar sind auch \(listed(rest).replacingOccurrences(of: " and ", with: " und ")).")
        }
        guard !all.isEmpty else { return mic ? "This Mac has no microphone right now." : "This Mac has nothing to play sound on right now." }
        let now = all.first { $0.isOn }.map { mic ? "The microphone in use is \($0.name)." : "Sound plays on \($0.name)." } ?? (mic ? "No microphone is chosen." : "Nothing is chosen for the sound.")
        return now + (rest.isEmpty ? " There is no other one." : " You can also use \(listed(rest)).")
    }

    /// Waits until it is so: Bluetooth takes a moment.
    private static func until(_ m: Moment, _ seconds: Double, _ so: () throws -> Bool) throws -> Bool {
        let end = Date().addingTimeInterval(seconds)
        while true {
            if try so() { return true }
            if Date() > end { return false }
            try m.check()
            Thread.sleep(forTimeInterval: 0.05)
        }
    }

    static func change(_ want: String, _ mic: Bool, _ heard: Bool, _ rig: SoundRig, _ m: Moment) throws -> String {
        let all = try rig.list(mic), d = try choose(want, all, mic: mic, heard: heard), was = all.first { $0.isOn }, de = m.tongue == .de
        if d.isOn {
            if de { return mic ? "\(d.name) ist bereits als Mikrofon aktiv." : "Der Ton läuft bereits über \(d.name)." }
            return mic ? "\(d.name) is the microphone in use already." : "Sound plays on \(d.name) already."
        }
        try m.check()
        // Before it is done, so that a stop in the middle can be taken back too.
        if let was { m.keep { try back(was, from: d, mic, rig) } }
        try rig.use(d.uid, mic)
        guard try until(m, 3, { try rig.list(mic).contains { $0.uid == d.uid && $0.isOn } }) else { throw Trouble("macOS did not switch to \(d.name)") }
        if de { return mic ? "Das Mikrofon ist jetzt \(d.name)." : "Der Ton läuft jetzt über \(d.name)." }
        return mic ? "The microphone is now \(d.name)." : "Sound now plays on \(d.name)."
    }
    private static func back(_ was: SoundDevice, from d: SoundDevice, _ mic: Bool, _ rig: SoundRig) throws {
        let all = try rig.list(mic), now = all.first { $0.isOn }
        if now?.uid == was.uid { return }
        // Somebody has chosen another one since, and that stays. If ours is gone, macOS has chosen, not the user.
        if now?.uid != d.uid, all.contains(where: { $0.uid == d.uid }) { throw Trouble("\(mic ? "the microphone" : "where the sound plays") was changed again since, so I left it") }
        guard all.contains(where: { $0.uid == was.uid }) else { throw Trouble("\(was.name) is not connected any more") }
        try rig.use(was.uid, mic)
        let end = Date().addingTimeInterval(3)
        while try !rig.list(mic).contains(where: { $0.uid == was.uid && $0.isOn }) {
            guard Date() < end else { throw Trouble("macOS did not switch back to \(was.name)") }
            Thread.sleep(forTimeInterval: 0.05)
        }
    }

    static func level(_ to: String, _ rig: SoundRig, _ m: Moment) throws -> String {
        let de = m.tongue == .de
        guard let d = try rig.list(true).first(where: { $0.isOn }) else { throw Trouble("this Mac has no microphone right now") }
        let stuck = "\(d.name) does not let me change its volume. It sets it by itself, or has a knob of its own"
        guard let was = rig.level(d.uid) else {
            if to.isEmpty { return de ? "\(d.name) meldet seine Lautstärke nicht." : "\(d.name) does not say how loud it is set." }
            throw Trouble(stuck)
        }
        if to.isEmpty { return de ? "\(d.name) steht auf \(was) Prozent." : "\(d.name) is at \(was) percent." }
        let goal: Int
        switch to.lowercased() {
        case "louder", "up": goal = min(100, was + 10)
        case "quieter", "down": goal = max(0, was - 10)
        default:
            guard let n = Reflexes.number(Words.joined(to).replacingOccurrences(of: " percent", with: "")) else { throw Trouble("the microphone's volume goes from 0 to 100") }
            goal = n
        }
        if goal == was { return de ? "\(d.name) steht bereits auf \(was) Prozent." : "\(d.name) is at \(was) percent already." }
        try m.check()
        guard rig.setLevel(d.uid, goal) else { throw Trouble(stuck) }
        // Some only know a few steps, so what it says now is what is told.
        _ = try until(m, 0.6) { abs((rig.level(d.uid) ?? was) - goal) <= 1 }
        guard let now = rig.level(d.uid), now != was else { throw Trouble(stuck) }
        m.keep {
            guard let n = rig.level(d.uid) else { throw Trouble("\(d.name) is not connected any more") }
            guard abs(n - now) <= 1 else { throw Trouble("the microphone's volume was changed again since, so I left it") }
            guard rig.setLevel(d.uid, was) else { throw Trouble("\(d.name) did not take its volume back") }
        }
        if de { return "\(d.name) steht jetzt auf \(now) Prozent." + (now == 0 ? " Es hört jetzt nichts, und ich auch nicht." : "") }
        return "\(d.name) is now at \(now) percent." + (now == 0 ? " It hears nothing now, and neither do I." : "")
    }
}

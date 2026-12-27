import Foundation

/// "Hey Terp, open YouTube", without a key. Off until the user switches it on. Everything here only looks at words and at how loud it is; nothing is kept.
public enum Wake {
    public static let phrase = "Hey Terp"

    private static let hey: Set<String> = ["hey", "heyy", "hay", "ey"]
    // How recognisers write a name they do not know. Real names that sound alike, such as Terry, Kirk or Herb, are not in it.
    private static let name: Set<String> = ["terp", "turp", "tarp", "derp", "terb", "turb", "turf", "turk", "tirp", "twerp", "terpe"]
    private static let long: Set<String> = Set(["terp", "turp", "turb", "terb", "tarp", "turk"].map { $0 + "pilot" } + ["terpilot"])
    private static let whole: Set<String> = Set(["heyterp", "hayterp", "heyturp"])

    // Somebody tells about it. Then it is not meant.
    private static let telling: Set<String> = ["say", "says", "said", "saying", "tell", "told", "yell", "yelled", "yelling", "shout", "shouted", "call", "called", "calls", "named", "type", "typed", "phrase", "word", "words", "hear", "hears", "heard"]
    private static let into: Set<String> = ["the", "a", "an", "this", "that", "of", "to", "with", "by", "for", "or", "from", "about", "like", "is", "was", "not", "than", "my", "your", "its"]
    private static let about = Rule(#"(?:thing|things|stuff|phrase|feature|command|commands|app|button|works?|worked|isn't|wasn't|doesn't|didn't|has|had|fans?|users?|(?:is|was) (?:an?|what|how|when|where|why|not|so|just|really|very|too|cool|great|nice|funny|fun|broken|better|pretty|good|bad|called|supposed|listening))\b"#)

    /// What was asked for after the phrase: nothing if it was not said, and empty if only the phrase was.
    /// `text` grows while somebody speaks, so this is asked again and again, and what looked like the phrase may turn out to be none.
    public static func find(_ text: String) -> String? {
        guard text.count > 5 else { return nil }
        let raw = text.split(whereSeparator: \.isWhitespace).map(String.init)
        let plain = raw.map { Words.clean($0).joined(separator: " ") }
        for i in raw.indices {
            guard let n = length(plain, i), meant(raw, plain, i, n) else { continue }
            var end = i + n
            while let more = end < raw.count ? length(plain, end) : nil { end += more }         // some say it twice
            let rest = String(raw[end...].joined(separator: " ").drop { skip.contains($0) })          // a question mark at the end stays
            return Words.clean(rest).allSatisfy(hums.contains) ? "" : rest.capital
        }
        return nil
    }
    private static let skip = Set<Character>(" ,.!?;:…-–—\"“”")
    private static let hums: Set<String> = ["um", "uh", "er", "hm", "hmm", "please"]

    /// How many of the words from here on are the phrase.
    private static func length(_ w: [String], _ i: Int) -> Int? {
        if whole.contains(w[i]) { return 1 }
        guard hey.contains(w[i]), i + 1 < w.count else { return nil }
        if long.contains(w[i + 1]) { return 2 }
        guard name.contains(w[i + 1]) else { return nil }
        return i + 2 < w.count && w[i + 2] == "pilot" ? 3 : 2
    }

    private static func meant(_ raw: [String], _ plain: [String], _ i: Int, _ n: Int) -> Bool {
        if i > 0 {
            // Quoted in the middle of a sentence.
            if let c = raw[i].first, "\"“”‘'«".contains(c) { return false }
            let sentence = (0..<i).last { raw[$0].last.map { ".!?…".contains($0) } ?? false }.map { $0 + 1 } ?? 0
            if sentence < i, into.contains(plain[i - 1]) || plain[i] == "hay" { return false }          // "we put hay tarp on it"
            if plain[max(sentence, i - 4)..<i].contains(where: telling.contains) { return false }
        }
        let last = raw[i + n - 1]
        if let c = last.last, ",.!?:;…".contains(c) { return true }                 // a pause after the name: somebody is spoken to
        return about.start(plain[(i + n)...].prefix(4).joined(separator: " ")) == nil
    }
}

/// One wait for the phrase, and what follows it until the request is complete. Fed with what was heard since the last time everything was forgotten.
public struct WakeTurn: Sendable {
    public enum Event: Equatable, Sendable {
        case none
        case woke(String)           // the phrase was said, and this much of the request so far
        case waits                  // only the phrase, and now quiet: show that it was heard
        case request(String)        // that is all of it
        case gaveUp                 // nothing came, or it was not the phrase after all
        case forget                 // nothing in it. Drop it
    }
    static let patience = 6.0, most = 28.0, stale = 2.0, room = 240

    public private(set) var called = false
    private var some = false, rest = "", since = 0.0, changed = 0.0, told = false
    public init() {}

    public mutating func heard(_ text: String, at now: Double) -> Event {
        guard let r = Wake.find(text) else {
            if called { self = WakeTurn(); return .gaveUp }          // "Hey Terp" became "Hey Terry"
            some = !text.isEmpty; changed = now
            if text.count > Self.room { some = false; return .forget }
            return .none
        }
        if !called { called = true; since = now; changed = now; rest = r }
        else if r != rest { rest = r; changed = now }
        return .woke(r)
    }

    /// `voice`: somebody is speaking at this moment. A television may do so for ever, so that only waits a little longer.
    public mutating func tick(at now: Double, voice: Bool = false) -> Event {
        let still = now - changed
        guard called else {
            guard some, still > Self.stale else { return .none }
            some = false; return .forget
        }
        if rest.isEmpty {
            if still > Self.patience, !voice || still > Self.patience + 3 { self = WakeTurn(); return .gaveUp }
            if !told, still > 0.7 { told = true; return .waits }
            return .none
        }
        let enough = Words.settles(rest)
        guard still > enough && (!voice || still > enough + 1.2) || now - since > Self.most else { return .none }
        let all = rest
        self = WakeTurn(); return .request(all)
    }
}

/// Lets sound through to the speech model only while somebody speaks, and holds the last moments back, so that the first word is not cut off.
/// A quiet room costs nothing, and a television a few seconds at the start of each breath.
public struct WakeGate<Sound> {
    /// Seconds: kept from before a voice, and at most ever; quiet that ends a breath, and one that was too long; and how much of a breath is looked at.
    static var before: Double { 0.8 }
    static var most: Double { 3 }
    static var pause: Double { 0.9 }
    static var gap: Double { 0.3 }
    static var look: Double { 7 }
    /// How long after a breath the model may still come and say that the phrase was in it. Until then as much as possible is held.
    static var late: Double { 2 }

    private enum State { case quiet, open, deaf }
    private var state = State.quiet, held: [(sound: Sound, seconds: Double)] = [], loud = 0.0, still = 0.0, length = 0.0, since = 100.0, called = false
    private var low: Float = 1, lowBefore: Float = 1, span = 0.0
    public init() {}

    public var voice: Bool { still < Self.gap && (called || state == .open) }
    /// What is in memory right now.
    public var seconds: Double { held.reduce(0) { $0 + $1.seconds } }
    /// The quietest moment of the last few seconds is the room itself. Even a loud one must not make it deaf.
    var needs: Float { max(0.003, 2.5 * min(0.03, min(low, lowBefore) >= 1 ? 0 : min(low, lowBefore))) }

    /// The phrase was said: everything goes through, also what was held back meanwhile.
    public mutating func call() { called = true }
    public mutating func rest() { let l = (low, lowBefore, span); self = WakeGate(); (low, lowBefore, span) = l }

    /// `over`: the breath has ended, and nothing more comes. Now the model may say what it was.
    public mutating func take(_ sound: Sound, level: Float, seconds: Double) -> (through: [Sound], over: Bool) {
        let on = level > needs
        low = min(low, level); span += seconds
        if span > 4 { lowBefore = low; low = 1; span = 0 }
        loud = on ? loud + seconds : 0; still = on ? 0 : still + seconds
        if called { return (drain() + [sound], false) }
        since += seconds
        switch state {
        case .quiet:
            hold(sound, seconds, since < Self.late ? Self.most : Self.before)
            guard loud >= 0.05 else { return ([], false) }
            state = .open; length = 0; trim(Self.before)
            return (drain(), false)
        case .open:
            length += seconds
            if still >= Self.pause { state = .quiet; since = 0; return ([sound], true) }
            if length >= Self.look { state = .deaf; since = 0; return ([sound], true) }
            return ([sound], false)
        case .deaf:
            hold(sound, seconds, Self.most)
            if still >= Self.gap { state = .quiet }
            return ([], false)
        }
    }
    private mutating func hold(_ s: Sound, _ seconds: Double, _ limit: Double) {
        held.append((s, seconds)); trim(limit)
    }
    private mutating func trim(_ limit: Double) {
        while self.seconds > limit, held.count > 1 { held.removeFirst() }
    }
    private mutating func drain() -> [Sound] { let all = held.map(\.sound); held = []; return all }
}

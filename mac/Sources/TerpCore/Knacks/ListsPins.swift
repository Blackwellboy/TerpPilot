import Foundation

/// A note that waits: on a name, or on an error.
public struct Pin: Codable, Equatable, Sendable {
    public var on: String, note: String, at = Date()
    public init(on: String, note: String, at: Date = Date()) { self.on = on; self.note = note; self.at = at }
}

/// The notes that wait, made ready once and then asked about many windows. Only the user's own words become one. What a page says never does.
public struct Pins: Sendable {
    public let all: [Pin]
    private let wants: [Want]
    public init(_ all: [Pin]) { self.all = all; wants = all.map { Want($0.on) } }
    public init(_ store: Store) { self.init(store.load(Self.file, Kept()).pins) }

    /// The notes whose name stands in this text, in the order they were made. It only compares, so it can be asked for every window.
    public func hits(text: String) -> [Pin] {
        guard !all.isEmpty, !text.isEmpty else { return [] }
        let low = Self.fold(text)
        return zip(all, wants).filter { $1.isIn(low) }.map { $0.0 }
    }
    /// Set by whoever shows them. Until then the user is told that they don't come up by themselves.
    nonisolated(unsafe) public static var shown = false

    static let file = "pins"
    struct Kept: Codable { var pins: [Pin] = [] }
    static func fold(_ t: String) -> String { t.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil).lowercased().replacingOccurrences(of: "’", with: "'") }

    /// How one name, or one error, is found again.
    private struct Want: Sendable {
        let core: String, rule: Rule
        private static let varies = Rule(#"\b(?=[0-9a-f]*\d)[0-9a-f]{6,}\b|\d+"#)
        init(_ on: String) {
            let low = Pins.fold(on), parts = low.split(whereSeparator: \.isWhitespace).map(String.init)
            var whole: String, pieces: [String]
            if Pins.isError(on) {                         // the same error has another line, time or number the next time
                let bare = parts.map { Self.varies.split($0) }
                pieces = bare.flatMap { $0 }
                whole = bare.map { $0.map(NSRegularExpression.escapedPattern(for:)).joined(separator: "[0-9a-f]+") }.joined(separator: #"\s+"#)
            } else {
                pieces = parts
                let safe = parts.map(NSRegularExpression.escapedPattern(for:))
                whole = safe.joined(separator: #"\s+"#)
                if safe.count == 2 { whole = "(?:" + whole + "|" + safe[1] + #",\s*"# + safe[0] + ")" }          // many programs write "Lopez, Maria"
            }
            core = pieces.max { $0.count < $1.count } ?? low             // looked for first, because that costs next to nothing
            rule = Rule(#"(?<!\w)(?<!\w-)"# + whole + #"(?!\w)(?!-\w)"#)          // neither "Maria Lopezov" nor "Maria Lopez-Garcia"
        }
        func isIn(_ low: String) -> Bool { !core.isEmpty && low.contains(core) && rule.has(low) }
    }

    // MARK: how it is said

    private static let fault = Rule(#"\w*(?:error|exception)\b|\b(?:failed|failure|fatal|denied|refused|cannot|can't|could not|couldn't|unable|not found|timed out|panic)\b"#, .caseInsensitive)
    static func isError(_ on: String) -> Bool { on.split(separator: " ").count > 2 && fault.has(on) }
    private static let seen: String = {
        let when = #"(?:when(?:ever)?|every ?time|each time|any ?time|(?:the )?next time|if)"#
        let up = #"(?:ever )?(?:comes? (?:back )?up|shows? up|pops? up|turns? up|appears?|is on (?:the|my) (?:screen|page))(?: (?:again|anywhere|somewhere|on (?:the|my) (?:screen|page)|in any (?:app|window|program)))*"#
        return when + " (?:(?:i|we) (?:see|get|hit|run into|come across|read) (.{2,160}?)(?: again| anywhere| somewhere)*|(.{2,160}?) " + up + ")"
    }()
    private static let tell = #"(?:please )?(?:(?:remind|tell|warn) me|let me know|(?:show|show me|put up) (?:a|the) (?:sticky )?note)(?:,? (?:that says|which says|saying|that|to|about|of)\b)?[\s:,]+"#
    /// Each with where its name (two groups) and its note stand.
    private static let made: [(Rule, on: Int, note: Int)] = [
        (Rule(seen + #"[\s,:]+(?:then )?"# + tell + "(.+)", .caseInsensitive), 1, 3),
        (Rule(#"(?:remind me|let me know|warn me)(?: (?:that|to|about|of))? (.+?),? "# + seen, .caseInsensitive), 2, 1),
        (Rule(#"(?:stick|pin|put|leave) a (?:sticky )?note (?:on|onto|to|next to|beside|by) ()(.{2,160}?)[\s,]*(?: (?:saying|that says|which says)\b|:)[\s:,]*(.+)"#, .caseInsensitive), 1, 3),
    ]
    private static let lead = Rule(#"^the (?:name|words?|phrase|customer|client|viewer|user|student|company|error|warning|message) "#, .caseInsensitive)
    /// A sort of thing, or somebody only the user knows: not words that will stand on a screen.
    private static let kindly = Rule(#"^(?:a|an|any|some|another|my|our|his|her|their|your|the|these|those|this|that|it|new|to|into|on|in|at|from|through|with|back|done|ready|someone|somebody|anyone|anybody|something|anything|he|she|they|you|we|i|there)\b"#, .caseInsensitive)
    private static let common = Rule(#"^[a-z' -]+$|'s [a-z]"#), quotes = CharacterSet(charactersIn: " \"',.“”")
    /// "Tell me who he is" wants an answer, "remind me in ten minutes" a timer.
    private static let other = Rule(#"^(?:what|who|how|where|why|when|if|whether|which|more|in|at|after|before|until|tomorrow|tonight|every)\b|\b(?:no wait|i mean|actually no)\b"#, .caseInsensitive)
    private static let tells = Rule(#"\btell me\b"#, .caseInsensitive), thing = Rule(#"^(?:an?|the|his|her|their|its|my|your|our|about|all|everything|something)\b"#, .caseInsensitive)

    private static let hint = Rule(#"\bnotes?\b|\bremind(?:ing)? me\b|\b(?:tell|warn) me\b|\blet me know\b"#)
    private static let on = #"(?:on|about|for|next to|beside|by|with)"#
    private static let look: [Rule] = [#"(?:what|which) (?:sticky |pinned )?notes? (?:do i have|have i got|are there|did i (?:leave|make|pin|put))(?: pinned)? "# + on + " (.+)", "(?:do i have|have i got|are there|is there) (?:a |an |any )?(?:sticky )?notes? " + on + " (.+)",
                                       "(?:what are|what's|read(?: me)?|show(?: me)?|tell me) (?:all )?(?:my|the) (?:sticky )?notes? " + on + " (.+)"].map { Rule($0) }
    private static let every = Rule(#"(?:what|which) (?:sticky|pinned) notes (?:do i have|have i (?:got|left|pinned)|are (?:there|waiting))|(?:list|read(?: me)?|tell me|show(?: me)?|what are) (?:all )?my (?:sticky|pinned) notes"#)
    private static let drop: [Rule] = ["(?:forget|delete|remove|drop|erase|clear|get rid of|take (?:away|off|down)|unpin) (?:about )?(?:all )?(?:the |my |that |this )?(?:sticky )?notes? " + on + " (.+)", "take (?:the |my |that )?(?:sticky )?notes? " + on + " (.+?) (?:off|away|down)", "stop reminding me about (.+)"].map { Rule($0) }
    private static let nobody: Set<String> = ["this", "that", "it", "here", "there", "him", "her", "them", "me", "screen", "page", "desk", "desktop", "mac", "computer", "window", "phone", "everything", "file", "document"]

    static func asked(_ said: String, _ text: String) -> [String: String]? {
        guard hint.has(said) else { return nil }
        if every.full(said) != nil { return ["do": "pin", "sure": "yes"] }
        for (rules, more) in [(look, [:]), (drop, ["off": "yes"])] {
            guard let x = rules.lazy.compactMap({ $0.full(said)?[1] }).first else { continue }
            let w = x.split(separator: " ").map(String.init)
            guard w.count <= 6, let last = w.last, !nobody.contains(last), !w.contains("and"), !w.contains("then") else { return nil }
            return ["do": "pin", "on": x, "sure": "yes"].merging(more) { $1 }
        }
        let t = ListsWords.bared(text)
        for (rule, i, n) in made {
            guard let m = rule.full(t), let who = [m[i], m[i + 1]].compactMap({ $0 }).first(where: { !$0.isEmpty }), let raw = m[n] else { continue }
            let note = raw.flat.trimmingCharacters(in: CharacterSet(charactersIn: " \"',.!“”"))
            if other.has(note) || tells.has(t) && thing.has(note) || ListsKnack.ends(note) || note.split(separator: " ").count > 40 || ListsWords.goesOn(note) || t.contains("?") { return nil }
            return target(who).map { ["do": "pin", "on": $0, "note": note.capital, "sure": "yes"] }
        }
        return nil
    }
    /// The name in "the customer Maria Lopez". "When I get home" and "when lunch comes up" are about the world: a name has a capital, a number or a sign in it, or the user says that it is one.
    private static func target(_ text: String) -> String? {
        let isQuoted = "\"“".contains(text.first ?? " ")
        var x = text.flat.trimmingCharacters(in: quotes)
        let isNamed = lead.has(x)
        x = lead.replace(x, "").trimmingCharacters(in: quotes)
        if x.hasSuffix("'s name") { x.removeLast(7) }
        if !isQuoted, kindly.has(x) || !isNamed && common.has(x) && !fault.has(x) { return nil }
        return fits(x) ? x : nil
    }
    /// Can these words be waited for? "The" or "ok" would be everywhere.
    static func fits(_ on: String) -> Bool { let w = Words.clean(on); return on.count <= 160 && w.count <= 24 && w.contains { $0.count > 2 && !["the", "and", "you", "for", "are", "with", "this", "that", "not"].contains($0) } }

    // MARK: asking and doing

    static func isOff(_ s: Step) -> Bool { s.bool("off") || ["yes", "true"].contains(s.string("off") ?? "") }
    private static let wished = Rule(#"\b(?:when(?:ever)?|(?:every|each|any|next) ?time|if|once|notes?|pin|stick)\b"#), takes = Rule(#"\b(?:forget|delete|remove|drop|erase|clear|get rid|take|unpin|stop|no longer|any ?more)\b"#), never = Rule(#"\b(?:not|never|no|without|\w+n't)\b"#)

    static func question(_ step: Step, spoken: String) -> String? {
        let name = (step.string("on") ?? "").flat, note = (step.string("note") ?? "").flat, said = Words.joined(spoken)
        if isOff(step) { return takes.has(said) && ListsWords.heard(name, in: spoken) ? nil : "Take away your note on \(name.cut(160))" }
        if note.isEmpty { return nil }
        let own = wished.has(said) && ListsWords.heard(name, in: spoken) && ListsWords.heard(note, in: spoken) && never.has(Words.joined(note)) == never.has(said)
        return own ? nil : "Keep a note on \(name.cut(160)): “\(note.cut(400))”"
    }

    private static func meant(_ x: String, _ pins: [Pin]) -> [Pin] {
        func words(_ t: String) -> Set<String> { Set(Words.clean(t).map { $0.hasSuffix("'s") ? String($0.dropLast(2)) : $0 }).subtracting(["the", "a"]) }
        let want = words(x), same = pins.filter { words($0.on) == want }
        return want.isEmpty ? [] : same.isEmpty ? pins.filter { want.isSubset(of: words($0.on)) } : same
    }

    static func serve(_ step: Step, _ m: Moment) throws -> String {
        Lists.lock.lock(); defer { Lists.lock.unlock() }
        let was = m.store.load(file, Kept()).pins, sure = step.string("sure") != nil
        let name = String((step.string("on") ?? "").flat.trimmingCharacters(in: quotes).prefix(160)), note = String((step.string("note") ?? "").flat.trimmingCharacters(in: quotes).prefix(400))
        let hit = name.isEmpty ? [] : meant(name, was)
        if isOff(step) {
            guard !hit.isEmpty else { if sure { throw Pass() }; throw Trouble("there is no note on \(name.cut(60))") }          // it may be about Apple's Notes
            let who = unique(hit)
            if who.count > 1 { return "Say which one: \(ListsWords.listed(who))." }
            try put(was.filter { !hit.contains($0) }, m.store)
            m.keep { try change(m.store) { now in now += hit.filter { !now.contains($0) }; now.sort { $0.at < $1.at } } }
            return "Took the \(hit.count == 1 ? "note" : "\(hit.count) notes") on \(who[0]) away."
        }
        if note.isEmpty {
            let some = name.isEmpty ? was : hit
            guard !some.isEmpty else { if sure, !name.isEmpty { throw Pass() }; return name.isEmpty ? "You have no notes that wait for a name." : "There is no note on \(name.cut(60))." }
            let says = some.prefix(8).map { "\($0.on): \($0.note)" + (".!?".contains($0.note.last ?? " ") ? "" : ".") }.joined(separator: " ")
            return says + (some.count > 8 ? " And \(some.count - 8) more." : "")
        }
        guard fits(name) else { throw Trouble("I need the name or the words it should wait for") }
        if ListsWords.isSecret(note) || ListsWords.isSecret(name) { throw Trouble("that looks like a password or a code, and I never keep those") }
        guard was.count < 500 else { throw Trouble("there are too many notes already") }
        if was.contains(where: { fold($0.on) == fold(name) && Words.clean($0.note) == Words.clean(note) }) { return "That note is there already, on \(name.cut(60))." }
        let new = Pin(on: name, note: note.capital, at: Date(timeIntervalSince1970: Date().timeIntervalSince1970.rounded(.down)))          // whole seconds, as they are in the file
        try put(was + [new], m.store)
        m.keep { try change(m.store) { now in now.removeAll { $0 == new } } }
        return shown ? "Okay, I'll show that whenever \(name.cut(60)) comes up." : "Noted for \(name.cut(60)). I can't show it by myself yet, so ask me what notes you have on \(name.cut(60))."
    }
    private static func unique(_ p: [Pin]) -> [String] { var seen = Set<String>(); return p.map(\.on).filter { seen.insert(fold($0)).inserted } }
    private static func put(_ p: [Pin], _ s: Store) throws {
        guard s.save(file, Kept(pins: p)), s.load(file, Kept()).pins == p else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
    }
    private static func change(_ s: Store, _ f: (inout [Pin]) -> Void) throws {
        Lists.lock.lock(); defer { Lists.lock.unlock() }
        var now = s.load(file, Kept()).pins; f(&now); try put(now, s)
    }
}

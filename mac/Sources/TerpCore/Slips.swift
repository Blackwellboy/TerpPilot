import Foundation

/// "No wait, make that four": what is said to change the request before, and not to begin another one.
///
/// Decided here, without a model. A correction is only taken as one when it is plain what it is about: a missed one waits its turn
/// like any other request, but a wrong one stops a job. Where the place to change is not plain, both go to the brain together.
public enum Slips {
    /// The request as it is meant now. `exact`: the words fit into the old request, so nothing has to be worked out.
    public struct Merged: Equatable, Sendable { public var goal: String, exact: Bool }

    /// What a job that corrects another one has to know about that one.
    public struct Fix: Equatable, Sendable {
        public var note: String
        /// Something is there already that has to be changed. A short command would do it a second time, so this is for the brain.
        public var thinks: Bool
        /// What the user said yes to before the correction.
        public var granted: [String]
        /// What had run by then, also in the requests before that one if it was a correction itself.
        public var steps: [String] = []
        /// A completed count can be corrected without replaying what came before it.
        var countedAfter: [String]? = nil
        /// Two requests that count as one: "undo that" takes back both.
        public var isOne: Bool { !note.isEmpty }
        /// The old one had not begun yet, but only a brain can make one request of the two.
        public static let unclear = Fix(note: "", thinks: true, granted: [])
    }

    // MARK: how a correction begins

    private static let hums = Rule(#"^\W*(?:(?:oh|uh+|um+|hey|ah|okay|ok|well|yeah|terp ?pilot|terp|please|man|bro)\b\W*)+"#, .caseInsensitive)
    private static let cue = Rule(#"^\W*(no|nope|nah|wait|hold on|hang on|oops|whoops|actually|sorry|my bad|correction|or rather|scratch that|i mean|i meant)\b(?!['’])([\s,.:;!…—–-]*)"#, .caseInsensitive)
    private static let carrier = Rule(#"^\W*(?:(?:can|could) you )?(?:please )?(?:just )?(?:(make|change) (?:it|that|this|them)(?: to| into)?|set (?:it|that) to|it's|it is|that's|(?:it|that) should(?: have)? be(?:en)?|it was|i said|i want(?:ed)?|i need(?:ed)?|i asked for|rather|only|just|use|try)\b[,:]?\s+"#, .caseInsensitive)
    private static let polite = Rule(#"^\W*(?:(?:please|just|can you|could you|let's|so|and)\b[\s,]*)+"#, .caseInsensitive)
    private static let after = Rule(#"(?:[\s,]+(?:instead|please|thanks|thank you|rather|actually|sorry|terp ?pilot|terp))+\W*$|[\s.,!?]+$"#, .caseInsensitive)
    private static let instead = Rule(#"^\W*instead\b[\s,]*|[\s,]+instead(?=\W*(?:please\W*)?$)"#, .caseInsensitive)
    private static let firmly: Set<String> = ["no", "nope", "nah", "oops", "whoops", "correction", "or rather", "scratch that", "i meant"]

    private struct Said { var rest = "", raw = "", cues = 0, firm = false, broken = false, meant = false, made = false }
    /// The words without how they begin, and how sure that made it.
    private static func opened(_ text: String) -> Said {
        var s = Said(), t = text, last = ""
        while true {
            t = hums.replace(t, "")
            guard let m = cue.start(t) else { break }
            last = (m[1] ?? "").lowercased(); s.cues += 1
            s.firm = s.firm || firmly.contains(last); s.meant = s.meant || last == "i meant"
            s.broken = s.broken || s.cues > 1 || last == "i meant" || !(m[2] ?? "").trimmingCharacters(in: .whitespaces).isEmpty
            t = String(t[m.range.upperBound...])
        }
        if s.cues > 1, last != "i mean" { s.firm = true }
        s.raw = t
        if let m = carrier.start(t) { s.made = m[1] != nil; t = String(t[m.range.upperBound...]) }
        s.rest = t
        return s
    }

    private static let hanging = Rule(#"\b(?:make (?:it|that)|make|i meant?|change (?:it|that)(?: to)?|no,? wait|no,? actually|wait,? no|or rather)\W*$"#, .caseInsensitive)
    /// "No wait, make that": the rest is still to come.
    public static func hangs(_ text: String) -> Bool { text.count < 60 && hanging.has(text) && Words.clean(opened(text).rest).allSatisfy { ["make", "it", "that", "change", "to"].contains($0) } }
    /// Nothing but the first word of a correction: "no wait", "actually".
    public static func isOnlyCue(_ text: String) -> Bool { let s = opened(text); return s.cues > 0 && Words.clean(s.rest).isEmpty }

    // MARK: what can take the place of what

    private enum Kind { case when, clock, span, colour, place, side, size, amount, name }
    private static let small = "two|three|four|five|six|seven|eight|nine"
    private static let count = #"(?:\d+(?:[.,]\d+)*|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|\#(small)))?|zero|\#(small)|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|(?:an?|one) hundred|(?:half )?a dozen|(?<!\bthe )(?<!\bthis )(?<!\bthat )(?<!\bwhich )(?<!\bother )(?<!\bred )(?<!\bblue )one(?= [a-z]))"#
    private static let months = "(?:january|february|april|june|july|august|september|october|november|december|(?-i:May|March))"
    private static let kinds: [(Kind, Rule)] = shapes.map { ($0.0, Rule($0.1, .caseInsensitive)) }
    private static let shapes: [(Kind, String)] = [
        (.when, #"\b(?:the day after tomorrow|(?:(?:next|this|coming) )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|today|tomorrow|tonight|yesterday|\#(months) \d{1,2}(?:st|nd|rd|th)?|(?:the )?\d{1,2}(?:st|nd|rd|th) of \#(months)|\#(months))\b(?!['’-])"#),
        (.clock, #"\b(?:noon|midnight|(?:half past|quarter (?:past|to)) \#(count)|\d{1,2}:\d\d(?: ?[ap]\.?m\b\.?)?|\#(count)(?: ?[ap]\.?m\b\.?| o['’]clock))"#),
        (.span, #"\b(?:half an|an?|\#(count))(?: and a half)? (?:seconds?|secs?|minutes?|mins?|hours?|days?|weeks?|months?|years?)\b(?: and a half)?"#),
        (.colour, #"\b(?:red|blue|green|yellow|orange|purple|violet|pink|black|white|gr[ae]y|brown|golden|gold|silver|turquoise)\b"#),
        (.place, #"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|next|previous|1st|2nd|3rd|[4-9]th|10th)\b"#),
        (.side, #"\b(?:left|right|top|bottom|upper|lower|middle)\b"#),
        (.size, #"\b(?:extra large|small|medium|large|big|tall|short)\b"#),
        (.amount, #"(?<![\p{L}\p{N}.,:/$€£-])[$€£]?\#(count)(?: ?(?:%|percent\b|hundred\b|thousand\b|million\b))*(?![\p{L}\p{N}:/-]|[.,]\d)"#),
    ]
    private static let called = Rule(#"\p{Lu}[\p{L}\p{N}&-]*(?:['’](?!s\b)\p{L}+)?(?: \p{Lu}[\p{L}\p{N}&-]*(?:['’](?!s\b)\p{L}+)?)*"#)
    private static let noName: Set<String> = ["i", "i'm", "i'll", "i've", "i'd", "the", "a", "an", "my", "it", "he", "she", "we", "they", "you", "this", "that", "yes", "no", "ok", "okay", "please", "and", "but", "terp", "terppilot"]

    private struct Token { let kind: Kind, range: Range<String.Index> }
    private static func tokens(_ t: String) -> [Token] {
        var out: [Token] = []
        for (k, r) in kinds { for m in r.all(t) where !out.contains(where: { $0.range.overlaps(m.range) }) { out.append(Token(kind: k, range: m.range)) } }
        for m in called.all(t) {
            var from = m.range.lowerBound
            let first = t[m.range].split(separator: " ")[0], before = t[..<from].last { !$0.isWhitespace }
            // "Ask Tom": the first word of a sentence is written large, too.
            let begins = before.map { ".!?".contains($0) } ?? true
            if begins || noName.contains(first.lowercased().replacingOccurrences(of: "’", with: "'")) {
                guard first.endIndex < m.range.upperBound else { continue }
                from = t.index(after: first.endIndex)
            }
            var r = from..<m.range.upperBound
            if let k = out.first(where: { $0.range.overlaps(r) && $0.range.lowerBound > r.lowerBound }) { r = r.lowerBound..<t.index(before: k.range.lowerBound) }          // "Text Ada Friday"
            if !out.contains(where: { $0.range.overlaps(r) }) { out.append(Token(kind: .name, range: r)) }
        }
        return out.sorted { $0.range.lowerBound < $1.range.lowerBound }
    }

    private static let before = Rule(#"\b(to|for|with|from|in|on|at|by|until|till|before|after|about|under|into|using) (?:(?:the|my|a|an) )?$"#, .caseInsensitive)
    private static let link = Rule(#"^(?:and )?(?:(to|for|with|from|in|on|at|by|until|till|before|after|about|under|into|using) )?(?:(?:the|my|an?) (?!hundred|dozen|day after|second|minute|hour|day|week|month|year))?"#, .caseInsensitive)
    private static let hour = Rule(#"\d{1,2}(?::\d\d)?|"# + count, .caseInsensitive)
    private static let one = Rule(#"^ ones?\b"#, .caseInsensitive), word = Rule(#"^ ([\p{L}'’-]+)"#)

    /// Puts the beginning of `rest` into the place it belongs to. `near`: the last such place counts, because it was said in the same breath; otherwise there may be only one.
    /// Gives the new words up to that place, what stands behind it, and what is left of `rest`.
    private static func swap(_ rest: String, into head: String, near: Bool, names: Bool = true) -> (front: String, middle: String, left: String, kind: Kind, noun: Bool)? {
        guard let l = link.start(rest) else { return nil }
        let prep = l[1]?.lowercased(), body = String(rest[l.range.upperBound...])
        guard !body.isEmpty else { return nil }
        var found: (kind: Kind, end: String.Index)?
        if let t = tokens(body).first(where: { $0.range.lowerBound == body.startIndex }) { found = (t.kind, t.range.upperBound) }
        else if names, let m = called.start(body) {          // here it is the first word that counts
            let w = body[m.range].split(separator: " ")
            if !noName.contains(w[0].lowercased().replacingOccurrences(of: "’", with: "'")), w.count < 2 || !order.has(String(body[m.range])) { found = (.name, m.range.upperBound) }
        }
        guard let found, names || found.kind != .name else { return nil }
        let new = String(body[..<found.end]); var left = String(body[found.end...]), kind = found.kind
        if kind == .amount, prep == "at" { kind = .clock }

        let all = tokens(head)
        func prepared(_ t: Token) -> String? { before.find(String(head[..<t.range.lowerBound])).flatMap { $0[1]?.lowercased() } }
        var fits = all.filter { t in
            switch kind {
            case .amount: return [.amount, .clock, .span].contains(t.kind) && pieceOf(head, t.range) == false
            case .span: return t.kind == .span || t.kind == .amount && isOver(String(head[t.range.upperBound...]))          // "for ten, no, fifteen minutes"
            case .clock: return t.kind == .clock || t.kind == .amount && prepared(t) == "at"
            default: return t.kind == kind
            }
        }
        if let prep, fits.contains(where: { prepared($0) == prep }) { fits = fits.filter { prepared($0) == prep } }
        else if prep != nil, kind == .name { return nil }
        // "Open the link in Chrome", "no, Ada": that is no other browser.
        if prep == nil, kind == .name, !near { if fits.contains(where: { ["in", "on", "using", "from"].contains(prepared($0) ?? "") }) { return nil } }
        // "Six chairs": the one with the chairs.
        if fits.count > 1, let noun = word.start(left)?[1]?.lowercased() {
            let same = fits.filter { word.start(String(head[$0.range.upperBound...]))?[1]?.lowercased() == noun }
            if !same.isEmpty { fits = same }
        }
        guard let spot = fits.last, near || fits.count == 1 else { return nil }
        var put = new, old = String(head[spot.range])
        if kind == .amount, spot.kind != .amount, let n = Rule(#"^(?:\d{1,2}:\d\d|"# + count + "|an?|half an)", .caseInsensitive).start(old) {          // "at 5 pm", "no, six": it stays the evening
            old = String(old[n.range.upperBound...])
            put = new + old + (spot.kind == .span && !old.hasSuffix("s") && !["1", "one"].contains(new.lowercased()) ? "s" : "")
        } else if kind == .amount, let c = old.first, "$€£".contains(c), let d = new.first, !"$€£".contains(d) { put = String(c) + new }
        else if kind == .clock, hour.full(new) != nil, let h = old.range(of: #" ?[ap]\.?m\.?$"#, options: [.regularExpression, .caseInsensitive]) { put = new + old[h] }
        var noun = false
        if let w = word.start(left) {                       // "the blue one", "six chairs"
            let next = word.start(String(head[spot.range.upperBound...]))?[1]?.lowercased()
            if [.colour, .place, .side, .size].contains(kind), let o = one.start(left) { left = String(left[o.range.upperBound...]); noun = true }
            else if let next, joints.full(next) == nil, w[1]?.lowercased() == next { left = String(left[w.range.upperBound...]); noun = true }
        }
        return (String(head[..<spot.range.lowerBound]) + put, String(head[spot.range.upperBound...]), left, kind, noun)
    }
    private static let numberBefore = Rule(#"(?:\d|\b(?:"# + small + #"|ten|eleven|twelve|\w+teen|\w+ty|hundred|thousand|to|or)) $"#, .caseInsensitive), numberAfter = Rule("^(?: (?:to|or|and) | )" + count, .caseInsensitive)
    /// One piece of "nine thirty", "3 to 5" or a phone number. Changing only that would make something nobody said.
    private static func pieceOf(_ head: String, _ r: Range<String.Index>) -> Bool {
        let front = String(head[..<r.lowerBound])
        if numberAfter.has(String(head[r.upperBound...])) { return true }
        guard let m = numberBefore.find(front) else { return false }
        let w = front[m.range].lowercased()
        return !w.hasPrefix("to") && !w.hasPrefix("or") || Rule("(?:\\d|" + count + ") (?:to|or) $", .caseInsensitive).has(front)
    }

    // MARK: orders and talk

    private static let verbs = "open|launch|go|click|press|tap|hit|select|choose|pick|switch|type|write|search|look|find|show|tell|turn|put|add|delete|remove|move|drag|scroll|bring|close|quit|play|pause|mute|unmute|read|undo|remind|remember|send|reply|answer|call|order|buy|save|copy|paste|rename|create|draft|draw|start|set|give|take|check|share|print|download|resume|skip|ask|make|change|fill|insert|summari[sz]e|translate|explain|cancel|stop|use|do|let|get|record|schedule|invite|pull|refresh|reload|hide|minimi[sz]e|maximi[sz]e"
    /// "Mail" alone is a name, "mail Ada" is an order.
    private static let order = Rule("^((?:\(verbs))\\b(?!['’])|(?:text|email|mail|message|post|book)(?= [\\p{L}\\p{N}]))", .caseInsensitive)
    private static let itThen = Rule("^(\(verbs)) (?:it|that|them|those|this|him|her)\\b\\s*", .caseInsensitive)
    private static let more = Rule(#"\b(?:also|too|as well|after that|afterwards|then|another|later|next time)\b"#, .caseInsensitive)
    private static let asks = Rule(#"^(?:what|what['’]s|who|who['’]s|how|why|where|where['’]s|when|which|is|are|am|do|does|did|can|could|will|would|should|if|because|since)\b"#, .caseInsensitive)
    private static let chat = Rule(#"^(?:thanks?|problem|problems|worries|need|idea|way|doubt|wonder|matter|longer|more|good|great|fine|nothing|nobody|never|sorry|it|it['’]\w+|that|that['’]\w+|this|these|those|there|there['’]\w+|here|i|i['’]\w+|you|you['’]\w+|we|we['’]\w+|he|he['’]\w+|she|she['’]\w+|they|they['’]\w+|let me|not (?:now|yet|really|that|this|you|sure|bad)|yes|yeah|ok|okay|all|everything|something|anything|on second thought|maybe|perhaps|one (?:sec|second|moment|minute)|a (?:sec|second|moment|minute)|for (?:now|real|sure)|in a|at all|the (?:wrong|phone|door)\b)\b"#, .caseInsensitive)
    private static let states = Rule(#"\b(?:is|are|was|were|be|has|have|had|will|would|can|can['’]t|could|should|isn['’]t|doesn['’]t|don['’]t|didn['’]t|won['’]t|does|did|do|rang|called|came|left|went|said|says|told|wrote|works?|looks?|seems|sounds|wants?|needs?|thinks?|\w{3,}ed|i|you|he|she|we|they)\b"#, .caseInsensitive)
    private static let without = Rule(#"^(?:(?:don['’]t|do not) (?:send|post|submit|publish|share|reply|tweet|delete|buy|order|save|close|quit|include|add|use|write|open|play|copy|move|type|mention|say|tell|put)\b|without \w)"#, .caseInsensitive)
    private static let notOld = [Rule(#"^(.+?),? (?:and )?(?:not|instead of|rather than) (.+)$"#, .caseInsensitive), Rule(#"^not (.+?)(?:,? but(?: rather)?|,(?: (?:but|actually|rather))?|\.) (.+)$"#, .caseInsensitive)]
    private static let phrase = Rule(#"^(?:(?:the|my|an?|to|for|with|from|in|on|at|by|until|before|after|about|into|using) )"#, .caseInsensitive)
    private static let bare = Rule(#"^(?:(?:the|my|an?) )|(?: ones?)$"#, .caseInsensitive)
    private static let simple = Rule("^((?:(?:please|hey|terp|can you|could you|just)[\\s,]+)*(?:open(?: up)?|launch|play|click(?: on)?|press|tap(?: on)?|show(?: me)?|go(?: back)? to|switch(?: over)? to|search(?: \\w+)? for|look up|look for|close|quit|select|choose|find|pull up|bring up|start|read) (?:some )?)((?:(?:the|my|an?) )?[^,.!?;:]+)$", .caseInsensitive)
    private static let joints = Rule(#"\b(?:and|then|to|on|in|for|with|from|at|by|about|of|that|but|or|into|until)\b"#, .caseInsensitive)
    private static let writes: Set<String> = ["type", "write", "say", "tell", "send", "message", "text", "email", "mail", "reply", "answer", "post", "ask", "remember", "remind", "draft"]

    private static func verb(_ t: String) -> String { Reflexes.plain(t).split(separator: " ").first.map(String.init) ?? "" }
    private static func isOver(_ t: String) -> Bool { Words.clean(t).isEmpty }
    /// "Open Notes", and then only "Mail": all of what is opened is another one.
    private static func object(_ new: String, in head: String) -> String? {
        let n = Words.clean(new).count, t = head.trimmingCharacters(in: CharacterSet(charactersIn: " .!?,"))
        guard (1...4).contains(n), !joints.has(new), !states.has(new), let m = simple.full(t), let a = m[1], let old = m[2], Words.clean(old).count <= 4, !joints.has(old) else { return nil }
        let det = bare.start(old).map { String(old[$0.range]) } ?? ""
        return a + (bare.start(new) == nil && det.count > 0 && det.first != " " ? det : "") + new
    }
    /// "Ada, not Emil": here the user says which words are wrong.
    private static func traded(_ rest: String, _ head: String, near: Bool) -> (goal: String?, new: String)? {
        for (i, r) in notOld.enumerated() {
            guard let m = r.full(rest), let a = m[1], let b = m[2] else { continue }
            let new = i == 0 ? a : b, old = i == 0 ? b : a
            guard Words.clean(old).count <= 5, Words.clean(new).count <= 8 else { return nil }
            let x = bare.replace(old, ""), y = bare.start(old) != nil ? bare.replace(new, "") : new
            guard !x.isEmpty, !y.isEmpty else { return nil }
            let hits = Rule("(?<![\\p{L}\\p{N}])" + NSRegularExpression.escapedPattern(for: x) + "(?![\\p{L}\\p{N}])", .caseInsensitive).all(head)
            if let h = hits.last, hits.count == 1 || near { return (head.replacingCharacters(in: h.range, with: y), new) }
            if hits.isEmpty, !x.contains(" "), x.count > 3 {          // it was written down in another spelling then
                let close = Rule(#"[\p{L}\p{N}]+"#).all(head).filter { alike(head[$0.range].lowercased(), x.lowercased()) >= 0.75 }
                if close.count == 1 { return (head.replacingCharacters(in: close[0].range, with: y), new) }
            }
            return (nil, new)
        }
        return nil
    }

    // MARK: a correction of the request before

    /// `said` changes `last`: gives the whole request as it is meant now. Nothing when it is a request, an answer or a remark of its own.
    public static func merged(_ said: String, into last: String) -> Merged? {
        let head = last.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !head.isEmpty, said.count < 240, head.count < 2000, !Words.isStop(said), Words.verdict(said) != true else { return nil }
        var s = opened(said)
        let end = after.replace(s.rest, ""), wished = instead.has(s.rest)
        s.rest = polite.replace(instead.replace(end, ""), "").trimmingCharacters(in: .whitespaces)
        let rest = s.rest, n = Words.clean(rest).count
        let strong = s.firm || wished && !order.has(rest), some = s.cues > 0 || s.made || wished
        guard n > 0, n <= 24, !more.has(rest), !asks.has(rest), !said.contains("?") || Rule(#"\b(?:can|could) you\b"#, .caseInsensitive).has(said) else { return nil }
        func whole(_ t: String) -> Merged? { let g = t.flat; return g.lowercased() == head.flat.lowercased() ? nil : Merged(goal: g, exact: true) }
        func both(_ t: String) -> Merged { Merged(goal: head.trimmingCharacters(in: CharacterSet(charactersIn: " .!?,")) + ". Correction: " + t.flat + ".", exact: false) }

        if let t = traded(rest, head, near: false) {
            let isOrder = order.has(t.new)
            if isOrder, verb(t.new) == verb(head) || strong { return whole(t.new) }
            if let g = t.goal, !isOrder, !chat.has(t.new) || some { return whole(g) }
            guard strong || s.cues > 0 && s.broken else { return nil }
            if isOrder { return nil }
            return fragment(t.new, head).map { Merged(goal: $0.flat, exact: true) } ?? (n <= 10 && !states.has(rest) ? both(rest) : nil)
        }
        guard some else { return nil }
        if s.firm, without.has(rest) { return both(rest) }
        if s.made, let g = fragment(rest, head) { return whole(g) }
        if s.made { return s.firm && n <= 6 && !states.has(rest) ? both(after.replace(s.raw, "")) : nil }          // "no, make it shorter"

        if order.has(rest), !(n == 1 && rest.first?.isUppercase == true && ["click", "press", "tap", "hit"].contains(verb(head))) {
            let mine = verb(rest), its = verb(head)
            // "Don't send it", and then "no, send it": that is a request of its own.
            if Rule(#"\b(?:don['’]?t|do not|never|without)\b(?: \w+){0,2}? "# + NSRegularExpression.escapedPattern(for: mine), .caseInsensitive).has(head) { return nil }
            if s.cues > 0, rest.lowercased().hasPrefix("wait") || Rule(#"^\W*wait (?:for|until|till|a|an|\d)\b"#, .caseInsensitive).has(said) { return nil }
            if let m = itThen.start(rest) {
                let tail = String(rest[m.range.upperBound...])
                guard s.firm || wished else { return nil }
                if isOver(tail) { return mine == its || writes.contains(its) && mine == "send" ? nil : both(rest) }
                if let g = fragment(tail, head), s.broken || wished { return whole(g) }
                return n <= 12 ? both(rest) : nil
            }
            if mine == its, let g = fragment(order.replace(rest, "").trimmingCharacters(in: .whitespaces), head, names: false) { return whole(g) }
            guard s.firm && (s.broken || mine == its) || s.cues > 0 && mine == its || wished && !writes.contains(mine) else { return nil }
            return Rule(#"\bfirst$|^first\b"#, .caseInsensitive).has(rest) ? both(rest) : whole(rest)
        }
        if let g = fragment(rest, head) { return whole(g) }
        if Rule(#"^the other (?:one|\w+)$"#, .caseInsensitive).full(rest) != nil, s.firm || s.broken { return both(rest) }
        if chat.has(rest) || Words.onlyAnswer(rest) || states.has(rest) { return nil }
        let isOne = Rule(#"^(?:the|that|my) (?:[\p{L}\p{N}'’-]+ ){1,3}ones?$"#, .caseInsensitive).full(rest) != nil
        if isOne, s.cues > 0 || wished { return both(rest) }
        guard strong, s.broken || wished || !tokens(rest).isEmpty else { return nil }
        if s.broken, let g = object(rest, in: head) { return whole(g) }
        // The place is not plain, but what is said is something and not a sentence of its own.
        let isThing = phrase.has(rest) || called.start(rest) != nil && Words.clean(rest).count <= 3 && tokens("x " + rest).contains { $0.range.upperBound == ("x " + rest).endIndex } || tokens(rest).count == 1 && n <= 3
        return isThing && n <= 7 && !Rule(#"^to \p{Ll}+\b"#).has(rest.replacingOccurrences(of: "to the ", with: "To ").replacingOccurrences(of: "to my ", with: "To ")) ? both(rest) : nil
    }

    /// Every part of `rest` in its place: "Thursday at 4". Nothing if any of it is left over.
    private static func fragment(_ rest: String, _ head: String, names: Bool = true) -> String? {
        var t = head, left = rest
        for i in 0..<3 {
            guard let s = swap(left, into: t, near: false, names: names) else {
                // "Tuesday", "no, Thursday at 4": there was no hour before.
                guard i == 1, Words.clean(left).count <= 3, !states.has(left), let first = swap(rest, into: head, near: false, names: names), let l = link.start(left), l[1] != nil, let k = tokens(String(left[l.range.upperBound...])).first ?? tokens(left).first, k.range.lowerBound <= left.endIndex, [.clock, .amount, .when].contains(k.kind) else { return nil }
                return first.front + " " + left + first.middle
            }
            t = s.front + s.middle; left = s.left.trimmingCharacters(in: CharacterSet(charactersIn: " ,.!"))
            if left.isEmpty { return t }
        }
        return nil
    }

    // MARK: a correction within one sentence

    private static let turn = Rule(#"(?:\s*[,.;!…—–]+\s*|\s+-+\s+|\s+(?=(?:no wait|no no|no make|no actually|wait no|or rather|i meant|oh no)\b))(?=(?:(?:oh|uh+|um+|well)\b[\s,.]*)*(?:no|wait|actually|sorry|or rather|oops|i meant?|scratch that|correction|make (?:it|that))\b)"#, .caseInsensitive)
    private static let goesOn = Rule(#"^\s*(?:(?:at|in|on|for|to|from|with|and|or|of|per|by|until|till|before|after|please|if|because|so|but|each|every|morning|afternoon|evening|night|saying|that|about)\b|[,.;!?]|$)"#, .caseInsensitive)
    private static let range = Rule(#"^\s*(?:to|or|until|till|-|–)\s*[$€£]?"# + count + #"|^\s*(?:to|until|till|through) (?:next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day"#, .caseInsensitive)
    private static let denies = Rule(#"\b(?:not|never|isn['’]t|can['’]t|don['’]t|doesn['’]t|won['’]t)\b"#, .caseInsensitive)
    private static let quote = Rule(#"["“”]"#)

    /// "Open Notes, no, Mail" means Mail. Whatever is not plain stays as it was said.
    public static func settled(_ text: String) -> String {
        guard text.count < 1000, turn.has(text) else { return text }
        var t = text, from = 0
        for _ in 0..<8 {
            guard let m = turn.all(t).first(where: { t.distance(from: t.startIndex, to: $0.range.lowerBound) >= from }) else { break }
            from = t.distance(from: t.startIndex, to: m.range.upperBound)
            let head = String(t[..<m.range.lowerBound]), mark = t[m.range].trimmingCharacters(in: .whitespaces)
            if let new = turned(head, String(t[m.range.upperBound...]), mark) { t = new; from = 0 }
        }
        return t
    }
    private static func turned(_ head: String, _ rest: String, _ mark: String) -> String? {
        let clause = head.split(whereSeparator: { ".!?".contains($0) }).last.map(String.init) ?? ""
        guard !isOver(opened(head).rest), !firmly.contains(Words.clean(clause).last ?? ""), !denies.has(clause), quote.all(head).count % 2 == 0 else { return nil }
        var s = opened(rest)
        guard s.cues > 0 || s.made && mark == ",", !isOver(s.rest) else { return nil }
        s.rest = polite.replace(s.rest, "")
        func out(_ g: String) -> String { g.trimmingCharacters(in: .whitespaces) }
        let line = after.replace(s.rest, ""), stop = s.rest.last.map { ".!".contains($0) ? String($0) : "" } ?? ""
        // "Send it to Emil, no, not Emil, Ada"
        if s.firm, Words.clean(line).count <= 8, let g = traded(line, head, near: true)?.goal { return out(g + stop) }
        if order.has(line), !(Words.clean(line).count == 1 && line.first?.isUppercase == true && mark != ".") {
            let mine = verb(line), its = Rule(#"(?:,|\b(?:and|then)) "# + mine + "\\b", .caseInsensitive).has(head) ? mine : verb(head)
            guard s.broken || mine == its, !s.made, !Words.isStop(line), order.has(Reflexes.plain(head)) else { return nil }
            if mine == its, !writes.contains(its) || !Rule(#"[,.;]|\b(?:and|then|that)\b"#, .caseInsensitive).has(head), let spot = Rule("\\b" + NSRegularExpression.escapedPattern(for: mine) + "\\b", .caseInsensitive).all(head).last { return out(head[..<spot.range.lowerBound] + s.rest) }
            // Only a request of one part is replaced as a whole.
            guard s.firm, !writes.contains(its), Rule(#"[,.;]|\b(?:and|then)\b"#, .caseInsensitive).has(head) == false, itThen.start(line) == nil || itThen.start(Reflexes.plain(head)) != nil else { return nil }
            return out(s.rest)
        }
        var h = head, left = s.rest, did = false
        for _ in 0..<3 {
            guard let x = swap(left, into: h, near: true) else { break }
            if [.when, .clock, .amount].contains(x.kind), range.has(x.left) { return nil }
            let over = isOver(x.left), empty = isOver(x.middle)
            // "I like Monday, well, Tuesday is better" is no correction: the sentence has to go on as before.
            let lone = x.kind == .amount && empty && Words.clean(x.left).count == 1 && !states.has(x.left)
            guard over || goesOn.has(x.left) || lone, over || empty || x.noun || Words.clean(x.left).count <= 3 && swap(x.left.trimmingCharacters(in: .whitespaces), into: x.front + x.middle, near: true) != nil else { return nil }
            did = true
            let next = x.left.trimmingCharacters(in: .whitespaces)
            if over || swap(next, into: x.front + x.middle, near: true) == nil {
                let tail = mark == "," && x.left.hasPrefix(",") && turn.start(x.left) == nil ? String(x.left.dropFirst()) : x.left
                return out(x.front + x.middle + tail)
            }
            h = x.front + x.middle; left = next
        }
        if did { return nil }
        if s.broken, s.firm, !chat.has(line), let g = object(line, in: head) { return out(g + stop) }
        return nil
    }

    private static let dropped = Rule(#"[,.;!…—–]\s*(?:(?:oh|uh|um|no|wait|actually|sorry|you know what)\b[\s,.]*)*(?:never ?mind|forget (?:it|that|about it)|scratch that|cancel that)(?: (?:please|sorry|thanks))?\W*$"#, .caseInsensitive)
    /// "Open Notes, no, never mind": there is nothing to do.
    public static func isDropped(_ text: String) -> Bool {
        guard let m = dropped.find(text) else { return false }
        let front = String(text[..<m.range.lowerBound]), v = verb(front)
        guard order.has(Reflexes.plain(front)) else { return false }          // "that's wrong, forget it" is about what is running
        return !writes.contains(v) || Rule(#"\b(?:no|actually|wait)\b"#, .caseInsensitive).has(String(text[m.range]))
    }

    // MARK: what the brain is told

    private static let light = Rule(#"(?:Opened|Went to|Searched for|Scrolled|Scrolling|Switched to|Volume|Louder|Quieter|Looking for|Found|Marked|Here is|Showed|Reading|Looked|Numbered|Play|Pause)\b.*"#)
    /// `old`: the request that was corrected, `steps`: what of it has run, `granted`: what the user said yes to in it.
    /// `before`: what that request had to know, if it was a correction itself.
    public static func fix(_ old: String, steps: [String], granted: [String], over: Bool, exact: Bool, before: Fix? = nil) -> Fix {
        let counted = over && exact && granted.isEmpty && steps.last == FilesKnack.countReceipt
        let steps = (before?.steps ?? []) + steps
        let real = steps.filter { $0 != FilesKnack.countReceipt && light.full($0) == nil }
        var t = "\nThe user corrected the request before, \(old.cut(400).json). It was \(over ? "carried out" : "stopped on the way"), and the goal above is what they mean now."
        t += steps.isEmpty ? " Nothing of it was done yet." : " Done already: \(steps.suffix(12).map { $0.cut(120).json }.joined(separator: ", ")). Look at what is there now, keep what still fits, change what does not, and take back what is wrong now. Do not do the same thing a second time."
        if !granted.isEmpty { t += " The user had said yes to this, so it is out already: \(granted.suffix(4).map { $0.cut(200).json }.joined(separator: ", ")). Never send, post or buy the same thing again. If it can't be taken back, do only what is still missing, and say so." }
        var fix = Fix(note: t, thinks: !real.isEmpty || !granted.isEmpty || !exact, granted: granted, steps: steps)
        if counted {
            let parts = Reflexes.parts(old)
            if parts.count > 1, let last = parts.last, FilesKnack.isCount(Knacks.asked(last)) { fix.countedAfter = Array(parts.dropLast()) }
        }
        return fix
    }
    /// The question before something that was already said yes to once, for the request that was corrected.
    public static func again(_ question: String, _ granted: [String]) -> String { granted.contains(question) ? "This went out once already, before you corrected me. " + question : question }
}

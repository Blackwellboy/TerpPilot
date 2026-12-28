import Foundation

/// A pattern whose matches are places in the text, for rules that look around where they are.
final class Pat: @unchecked Sendable {
    struct Hit {
        let at: Int, end: Int, groups: [String?]
        var all: String { groups[0] ?? "" }
        subscript(_ i: Int) -> String? { i < groups.count ? groups[i] : nil }
    }
    private let r: NSRegularExpression
    // Patterns are constants in this package, and the tests compile every one of them.
    init(_ p: String, _ o: NSRegularExpression.Options = [.caseInsensitive]) { r = try! NSRegularExpression(pattern: p, options: o) }
    private func hit(_ m: NSTextCheckingResult, _ s: NSString) -> Hit {
        Hit(at: m.range.location, end: m.range.location + m.range.length, groups: (0..<m.numberOfRanges).map { let g = m.range(at: $0); return g.location == NSNotFound ? nil : s.substring(with: g) })
    }
    /// The first one from there on. What stands before is still seen by the rule. `here`: it has to begin exactly there.
    func find(_ t: String, from: Int = 0, here: Bool = false) -> Hit? {
        let s = t as NSString
        guard from <= s.length else { return nil }
        let o: NSRegularExpression.MatchingOptions = here ? [.withTransparentBounds, .withoutAnchoringBounds, .anchored] : [.withTransparentBounds, .withoutAnchoringBounds]
        return r.firstMatch(in: t, options: o, range: NSRange(location: from, length: s.length - from)).map { hit($0, s) }
    }
    func all(_ t: String, from: Int = 0) -> [Hit] {
        let s = t as NSString
        guard from <= s.length else { return [] }
        return r.matches(in: t, options: [.withTransparentBounds, .withoutAnchoringBounds], range: NSRange(location: from, length: s.length - from)).map { hit($0, s) }
    }
    func has(_ t: String) -> Bool { find(t) != nil }
    func covers(_ t: String) -> Bool { all(t).contains { $0.at == 0 && $0.end == (t as NSString).length } }
    /// Each one becomes what `f` gives. `f` also gets the text it stands in.
    func swap(_ t: String, _ f: (Hit, String) -> String) -> String {
        var out = "", at = 0
        for h in all(t) { out += t.part(at, h.at) + f(h, t); at = h.end }
        return at == 0 && out.isEmpty ? t : out + t.part(at)
    }
}
extension String {
    /// Places are counted as `Pat` counts them.
    func part(_ a: Int, _ b: Int? = nil) -> String { let s = self as NSString, e = min(b ?? s.length, s.length); return a < e ? s.substring(with: NSRange(location: a, length: e - a)) : "" }
    var long: Int { (self as NSString).length }
    var words: [String] { split(whereSeparator: \.isWhitespace).map(String.init) }
    var trimmed: String { trimmingCharacters(in: .whitespacesAndNewlines) }
}

/// What was heard, as it should be written. Rules only, no model, so nothing is ever made up. The same rules as on Windows, in src/dictate.py.
/// A sign that is said is only taken for one where nobody would say it as a word: "the Victorian period" stays.
public enum Dictation {
    /// Captured with the speech, independently of the later transcription.
    /// Native controls have an AX identity. A test screen's rows are scoped
    /// to that particular screen instance, even if another reuses its IDs.
    public struct Focus: Sendable {
        private let owner: ObjectIdentifier
        fileprivate let row: Int
        let native: AXScreen.Writable?
        private let observed: Double?

        public init?(_ screen: Screen, at time: Double? = nil) {
            owner = ObjectIdentifier(screen)
            if let ax = screen as? AXScreen {
                guard let here = ax.writableFocus() else { return nil }
                row = here.id; native = here.field; observed = time
            } else {
                guard let box = Gate.dictationField(screen) else { return nil }
                row = box.id; native = nil; observed = nil
            }
        }

        fileprivate func same(as other: Focus) -> Bool {
            owner == other.owner && row == other.row && native == other.native
        }
        fileprivate var undisturbed: Bool { observed.map { AXScreen.undisturbed(since: $0) } ?? true }
    }

    /// Where the user was dictating, captured before the microphone opens.
    /// No selected text or field contents are needed to recognize it again.
    public struct Target: Sendable {
        public let window: Int
        public let focus: Focus?
        let field: Int
        private let page: String, bundle: String
        private let editor: Bool
        private let codeArea: Bool
        private var multilineAppend = false
        private let selectionRange: NSRange?
        public let allowsRewrite: Bool

        public init?(_ screen: Screen) {
            guard let box = Gate.dictationField(screen) else { return nil }
            bundle = screen.bundle; editor = Gate.isEditor(screen)
            codeArea = editor && Self.isCodeArea(box)
            allowsRewrite = !editor || (!Gate.isShell(screen, box) && !Pilot.needsYes(Step(["do": "type", "text": ""]), screen))
            // A held-only exception must not overwrite a selection or send it to a model.
            guard allowsRewrite || screen.textRange?.length == 0 else { return nil }
            selectionRange = allowsRewrite ? screen.textRange : nil
            window = screen.key; field = box.id; page = screen.currentPage
            let here = Focus(screen)
            focus = here?.row == box.id ? here : nil
        }

        /// The writer that owns the previous text, the field at speech onset
        /// and the field about to receive Delete must all agree.
        public func canRetract(from onset: Focus?, in screen: Screen) -> Bool {
            guard allowsRewrite, let focus, let onset, focus.same(as: onset),
                  matches(screen), let now = Focus(screen), focus.same(as: now) else { return false }
            return onset.undisturbed
        }

        /// Equal text can occur twice in one field. Pin the selection for a
        /// rewrite only. Ordinary dictation moves the insertion point itself.
        func matchesSelection(_ screen: Screen) -> Bool {
            guard matches(screen) else { return false }
            guard let selectionRange, selectionRange.length > 0 else { return false }
            return screen.textRange == selectionRange
        }

        public func matches(_ screen: Screen) -> Bool {
            guard screen.key == window, screen.bundle == bundle, !screen.isClosed, screen.currentPage == page,
                  let box = Gate.dictationField(screen), box.id == field else { return false }
            if !editor { return true }
            if !allowsRewrite { return screen.textRange?.length == 0 }
            return acceptsEditor(box) && !Gate.isShell(screen, box) && !Pilot.needsYes(Step(["do": "type", "text": ""]), screen)
        }

        private static func isCodeArea(_ box: Row) -> Bool {
            box.kind == .area && ["code editor", "source editor", "source code editor", "editor content"].contains(box.label.flat.lowercased())
        }

        /// Pinning a continuous append does not turn it into held dictation.
        /// Only this write gets the exception, never the saved target.
        public func forWrite(held: Bool, retracting: Bool) -> Self {
            var copy = self
            copy.multilineAppend = !held && !retracting && codeArea && allowsRewrite && focus != nil
            return copy
        }

        func acceptsEditor(_ box: Row) -> Bool { !multilineAppend || Self.isCodeArea(box) }

        /// Check the formatted insertion before retracting any previous words.
        public func validateInsertion(_ text: String) throws {
            guard editor else { return }
            if (!multilineAppend && text.contains(where: \.isNewline)) || Lay.typed(text, tabs: false) != text {
                throw Trouble("dictate one line at a time in an editor, without tabs")
            }
        }

        /// A placeholder alone permits insertion at a caret. Never select and
        /// delete text here, even to correct an earlier dictation.
        func validateMutation(selection: NSRange?, retracting: Bool = false) throws {
            guard !allowsRewrite else { return }
            if retracting { throw Trouble("I can only insert text here. Edit the earlier words by hand") }
            guard selection?.length == 0 else { throw Trouble("click where the words should go without selecting text") }
        }
    }

    private static let um = #"(?:um+|uh+|uhm+|erm+)\b(?![-'’])"#
    private static let firstUm = Pat(#"(^|[.!?]\s+|\n)(?:"# + um + #"[,.]?\s*)+(\w?)"#), moreUm = Pat(#"(?<!\bword)(?:[,.]?\s+"# + um + #")+[,.]?(?=\s|$)"#)
    private static let twice = Pat(#"\b(the|a|an|to|of|and|i|we|my|your|for|with)(?:,? \1\b)+"#)
    private static let takeBack = Pat(#"(?:^|(?<=[.,!?;:\n]))\s*(?:(?:no|wait|oh|actually|okay),? )*(?:scratch|strike) that(?=\s*(?:[.,!?;]|$))[.,!?;]*\s*"#)
    /// "A comma", "the new line": spoken about, not meant.
    private static let not = ["a", "an", "the", "this", "that", "our", "my", "your", "his", "her", "their", "its", "one", "whole", "word", "brand", "in", "per", "each", "every"].map { #"(?<!\b\#($0) )"# }.joined() + #"(?<!\b(?:is|was|are|were|be|has|have|had|need|needs|with|there's) no )"#
    /// "The first bullet point": counted, and so spoken about.
    private static let counted = #"(?<!\banother )(?<!\b(?:the|my|your|our|his|her|their|this|that|each|every) (?:first|second|third|fourth|fifth|last|final|next|previous|same|only|other|top|main|single) )"#
    private static let line = Pat(#"([,.]?)\s*"# + not + counted + #"\b(new paragraph|new line|next line|(?:next )?bullet point)\b(?! (?:of|for|from|is|was|has|characters?|styles?|symbols?|breaks?|formatting|lists?)\b)[,.:]?\s*"#)
    private static let greets = Pat(#"(?:^|\n)(?:dear|hi|hello|hey|good (?:morning|afternoon|evening)|(?:kind |best |warm )?regards|best(?: wishes)?|cheers|thanks|thank you|sincerely|love)\b[^\n,.!?]{0,40}$"#)
    private static func sign(_ name: String) -> Pat { Pat(#"[,.]?\s*"# + not + #"\b"# + name + #"\b(?![ -](?:separated|delimited|keys?)\b)[.,?!]*"#) }
    private static let marks: [(Pat, String)] = [
        (sign("question mark"), "?"), (sign("exclamation (?:mark|point)"), "!"), (sign(#"(?<!\b(?:come|comes|came|coming|slowed|rolled) to )(?<!\bcomplete )full stop"#), "."), (sign("semi ?colon"), ";"),
        (Pat(#",?(?<!oxford)\s*"# + not + #"\bcomma\b(?![ -](?:separated|delimited|splices?|keys?)\b),?"#), ","), (Pat(#",?\s*"# + not + #"(?<!\b(?:of|with) )\bcolon[,:.]"#), ":"),
        (Pat(#"(?<=[.!?])\s+period(?:\.|$)"#), ""), (Pat(#"[,.]?\s+period[,.]?(?=\s*(?:new (?:line|paragraph)|next line)\b)"#), "."),
        (Pat(#",?\s*"# + not + #"\bem[ -]?dash\b,?\s*"#), " — "), (Pat(#",?\s*"# + not + #"\ben[ -]?dash\b,?\s*"#), " – "), (Pat(#"(?<=\w),? "# + not + #"hyphen,? (?=\w)(?!(?:is|was|and|or|in|between|goes)\b)"#), "-"),
        (Pat(#"[,.]?\s*\bdot,? dot,? dot\b[,.]?"#), "…"), (Pat(#",?\s*"# + not + #"\bampersand\b,?\s*"#), " & "), (Pat(#"(?<=\d) percent sign\b"#), "%"),
    ]
    private static let paren = Pat(#",? open paren(?:thes[ie]s)?,? (.+?),? close paren(?:thes[ie]s)?\b"#), bracket = Pat(#",? open (?:square )?brackets?,? (.+?),? close (?:square )?brackets?\b"#)
    private static let quotes = [
        Pat(#",?\s*\b(?:open )?quotes?\b[,:]?\s+((?:(?!\bquotes?\b).)+?)[,.]?\s*\b(?:un-?quote|end (?:of )?quote|close quotes?)\b,?"#),
        Pat(#"(?:,|(?<= says)|(?<= said)|(?<= called)|(?<= titled)|(?<= named)|(?<= word)|(?<= words)|(?<= phrase)) in quotes,? (?!and\b|or\b|but\b|on\b|at\b|for\b|with\b|to\b|when\b|because\b|please\b|is\b|was\b|are\b|were\b|has\b|have\b|had\b|will\b|would\b|should\b|can\b|as\b|in\b|of\b|by\b|from\b|if\b|then\b|which\b|who\b)((?:[^\s,.!?;]+ ?){1,5}),?(?=[\s.!?;]|$)"#)]
    private static let openQuote = Pat(#",?\s*"# + not + #"\bopen quotes?\b[,.:]?\s*(?=\S)"#), closeQuote = Pat(#",?\s*"# + not + #"\bclose quotes?\b(?=[\s.,!?;]|$)"#)
    private static let after = Pat(#"\b(says?|said|called|titled|named|words?|phrase) ((?:[^\s,.!?;]+ ){0,3}[^\s,.!?;]+) in quotes(?=[.,!?;]|$)"#)
    private static let quoted = Pat(#"\bquote,? un-?quote,? (\w[\w'’-]*)"#)
    private static let caps = [Pat(#"(?<!\b(?:in|turn|turned|leave|left|had|have) )\ball caps on\b[,.]?\s*(.+?)(?:[,.]?\s*\ball caps off\b|$)"#, [.caseInsensitive, .dotMatchesLineSeparators]),
                               Pat(#"(?<!\bin )\ball caps,? (?!(?:and|or|is|are|was|but|with|for|in|on|off|to|text|letters|please|lock)\b)([\w'’-]+)"#)]
    // Money, cities and letters are talked about in the same word, and a word that is lost is worse than a small letter.
    private static let capital = Pat(#"(?<=[\w,] )(?<!\b(?:venture|working|human|raise|raising|seed|social|new|more|less|foreign|political|initial|private|equity|share|some|no|any|enough|need|needs|needed|with|of|for|as|and|or|to|their|has|have|had|is|was|are|make|makes|state|national|former|old|small|fixed|growth|risk|much|return|on|invest|invested|deploy|provide|provided|natural|cultural|preserve) )"# + not + #"capital (?!(?:city|cities|gains?|letters?|markets?|punishment|expenditures?|investments?|of|is|was|are|were|and|or|but|that|which|for|to|from|in|on|at|by|with|as|if|so|than|then|when|because|will|would|can|could|should|has|have|had|needs?|costs?|allowances?|adequacy|appreciation|equipment|outlays?|formation|loss|losses|controls?|base|calls?|goods|stock|funds?|funding|allocation|requirements?|budget|projects?|spending|raise|raised|structure|flows?|one|ratios?|crimes?|offen[cs]es?|campaign|account|assets?|improvements?|region|district|now|today|again|please|here|there|not|we|i|you|they|he|she|it|this|the|our|my|your|a|an|urgently|soon|quickly|fast)\b)(\p{L}[\w'’-]+)"#)
    private static let letter = Pat(#"\bcapital letter ([a-z])\b(?!['’])"#)

    // MARK: numbers

    private static let small = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(separator: " ").map(String.init)
    private static let tens = "twenty thirty forty fifty sixty seventy eighty ninety".split(separator: " ").map(String.init)
    private static func digit(_ w: String) -> Int? { small.firstIndex(of: w) ?? tens.firstIndex(of: w).map { 20 + 10 * $0 } }
    static let number = #"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?)"#
    private static let scale = "hundred|thousand|million|billion", numeral = small.joined(separator: "|") + "|" + tens.joined(separator: "|")
    private static let row = Pat(#"(?<![\w-])(?:"# + numeral + #")(?:(?:[ -]|(?<=hundred|thousand) and )(?:"# + numeral + "|" + scale + #"))*(?![\w-])"#)
    private static let clock = Pat(#"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d\d?)(?: (?:(oh|o) (one|two|three|four|five|six|seven|eight|nine)|(ten|fifteen|(?:twenty|thirty|forty|fifty)(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?|(?:eleven|twelve|thirteen|fourteen|sixteen|seventeen|eighteen|nineteen))))? ?([ap])\.? ?m\b(\.?)(?! (?:i|not)\b)"#)
    private static let point = Pat(#"(?<!\b(?:the|this|that|at|on) )(?<![\w-])("# + number + #"|\d+) point ((?:zero|oh|one|two|three|four|five|six|seven|eight|nine)(?: (?:zero|oh|one|two|three|four|five|six|seven|eight|nine))*|\d+)(?![\w-])"#)
    private static let percent = Pat(#"(?<![\w-])(\d[\d,.]*|"# + number + #") percent\b(?! sign)"#), dollars = Pat(#"(?<![\w$.,-])(\d[\d,.]*|"# + number + #") dollars\b"#)
    private static let either = Pat(#"\b(?:one|two|three|four|five|six|seven|eight|nine),? (?:or|to|and) $"#), digits = Pat(#"^(?:(?:zero|one|two|three|four|five|six|seven|eight|nine)(?: |$)){5,}$"#)

    /// The value of words that make one number, or nothing: "nine thirty" are two.
    static func value(_ text: String) -> Int? {
        var total = 0, now = 0, last = 1_000_000_000_000, inside = 1_000                  // `inside`: what may still follow in this group
        let all = text.lowercased().replacingOccurrences(of: "-", with: " ").split(separator: " ").map(String.init)
        guard !all.isEmpty else { return nil }
        for w in all where w != "and" {
            if let n = digit(w) {
                guard n == 0 ? all.count == 1 : n < inside else { return nil }
                now += n; inside = n >= 20 ? 10 : 0
            } else if w == "hundred" { guard (1...99).contains(now), inside < 100 else { return nil }; now *= 100; inside = 100 }
            else if let k = ["thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000][w] { guard now > 0, k < last else { return nil }; total += now * k; now = 0; last = k; inside = 1_000 }
            else { return nil }
        }
        return total + now
    }
    private static let measure = Pat(#"^[ -](?:second|minute|hour|day|week|month|mile|foot|inch|page|dollar|pound|euro)\b"#)
    private static func year(_ text: String) -> Int? {
        let w = text.lowercased().replacingOccurrences(of: "-", with: " ").split(separator: " ").map(String.init)
        guard w.count > 1, let a = ["nineteen": 1900, "twenty": 2000][w[0]], let b = value(w.dropFirst().joined(separator: " ")), (10...99).contains(b) else { return nil }
        return a + b
    }
    private static func grouped(_ n: Int) -> String {
        var s = String(n), at = s.count - 3
        guard n >= 10_000 else { return s }
        while at > 0 { s.insert(",", at: s.index(s.startIndex, offsetBy: at)); at -= 3 }
        return s
    }
    /// "Forty seven" is 47, and "four thirty p.m." 4:30 pm. One small word stays as it is: "of the ten hotels".
    static func numbered(_ text: String) -> String {
        func plain(_ w: String) -> String { value(w).map(String.init) ?? w }
        var t = clock.swap(text) { m, s in
            let hour = plain(m[1] ?? ""), min = m[3].map { "0" + plain($0) } ?? m[4].map(plain)
            guard let h = Int(hour), (1...12).contains(h) else { return m.all }
            return hour + (min.map { ":" + $0 } ?? "") + " \((m[5] ?? "").lowercased())m" + (Pat(#"^\s*$|^\s+[A-Z]"#, []).has(s.part(m.end)) || !m.all.lowercased().hasSuffix(".m.") ? m[6] ?? "" : "")
        }
        t = point.swap(t) { m, _ in plain(m[1] ?? "") + "." + (m[2] ?? "").words.map { ["oh", "zero"].contains($0.lowercased()) ? "0" : plain($0) }.joined() }
        t = percent.swap(t) { m, _ in plain(m[1] ?? "") + "%" }
        t = dollars.swap(t) { m, s in Pat(#"(?:hundred|thousand|million|billion|and)[ -]$"#).has(s.part(0, m.at)) ? m.all : "$" + plain(m[1] ?? "") }
        return row.swap(t) { m, s in
            let w = m.all
            if digits.has(w) { return w.words.map(plain).joined() }
            guard w.contains(" ") || w.contains("-"), !either.has(s.part(0, m.at)) else { return w }
            let unit = s.part(m.end).lowercased()
            if year(w) != nil, measure.find(unit) != nil { return w }          // "twenty fifteen minute talks"
            guard let n = year(w) ?? value(w) else { return w }
            if unit.hasPrefix(" percent") { return "\(n)" }
            for (k, big) in [(1_000_000_000, "billion"), (1_000_000, "million")] where n >= k && w.lowercased().hasSuffix(big) && n % k == 0 { return "\(n / k) \(big)" }
            return year(w) != nil ? "\(n)" : grouped(n)
        }.replacingOccurrences(of: #"(\d) percent\b(?! sign)"#, with: "$1%", options: .regularExpression).replacingOccurrences(of: #"(?<![\w$.,-])(\d[\d,]*) dollars\b"#, with: "\\$$1", options: .regularExpression)
    }

    // MARK: addresses

    private static let ends = "com|org|net|edu|gov|io|co|uk|de|fr|es|eu|ca|au|nl|ch|info|biz|app|dev|ai|tv|xyz"
    private static let host = #"[a-z0-9][\w-]*(?:(?: (?:dash|hyphen) | (?:dot|\.) |\.)[a-z0-9][\w-]*)*(?: (?:dot|\.) ?|\.)(?:"# + ends + #")\b(?! dot\b)"#
    private static let mail = Pat(#"\b([a-z0-9][\w+-]*(?:(?: (?:dot|underscore|dash|hyphen|plus) |[._])[a-z0-9][\w+-]*)*)(?: at |@)("# + host + ")")
    private static let site = Pat(#"(?:\b(https?) ?(?:colon|:) ?(?:(?:forward )?slash |/)(?:(?:forward )?slash |/))?(?<![\w@./-])((?:www|w w w|double u double u double u)(?: dot |\.))?("# + host + #")((?: (?:forward )?slash [a-z0-9][\w-]*)*)(?!\w)"#)
    private static let boxes: Set<String> = ["gmail", "googlemail", "outlook", "hotmail", "icloud", "yahoo", "proton", "protonmail", "aol", "gmx", "live", "fastmail", "me"]
    private static let wants = Pat(#"\b(?:e-?mail(?: address)?(?: is)?|mail|address(?: is)?|write to|contact|cc|to|from|reach (?:me|us|him|her|them) at|it's|it is),? $"#)
    private static let noName: Set<String> = Set("me us you him her them it that this there here one someone something anything everything mail email account page site website online stuff look looking looked buy bought shop order ordered sign signed log logged login is was are be been works work working find found see saw check checked read stay available live hosted up in out down now today".split(separator: " ").map(String.init)).union(starts)
    private static func spelled(_ t: String) -> String {
        [(#" ?(?:\bdot\b|\.) ?"#, "."), (" underscore ", "_"), (" (?:dash|hyphen) ", "-"), (" plus ", "+"), (" (?:forward )?slash ", "/")].reduce(t) { $0.replacingOccurrences(of: $1.0, with: $1.1, options: [.regularExpression, .caseInsensitive]) }.lowercased()
    }
    /// "Ada dot king at gmail dot com" and "example dot com slash shop".
    static func addressed(_ text: String) -> String {
        let t = mail.swap(text) { m, s in
            let name = m[1] ?? "", at = spelled(m[2] ?? ""), sure = name.contains(where: { " ._".contains($0) || $0.isNumber }) || m.all.contains("@")
            let known = boxes.contains(at.components(separatedBy: ".").first ?? "") || wants.has(s.part(0, m.at))
            return name.contains(where: \.isLetter) && (sure || known && !noName.contains(name.lowercased())) ? spelled(name) + "@" + at : m.all
        }
        return site.swap(t) { m, _ in
            let name = m[3] ?? "", first = name.words.first?.lowercased() ?? ""
            guard name.contains(" ") || m[4]?.isEmpty == false || m[1] != nil || m[2] != nil, m[2] != nil || !["the", "a", "an", "this", "that", "each", "every", "of", "in", "and", "or", "no", "some", "any", "early", "late"].contains(first) else { return m.all }
            return (m[1].map { $0.lowercased() + "://" } ?? "") + (m[2] == nil ? "" : "www.") + spelled(name) + spelled(m[4] ?? "")
        }
    }

    // MARK: corrections

    // "Tuesday, no, make that Thursday". A day replaces a day, a number a number, a name a name; anything else only when it is plain which words are meant.
    private static let cue = Pat(#"([,.;!\u2014-])\s*(?=(?:oh|uh|wait|no|sorry|actually|well|or|i mean|make|change)\b)((?:(?:oh|uh|wait|no(?! one\b)|sorry|actually|well|or rather)[,.]? )*)((?:make|change) (?:that|it)\b(?: to\b)?|i meant?\b|it's|that's|that should be)?[,:]?\s*"#)
    private static let kinds = [
        #"\b(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day|today|tomorrow|tonight|yesterday)"#,
        #"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)(?: \d{1,2}(?:st|nd|rd|th)?)?"#,
        #"(?<![\w.,:$€£])[$€£]?\d[\d,]*(?:[.:]\d+)?(?: ?(?:a\.?m\.?|p\.?m\.?|%|percent|o'clock|hundred|thousand|million|billion))*|\b"# + number + #"(?: (?:hundred|thousand|million|billion|percent|o'clock|[ap]\.?m\.?))*"#,
    ].map { Pat($0 + #"(?![\w-])"#) }
    /// "Ten, well five of them were free" tells more. "No, make it quick" and "make it work" are about how, and replace no word.
    private static let ofThem = Pat(#"^\S+ of (?:them|these|those|us|which|whom)\b"#)
    private static let becomes = set("work happen count stick last stop go look sound feel seem up so quick fast slow short brief long clear sure possible better worse easy easier simple fun nice good great right quicker faster shorter longer bigger smaller snappy official public known")
    private static let name = Pat(#"[A-Z][\w'’-]*(?: [A-Z][\w'’-]*)*"#, [])
    private static func set(_ t: String) -> Set<String> { Set(t.split(separator: " ").map(String.init)) }
    static let starts = set("the a an i we he she they it you this that these those my our your his her their please if when and but so or in on at for to from with can could would should will do does did is are was were what who where why how not no yes there here then as by of ask tell call send give let's i'm it's")
    static let joins = set("at in on for to from with and or of per by until till before after please instead if because so but a each every morning afternoon evening night next this then")
    static let verbs = set("is are was were will would can could should must may might do does did has have had came went works worked work seems sounds looks")
    private static let sentence = Pat(#"[.!?]\s+|\n"#), clause = Pat(#"[^,.!?;\n]*"#), negated = Pat(#"\b(?:not|never)\b|n['’]t\b"#)
    private static let joint = Pat(#" (?:to|and|or|by|of|out of|through|until|till) | ?[\u2013-] ?"#)

    private static func lastSentence(_ t: String) -> String { t.part(sentence.all(t).last?.end ?? 0) }
    private static func cutLast(_ t: String) -> String {
        let t = t.replacingOccurrences(of: #"\s+$"#, with: "", options: .regularExpression)
        guard let m = Pat(#"(?<=[.!?])\s+|\n"#).all(t).last else { return "" }
        return t.part(0, m.end).replacingOccurrences(of: #" +$"#, with: "", options: .regularExpression)
    }
    private enum Sort: Equatable { case kind(Int), name }
    /// What a correction begins with, and how long it is.
    private static func unit(_ t: String, name named: Bool = false) -> (Sort, Int)? {
        for (n, k) in kinds.enumerated() { if let m = k.find(t, here: true) { return (.kind(n), m.end) } }
        guard named, let m = name.find(t, here: true), !starts.contains(m.all.words.first?.lowercased() ?? "") else { return nil }
        return (.name, m.end)
    }
    /// Where the last thing of that kind stands in the last two sentences.
    private static func last(_ kind: Sort, _ head: String) -> (Int, Int)? {
        let ends = sentence.all(head).map(\.end), since = ends.count > 1 ? ends[ends.count - 2] : 0
        if case .kind(let n) = kind { return kinds[n].all(head, from: since).last.map { ($0.at, $0.end) } }
        var found: (Int, Int)?
        for m in name.all(head, from: since) {
            var a = m.at
            let first = m.all.words.first ?? ""
            if starts.contains(first.lowercased()) || ([0, since] + ends).contains(a) && m.all.contains(" ") { a += first.long + 1 }          // "Ask Tom": the first word of a sentence is no name for that
            if a < m.end, unit(head.part(a, m.end)) == nil { found = (a, m.end) }
        }
        return found
    }
    /// After "no" or "actually" often comes a new thought: "I can't on Monday, actually Tuesday works better". It is a correction only when the sentence goes on as before.
    private static func swapped(_ head: String, _ middle: String, _ after: String, number: Bool) -> Bool {
        let c = lastSentence(head)
        if negated.has(c) { return false }
        let then = (clause.find(after, here: true)?.all ?? "").words.map { $0.lowercased() }
        if then.isEmpty || c.trimmed.isEmpty && middle.trimmed.isEmpty { return true }
        if !middle.trimmed.isEmpty { return false }         // what goes on the same way in both was taken out before
        return joins.contains(then[0]) || number && !verbs.contains(then[0]) && (then.count == 1 || joins.contains(then[1]))
    }
    private static let moreNumber = Pat(#"([ /.:\u2013-])(?:\d|"# + number + #"\b)"#), pieceOfDigits = Pat(#"(\d+)( ?[/\u2013-] ?| )$"#), pieceOfWords = Pat(#"(\b"# + number + #"|hundred|thousand|million|billion)( )$"#), someDigits = Pat(#"\d+"#)
    private static let toDate = Pat(#"\b(?:on|until|till|before|after|since) \d\d?/$"#)
    /// Would only one piece of a date, a phone number or a range be changed? Out would come a number that nobody said. When in doubt it stays as it was said.
    private static func pieced(_ n: Int, _ left: String, _ old: String, _ middle: String, _ new: String, _ after: String) -> Bool {
        if let near = last(.kind(n), left), let j = joint.find(after, here: true), let k = joint.find(left, from: near.1, here: true), k.end == left.long, kinds[n].find(after, from: j.end, here: true) != nil { return true }          // "9 to 5, no, 9 to 6"
        guard n == 2 else { return false }
        let more = moreNumber.find(after, here: true), hasDigits = someDigits.has(old)
        let month = last(.kind(1), left)
        if Pat(#"[/.:\u2013-]\d"#).find(middle, here: true) != nil { return true }          // "2.1.3, no, 2.1.4"
        guard let piece = (hasDigits ? pieceOfDigits : pieceOfWords).find(left) else {      // "5/12 at 3, no, 5/13 at 3" is not about the 3. But "at 9, no, 9:30" and "10, no, 10-20" are plain
            guard let sign = more?[1]?.trimmed, !sign.isEmpty else { return false }
            return Pat(#"\d"# + NSRegularExpression.escapedPattern(for: sign) + #"\d"#).has(lastSentence(left)) || sign == "/" && month.map { left.part($0.1).trimmed.isEmpty } ?? false
        }
        guard more == nil, let a = someDigits.find(old)?.all, let b = someDigits.find(new)?.all else { return true }          // "555-1234, no, 555-1235", "nine thirty, no, ten"
        let sign = (piece[2] ?? "").trimmed, same = a.count == b.count, long = max(a.count, b.count)
        if sign == "/" { return !(same && long > 1 || long < 3 && toDate.has(left)) }          // "5/12/2026, no, 2027" and "on 5/9, no, 10", but not "1/2 cup, no, 1 cup"
        if !sign.isEmpty { return !(same || long < 3) }     // "9-5, no, 6", "555-1234, no, 1235"
        let bare = old.allSatisfy(\.isNumber) || new.allSatisfy(\.isNumber), first = piece[1] ?? ""
        return !(same && long > 2 || first.count == 4 && long < 3 || month.map { $0.1 == piece.at + first.long } ?? false && !bare)          // "May 3 1990, no, 1991", "May 3 5 pm, no, 6 pm"
    }
    static func corrected(_ said: String) -> String {
        var text = said, at = 0
        while let m = cue.find(text, from: at) {
            at = max(m.end, at + 1)
            let head = text.part(0, m.at), rest = text.part(m.end), say = (m[3] ?? "").lowercased(), mark = m[1] ?? ""
            let lead = (m[2] ?? "").replacingOccurrences(of: "[,. ]+", with: " ", options: .regularExpression).lowercased().trimmed
            let made = say.hasPrefix("make") || say.hasPrefix("change"), sure = made && !lead.isEmpty || ["i mean", "i meant", "that should be"].contains(say)
            if head.isEmpty || rest.isEmpty || !(sure || !lead.isEmpty && ",—-".contains(mark)) || ["it's", "that's"].contains(say) && lead.isEmpty { continue }
            if lead == "well", ofThem.find(rest) != nil { continue }
            let u = unit(rest, name: sure)
            var size = u?.1 ?? 0, spot = u.flatMap { last($0.0, head) }
            let part = (clause.find(rest, here: true)?.all ?? "").words
            if spot == nil, sure, !say.contains("mean"), mark == ",", !part.isEmpty {
                let own = lastSentence(head), offset = head.long - own.long, back = Array(Pat(#"\S+"#).all(own).suffix(8))
                let same = back.filter { Words.clean($0.all) == Words.clean(part[0]) }          // "the red one, no, make that the blue one"
                if !same.isEmpty || part.count <= 2 && back.count > part.count && !becomes.contains(Words.clean(part[0]).first ?? "") {
                    spot = (offset + (same.last ?? back[back.count - min(part.count, back.count)]).at, head.long); size = part.joined(separator: " ").long
                }
            }
            guard let spot else { continue }
            var middle = head.part(spot.1), after = rest.part(size)
            if let a = middle.words.first, let b = after.words.first, Words.clean(a) == Words.clean(b) { middle = "" }          // "five chairs, no, make that six chairs"
            let left = head.part(0, spot.0), old = head.part(spot.0, spot.1)
            var new = rest.part(0, size)
            if case .kind(let n)? = u?.0, pieced(n, left, old, middle, new, after) { continue }
            if !made, !say.hasPrefix("that should"), !swapped(left, middle, after, number: u?.0 == .kind(2)) { continue }
            if mark == ",", middle.isEmpty {                // the comma only closed the remark
                let again = NSRegularExpression.escapedPattern(for: head.part(spot.1).trimmed)
                after = Pat("^((?: " + again + ")?),(?= )").swap(after) { m, _ in m[1] ?? "" }
            }
            if spot.0 == 0 || Pat(#"[.!?]\s+$|\n$"#).has(left) { new = new.capital }
            text = left + new + middle + after
            at = spot.0 + new.long
        }
        return text
    }

    // MARK: all of it

    /// What was heard, as it should be written.
    public static func written(_ heard: String) -> String {
        var t = Pat(#"^[\s.,;:!?\u2014-]+(?!\d)"#).swap(heard) { _, _ in "" }.replacingOccurrences(of: " +$", with: "", options: .regularExpression)
        t = firstUm.swap(t) { m, _ in (m[1] ?? "") + (m[1]?.isEmpty == false || m.at == 0 ? (m[2] ?? "").uppercased() : m[2] ?? "") }
        t = moreUm.swap(t) { m, _ in m.all.hasSuffix(".") ? "." : "" }
        t = twice.swap(t) { m, _ in m[1] ?? "" }
        while let m = takeBack.find(t) {
            let rest = t.part(m.end), head = cutLast(t.part(0, m.at))
            t = head + (!head.isEmpty && !rest.isEmpty && !head.hasSuffix("\n") ? " " : "") + rest.capital
        }
        t = addressed(numbered(corrected(t)))
        t = quoted.swap(t) { m, _ in "\"\(m[1] ?? "")\"" }
        for q in quotes { t = q.swap(t) { m, _ in " \"" + (m[1] ?? "").trimmingCharacters(in: CharacterSet(charactersIn: " ,")) + "\"" } }
        t = after.swap(t) { m, _ in "\(m[1] ?? "") \"\(m[2] ?? "")\"" }
        t = openQuote.swap(t) { m, _ in m.at == 0 ? "\"" : " \"" }; t = closeQuote.swap(t) { _, _ in "\"" }
        for c in caps { t = c.swap(t) { m, _ in (m[1] ?? "").uppercased() } }
        t = letter.swap(t) { m, _ in (m[1] ?? "").uppercased() }; t = capital.swap(t) { m, _ in (m[1] ?? "").capital }
        t = paren.swap(t) { m, _ in " (\(m[1] ?? ""))" }; t = bracket.swap(t) { m, _ in " [\(m[1] ?? "")]" }
        for (p, sign) in marks { t = p.swap(t) { _, _ in sign } }
        t = line.swap(t) { m, s in                          // the comma that a listener puts before the command stays only behind a greeting
            let before = s.part(0, m.at), what = (m[2] ?? "").lowercased(), mark = m[1] == "." || m[1] == "," && greets.has(before) ? m[1]! : ""
            return mark + (what.contains("paragraph") ? "\n\n" : what.contains("bullet") ? (before.trimmed.isEmpty ? "- " : "\n- ") : "\n")
        }
        if t.contains("\n") { t = Pat(#"(\n\n|- |^)([a-z])"#, []).swap(t) { m, _ in (m[1] ?? "") + (m[2] ?? "").uppercased() } }
        t = Pat(#"([?!]) ([a-z])"#, []).swap(t) { m, _ in "\(m[1] ?? "") \((m[2] ?? "").uppercased())" }
        t = t.replacingOccurrences(of: #"[ \t]{2,}"#, with: " ", options: .regularExpression).replacingOccurrences(of: #" *\n"#, with: "\n", options: .regularExpression)
        return t.trimmingCharacters(in: CharacterSet(charactersIn: " "))
    }

    private static let undo = Rule("(?:(?:no|please|oh|wait|okay) )*(?:undo (?:that|it|this)|undo|(?:put|change|take) (?:it|that) back)(?: please)?")
    /// With the key held, right after a text was changed.
    public static func isUndo(_ text: String) -> Bool { undo.full(Words.joined(text)) != nil }

    /// Only a sign was said, after a pause.
    private static let alone: [String: String] = ["comma": ",", "period": ".", "full stop": ".", "question mark": "?", "exclamation mark": "!", "exclamation point": "!", "colon": ":", "semicolon": ";", "semi colon": ";"]

    // MARK: what was written so far

    /// What this dictation has written in one box, and what it was heard as. Everything is written anew from all that was heard, so "no, make that Friday" reaches back,
    /// and only the letters from the first difference on are changed on the screen.
    public struct Sheet: Sendable {
        public struct Change: Equatable, Sendable { public let back: String, put: String }
        private var pieces: [String] = [], had: String?
        public private(set) var typed = ""
        public let language: Tongue?
        public let vocabulary: DictationVocabulary
        private var foreign: Bool { language != .en }
        public init(language: Tongue, vocabulary: DictationVocabulary = DictationVocabulary()) {
            self.language = language
            self.vocabulary = vocabulary
        }
        /// `foreign`: these words are not English, so the English rules for signs and numbers leave them alone.
        public init(foreign: Bool = false, vocabulary: DictationVocabulary = DictationVocabulary()) {
            language = foreign ? nil : .en
            self.vocabulary = vocabulary
        }

        /// Undo uses the exact text we wrote. New speech after an edit starts
        /// a separate sheet so new rules can't reformat earlier phrases.
        public static func continuing(_ previous: Sheet?, language: Tongue, vocabulary: DictationVocabulary,
                                      retracting: Bool) -> Sheet {
            if let previous, previous.language == language, retracting || previous.vocabulary == vocabulary {
                return previous
            }
            return Sheet(language: language, vocabulary: vocabulary)
        }

        /// The next words. `before`: what stands before the cursor, or nothing if this box does not tell. `many`: it can hold several lines.
        public mutating func hear(_ text: String, before: String?, many: Bool = true) throws -> Change {
            let existing = before.map(Sheet.plain), scratch = Words.isScratch(text)
            let mine = !typed.isEmpty && (existing.map { $0.hasSuffix(Sheet.plain(String(typed.suffix(min(typed.count, 40))))) } ?? true)
            if scratch {
                guard !pieces.isEmpty, mine else { throw Trouble("I can only take back what I wrote last, where I wrote it") }
                pieces.removeLast(); return turn(many)
            }
            if !typed.isEmpty {
                var next = self
                next.pieces = Sheet.joined(pieces, text, foreign); let c = next.turn(many)
                if mine, !c.back.isEmpty || next.pieces.reduce(0, { $0 + $1.count }) < 1500 { self = next; return c }
                // The user wrote something themselves since then. What is new goes there, but nothing is changed behind their back.
                if !mine, !c.back.trimmed.isEmpty, Pat(#"\w"#).has(c.back) { throw Trouble("something else stands there now, so I changed nothing") }
            }
            typed = ""; had = language == .zh ? before : existing; pieces = [text]
            return turn(many)
        }

        private static func plain(_ t: String) -> String {
            t.replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n").replacingOccurrences(of: "\u{a0}", with: " ").replacingOccurrences(of: "“", with: "\"").replacingOccurrences(of: "”", with: "\"").replacingOccurrences(of: "’", with: "'")
        }
        private static func joined(_ all: [String], _ t: String, _ foreign: Bool) -> [String] {
            guard !foreign, let sign = alone[Words.joined(t)], var l = all.last else { return all + [t] }
            while let c = l.last, " .,".contains(c) { l.removeLast() }
            return all.dropLast() + [l, sign]
        }
        private mutating func turn(_ many: Bool) -> Change {
            let new = pieces.isEmpty ? "" : fit(many), a = Array(typed), b = Array(new)
            var n = 0
            while n < min(a.count, b.count), a[n] == b[n] { n += 1 }
            typed = new
            return Change(back: String(a[n...]), put: String(b[n...]))
        }
        // Speech can split a Chinese sentence anywhere, including before a
        // punctuation mark. Keep the spaces between Latin words and the
        // user's explicit line breaks. Never rewrite the text before the cursor.
        private static let compact = Rule(#"(?<=\p{Han}) +(?=\p{Han})|(?<=[\n，。！？；：、…“”‘’（）【】《》「」『』]) +| +(?=[\n，。！？；：、…“”‘’（）【】《》「」『』,.;:!?)])"#)
        private func mandarin(_ many: Bool) -> String {
            var text = pieces.joined(separator: " ")
            if !many { text = text.replacingOccurrences(of: #"\s*\n\s*"#, with: " ", options: .regularExpression) }
            let t = vocabulary.apply(Self.compact.replace(text, "").trimmingCharacters(in: .whitespaces), for: .zh)
            guard let left = had?.last, !left.isWhitespace, let right = t.first,
                  !"([{@#/".contains(left), !Self.compact.has("\(left) \(right)") else { return t }
            return " " + t
        }

        /// As it goes into this box: behind "I think we" it begins with a space and a small letter.
        private func fit(_ many: Bool) -> String {
            if language == .zh { return mandarin(many) }
            var whole = ""
            for p in pieces { whole += (whole.isEmpty || !foreign && alone.values.contains(p) ? "" : " ") + p }
            var t = foreign ? whole.replacingOccurrences(of: #" *\n *"#, with: "\n", options: .regularExpression).trimmingCharacters(in: CharacterSet(charactersIn: " ")) : Dictation.written(whole)
            if t.isEmpty { return "" }
            if !many { t = t.replacingOccurrences(of: #"\s*\n\s*"#, with: " ", options: .regularExpression).trimmed }
            guard let had else {
                if let language { t = vocabulary.apply(t, for: language) }
                return t.hasSuffix("\n") ? t : t + " "
            }          // nobody knows what stands there, so the space for the next words comes behind these
            let line = had.replacingOccurrences(of: " +$", with: "", options: .regularExpression), quotes = (had.components(separatedBy: "\n").last ?? "").filter { $0 == "\"" }.count
            let end = line.hasSuffix("\"") && quotes % 2 == 0 ? line.dropLast().last : line.last          // behind a quotation counts how that ended
            if let c = end, !".!?\n:\"…".contains(c), line.components(separatedBy: "\n").last?.trimmed != "-", let first = Pat(#"^[A-Za-z']+"#).find(t)?.all, starts.contains(first.lowercased()), !["i", "i'm"].contains(first.lowercased()) { t = first.lowercased() + t.part(first.long) }
            if let language { t = vocabulary.apply(t, for: language) }
            // One sentence in a box of one line, such as a search or a name, has no full stop.
            if !many, had.isEmpty, t.hasSuffix("."), Pat(#"[.!?](?=\s|$)"#).all(t).count == 1 { t.removeLast() }
            guard let c = had.last, !c.isWhitespace, !",.;:!?)…\n".contains(t.first!) else { return t }
            let opens = "([{‘/@#".contains(c) || c == "\"" && quotes % 2 == 1 || c == "'" && (had.count == 1 || had.dropLast().last == " ")
            return opens ? t : " " + t
        }
    }
}

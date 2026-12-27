import Foundation

// The mistakes in a letter that a program can prove: no model, no window. The same checks as in src/slips.py, and some more.
//
// A weekday against its date, a total against its lines, the name in the greeting against the people it goes to, "attached" against what is attached,
// and what was left to fill in. A false alarm costs more trust than a miss, so every check keeps quiet as soon as there is one sensible way to read the text
// in which it is right.

/// A pattern with named groups that says where it was found, in UTF-16 units, so that a text and its plain twin can be laid side by side.
final class RedPenRule: @unchecked Sendable {
    struct Hit {
        let result: NSTextCheckingResult, text: NSString, names: Set<String>
        var lo: Int { result.range.location }
        var hi: Int { result.range.location + result.range.length }
        var all: String { text.substring(with: result.range) }
        func range(_ name: String) -> NSRange? {
            guard names.contains(name) else { return nil }
            let r = result.range(withName: name)
            return r.location == NSNotFound ? nil : r
        }
        subscript(_ name: String) -> String? { range(name).map { text.substring(with: $0) } }
    }
    private let any: NSRegularExpression, whole: NSRegularExpression, names: Set<String>
    private static let name = try! NSRegularExpression(pattern: #"\(\?<([a-z][a-z0-9]*)>"#)

    init(_ pattern: String, _ options: NSRegularExpression.Options = []) {
        let o = options.union(.useUnixLineSeparators), p = pattern as NSString
        any = try! NSRegularExpression(pattern: pattern, options: o)
        whole = try! NSRegularExpression(pattern: "^(?:" + pattern + #")\z"#, options: o)
        names = Set(Self.name.matches(in: pattern, range: NSRange(location: 0, length: p.length)).map { p.substring(with: $0.range(at: 1)) })
    }
    private func hit(_ r: NSTextCheckingResult?, _ s: NSString) -> Hit? { r.map { Hit(result: $0, text: s, names: names) } }
    private static func full(_ s: NSString) -> NSRange { NSRange(location: 0, length: s.length) }
    func all(_ s: String) -> [Hit] { let n = s as NSString; return any.matches(in: s, range: Self.full(n)).map { Hit(result: $0, text: n, names: names) } }
    func find(_ s: String) -> Hit? { let n = s as NSString; return hit(any.firstMatch(in: s, range: Self.full(n)), n) }
    /// Only at the very beginning.
    func start(_ s: String) -> Hit? { let n = s as NSString; return hit(any.firstMatch(in: s, options: .anchored, range: Self.full(n)), n) }
    func full(_ s: String) -> Hit? { let n = s as NSString; return hit(whole.firstMatch(in: s, range: Self.full(n)), n) }
    func has(_ s: String) -> Bool { find(s) != nil }
    func replace(_ s: String, _ with: String) -> String { any.stringByReplacingMatches(in: s, range: Self.full(s as NSString), withTemplate: NSRegularExpression.escapedTemplate(for: with)) }
    func split(_ s: String) -> [String] {
        let n = s as NSString
        var out: [String] = [], at = 0
        for h in all(s) { out.append(n.substring(with: NSRange(location: at, length: h.lo - at))); at = h.hi }
        out.append(n.substring(from: at))
        return out
    }
}

/// A day as a number, so that no time zone and no calendar of the Mac has a say in it. 0 is Thursday, 1 January 1970.
struct RedPenDay: Equatable {
    let number: Int, year: Int, month: Int, day: Int
    /// Nothing for the 31st of April.
    init?(_ y: Int, _ m: Int, _ d: Int) {
        guard (1...12).contains(m), d >= 1, d <= Self.most(y, m) else { return nil }
        let a = m <= 2 ? y - 1 : y, era = a / 400, of = a - era * 400
        let through = (153 * (m > 2 ? m - 3 : m + 9) + 2) / 5 + d - 1
        year = y; month = m; day = d
        number = era * 146_097 + of * 365 + of / 4 - of / 100 + through - 719_468
    }
    static func most(_ y: Int, _ m: Int) -> Int { m == 2 ? (y % 4 == 0 && y % 100 != 0 || y % 400 == 0 ? 29 : 28) : [4, 6, 9, 11].contains(m) ? 30 : 31 }
    /// Monday is 0.
    var weekday: Int { Self.weekday(number) }
    static func weekday(_ n: Int) -> Int { ((n + 3) % 7 + 7) % 7 }
    func later(_ n: Int) -> RedPenDay {
        let z = number + n + 719_468, era = z / 146_097, e = z - era * 146_097
        let y = (e - e / 1460 + e / 36_524 - e / 146_096) / 365, t = e - (365 * y + y / 4 - y / 100), p = (5 * t + 2) / 153
        let m = p < 10 ? p + 3 : p - 9
        return RedPenDay(y + era * 400 + (m <= 2 ? 1 : 0), m, t - (153 * p + 2) / 5 + 1) ?? self
    }
    static func now() -> RedPenDay {
        let c = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: Date())
        return RedPenDay(c.year ?? 2026, c.month ?? 1, c.day ?? 1)!
    }
}

/// One mistake. `quote`: the wrong words as they stand there. `rank`: 0 is the worst.
struct RedPenSlip: Equatable { let kind: String, quote: String, at: Int, say: String, rank: Int }

/// What the user has written. `to`, `cc`: whom it goes to, as it stands there. `subject`: nothing if there is no such box. `mail`: is it one at all, and not a chat.
struct RedPenLetter {
    /// The user's own part, without the mail it answers. And the same in small letters without accents, every letter in its place.
    let text: String, low: String
    let thread: String, to: [String], cc: [String], subject: String?, files: Bool, mail: Bool
    /// All of it is here, and not only what shows.
    let whole: Bool

    init(_ all: String, to: [String] = [], cc: [String] = [], subject: String? = nil, files: Bool = false, mail: Bool? = nil, whole: Bool = true) {
        var t = all.precomposedStringWithCanonicalMapping.replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")
        for (a, b) in [("\u{200b}", " "), ("\u{feff}", " "), ("\u{2028}", "\n"), ("\u{2029}", "\n")] { t = t.replacingOccurrences(of: a, with: b) }
        thread = t
        if let cut = RedPen.quoted.find(Self.level(t)) { t = (t as NSString).substring(to: cut.lo) }
        text = RedPen.arrow.split(t).count > 1 ? t.components(separatedBy: "\n").map { RedPen.arrow.start($0) == nil ? $0 : String(repeating: " ", count: ($0 as NSString).length) }.joined(separator: "\n") : t
        low = Self.level(text)
        self.to = to; self.cc = cc; self.subject = subject; self.files = files; self.mail = mail ?? (subject != nil); self.whole = whole
    }

    static func level(_ s: String) -> String {
        var out: [UInt16] = []
        out.reserveCapacity(s.utf16.count)
        for u in s.unicodeScalars {
            switch u.value {
            case 0x41...0x5A: out.append(UInt16(u.value) + 32)
            case 0..<0x80: out.append(UInt16(u.value))
            case 0x2018, 0x2019, 0x2BC: out.append(0x27)
            case 0xA0, 0x202F, 0x2009: out.append(0x20)
            default:
                let own = Array(String(u).utf16)
                let bare = String(u).decomposedStringWithCanonicalMapping.unicodeScalars.first.map { Array(String($0).lowercased().utf16) } ?? own
                out += bare.count == own.count ? bare : own
            }
        }
        return String(decoding: out, as: UTF16.self)
    }

    func part(_ a: Int, _ b: Int) -> String { (text as NSString).substring(with: NSRange(location: a, length: max(0, b - a))) }
    func front(_ a: Int) -> String { (low as NSString).substring(to: a) }
    func back(_ b: Int) -> String { (low as NSString).substring(from: b) }
    /// The words around a place, in its own line.
    func line(_ a: Int, _ b: Int) -> String {
        let n = low as NSString
        let before = n.range(of: "\n", options: .backwards, range: NSRange(location: 0, length: a)), after = n.range(of: "\n", range: NSRange(location: b, length: n.length - b))
        let from = max(before.location == NSNotFound ? 0 : before.location + 1, a - 160), to = min(after.location == NSNotFound ? n.length : after.location, b + 160)
        return n.substring(with: NSRange(location: from, length: to - from))
    }
    /// These words without the dot or comma behind them, and with both brackets.
    func cut(_ a: Int, _ b: Int) -> String {
        var s = part(a, b)
        while let l = s.last, " .,".contains(l) { s.removeLast() }
        let end = a + (s as NSString).length
        return s.contains("(") && !s.contains(")") && end < (text as NSString).length && part(end, end + 1) == ")" ? s + ")" : s
    }
}

enum RedPen {
    // MARK: words

    static func either<S: Sequence>(_ words: S) -> String where S.Element == String { Set(words).sorted { ($1.count, $0) < ($0.count, $1) }.joined(separator: "|") }

    private static let fullDays: [String: Int] = {
        var out = ["sonnabend": 5]
        for (_, names) in RedPenWords.days {
            for (i, n) in names.split(separator: " ").enumerated() { let l = RedPenLetter.level(String(n)); out[l] = i; out[l.replacingOccurrences(of: "-feira", with: "")] = i }
        }
        return out
    }()
    private static let dayOf = fullDays.merging(["mon": 0, "tue": 1, "tues": 1, "wed": 2, "weds": 2, "thu": 3, "thur": 3, "thurs": 3, "fri": 4, "sat": 5, "sun": 6]) { a, _ in a }
    private static let monthOf: [String: Int] = {
        var out: [String: Int] = [:]
        for (_, names) in RedPenWords.months { for (i, n) in names.split(separator: " ").enumerated() { out[RedPenLetter.level(String(n))] = i + 1 } }
        return out.merging(["jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "okt": 10, "nov": 11, "dec": 12, "dez": 12, "setiembre": 9]) { _, b in b }
    }()
    /// Months only with a capital: "Friday 12 may be better".
    private static let verbs: Set<String> = ["may", "mar", "march"]
    private static func names(_ of: [(String, String)], _ code: String) -> [String] { (of.first { $0.0 == code }?.1 ?? of[0].1).split(separator: " ").map(String.init) }

    // MARK: patterns

    private static let whole = either(fullDays.keys)
    private static let w = #"\b(?<w>"# + either(dayOf.keys) + #")\b(?!')\.?"#, m = "(?<m>" + either(monthOf.keys) + #")\b\.?"#
    private static let gap = #"(?: ?[,(] ?| )(?:(?:on|the|den|dem|der|le|el|dia|il|a|em) )?"#
    private static let d = #"(?<d>\d{1,2})(?:st|nd|rd|th|er|[oa\u00ba\u00b0]\b|\.)?(?![\d%]|[:.,/]\d)"#
    private static let y = #"(?:,? (?:de |del |do )?(?<y>(?:19|20)\d\d)\b(?![.,]\d))?"#, of = " ?(?:of |de |di |d')?"
    private static let when: [RedPenRule] = [
        w + gap + d + of + m + y, w + gap + m + " " + d + y, #"(?<![\d.,:/-])"# + d + of + m + y + #",? \((?:an? )?"# + w + #"\)"#, #"\b"# + m + " " + d + y + #",? \((?:an? )?"# + w + #"\)"#,
        w + gap + #"(?<y>20\d\d)-(?<b>\d\d)-(?<a>\d\d)\b"#,
        w + gap + #"(?<a>\d{1,2})(?<s>[./])(?<b>\d{1,2})(?:\k<s>(?<y>20\d\d|\d\d)\b|(?<e>\.)(?!\d)|\b)(?![\d%:]| ?(?:day|price|hour|off|an?|of|cup|uhr|h)\b)"#,
    ].map { RedPenRule($0) }
    /// "Friday the 12th", without a month. Only in front of what follows a date: not "Friday the 3rd time" or "Friday, 5th Avenue".
    private static let bare = RedPenRule(w + gap + #"(?<d>\d{1,2})(?:st|nd|rd|th)\b(?= ?(?:[.,;:!?)\u2013-]|$|\n)| (?:at|from|to|until|till|and|or|if|is|for|with|we|i|in|works|would)\b)|"#
        + #"\b(?<w2>"# + whole + #"),? (?:den|dem|der) (?<d2>\d{1,2})\.(?! ?\d)|"#
        + #"\b(?<w3>"# + whole + #"),? (?:dia |le )?(?<d3>\d{1,2})(?= ?(?:[;!?)]|[.,](?!\d)|$|\n)| (?:a|as|a las|alle|dalle) \d)"#)
    private static let never: [RedPenRule] = [#"(?<![\d.,:/-])"# + d + of + m + y, #"\b(?:on|by|until|from|before|after) (?<at>)"# + m + " " + d + y + #"(?= ?(?:[.,;:!?)]|$|\n)| at\b)"#].map { RedPenRule($0) }
    private static let next: [String: Int] = ["today": 0, "heute": 0, "aujourd'hui": 0, "hoy": 0, "hoje": 0, "oggi": 0, "tomorrow": 1, "morgen": 1, "demain": 1, "manana": 1, "amanha": 1, "domani": 1]
    private static let soon = RedPenRule(#"\b(?<r>"# + either(next.keys) + #")(?: ?\((?<w1>"# + whole + #")\)|, (?<w2>"# + whole + ")(?=,)| (?<w3>" + whole + #")\b(?!'|-)(?= (?:at|um) |[.,!?)]|$|\n))|\b(?<w4>"#
        + whole + #") \((?<r2>"# + either(next.keys) + #")\)"#)
    private static let choice = RedPenRule(#"\b(?:not|nor|or|if|either|can't|cannot|and|nicht|oder|ou|ni|o|e|y|et|und) $|, $"#)
    private static let orElse = RedPenRule(",? ?(?:(?:or|and|oder|und|ou|et|o|y|e) |(?:" + whole + #")\b)"#)
    private static let ahead = RedPenRule(#"\b(?:will|won't|let's|shall|next|upcoming|due|deadline|until|join|confirm|book|see you|looking forward|are you|plan\w*|werden|wird|treffen|bis|sehen uns|prochain|rendez-vous|proximo|nos vemos|quedamos|vemo-nos|prossimo|ci vediamo)\b|'ll\b"#)
    private static let behind = RedPenRule(#"\b(?:was|were|had|did|last|ago|since|met|sent|held|took|received|paid|bought|ordered|dated|war|waren|hatte|hatten|letzte\w*|vom|dernier|passe|etait|pasado|fue|passado|foi|scorso|era)\b"#)
    private static let clock = RedPenRule(#" \d\d:\d\d:\d\d"#), longYear = RedPenRule(#" \d{3,4}\b"#), years = RedPenRule(#"\b(?:19|20)\d\d\b"#), plainMonths = RedPenRule(#"\b(?<m>"# + either(monthOf.keys.filter { !verbs.contains($0) }) + #")\b"#)

    private static let hello = RedPenRule(#"\s*["'*_]*(?:hi|hello|hey|dear|good (?:morning|afternoon|evening|day)|hallo|liebe[rs]?|sehr geehrte[rs]?|guten (?:tag|morgen|abend)|moin|bonjour|bonsoir|salut|chere?s?|hola|buen(?:os|as) (?:dias|tardes|noches)|estimad[oa]s?|querid[oa]s?|ola|oi|bom dia|boa tarde|boa noite|car[oa]|prezad[oa]|ciao|gentile|buongiorno|buonasera|egregio),? (?=[a-z])"#)
    private static let big = #"[^\W\d_a-z\u00df-\u00f6\u00f8-\u00ff][\w'\u2019.-]*"#
    private static let called = RedPenRule(big + "(?:(?: | and | & | und | et | y | e )" + big + #"){0,5}(?! ?(?:here|from|and|und)\b)|[a-z]+(?=,|\n|$)"#)
    private static let around = RedPenRule(#"\b(?:to|cc|bcc|recipients?|from|remove|delete|add|press|contacts?|an|von|entfernen|para|de|quitar|remover|rimuovi|supprimer|empfänger|selected|expand|address)\b|[<>()\[\]"']"#, .caseInsensitive)
    private static let address = RedPenRule(#"[\w.+'-]+@[\w.-]+"#), addressed = RedPenRule(#"\S+@\S+"#), between = RedPenRule(#"[;\n]|,(?= ?\S+@)|(?<=>),"#), noLetter = RedPenRule("[^a-z]+")

    private static let num = #"(?:\d{1,3}(?:[ \u00a0\u202f.,'\u2019]\d{3}){1,5}|\d{1,15})(?:[.,]\d{1,2})?(?!\d)"#
    private static let cur = #"(?:[$\u20ac\u00a3\u00a5\u20b9]|\b(?:usd|eur|gbp|chf|euros?|dollars?|pounds?|francs?|franken|bucks|reais)\b)"#
    private static let number = RedPenRule(num), money = RedPenRule(cur), gaps = RedPenRule(#"[ \u00a0\u202f]"#), letter = RedPenRule("[a-z]"), words = RedPenRule("[a-z]+")
    private static let alone = RedPenRule(#"(?<![\w.,])"# + num)
    private static let ends = RedPenRule(#"(?<dash>(?<= )[-\u2212](?=[\d$\u20ac\u00a3]))?(?<c>"# + cur + #")? ?(?<![\d:/.,])(?<n>"# + num + ") ?(?<u>%|" + cur + ")?[ .;,]*$")
    private static let total = RedPenRule(#"[^\w\d]*(?:(?:grand|overall|all in all|in|the) )*(?<sub>sub-?|zwischen|sous-)?(?:total|gesamt(?:summe|betrag|preis)?|summe|insgesamt|somme|suma|soma|totale|somma)\b(?! (?:number|von|of|de)\b)"#)
    /// "Total last month" and "total budget" are another thing than the lines above.
    private static let also = RedPenRule(#"[\W_]*(?:(?:costs?|amount|price|sum|hours|value|to pay|payable|for|all|the|in|kosten|betrag|preis|stunden|a pagar|a payer|da pagare|generale?|general|geral|"# + cur + #")\b[\W_]*)*"#)
    private static let rough = RedPenRule(#"\b(?:tax\w*|vat|mwst|ust|iva|tva|incl\w*|excl\w*|inkl\w*|zzgl|net|netto|gross|brutto|plus|approx\w*|about|around|roughly|circa|ca|rund|etwa|environ|unos|cerca|avg|average|before|after|left|remaining|due|rounded|so far|bisher)\b|[~\u2248]"#)
    private static let less = RedPenRule(#"\b(?:discount|less|minus|credit|deposit|refund|voucher|coupon|paid|rabatt|abzug|gutschein|anzahlung|gutschrift|remise|descuento|desconto|sconto)\b"#)
    private static let times = #"[x\u00d7*]|(?<= )(?:times|mal)(?= )"#, at = "@|(?<= )(?:at|a|je|zu)(?= )", plus = #"\+|(?<= )plus(?= )"#, minus = #"(?<= )[-\u2212\u2013](?= )"#
    private static let sign = RedPenRule("(?<by>\(times))|(?<at>\(at))|(?<plus>\(plus))|(?<minus>\(minus))"), noUnit = RedPenRule("\(cur)|\(times)|\(at)|\(plus)|\(minus)")
    private static let unit = "(?: ?(?:" + cur + #"|(?!(?:times|mal|plus|at|a|je|zu|x)\b)[a-z]{1,12}\b))?"#
    private static let sum = RedPenRule(#"(?<![\w.,/:-])(?<x>"# + cur + "? ?" + num + unit + "(?: ?(?:\(times)|\(at)|\(plus)|\(minus)) ?(?:" + cur + " ?)?" + num + unit + #"){1,8}) ?(?<e>=|\b(?:is|are|makes|equals|ist|sind|macht|font|son|sao|fanno)\b) ?(?<r>"#
        + cur + "? ?" + num + ")(?<u> ?(?:" + cur + #"|%|[a-z]{1,12}\b))?(?! ?[x\u00d7*+/=]| ?[-\u2212] ?\d)"#)
    private static let share = RedPenRule(#"(?<![\w.,])(?<p>\d+(?:[.,]\d+)?) ?(?:%|percent|prozent) (?:of|von|de|di) (?:"# + cur + ")? ?(?<n>" + num + ") ?(?:" + cur + " )?(?:=|is|are|ist|sind|son|sao|est|e) (?<r>" + cur + "? ?" + num + ")(?! ?%)")
    private static let ones = Dictionary(uniqueKeysWithValues: "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(separator: " ").enumerated().map { (String($1), $0) })
    private static let tens = Dictionary(uniqueKeysWithValues: "twenty thirty forty fifty sixty seventy eighty ninety".split(separator: " ").enumerated().map { (String($1), 10 * $0 + 20) })
    private static let spelled: RedPenRule = {
        let n = either(Array(ones.keys) + Array(tens.keys))
        return RedPenRule(#"\b(?<w>(?:"# + n + ")(?:[ -](?:and |a )?(?:" + n + #"|hundred|thousand)){0,12}) \((?<n>\d[\d,]*)\)"#)
    }()
    private static let lastWord = RedPenRule(#"(?<x>\w+) $"#), aYear = RedPenRule(#"(?:19|20)\d\d"#)

    private static let twice = RedPenRule(#"\b(?<a>the|an?|and|of|for|with|my|your|our|from|und|mit|von|fur|eine|ist|et|les|une?|avec|el|los|con|para|una|il|di|per|com|uma) (?<b>\1)\b"#)
    private static let twiceEnglish = RedPenRule(#"\b(?<a>we|or|if|they) (?<b>\1)\b"#)
    private static let blank = RedPenRule(#"(?<![\w\])`])\[ ?(?:(?:your|insert|enter) [^\]\n]{1,40}|(?:(?:recipient|first|last|full|company|client|customer|contact|product|project|sender|hiring manager)(?:'s)? )?(?:name|date|address|amount|company)|recipient|client|customer|"#
        + #"(?:(?:dein|ihr)e? |vor|nach|firmen)?name|datum|firma|x{2,}|tbd|to ?do|nombre|nome|nom|data|fecha) ?\](?!\()|\{\{[\w .-]{1,40}\}\}|<(?:your |first |last |full |recipient |company )?name>|lorem ipsum"#, .caseInsensitive)
    /// In capitals, and not "my TODO list".
    private static let toDo = RedPenRule(#"(?<![\w/#.-])(?:TODO|FIXME)(?=:| ?[)\]]|\s*$|\s*\n)"#)
    private static let typed = RedPenRule(#"[\w.+-]+@(?:(?:g(?:mial|mai|mal|amil|nail|mil)|h(?:otmial|otmal|otmai|otnail)|outl(?:ok|oook|uk)|y(?:aho|hoo|ahooo)|icl(?:uod|oud))(?:\.(?:com|de|net))?|(?:gmail|yahoo|hotmail|outlook|icloud)\.(?:con|co|cmo|comm|ocm|cim|vom))"#, .caseInsensitive)

    private static let document = RedPenRule(#"\b(?:files?|documents?|docs?|reports?|invoices?|contracts?|cv|resume|pdfs?|photos?|pictures?|images?|screenshots?|forms?|slides|deck|presentation|spreadsheet|sheet|lists?|copy|copies|agenda|notes|drafts?|receipts?|quote|offer|letter|plans?|statement|summary|details|logos?|designs?|proposal|tickets?|schedule|minutes|recording|video|transcript|scans?|attachments?)\b"#)
    private static let attached = RedPenRule(#"\battached\b(?!-)(?! to (?!(?:this|the) (?:e-?mail|mail|message)\b))|\b(?:see|find|in|check|open|review|with) (?:the |my |this )?attachments?\b|\battachments? (?:is|are|has|have|contains?|shows?|below)\b|\benclosed (?:is|are|please|you|the)\b|"#
        + #"\b(?:im|als) anhang\b|\banbei\b|\bangehangt\b|\bbeigefugt|\bin der anlage\b|\bci-jointe?s?\b|\ben (?:piece jointe|pj)\b|\bj'ai joint\b|\badjunto (?:te|le|el|la|los|las|encontraras|encontrara)\b|\b(?:te|le|os) adjunto\b|\b(?:archivo|documento|factura|informe) adjunt[oa]\b|\ben (?:el )?(?:archivo )?adjunto\b|"#
        + #"\bem anexo\b|\bseguem? (?:em )?anex[oa]s?\b|\banexei\b|\bin allegato\b|\ballego\b|\bho allegato\b"#)
    private static let sent = RedPenRule(#"(?:find|see|check|review|have a look at|take a look at)\b(?: \w+){0,4} $|\b(?:i|we)(?:'ve| have)(?: also| just)? $|^\W*$"#)
    private static let none = RedPenRule(#"\b(?:not|no|never|nothing|without|\w+n't|cannot|forgot|if|strings|emotionally|kein\w*|nicht|ohne|pas|sans|sin|nao|sem|senza|non)\b"#)
    private static let others = RedPenRule(#"(?:\b(?:you|he|she|they|tu|vous|du|sie|voce)(?:'ve| have| had| also| just| hast| haben| has| avez)* |\b(?:your|his|her|their|dein\w*|ihr\w*|euer\w*|votre|ton|tu|su|seu|sua|tuo|suo) (?:\w+ )?|\bthank(?:s| you)(?: so much| a lot)? for (?:the |this )?|\b(?:i|we)(?:'ve| have)? (?:got|received|read|saw|opened|signed) (?:the )?)$"#)
    private static let earlier = RedPenRule(#"\b(?:you sent|resend|(?:from|by) you|too (?:big|large)|yesterday|last|earlier|previous|gestern|hier|ayer|ontem|ieri)\b|https?:|www\."#)
    private static let stops = RedPenRule(#"\n|[.!?](?:\s|$)"#)
    static let quoted = RedPenRule(#"^(?:on .{5,200}\bwrote ?:|am .{5,150}\bschrieb\b.{0,120}:|le .{5,150}\ba ecrit ?:|el .{5,150}\bescribio ?:|em .{5,150}\bescreveu ?:|il .{5,150}\bha scritto ?:|-{2,} ?(?:original message|forwarded message|ursprungliche nachricht|weitergeleitete nachricht|message d'origine|mensaje original|mensagem original|messaggio originale).*|begin forwarded message:|_{10,}|(?:from|von|de|da): .+\n(?:sent|date|to|gesendet|datum|an|envoye|enviado|para|data|inviato|a): .+) *$"#, .anchorsMatchLines)
    static let arrow = RedPenRule("^ ?>", .anchorsMatchLines)

    // MARK: numbers

    /// 1,200.50 and 1.200,50 and 1 200 are what they look like.
    static func value(_ text: String) -> Double {
        let t = text.filter { $0.isASCII && ($0.isNumber || $0 == "." || $0 == ",") }.trimmingCharacters(in: CharacterSet(charactersIn: ".,"))
        let bare = { (s: Substring) in String(s.filter(\.isNumber)) }
        if let i = t.lastIndex(where: { !$0.isNumber }), (1...2).contains(t.distance(from: i, to: t.endIndex) - 1) { return Double((bare(t[..<i]).isEmpty ? "0" : bare(t[..<i])) + "." + bare(t[t.index(after: i)...])) ?? 0 }
        return Double(bare(t[...])) ?? 0
    }
    private static let cents = RedPenRule(#"[.,](?<x>\d{1,2})$"#), twoCents = RedPenRule(#"[.,]\d\d$"#), comma = RedPenRule(#",\d{1,2}$|\.\d{3}(?!\d)"#), thousands = RedPenRule(#"\d(?<x>[ \u00a0\u202f.,'\u2019])\d{3}"#)
    private static func odd(_ x: Double) -> Bool { abs(x - x.rounded()) > 0.004 }
    /// A number the way the user wrote the one it replaces: "$1,200" and "1.200,50 €".
    static func written(_ x: Double, _ like: String) -> String {
        guard let m = number.find(like) else { return String(x) }
        let gap = thousands.find(m.all)?["x"] ?? "", point = comma.has(m.all) ? "," : "."
        let p = String(format: "%.\(odd(x) || twoCents.has(m.all) ? 2 : 0)f", abs(x)).components(separatedBy: ".")
        var front = ""
        for (i, c) in p[0].enumerated() { if i > 0, (p[0].count - i) % 3 == 0 { front += gap }; front.append(c) }
        let n = like as NSString
        return (n.substring(to: m.lo) + (x < 0 ? "-" : "") + front + (p.count > 1 ? point + p[1] : "") + n.substring(from: m.hi)).trimmingCharacters(in: .whitespaces)
    }
    /// Is it the right number, as far as it was written out?
    private static func close(_ real: Double, _ said: String) -> Bool {
        let digits = number.find(said).flatMap { cents.find($0.all)?["x"] }?.count ?? 0
        return abs(real - value(said)) <= 0.5 / pow(10, Double(digits)) + 1e-6
    }

    // MARK: dates

    /// Which of the languages it is written in, as far as the smallest words tell.
    static func language(_ low: String) -> String {
        var count: [String: Double] = [:]
        for h in words.all(low) { count[h.all, default: 0] += 1 }
        var best = "en", most = -1.0
        for (code, small) in RedPenWords.small {
            let n = small.split(separator: " ").reduce(code == "en" ? 0.5 : 0) { $0 + (count[String($1)] ?? 0) }
            if n > most { best = code; most = n }
        }
        return best
    }

    typealias Way = (last: [RedPenDay], soon: [RedPenDay])
    /// The last and the next time this day of the year comes, each in a list, because the 31st of April never does.
    private static func near(_ d: Int, _ m: Int, _ today: RedPenDay) -> Way {
        let all = (today.year - 5...today.year + 5).compactMap { RedPenDay($0, m, d) }
        return (Array(all.filter { $0.number < today.number }.suffix(1)), Array(all.filter { $0.number >= today.number }.prefix(1)))
    }

    private static func dates(_ l: RedPenLetter, _ today: RedPenDay, _ code: String) -> [RedPenSlip] {
        var out: [RedPenSlip] = [], seen: [(Int, Int)] = []
        let low = l.low, named = Set(plainMonths.all(RedPenLetter.level((l.subject ?? "") + " " + l.thread)).compactMap { monthOf[$0.all] })
        func taken(_ a: Int, _ b: Int) -> Bool { seen.contains { $0.0 < b && a < $0.1 } }
        func capital(_ h: RedPenRule.Hit) -> Bool {
            guard let r = h.range("m"), let name = h["m"], verbs.contains(name) else { return true }
            return l.part(r.location, r.location + 1).first?.isUppercase == true
        }
        /// The real day, only if no way to read the date fits.
        func judge(_ want: Int, _ ways: [Way], _ a: Int, _ b: Int) -> RedPenDay? {
            let said = l.line(a, b), comes = ahead.has(said), gone = behind.has(said)
            var real: [RedPenDay] = []
            for (last, soon) in ways {
                let fresh = last.filter { today.number - $0.number <= 60 }
                if (soon + fresh).contains(where: { $0.weekday == want }) || (gone || !comes) && last.contains(where: { $0.weekday == want }) { return nil }
                let past = gone ? (comes ? fresh : last) : []
                real += !past.isEmpty ? past : !soon.isEmpty ? soon : last
            }
            return real.first
        }
        func told(_ day: Int, _ a: Int, _ b: Int) -> RedPenSlip {
            let quote = l.cut(a, b)
            return RedPenSlip(kind: "day", quote: quote, at: a, say: "You wrote \(quote), but that day is a \(names(RedPenWords.days, code)[day]).", rank: 4)
        }
        for rule in when {
            for h in rule.all(low) {
                let a = h.lo, b = h.hi, rest = l.back(b)
                guard let want = h["w"].flatMap({ dayOf[$0] }), !taken(a, b), capital(h), clock.start(rest) == nil else { continue }        // a line of a program's log
                var ways: [(d: Int, m: Int)]
                if let name = h["m"], let mo = monthOf[name], let d = h["d"].flatMap(Int.init) { ways = [(d, mo)] } else {
                    guard let x = h["a"].flatMap(Int.init), let z = h["b"].flatMap(Int.init) else { continue }
                    if x == 24 && z == 7 || x == 9 && z == 5 || h["s"] == "." && h["e"] == nil && h["y"] == nil { continue }         // around the clock, nine to five; half past ten
                    ways = h["s"] == "/" ? [(x, z), (z, x)] : [(x, z)]
                }
                seen.append((a, b))
                ways = ways.filter { RedPenDay(2024, $0.m, $0.d) != nil }
                var real: RedPenDay?
                if let y = h["y"], let n = Int(y) {
                    let found = ways.compactMap { RedPenDay(y.count == 2 ? n + 2000 : n, $0.m, $0.d) }
                    real = found.contains { $0.weekday == want } ? nil : found.first
                } else if longYear.start(rest) != nil { continue }              // in the year 1307
                else {                                                          // "in 2019 we met on Friday, 14 June"
                    let then = years.all(l.line(a, b)).compactMap { Int($0.all) }.flatMap { y in ways.compactMap { RedPenDay(y, $0.m, $0.d) } }
                    real = then.contains { $0.weekday == want } ? nil : judge(want, ways.map { near($0.d, $0.m, today) }, a, b)
                }
                if let real { out.append(told(real.weekday, a, b)) }
            }
        }
        for h in bare.all(low) {
            let a = h.lo, b = h.hi
            guard let want = (h["w"] ?? h["w2"] ?? h["w3"]).flatMap({ dayOf[$0] }), let d = (h["d"] ?? h["d2"] ?? h["d3"]).flatMap(Int.init), !taken(a, b), (1...31).contains(d), !(want == 4 && d == 13) else { continue }     // Friday the 13th is a thing of its own
            seen.append((a, b))
            let days = (-62...62).map { today.later($0) }.filter { $0.day == d }
            let close: Way = (Array(days.filter { $0.number < today.number }.suffix(1)), Array(days.filter { $0.number >= today.number }.prefix(1)))
            let ways = [close] + named.sorted().filter { d <= RedPenDay.most(2024, $0) }.map { near(d, $0, today) }
            if let real = judge(want, ways, a, b) { out.append(told(real.weekday, a, b)) }
        }
        for rule in never {
            for h in rule.all(low) {
                guard let d = h["d"].flatMap(Int.init), let mo = h["m"].flatMap({ monthOf[$0] }), capital(h) else { continue }
                if d > RedPenDay.most(h["y"].flatMap(Int.init) ?? 2024, mo), d <= 31 {
                    let a = h.range("at")?.location ?? h.lo, quote = l.cut(a, h.hi)
                    out.append(RedPenSlip(kind: "day", quote: quote, at: a, say: "The day \(quote) does not exist.", rank: 4))
                }
            }
        }
        for h in soon.all(low) {
            guard let n = (h["r"] ?? h["r2"]).flatMap({ next[$0] }), let want = (h["w1"] ?? h["w2"] ?? h["w3"] ?? h["w4"]).flatMap({ dayOf[$0] }) else { continue }
            let real = today.later(n).weekday
            if real == want || choice.has(l.front(h.lo)) || (h["w2"] ?? h["w3"]) != nil && orElse.start(l.back(h.hi)) != nil { continue }             // "tomorrow, Friday or Monday" are three days
            out.append(told(real, h.lo, h.hi))
        }
        return out
    }

    // MARK: sums

    /// Its lines with where they begin. The cells of a table come one by one: what it is, then how much. Those belong together.
    private static func lines(_ low: String) -> [(Int, String)] {
        var out: [(Int, String)] = [], at = 0
        let n = low as NSString
        for line in low.components(separatedBy: "\n") {
            let long = (line as NSString).length, bare = line.trimmingCharacters(in: .whitespaces)
            if ends.start(bare) != nil, let old = out.last, ends.find(old.1) == nil, letter.has(old.1), old.1.count < 60 {
                out[out.count - 1].1 = n.substring(with: NSRange(location: old.0, length: at + long - old.0))
            } else if !bare.isEmpty { out.append((at, line)) }
            at += long + 1
        }
        return out
    }

    private static func totals(_ l: RedPenLetter) -> [RedPenSlip] {
        var out: [RedPenSlip] = [], tried = 0
        let rows = lines(l.low)
        /// "Q1 100" and "3 160": a thousand, or a number behind another one.
        func both(_ n: String) -> Set<Double> { [value(n), value(gaps.split(n).last ?? n)] }
        func near(_ x: Double, _ slack: Double = 0.051) -> Bool { abs(x) < slack }
        for (n, (a, line)) in rows.enumerated() {
            guard let head = total.start(line), let last = ends.find(line), let lastN = last["n"], last["dash"] == nil, last.lo >= head.hi else { continue }
            guard also.full((line as NSString).substring(with: NSRange(location: head.hi, length: last.lo - head.hi))) != nil else { continue }
            tried += 1
            if tried > 50 { return out }                    // a whole report, and not a letter
            let want = value(lastN), wants = both(lastN)
            var kinds = Set([last["c"] ?? last["u"]].compactMap { $0 }), reach: Set<Double> = [0], sum = 0.0, items = 0, amount = 0.0, unsure = wants.count > 1, fits = false          // reach: every sum the lines can make, read one way or another
            for (_, row) in rows[max(0, n - 40)..<n].reversed() {
                let x = ends.find(row), old = total.start(row), nr = row as NSString
                guard let x, let xn = x["n"], row.count <= 90, letter.has(nr.substring(to: x.lo)) else {
                    let more = number.all(row).map { value($0.all) }                    // a heading, most likely. A number in it may still be an item
                    unsure = unsure || !more.isEmpty && row.split(separator: " ").count < 7             // a whole sentence is no item
                    fits = fits || more.contains { near(want - sum - $0) } || !more.isEmpty && money.has(row)
                    break
                }
                if let old {
                    let mid = x.lo > old.hi ? nr.substring(with: NSRange(location: old.hi, length: x.lo - old.hi)) : ""
                    if old["sub"] != nil || mid.trimmingCharacters(in: CharacterSet(charactersIn: " :.-=\n\t")).isEmpty {
                        let v = both(xn)
                        fits = fits || reach.contains { s in wants.contains { w in v.contains { near(w - $0 - s) } } }
                        if old["sub"] == nil { break }                                  // the total of another list
                        continue
                    }
                }
                amount = value(xn)
                let rest = alone.all(nr.substring(to: x.lo)).map { value($0.all) }, minus = less.has(row) || x["dash"] != nil, own = both(xn)
                var ways = own
                for v in own { for q in rest where q <= 1000 { ways.insert(v * q) } }
                if minus { ways.insert(-amount) }
                items += 1; sum += amount; unsure = unsure || !rest.isEmpty || minus || own.count > 1
                if let k = x["c"] ?? x["u"] { kinds.insert(k) }
                reach = Set(reach.flatMap { s in ways.map { ((s + $0) * 100).rounded() / 100 } })
                fits = fits || reach.count > 3000                                       // a long list with quantities: too many ways to read it to be sure of anything
                if fits { break }
                let slack = kinds.contains("%") ? Double(items) * 0.5 + 0.01 : odd(sum) && !odd(want) ? 1 : 0.051             // a total without cents under prices with cents is rounded
                fits = items > 1 && reach.contains { s in wants.contains { near($0 - s, slack) } }
            }
            if fits || items < 2 || kinds.count > 1 || near(2 * amount - sum - want) { continue }          // what came in, less all that went out
            let said = l.part(a + last.lo, a + last.hi).trimmingCharacters(in: CharacterSet(charactersIn: " .;,\n"))
            out.append(RedPenSlip(kind: "sum", quote: said, at: a + last.lo, say: unsure ? "The total \(said) does not fit the numbers above it." : "The total says \(said), but it adds up to \(written(sum, said)).", rank: 3))
        }
        return out
    }

    private static let scaled: Set<String> = ["k", "m", "bn", "million", "thousand", "hundred"], fill: Set<String> = ["in", "total", "and", "so", "for", "per"]
    private static func sums(_ l: RedPenLetter) -> [RedPenSlip] {
        var out: [RedPenSlip] = []
        let n = l.text as NSString
        func about(_ h: RedPenRule.Hit) -> Bool {
            let before = l.front(h.lo) as NSString, nl = before.range(of: "\n", options: .backwards)
            return rough.has(before.substring(from: max(nl.location == NSNotFound ? 0 : nl.location + 1, h.lo - 15)))
        }
        func wrong(_ a: Int, _ b: Int, _ left: String, _ real: Double, _ r: NSRange) -> RedPenSlip {
            let said = n.substring(with: r).trimmingCharacters(in: .whitespaces)
            return RedPenSlip(kind: "sum", quote: l.part(a, b), at: a, say: "The sum \(left.trimmingCharacters(in: .whitespaces)) makes \(written(real, said)), not \(said).", rank: 3)
        }
        for h in sum.all(l.low) {
            guard let x = h["x"], let xr = h.range("x"), let r = h.range("r"), let said = h["r"] else { continue }
            let between = number.split(x), numbers = number.all(x).map { value($0.all) }
            guard numbers.count > 1, between.count == numbers.count + 1 else { continue }
            let signs: [String?] = between[1..<numbers.count].map { p in sign.all(p).last.flatMap { s in ["by", "at", "plus", "minus"].first { s.range($0) != nil } } }
            let units = { (s: String) in Set(words.all(noUnit.replace(s, " ")).map(\.all)) }
            let have = units(between.joined()), unit = units(h["u"] ?? "")
            let front = l.front(h.lo).trimmingCharacters(in: CharacterSet(charactersIn: " "))
            if front.last.map({ "x×*+-=/(^−".contains($0) }) == true || signs.contains(nil) || h.all.contains("%") || h["e"] != "=" && !Set(signs).isSubset(of: ["by", "plus"]) { continue }
            if !have.isEmpty && !unit.subtracting(have).subtracting(fill).isEmpty || !have.union(unit).isDisjoint(with: scaled) || about(h) { continue }          // 2 x 30 min = 1 hour
            var real = 0.0, product = numbers[0], way = 1.0
            for (s, v) in zip(signs, numbers.dropFirst()) {
                if s == "by" || s == "at" { product *= v } else { real += way * product; product = v; way = s == "minus" ? -1 : 1 }
            }
            real += way * product
            if close(real, said) || !unit.isEmpty && !(0.2 * real < value(said) && value(said) < 5 * real) { continue }             // 1920 x 1080 = 2 MP
            let a = h.lo + x.prefix { $0 == " " }.count
            out.append(wrong(a, r.location + r.length, l.part(a, xr.location + xr.length), real, r))
        }
        for h in share.all(l.low) {
            guard let p = h["p"], let of = h["n"], let nr = h.range("n"), let said = h["r"], let r = h.range("r") else { continue }
            let real = (Double(p.replacingOccurrences(of: ",", with: ".")) ?? 0) * value(of) / 100
            if !close(real, said), !about(h) { out.append(wrong(h.lo, r.location + r.length, l.part(h.lo, nr.location + nr.length), real, r)) }
        }
        for h in spelled.all(l.low) {
            guard let w = h["w"], let wr = h.range("w"), let digits = h["n"], let says = Int(digits.replacingOccurrences(of: ",", with: "")) else { continue }
            var n = 0, held = 0
            for x in words.all(w).map(\.all) {
                held = x == "hundred" ? max(1, held) * 100 : held + (ones[x] ?? tens[x] ?? 0)
                if held > 1_000_000 { break }                // no number at all
                if x == "thousand" { n += max(1, held) * 1000; held = 0 }
            }
            let what = lastWord.find(String(l.front(h.lo).suffix(20)))?["x"] ?? ""
            if n + held == says || aYear.full(digits) != nil || RedPenWords.numbered.contains(what) { continue }
            out.append(RedPenSlip(kind: "sum", quote: l.part(h.lo, h.hi), at: h.lo, say: "You wrote \(l.part(wr.location, wr.location + wr.length)), but the number says \(digits).", rank: 3))
        }
        return out
    }

    // MARK: whom it goes to, and what goes with it

    /// Those it goes to, each as how it stands there and the parts of the name. No parts: it could be anybody, such as info@.
    static func people(_ rows: [String]) -> [(shown: String, names: [String])] {
        func parts(_ s: String) -> [String] { noLetter.split(RedPenLetter.level(s)).filter { $0.count > 1 } }
        return rows.flatMap { between.split($0) }.compactMap { (one: String) -> (shown: String, names: [String])? in
            let mail = address.find(one)?.all, shown = around.replace(addressed.replace(one, " "), " ").flat.trimmingCharacters(in: CharacterSet(charactersIn: " ,"))
            guard !shown.isEmpty || mail != nil else { return nil }
            let name = shown.isEmpty ? mail ?? "" : shown
            let all = parts(shown) + (mail.map { parts($0.components(separatedBy: "@")[0]) } ?? [])
            // What they are called by: "s.martin" and "Zsuzsanna Simon" tell nothing about it.
            let first = words.all(RedPenLetter.level(name)).map(\.all), by = shown.contains(",") ? first : Array(first.prefix(1))
            let sure = by.contains { RedPenWords.names.contains($0) } && Set(all).isDisjoint(with: RedPenWords.nobody)
            return (name, sure ? all : [])
        }
    }

    /// "Hi Tom" in a mail to Tim Baker. Nothing when it is right, or when nobody can tell.
    private static func greeting(_ l: RedPenLetter) -> RedPenSlip? {
        guard !l.to.isEmpty, let h = hello.start(l.low), let name = called.start((l.text as NSString).substring(from: h.hi)) else { return nil }
        let folk = people(l.to + l.cc), said = noLetter.split(RedPenLetter.level(name.all)).filter { $0.count > 1 && !RedPenWords.titles.contains($0) }
        guard let first = said.first, RedPenWords.names.contains(first), !folk.isEmpty, folk.allSatisfy({ !$0.names.isEmpty }) else { return nil }
        func kin(_ x: String, _ y: String) -> Bool { x == y || y.hasPrefix(x) || min(x.count, y.count) > 2 && x.hasPrefix(y) || RedPenWords.nicks.contains { $0.contains(x) && $0.contains(y) } }
        if said.contains(where: { p in folk.contains { $0.names.contains { kin(p, $0) || p.count > 2 && $0.contains(p) } } }) { return nil }
        return RedPenSlip(kind: "name", quote: name.all, at: h.hi, say: "It starts with \(l.part(0, h.hi + name.hi).flat), but it goes to \(folk[0].shown.cut(60)).", rank: 0)
    }

    /// The first words that say something is attached, if they do.
    private static func missing(_ l: RedPenLetter) -> RedPenSlip? {
        for h in attached.all(l.low) {
            let before = l.front(h.lo), front = stops.split(before).last ?? before, back = stops.split(l.back(h.hi)).first ?? ""
            if none.has(front.split(separator: " ").suffix(6).joined(separator: " ")) || others.has(front) || earlier.has(front + h.all + back) { continue }
            if h.all == "attached", !sent.has(front), !document.has(front + back) { continue }
            return RedPenSlip(kind: "file", quote: l.part(h.lo, h.hi), at: h.lo, say: "You mention an attachment, but I see none in this window.", rank: 1)
        }
        return nil
    }

    /// What was left to fill in, a word that stands there twice, an address that cannot be right, no subject.
    private static func small(_ l: RedPenLetter, _ code: String) -> [RedPenSlip] {
        var out: [RedPenSlip] = []
        for text in [l.text, l.subject ?? ""] {
            for h in blank.all(text) { out.append(RedPenSlip(kind: "blank", quote: h.all, at: h.lo, say: "“\(h.all.trimmingCharacters(in: CharacterSet(charactersIn: "[]{}<> ")))” still has to be filled in.", rank: 0)) }
            for h in toDo.all(text) { out.append(RedPenSlip(kind: "blank", quote: h.all, at: h.lo, say: "There is still a \(h.all) in it.", rank: 0)) }
        }
        for h in twice.all(l.low) + (code == "en" ? twiceEnglish.all(l.low) : []) {
            guard let a = h.range("a"), let b = h.range("b") else { continue }
            let x = l.part(a.location, a.location + a.length), y = l.part(b.location, b.location + b.length)
            if y.first?.isLowercase == true, x.lowercased() == y { out.append(RedPenSlip(kind: "twice", quote: l.part(h.lo, h.hi), at: h.lo, say: "The word “\(y)” stands there twice.", rank: 6)) }           // "il a à faire" is fine
        }
        for h in (l.to + l.cc).flatMap({ address.all($0) }) where typed.full(h.all) != nil { out.append(RedPenSlip(kind: "address", quote: h.all, at: 0, say: "The address \(h.all) looks mistyped.", rank: 0)) }
        if l.subject == "", !l.to.isEmpty { out.append(RedPenSlip(kind: "subject", quote: "", at: 0, say: "The subject is empty.", rank: 5)) }
        return out
    }

    // MARK: what breaks off

    private static let hanging = RedPenRule(#"(?:\S+ ){3,}(?:the|an|and|because|my|your|our|their|of the) *"#), codey = RedPenRule(#"```|[{};] *$|=>|^ *(?:#include|import|def|func|const|let|var) "#, .anchorsMatchLines)
    /// Only these words, which can end no sentence, and only where nothing goes on with it: a list, a picture, small letters.
    private static func broken(_ l: RedPenLetter) -> [RedPenSlip] {
        let rows = l.low.components(separatedBy: "\n"), own = l.text.components(separatedBy: "\n")
        var at = 0, out: [RedPenSlip] = []
        for (i, row) in rows.enumerated() {
            defer { at += (row as NSString).length + 1 }
            guard hanging.full(row) != nil, i < own.count else { continue }
            if i + 1 < rows.count, !rows[i + 1].trimmingCharacters(in: .whitespaces).isEmpty { continue }           // wrapped by hand
            let after = own[(i + 1)...].first { !$0.trimmingCharacters(in: .whitespaces).isEmpty }?.trimmingCharacters(in: .whitespaces)
            if let after, after.first?.isUppercase != true || l.text.contains("\u{fffc}") || own[i].contains("  ") { continue }
            if after != nil, row.hasSuffix("and") || row.hasSuffix("and ") { continue }                             // two names, one below the other
            let end = own[i].split(separator: " ").suffix(4).joined(separator: " ")
            out.append(RedPenSlip(kind: "end", quote: end, at: at, say: "A sentence breaks off after “\(end)”.", rank: 2))
        }
        return out
    }

    /// A bracket or a quote that is opened and never closed. Closed and never opened is a list, "a)", or a smile.
    private static func open(_ l: RedPenLetter) -> [RedPenSlip] {
        if codey.has(l.text) { return [] }
        let t = Array(l.text)
        var out: [RedPenSlip] = [], held: [Int] = []
        func words(_ i: Int) -> String { String(t[i..<min(t.count, i + 40)]).split(whereSeparator: \.isWhitespace).prefix(3).joined(separator: " ") }
        func place(_ i: Int) -> Int { String(t[..<i]).utf16.count }
        for (i, c) in t.enumerated() {
            if c == ")" || c == "]" { _ = held.popLast() }
            guard c == "(" || c == "[", i + 1 < t.count, t[i + 1].isLetter || t[i + 1].isNumber || "\"“".contains(t[i + 1]) else { continue }
            if i > 0, !t[i - 1].isWhitespace, !t[i - 1].isLetter, !"\"“(".contains(t[i - 1]) { continue }                   // :(
            held.append(i)
        }
        if held.count == 1 { out.append(RedPenSlip(kind: "bracket", quote: words(held[0]), at: place(held[0]), say: "The bracket before “\(words(held[0] + 1))” is never closed.", rank: 5)) }
        let straight = t.indices.filter { t[$0] == "\"" }, curly = t.indices.filter { t[$0] == "“" }, shut = t.filter { $0 == "”" }.count
        // Inches, "the same as above", and a quotation of several paragraphs, which opens each of them.
        let starts = { (i: Int) in i == 0 || t[i - 1].isNewline }
        func opens(_ i: Int) -> Bool { i + 1 < t.count && (t[i + 1].isLetter || t[i + 1].isNumber) && (i == 0 || t[i - 1].isWhitespace || t[i - 1] == "(") }
        let odd = straight.contains { i in (i > 0 && t[i - 1].isNumber) || !(i > 0 && !t[i - 1].isWhitespace) && !opens(i) }
        if straight.count % 2 == 1, curly.isEmpty, shut == 0, !t.contains("„"), !odd, straight.filter(starts).count < 2, straight.filter(opens).count == straight.count / 2 + 1 {
            // Which one stays open: the first after which another one opens, or the last.
            let i = zip(straight, straight.dropFirst()).first { opens($0) && opens($1) }?.0 ?? straight.last { opens($0) } ?? straight[0]
            out.append(RedPenSlip(kind: "quote", quote: words(i), at: place(i), say: "The quotation mark before “\(words(i + 1))” is never closed.", rank: 5))
        } else if straight.isEmpty, curly.count == shut + 1, !t.contains("„"), !t.contains("«"), curly.filter(starts).count < 2 {
            var last = curly[0], deep = 0
            for i in t.indices { if t[i] == "“" { if deep == 0 { last = i }; deep += 1 } else if t[i] == "”" { deep = max(0, deep - 1) } }
            out.append(RedPenSlip(kind: "quote", quote: words(last), at: place(last), say: "The quotation mark before “\(words(last + 1))” is never closed.", rank: 5))
        }
        return out
    }

    // MARK: said twice, and not the same

    private static let thing = "(?:deadline|meeting|party|interview|demo|call|wedding|event|launch|appointment|conference|workshop|presentation|budget|rent|deposit|salary|total price)"
    private static let hour = #"(?<t>\d{1,2}(?::\d\d)? ?(?:am|pm)|\d{1,2}:\d\d|noon|midnight)"#
    private static let plan = RedPenRule(#"\b(?:the|our) (?<x>"# + thing + #")(?<v> is| will be| starts| takes place)?(?: on)? (?<w>"# + either(dayOf.filter { $0.key.hasSuffix("day") }.keys) + #")(?:,? (?:the )?(?<d>\d{1,2})(?:st|nd|rd|th)?)?(?: at "# + hour + #")?(?=[.,!;]|\s|$)"#)
    private static let price = RedPenRule(#"\b(?:the|our) (?<x>"# + thing + ") is (?<r>" + cur + "? ?" + num + "(?: ?" + cur + #")?)(?=[.,!;]|\s|$)"#)
    /// Any of these, and there may well be two of them.
    private static let two = RedPenRule(#"\b(?:or|not|\w+n't|if|instead|moved?|changed?|was|were|new|old|originally|first|second|other|another|both|either|each|every|per|next|rather|for|of|with|without|until|currently|unless|former\w*|previous\w*|used to|postponed|rescheduled|correct\w*|sorry|update\w*|than|from|to|week|month|year|while|whereas|but|again|also)\b|\?"#)
    private static let sentences = RedPenRule(#"\n+|[.!?](?= |$)"#)
    private static func twoWays(_ l: RedPenLetter, _ code: String) -> [RedPenSlip] {
        guard code == "en", !l.low.contains(":\n") else { return [] }          // under a heading each may be about something else
        var at = 0, days: [String: (w: Int, d: String?, t: String?, sure: Bool, said: String)] = [:], prices: [String: (v: Double, said: String)] = [:], out: [RedPenSlip] = []
        let whole = l.low as NSString
        for s in sentences.split(l.low) {
            let r = whole.range(of: s, range: NSRange(location: at, length: whole.length - at)), begin = r.location == NSNotFound ? at : r.location
            at = begin + (s as NSString).length
            if two.has(s) { continue }
            for h in plan.all(s) {
                guard let x = h["x"], let w = h["w"].flatMap({ dayOf[$0] }) else { continue }
                let said = l.part(begin + (h.range("w")?.location ?? h.lo), begin + h.hi), now = (w: w, d: h["d"], t: h["t"]?.replacingOccurrences(of: " ", with: ""), sure: h["v"] != nil, said: said)
                guard let old = days[x] else { days[x] = now; continue }
                let time = old.w == now.w && old.t != nil && now.t != nil && old.t != now.t && old.t?.contains("m") == now.t?.contains("m")          // "3 pm" and "15:00" are the same
                if time || old.w != now.w && old.sure && now.sure { out.append(RedPenSlip(kind: "two", quote: said, at: begin + h.lo, say: "The \(x) is \(old.said) in one place and \(said) in another.", rank: 2)) }
            }
            for h in price.all(s) {
                guard let x = h["x"], let v = h["r"] else { continue }
                let r = h.range("r")!, said = l.part(begin + r.location, begin + r.location + r.length).trimmingCharacters(in: .whitespaces)
                if let old = prices[x], abs(old.v - value(v)) > 0.004, money.has(v), money.has(old.said.lowercased()) { out.append(RedPenSlip(kind: "two", quote: said, at: begin + h.lo, say: "The \(x) is \(old.said) in one place and \(said) in another.", rank: 2)) }
                else if prices[x] == nil { prices[x] = (value(v), said) }
            }
        }
        return out
    }

    /// Every mistake that can be proven, the worst first, each one once.
    static func checks(_ l: RedPenLetter, _ today: RedPenDay) -> [RedPenSlip] {
        let code = language(l.low)
        var all = [greeting(l), l.mail && !l.files ? missing(l) : nil].compactMap { $0 }
        all += dates(l, today, code) + totals(l) + sums(l) + small(l, code)
        if l.whole { all += (code == "en" ? broken(l) : []) + open(l) + twoWays(l, code) }
        var known: Set<String> = []
        return all.filter { known.insert($0.kind + "|" + $0.quote.flat.lowercased()).inserted }.enumerated().sorted { ($0.element.rank, $0.element.at, $0.offset) < ($1.element.rank, $1.element.at, $1.offset) }.map(\.element)
    }
}

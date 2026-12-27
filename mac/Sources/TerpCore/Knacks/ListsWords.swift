import Foundation

/// Several things in one sentence, how many of each, and which two entries are the same thing.
enum ListsWords {
    static let numbers: [String: Int] = ["one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
                                         "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90]
    // The longest first, so that "seven" does not end "seventeen".
    private static let counted: String = numbers.keys.sorted { ($0.count, $0) > ($1.count, $1) }.joined(separator: "|")
    private static let unit = #"(?:bottles?|cans?|bags?|box(?:es)?|packs?|packets?|packages?|cartons?|jars?|loa(?:f|ves)|pounds?|lbs?|kilos?|kilograms?|kg|grams?|g|liters?|litres?|l|ml|gallons?|dozen|bunch(?:es)?|heads?|sticks?|rolls?|cups?|ounces?|oz|slices?|pieces?|cases?|tubs?|tins?|bars?|sacks?|pints?|quarts?|six-?packs?|pairs?|sets?)"#
    // "2 inch nails" and "7 up" are no two or seven of something: that number belongs to the name. "3 meters of rope" is an amount.
    private static let size = #"(?! ?(?:up|inch(?:es)?|mm|cm|km|m(?! and\b)|(?:milli|centi|kilo)?met(?:er|re)s?|miles?|feet|foot|ft|yards?|by|gauge|grit|ply|mg|watts?|volts?|amps?|gb|tb|gigabytes?|terabytes?|percent|degrees?|am|pm|a\.m|p\.m|o'?clock|minutes?|mins?|hours?|days?|weeks?|months?|years?)\b(?! of\b))"#
    private static let amounts: Rule = {
        let n: String = #"(half a dozen|a dozen|a couple(?: of)?|an?(?= "# + unit + #"\b)|(?:\d+(?:[.,]\d+)?|"# + counted + ")" + size + ")"
        let kind: String = "(?:( more)?(?: (" + unit + ")(?: of)?(?= ))?|(kg|g|l|ml|oz|lbs?)(?: of)?)"
        return Rule(n + kind + " (.+)", .caseInsensitive)
    }()

    /// "Two more bottles of milk" is 2, bottle, more, milk. `rest` is everything behind the number, and the more.
    struct Amount {
        var n: Double?
        var unit = "", more = false
        var thing: String
        var rest = ""
    }
    static func amount(_ item: String) -> Amount {
        guard let m = amounts.full(item), let said = m[1]?.lowercased(), let thing = m[5] else { return Amount(n: nil, thing: item) }
        let words: [String: Double] = ["half a dozen": 6, "a dozen": 12, "a couple": 2, "a couple of": 2, "a": 1, "an": 1]
        let n: Double? = words[said] ?? numbers[said].map(Double.init) ?? Double(said.replacingOccurrences(of: ",", with: "."))
        let behind = String(item.dropFirst(said.count)), more = m[2] != nil
        return Amount(n: n, unit: single((m[3] ?? m[4] ?? "").lowercased()), more: more, thing: thing, rest: more ? String(behind.dropFirst(5)) : behind)
    }
    private static let es = Rule(#"(?:ch|sh|x|ss|o)es"#), s = Rule(#"[^su']s"#)
    static func single(_ w: String) -> String {
        if w.count > 4, w.hasSuffix("ies") { return w.dropLast(3) + "y" }
        if w.count > 4, es.find(String(w.suffix(4)))?.range.upperBound == String(w.suffix(4)).endIndex { return String(w.dropLast(2)) }
        return w.count > 3 && s.full(String(w.suffix(2))) != nil ? String(w.dropLast()) : w
    }
    private static func bare(_ w: String) -> String { numbers[w].map(String.init) ?? single(w.hasSuffix("'s") ? String(w.dropLast(2)) : w) }
    private static let small: Set<String> = ["the", "a", "an", "some", "my", "of", "and", "or", "to", "for", "more", "is", "are", "that", "with", "in", "on", "at"]

    /// What makes two entries the same thing: "Eggs", "12 eggs" and "the egg".
    static func key(_ item: String) -> [String] {
        let w = Words.clean(amount(item).thing).filter { !["the", "a", "an", "some", "my"].contains($0) }.map(bare)
        return w.isEmpty ? [item.lowercased()] : w
    }
    /// Is every word that counts in this one the user said? Otherwise it may come from a page.
    static func heard(_ text: String, in spoken: String) -> Bool {
        var said = Set(Words.clean(spoken).map(bare))
        if said.contains("dozen") { said.formUnion(["12", "6"]) }
        if said.contains("couple") { said.insert("2") }
        return Set(Words.clean(text).filter { !small.contains($0) }.map(bare)).isSubset(of: said)
    }

    private static func plain(_ n: Double) -> String { n == n.rounded() && abs(n) < 1e9 ? String(Int(n)) : String(n) }
    /// The entry when the same thing is said again: the old one, one with the new amount, or nothing when the two can't be added up.
    static func merged(_ old: String, _ new: String) -> String? {
        let a = amount(old), b = amount(new)
        guard let m = b.n, b.more || a.n != m || a.unit != b.unit else { return old }
        if !b.more { return new }
        guard let n = a.n else { return without(new) }
        return a.unit == b.unit ? plain(n + m) + b.rest : nil
    }
    /// "Take two eggs off", when there are 12, leaves 10. Nothing when all of it is meant.
    static func less(_ old: String, _ want: String) -> String? {
        let a = amount(old), b = amount(want)
        guard let n = a.n, let m = b.n, n > m, m > 0, a.unit == b.unit else { return nil }
        return plain(n - m) + a.rest
    }
    /// "Two more eggs", when there were none, are two eggs.
    static func without(_ item: String) -> String {
        let a = amount(item)
        return a.more ? String(item.dropLast(a.rest.count + 5)) + a.rest : item
    }

    // MARK: one by one

    private static let loose: Rule = {
        let a = #"\b(?:this|that|these|those|here|there|it|them|they|no|wait|actually|i mean|sorry|never ?mind|selected|highlighted|marked|(?:my|our|the) (?:[\w-]+ )?list|my notes)\b|\?|"#
        let b = #"^(?:all |all of )?(?:the )?(?:ingredients?|rest|same|stuff|things?|something|anything|everything|whatever|what|all|which|who|how|items?|nothing|on|an? (?:poem|e-?mail|letter|message|story|song|joke))\b|^(?:add|put|take|remove)\b|(?:^|\band )(?:go|switch|jump|return|scroll|move)(?: back| over)?$|"#
        return Rule(a + b + "^(?:some |" + counted + #"|\d)*\s*(?:more)?$"#, .caseInsensitive)
    }()
    static func unsure(_ t: String) -> Bool { loose.has(t) }
    private static let look = "red|green|white|black|brown|yellow|orange|blue|sweet|sour|hot|cold|mild|spicy|big|small|large|fresh|frozen|dark|light"
    /// What belongs together although there is an "and" in it.
    private static let two: Rule = {
        let a = #"\b(?:salt and (?:pepper|vinegar)|mac(?:aroni)? and cheese|half and half|peanut butter and jelly|ham and cheese|cream and onion|fish and chips|cookies and cream|black and decker|head and shoulders|ben and jerry'?s?|arm and hammer|johnson and johnson|m and m'?s?|gin and tonic|pork and beans|biscuits and gravy|dungeons and dragons|"#
        return Rule(a + "(?:" + look + ") and (?:" + look + #")(?= \w))\b"#, .caseInsensitive)
    }()
    static let doer = #"(?:accept|answer|apply|arrange|ask|bake|book|bring|build|buy|call|cancel|change|charge|check|clean|click|close|collect|cook|deliver|do|draft|drop|edit|email|empty|feed|fill|find|finish|fix|follow|get|give|go|hang|install|iron|keep|launch|learn|look|mail|make|meet|message|mow|move|open|order|organi[sz]e|pack|paint|pause|pay|phone|pick|plan|play|post|practice|prepare|print|put|quit|read|record|remind|renew|repair|replace|reply|return|review|schedule|scroll|search|sell|send|set|show|sign|start|stop|study|submit|switch|take|talk|tell|test|text|throw|try|turn|update|upload|vacuum|visit|walk|wash|water|wrap|write)\b"#
    private static let doing = Rule(doer, .caseInsensitive), also = Rule(#"\b(?:and|then)(?: then| also| please)* "# + doer, .caseInsensitive)
    static func isDeed(_ t: String) -> Bool { doing.start(t) != nil }
    /// "... and open the invoice" is something else to do.
    static func goesOn(_ t: String) -> Bool { also.has(t) }
    private static let titles = Rule(#"\b(?:movies?|films?|books?|songs?|music|albums?|shows?|series|games?|bands?)\b"#), and = Rule(#"\band\b"#, .caseInsensitive)
    private static let hums = Rule(#"(?:^|[\s,]+)\b(?:um+|uh+|uhm|hmm)\b,?"#, .caseInsensitive), sentence = Rule(#"\.\s+[A-Z](?=[a-z])"#)
    private static let comma = #"\s*[,;]\s+(?:and (?:also |then )?|also |plus )?"#, dot = #"\.\s+(?:and |also )*"#, joined = #"\s+(?:and(?: also| then)?|plus|as well as)\s+"#
    private static let shopGap = Rule("(?:" + comma + "|" + dot + "|" + joined + ")", .caseInsensitive), gap = Rule("(?:" + comma + "|" + joined + ")", .caseInsensitive)
    private static let deedGap = Rule("(?:" + comma + "|" + joined + ")(?=" + doer + ")", .caseInsensitive)          // "call mom and dad, and pay the rent" are two things to do
    private static let mark = Rule(#"^(?:[-*•#]+ |\[[ xX]?\] )+"#), some = Rule(#"^(?:some more|some|the|buy|get)\s+(?=\w)"#, .caseInsensitive), article = Rule(#"^an?\s+(?=\w)"#, .caseInsensitive), aLot = Rule(#"^a (?:lot|few|couple|dozen|half)\b"#, .caseInsensitive)

    static func clean(_ item: String, shop: Bool = false) -> String {
        var t = mark.replace(item.flat, "").trimmingCharacters(in: CharacterSet(charactersIn: " ,;:\"“”"))
        while let c = t.last, ".!".contains(c) { t.removeLast() }
        guard shop else { return String(t.prefix(200)) }
        t = some.replace(t, "")
        if amounts.full(t) == nil, !aLot.has(t) { t = article.replace(t, "") }
        return String(t.prefix(200))
    }
    /// The things in "milk, two bottles of wine and salt and pepper", or nothing when that is not certain.
    static func pieces(_ text: String, _ name: String) -> [String]? {
        var t = hums.replace(text, " ").flat.trimmingCharacters(in: CharacterSet(charactersIn: " ,.;:!"))
        let shop = name == Lists.shopping
        if t.isEmpty || t.count > 1500 || loose.has(t) || titles.has(name) && and.has(t) { return nil }          // "Fast and Furious" is one of them, "Alien and Dune" are two
        if shop {                                       // there was a pause, and it was written down as sentences: "Milk. Eggs."
            for m in sentence.all(t).reversed() { t.replaceSubrange(m.range, with: t[m.range].lowercased()) }
        }
        for m in two.all(t).reversed() { t.replaceSubrange(m.range, with: and.replace(String(t[m.range]), "\u{1}")) }
        let out = (shop ? shopGap : isDeed(t) ? deedGap : gap).split(t).map { clean($0.replacingOccurrences(of: "\u{1}", with: "and"), shop: shop) }
        if out.contains(where: { $0.isEmpty || loose.has($0) }) { return nil }
        // "milk eggs bread cheese butter ham": somebody has to think about where one ends.
        return shop && out.contains { $0.split(separator: " ").count > 4 && !$0.contains(" of ") } ? nil : out
    }

    static func listed(_ a: [String]) -> String { a.count > 1 ? a.dropLast().joined(separator: ", ") + " and " + a[a.count - 1] : a.first ?? "" }
    static func things(_ n: Int) -> String { n == 1 ? "1 thing" : "\(n) things" }

    // MARK: the words around it

    private static let lead = Rule(#"^\W*(?:(?:hey|hi|okay|ok|alright|all right|cool|perfect|nice|great|now|and|then|so|yo|please|terp ?pilot|terp|just|also|actually|oh|well|um+|uh+|uhm|thanks|thank you|yeah|yep|yes|can you|could you|would you|will you|i want you to|i need you to|go ahead and)\b[\s,.!?]+)+"#, .caseInsensitive)
    private static let tail = Rule(#"(?:[\s,.]+(?:please|thanks|thank you|for me|right now|now|too|as well|real quick|bro|man|dude|terp ?pilot|terp))*[\s,.!?]*$"#, .caseInsensitive)
    /// As it was heard, with capitals and commas, but without the politeness.
    static func bared(_ text: String) -> String {
        let t = lead.replace(text.replacingOccurrences(of: "’", with: "'").flat, "")
        guard let m = tail.find(t) else { return t }
        return String(t[..<m.range.lowerBound])
    }

    private static let card = Rule(#"(?<![\d.])(?:\d[ -]?){12,18}\d(?![\d.])"#), pass = Rule(#"\b(?:pass ?(?:word|code|phrase)|pin(?: code)?|cvv|cvc|secret key|api key)\b\W*(?:is|are|:|=)?\W*(?=\S*\d)\S{3,}"#, .caseInsensitive), token = Rule(#"(?<!\S)(?=\S*[A-Za-z])(?=\S*\d)[A-Za-z0-9_\-+/=]{24,}(?!\S)"#)
    /// Passwords, keys and card numbers are never kept.
    static func isSecret(_ t: String) -> Bool { card.has(t) || pass.has(t) || token.has(t) }
}

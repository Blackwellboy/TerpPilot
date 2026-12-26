import Foundation

/// What is waited for in a window, and what the user wants then. The words of the goal are theirs, letter by letter: no brain and no page ever writes one.
public enum Until: Equatable, Sendable {
    case bar, shows(String), gone(String)
    /// All of the window, or only what stands beside these words.
    case changes(String?)
    case number(String, Side, Double)
    /// A control of exactly this name that can be pressed. It is pressed once.
    case there(String)
    public enum Side: String, Sendable { case below, above, atMost = "at most", atLeast = "at least", reaches }
}
/// `until` is nil when only a brain can say which words will show it. `said`: that part in the user's words.
struct Wait: Equatable { let until: Until?; let said: String; let goal: String? }
enum Heard: Equatable { case wait(Wait), no(String) }

extension Reflexes {
    private static let ci: NSRegularExpression.Options = .caseInsensitive
    private static let lead0 = Rule(#"^\W*(?:(?:hey|hi|ok|okay|alright|all right|please|terp(?: ?pilot)?|can you|could you|would you|will you|i want you to|and|then|now|so|just|also|uh|um)\b[\s,.]*)+"#, ci)
    private static let trail = Rule(#"(?:[\s,.!?]+(?:please|thanks|thank you|for me))*[\s.!?]*$"#, ci)
    private static let moment = #"(?:(?:right |immediately )?(?:when|once)|as soon as|the (?:very |exact )?(?:moment|second|instant|minute)(?: that)?)"#, always = #"(?:whenever|every time|each time|any ?time)"#
    private static let tells = #"(?:(?:tell|ping|notify|alert|warn|remind) me|let me know|say something|give me a shout|(?:play|make) a (?:sound|noise)|beep|ring(?: a bell)?|ding)"#
    // What a goal begins with. A sentence without one of these is a question or a remark, and those are for a brain.
    private static let deeds = #"(?:open|go (?:to|back)|close|click|press|hit|tap|play|pause|resume|unpause|scroll|switch|set|turn|mute|unmute|start|begin|stop (?=\w)|quit|take|lock|put|bring|minimi[sz]e|maximi[sz]e|enable|disable|launch|refresh|reload|restart|shut down|run|copy|paste|save|export|move|rename|empty|submit|skip|download|upload|full ?screen|make|select|choose|send|post|reply)\b"#
    private static let words = #"(?:tell|show|read|write|type|text|message|search|find|look|check|remind|summari[sz]e|explain|give|add|create|ask|say|delete|remove|buy|order|pay|answer|let me know|ping|beep|ring|ding|notify|alert)\b"#
    private static let please = #"(?:(?:please|just|also|then|you can|can you|could you|go ahead and) )*"#
    private static let afterCount = Rule(#"(?:[,;.!?]|\b(?:and|then))\s+\#(please)(?:\#(deeds)|\#(words)|(?:count(?: the)?|how many) (?:files|folders)\b)"#, ci)
    private static let onceMore = Rule(#"^.*\b"# + always + #" (?:it|this|that|the \w+)\b.*$"#, ci)
    private static let joint = Rule("^(?:\(tells) )?\(moment) (.+?)(,(?: and)?(?: then)? | and then | then | and )(?=\(please)(?:\(deeds)|\(words)))(.+)$", ci)
    private static let told0 = Rule("^\(tells) \(moment) ", ci), whenFirst = Rule("^(?:\(tells) )?\(moment) (.+)$", ci), begins = Rule("(?<=\\s)(?<!\\b(?:and|then|to|the|a) )(?:\(deeds)|\(words))", ci)
    private static let doing = Rule("^\(please)(?:\(deeds)|\(tells)$|\(tells) and )", ci), inside = Rule("\\s\(moment) ", ci), pure = Rule("^(?:\(tells)(?:,? (?:and|then|and then) |, | |$))+$", ci)
    private static let andTell = Rule("^\(tells)(?:,? and(?: then)? | then |, )|,? (?:and(?: then)?|then) \(tells)$", ci)
    // "Send Ada a note that says ..., when ...": the words may belong to the message.
    private static let dictates = Rule(#"^(?:send|post|reply|make|put|set)\b(?! (?:it|this|that|the (?:message|mail|email|form|volume|sound|timer|window|screen))\b)"#, ci)

    private static let it0 = #"(?:it|this|that|(?:the|this|that) (?:page|window|screen|app|terminal|tab|site|website))"#
    private static let button = #"(?:it|this|that|they|(?:the|that) (?:button|link|thing))"#
    private static let says0 = Rule(it0 + #" (?:now |finally )?(?:says|shows|reads|displays)(?: the words?)? (.+)"#, ci)
    private static let silent0 = Rule(it0 + #" (?:no longer|stops?|does(?:n['’]t| not)) (?:say|show|read|saying|showing|reading)s? (.+?)(?: any ?more| any longer)?"#, ci)
    private static let mentioned = Rule(#"(?:the words? (.+?)|["“](.+?)["”]) (?:(appears?|shows? up|pops? up|comes? up|is there)|(disappears?|goes away|is gone|vanish(?:es)?))"#, ci)
    private static let changing = Rule(#"(.+?) (?:changes|updates|gets updated|is updated|is different|has changed)"#, ci)
    private static let unit = #"(?: ?(%|percent|dollars?|bucks|euros?|pounds?|cents?|points?|degrees?|€|\$|£))?"#, sum = #"([$€£]? ?\d[\d.,]*k?|(?:[a-z]+[ -]){0,5}?[a-z]+)"#
    private static let compared = Rule(#"(.+?)(?:['’]s| is| are| gets?| goes| falls| drops| dips| sinks| rises| climbs| jumps| comes| costs| has)(?: (?:down|up|now|to|finally))* (below|under|less than|lower than|cheaper than|smaller than|fewer than|above|over|more than|higher than|greater than|bigger than|at most|no more than|at least|no less than) "# + sum + unit, ci)
    private static let reached = Rule(#"(.+?) (reaches|hits|gets to|is at|drops to|falls to|(?:goes|comes) down to|rises to|climbs to|(?:goes|comes) up to) "# + sum + unit, ci)
    private static let ready = #"(?:appears?|shows? up|pops? up|comes? up|(?:is|are|gets|becomes|goes)(?: (?:there|here|visible|enabled|active|available|ready|live|open|clickable|pressable|unlocked))|lights? up|unlocks?|can be (?:pressed|clicked)|(?:lets|let) (?:me|you|us) (?:press|click)(?: it)?)"#
    private static let presses = #"(?:press|click|hit|tap|push)(?: on)?"#
    private static let press1 = Rule("\(please)\(presses) (.+?) \(moment) \(button)(?:['’]s (?:there|here|visible|enabled|active|available|ready|live|clickable|unlocked)| \(ready))", ci)
    private static let press2 = Rule("\(moment) (.+?) \(ready),?(?: and)?(?: then)? \(please)\(presses) (?:it|that|them)", ci)
    private static let key0 = Rule(#"(?:enter|return|space(?: ?bar)?|esc(?:ape)?|tab|backspace|delete key|f\d+|(?:cmd|command|ctrl|control|alt|option|shift)\b.*|(?:(?:up|down|left|right) )?arrow)(?: key)?|(?:me|him|her|us)\b.*|(?:first|last|other|\w+ one)"#, ci)
    private static let vague: Set<String> = ["it", "that", "this", "them", "there", "here", "one", "button", "link", "something", "anything", "up", "off", "so", "yes", "no"]
    // The page of a brain's own steps loads in a moment, and it waits for that by looking. The rest are no conditions about a window.
    private static let thing0 = Rule(#"^(?:it|this|that|the|my|there|a|an|everything|all)\b(?!.*\b(?:loads?|loaded|opens?|opened|i|i['’]m|you|you['’]re|we|he|she)\b)"#, ci)

    private static func bare(_ t: String) -> String { t.trimmingCharacters(in: CharacterSet(charactersIn: " \"“”‘’,.!?")) }
    /// The name of a button in the user's words, or nothing when they don't say one.
    private static func named0(_ t: String) -> String? {
        let n = bare(Rule(#"^(?:the|a|an|my|that) (?=.)|(?<=.) (?:button|link)$"#, ci).replace(bare(t), ""))
        return Words.clean(n).isEmpty || vague.contains(n.lowercased()) || Words.clean(n).count > 5 || key0.full(n) != nil || parts(n).count > 1 ? nil : n
    }

    /// What a condition says, if it can be checked without a brain.
    static func until(_ said: String) -> Until? {
        let t = bare(said), plain = Words.joined(t)
        func content(_ m: String?) -> String? { m.map(bare).flatMap { vague.contains($0.lowercased()) || Words.clean($0).isEmpty || $0.count > 80 ? nil : $0 } }
        if over.full(plain) != nil { return plain.contains("load") && !plain.contains("download") && !plain.contains("upload") ? nil : .bar }          // a page: a brain looks until it is there
        func side(_ s: String) -> Until.Side {
            switch s.lowercased() {
            case "below", "under", "less than", "lower than", "cheaper than", "smaller than", "fewer than": .below
            case "at most", "no more than", "drops to", "falls to", "goes down to", "comes down to": .atMost
            case "at least", "no less than", "rises to", "climbs to", "goes up to", "comes up to": .atLeast
            case "reaches", "hits", "gets to", "is at": .reaches
            default: .above
            }
        }
        if let m = compared.full(t) ?? reached.full(t), let of = m[1], let s = m[2], let n = m[3].flatMap(Figures.said), !Rule(#"^(?:i|you|we|he|she|they|there)\b"#, ci).has(of) {
            return .number(about(of) + (["%", "percent"].contains(m[4]?.lowercased() ?? "") ? "%" : ""), side(s), n)
        }
        if let m = silent0.full(t) { return content(m[1]).map(Until.gone) }
        if let m = says0.full(t) { return content(m[1]).map(Until.shows) }
        if let m = mentioned.full(t) { return content(m[1] ?? m[2]).map { m[4] != nil ? .gone($0) : .shows($0) } }
        if let of = changing.full(t)?[1], thing0.has(of) || ["something", "anything"].contains(of.lowercased()) {
            let w = about(of)
            return w.count > 40 ? nil : .changes(w.isEmpty ? nil : w)
        }
        return nil
    }
    /// "The price" is "price", and "it" or "the page" is nothing in particular.
    private static func about(_ t: String) -> String {
        if Rule(it0 + "|something|anything|everything", ci).full(bare(t)) != nil { return "" }
        return Rule(#"^(?:the|my|its|this|that|a|an) "#, ci).replace(bare(t), "")
    }

    /// "As soon as it says Uploaded, open Twitch." Nothing for any other sentence.
    static func react(_ text: String) -> Heard? {
        let t = trail.replace(lead0.replace(text.flat, ""), "")
        guard t.count < 400, inside.has(" " + t) || onceMore.has(t) else { return nil }
        if let m = press1.full(t) ?? press2.full(t) {
            guard let n = m[1].flatMap(named0) else { return nil }
            return .wait(Wait(until: .there(n), said: "\(n) appears", goal: nil))
        }
        if Rule("\(presses) .+ \(always) .+", ci).full(t) != nil { return .no("I can press something once, when it appears, but not again and again.") }
        // The condition first, or "tell me when ... and ...".
        if let m = joint.full(t), let said = m[1], let link = m[2], let goal = m[3] {
            let u = until(said), firm = link.contains(",") || link.contains("then") || told0.has(t)
            if u != nil || firm && thing0.has(said) { return .wait(Wait(until: u, said: bare(said), goal: wish(goal))) }
            return nil
        }
        if let m = whenFirst.full(t), let rest = m[1] {
            if told0.has(t) {                               // only to tell. What has a phrase of its own already stays with it
                switch until(rest) { case .changes(let w)?: return .wait(Wait(until: .changes(w), said: bare(rest), goal: nil)); case let u? where u.isNumber || u.isGone: return .wait(Wait(until: u, said: bare(rest), goal: nil)); default: return nil }
            }
            // Without a comma nobody knows where the words end, unless there is only one place for it.
            let cuts = begins.all(rest).map { (String(rest[..<$0.range.lowerBound]), String(rest[$0.range.lowerBound...])) }.filter { until($0.0) != nil }
            if cuts.count > 1 { return .no("I can't tell where the words end that I should wait for. Say it with “then”: when it says Uploaded, then open Twitch.") }
            return cuts.first.map { .wait(Wait(until: until($0.0), said: bare($0.0), goal: wish($0.1))) }
        }
        // The goal first: "open Twitch when it says Uploaded".
        for m in inside.all(t) {
            var goal = String(t[..<m.range.lowerBound]), said = String(t[m.range.upperBound...])
            guard doing.has(goal), !dictates.has(goal) else { continue }
            // "Open Notes and count files in Downloads when it says Uploaded":
            // the condition governs both parts. Neither runs while registering.
            let commands = parts(goal)
            let countLast = commands.count == 2 && FilesKnack.isCount(Knacks.asked(commands[1]))
            guard pure.has(goal) || commands.count < 2 || countLast else { continue }
            if countLast {
                // A quoted trigger can itself say "Uploaded and open Notes".
                // Keep it intact for the watch and check only the words outside.
                if afterCount.has(outsideQuotes(said)) { return .no("Please ask for the file count last, with no other action after it.") }
            } else if let more = Rule("(?:,| and| and then| then) (?=\(please)(?:\(deeds)|\(words)))", ci).find(said) {
                goal += " and " + said[more.range.upperBound...]; said = String(said[..<more.range.lowerBound])
            }
            if let u = until(said) { return .wait(Wait(until: u, said: bare(said), goal: wish(goal))) }
        }
        return nil
    }
    /// The goal without "tell me" and "play a sound": both happen anyway. Nothing if that was all of it.
    private static func wish(_ goal: String) -> String? {
        var g = bare(goal)
        while true {
            if pure.has(g) { return nil }
            let n = bare(andTell.replace(g, ""))
            if n == g || n.isEmpty { return n.isEmpty ? nil : g }
            g = n
        }
    }
    // What is meant with these is in the window that was watched, and by then another one may be in front.
    private static let there0 = Rule(#"\b(?:it|this|that|these|those|here|(?:the|this|that) (?:page|window|tab|form|file|video|button|link|field|app))\b|^\W*(?:please |then |just )*(?:click|press|hit|tap|push|scroll|type|write|paste|select|choose|submit|send|post|reply|refresh|reload|close|save|copy|go back|read|skip)\b"#, ci)
    static func needsWindow(_ goal: String) -> Bool {
        if there0.has(goal) { return true }
        guard Words.clean(goal).contains("tab"), let first = parts(goal).first else { return false }
        return relativeTab(first)
    }
    /// A press that costs money, or takes a place from somebody. That decision is made when the price is on the screen, not before.
    static let costs = Rule(#"\b(?:buy|pay|purchase|order|check ?out|subscribe|donate|transfer|bid|bet|book|wager|stake|gamble|trade|deposit|reserve|tickets?|swap|withdraw|sell|upgrade|renew|trial)\b"#, ci)
    static let human = Rule(#"\b(?:robot|human|captcha)\b"#, ci)
}
extension Until {
    var isNumber: Bool { if case .number = self { true } else { false } }
    var isGone: Bool { if case .gone = self { true } else { false } }
}

/// Numbers as windows write them and people say them.
enum Figures {
    struct Found: Equatable { let id: Int, text: String }
    private static let token = Rule(#"(?<![\p{L}\p{N}:/.,\-−])[-−]?\d+(?:[.,'’\u00a0\u202f]\d+)*(k\b)?(?!\d|[:/\-]\d|[.,]\d)"#, .caseInsensitive)
    private static let money = CharacterSet(charactersIn: "$€£¥₪₹")

    /// All numbers in it that can be meant: with a currency, the amounts, and with `percent` the shares.
    static func all(_ text: String, percent: Bool = false) -> [(Double, String)] {
        let hits = token.all(text).compactMap { m -> (n: Double, s: String, cash: Bool, share: Bool)? in
            let before = text[..<m.range.lowerBound].trimmingCharacters(in: .whitespaces).unicodeScalars.last, after = text[m.range.upperBound...].trimmingCharacters(in: .whitespaces).unicodeScalars.first
            let cash = before.map(money.contains) ?? false || after.map(money.contains) ?? false, s = String(text[m.range])
            guard let n = value(s, euro: text.contains("€")) else { return nil }
            let minus = cash && text[..<m.range.lowerBound].hasSuffix("-$") ? -1.0 : 1
            return (minus * n, s, cash, after == "%")
        }
        let some = percent ? hits.filter(\.share) : hits.filter(\.cash)
        return (some.isEmpty ? hits : some).map { ($0.n, $0.s) }
    }
    /// "1,299.50", "1.299,50 €", "1.2k".
    static func value(_ token: String, euro: Bool = false) -> Double? {
        var t = token.replacingOccurrences(of: "−", with: "-").filter { !"'’\u{a0}\u{202f} ".contains($0) }.lowercased(), times = 1.0
        if t.hasSuffix("k") { t.removeLast(); times = 1000 }
        let dots = t.filter { $0 == "." }.count, commas = t.filter { $0 == "," }.count
        func three(_ c: Character) -> Bool { t.split(separator: c, omittingEmptySubsequences: false).last?.count == 3 }
        if dots > 0, commas > 0 {
            let comma = t.lastIndex(of: ",")! > t.lastIndex(of: ".")!
            t = t.filter { $0 != (comma ? "." : ",") }.replacingOccurrences(of: ",", with: ".")
        } else if commas > 0 { t = commas > 1 || three(",") ? t.filter { $0 != "," } : t.replacingOccurrences(of: ",", with: ".") }
        else if dots > 1 || dots == 1 && euro && three(".") { t = t.filter { $0 != "." } }
        return Double(t).map { $0 * times }
    }
    /// "Fifty", "$49.99", "a hundred", "two thousand five hundred".
    static func said(_ text: String) -> Double? {
        let t = text.lowercased().trimmingCharacters(in: CharacterSet(charactersIn: " $€£.,"))
        if t.first?.isNumber == true { return value(t) }
        func small(_ w: [String]) -> Int? {                 // up to 999
            if let h = w.firstIndex(of: "hundred") {
                let a = Array(w[..<h]), b = Array(w[(h + 1)...])
                guard let n = a.isEmpty || a == ["a"] ? 1 : Reflexes.number(a.joined(separator: " ")), n < 100, let r = b.isEmpty ? 0 : small(b), r < 100 else { return nil }
                return 100 * n + r
            }
            return ["half", "halfway", "max", "full"].contains(w.first ?? "") ? nil : Reflexes.number(w.joined(separator: " "))
        }
        let w = t.replacingOccurrences(of: "-", with: " ").split(separator: " ").map(String.init).filter { $0 != "and" }
        guard !w.isEmpty else { return nil }
        if let k = w.firstIndex(of: "thousand") {
            let a = Array(w[..<k]), b = Array(w[(k + 1)...])
            guard let n = a.isEmpty || a == ["a"] ? 1 : small(a), let r = b.isEmpty ? 0 : small(b) else { return nil }
            return Double(1000 * n + r)
        }
        return small(w).map(Double.init)
    }

    /// What stands beside these words: behind them in the same place, else to the right, else below. Where the words begin a line goes before where they are only mentioned.
    static func beside(_ want: String, _ rows: [Row], numeric: Bool) -> [Found] {
        let w = Words.clean(want)
        guard !w.isEmpty else { return [] }
        let rule = Rule(#"(?<![\p{L}\p{N}])"# + w.map { NSRegularExpression.escapedPattern(for: $0) }.joined(separator: #"\W+"#) + #"(?![\p{L}\p{N}])"#, [.caseInsensitive])
        func text(_ r: Row) -> String { (r.label + " " + r.value).flat }
        func fits(_ t: String) -> Bool { numeric ? !all(t).isEmpty : !t.isEmpty }
        var first: [Found] = [], rest: [Found] = []
        for (i, r) in rows.enumerated() where numeric || r.kind != .field {
            let t = text(r)
            guard t.count < 400, let m = rule.find(t) else { continue }
            let head = String(t[..<m.range.lowerBound]), tail = String(t[m.range.upperBound...]).trimmingCharacters(in: CharacterSet(charactersIn: " :|·=,"))
            func near() -> String? {
                var next: [Row] = []
                if r.frame.isEmpty { next = Array(rows[(i + 1)...].prefix(1)) } else {
                    let line = rows.filter { $0.id != r.id && abs($0.frame.midY - r.frame.midY) < max(10, r.frame.height / 2) && $0.frame.minX >= r.frame.maxX - 2 && $0.frame.minX < r.frame.maxX + 400 }
                    let under = rows.filter { $0.id != r.id && $0.frame.minY >= r.frame.maxY - 2 && $0.frame.minY < r.frame.maxY + 40 && $0.frame.minX < r.frame.maxX && $0.frame.maxX > r.frame.minX }
                    next = [line.min { $0.frame.minX < $1.frame.minX }, under.min { $0.frame.minY < $1.frame.minY }].compactMap { $0 }
                }
                return next.map(text).first { $0.count < 40 && fits($0) }
            }
            guard let got = fits(tail) ? tail : near() ?? (numeric && fits(head) ? head : nil) else { continue }
            if head.contains(where: \.isLetter) { rest.append(Found(id: r.id, text: got)) } else { first.append(Found(id: r.id, text: got)) }
        }
        return first.isEmpty ? rest : first
    }
    private static let priced: Set<String> = ["", "price", "cost", "total", "amount"]
    /// The one number these words are about. `id`: where it stood before. None and several are both no answer: `many` says which.
    static func read(_ want: String, _ rows: [Row], id: Int? = nil) -> (hit: (id: Int, n: Double, text: String)?, many: Bool) {
        let share = want.hasSuffix("%"), w = share ? String(want.dropLast()) : want
        var found = beside(w, rows, numeric: true)
        if found.isEmpty, priced.contains(w.lowercased()) {       // "the price" need not be written there, but an amount of money is one
            found = rows.filter { $0.kind != .field && ($0.label + $0.value).unicodeScalars.contains(where: money.contains) }.map { Found(id: $0.id, text: ($0.label + " " + $0.value).flat) }.filter { !all($0.text).isEmpty }
        }
        let hits = found.compactMap { f -> (id: Int, n: Double, text: String)? in
            let a = all(f.text, percent: share)
            // "$59 $49": which of them counts is not written there.
            guard let one = a.first, Set(a.map(\.0)).count == 1 || !f.text.unicodeScalars.contains(where: money.contains) else { return nil }
            return (f.id, one.0, one.1)
        }
        if let same = hits.first(where: { $0.id == id }) { return (same, false) }
        if Set(hits.map(\.n)).count == 1 && hits.count == found.count { return (hits[0], false) }
        return (nil, !found.isEmpty)
    }
}

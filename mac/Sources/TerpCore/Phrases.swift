import Foundation

/// The longer phrases that need no model: choosing by number, looking for something down a page, windows side by side, waiting for something, and where a command is.
extension Reflexes {
    public struct Spot: Equatable, Sendable { let name: String, way: String }

    // MARK: numbers

    private static let ordinals = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"]
    private static let chosen = Rule(#"^(?:(?:click|press|tap|hit|open|choose|take|select|pick|do|use|it's|it is|that's|i mean|i want) )*(?:on )?(?:the )?(?:number |option )?"#)
    private static let alike2 = ["to": 2, "too": 2, "for": 4, "won": 1, "ate": 8]
    /// "Three", "number three", "the last one": which of so many, counted from 0. Only asked while numbers are on the screen.
    /// `sure`: not a word that only sounds like a number.
    public static func pick(_ text: String, of n: Int, sure: Bool = false) -> Int? {
        guard n > 0, !Words.against.contains(Words.clean(text).first ?? "") else { return nil }
        func which(_ t: String) -> Int? { ordinals.firstIndex(of: t).map { $0 + 1 } ?? (["last", "bottom", "lowest"].contains(t) ? n : ["top", "upper"].contains(t) ? 1 : ["half", "halfway", "max", "full"].contains(t) ? nil : number(t)) }
        let bare = plain(text).isEmpty ? Words.clean(text).count == 1 ? Words.joined(text) : "" : plain(text), t = chosen.replace(bare, "")
        if !sure, let i = alike2[Rule(#"^(?:number|option) "#).replace(bare, "")], i <= n { return i - 1 }           // "to" alone, not "I want to"
        let i = which(t) ?? which(Rule(#" (?:one|please|there)$"#).replace(t, ""))          // "the second one", but "twenty one"
        return i.flatMap { (1...n).contains($0) ? $0 - 1 : nil }
    }
    /// The beginning of an answer to that question, which may still go on: "click number …", "twenty …".
    static func maybePick(_ text: String) -> Bool {
        let t = chosen.replace(plain(text) + " ", "").trimmingCharacters(in: .whitespaces)
        return t.isEmpty || ["number", "option"].contains(t) || pick(text, of: 100) != nil
    }
    static let numbering = Rule(#"(?:show|give|put)(?: me)?(?: the)? (?:numbers|hints|labels)(?: (?:on|for|over) (?:everything|the screen|the buttons|it))?|number (?:everything|the buttons)|what can i (?:click|press)"#)

    /// The way one reads: rows from the top, each from the left.
    static func inOrder(_ rows: [Row]) -> [Row] {
        var out: [[Row]] = []
        for r in rows.sorted(by: { $0.frame.midY < $1.frame.midY }) {
            if let l = out.last?.last, abs(l.frame.midY - r.frame.midY) < 12 { out[out.count - 1].append(r) } else { out.append([r]) }
        }
        return out.flatMap { $0.sorted { $0.frame.minX < $1.frame.minX } }
    }

    // MARK: looking for something

    private static let until = Rule(#"(?:please )?(?:scroll|go|keep (?:going|scrolling)|page)(?: (down|up))?(?: the page)? (?:until|till|to where) (?:you|we|i) (?:see|find|get to|reach|hit|come to) (?:the |a |an |my |something about |anything about )?(.+)"#)
    private static let onPage = Rule(#"(?:find|look for|search for|scroll to|jump to|where does it say) (?:the (?:word|words|part|section|bit) (?:about |on |with )?|where it says |the |a |an |any )?(.+?)(?: (?:on|in) (?:this|the) (?:page|window|document|file|text|list|article))"#)
    private static let to = Rule(#"scroll (?:down |up )?to (?:the (?:part|section|bit) (?:about |on |with )?|where it says |the )?(.+)"#)
    static let onward = Rule(#"(?:the )?next (?:one|match|hit|place|result)|find (?:the )?next(?: one)?|again|keep looking|not (?:that|this)(?: one)?"#)
    /// The words to look for, and whether upwards.
    static func seek(_ text: String) -> (String, Bool)? {
        let said = Words.joined(text), bare = plain(text), asked = civil(text)
        if let m = until.full(bare) ?? until.full(said), let w = m[2], !atEdge.has(w) { return (w, m[1] == "up") }
        if let w = (onPage.full(said) ?? onPage.full(asked) ?? onPage.full(bare))?[1], !atEdge.has(w), !idea.has(w) { return (w, false) }
        if let w = to.full(bare)?[1], !atEdge.has(w), !idea.has(w) { return (w, bare.contains("scroll up")) }
        return nil
    }
    /// "Find the typos in this text": about what is open here, but nothing to look for word by word. And nothing for a web search.
    static func ponders(_ text: String) -> Bool { (onPage.full(Words.joined(text)) ?? onPage.full(civil(text)))?[1].map(idea.has) ?? false }
    // The end of the page, and not a heading such as "Start here".
    private static let edge = Rule(#"^(?:very )?(?:top|bottom|end|start|beginning)(?: of (?:(?:the|this|that|my) )?(?:page|document|file|window|text|list|article|screen|site|website))?$"#)
    private static let atEdge = Rule(#"^(?:very )?(?:top|bottom|end|start|beginning)(?: of\b.*)?$|^(?:very )?(?:top|bottom) (?:and|then)\b"#)
    // These are not written there. Somebody has to read the text and think.
    private static let idea = Rule(#"^(?:typos?|mistakes?|errors|bugs|problems|issues|all|every\w*|some\w*|any\w*|how|what|who|why|when|which|whether|if|most|least|best|worst|(?:big|large|high|low|small|long|short|cheap|new|old|late)(?:g|r)?est|latest|(?:first|second|third|fourth|fifth|last|next|\d+(?:st|nd|rd|th)) (?:paragraph|section|part|heading|image|picture|chapter|row|table))\b"#)
    /// "Until you reach the end" needs no search.
    static func toEdge(_ text: String) -> String? { (until.full(plain(text)) ?? until.full(Words.joined(text)))?[2].flatMap { edge.has($0) ? $0.contains("top") || $0.contains("start") || $0.contains("beginning") ? "top" : "bottom" : nil } }
    static func says(_ r: Row, _ want: String) -> Bool {
        let t = " " + Words.joined(r.label + " " + (r.kind == .field ? "" : r.value)) + " "
        if t.contains(" " + want) { return true }
        let w = Set(want.split(separator: " ").map(String.init))
        return w.count > 1 && w.count < 7 && w.isSubset(of: Set(t.split(separator: " ").map(String.init)))
    }

    // MARK: windows side by side

    private static let side = #"(?:(?:to|on|in|at) )?(?:the )?(left|right)(?: (?:side|half))?(?: (?:of (?:the|my) screen))?(?: (third|two thirds))?(?: of (?:the|my) screen)?"#
    private static let two = Rule("(?:(?:put|move|place|snap|tile|show|have|i want) )?(.+?) \(side)(?: and)?(?: then)?(?: (?:put|move|place|snap))? (.+?) \(side)")
    private static let one = Rule("(?:put|move|place|snap|tile) (.+?) \(side)")
    private static let beside = Rule(#"(?:(?:put|show|place|tile|open|have) )?(.+?) (?:and|next to|beside) (.+?)(?: (?:side by side|next to each other|beside each other))"#)
    private static func thing(_ s: String) -> String { Rule(#"^(?:the|my) | (?:window|app)$"#).replace(s, "") }
    private static func way(_ side: String, _ size: String?, other: String? = nil) -> String { "\(side) " + (size ?? (other == "third" ? "two thirds" : other == "two thirds" ? "third" : "half")) }
    static func arrange(_ said: String) -> [Spot]? {
        if let m = beside.full(said), let a = m[1], let b = m[2] { return [Spot(name: thing(a), way: "left half"), Spot(name: thing(b), way: "right half")] }
        if let m = two.full(said), let a = m[1], let x = m[2], let b = m[4], let y = m[5], x != y { return [Spot(name: thing(a), way: way(x, m[3], other: m[6])), Spot(name: thing(b), way: way(y, m[6], other: m[3]))] }
        // "Move it to the right" may be about a shape in a drawing.
        if let m = one.full(said), let a = m[1], let x = m[2], !itself.contains(a) && !a.hasPrefix("the ") || a.contains("window") || a.hasSuffix(" app") || Rule(#"\b(?:half|thirds?|side|screen)\b"#).has(said) { return [Spot(name: thing(a), way: way(x, m[3]))] }
        return nil
    }

    // MARK: waiting for something

    private static let tell = #"(?:tell me|let me know|ping me|say something|notify me|give me a shout|warn me|alert me) (?:when|once|as soon as) "#
    private static let done0 = #"(?:it|this|that|(?:the|my|this|that) (?:\w+ )?(?:download|upload|export|import|build|install|installation|installer|update|render|rendering|copy|copying|copies|transfer|backup|sync|conversion|scan|compile|test|tests|page|file|files|video|job|progress|progress bar))(?:'s| is| are| has| have| gets)?(?: (?:all|completely))? ?(?:done|finished|finishes|ready|complete|completed|completes|through|over|loaded|loads|ends)"#
    static let over = Rule(done0)
    private static let finished = Rule(tell + "(?:\(done0))")
    private static let appears = Rule(tell + #"(?:it|this|that|the (?:page|window|screen)) (?:says|shows|reads) (?:the word |the words )?(.+)"#)
    static let enough2 = Rule(#"(?:stop|quit|you can stop|don't) (?:watching|waiting)(?: (?:it|this|that|for it|for that))?|never mind (?:watching|waiting)"#)
    /// What to wait for: the words that will show up, or nothing for a progress bar.
    static func waits(_ said: String) -> String?? {
        if let w = appears.full(said)?[1], !["up", "off", "it", "that", "so"].contains(w) { return .some(w) }
        return finished.full(said) != nil ? .some(nil) : .none
    }

    // MARK: where a command is

    private static let how = Rule(#"(?:show me |tell me |explain )?how (?:do i|do you|to|can i|would i|could i|does one) (.+?)(?: (?:here|in here|in this app|with this))?|where (?:do|can) i (?:find )?(.+?)|where(?:'s| is) (?:the )?(.+?)(?: (?:command|menu|option|setting|menu item))"#)
    private static let little: Set<String> = ["a", "an", "the", "this", "that", "it", "to", "my", "of", "in", "on", "for", "with", "me", "some", "do", "and", "is", "file", "window", "document", "find", "something", "thing", "turn", "make"]
    static func asksHow(_ said: String) -> String? { how.full(said).flatMap { $0[1] ?? $0[2] ?? $0[3] } }
    /// The one menu command these words are about. Every word that matters has to be in its path.
    static func command(_ want: String, _ all: [[String]]) -> [String]? {
        let tiny = little.subtracting(["file", "window", "document", "find"])
        return command(Words.clean(want).filter { !tiny.contains($0) }, all) ?? command(Words.clean(want).filter { !little.contains($0) }, all)
    }
    private static func command(_ w: [String], _ all: [[String]]) -> [String]? {
        guard !w.isEmpty else { return nil }
        func fits(_ a: String, _ b: String) -> Bool { a == b || min(a.count, b.count) > 3 && (a.hasPrefix(b) || b.hasPrefix(a)) }
        let hits = all.filter { $0.count > 1 }.compactMap { p -> ([String], Int)? in
            let words = Words.clean(p.joined(separator: " ")), last = Words.clean(p.last!)
            guard w.allSatisfy({ x in words.contains { fits(x, $0) } }), w.contains(where: { x in last.contains { fits(x, $0) } }) else { return nil }
            return (p, 10 * w.filter { x in !last.contains { fits(x, $0) } }.count + last.filter { l in !w.contains { fits($0, l) } && !little.contains(l) }.count)
        }.sorted { $0.1 < $1.1 }
        guard let best = hits.first, hits.count == 1 || hits[1].1 > best.1 else { return nil }
        return best.0
    }

    // MARK: what is selected

    static let aloud = Rule(#"read (?:this|it|that|the (?:selection|selected text|marked text)|what i(?:'ve| have)? (?:selected|marked))(?: (?:to me|out loud|aloud|out|for me))*"#)

    /// Is this one of the phrases above, and finished? Most of them may go on after a breath: "read this ... and explain it", "tell me when it says build ... succeeded".
    static func longer(_ said: String) -> Bool { numbering.full(said) != nil || gridding.full(said) != nil || enough2.full(said) != nil }
    private static let later = Rule("^(?:please )?(?:and )?" + tell)
    static func isLater(_ text: String) -> Bool { later.has(Words.joined(text)) || later.has(plain(text)) }
}

import Foundation

/// A piece of text the user keeps under a name, to have it typed later.
struct Snippet: Codable, Equatable, Sendable { var name: String, text: String, at = Date() }

/// What is on the clipboard. Text that is marked as secret is never even fetched.
struct Clip: Equatable, Sendable { var text: String?, files: [String] = [], picture = false, secret = false, other = false }

struct SnippetsKnack: Knack {
    let acts: Set<String> = ["snippet", "clipboard"]
    let guide = """
    {"do":"snippet","act":"insert","name":"my address"}   types a saved snippet where the cursor is. "act" is also "save" (keeps the selected text, or "text":"..." if they said the words), "read", "delete" (these need "name") or "list"
    {"do":"clipboard","act":"read"}   what is on the clipboard. "act" is also "paste" (types it as plain text where the cursor is) or "clear"
    """

    // MARK: the words

    private static let marked = #"(?:this|that|it|this text|that text|the (?:selection|selected text|marked text)|what i(?:'ve| have)? (?:selected|marked))"#
    private static let board = #"(?:the|my) clipboard"#
    private static let what = "(?:\(marked)|(?:what's |what is |the text )?(?:on |in |from )?(\(board)))"
    private static let saves = Rule("(?:save|keep|store|add) \(what) (?:(?:as|to|in) (?:a |an |my |the )?(?:new )?(?:text )?snippets? (?:(?:and )?(?:called|named|titled|as|call it|name it) (.+)|(my .+))|as ((?:my|the) .+) snippet)")
    private static let makes = Rule("(?:make|create|add) (?:a |an )?(?:new )?(?:text )?snippet (?:called|named|titled) (.+?) (?:from|with|out of|of) \(what)")
    private static let inserts = Rule(#"(?:insert|paste|type(?: in| out)?|put in|enter|drop in|use) (?:(?:the |my |a )?snippet (?:called |named )?(.+)|((?:the |my )?.+) snippet)"#)
    private static let mine = Rule(#"(?:insert|paste|type(?: in| out)?|put in|enter|drop in) (my .+)"#)
    private static let deletes = Rule(#"(?:delete|remove|forget|erase|get rid of) (?:(?:the |my )?snippet (?:called |named )?(.+)|((?:the |my )?.+) snippet)"#)
    private static let reads = Rule(#"(?:read(?: me)?|what's in|what is in|what does|show me) (?:(?:the |my )?snippet (?:called |named )?(.+?)(?: say)?|((?:the |my ).+) snippet(?: say)?)"#)
    private static let lists = Rule(#"(?:what|which)(?: text)? snippets (?:do i have|have i (?:got|saved)|are there|did i save)(?: saved)?|(?:what are|list|show me|read me|read|tell me)(?: all)?(?: of)? (?:my|the)(?: saved)? snippets|(?:do i have|are there) any snippets"#)

    private static let looks = Rule(#"(?:what's|what is|what do i have|what have i got) (?:currently )?(?:on|in) \#(board)|what did i (?:just )?copy|(?:tell me|show me) what(?:'s| is) (?:on|in) \#(board)"#)
    private static let alouds = Rule(#"read(?: me)?(?: out)?(?: what's (?:on|in))? \#(board)(?: (?:to me|out loud|aloud|out))*"#)
    private static let clears = Rule(#"(?:clear|empty|wipe|erase)(?: out)? \#(board)"#)
    private static let pastes = Rule(#"paste(?: (?:it|this|that|\#(board)))? (?:as|in) (?:plain|unformatted) text|paste(?: (?:it|this|that|\#(board)))? without (?:the |any )?(?:formatting|format|styles?)"#)

    // With one of these inside, it is a longer sentence and no name: "insert my address in the second field", "type my name and send it".
    private static let glue: Set<String> = ["and", "then", "or", "but", "in", "into", "to", "on", "at", "with", "for", "from", "of", "is", "are", "that", "where", "here", "there", "as", "if", "when", "because", "clipboard", "snippet", "snippets", "called", "named"]
    private static let noName: Set<String> = ["", "it", "this", "all", "every", "last", "first", "new", "old", "other", "code", "some", "any", "selection", "selected text", "what", "one"]
    /// The name in these words as it was said, or nothing if they are no name.
    static func name(_ words: String?, _ text: String) -> String? {
        guard let words else { return nil }
        let w = words.split(separator: " ").map(String.init), k = key(words)
        guard w.count <= 6, glue.isDisjoint(with: w), !noName.contains(k), k.count < 60 else { return nil }
        return Words.original(words, in: text)
    }
    /// "My address" and "the address" are the same one, and so are "e-mail" and "email".
    static func key(_ name: String) -> String {
        let w = Words.clean(name), first = w.first ?? ""
        let rest = ["my", "the", "a", "an"].contains(first) ? Array(w.dropFirst()) : w
        return rest.joined(separator: " ")
    }
    private static func same(_ a: String, _ b: String) -> Bool { key(a).filter { $0 != " " } == key(b).filter { $0 != " " } }

    func asked(_ said: String, _ text: String) -> [String: String]? {
        let clip = said.contains("clipboard") || said.hasPrefix("paste") || said.hasPrefix("what did i")
        if clip {
            if Self.looks.full(said) != nil { return ["do": "clipboard", "act": "read"] }
            if Self.alouds.full(said) != nil { return ["do": "clipboard", "act": "read", "all": "yes"] }
            if Self.clears.full(said) != nil { return ["do": "clipboard", "act": "clear"] }
            if Self.pastes.full(said) != nil { return ["do": "clipboard", "act": "paste"] }
        }
        if said.contains("snippet") {
            if Self.lists.full(said) != nil { return ["do": "snippet", "act": "list"] }
            if let m = Self.saves.full(said) { return Self.save(m[2] ?? m[3] ?? m[4], m[1] != nil, text) }
            if let m = Self.makes.full(said) { return Self.save(m[1], m[2] != nil, text) }
            for (act, rule) in [("insert", Self.inserts), ("delete", Self.deletes), ("read", Self.reads)] {
                if let m = rule.full(said) { return Self.name(m[1] ?? m[2], text).map { ["do": "snippet", "act": act, "name": $0] } }
            }
            return nil
        }
        // Whether there is one of that name is only known later. If not, a brain gets it.
        if let n = Self.name(Self.mine.full(said)?[1], text) { return ["do": "snippet", "act": "insert", "name": n, "maybe": "yes"] }
        return nil
    }
    private static func save(_ words: String?, _ fromBoard: Bool, _ text: String) -> [String: String]? {
        guard let n = name(words, text) else { return nil }
        return ["do": "snippet", "act": "save", "name": n].merging(fromBoard ? ["from": "clipboard"] : [:]) { $1 }
    }

    // MARK: what is asked first, and what is told

    private static let aboutBoard = Rule(#"\b(?:clipboard|copied|copy|paste)\b"#, .caseInsensitive), aboutSnippet = Rule(#"\bsnippets?\b"#, .caseInsensitive)
    private static let boardCues = ["read": Rule(#"\b(?:clipboard|copied|pasted?|did i (?:just )?copy)\b"#, .caseInsensitive), "paste": Rule(#"\b(?:clipboard|copied|paste)\b"#, .caseInsensitive), "clear": Rule(#"\bclipboard\b"#, .caseInsensitive)]
    private static let types = Rule(#"\b(?:snippets?|insert|paste|type|enter|put|fill|use|write|add|drop)\b"#, .caseInsensitive)
    func question(_ step: Step, spoken: String) -> String? {
        let act = step.string("act") ?? "", n = (step.string("name") ?? "").flat, said = Set(Words.clean(spoken))
        func new(_ t: String) -> Bool { !Set(Words.clean(t)).isSubset(of: said) }
        if step.act == "clipboard" {
            // "Copy this to my notes" is no leave to look at what lies there, or to empty it.
            guard !(Self.boardCues[act] ?? Self.aboutBoard).has(spoken) else { return nil }
            return ["read": "Give your brain what is on the clipboard", "paste": "Type what is on the clipboard here", "clear": "Clear the clipboard"][act]
        }
        switch act {
        case "delete": return "Delete the snippet “\(Gate.whole(n, 80))”"
        case "insert": return new(Self.key(n)) || !Self.types.has(spoken) ? "Type your snippet “\(Gate.whole(n, 80))” here" : nil
        case "read": return new(Self.key(n)) ? "Give your brain the snippet “\(Gate.whole(n, 80))”" : nil
        case "save":
            let from = step.string("from") == "clipboard"
            if let t = step.string("text"), !from, new(t) || !Self.aboutSnippet.has(spoken) { return "Keep the snippet “\(Gate.whole(n, 80))”: \(Gate.whole(t))" }
            if from, !Self.aboutBoard.has(spoken) { return "Keep what is on the clipboard as the snippet “\(Gate.whole(n, 80))”" }
            return Self.aboutSnippet.has(spoken) ? nil : "Keep the selected text as the snippet “\(Gate.whole(n, 80))”"
        default: return nil
        }
    }
    func quiet(_ step: Step) -> Bool { ["clipboard": ["read", "paste"], "snippet": ["read", "save"]][step.act]?.contains(step.string("act") ?? "") == true }
    func told(_ step: Step) -> String {
        let act = step.string("act") ?? "", n = "“\((step.string("name") ?? "").flat.cut(40))”"
        if step.act == "clipboard" { return ["read": "Looked at the clipboard", "clear": "Cleared the clipboard", "paste": "Typed the clipboard as plain text"][act] ?? "Clipboard" }
        return ["save": "Saved the snippet \(n)", "insert": "Typed the snippet \(n)", "delete": "Deleted the snippet \(n)", "read": "Looked up the snippet \(n)"][act] ?? "Looked up your snippets"
    }
    /// Only the names. What is in them goes nowhere unless it is asked for.
    func facts(_ m: Moment) -> String {
        let all = Self.all(m.store)
        return all.isEmpty ? "" : "Saved snippets: " + all.suffix(40).map { $0.name.json }.joined(separator: ", ")
    }

    // MARK: what is no snippet

    private static let secretName = Rule(#"(?:.* )?(?:pass ?(?:word|code|phrase)s?|pin(?: (?:code|number))?|cvv|cvc|security code|(?:credit |debit |bank )?card(?: number| details)|(?:credit|debit) card|(?:secret|api|private|recovery|access) (?:key|code|token|phrase)|seed phrase)"#)
    private static let keys = Rule(#"-----BEGIN [A-Z ]*PRIVATE KEY|\b(?:sk|pk|rk)[-_](?:live|test|ant|proj)[-_]\w{8}|\bsk-[\w-]{20}|\bgh[pousr]_\w{20}|\bgithub_pat_\w{20}|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[\w-]{10}|\bAIza[\w-]{30}|\beyJ[\w-]{10,}\.[\w-]{10,}\."#)
    private static let labelled = Rule(#"\b(?:password|passcode|passphrase|passwort|pwd|pin|cvv)\b(?: ?[:=] ?\S{3}| is (?=\S*\d)\S{4})"#, .caseInsensitive)
    private static let harmless = Rule(#"(?i:[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}|\w+://.+|www\..+|[~/].*/.*|(?:[\w-]+\.)+[a-z]{2,}(?:/.*)?)"#)
    private static let lower = Rule("[a-z]"), upper = Rule("[A-Z]"), digit = Rule("[0-9]"), sign = Rule(#"[^\p{L}\p{N}\s]"#)
    // These have as many digits as a card.
    private static let notCards = Rule(#"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b|\+\d[\d ()-]*"#)
    private static let long = Rule(#"(?<![\dA-Za-z])\d(?:[ -]?\d){12,22}(?!\d)"#)

    private static func adds(_ d: [Int]) -> Bool {
        var sum = 0
        for (i, n) in d.reversed().enumerated() { let twice = n * 2; sum += i % 2 == 0 ? n : twice > 9 ? twice - 9 : twice }
        return sum % 10 == 0
    }
    static func hasCard(_ text: String) -> Bool {
        long.all(notCards.replace(text, " ")).contains { m in
            let d = (m[0] ?? "").compactMap(\.wholeNumberValue), two = d[0] * 10 + d[1]
            // The date or the code may stand right behind it.
            let usual = [34, 37].contains(two) ? 15 : [30, 36, 38].contains(two) ? 14 : 16
            guard (2...6).contains(d[0]) else { return false }
            return d.count <= 19 && adds(d) || d.count > usual && adds(Array(d.prefix(usual)))
        }
    }
    /// Why this should not be kept or read out, or nothing.
    static func secret(_ text: String) -> String? {
        if hasCard(text) { return "a card number" }
        if keys.has(text) { return "a secret key" }
        if labelled.has(text) { return "a password" }
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard (8...200).contains(t.count), !t.contains(where: \.isWhitespace), harmless.full(t) == nil else { return nil }
        let kinds = [lower, upper, sign].filter { $0.has(t) }.count
        return digit.has(t) && (kinds > 1 || t.count > 19 && kinds > 0) ? "a password" : nil
    }

    // Apps that hold passwords mark them so, see nspasteboard.org.
    private static let hushed: Set<String> = ["org.nspasteboard.ConcealedType", "org.nspasteboard.TransientType", "com.agilebits.onepassword"]
    static func isSecret(_ types: [String], source: String) -> Bool { !hushed.isDisjoint(with: types) || Vaults().contains(source) }

    // MARK: what is kept

    private static let lock = NSLock(), most = 5000
    static func all(_ store: Store) -> [Snippet] { store.load("snippets", [Snippet]()) }
    private static func change(_ store: Store, _ with: (inout [Snippet]) throws -> Void) throws {
        lock.lock(); defer { lock.unlock() }
        var a = all(store); try with(&a)
        guard store.save("snippets", a) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
    }
    static func find(_ name: String, _ all: [Snippet]) -> Snippet? { all.first { same($0.name, name) } }
    private static func names(_ all: [Snippet]) -> String {
        let n = all.prefix(8).map(\.name), more = all.count - n.count
        if more > 0 { return n.joined(separator: ", ") + " and \(more) more" }
        return n.count < 2 ? n.first ?? "" : n.dropLast().joined(separator: ", ") + " and " + n.last!
    }
    private static func need(_ name: String, _ m: Moment) throws -> Snippet {
        let all = all(m.store)
        if let s = find(name, all) { return s }
        throw Trouble("there is no snippet called \(name.isEmpty ? "that" : name)." + (all.isEmpty ? " You have none yet" : " You have \(names(all))"))
    }

    // MARK: doing it

    func serve(_ step: Step, _ m: Moment) throws -> String {
        try m.check()
        let act = step.string("act") ?? "", n = (step.string("name") ?? "").flat
        return step.act == "clipboard" ? try Self.board(act, step.string("all") != nil, m) : try Self.snippet(act, n, step, m)
    }

    private static func snippet(_ act: String, _ n: String, _ step: Step, _ m: Moment) throws -> String {
        switch act {
        case "list":
            let a = all(m.store)
            return a.isEmpty ? "You have no snippets yet. Select some text and say “save this as a snippet called my address”." : "You have \(a.count) snippet\(a.count == 1 ? "" : "s"): \(names(a))."
        case "read":
            let s = try need(n, m)
            return "\(s.name): \(short(s.text, 1500))"
        case "insert":
            if step.string("maybe") != nil, find(n, all(m.store)) == nil { throw Pass() }
            let s = try need(n, m)
            try write(s.text, m)
            return "I typed “\(s.name)”."
        case "delete":
            let s = try need(n, m), store = m.store
            try change(store) { $0.removeAll { $0.name == s.name } }
            m.keep { try change(store) { a in
                guard find(s.name, a) == nil else { throw Trouble("there is a new snippet of that name") }
                a.append(s)
            } }
            return "I deleted the snippet “\(s.name)”."
        case "save": return try save(n, step, m)
        default: throw Trouble("a snippet can be saved, inserted, read, listed or deleted")
        }
    }

    private static func save(_ n: String, _ step: Step, _ m: Moment) throws -> String {
        guard !key(n).isEmpty else { throw Trouble("a snippet needs a name. Say “save this as a snippet called my address”") }
        guard n.count < 80 else { throw Trouble("that name is too long") }
        if secretName.full(Words.joined(n)) != nil { throw Trouble("I don't keep passwords or card numbers in snippets. They are not locked away there. A password manager is the place for that") }
        let text: String
        if step.string("from") == "clipboard" {
            let c = try clip(m)
            if c.secret { throw Trouble(hidden) }
            guard let t = c.text else { throw Trouble("there is no text on the clipboard") }
            text = t
        } else if let t = step.string("text") { text = t
        } else {
            guard let s = m.screen else { throw Trouble("there is no window in front") }
            if let c = s.cover { throw Trouble("I stay out of \(c.name)") }
            guard let t = s.selection else { throw Trouble("I see no selected text. Select it first") }
            text = t
        }
        guard text.contains(where: { !$0.isWhitespace }) else { throw Trouble("there is no text in it") }
        guard text.count <= most else { throw Trouble("that is \(text.count) characters, and a snippet can have \(most)") }
        if let why = secret(text) { throw Trouble("that looks like \(why), so I did not keep it. Snippets are not locked away. A password manager is the place for that") }
        let made = Snippet(name: n, text: text), store = m.store
        var old: Snippet?
        try change(store) { a in
            old = find(n, a)
            if let i = a.firstIndex(where: { same($0.name, n) }) { a[i] = made } else {
                guard a.count < 200 else { throw Trouble("you have 200 snippets already. Delete one first") }
                a.append(made)
            }
        }
        guard find(n, all(store))?.text == text else { throw Trouble("that could not be saved on this Mac") }
        let was = old
        m.keep { try change(store) { a in
            guard let i = a.firstIndex(where: { same($0.name, n) }), a[i].text == text else { throw Trouble("that snippet was changed since") }
            if let was { a[i] = was } else { a.remove(at: i) }
        } }
        return "Saved as “\(n)”\(was == nil ? "" : ", in place of the old one"): \(short(text, 80))"
    }
    private static func short(_ t: String, _ most: Int) -> String { Gate.whole(t.trimmingCharacters(in: .whitespacesAndNewlines), most) }

    /// Types it where the cursor is, and looks whether it stands there.
    static func write(_ text: String, _ m: Moment) throws {
        guard let s = m.screen else { throw Trouble("there is no window in front") }
        if let c = s.cover { throw Trouble("I stay out of \(c.name)") }
        try s.read()
        let box = s.focused()
        // Whatever is typed there can run as a command, and nothing here has asked for that.
        if Gate.isShell(s, box) { throw Trouble("I don't type this into a terminal, because it could run as a command") }
        guard let box, box.kind.holdsText else { throw Trouble("the cursor is in no text box. Click where it should go, and say it again") }
        if Gate.risk(Step(["do": "type", "text": text]), s, typed: nil) != nil { throw Trouble("I can't safely type this here") }
        if let old = s.selection, !old.isEmpty {
            guard Gate.risk(Step(["do": "replace", "text": text]), s, typed: nil) == nil else { throw Trouble("\(old.count) characters are selected here, and this would replace them. Click where it should go first") }
            try m.check()
            m.keep(try s.replace(text)); return             // it was read back already
        }
        let was = s.whole(box), before = count(text, was)
        try m.check()
        do { try s.type(text) } catch let t as Trouble {
            guard s.focused().map({ s.whole($0) }) != was else { throw t }          // nothing of it was written
            throw Unsure("not all of it may be written: \(t)")
        }
        m.keep { try s.retract(text) }
        let end = Date().addingTimeInterval(1.5 + Double(text.count) / 4000)
        while true {
            try m.check()
            if let now = s.focused(), count(text, s.whole(now)) > before { return }
            guard Date() < end else { throw Unsure("I typed it, but \(s.app.isEmpty ? "this app" : s.app) does not show it") }
            Thread.sleep(forTimeInterval: 0.03)
        }
    }
    /// How often it stands there. Apps change quotes, capitals and line breaks while one types.
    private static func count(_ text: String, _ there: String) -> Int {
        func bare(_ t: String) -> String { String(t.lowercased().filter { $0.isLetter || $0.isNumber }) }
        let w = bare(text)
        return w.isEmpty ? there.components(separatedBy: text).count : there.isEmpty ? 1 : bare(there).components(separatedBy: w).count
    }

    // MARK: the clipboard

    private static let hidden = "what is on the clipboard is marked as secret, as password managers do, so I leave it alone"
    /// What to say about it.
    static func describe(_ c: Clip, all: Bool) throws -> String {
        if c.secret { throw Trouble(hidden) }
        if !c.files.isEmpty { return "On the clipboard \(c.files.count == 1 ? "is the file" : "are \(c.files.count) files:") \(c.files.prefix(5).joined(separator: ", "))\(c.files.count > 5 ? " and \(c.files.count - 5) more" : "")." }
        if let t = c.text, t.contains(where: { !$0.isWhitespace }) {
            if let why = secret(t) { throw Trouble("what is on the clipboard looks like \(why), so I don't read it out") }
            return "On the clipboard: \(short(t, all ? 3000 : 300))"
        }
        return c.picture ? "There is a picture on the clipboard." : c.other ? "There is something on the clipboard, but no text." : "The clipboard is empty."
    }
    private static func board(_ act: String, _ all: Bool, _ m: Moment) throws -> String {
        switch act {
        case "read": return try describe(clip(m), all: all)
        case "clear":
            if m.practice { throw Trouble("the clipboard is not available here") }
            #if canImport(AppKit)
            try SnippetsMac.clear()
            return "The clipboard is empty now."
            #else
            throw Trouble("that only works on a Mac")
            #endif
        case "paste":
            let c = try clip(m)
            try write(plain(c), m)
            return "I typed it as plain text."
        default: throw Trouble("the clipboard can be read, pasted as plain text or cleared")
        }
    }
    /// The text to type, if it may be typed.
    static func plain(_ c: Clip) throws -> String {
        if c.secret { throw Trouble(hidden + ". Press command V yourself") }
        guard c.files.isEmpty, let t = c.text, !t.isEmpty else { throw Trouble("there is no text on the clipboard") }
        guard t.count <= 10_000 else { throw Trouble("that is \(t.count) characters, too long to type. Your app may have “Paste and Match Style” in its Edit menu") }
        return t
    }
    private static func clip(_ m: Moment) throws -> Clip {
        if m.practice { throw Trouble("the clipboard is not available here") }
        #if canImport(AppKit)
        return try SnippetsMac.clip()
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }
}

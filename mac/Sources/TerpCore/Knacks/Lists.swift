import Foundation

/// What is kept: the lists, and which one was spoken of last, so that "it" and "the list" mean something.
struct Lists: Codable, Equatable, Sendable {
    struct One: Codable, Equatable, Sendable { var name: String, items: [String] = [] }
    var lists: [One] = [], near = "", at = Date.distantPast
    static let shopping = "shopping", todo = "to-do", file = "lists"
    private static let same: [String: String] = [
        "shopping": shopping, "grocery": shopping, "groceries": shopping, "supermarket": shopping,
        "einkauf": shopping, "einkaufs": shopping, "einkaufsliste": shopping,
        "todo": todo, "todos": todo, "task": todo, "tasks": todo,
        "aufgaben": todo, "aufgabenliste": todo,
    ]
    static func isKnown(_ name: String) -> Bool { [shopping, todo].contains(name) }

    /// One name for "grocery", "Groceries" and "shopping list".
    static func called(_ name: String) -> String {
        var n = name.replacingOccurrences(of: "’", with: "'").flat.lowercased().trimmingCharacters(in: CharacterSet(charactersIn: " .,:;!?\"“”'"))
        if n.hasSuffix(" list") { n.removeLast(5) }
        return same[n.filter { !" _-".contains($0) }] ?? String(n.prefix(40))
    }
    private static func like(_ n: String) -> String { ListsWords.key(n).joined(separator: " ") }
    func index(_ name: String) -> Int? { lists.firstIndex { $0.name == name } ?? lists.firstIndex { Self.like($0.name) == Self.like(name) } }
    subscript(_ name: String) -> One? { index(name).map { lists[$0] } }

    static let lock = NSLock()
    static func load(_ s: Store) -> Lists { s.load(file, Lists()) }
    /// Written, and read back before anybody says that it is done.
    func save(_ s: Store) throws {
        guard s.save(Self.file, self), Self.load(s).lists == lists else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
    }

    /// The entries that are meant: that very thing, or else the ones with all these words in them.
    static func hits(_ want: String, in items: [String]) -> [String] {
        let k = ListsWords.key(want), low = want.lowercased()
        var out = items.filter { $0.lowercased() == low }
        if out.isEmpty { out = items.filter { ListsWords.key($0) == k } }
        return out.isEmpty ? items.filter { Set(k).isSubset(of: ListsWords.key($0)) } : out
    }
}

/// Shopping lists, to-do lists and any other, by voice and without a model, and notes that wait for a name.
struct ListsKnack: Knack {
    let acts: Set<String> = ["list", "pin"]
    let guide = """
    {"do":"list","act":"add","list":"shopping","items":["2 eggs","milk"]}  the user's own lists, kept by TerpPilot. One thing for each item, with its amount. "act" is also "remove", "read", "count", "make", "clear", "delete", or "lists" for their names. A list in a window is not one of these
    {"do":"pin","on":"Maria Lopez","note":"Pays cash"}  a note that waits for a name or an error. Without "note" it tells what is noted there, with "off":true it takes that away. Not for a time: that is a timer
    """

    // MARK: how it is said

    private static let word = #"(?!(?:to|on|off|in|from|and|or|of|with|my|our|the|a|an|this|that|your|new|check|list)\b)[\w'-]+"#
    private static let name: String = #"(to[ -]?dos?|"# + word + "(?: " + word + "){0,2})"
    /// Four groups: whose, its name, "my groceries", and a name that needs no "my".
    private static let list: String = "(?:(my|our|the|that)(?: new)? (?:" + name + #" )?(?:check)?list|(?:my|our) (to[ -]?dos?|tasks|groceries)|(shopping|grocery|groceries|to[ -]?do) list)"#
    private static func rule(_ p: String) -> Rule { Rule(p, .caseInsensitive) }
    private static let add = rule(#"(?:add|put|write|get|stick|throw|include)(?: down)? (.+?),? (?:down )?(?:to|on|onto|in) "# + list + "(?:[,.;]? (?:and also|and|also|plus) (.+))?")
    private static let onto = rule("(?:to|on) " + list + "[,:]? (?:add|put|write)(?: down)? (.+)")
    private static let off = rule(#"(?:take|cross|tick|check|scratch|strike|remove|delete|drop|erase)(?: off| out)? (.+?),? (?:off|from|out of)(?: of)? "# + list)
    private static let tick = rule("(?:cross|tick|check|scratch|strike) off (.+?) (?:on|in) " + list)
    private static let clear = rule("(?:(?:clear|empty|wipe|erase|reset)(?: out| off)?(?: (?:all|everything)(?: (?:on|from|off|of|in))?)?|(?:delete|remove) everything (?:on|from|in)) " + list)
    private static let drop = rule("(?:delete|get rid of|throw away|trash|remove) " + list)
    private static let named = rule(#"(?:make|start|create|begin|add)(?: me)? an?(?: new)? (?:check)?list (?:called|named) ["“]?(.+?)["”]?(?:(?: with|:|,? and (?:add|put)(?: on it)?) (.+))?"#)
    private static let start = rule("(?:make|start|create|begin)(?: me)? a(?:n|(?: brand)? new)? " + name + " list(?:(?: with|:|,? and (?:add|put)(?: on it)?) (.+))?")
    private static let back = #"(?: (?:back|to me|out|out loud|aloud|again|so far))*"#
    private static let read = rule(#"(?:what(?:'?s| is| do (?:i|we) (?:still )?have| have (?:i|we) got)(?: still| left)?(?: on| in)?|read(?: me| us)?(?: out| back)?(?: what'?s on)?|tell me(?: what'?s| what is)?(?: on| in)?|show(?: me)?(?: what'?s on| what is on)?|go through|give me|let me hear|check|is there (?:still )?anything(?: left)? on) "# + list + back)
    private static let readIt = rule(#"(?:what(?:'?s| is)|tell me what(?:'?s| is)|is there anything)(?: still| left)? on (?:it|that list|there)"# + back)
    private static let count = rule("how (?:many|much) (?:things|items|tasks|entries|stuff)?(?: (?:are|is|do i have|do we have|have i got))?(?: there)?(?: still| left)? (?:on|in) (?:" + list + "|(it|there|them))")
    private static let buy = rule(#"what do (?:i|we) (?:still )?(?:need|have) to (?:buy|get|pick up)(?: (?:at|from) the (?:store|shop|supermarket|grocery store))?"#)
    private static let has = rule("(?:is|are|do (?:i|we) have|did (?:i|we) (?:put|add)|have (?:i|we) got) (?:any |the )?(.+?) (?:already )?(?:on|to|in) " + list + "(?: already)?")
    private static let which = rule(#"(?:what|which) lists (?:do i have|are there|have i got)|what are my lists|(?:show|tell|read) me (?:all )?my lists|how many lists do i have"#)
    private static let nth = rule("(?:the )?(first|last) (?:one|item|thing|entry)"), all = rule(#"(?:everything|all(?: of (?:it|them)| (?:the )?(?:items|things))?|the whole thing)"#)
    /// Lists that sites and apps have. Ours only if there is one of that name.
    private static let theirs = Rule(#"\b(?:wish|watch|play|friends?|mailing|e-?mail|contacts?|block|white|black|allow|waiting|price|reading|favou?rites?|follow(?:ing)?|netflix|amazon|spotify|youtube|steam|imdb|letterboxd|hulu|disney(?: plus)?|prime|guest|drop ?down|bullet(?:ed)?|number(?:ed)?|linked|check|sorted|long|short)$"#)
    private static let near = Rule(#"\blists?\b|\bgroceries\b|\btasks\b|\bto ?dos?\b|\bto (?:buy|get|pick up)\b|\bon (?:it|there|them)\b"#)

    /// The list these groups mean, and whether it has to be there already. "" is one without a name.
    private static func place(_ m: Rule.Match, _ i: Int) -> (name: String, there: Bool) {
        if let n = m[i + 2] ?? m[i + 3] { return (Lists.called(n), false) }
        let mine = ["my", "our"].contains((m[i] ?? "").lowercased())
        guard let n = m[i + 1].map(Lists.called) else { return ("", !mine) }
        return (n, !Lists.isKnown(n) && (!mine || theirs.has(n) || n.contains("'s")))
    }
    private static func step(_ act: String, _ p: (name: String, there: Bool), _ items: [String] = []) -> [String: String] {
        var s = ["do": "list", "act": act, "list": p.name, "sure": "yes"]
        if p.there { s["there"] = "yes" }
        if !items.isEmpty { s["items"] = items.joined(separator: "\n") }
        return s
    }

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count < 1500 else { return nil }
        if let p = Pins.asked(said, text) { return p }
        guard Self.near.has(said) else { return nil }
        let t = ListsWords.bared(text)
        if Self.which.full(t) != nil { return ["do": "list", "act": "lists", "sure": "yes"] }
        if Self.buy.full(t) != nil { return Self.step("read", (Lists.shopping, true)) }
        if Self.readIt.full(t) != nil { return Self.step("read", ("it", true)) }
        if let m = Self.count.full(t) { return Self.step("count", m[5] != nil ? ("it", true) : Self.place(m, 1)) }
        if let m = Self.read.full(t) { return Self.step("read", Self.place(m, 1)) }
        for (rule, act) in [(Self.clear, "clear"), (Self.drop, "delete")] { if let m = rule.full(t) { return Self.wiped(act, Self.place(m, 1)) } }
        if let m = Self.off.full(t) ?? Self.tick.full(t), let what = m[1] {
            let p = Self.place(m, 2)
            if Self.all.full(what) != nil { return Self.wiped("clear", p) }
            if let n = Self.nth.full(what)?[1] { var s = Self.step("remove", p); s["nth"] = n.lowercased(); return s }
            return ListsWords.pieces(what, p.name.isEmpty ? Lists.shopping : p.name).map { Self.step("remove", p, $0) }
        }
        if let m = Self.has.full(t), let what = m[1] { let p = Self.place(m, 2); return ListsWords.pieces(what, p.name).map { Self.step("has", p, $0) } }
        if let m = Self.add.full(t), let what = m[1] { return Self.adding(what, m[6], Self.place(m, 2)) }
        if let m = Self.onto.full(t), let what = m[5] { return Self.adding(what, nil, Self.place(m, 1)) }
        if let m = Self.named.full(t), let n = m[1] { return Self.making(n, m[2]) }
        if let m = Self.start.full(t), let n = m[1], !Self.theirs.has(n.lowercased()) { return Self.making(n, m[2]) }
        return nil
    }
    /// "Clear the guest list" is about the page. Only a list that is certainly one of ours is emptied from here.
    private static func wiped(_ act: String, _ p: (name: String, there: Bool)) -> [String: String]? { p.there && !p.name.isEmpty ? nil : step(act, p) }
    private static func adding(_ what: String, _ more: String?, _ p: (name: String, there: Bool)) -> [String: String]? {
        var p = p
        if p.name.isEmpty, ListsWords.isDeed(what) { p.name = "?" + Lists.todo }          // which one is only known where the lists are
        let as_ = p.name.isEmpty ? Lists.shopping : p.name.replacingOccurrences(of: "?", with: "")
        guard var got = ListsWords.pieces(what, as_) else { return nil }
        if let more {
            guard !ListsWords.isDeed(more), !near.has(Words.joined(more)), let rest = ListsWords.pieces(more, as_) else { return nil }          // "... and call the dentist" is something else to do
            got += rest
        }
        return got.contains(where: ends) ? nil : step("add", p, got)
    }
    private static func making(_ name: String, _ with: String?) -> [String: String]? {
        let n = Lists.called(name)
        guard isName(n), !ListsWords.unsure(n), !ListsWords.goesOn(n), !ends(n) else { return nil }
        guard let with else { return step("make", (n, false)) }
        guard let got = ListsWords.pieces(with, n), !got.contains(where: { ends($0) || ListsWords.goesOn($0) }) else { return nil }
        return step("make", (n, false), got)
    }
    private static func isName(_ n: String) -> Bool { !Words.clean(n).isEmpty && n.split(separator: " ").count <= 5 && !n.contains(where: \.isNewline) }
    /// It breaks off: there is more to come.
    static func ends(_ t: String) -> Bool { ["the", "a", "an", "my", "to", "on", "of", "in", "for", "at", "with", "and", "or", "um", "uh", "like", "is", "that", "she", "he", "they", "some", "her", "his"].contains(Words.clean(t).last ?? "the") }

    // MARK: what is asked first

    private static let about = Rule(#"\blists?\b|\bgrocer|\bshopping\b|\bto ?dos?\b|\btasks\b|\bliste\w*\b|\beinkaufs?\w*|\baufgaben\w*"#)
    private static let takes = Rule(#"\b(?:take|off|cross|tick|scratch|strike|remove|delete|drop|clear|empty|erase|bought|got|streich\w*|entfern\w*|nimm|losch\w*)\b"#)
    static func items(_ step: Step) -> [String] {
        let raw = step.strings("items") + step.strings("item"), one = raw.count == 1 && !(step.raw["items"] is [Any])
        return raw.flatMap { one && !$0.contains("\n") && step.string("sure") == nil ? $0.components(separatedBy: ", ") : $0.components(separatedBy: "\n") }.map { ListsWords.clean($0) }.filter { !$0.isEmpty }
    }
    static func his(_ name: String, tongue: Tongue = .en) -> String {
        if tongue == .de {
            if name == Lists.shopping { return "deiner Einkaufsliste" }
            if name == Lists.todo { return "deiner To-do-Liste" }
            return "deiner Liste \(name)"
        }
        return "your \(name) list"
    }

    /// Neither a step nor its "sure" is believed here, only what the user said: a page may have told a model what to put on a list.
    func question(_ step: Step, spoken: String) -> String? {
        if step.act == "pin" { return Pins.question(step, spoken: spoken) }
        let act = step.string("act") ?? "read", name = Lists.called(step.string("list") ?? "").replacingOccurrences(of: "?", with: ""), items = Self.items(step), said = Words.joined(spoken)
        let whose = ["", "it"].contains(name) ? "your list" : Self.his(name.cut(40)), what = items.joined(separator: ", ").cut(600)
        let heard = Self.about.has(said) && items.allSatisfy { ListsWords.heard($0, in: spoken) }
        switch act {
        case "clear", "delete":
            if ["", "it"].contains(name) { return nil }          // it is not done without a name
            return act == "clear" ? "Clear \(whose) in TerpPilot, with everything on it" : "Delete \(whose) in TerpPilot, with everything on it"
        case "add": return heard ? nil : "Add to \(whose): \(what)"
        case "remove": return heard && Self.takes.has(said) ? nil : "Take off \(whose): \(what)"
        case "make": return heard && ListsWords.heard(name, in: spoken) ? nil : "Make a list called \(name.cut(40))" + (items.isEmpty ? "" : " with \(what)")
        default: return nil
        }
    }

    /// What is on a list stays out of the history.
    func quiet(_ step: Step) -> Bool { step.act == "pin" ? step.string("note") == nil && !Pins.isOff(step) : (step.string("act") ?? "read") == "read" }
    func told(_ step: Step) -> String {
        if step.act == "pin" { return Pins.isOff(step) ? "Took a note away" : step.string("note") == nil ? "Looked at the notes" : "Kept a note" }
        switch step.string("act") ?? "read" {
        case "add": return "Added to a list"
        case "remove": return "Took off a list"
        case "clear": return "Cleared a list"
        case "delete": return "Deleted a list"
        case "make": return "Made a list"
        default: return "Looked at the lists"
        }
    }

    /// Only their names. What is on them is told when a brain asks for it.
    func facts(_ m: Moment) -> String {
        let l = Lists.load(m.store).lists
        return l.isEmpty ? "" : "The user's own lists: " + l.prefix(12).map { $0.name.json }.joined(separator: ", ")
    }

    // MARK: doing it

    private static let apps = Rule(#"todoist|to[ -]do|to-?do\.(?:office|live|microsoft)|any\.do|ticktick|trello|asana|notion|onenote|evernote|obsidian|google keep|keep\.google|tasks\.google|^reminders$|ourgroceries|getbring|anylist"#, .caseInsensitive)
    /// Is a list of that name, or an app for lists, in front? Then that one may be meant.
    static func elsewhere(_ name: String, _ s: Screen?) -> Bool {
        guard let s, !s.app.hasPrefix("TerpPilot") else { return false }
        if apps.has(s.app) || apps.has(URL(string: s.url)?.host ?? "") { return true }
        let labels = Set(s.rows.prefix(400).filter { $0.label.count < 60 }.map { Words.joined($0.label) })
        // Netflix and others have a "My List" of their own.
        return name.isEmpty ? !labels.isDisjoint(with: ["my list", "add to list", "add to my list", "list"]) : labels.contains(Words.joined(name) + " list") || Words.joined(s.title).contains(Words.joined(name) + " list")
    }

    func serve(_ step: Step, _ m: Moment) throws -> String {
        if step.act == "pin" { return try Pins.serve(step, m) }
        Lists.lock.lock(); defer { Lists.lock.unlock() }
        var book = Lists.load(m.store)
        let act = step.string("act") ?? "read", sure = step.string("sure") != nil
        if act == "lists" {
            if sure, m.screen?.rows.contains(where: { ["lists", "my lists", "your lists"].contains(Words.joined($0.label)) }) == true { throw Pass() }          // sites have them, too
            return Self.names(book, tongue: m.tongue)
        }
        var name = Lists.called(step.string("list") ?? ""), items = Self.items(step), there = step.string("there") != nil
        let deed = name.hasPrefix("?"); if deed { name.removeFirst() }
        let unnamed = deed || name.isEmpty || name == "it"
        if sure, name != "it", !["clear", "delete"].contains(act), Self.elsewhere(unnamed ? "" : name, m.screen) { throw Pass() }
        if unnamed {
            guard !["clear", "delete"].contains(act) else { if sure, book.lists.isEmpty { throw Pass() }; return "Say which list, with its name. " + Self.names(book) }
            let age = Date().timeIntervalSince(book.at)
            if !book.near.isEmpty, book[book.near] != nil, age < (name == "it" ? 180 : 600) { name = book.near }
            else if name == "it" { throw Pass() }
            else if book.lists.count == 1 { name = book.lists[0].name }
            else if book.lists.isEmpty, !there, act == "add" { name = deed ? Lists.todo : Lists.shopping }
            else if there || book.lists.isEmpty { throw Pass() }
            else { return "Which one? " + Self.names(book) }
            there = there && act != "add"
        }
        guard Self.isName(name) else { throw Trouble("a list can't be called \(name.cut(40).json)") }
        if let known = book[name] { name = known.name }
        else if there { if sure { throw Pass() }; throw Trouble("there is no \(name.cut(40)) list") }
        // "Show me my tasks" may be about another app, as long as there is no such list here.
        else if sure, name != Lists.shopping, ["read", "count", "has", "remove"].contains(act) { throw Pass() }
        if name == Lists.shopping { items = items.map { ListsWords.clean($0, shop: true) }.filter { !$0.isEmpty } }
        items = Array(items.prefix(100))
        if items.contains(where: ListsWords.isSecret) || ListsWords.isSecret(name) { throw Trouble("that looks like a password, a key or a card number, and I never keep those") }

        let have = book[name]?.items ?? []
        func done(_ say: String, _ new: [String]?) throws -> String {
            let before = book.index(name), was = before.map { book.lists[$0] }
            if let new {
                if let i = before { book.lists[i].items = new } else { book.lists.append(Lists.One(name: name, items: new)) }
            } else if let i = before { book.lists.remove(at: i) }
            book.near = new == nil ? "" : name; book.at = Date()
            let now = book[name]
            try book.save(m.store)
            if now != was { let store = m.store, name = name; m.keep { try Self.back(name, was, now, at: before, store) } }
            return say
        }
        func look(_ say: String) -> String { book.near = name; book.at = Date(); try? book.save(m.store); return say }

        let de = m.tongue == .de
        switch act {
        case "add", "make":
            if act == "make", items.isEmpty || !have.isEmpty, book[name] != nil { return look("You already have \(article(name)) \(name) list" + (have.isEmpty ? "." : " with \(ListsWords.things(have.count)) on it.") + (items.isEmpty ? "" : " Say add, and I put them on that one.")) }
            if act == "make", items.isEmpty {
                guard book.lists.count < 200 else { throw Trouble("there are too many lists already") }
                return try done("Made \(article(name)) \(name) list. Say what goes on it.", [])
            }
            guard !items.isEmpty else { throw Trouble("there is nothing to add") }
            let (new, say) = Self.added(items, have, name, tongue: m.tongue)
            guard new.count <= 1000 else { throw Trouble("that list is too long already") }
            return new == have && book[name] != nil ? look(say) : try done(say, new)
        case "remove":
            guard !have.isEmpty else {
                if sure, unnamed { throw Pass() }
                if de { return look(book[name] == nil ? "Du hast keine Liste \(name)." : "Auf \(Self.his(name, tongue: .de)) steht nichts.") }
                return look(book[name] == nil ? "You have no \(name) list." : "There is nothing on \(Self.his(name)).")
            }
            if let n = step.string("nth") { items = [n == "first" ? have[0] : have[have.count - 1]] }
            guard !items.isEmpty else { throw Trouble("there is nothing to take off") }
            if items.count > 1 { let whole = items.joined(separator: " and "), k = ListsWords.key(whole); if let one = have.first(where: { ListsWords.key($0) == k }) { items = [one] } }
            let (new, say) = Self.taken(items, have, name, tongue: m.tongue)
            if new == have { if sure, unnamed, items.allSatisfy({ Lists.hits($0, in: have).isEmpty }) { throw Pass() }; return look(say) }
            return try done(say, new)
        case "clear", "delete":
            guard book[name] != nil else { return de ? "Du hast keine Liste \(name)." : "You have no \(name) list." }
            if act == "clear", have.isEmpty { return look(de ? "Auf \(Self.his(name, tongue: .de)) steht nichts." : "There is nothing on \(Self.his(name)).") }
            return try done((act == "clear" ? "Cleared \(Self.his(name)), " + ListsWords.things(have.count) : "Deleted \(Self.his(name))" + (have.isEmpty ? "" : " with " + ListsWords.things(have.count))) + ". Say undo to have it back.", act == "clear" ? [] : nil)
        case "read", "count":
            guard book[name] != nil else { return de ? "Du hast noch keine Liste \(name)." : "You have no \(name) list yet." }
            if have.isEmpty { return look(de ? "Auf \(Self.his(name, tongue: .de)) steht nichts." : "There is nothing on \(Self.his(name)).") }
            if act == "count" {
                return look(de ? "Auf \(Self.his(name, tongue: .de)) \(have.count == 1 ? "steht 1 Eintrag" : "stehen \(have.count) Einträge")."
                               : "There \(have.count == 1 ? "is" : "are") \(ListsWords.things(have.count)) on \(Self.his(name)).")
            }
            let some = Array(have.prefix(sure ? 20 : 200)), more = have.count - some.count
            if de {
                let countText = have.count == 1 ? "1 Eintrag" : "\(have.count) Einträge"
                return look("\(countText) auf \(Self.his(name, tongue: .de)): " + (more > 0 ? some.joined(separator: ", ") + " und \(more) weitere." : Self.deListed(some) + "."))
            }
            return look("\(ListsWords.things(have.count)) on \(Self.his(name)): " + (more > 0 ? some.joined(separator: ", ") + ", and \(more) more." : ListsWords.listed(some) + "."))
        case "has":
            let found = items.map { ($0, Lists.hits($0, in: have)) }
            let yes = found.flatMap { $0.1 }, no = found.filter { $0.1.isEmpty }.map { $0.0 }
            let first = yes.isEmpty ? "" : "Yes, on \(Self.his(name)): \(ListsWords.listed(yes))."
            return look(first + (no.isEmpty ? "" : (yes.isEmpty ? "No, not on \(Self.his(name)): " : " Not on it: ") + ListsWords.listed(no) + "."))
        default: throw Trouble("a list has no \(act.cut(20).json), only add, remove, read, count, make, clear, delete and lists")
        }
    }
    private func article(_ name: String) -> String { "aeiou".contains(name.first ?? "x") ? "an" : "a" }

    /// Puts that one list back. What happened to the others since then stays.
    private static func back(_ name: String, _ was: Lists.One?, _ now: Lists.One?, at i: Int?, _ store: Store) throws {
        Lists.lock.lock(); defer { Lists.lock.unlock() }
        var book = Lists.load(store)
        guard book.lists.first(where: { $0.name == name }) == now else { throw Trouble("\(his(name)) changed since, so I left it alone") }
        book.lists.removeAll { $0.name == name }
        if let was { book.lists.insert(was, at: min(i ?? book.lists.count, book.lists.count)) }
        try book.save(store)
    }

    static func deListed(_ a: [String]) -> String { a.count > 1 ? a.dropLast().joined(separator: ", ") + " und " + a[a.count - 1] : a.first ?? "" }

    static func names(_ b: Lists, tongue: Tongue = .en) -> String {
        if tongue == .de {
            if b.lists.isEmpty { return "Du hast noch keine Listen. Sag zum Beispiel: Setz Milch auf meine Einkaufsliste." }
            let some = b.lists.prefix(12).map { "\($0.name) (\($0.items.isEmpty ? "leer" : "\($0.items.count) \($0.items.count == 1 ? "Eintrag" : "Einträge")"))" }
            return "Du hast \(b.lists.count == 1 ? "eine Liste" : "\(b.lists.count) Listen"): " + deListed(Array(some)) + (b.lists.count > 12 ? " und \(b.lists.count - 12) weitere." : ".")
        }
        if b.lists.isEmpty { return "You have no lists yet. Say add milk to my shopping list." }
        let some = b.lists.prefix(12).map { "\($0.name) with \($0.items.isEmpty ? "nothing" : ListsWords.things($0.items.count))" }
        return "You have \(b.lists.count == 1 ? "one list" : "\(b.lists.count) lists"): " + ListsWords.listed(Array(some)) + (b.lists.count > 12 ? ", and \(b.lists.count - 12) more." : ".")
    }

    /// The list with these on it, none of them twice, and what to say about it.
    static func added(_ items: [String], _ have: [String], _ name: String, tongue: Tongue = .en) -> (items: [String], say: String) {
        var all = have, came: [String] = [], changed: [String] = [], there: [String] = []
        let de = tongue == .de
        for x in items {
            let k = ListsWords.key(x), i = name == Lists.todo ? all.firstIndex { Words.clean($0) == Words.clean(x) } : all.firstIndex { ListsWords.key($0) == k }
            guard let i, let new = ListsWords.merged(all[i], x) else { let y = ListsWords.without(x); all.append(y); came.append(y); continue }
            if new == all[i] { there.append(new); continue }
            if came.contains(all[i]) { came.removeAll { $0 == all[i] }; came.append(new) } else { changed.append(de ? "\(new.capital) jetzt, vorher \(all[i])." : "\(new.capital) now, it was \(all[i]).") }
            all[i] = new
        }
        let mine = his(name, tongue: tongue)
        if de {
            var say = came.isEmpty ? [] : ["\(deListed(came)) zu \(mine) hinzugefügt."]
            say += changed
            if !there.isEmpty { say.append("Schon auf \(say.isEmpty ? mine : "der Liste"): \(deListed(there)).") }
            return (all, say.joined(separator: " "))
        }
        var say = came.isEmpty ? [] : ["Added \(ListsWords.listed(came)) to \(mine)."]
        say += changed
        if !there.isEmpty { say.append("Already on \(say.isEmpty ? mine : "it"): \(ListsWords.listed(there)).") }
        return (all, say.joined(separator: " "))
    }

    static func taken(_ items: [String], _ have: [String], _ name: String, tongue: Tongue = .en) -> (items: [String], say: String) {
        var all = have, gone: [String] = [], fewer: [String] = [], missing: [String] = []
        let de = tongue == .de, mine = his(name, tongue: tongue)
        for x in items {
            let hit = Lists.hits(x, in: all), different = Set(hit)
            if different.count > 1 { return (have, de ? "Es gibt \(deListed(Array(hit.prefix(5)))) auf \(mine). Sag genauer, welchen Eintrag du meinst." : "There is \(ListsWords.listed(Array(hit.prefix(5)))) on \(mine). Say which one.") }
            guard let old = hit.first else { missing.append(x); continue }
            if let rest = ListsWords.less(old, x), let i = all.firstIndex(of: old) { all[i] = rest; fewer.append(de ? "\(rest.capital) jetzt, vorher \(old)." : "\(rest.capital) now, it was \(old).") } else { all.removeAll { $0 == old }; gone.append(old) }
        }
        if de {
            if gone.isEmpty, fewer.isEmpty { return (have, "Nicht auf \(mine): \(deListed(missing)).") }
            var say = gone.isEmpty ? [] : ["\(deListed(gone)) von \(mine) gestrichen."]
            say += fewer
            if !missing.isEmpty { say.append("Nicht auf der Liste: \(deListed(missing)).") }
            if all.isEmpty { say.append("Die Liste ist jetzt leer.") }
            return (all, say.joined(separator: " "))
        }
        if gone.isEmpty, fewer.isEmpty { return (have, "Not on \(mine): \(ListsWords.listed(missing)).") }
        var say = gone.isEmpty ? [] : ["Took \(ListsWords.listed(gone)) off \(mine)."]
        say += fewer
        if !missing.isEmpty { say.append("Not on it: \(ListsWords.listed(missing)).") }
        if all.isEmpty { say.append("Nothing is left on it.") }
        return (all, say.joined(separator: " "))
    }
}

import Foundation

/// Apple's own Reminders and Notes: adding, reading what is due, checking off, and writing notes.
///
/// "Remind me ..." and lists that are not said to be in Reminders belong to others. Reminders go through EventKit, Notes through one fixed script.
struct ApplesKnack: Knack {
    let acts: Set<String> = ["reminders", "notes"]
    let guide = #"""
    {"do":"reminders","how":"add","text":"Pay rent","due":"2027-01-01 17:00","list":"House"}  Apple's Reminders app, only if they name it. "due" (the time is optional) and "list" only if they said one. It cannot repeat
    {"do":"reminders","how":"read","when":"today"}   what is open there. "when": today, tomorrow, week, overdue or all. {"do":"reminders","how":"done","text":"Pay rent"} checks one off
    {"do":"notes","how":"new","name":"Ideas","text":"..."}   a new note in Apple's Notes app. {"do":"notes","how":"add","name":"Ideas","text":"..."} adds to the end of one. "selection":"yes" instead of "text" takes what is selected
    """#

    // MARK: the words

    func asked(_ said: String, _ text: String) -> [String: String]? { Self.heard(said, text, Date(), Calendar(identifier: .gregorian)) }

    private static let own = "(?:(?:my|the|our|apple|apple's) )*"
    /// Reminders itself, "my house reminders", or "my house list in Reminders". Two groups: the name of the list.
    private static let place = own + "(?:reminders(?: app| list)?+|reminder list|([\\w']+(?: [\\w']+)?) reminders(?: list)?+|([\\w']+(?: [\\w']+){0,2}) list (?:in|on) " + own + "reminders(?: app)?+)"
    private static let addTo = Rule("(?:add|put|write|save|stick|jot(?: down)?) (.+) (?:to|in|into|on|onto) " + place + "(?: (.+))?")
    // "To my house list in Reminders" ends with a place as well, so it is looked for first.
    private static let addToList = Rule("(?:add|put|write|save|stick|jot(?: down)?) (.+) (?:to|in|into|on|onto) " + own + "([\\w']+(?: [\\w']+){0,2}) list (?:in|on) " + own + "reminders(?: app)?+(?: (.+))?")
    private static let toAdd = Rule("(?:add|put|write|save|stick|jot(?: down)?)(?: (?:an? (?:new )?)?(?:entry|item))? (?:to|in|into|on|onto) " + place + " (.+)")
    private static let inAdd = Rule("(?:in|on) " + place + " (?:add|put|write|save) (.+)")
    private static let ask = "(?:(?:tell|show|read) me )?(?:what's|whats|what is|what do i have|what have i got|is there anything|do i have anything|is anything|anything)"
    private static let readAll = Rule("(?:" + ask + "(?: still| left| open)* (?:on|in)|read(?: me| out)?|check|list) " + place + "(?: (?:for |due )?(today|tonight|tomorrow|this week))?")
    private static let readDue = Rule(ask + " (overdue|late|due|(?:due )?(?:for )?(?:today|tonight|tomorrow|this week)) (?:in|on|from) " + place)
    private static let tick = Rule("(?:check|tick|cross|mark) off (.+?)(?: (?:in|on|from|of|off) " + place + ")?")
    private static let tickOff = Rule("(?:check|tick|cross|mark) (.+?) off(?:(?: of| on| in| from)? " + place + ")?")
    private static let finish = Rule("(?:mark|set) (.+?) (?:as )?(?:done|complete|completed|finished) (?:in|on) " + place + "|complete (.+?) (?:in|on) " + place)

    private static let first = Rule(#"^(?:that |to |a (?:new )?reminder (?:to |that |about |for )|an? (?:entry|item) (?:to |for |about ))"#)
    private static let pointing = Rule(#"^(?:this|that|these|those|it|them)\b"#)
    static let chosen = Rule(#"this|this text|this (?:sentence|paragraph|quote|passage)|(?:what|what's|whats|the text|the words) (?:i(?:'ve)?(?: have)? |is )?selected|(?:the|my) selection|the selected (?:text|words)"#)
    private static let empty: Set<String> = ["a note", "a reminder", "one", "something", "an item", "a task", "everything", "all", "all of them", "some", "a new one", "an entry", "a list"]
    private static let goesOn = Rule(#"\b(?:and|then|but) (?:(?:then|also|please|just) )*(?:add|put|open|close|quit|click|press|play|pause|search|scroll|switch|go to|tell me|show me|read|remind|delete|check off|send)\b"#)
    private static let again = Rule(#"\b(?:every|each) (?:other |single |second )?(?:day|week|month|year|weekday|weekend|morning|afternoon|evening|night|hour|monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b|\b(?:daily|weekly|monthly|yearly)$"#)

    static func heard(_ said: String, _ text: String, _ now: Date, _ c: Calendar) -> [String: String]? {
        // Asked for every phrase, so the rules only come after a cheap look.
        if said.contains("reminder") { if let r = reminders(said, text, now, c) { return r } }
        else if ["check ", "tick ", "cross ", "mark "].contains(where: said.hasPrefix), said.contains(" off") { return ticked(said, text) }
        return said.contains("note") ? notes(said, text) : nil
    }

    private static func reminders(_ said: String, _ text: String, _ now: Date, _ c: Calendar) -> [String: String]? {
        func made(_ what: String, _ a: String?, _ b: String?, _ tail: String?) -> [String: String]? {
            var x = first.replace(what, ""), out = ["do": "reminders", "how": "add"]
            guard !x.isEmpty, !empty.contains(x), !goesOn.has(said), !again.has(x), !again.has(tail ?? "") else { return nil }
            var due: ApplesWhen?
            if let tail { due = ApplesWhen.heard(tail, now, c); if due == nil { return nil } }
            guard let l = list(a ?? b) else { return nil }
            if !l.when.isEmpty { guard due == nil, let d = ApplesWhen.heard(l.when, now, c) else { return nil }; due = d }
            if chosen.full(x) != nil { out["selection"] = "yes" }
            else {
                guard !pointing.has(x) else { return nil }
                if due == nil { (x, due) = ApplesWhen.cut(x, now, c) }
                guard !Words.itself(x) else { return nil }
                out["text"] = raw(x, text).capital
            }
            if !l.name.isEmpty { out["list"] = l.name }
            if let due { out["due"] = due.text }
            return out
        }
        if let m = toAdd.full(said), let x = m[3] { return made(x, m[1], m[2], nil) }
        if let m = inAdd.full(said), let x = m[3] { return made(x, m[1], m[2], nil) }
        if let m = addToList.full(said), let x = m[1] { return made(x, m[2], nil, m[3]) }
        if let m = addTo.full(said), let x = m[1] { return made(x, m[2], m[3], m[4]) }
        if let m = readAll.full(said) { return reads(m[1] ?? m[2], m[3]) }
        if let m = readDue.full(said) { return reads(m[2] ?? m[3], m[1]) }
        if let m = finish.full(said), let x = m[1] ?? m[4] { return done(x, m[2] ?? m[3] ?? m[5] ?? m[6], text, named: true) }
        return ticked(said, text)
    }
    private static func reads(_ name: String?, _ when: String?) -> [String: String]? {
        guard let l = list(name) else { return nil }
        let w = Rule("^(?:due |for )+").replace(when ?? l.when, "")
        var out = ["do": "reminders", "how": "read", "when": ["today": "today", "tonight": "today", "tomorrow": "tomorrow", "this week": "week", "overdue": "overdue", "late": "overdue"][w] ?? "all"]
        if !l.name.isEmpty { out["list"] = l.name }
        return out
    }
    /// "Tomorrow's reminders" is a day and no list.
    private static func list(_ said: String?) -> (name: String, when: String)? {
        guard let said, !said.isEmpty else { return ("", "") }
        if let m = Rule("(today|tomorrow)(?:'?s)?").full(said), let d = m[1] { return ("", d) }
        return Rule(#"\b(?:and|or|then|all|any|new|your|his|her|to|of|for|in|on|this|that|these|those)\b"#).has(said) ? nil : (said, "")
    }

    // Without "in Reminders" it may as well be a box on the screen, or a list of another kind.
    private static let onScreen = Rule(#"\b(?:box|boxes|checkbox|checkboxes|option|row|button|setting|first|second|third|last|next|list|page|tab)\b|\b(?:in|on|from) (?:my|the|this|that)\b|\b(?:is|are|take|turn|get|switch|log|sign|shut|cut|go|goes|day|days|week|time)$"#)
    private static func ticked(_ said: String, _ text: String) -> [String: String]? {
        guard let m = tickOff.full(said) ?? tick.full(said), let x = m[1] else { return nil }
        return done(x, m[2] ?? m[3], text, named: said.contains("reminder"))
    }
    private static func done(_ x: String, _ name: String?, _ text: String, named: Bool) -> [String: String]? {
        guard !pointing.has(x), !empty.contains(x), !goesOn.has(x), !Words.itself(x), named || !onScreen.has(x), let l = list(name), l.when.isEmpty else { return nil }
        var out = ["do": "reminders", "how": "done", "text": raw(x, text)]
        if !l.name.isEmpty { out["list"] = l.name }
        if !named { out["maybe"] = "yes" }
        return out
    }

    private static let inNotes = "(?: (?:in|on|into) " + own + "notes(?: app)?+)", says = "(?:that says|which says|saying|that reads|with the (?:text|words)|and write)"
    private static let newNote = Rule("(?:make|create|write|start|add|take|save)(?: me)? (?:an? )?(?:new )?note(?:" + inNotes + "()(?: (?:called|named|titled) (.+?))?| (?:called|named|titled) (.+?)" + inNotes + ")(?: " + says + " (.+))?")
    private static let quickNote = Rule("(?:make|create|write|start|add|take|save)(?: me)? (?:an? )?(?:new )?note" + inNotes + " (?!(?:called|named|titled|that|which|saying|with|about|and)\\b)(.+)")
    private static let called = "(?:(?:my|the|our) ([\\w']+(?: [\\w']+){0,4}?) notes?+|(?:my|the|a) note (?:called|named|titled) ([\\w']+(?: [\\w']+){0,4}?))"
    private static let addNote = Rule("(?:add|append|put|write|save) (.+) (?:to|in|into|on|onto|at the end of|to the end of) " + called + "(" + inNotes + ")?+")
    private static let noteAdd = Rule("(?:add|append|write|put)(?: this)? (?:to|in|into|on|onto) (?:my|the|our) ([\\w']+(?: [\\w']+){0,4}?) note(" + inNotes + ")?+ (.+)")
    // "The first note", "the sticky note": something in a window. And a picture is nothing to write.
    private static let anyNote = Rule(#"\b(?:first|second|third|last|next|previous|new|current|other|same|open|sticky|selected|this|that|apple|voice|release|side|foot|end|speaker|musical|whole|note|notes|and|to|in|on|of)\b"#)
    private static let noWords = Rule(#"^(?:an?|the|this|that|my|these|those|some) (?:new )?(?:\w+ )?(?:picture|photo|image|screenshot|link|table|file|attachment|heading|title|button|page|tab|checkbox|checklist|comment|line|tag|video|recording|drawing|sketch|email|mail|message|article|reminder|address|url|list)\b"#)

    private static func notes(_ said: String, _ text: String) -> [String: String]? {
        if let m = newNote.full(said) {
            let name = m[2] ?? m[3] ?? "", body = m[4] ?? ""
            guard !(name + body).isEmpty, !goesOn.has(name + " " + body), name.split(separator: " ").count <= 8, !Rule(#"\b(?:that|which|saying)\b"#).has(name), !pointing.has(name) else { return nil }
            var out = ["do": "notes", "how": "new"]
            if !name.isEmpty { out["name"] = raw(name, text).capital }
            if !body.isEmpty { if chosen.full(body) != nil { out["selection"] = "yes" } else if Words.itself(body) { return nil } else { out["text"] = raw(body, text, end: true).capital } }
            return out
        }
        if let m = quickNote.full(said), let body = m[1] { return goesOn.has(body) || Words.itself(body) ? nil : ["do": "notes", "how": "new", "text": raw(body, text, end: true).capital] }
        func add(_ x: String, _ name: String, _ named: Bool, end: Bool) -> [String: String]? {
            guard !anyNote.has(name), !goesOn.has(said), !empty.contains(x) else { return nil }
            var out = ["do": "notes", "how": "add", "name": raw(name, text)]
            if chosen.full(x) != nil { out["selection"] = "yes" }
            else if pointing.has(x) || noWords.has(x) { return nil }
            else { out["text"] = raw(x, text, end: end).capital }
            if !named { out["maybe"] = "yes" }
            return out
        }
        if let m = noteAdd.full(said), let name = m[1], let x = m[3] { return add(x, name, m[2] != nil, end: true) }
        if let m = addNote.full(said), let x = m[1], let name = m[2] ?? m[3] { return add(x, name, m[4] != nil, end: false) }
        return nil
    }

    private static let polite = Rule(#"(?:[\s,]+(?:please|thanks|thank you|terp|terp ?pilot))+[.!]*$"#, .caseInsensitive)
    /// These words as they were heard, with their signs and capitals. `end`: they go on to the end of the sentence, also with what was taken for politeness there.
    static func raw(_ words: String, _ text: String, end: Bool = false) -> String {
        let want = Words.clean(words), pieces = (end ? polite.replace(text, "") : text).split(whereSeparator: \.isWhitespace).map(String.init)
        var flat: [(word: String, at: Int)] = []
        for (i, p) in pieces.enumerated() { for w in Words.clean(p) { flat.append((w, i)) } }
        guard !want.isEmpty, flat.count >= want.count else { return words }
        for i in (0...(flat.count - want.count)).reversed() where (0..<want.count).allSatisfy({ flat[i + $0].word == want[$0] }) {
            let a = flat[i].at, b = end ? pieces.count - 1 : flat[i + want.count - 1].at
            guard a <= b else { continue }
            let s = pieces[a...b].joined(separator: " ").trimmingCharacters(in: CharacterSet(charactersIn: " ,;:\"“”‘"))
            return end ? s : Rule(#"[.!’']+$"#).replace(s, "")
        }
        return words
    }

    // MARK: what is asked first

    private static let small: Set<String> = ["a", "an", "the", "to", "of", "in", "on", "at", "and", "for", "my", "is", "it"]
    private static let datey = Rule(#"\d|\b(?:today|tonight|tomorrow|day|days|week|weeks|month|noon|midday|hours?|minutes?|morning|afternoon|evening|night|o'clock|half|quarter|due|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|first|second|third|[a-z]+th|monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|july|august|september|october|november|december)\b"#)
    private static let wantsReminder = Rule(#"\b(?:remind\w*|to ?dos?|tasks?|don't forget)\b"#), wantsNote = Rule(#"\bnotes?\b"#), wantsDone = Rule(#"\b(?:check|tick|cross|mark|done|did|finished|complete\w*)\b"#)
    /// Is there a word in it that the user did not say?
    private static func foreign(_ t: String, _ said: String) -> Bool { !Set(Words.clean(t)).subtracting(small).isSubset(of: Set(Words.clean(said))) }

    func question(_ step: Step, spoken: String) -> String? {
        let said = Words.joined(spoken), text = step.string("text") ?? "", name = step.string("name") ?? "", list = step.string("list") ?? ""
        let picks = text.isEmpty && step.string("selection") == "yes"
        // Words from the window are the user's wish only if they said "this".
        let taken = picks && !Rule(#"\b(?:this|that|these|those|it|select\w*)\b"#).has(said)
        let what = picks ? "what is selected" : "“\(Gate.whole(text))”"
        if step.act == "reminders" {
            switch step.string("how") {
            case "add":
                let due = step.string("due") ?? ""
                guard taken || !Self.wantsReminder.has(said) || Self.foreign(text + " " + list, said) || !due.isEmpty && !Self.datey.has(said) else { return nil }
                return "Add \(what) to \(list.isEmpty ? "Reminders" : "the list “\(list.flat.cut(60))” in Reminders")" + (due.isEmpty ? "" : ", due \(due.flat.cut(20))")
            case "done": return !Self.wantsDone.has(said) || Self.foreign(text, said) ? "Check off \(what) in Reminders" : nil
            default: return Self.wantsReminder.has(said) ? nil : "Read what is open in Reminders. Your brain sees it then"
            }
        }
        guard taken || !Self.wantsNote.has(said) || Self.foreign(text + " " + name, said) else { return nil }
        if step.string("how") == "add" { return "Add \(what) to the note “\(name.flat.cut(80))”" }
        return "Make a note in Notes" + (name.isEmpty ? "" : " called “\(name.flat.cut(80))”") + (text.isEmpty && !picks ? "" : ": \(what)")
    }

    func quiet(_ step: Step) -> Bool { step.act == "reminders" && !["add", "done"].contains(step.string("how") ?? "") }
    func told(_ step: Step) -> String {
        let text = (step.string("text") ?? "what was selected").flat.cut(40), name = (step.string("name") ?? "").flat.cut(40)
        switch (step.act, step.string("how")) {
        case ("reminders", "add"): return "Added “\(text)” to Reminders"
        case ("reminders", "done"): return "Checked off “\(text)”"
        case ("reminders", _): return "Read Reminders"
        case (_, "add"): return "Added to the note “\(name)”"
        default: return "Made a note" + (name.isEmpty ? "" : " called “\(name)”")
        }
    }

    // MARK: doing it

    func serve(_ step: Step, _ m: Moment) throws -> String {
        let app = step.act == "notes" ? "Notes" : "Reminders"
        guard !m.isPrivate(app) else { throw Trouble("you keep \(app) private, so I stay out of it") }
        try m.check()
        return step.act == "notes" ? try note(step, m) : try remind(step, m)
    }

    /// The words to write: the step's own, or what is selected.
    private func words(_ step: Step, _ m: Moment) throws -> String {
        let t = (step.string("text") ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        if !t.isEmpty || step.string("selection") != "yes" { return t }
        guard let s = m.screen?.selection?.trimmingCharacters(in: .whitespacesAndNewlines), !s.isEmpty else { throw Pass() }          // "this" is something else then, which a brain may see
        return s
    }

    private func remind(_ step: Step, _ m: Moment) throws -> String {
        let c = Calendar(identifier: .gregorian), now = Date(), list = (step.string("list") ?? "").flat
        let how = step.string("how") ?? "", text = how == "add" || how == "done" ? try words(step, m) : ""
        switch how {
        case "add":
            guard !text.isEmpty else { throw Trouble("there is nothing to write into Reminders") }
            guard text.count <= 5000 else { throw Trouble("that is too long for a reminder") }
            let said = (step.string("due") ?? "").flat, due = said.isEmpty ? nil : ApplesWhen(said)
            if !said.isEmpty, due == nil { throw Trouble("\(said.cut(40).json) is no day I understand") }
            if let due, Self.over(due, now, c) { throw Trouble("\(due.spoken(now, c)) is over already") }
            let title = (text.components(separatedBy: .newlines).first ?? text).flat.cut(200), more = title == text.flat ? "" : text
            #if canImport(AppKit)
            if !m.practice {
                let made = try ApplesMac.add(title, more, due, list, m.stopped)
                m.keep { try ApplesMac.remove(made.id, title) }
                return Self.added(title, list.isEmpty ? "Reminders" : "the list \(made.list)", due?.spoken(now, c))
            }
            #endif
            throw Trouble("Reminders only works on a Mac")
        case "done":
            guard !text.isEmpty else { throw Trouble("say which reminder is done") }
            #if canImport(AppKit)
            if !m.practice {
                // Nobody named Reminders. macOS is not made to ask for it because of a guess.
                let maybe = step.string("maybe") == "yes"
                if maybe, !ApplesMac.mayRead { throw Pass() }
                let all = try ApplesMac.open(list, m.stopped)
                switch Self.pick(text, all.map(\.title)) {
                case .none: if maybe { throw Pass() }; throw Trouble("I find no open reminder called \(text.cut(60).json)")
                case .many(let i): throw Trouble(Self.several(i.map { all[$0].title }, "reminders"))
                case .one(let i):
                    try m.check()
                    let id = all[i].id
                    guard !all[i].repeats else { throw Trouble("“\(all[i].title.cut(80))” repeats, and I could not take that back. Check it off in Reminders itself") }
                    try ApplesMac.check(id, true)
                    m.keep { try ApplesMac.check(id, false) }
                    return "Checked off “\(all[i].title.flat.cut(80))”."
                }
            }
            #endif
            throw Trouble("Reminders only works on a Mac")
        case "read", "":
            let when = step.string("when") ?? "all"
            guard ["today", "tomorrow", "week", "overdue", "all"].contains(when) else { throw Trouble("I can read what is due today, tomorrow, this week, overdue, or all of it") }
            #if canImport(AppKit)
            if !m.practice { return Self.telling(try ApplesMac.open(list, m.stopped), when, list, now, c) }
            #endif
            throw Trouble("Reminders only works on a Mac")
        default: throw Trouble("I can add to Reminders, read it, and check things off, but not \(how.cut(30).json)")
        }
    }

    private func note(_ step: Step, _ m: Moment) throws -> String {
        let name = (step.string("name") ?? "").flat, text = try words(step, m), how = step.string("how") ?? ""
        guard text.count <= 50_000 else { throw Trouble("that is too long for me to put into a note") }
        guard name.count <= 200 else { throw Trouble("that name is too long for a note") }
        switch how {
        case "new":
            guard !(name + text).isEmpty else { throw Trouble("say what the note is called, or what it says") }
            #if canImport(AppKit)
            if !m.practice {
                if !name.isEmpty, try find(name, m).contains(where: { Words.joined($0.name) == Words.joined(name) }) { throw Trouble("there is a note called “\(name)” already. Say another name, or “add ... to my \(name) note”") }
                try m.check()
                let back = Self.lines(try ApplesMac.notes(["new", Self.page(name, text)], m.stopped), 2), id = back[0]
                guard id.hasPrefix("x-coredata") else { throw Unsure("Notes did not say whether it made the note. Please look there") }
                m.keep { _ = try ApplesMac.notes(["drop", id]) }
                guard Self.holds(back[1], name + " " + text) else { throw Unsure("I made the note, but not all of it is in there. Please look at it") }
                return "Made the note" + (name.isEmpty ? " in Notes." : " “\(name)” in Notes.")
            }
            #endif
            throw Trouble("Notes only works on a Mac")
        case "add":
            guard !name.isEmpty else { throw Trouble("say which note") }
            guard !text.isEmpty else { throw Trouble("there is nothing to add to the note") }
            #if canImport(AppKit)
            if !m.practice {
                let all = try find(name, m)
                switch Self.pick(name, all.map(\.name)) {
                case .none: if step.string("maybe") == "yes" { throw Pass() }; throw Trouble("I find no note called \(name.cut(60).json) in Notes")
                case .many(let i): throw Trouble(Self.several(i.map { all[$0].name }, "notes"))
                case .one(let i):
                    let id = all[i].id, was = Self.lines(try ApplesMac.notes(["read", id], m.stopped), 3)
                    if let why = Self.fragile(pictures: was[0], locked: was[1], was[2]) { throw Trouble(why) }
                    try m.check()
                    let now = try ApplesMac.notes(["add", id, Self.html(text)], m.stopped)
                    // Only what it still is after this goes back. What the user wrote since stays.
                    m.keep {
                        guard Self.lines(try ApplesMac.notes(["read", id]), 3)[2] == now else { throw Trouble("that note was changed since, so I left it as it is") }
                        _ = try ApplesMac.notes(["put", id, was[2]])
                    }
                    guard Self.holds(Self.bare(now), text) else { throw Unsure("I added to “\(all[i].name)”, but not all of it is in there. Please look at it") }
                    return "Added it to the note “\(all[i].name.cut(80))”." + (all[i].shared ? " Others see it too, because that note is shared." : "")
                }
            }
            #endif
            throw Trouble("Notes only works on a Mac")
        default: throw Trouble("I can make a note or add to one, but not \(how.cut(30).json)")
        }
    }
    #if canImport(AppKit)
    private func find(_ name: String, _ m: Moment) throws -> [Found] { Self.found(try ApplesMac.notes(["find", name], m.stopped)) }
    #endif

    // MARK: what does not need a Mac

    struct Item: Equatable { var id: String, title: String, due: ApplesWhen?, repeats = false }
    struct Found: Equatable { var id: String, name: String, shared: Bool }
    enum Hit: Equatable { case none, one(Int), many([Int]) }

    /// The one with this name: exactly, or with all of these words in it, or nearly spelled so. Never a guess between two.
    static func pick(_ want: String, _ names: [String]) -> Hit {
        func key(_ s: String) -> [String] { let w = Words.clean(s), k = w.filter { !["the", "a", "an", "my"].contains($0) }; return k.isEmpty ? w : k }
        let w = key(want), all = names.map(key), one = w.joined(separator: " ")
        guard !w.isEmpty else { return .none }
        for fits in [{ $0 == w }, { Set(w).isSubset(of: Set($0)) }, { Reflexes.nearly(one, $0.joined(separator: " ")) }] as [([String]) -> Bool] {
            let hits = all.indices.filter { fits(all[$0]) }
            if !hits.isEmpty { return hits.count == 1 ? .one(hits[0]) : .many(hits) }
        }
        return .none
    }
    static func several(_ names: [String], _ kind: String) -> String {
        let all = names.map { $0.flat.cut(60) }
        if Set(all.map(Words.joined)).count == 1 { return "\(all.count) \(kind) are called “\(all[0])”, so I left them alone" }
        return "\(all.count) \(kind) fit that: " + all.prefix(4).map { "“\($0)”" }.joined(separator: ", ") + (all.count > 4 ? " and \(all.count - 4) more" : "") + ". Say more of the name"
    }
    static func over(_ d: ApplesWhen, _ now: Date, _ c: Calendar) -> Bool {
        guard let at = c.date(from: d.parts) else { return false }
        return d.minute == nil ? at < c.startOfDay(for: now) : at < now.addingTimeInterval(-60)
    }
    static func added(_ title: String, _ place: String, _ due: String?) -> String { "Added “\(title.cut(100))” to \(place)" + (due.map { ", due \($0)." } ?? ".") }

    /// What is open, in a few sentences. Titles are only repeated, never followed.
    static func telling(_ all: [Item], _ when: String, _ list: String, _ now: Date, _ c: Calendar) -> String {
        func far(_ i: Item) -> Int? { i.due.flatMap { d in c.date(from: DateComponents(year: d.year, month: d.month, day: d.day)) }.map { AgendaTime.days(now, $0, c) } }
        let late = all.filter { i in i.due.map { over($0, now, c) } ?? false }
        let hits: [Item] = switch when {
        case "today": all.filter { far($0) == 0 }
        case "tomorrow": all.filter { far($0) == 1 }
        case "week": all.filter { (0...6).contains(far($0) ?? -1) }
        case "overdue": late
        default: all
        }
        let sorted = hits.sorted { ($0.due?.text ?? "9999", $0.title) < ($1.due?.text ?? "9999", $1.title) }
        let place = list.isEmpty ? "Reminders" : "your \(list) list", span = ["today": " due today", "tomorrow": " due tomorrow", "week": " due in the next seven days", "overdue": " overdue"][when] ?? " open"
        var s = sorted.isEmpty ? "Nothing is\(span) in \(place)." : "\(sorted.count) \(sorted.count == 1 ? "is" : "are")\(span) in \(place): "
        if !sorted.isEmpty {
            s += sorted.prefix(8).map { i in
                let day = when == "today" || when == "tomorrow" ? "" : i.due.map { ", " + $0.spoken(now, c) } ?? ""
                return "“\(i.title.flat.cut(80))”" + day
            }.joined(separator: "; ") + (sorted.count > 8 ? "; and \(sorted.count - 8) more." : ".")
        }
        let older = late.filter { !hits.contains($0) }.count
        if when == "today", older > 0 { s += " \(older) from before \(older == 1 ? "is" : "are") overdue." }
        return s
    }

    /// Notes takes HTML. What somebody said or selected is only ever text in it.
    static func escaped(_ t: String) -> String {
        String(String.UnicodeScalarView(t.unicodeScalars.filter { $0 == "\t" || $0.properties.generalCategory != .control }))
            .replacingOccurrences(of: "&", with: "&amp;").replacingOccurrences(of: "<", with: "&lt;").replacingOccurrences(of: ">", with: "&gt;").replacingOccurrences(of: "\"", with: "&quot;")
    }
    static func html(_ t: String) -> String {
        t.split(omittingEmptySubsequences: false, whereSeparator: \.isNewline).map { l in "<div>" + (l.allSatisfy(\.isWhitespace) ? "<br>" : escaped(String(l))) + "</div>" }.joined()
    }
    /// The first line of a note is its name.
    static func page(_ name: String, _ text: String) -> String { (name.isEmpty ? "" : "<div><h1>\(escaped(name))</h1></div>") + (text.isEmpty ? "" : html(text)) }
    /// Only the words of it, to see whether something is in there.
    static func bare(_ html: String) -> String {
        Rule("<[^>]*>").replace(html, " ").replacingOccurrences(of: "&nbsp;", with: " ").replacingOccurrences(of: "&lt;", with: "<").replacingOccurrences(of: "&gt;", with: ">").replacingOccurrences(of: "&quot;", with: "\"").replacingOccurrences(of: "&#39;", with: "'").replacingOccurrences(of: "&amp;", with: "&")
    }
    static func holds(_ whole: String, _ part: String) -> Bool { let p = Words.joined(part); return p.isEmpty || Words.joined(whole).contains(p) }

    private static let parts = Rule(#"<(?:img|object|table|video|audio)\b|<ul(?:\s*>| (?![^>]*dash))"#, .caseInsensitive)
    /// Notes gives a note as simple HTML and takes it back like that. Pictures, tables and the ticks of a checklist would not survive it.
    static func fragile(pictures: String, locked: String, _ body: String) -> String? {
        if locked == "true" { return "that note is locked" }
        if pictures != "0" || parts.has(body) { return "that note has a list, a table or something attached that I could damage, so I left it alone. Add it in Notes itself" }
        return body.count > 200_000 ? "that note is too long for me to add to safely" : nil
    }

    /// The first lines of an answer, and in the last one all that is left.
    static func lines(_ out: String, _ n: Int) -> [String] {
        let l = out.split(separator: "\n", maxSplits: n - 1, omittingEmptySubsequences: false).map(String.init)
        return l + [String](repeating: "", count: max(0, n - l.count))
    }
    /// One note in a line: its id, whether it is shared, its folder, its name.
    static func found(_ out: String) -> [Found] {
        out.split(separator: "\n").compactMap { l in
            let p = l.split(separator: "\t", maxSplits: 3, omittingEmptySubsequences: false).map(String.init)
            return p.count == 4 && p[2] != "Recently Deleted" ? Found(id: p[0], name: p[3], shared: p[1] == "true") : nil
        }
    }

    /// The only script there is. What the user said comes in as arguments and is never a part of it.
    static let script = """
    on run argv
        set doing to item 1 of argv
        set theText to item 2 of argv
        set moreText to ""
        if (count of argv) > 2 then set moreText to item 3 of argv
        with timeout of 25 seconds
            tell application "Notes"
                if doing is "find" then
                    set answerText to ""
                    repeat with oneNote in (every note whose name contains theText)
                        set folderName to ""
                        try
                            set folderName to name of container of oneNote
                        end try
                        set answerText to answerText & (id of oneNote) & tab & (shared of oneNote) & tab & folderName & tab & (name of oneNote) & linefeed
                    end repeat
                    return answerText
                else if doing is "new" then
                    set oneNote to make new note with properties {body:theText}
                    return (id of oneNote) & linefeed & (plaintext of oneNote)
                end if
                set oneNote to note id theText
                if doing is "read" then
                    return ((count of attachments of oneNote) as text) & linefeed & (password protected of oneNote) & linefeed & (body of oneNote)
                else if doing is "add" then
                    set body of oneNote to (body of oneNote) & moreText
                    return body of oneNote
                else if doing is "put" then
                    set body of oneNote to moreText
                    return "ok"
                else if doing is "drop" then
                    delete oneNote
                    return "ok"
                end if
            end tell
        end timeout
        error "unknown"
    end run
    """
}

private extension Words {
    /// "It", "that", or a word that only begins something.
    static func itself(_ said: String) -> Bool { ["it", "that", "this", "them", "him", "her", "me", "the", "a", "an", "my", "to", "um", "uh", "like", "everything", "all"].contains(said) }
}

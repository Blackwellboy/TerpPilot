import Foundation

/// The windows of this Mac, all of them. The tests have some made of plain values.
protocol LayoutsRoom: AnyObject {
    func screens() -> [LayoutsScreen]
    /// From front to back, without password managers, panels and Terp itself.
    func windows() -> [LayoutsWindow]
    /// Gives where it stands afterwards.
    func move(_ id: Int, to: CGRect) throws -> CGRect
    func set(_ id: Int, small: Bool)
    func set(_ id: Int, full: Bool)
    func raise(_ id: Int)
    /// Starts the app. False if it is not on this Mac.
    func open(_ bundle: String, _ app: String) -> Bool
    func wait(_ seconds: Double)
}

/// Window layouts with a name, and more places for a window than left and right.
struct LayoutsKnack: Knack {
    /// Only the tests give one.
    var room: (@Sendable () -> any LayoutsRoom)?
    init(room: (@Sendable () -> any LayoutsRoom)? = nil) { self.room = room }

    let acts: Set<String> = ["layout", "place"]
    let guide = """
    {"do":"layout","to":"use","name":"streaming"}   their saved window layouts, which open the apps as well: use, save (how all windows stand now), list, delete
    {"do":"place","at":"top left"}   the window in front, or "app":"Safari". At: left, right, top or bottom half, left, middle or right third, left or right two thirds, top left, top right, bottom left, bottom right, center, full; or bigger, smaller, wider, narrower, taller, shorter. "screen":"second" with or without "at": left, right, top, bottom, middle, main, second, third, other
    """

    // MARK: the words

    private static let clue: Set<String> = ["layout", "layouts", "setup", "setups", "arrangement", "arrangements", "windows", "window", "corner", "quarter", "half", "side", "third", "thirds", "3", "3rd", "3rds", "middle", "center", "centre", "screen", "monitor", "display", "left", "right"]
    private static let joins: Set<String> = ["and", "then", "but", "or", "not", "don't", "if", "when", "until"]

    func asked(_ said: String, _ text: String) -> [String: String]? {
        let w = said.split(separator: " ").map(String.init)
        guard (2...18).contains(w.count), w.contains(where: Self.clue.contains) else { return nil }
        if let s = Self.keeping(said, text) { return s }
        return w.contains(where: Self.joins.contains) ? nil : Self.placing(said)
    }

    private static let holds = "(?:(?:window |windows |desktop |screen )?(?:setup|layout|arrangement))"
    private static let save = Rule("(?:save|remember|keep|store) (?:(?:this|my|the|these|current|how my|all) )*(?:\(holds)|windows)(?: are)? (?:as|under|called|and call it) (?:my |the )?(.+?)(?: \(holds))?|(?:save this as|remember this as|call this|make this) my (.+?) \(holds)")
    private static let put = Rule("(?:put up|(?:bring|put) back|restore|apply|load) (?:my|the) (.+?) \(holds)(?: again)?|put (?:my|the) (.+?) \(holds) (?:back|up|back up)|(?:open|show|show me|start|go(?: back)? to|switch(?: back)? to|use|get|bring up|pull up|launch|give me|set up) my (.+?) \(holds)(?: again)?")
    private static let list = Rule("(?:what|which) (?:\(holds)|(?:saved |window |windows )?(?:layouts|setups|arrangements))s? (?:do i have|have i saved|did i save|are(?: there)?|are saved|do you know)(?: saved)?|(?:list|show|show me|tell me|what are) (?:all )?(?:of )?my (?:saved |window |windows )*(?:layouts|arrangements|window setups)|(?:list|show|show me) (?:all )?the (?:saved (?:window )?|window )(?:layouts|setups|arrangements)")
    private static let gone = Rule("(?:delete|forget|remove|erase|get rid of|throw away) (?:my |the )?(?:saved )?(?:window )?(?:layout|arrangement|window setup) (?:called |named )?(.+)|(?:delete|forget|remove|erase|get rid of|throw away) (?:my |the )(.+?) (?:(?:window |windows )?(?:layout|arrangement)|window setup)|(?:delete|forget) my (.+?) setup")
    /// These words say what kind of thing it is, so it is no name. "Save this layout as PDF" is meant for the app in front.
    private static let nameless: Set<String> = ["it", "this", "that", "my", "the", "a", "an", "one", "window", "windows", "current", "last", "previous", "old", "saved", "new", "default", "pdf", "template", "file", "image", "picture", "png", "jpg", "copy", "draft", "theme", "preset", "first", "second", "other", "as", "called", "like", "for", "to"]
    private static let others = Rule(#"\b(?:keyboard|page|slide|print|printer|text|table|column|grid|css|audio|midi|network|vpn|account|template|and|then)\b|^an? "#)

    /// "The streaming window layout" and "streaming" are the same one.
    static func key(_ name: String) -> String {
        let all = Words.joined(name), bare = Rule("^(?:(?:my|the|our) )+| \(holds)$").replace(all, "")
        return bare.isEmpty ? all : bare
    }
    /// As it is shown and spoken, or nothing if it cannot be a name.
    static func name(_ t: String?, _ text: String) -> String? {
        guard let t else { return nil }
        let k = key(t), n = k.split(separator: " ").count
        guard (1...5).contains(n), k.count <= 40, !nameless.contains(k), !others.has(k), !Words.isStop(k), Words.verdict(k) == nil else { return nil }
        return Words.original(k, in: text)
    }

    private static func keeping(_ said: String, _ text: String) -> [String: String]? {
        if let m = save.full(said) { return name(m.first, text).map { ["do": "layout", "to": "save", "name": $0] } }
        if list.full(said) != nil { return ["do": "layout", "to": "list"] }
        if let m = gone.full(said) { return name(m.first, text).map { ["do": "layout", "to": "delete", "name": $0] } }
        // "My printer setup" may be anything. Whether it is one of theirs is known only later, so a brain gets it if not.
        if let m = put.full(said) { return name(m.first, text).map { ["do": "layout", "to": "use", "name": $0, "maybe": "yes"] } }
        return nil
    }

    // MARK: places

    private static let which = #"left|right|top|upper|bottom|lower|middle|center|centre|main|primary|first|second|secondary|third|fourth|1st|2nd|3rd|4th|other|next|previous|laptop|laptop's|macbook|mac|built in|builtin|external"#
    private static let shown = "(?:screen|monitor|display)"
    private static let onScreen = "(?:(?:the |my )?(\(which))(?: hand)? \(shown)|(?:the |my )?\(shown) (?:number )?(one|two|three|four|[1-4]))"
    private static let atScreen = Rule("(.+?) (?:over )?(?:on|of|in|to|onto|at) \(onScreen)"), here = Rule("(.+?) (?:on|of|in) (?:the|my|this) (?:whole |entire )?\(shown)")
    private static let screenWord = ["upper": "top", "lower": "bottom", "center": "middle", "centre": "middle", "primary": "main", "secondary": "second", "1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth", "one": "first", "two": "second", "three": "third", "four": "fourth",
                                     "1": "first", "2": "second", "3": "third", "4": "fourth", "laptop": "own", "laptop's": "own", "macbook": "own", "mac": "own", "built in": "own", "builtin": "own"]

    private static let corner = Rule("(top|upper|bottom|lower) ?(left|right)(?: hand)?(?: (?:corner|quarter|side))?"), half = Rule("(left|right|top|upper|bottom|lower)(?: hand)? (?:half|side)")
    private static let thirds = Rule("(left|right|middle|center|centre|first|last)(?: (?:hand|side))?(?: (one|two|1|2))? (?:thirds?|3|3rds?)"), mid = Rule("(?:very |exact |dead )?(?:middle|center|centre)")
    /// One of `LayoutsPlan.places`, for the words people have for it.
    static func spot(_ t: String) -> String? {
        func side(_ s: String?) -> String { ["upper": "top", "lower": "bottom", "center": "middle", "centre": "middle", "first": "left", "last": "right"][s ?? ""] ?? s ?? "" }
        if let m = corner.full(t) { return side(m[1]) + " " + side(m[2]) }
        if let m = half.full(t) { return side(m[1]) + " half" }
        if let m = thirds.full(t) {
            let two = ["two", "2"].contains(m[2] ?? "")
            if two != t.hasSuffix("s"), !t.hasSuffix(" 3") { return nil }             // "left two third" was not heard to the end
            return side(m[1]) + (two ? " two thirds" : " third")
        }
        return mid.full(t) != nil ? "center" : nil
    }

    private static let verb = "(?:put|move|place|snap|stick|send|throw|drag|shift|get|bring|tile)"
    private static let to = Rule(verb + " (.+?) (?:over )?(?:(?:to|in|into|on|at|onto) )?(?:the |a )?((?:(?:very|exact|dead|top|upper|bottom|lower|topleft|topright|left|right|middle|center|centre|first|last) ?)+(?:.*))")
    private static let only = Rule(verb + " (.+?)(?: over)?"), centered = Rule("(?:center|centre) (.+)")
    private static let size = Rule("make (.+?)(?: (?:a (?:little |tiny )?bit|a little|slightly|some|even|(much|a lot|way)))? (bigger|larger|smaller|wider|broader|narrower|taller|higher|shorter)(?: again)?|(enlarge|widen|shrink) (.+)")
    private static let filling = Rule("fill \(onScreen) with (.+)|make (.+?) fill \(onScreen)|make (.+?) fill (?:the|my|this) (?:whole |entire )?\(shown)|maximi[sz]e (.+?) (?:on|to|onto) \(onScreen)|fill (?:the|my|this) (?:whole |entire )?\(shown) with (.+)")
    private static let itself = Rule("(?:this|that|the|my|the current|the front)(?: (?:whole|entire|app))? window|window|this app"), pointed: Set<String> = ["this", "it", "that", "this one", "that one"]
    private static let named = Rule("(?:(the|my) )?(.+?)( window|'s window| app)?"), vague = Rule(#"^(?:this|that|it|these|those|an?|all|every\w*|me|him|her|them|us|some|your|his|their|our|more|two|both)\b"#)

    /// Whose window it is: "" for the one in front. Nothing if it is no window. `sure`: no doubt that a window is meant.
    private static func whose(_ t: String, screen: Bool, strong: Bool) -> (app: String, sure: Bool)? {
        if itself.full(t) != nil { return ("", true) }
        // "Move it to the top left corner" may be about a shape in a drawing.
        if pointed.contains(t) { return screen || strong || t.hasPrefix("this") ? ("", screen || strong) : nil }
        guard let m = named.full(t), let n = m[2], !vague.has(n), n.split(separator: " ").count <= 4 else { return nil }
        if m[1] == "the", m[3] == nil, !screen { return nil }
        return (n, false)
    }

    static func placing(_ said: String) -> [String: String]? {
        var step = ["do": "place"], rest = said, screen = false, mentioned = false
        func done(_ who: String, _ strong: Bool) -> [String: String]? {
            guard let w = whose(who, screen: screen || mentioned, strong: strong) else { return nil }
            if !w.app.isEmpty { step["app"] = w.app }
            if !w.sure { step["maybe"] = "yes" }
            return step
        }
        func number(_ s: String) -> String { screenWord[s] ?? s }
        if let m = filling.full(said) {
            let who = m[3] ?? m[4] ?? m[7] ?? m[8] ?? m[11] ?? ""
            if let s = m[1] ?? m[2] ?? m[5] ?? m[6] ?? m[9] ?? m[10] { step["screen"] = number(s); screen = true }
            step["at"] = "full"
            guard screen || itself.full(who) != nil else { return nil }          // a video that fills the screen is something else
            return done(who, true)
        }
        if let m = size.full(said) {
            let who = m[1] ?? m[5] ?? "", how = m[3] ?? ["enlarge": "bigger", "widen": "wider", "shrink": "smaller"][m[4] ?? ""] ?? ""
            guard itself.full(who) != nil || who.hasSuffix(" window") else { return nil }          // "make it bigger" is about a picture or the text
            step["at"] = ["larger": "bigger", "broader": "wider", "higher": "taller"][how] ?? how
            if m[2] != nil { step["much"] = "yes" }
            return done(who, true)
        }
        if let m = atScreen.full(said), let a = m[1], let s = m[2] ?? m[3] { rest = a; step["screen"] = number(s); screen = true }
        else if let m = here.full(said), let a = m[1] { rest = a; mentioned = true }
        if let m = centered.full(rest), let who = m[1] {
            step["at"] = "center"
            guard pointed.contains(who) || itself.full(who) != nil || who.hasSuffix(" window") || who.hasSuffix(" app") else { return nil }          // a heading, for instance
            return done(who, false)
        }
        if let at = spot(Rule("^(?:the |in the |on the )").replace(rest, "")), rest.contains(" ") || screen {          // "right two thirds", and nothing else
            guard screen || mentioned || at != "center" && rest.split(separator: " ").count > (corner.full(rest) != nil && !rest.hasSuffix("corner") ? 2 : 1) else { return nil }          // "top left" alone may be anything
            step["at"] = at; return step
        }
        if let m = to.full(rest), let who = m[1], let t = m[2] {
            var at = spot(t)
            if at == nil, screen, ["left", "right", "top", "bottom"].contains(t) { at = t + " half" }
            if let at {
                // Without a screen this has been understood for long, also with two windows in one sentence.
                if !screen, let a = Reflexes.arrange(said), a.count == 1, a[0].way == at { return nil }
                step["at"] = at
                return done(who, at.hasSuffix("half") || at.hasSuffix("third") || at.hasSuffix("thirds"))
            }
        }
        guard screen, let who = only.full(rest)?[1] else { return nil }
        return done(who, true)
    }

    // MARK: what is asked and told

    func question(_ step: Step, spoken: String) -> String? {
        guard step.act == "layout" else { return nil }
        let name = (step.string("name") ?? "").flat
        switch step.string("to") ?? "" {
        case "delete": return "Delete the saved window layout “\(name.cut(60))”"
        // It may take the place of an older one, so a name that nobody said is asked about.
        case "save": return Set(Words.clean(Self.key(name))).isSubset(of: Words.clean(spoken)) ? nil : "Save how the windows stand as the layout “\(name.cut(60))”"
        default: return nil
        }
    }

    func told(_ step: Step) -> String {
        if step.act == "place" {
            let at = step.string("at") ?? "", s = step.string("screen") ?? "", who = step.string("app").map { $0.flat.cut(40).capital } ?? "Window"
            return who + (at.isEmpty ? "" : " " + at.cut(30)) + (s.isEmpty ? "" : ", \(s.cut(20)) screen")
        }
        let name = (step.string("name") ?? "").flat.cut(48)
        return ["save": "Saved the layout \(name)", "delete": "Deleted the layout \(name)", "list": "Looked up the layouts"][step.string("to") ?? ""] ?? "Put up the layout \(name)"
    }

    func facts(_ m: Moment) -> String {
        let all = Self.book(m).layouts.prefix(30).map { $0.name.cut(40) }
        return all.isEmpty ? "" : "Saved window layouts: " + all.joined(separator: ", ")
    }

    // MARK: doing it

    private static let file = "layouts"
    static func book(_ m: Moment) -> LayoutsBook { m.store.load(file, LayoutsBook()) }
    private static func write(_ b: LayoutsBook, _ m: Moment) throws { if !m.store.save(file, b) { throw Trouble("that could not be saved on this Mac. Is the disk full?") } }
    /// Puts one of them in, or takes it out, and leaves the others as they are by now.
    private static func change(_ key: String, _ to: LayoutsSaved?, _ m: Moment) throws {
        var b = book(m)
        let i = b.layouts.firstIndex { Self.key($0.name) == key }
        if let to { if let i { b.layouts[i] = to } else { b.layouts.append(to) } } else if let i { b.layouts.remove(at: i) }
        try write(b, m)
    }

    private func open(_ m: Moment) throws -> any LayoutsRoom {
        if let room { return room() }
        if m.practice { throw Trouble("other windows are not available here") }
        #if canImport(AppKit)
        return try LayoutsMac.room()
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }

    func serve(_ step: Step, _ m: Moment) throws -> String {
        if step.act == "place" { return try place(step, m) }
        let name = (step.string("name") ?? "").flat, k = Self.key(name), all = Self.book(m).layouts, had = all.first { Self.key($0.name) == k }
        let to = (step.string("to") ?? "use").lowercased()
        if to == "list" {
            if all.isEmpty { return "You have no saved layouts. Put the windows where you want them and say “save this layout as streaming”." }
            return (all.count == 1 ? "You have one layout: " : "You have \(all.count) layouts: ") + LayoutsPlan.listed(all.map(\.name)) + "."
        }
        guard ["save", "use", "delete"].contains(to) else { throw Trouble("a layout can be used, saved, listed or deleted, not \(to.cut(30).json)") }
        guard !k.isEmpty else { throw Trouble("the layout needs a name") }
        if to == "save" { return try save(String(name.prefix(40)), k, had, m) }
        let known = all.isEmpty ? "None is saved yet" : "There is " + LayoutsPlan.listed(all.map(\.name))
        if to == "delete" {
            guard let had else { throw Trouble("there is no layout called \(name.cut(40).json). " + known) }
            try Self.change(k, nil, m)
            m.keep { try Self.change(k, had, m) }
            return "Deleted the layout \(had.name)."
        }
        // One that was heard a little wrong is still the one.
        let close = all.filter { Reflexes.nearly(k, Self.key($0.name)) }
        guard let use = had ?? (close.count == 1 ? close[0] : nil) else {
            if step.string("maybe") != nil { throw Pass() }
            throw Trouble("there is no layout called \(name.cut(40).json). " + known)
        }
        return try up(use, m)
    }

    private func save(_ name: String, _ k: String, _ had: LayoutsSaved?, _ m: Moment) throws -> String {
        let r = try open(m), screens = r.screens(), closed = Closed(m.store.load("private", [Shut]()))
        let rows = LayoutsPlan.rows(r.windows(), screens) { w in m.isPrivate(w.app) || closed.cover(app: w.app, bundle: w.bundle, title: w.title, browser: w.browser) != nil }
        guard !rows.isEmpty else { throw Trouble("I see no open windows to remember") }
        let made = LayoutsSaved(name: had?.name ?? name, rows: Array(rows.prefix(60)))
        try Self.change(k, made, m)
        m.keep { try Self.change(k, had, m) }
        let on = Set(rows.map(\.number)).count
        return (had == nil ? "Saved " : "Replaced ") + made.name + ": " + LayoutsPlan.listed(rows.map(\.app)) + (on > 1 ? ", on \(on) screens." : ".")
    }

    /// Everything back, each window by itself: one that is closed by now must not keep the others where they are.
    private static func back(_ was: [LayoutsWindow], _ r: any LayoutsRoom) throws {
        let now = Dictionary(r.windows().map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        var bad = 0, tried = 0
        for w in was.reversed() {
            guard let n = now[w.id], n.at != w.at || n.small != w.small || n.full != w.full else { continue }
            tried += 1
            if n.small { r.set(w.id, small: false) }
            if n.full { r.set(w.id, full: false) }
            if !w.full, !w.small || n.at != w.at { do { _ = try r.move(w.id, to: w.at) } catch { bad += 1 } }
            if w.full { r.set(w.id, full: true) }
            if w.small { r.set(w.id, small: true) }
        }
        for w in was.reversed() where !w.small && now[w.id] != nil { r.raise(w.id) }
        if bad > 0 { throw Trouble(bad == tried ? "the windows do not let themselves be moved back" : "\(bad) of the windows did not go back") }
    }

    private func up(_ l: LayoutsSaved, _ m: Moment) throws -> String {
        let r = try open(m), screens = r.screens(), was = r.windows(), rows = l.rows
        guard !screens.isEmpty else { throw Trouble("there is no screen") }
        guard !rows.isEmpty else { throw Trouble("nothing is in that layout") }
        let homes = rows.map { LayoutsPlan.again($0, screens) }
        let targets = zip(rows, homes).map { LayoutsPlan.target($0, screens[$1.screen]) }
        var mine: [Int: Int] = [:], stuck = Set<Int>(), big = Set<Int>(), late = Set<Int>()
        m.keep { try Self.back(was, r) }                    // before the first one moves, so that a stop halfway can be taken back

        func put(_ i: Int, _ w: LayoutsWindow) throws {
            try m.check()
            stuck.remove(i); big.remove(i)
            if w.small { r.set(w.id, small: false) }
            if w.full && !rows[i].full { r.set(w.id, full: false) }
            if w.full && rows[i].full { return }
            do { if try LayoutsPlan.stand(targets[i], free: screens[homes[i].screen].free, move: { try r.move(w.id, to: $0) }).big { big.insert(i) } }
            catch let h as Halt { throw h } catch { stuck.insert(i); return }          // one that does not move must not keep the others from their places
            if rows[i].full { r.set(w.id, full: true) }
        }
        func lay(_ now: [LayoutsWindow]) throws {
            let all = LayoutsPlan.pair(rows, targets, now, keeping: mine)
            for i in all.keys.sorted() where mine[i] == nil { if let w = now.first(where: { $0.id == all[i] }) { mine[i] = w.id; try put(i, w) } }
        }
        try lay(was)                                        // what is open stands before the rest has come up

        // A second window of an app that runs is not opened: which page or file was in it, nobody knows.
        var away: [String: LayoutsRow] = [:], none = Set<String>()
        for (i, row) in rows.enumerated() where mine[i] == nil && !was.contains(where: { LayoutsPlan.app($0) == LayoutsPlan.app(row) }) { away[LayoutsPlan.app(row)] = row }
        for (k, row) in away.sorted(by: { $0.key < $1.key }) { try m.check(); if !r.open(row.bundle, row.app) { none.insert(k) } }
        let coming = Set(away.keys).subtracting(none), end = Date().addingTimeInterval(14)
        if !coming.isEmpty {
            for _ in 0..<45 where Date() < end {
                try m.check(); r.wait(0.3)
                let now = r.windows()
                try lay(now)
                if coming.isSubset(of: now.map { LayoutsPlan.app($0) }) { break }
            }
            // An app that has just started may still put its windows where they were last time, or open another one.
            try m.check(); r.wait(0.8)
            let now = r.windows()
            try lay(now)
            for (i, id) in mine where coming.contains(LayoutsPlan.app(rows[i])) {
                guard let w = now.first(where: { $0.id == id }) else { continue }
                if !big.contains(i), abs(w.at.minX - targets[i].minX) > LayoutsPlan.near || abs(w.at.minY - targets[i].minY) > LayoutsPlan.near { try put(i, w) }
            }
            let there = Set(now.map { LayoutsPlan.app($0) })
            late = Set(rows.indices.filter { mine[$0] == nil && coming.subtracting(there).contains(LayoutsPlan.app(rows[$0])) })
        }
        for i in rows.indices.reversed() { if let id = mine[i] { r.raise(id) } }          // the front one last

        let apps = { (some: [Int]) in LayoutsPlan.listed(some.sorted().map { rows[$0].app }) }
        let absent = rows.indices.filter { none.contains(LayoutsPlan.app(rows[$0])) }, fewer = rows.indices.filter { mine[$0] == nil && !absent.contains($0) && !late.contains($0) }
        let placed = mine.keys.filter { !stuck.contains($0) }
        var no: [String] = []
        if !absent.isEmpty { no.append("\(apps(absent)) \(Set(absent.map { rows[$0].app }).count > 1 ? "are" : "is") not on this Mac") }
        if !late.isEmpty { no.append("\(apps(Array(late))) showed no window in time") }
        if !stuck.isEmpty { no.append("\(apps(Array(stuck))) did not let me move \(stuck.count > 1 ? "them" : "it")") }
        guard !placed.isEmpty else { throw Trouble("nothing of \(l.name) could be placed. " + no.joined(separator: ", and ").capital) }
        if !fewer.isEmpty { no.append("\(apps(fewer)) had more windows then") }
        if !big.isEmpty { no.append("\(apps(Array(big))) \(Set(big.map { rows[$0].app }).count > 1 ? "do" : "does") not go as small") }
        let lost = placed.contains { !homes[$0].same } ? " A screen it was made for is not connected, so those windows are on another one." : ""
        return "\(l.name.capital) is up" + (no.isEmpty ? "." : ", but " + no.joined(separator: ", and ") + ".") + lost
    }

    private func place(_ step: Step, _ m: Moment) throws -> String {
        let at = Self.at(step.string("at") ?? ""), word = Self.screen(step.string("screen") ?? ""), name = (step.string("app") ?? "").flat, maybe = step.string("maybe") != nil
        guard !at.isEmpty || !word.isEmpty else { throw Trouble("I need to know where the window should go") }
        let mine = name.isEmpty || Reflexes.itself.contains(Words.joined(name)) || Self.itself.full(Words.joined(name)) != nil
        // With something selected, "this" is that, and not the window.
        if mine, maybe, m.screen?.selection?.isEmpty == false { throw Pass() }
        let r = try open(m), screens = r.screens()
        guard !screens.isEmpty else { throw Trouble("there is no screen") }
        var was = CGRect.zero, move: (CGRect) throws -> CGRect, lift: () -> Void = {}
        if mine {
            guard let s = m.screen, !s.display, let p = s.place, p.width > 1 else { throw Trouble("there is no window in front that I can move") }
            was = p; move = { try s.move(to: $0); return s.place ?? $0 }
        } else {
            guard let w = Self.window(name, r.windows()) else {
                if maybe { throw Pass() }
                throw Trouble("\(name.cut(40)) shows no window that I can move")
            }
            guard !w.full else { throw Trouble("\(w.app) is on a full screen of its own. Say “leave full screen” there first") }
            was = w.at; move = { try r.move(w.id, to: $0) }; lift = { r.raise(w.id) }
        }
        let now = LayoutsPlan.on(screens, was), there = try LayoutsPlan.which(screens, now: now, word), free = screens[there].free
        // On another screen first of all: a size is meant for the screen it will be on.
        let from = there == now ? was : LayoutsPlan.land(was, from: screens[now].free, to: free), sizing = LayoutsPlan.sizes.contains(at)
        let want = at.isEmpty ? from : sizing ? try LayoutsPlan.resized(at, much: step.string("much") != nil, now: from, free: free) : try LayoutsPlan.frame(at, now: from, free: free)
        if at.isEmpty, there == now { throw Trouble("it is on that screen already") }
        try m.check()
        m.keep { _ = try move(was) }
        let end = try LayoutsPlan.stand(want, free: free, move: move)
        lift()
        if sizing, abs(end.at.width - was.width) < 4, abs(end.at.height - was.height) < 4 { throw Trouble("it does not go any \(at)") }
        return end.big && !sizing ? "It is there, but it does not go any smaller." : ""
    }

    /// The window of that app that is farthest in front.
    static func window(_ name: String, _ all: [LayoutsWindow]) -> LayoutsWindow? {
        let want = Rule("^(?:the|my) | (?:app|window)$").replace(Words.joined(name), ""), up = all.filter { !$0.small }
        if want.isEmpty { return nil }
        if let w = up.first(where: { Words.joined($0.app) == want }) { return w }
        let part = up.filter { let n = Words.joined($0.app); return n.hasSuffix(" " + want) || n.hasPrefix(want + " ") }          // "Chrome" is Google Chrome
        return Set(part.map(\.app)).count == 1 ? part[0] : nil
    }
    /// A brain writes these its own way: "top-left corner", "maximize", "left".
    static func at(_ t: String) -> String {
        let s = Rule("^the ").replace(Words.joined(t), "")
        if s.isEmpty || LayoutsPlan.places.contains(s) || LayoutsPlan.sizes.contains(s) { return s }
        return ["left": "left half", "right": "right half", "top": "top half", "bottom": "bottom half", "maximize": "full", "maximized": "full", "whole": "full", "full screen": "full", "larger": "bigger"][s] ?? spot(s) ?? s
    }
    static func screen(_ t: String) -> String {
        let s = Rule("^(?:the|my) | ?\\b\(shown)\\b ?(?:number )?").replace(Words.joined(t), "").trimmingCharacters(in: .whitespaces)
        return s == "this" || s == "same" || s == "current" ? "here" : screenWord[s] ?? s
    }
}

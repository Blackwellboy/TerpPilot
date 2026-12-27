import Foundation

/// What fills the disk, and Downloads put in order. Numbers first, then a plan that waits for a yes.
///
/// Looking changes nothing. Sorting only moves files into folders beside them, and where each one was is written down first. Old installers go to the Trash.
struct SpaceKnack: Knack {
    /// Another place than the real home folder: the tests work in one of their own, and only there anything happens in practice.
    var home: URL?
    /// Where apps are installed.
    var apps: [URL]?
    /// Moves one file to the Trash and says where it is now.
    var bin: (@Sendable (URL) throws -> URL)?
    /// Which of these files a program has open.
    var busy: (@Sendable ([String]) throws -> Set<String>)?
    /// May it see everything? Nothing: look.
    var full: Bool?
    var seconds = 8.0

    init(home: URL? = nil, apps: [URL]? = nil, full: Bool? = nil, seconds: Double = 8, busy: (@Sendable ([String]) throws -> Set<String>)? = nil, bin: (@Sendable (URL) throws -> URL)? = nil) {
        self.home = home; self.apps = apps; self.full = full; self.seconds = seconds; self.busy = busy; self.bin = bin
    }

    let acts: Set<String> = ["space", "tidy", "untidy", "installers"]
    var guide: String {
        """
        {"do":"space"}  what takes the most room in the home folder. "in":"downloads" (or desktop, documents, movies, music, pictures) only there
        {"do":"tidy"}  sorts Downloads into folders by kind. "older":30 only what is older than so many days, "kind" only one of installers, archives, pictures, videos, music, documents. They see the plan first
        {"do":"untidy"}  puts them back where they were, also days later
        {"do":"installers"}  old .dmg and .pkg files in Downloads go to the Trash
        """
    }

    // MARK: the words

    private static let quick = Rule(#"\b(?:space|storage|disk|disc|drive|full|biggest|largest|downloads?|installers?|installation|dmgs?)\b"#)
    private static let mac = "(?:my|the|this) (?:mac|computer|laptop|machine|disk|hard drive|hard disk)", folder = "(?:my|the) (downloads|documents|desktop|movies|videos|music|pictures|photos)(?: folder)?"
    private static let room = "(?:(?:(?:disk|disc|storage|hard drive|hard disk|drive|(?:mac|computer|laptop)(?:'s)?)(?: disk)? (?:space|storage)|space|storage|disk|disc|hard drive|hard disk)"
    private static let eats = Rule(#"(?:(?:show me |tell me |find out |see )?what(?:'s| is| has been)|whats) (?:eating|using|taking|filling|hogging|clogging)(?: up)? (?:(?:all|most) (?:of )?)?(?:(?:my|the|this|so much|that much|the most) )?"# + room + ")(?: (?:in|on) (?:\(mac)|\(folder)))?")
    private static let fulls = Rule("why(?: is|'s) (?:my|the|this) (?:disk|hard drive|hard disk|storage|mac|computer|laptop)(?: disk| storage)? (?:so |almost |nearly |always |getting )?full")
    private static let biggest = Rule("(?:(?:what are|show me|tell me|find|list|what're) )?(?:my (?:biggest|largest) (?:files and folders|folders and files|files|folders)(?: (?:on|in) (?:\(mac)|\(folder)))?|the (?:biggest|largest) (?:files and folders|folders and files|files|folders) (?:on|in) (?:\(mac)|\(folder)))")

    private static let kindWords: [(String, String)] = [("installers", "installers"), ("archives", "archives|zips|zip files"), ("pictures", "pictures|photos|images"), ("videos", "videos|movies"), ("music", "music|songs|audio files"), ("documents", "documents|docs")]
    private static let anyKind = "(?:(?:the|my|all|all the) )?(" + kindWords.map(\.1).joined(separator: "|") + ") (?:in|from) "
    private static let age = "(?: (?:that are |which are |that's )?(?:older than|more than|over) ([a-z0-9]+(?: [a-z]+)??) (days?|weeks?|months?|years?)(?: old)?)?"
    // "Sort my downloads by date" is how the Finder shows them, so "sort" wants to hear about folders or nothing.
    private static let cleans = Rule("(?:clean(?: up)?|tidy(?: up)?|organi[sz]e|declutter|put in order) (?:\(anyKind))?(?:all )?(?:my|the) downloads?(?: folder)?(?: up)?(?: (?:by (?:kind|type)|into folders|in folders))?" + age)
    private static let sorts = Rule("sort(?: out)? (?:\(anyKind))?(?:all )?(?:my|the) downloads?(?: folder)?(?: out)?(?: (?:(?:by (?:kind|type) )?into (?:sub ?)?folders(?: by (?:kind|type))?))?" + age)
    private static let backs = Rule("(?:put|move) (?:all )?(?:of )?(?:my|the) downloads(?: folder)? back(?: (?:(?:to )?(?:the way|how|where) (?:it was|they were)(?: before)?))?|(?:undo|take back|revert) (?:(?:the )?(?:clean ?up|tidying|sorting) of|cleaning up|tidying(?: up)?|sorting(?: out)?) (?:my|the) downloads(?: folder)?|unsort (?:my|the) downloads(?: folder)?")
    private static let files = "(?:installers|installer files|installation files|dmgs|dmg files)", spent = "(?:old|used|leftover|unused)", inside = "(?: (?:in|from) (?:my|the) downloads(?: folder)?)?"
    private static let which = "(?:all )?(?:of )?(?:my (?:\(spent) )?|the \(spent) )\(files)\(inside)"
    private static let empties = Rule("(?:empty|clean up|clear(?: out)?|delete|remove|trash|get rid of|throw (?:away|out)|bin) \(which)|(?:move|put) \(which) (?:to|in|into) (?:the )?(?:trash|bin)|throw \(which) (?:away|out)")

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count < 120, Self.quick.has(said) else { return nil }
        if let m = Self.eats.full(said) ?? Self.biggest.full(said) { return m.first.map { ["do": "space", "in": Self.place($0) ?? $0] } ?? ["do": "space"] }
        if Self.fulls.full(said) != nil { return ["do": "space"] }
        if Self.backs.full(said) != nil { return ["do": "untidy"] }
        if Self.empties.full(said) != nil { return ["do": "installers"] }
        guard let m = Self.cleans.full(said) ?? Self.sorts.full(said) else { return nil }
        var step = ["do": "tidy"]
        if let k = m[1] { guard let kind = Self.kind(k) else { return nil }; step["kind"] = kind }
        if let n = m[2], let unit = m[3] { guard let d = Self.days(n, unit) else { return nil }; step["older"] = String(d) }
        return step
    }
    static func kind(_ said: String) -> String? { kindWords.first { $0.1.split(separator: "|").contains { $0 == said } }?.0 }
    static func place(_ said: String) -> String? {
        let w = said.lowercased().trimmingCharacters(in: .whitespaces)
        return ["videos": "movies", "photos": "pictures"][w] ?? (["downloads", "documents", "desktop", "movies", "music", "pictures"].contains(w) ? w : nil)
    }
    static func days(_ n: String, _ unit: String) -> Int? {
        let one = unit.hasPrefix("day") ? 1 : unit.hasPrefix("week") ? 7 : unit.hasPrefix("month") ? 30 : 365
        if n == "half a" { return one > 7 ? one / 2 : nil }
        if ["max", "full", "half"].contains(n) { return nil }
        guard let k = ["a", "an"].contains(n) ? 1 : Reflexes.number(n), k > 0 else { return nil }
        return k * one
    }

    // MARK: before and after

    /// The plan that the user has seen. Only that is done, whatever has come into the folder since then, and only once.
    private struct Agreed { let at: Date, plan: SpacePlan?, old: [SpaceOld] }
    private static let lock = NSLock()
    nonisolated(unsafe) private static var agreed: [String: Agreed] = [:]
    private func agree(_ a: Agreed?) { Self.lock.withLock { Self.agreed[downloads.path] = a } }
    private func taken() -> Agreed? { Self.lock.withLock { Self.agreed.removeValue(forKey: downloads.path) }.flatMap { Date().timeIntervalSince($0.at) < 600 ? $0 : nil } }

    var root: URL { (home ?? FileManager.default.homeDirectoryForCurrentUser).resolvingSymlinksInPath() }
    var downloads: URL { root.appendingPathComponent("Downloads").resolvingSymlinksInPath() }

    func question(_ step: Step, spoken: String) -> String? {
        switch step.act {
        case "tidy":
            agree(nil)
            guard let want = try? Self.wish(step), let plan = try? SpacePlan.make(downloads, older: want.older, kind: want.kind), !plan.moves.isEmpty else { return nil }        // then there is nothing to agree to, and serve says why
            agree(Agreed(at: Date(), plan: plan, old: []))
            return plan.question(older: want.older)
        case "installers":
            agree(nil)
            guard let old = try? SpaceOld.find(downloads, apps: Self.installed(folders)), !old.isEmpty else { return nil }
            agree(Agreed(at: Date(), plan: nil, old: old))
            return SpaceOld.question(old)
        case "untidy": return asked(Reflexes.plain(spoken), spoken)?["do"] == "untidy" ? nil : "Put the files in Downloads back where they were before I sorted them"
        default: return nil
        }
    }
    func told(_ step: Step) -> String {
        switch step.act {
        case "space": "Looked at what takes space"
        case "tidy": "Sorted Downloads"
        case "untidy": "Put the downloads back"
        default: "Looked for old installers"
        }
    }

    static func wish(_ step: Step) throws -> (older: Int?, kind: String?) {
        var older: Int?, only: String?
        if step.raw["older"] != nil { guard let d = step.int("older"), (1...36500).contains(d) else { throw Trouble("I did not get how old the files should be") }; older = d }
        if step.raw["kind"] != nil { guard let k = kind((step.string("kind") ?? "").lowercased()) else { throw Trouble("I don't know that kind of file") }; only = k }
        return (older, only)
    }

    private var folders: [URL] { apps ?? [URL(fileURLWithPath: "/Applications"), root.appendingPathComponent("Applications")] }
    static func installed(_ folders: [URL]) -> [String] {
        folders.flatMap { (try? FileManager.default.contentsOfDirectory(atPath: $0.path)) ?? [] }.filter { $0.hasSuffix(".app") }.map { String($0.dropLast(4)) }
    }

    static let denied = "macOS does not let me see Downloads. Allow it in System Settings, Privacy & Security, Files & Folders, TerpPilot"

    func serve(_ step: Step, _ m: Moment) throws -> String {
        if m.practice, home == nil { throw Trouble("your files are left alone in practice") }
        try m.check()
        switch step.act {
        case "space": return try look(step, m)
        case "tidy": return try tidy(step, m)
        case "untidy": return try untidy(m)
        case "installers": return try installers(m)
        default: throw Pass()
        }
    }

    // MARK: looking

    private func look(_ step: Step, _ m: Moment) throws -> String {
        var only: String?
        if step.raw["in"] != nil {
            guard let p = Self.place(step.string("in") ?? "") else { throw Trouble("I can only look in the home folder, Downloads, Documents, Desktop, Movies, Music or Pictures") }
            only = p.capital
        }
        // A folder that was read once with the user's leave does not make macOS ask again.
        let open: [String] = m.store.load("space-open", [])
        let scan = SpaceScan(root, only: only, full: full ?? SpaceScan.seesAll(root), open: Set(open))
        try scan.run(seconds: seconds) { try m.check() }
        if let only, ["Downloads", "Documents", "Desktop"].contains(only) { opened(only, m.store) }
        return scan.says(free: free(), isPrivate: m.isPrivate)
    }
    private func opened(_ name: String, _ store: Store) {
        let open: [String] = store.load("space-open", [])
        if !open.contains(name) { store.save("space-open", open + [name]) }
    }
    private func free() -> Int64? {
        guard home == nil else { return nil }
        #if canImport(AppKit)
        return SpaceMac.free(root)
        #else
        return nil
        #endif
    }

    private func inUse(_ paths: [String]) throws -> Set<String> {
        if let busy { return try busy(paths) }
        #if canImport(AppKit)
        return try SpaceMac.busy(paths)
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }
    private func trash(_ u: URL) throws -> URL {
        if let bin { return try bin(u) }
        #if canImport(AppKit)
        if home == nil { return try SpaceMac.trash(u) }
        #endif
        throw Trouble("that only works on a Mac")
    }

    // MARK: sorting

    private func tidy(_ step: Step, _ m: Moment) throws -> String {
        let want = try Self.wish(step)
        guard let plan = taken()?.plan else {
            let now = try SpacePlan.make(downloads, older: want.older, kind: want.kind)
            guard now.moves.isEmpty else { throw Trouble("the plan was not agreed on yet. Ask me once more") }
            let what = want.kind.map { "\($0) " } ?? "", old = want.older.map { " older than \($0) days" } ?? ""
            return "There is nothing to sort: no loose \(what.isEmpty ? "files" : what.trimmingCharacters(in: .whitespaces))\(old) in Downloads." + now.leaves
        }
        let used = try inUse(plan.moves.map(\.from)), list = plan.moves.filter { !used.contains($0.from) }
        guard !list.isEmpty else { return "I moved nothing, because every one of those files is open in a program." }
        try m.check()
        // Written down before the first one moves. If this Mac goes down in the middle, there still is a way back.
        var log = SpaceLog(folder: plan.folder, moves: list, made: [], whole: false)
        guard Self.write(log, m.store) else { throw Trouble("I could not write down where the files are now, so I moved nothing. Is the disk full?") }
        let r = SpaceMover.forth(list, in: plan.folder, stopped: m.stopped)
        opened("Downloads", m.store)
        log.moves = r.done; log.made = r.made; log.whole = true
        let saved = r.done.isEmpty ? Self.drop(log.id, m.store) : Self.write(log, m.store)
        let id = log.id, store = m.store, stopped = m.stopped
        if !r.done.isEmpty {
            m.keep {
                let b = try Self.back(id, store, stopped)
                if b.halted { throw Halt() }
                if b.done.isEmpty { throw Trouble("the sorted files are not where I put them, or cannot be moved") }
                if !b.failed.isEmpty { throw Unsure("\(b.failed.count) files could not be moved back") }
            }
        }
        // What was done before a stop is told, not thrown: after an error "undo" would count as lost.
        if r.halted { if r.done.isEmpty { throw Halt() }; return "I stopped after \(SpacePlan.many(r.done.count)). Say “put my downloads back” to have \(r.done.count == 1 ? "it" : "them") as before." }
        guard !r.done.isEmpty else { throw Trouble("none of the files could be moved. " + (r.failed.first.map { "“\(SpacePlan.shown($0))” has changed or cannot be moved" } ?? "")) }
        var s = "I sorted \(SpacePlan.many(r.done.count)) into \(SpacePlan.list(SpacePlan.names(r.done))). Say “put my downloads back” to have them as they were."
        let left = r.failed.count + used.count
        if left > 0 { s += " \(left) stayed, because \(left == 1 ? "it is" : "they are") open or \(left == 1 ? "has" : "have") changed since." }
        return saved ? s : s + " I could not write down the last part of it, so use undo soon if you want them back."
    }

    static let book = "space-moves"
    static func write(_ log: SpaceLog, _ store: Store) -> Bool {
        var all: [SpaceLog] = store.load(book, [])
        if let i = all.firstIndex(where: { $0.id == log.id }) { all[i] = log } else { all.append(log) }
        return store.save(book, Array(all.suffix(20)))
    }
    static func drop(_ id: UUID, _ store: Store) -> Bool {
        let all: [SpaceLog] = store.load(book, [])
        return store.save(book, all.filter { $0.id != id })
    }

    private func untidy(_ m: Moment) throws -> String {
        let all: [SpaceLog] = m.store.load(Self.book, [])
        guard let last = all.last(where: { $0.folder == downloads.path }) else { throw Trouble("I have not sorted your downloads, so there is nothing to put back") }
        let r = try Self.back(last.id, m.store, m.stopped), store = m.store, stopped = m.stopped
        if !r.done.isEmpty {
            m.keep {
                let again = SpaceMover.forth(r.done, in: last.folder, stopped: stopped)
                var log = SpaceLog(folder: last.folder, moves: again.done, made: again.made, whole: true)
                log.moves += ((store.load(Self.book, []) as [SpaceLog]).first { $0.id == last.id }?.moves ?? [])
                log.id = last.id
                if !log.moves.isEmpty { _ = Self.write(log, store) }
                if again.done.count < r.done.count { throw Unsure("\(again.done.count) of \(r.done.count) files are sorted again") }
            }
        }
        if r.halted { if r.done.isEmpty { throw Halt() }; return "I stopped after \(SpacePlan.many(r.done.count)). Say it again for the rest." }
        guard !r.done.isEmpty else { throw Trouble(r.failed.isEmpty ? "the files I sorted are not where I put them any more" : "macOS did not let me move them back") }
        return "\(SpacePlan.many(r.done.count).capital) \(r.done.count == 1 ? "is" : "are") back where \(r.done.count == 1 ? "it was" : "they were")." + (r.gone > 0 ? " \(r.gone) \(r.gone == 1 ? "is" : "are") not where I had put \(r.gone == 1 ? "it" : "them"), so I left \(r.gone == 1 ? "it" : "those")." : "") + (r.failed.isEmpty ? "" : " \(r.failed.count) could not be moved.")
    }
    /// Takes one sorting back. What could not be moved stays written down, for another try.
    @discardableResult static func back(_ id: UUID, _ store: Store, _ stopped: () -> Bool) throws -> SpaceMover.Result {
        let all: [SpaceLog] = store.load(book, [])
        guard let log = all.first(where: { $0.id == id }) else { throw Trouble("the downloads are back already") }
        let r = SpaceMover.home(log, stopped: stopped)
        if r.rest.isEmpty { _ = drop(id, store) } else { var l = log; l.moves = r.rest; _ = write(l, store) }
        return r
    }

    // MARK: installers

    private func installers(_ m: Moment) throws -> String {
        guard let old = taken()?.old, !old.isEmpty else {
            guard try SpaceOld.find(downloads, apps: Self.installed(folders)).isEmpty else { throw Trouble("the list was not agreed on yet. Ask me once more") }
            return "There are no old installers in Downloads."
        }
        let used = try inUse(old.map(\.path))
        var gone: [(from: String, to: URL)] = [], bytes: Int64 = 0, stayed = 0, lost = 0, why = "", halted = false
        for x in old {
            if m.stopped() { halted = true; break }
            guard !used.contains(x.path), let now = SpaceFile(x.path), now.isFile, now.id == x.id, now.size == x.size else { stayed += 1; continue }
            do {
                let to = try trash(URL(fileURLWithPath: x.path))
                if SpaceFile(x.path)?.id == x.id { stayed += 1; continue }
                gone.append((x.path, to)); bytes += now.room
            } catch {
                if SpaceFile(x.path) == nil { lost += 1; bytes += now.room; continue }          // it is there, but nobody said under which name
                stayed += 1; why = "macOS did not let me move \(stayed == 1 ? "it" : "them") to the Trash"
            }
        }
        if !gone.isEmpty {
            let all = gone
            m.keep {
                var bad = 0
                for x in all { do { try FileManager.default.moveItem(atPath: x.to.path, toPath: SpaceMover.free(x.from)) } catch { bad += 1 } }
                if bad > 0 { let t = "\(bad) of \(all.count) could not be taken out of the Trash. If you have not emptied it, open it and choose Put Back"; if bad == all.count { throw Trouble(t) }; throw Unsure(t) }
            }
        }
        let n = gone.count + lost
        if halted { if n == 0 { throw Halt() }; return "I stopped. \(n) of \(old.count) installers are in the Trash." }
        guard n > 0 else { throw Trouble(why.isEmpty ? "those installers are open or have changed, so I left them" : why) }
        return "\(n) installer\(n == 1 ? " is" : "s are") in the Trash now, \(SpaceScan.size(bytes)). The room is free once you empty it." + (stayed > 0 ? " \(stayed) stayed, because \(stayed == 1 ? "it is" : "they are") open or could not be moved." : "") + (lost > 0 ? " Undo can't bring back \(lost) of them, but the Trash can." : "")
    }
}

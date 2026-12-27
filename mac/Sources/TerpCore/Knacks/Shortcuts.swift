import Foundation

/// Runs what the user has made in Apple's Shortcuts app, through macOS's own `shortcuts` program.
///
/// A shortcut can do anything, and its name does not say what. So it asks, with the exact name, unless the user has said in their own words that this one may run without.
struct ShortcutsKnack: Knack {
    let acts: Set<String> = ["shortcut", "shortcuts"]
    let guide = """
    {"do":"shortcut","name":"Morning Lights"}  run a shortcut from Apple's Shortcuts app, only if the user asks for one. Give it text with "text":"..." if they want that. The user is asked first
    {"do":"shortcuts"}                         the names of their shortcuts
    """

    /// What is kept: the names that run without a question, and the last one, for "always run that one without asking".
    struct Shelf: Codable, Equatable { var always: [String] = [], last = "", at = Date.distantPast }
    static let file = "shortcuts"

    // MARK: the words

    private static let this = #"(?: (?:with|on|using) (this|that|it|(?:this|that|the) (?:text|selection|sentence|paragraph)|(?:the|my|this) selected text|what(?:'s| is) selected|what i(?:'ve| have)? (?:selected|marked|highlighted)))?"#
    private static let runs = [Rule(#"(?:run|start|launch|execute|trigger) (?:(?:my|the) )?shortcut (?:called |named )?(.+?)"# + this), Rule(#"(?:run|start|launch|execute|trigger) (?:(?:my|the) )?(.+?) shortcut"# + this)]
    private static let lists = Rule(#"(?:what|which) shortcuts (?:do i have|have i got|are there|can you run|do you know)(?: got)?|what are my shortcuts|(?:list|show me|tell me|read me)(?: all)?(?: of)? my shortcuts"#)
    private static let which = #"(it|that|this|that one|this one|that shortcut|this shortcut|(?:the |my )?shortcut (?:called |named )?(.+?)|(?:the |my )?(.+?) shortcut)"#
    private static let always = Rule(#"(?:(?:you (?:can|may) )?always (?:run|start)|from now on (?:run|start)) "# + which + #" without (?:asking|a question)(?: me)?(?: (?:first|again|any ?more|every time|from now on))?"#)
    private static let asks = Rule(#"(?:always )?ask(?: me)?(?: again)?(?: first)? before (?:you (?:run|start) |running |starting )?"# + which + #"(?: again)?"#)
    private static let everyone = Rule(#"(?:always )?ask(?: me)?(?: again)?(?: first)? before (?:you (?:run|start) |running |starting )?(?:every|any|each|all(?: of)?(?: my)?|my) shortcuts?(?: again)?"#)
    // Something for later, something more to do, or something to pass on: that is for a brain.
    private static let more = Rule(#"\b(?:with|without|then|every|when|whenever|if|unless|until|after|before|tomorrow|tonight|later)\b|\b(?:at|in) (?:\d|an?\b|half|noon|midnight|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty)|\band\b.*\b(?:run|shortcut)\b|^(?:to|for|that|which|who|and|so|key|keys|menu)\b"#)
    private static let noName: Set<String> = ["a", "an", "my", "the", "this", "that", "new", "a new", "another", "keyboard", "same", "some", "any", "one", "it", "first", "last", "next"]

    static func name(_ s: String?) -> String? {
        guard let s, !noName.contains(s), s.split(separator: " ").count <= 8, !more.has(s) else { return nil }
        return s
    }

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.contains("shortcut") || said.contains("without") || said.contains("ask") else { return nil }
        if Self.lists.full(said) != nil { return ["do": "shortcuts"] }
        if Self.everyone.full(said) != nil { return ["do": "shortcut", "rule": "ask", "all": "yes"] }
        for (rule, what) in [(Self.always, "always"), (Self.asks, "ask")] {
            guard let m = rule.full(said) else { continue }
            guard let n = m[2] ?? m[3] else { return ["do": "shortcut", "rule": what] }
            return Self.name(n).map { ["do": "shortcut", "rule": what, "name": $0] }
        }
        // "Run the shortcut lights and tell me what it says" is more than one thing.
        guard said.contains("shortcut"), !Reflexes.goesOn(text), let m = Self.runs.lazy.compactMap({ $0.full(said) }).first, let n = Self.name(m[1]) else { return nil }
        return m[2] == nil ? ["do": "shortcut", "name": n] : ["do": "shortcut", "name": n, "with": "selection"]
    }

    // MARK: which one

    enum Hit: Equatable { case exact(String), near(String), several([String]), none }

    /// The one that is meant. `near` is clear too, but it was called something else.
    static func find(_ said: String, in all: [String]) -> Hit {
        func pick(_ hits: [String], _ make: (String) -> Hit) -> Hit? { hits.isEmpty ? nil : hits.count == 1 ? make(hits[0]) : .several(hits) }
        let same = all.filter { $0 == said }
        if let h = pick(same, Hit.exact) { return h }
        let want = Words.clean(said)
        guard !want.isEmpty else { return .none }
        if let h = pick(all.filter { Words.clean($0) == want }, Hit.exact) { return h }
        let tight = want.joined()
        if let h = pick(all.filter { Words.clean($0).joined() == tight }, Hit.near) { return h }           // "movie time" and "Movietime"
        let few = Set(want).subtracting(["the", "my", "a", "shortcut"])
        if !few.isEmpty, let h = pick(all.filter { few.isSubset(of: Set(Words.clean($0))) }, Hit.near) { return h }
        // Misheard by a letter or two.
        let close = all.map { (name: $0, by: alike(Words.clean($0).joined(), tight)) }.filter { $0.by >= 0.82 }.sorted { $0.by > $1.by }
        guard let best = close.first else { return .none }
        return close.count > 1 && best.by - close[1].by < 0.08 ? .several(close.map(\.name)) : .near(best.name)
    }

    /// The step with the exact name in it, and with what only this program may put there: `heard`, and `sure` if nobody has to be asked. Whatever a brain wrote in those places is gone.
    static func settle(_ step: Step, heard: Bool, names: [String], shelf: Shelf, selection: () throws -> String?, now: Date = Date()) throws -> Step {
        var raw = step.raw
        for k in ["heard", "sure"] { raw[k] = nil }
        guard heard || (raw["rule"] == nil && raw["with"] == nil && raw["all"] == nil) else { throw Trouble("only the user can say that, in their own words") }
        if heard { raw["heard"] = "yes" }
        if step.act == "shortcuts" || step.string("all") != nil { return Step(raw) }
        let rule = step.string("rule"), said = step.string("name") ?? ""
        var hit = Hit.none
        if said.isEmpty {
            // "That one" is the one that ran just now, not one from yesterday.
            guard rule != nil else { throw Trouble("say which shortcut, with its name") }
            // Without one, "ask me before you start it" was about something else.
            guard !shelf.last.isEmpty, now.timeIntervalSince(shelf.at) < 600, names.contains(shelf.last) else { if rule == "ask" { throw Pass() }; throw Trouble("say which shortcut, with its name") }
            hit = find(shelf.last, in: names)
        } else { hit = find(said, in: names) }
        switch hit {
        case .none: throw Trouble("there is no shortcut called \(said.cut(60).json). Ask me what shortcuts you have")
        case .several(let all): throw Trouble(Set(all).count < all.count ? "there are several shortcuts called \(all[0].json). Give them different names first" : "that could be \(spoken(all.prefix(4).map { $0.cut(60).json }, or: true)). Say the whole name")
        case .near(let n), .exact(let n):
            guard !n.hasPrefix("-") else { throw Trouble("I can't run a shortcut whose name begins with a dash") }
            raw["name"] = n
            // What was only nearly its name is asked about, whatever was said about it before.
            if case .exact = hit, heard, rule == nil, shelf.always.contains(n) { raw["sure"] = "yes" }
            if case .near = hit, rule == "always" { throw Trouble("the nearest is \(n.cut(60).json). Say its whole name, and I will not ask any more") }
        }
        if step.string("with") != nil {
            guard let t = try selection(), !t.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { throw Trouble("nothing is selected") }
            raw["text"] = t
        }
        if let t = raw["text"] as? String, t.count > 200_000 { throw Trouble("that is too much text for a shortcut") }
        return Step(raw)
    }
    static func spoken(_ all: [String], or: Bool = false) -> String { all.count < 2 ? all.first ?? "" : all.dropLast().joined(separator: ", ") + (or ? " or " : " and ") + all.last! }

    func ready(_ step: Step, _ m: Moment, heard: Bool) throws -> Step {
        let looks = step.act == "shortcut" && step.string("all") == nil
        return try Self.settle(step, heard: heard, names: looks ? Self.names(m) : [], shelf: m.store.load(Self.file, Shelf()), selection: {
            if m.screen?.isClosed == true { throw Closed.no }
            return m.screen?.selection
        })
    }

    func question(_ step: Step, spoken: String) -> String? {
        guard step.act == "shortcut", step.string("rule") == nil, step.string("sure") == nil || step.string("heard") == nil else { return nil }
        let text = step.string("text") ?? ""
        return "Run the shortcut “\((step.string("name") ?? "").flat.cut(120))”" + (text.isEmpty ? "" : " with this text: “\(Gate.whole(text))”")
    }

    func told(_ step: Step) -> String {
        let n = step.string("name").map { "the shortcut \($0.flat.cut(48))" } ?? "shortcuts"
        if step.act == "shortcuts" { return "Looked up the shortcuts" }
        return switch step.string("rule") { case "always": "Will not ask before \(n)"; case "ask": "Will ask before \(n)"; default: "Ran \(n)" }
    }

    // MARK: doing it

    func serve(_ step: Step, _ m: Moment) throws -> String {
        let heard = step.string("heard") == "yes"
        if step.act == "shortcuts" { return Self.listed(try Self.names(m), m.store.load(Self.file, Shelf()).always, most: heard ? 12 : 100) }
        let name = step.string("name") ?? ""
        if let rule = step.string("rule") {
            guard heard else { throw Trouble("only the user can say that, in their own words") }
            return try Self.rule(rule, name, all: step.string("all") != nil, m)
        }
        guard !name.isEmpty else { throw Trouble("say which shortcut, with its name") }
        guard !m.practice else { throw Trouble("shortcuts are not available here") }
        #if canImport(AppKit)
        let end = try Self.run(name, text: step.string("text"), stopped: m.stopped)
        var shelf = m.store.load(Self.file, Shelf())
        let first = heard && shelf.last.isEmpty
        shelf.last = name; shelf.at = Date(); m.store.save(Self.file, shelf)
        // So that "undo" does not take back whatever came before it instead.
        m.keep { throw Trouble("what a shortcut did can't be taken back by me") }
        return try Self.report(name, end) + (first ? " If I need not ask before this one, say: always run that one without asking." : "")
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }

    static func rule(_ rule: String, _ name: String, all: Bool, _ m: Moment) throws -> String {
        let was = m.store.load(file, Shelf())
        var shelf = was
        if all { shelf.always = [] } else {
            guard !name.isEmpty else { throw Trouble("say which shortcut, with its name") }
            shelf.always.removeAll { $0 == name }
            if rule == "always" { shelf.always.append(name) }
        }
        if shelf != was {
            guard m.store.save(file, shelf) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
            let store = m.store
            m.keep { var s = store.load(file, Shelf()); s.always = was.always; store.save(file, s) }
        }
        if all { return "From now on I ask before every shortcut." }
        return rule == "always" ? "Okay, I won't ask before “\(name)” when you name it yourself. To change that, say: ask before running that shortcut." : "Okay, I ask before “\(name)”."
    }

    static func listed(_ names: [String], _ always: [String], most: Int) -> String {
        guard !names.isEmpty else { return "You have no shortcuts yet. You can make them in the Shortcuts app." }
        let shown = names.prefix(most).map { $0.flat.cut(60) }, rest = names.count - shown.count, free = always.filter(names.contains)
        return "You have \(names.count == 1 ? "one shortcut" : "\(names.count) shortcuts"): " + (rest > 0 ? shown.joined(separator: ", ") + ", and \(rest) more." : spoken(shown) + ".") + (free.isEmpty ? "" : " I don't ask before \(spoken(free.prefix(12).map { $0.flat.cut(60) })).")
    }

    enum End: Equatable { case over(code: Int32, out: String, err: String), going }

    /// What it gave back is only told. Nobody acts on it.
    static func report(_ name: String, _ end: End) throws -> String {
        guard case .over(let code, let out, let err) = end else { return "“\(name)” is still running. I am not waiting for it any longer." }
        guard code == 0 else { throw Failed("the shortcut “\(name)” ended with an error", printed: String(err.flat.prefix(400))) }
        let t = out.flat
        if t.isEmpty { return "“\(name)” has run." }
        if t.contains("\0") || t.contains("\u{FFFD}") || t.hasPrefix("%PDF") { return "“\(name)” has run. What it gave back is not text." }
        return "“\(name)” has run. It says: \(t.cut(900))"
    }

    /// Starts one of macOS's own programs, never through a shell. After `patience` seconds it goes on by itself.
    static func start(_ tool: String, _ args: [String], patience: Double, text: String? = nil, stopped: () -> Bool) throws -> End {
        let files = FileManager.default, folder = files.temporaryDirectory.appendingPathComponent("terp-\(UUID().uuidString)", isDirectory: true)
        try files.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        var going = false
        defer { if !going { try? files.removeItem(at: folder) } }          // only what was made here
        let out = folder.appendingPathComponent("out"), err = folder.appendingPathComponent("err")
        for f in [out, err] { guard files.createFile(atPath: f.path, contents: nil, attributes: [.posixPermissions: 0o600]) else { throw Trouble("there is no room for a temporary file on this Mac") } }
        var all = args
        if let text {
            let into = folder.appendingPathComponent("Text.txt")
            try Data(text.utf8).write(to: into)
            all += ["--input-path", into.path]
        }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: tool); p.arguments = all; p.standardInput = FileHandle.nullDevice
        p.standardOutput = try FileHandle(forWritingTo: out); p.standardError = try FileHandle(forWritingTo: err)
        try p.run()
        let end = Date().addingTimeInterval(patience)
        while p.isRunning {
            if stopped() { p.terminate(); throw Halt() }
            if Date() > end {
                going = true
                DispatchQueue.global(qos: .utility).async { p.waitUntilExit(); try? FileManager.default.removeItem(at: folder) }
                return .going
            }
            Thread.sleep(forTimeInterval: 0.02)
        }
        func read(_ f: URL) -> String {
            guard let h = try? FileHandle(forReadingFrom: f) else { return "" }
            defer { try? h.close() }
            var d = (try? h.read(upToCount: 400_000)) ?? Data()
            // Cut in the middle of a letter it would look like no text at all.
            if d.count == 400_000 { while let b = d.last, b & 0x80 != 0 { d.removeLast() } }
            return String(decoding: d, as: UTF8.self)
        }
        return .over(code: p.terminationStatus, out: read(out), err: read(err))
    }

    private static let tool = "/usr/bin/shortcuts"
    static func arguments(_ name: String) -> [String] { ["run", name] }

    static func run(_ name: String, text: String?, stopped: () -> Bool) throws -> End {
        let end = try start(tool, arguments(name), patience: 20, text: text, stopped: stopped)
        // Styled text comes back as RTF.
        guard case .over(0, let out, let err) = end, out.hasPrefix("{\\rtf") else { return end }
        let rich = FileManager.default.temporaryDirectory.appendingPathComponent("terp-\(UUID().uuidString).rtf")
        defer { try? FileManager.default.removeItem(at: rich) }
        try Data(out.utf8).write(to: rich, options: .atomic)
        guard case .over(0, let plain, _) = try start("/usr/bin/textutil", ["-convert", "txt", "-stdout", rich.path], patience: 5, stopped: stopped) else { return .over(code: 0, out: "\0", err: err) }
        return .over(code: 0, out: plain, err: err)
    }

    /// The names, without those the user keeps private.
    static func names(_ m: Moment) throws -> [String] {
        guard !m.practice else { throw Trouble("shortcuts are not available here") }
        #if canImport(AppKit)
        guard case .over(0, let out, _) = try start(tool, ["list"], patience: 8, stopped: m.stopped) else { throw Trouble("macOS did not give me the list of your shortcuts. Open the Shortcuts app once, then ask me again") }
        return lines(out).filter { !m.isPrivate($0) }
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }
    static func lines(_ out: String) -> [String] { out.split(whereSeparator: \.isNewline).map(String.init).filter { !$0.allSatisfy(\.isWhitespace) } }
}

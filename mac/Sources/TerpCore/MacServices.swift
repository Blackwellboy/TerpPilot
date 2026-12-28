import AppKit
import CoreAudio
import AudioToolbox
import os

/// Sound, windows, timers, memory, routines and files. Everything is read back before it counts as done.
public final class MacServices: Services, @unchecked Sendable {
    private var _alarms: [Alarm], _notes: [String], _routines: [Routine], _tongue: Tongue = .en
    // The window looks at these while a job changes them.
    public private(set) var alarms: [Alarm] { get { lock.withLock { _alarms } } set { lock.withLock { _alarms = newValue } } }
    public private(set) var notes: [String] { get { lock.withLock { _notes } } set { lock.withLock { _notes = newValue } } }
    public private(set) var routines: [Routine] { get { lock.withLock { _routines } } set { lock.withLock { _routines = newValue } } }
    public var tongue: Tongue { get { lock.withLock { _tongue } } set { lock.withLock { _tongue = newValue } } }
    public var changed: () -> Void = {}
    /// Whoever else holds the forgotten data drops it now.
    public var erased: (Helpers.Removal) -> Void = { _ in }
    /// Where "undo" is kept.
    public var keep: (@escaping () throws -> Void) -> Void = { _ in }
    /// Asked while a command runs.
    public var stopped: () -> Bool = { false }
    /// What the user keeps private.
    public let closed: Closed
    /// The app of exactly this name, if there is one.
    public var app: (String) -> (name: String, bundle: String)? = { _ in nil }
    private let store: Store, lock = NSRecursiveLock(), practice: Bool

    /// `practice`: nothing outside of this program is touched.
    public init(store: Store, practice: Bool = false) {
        let store = store.editor()
        self.store = store; self.practice = practice; closed = Closed(store.load("private", []))
        _alarms = store.load("timers", []); _notes = store.load("memory", []); _routines = store.load("routines", [])
    }

    public func facts() -> String {
        lock.lock(); defer { lock.unlock() }
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "EEEE d MMMM yyyy, HH:mm"
        var s = "Now: \(f.string(from: Date()))."
        if let v = Self.volume() { s += " Volume: \(v)." }
        if !alarms.isEmpty { s += "\nTimers: " + alarms.map { "\($0.what.isEmpty ? "timer" : $0.what.json) in \(max(1, Int($0.at.timeIntervalSinceNow / 60))) min" }.joined(separator: ", ") }
        // Old notes stay available for inspection and deletion on this Mac.
        let shared = notes.filter { !Reflexes.secretNote($0) }
        if !shared.isEmpty { s += "\nWhat you know about the user: " + shared.map(\.json).joined(separator: ", ") }
        if !routines.isEmpty { s += "\nRoutines: " + routines.map(\.name.json).joined(separator: ", ") }
        let m = moment(nil)
        for f in Knacks.all.map({ $0.facts(m) }) where !f.isEmpty { s += "\n" + f }
        return s
    }

    public func ready(_ step: Step, _ screen: Screen?, heard: Bool) throws -> Step { try Knacks.of(step.act)?.ready(step, moment(screen), heard: heard) ?? step }
    public func serve(_ step: Step, _ screen: Screen?) throws -> String {
        let back = try carry(step, screen)
        if ["timer", "routine", "private"].contains(step.act), lock.withLock({ unsaved }) { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
        return back
    }
    private func carry(_ step: Step, _ screen: Screen?) throws -> String {
        switch step.act {
        case "pc": return try pc(step, screen)
        case "timer": return try timer(step)
        case "remember":
            let n = (step.string("note") ?? "").flat
            guard !n.isEmpty else { throw Trouble("there is nothing to remember") }
            guard !Reflexes.secretNote(n) else { throw Trouble("use a password manager for credentials") }
            let note = String(n.prefix(400))
            let fresh = try editNotes { list in
                guard !list.contains(note) else { return false }
                list.append(note)
                if list.count > 200 { list.removeFirst() }
                return true
            }
            if fresh { keep { [weak self] in try self?.editNotes { $0.removeAll { $0 == note } } } }
            return ""
        case "forget":
            let n = (step.string("note") ?? "").flat
            let was = try editNotes { list in
                guard let was = list.first(where: { $0.lowercased() == n.lowercased() }) else { throw Trouble("there is no note \(n.json)") }
                list.removeAll { $0 == was }
                return was
            }
            keep { [weak self] in try self?.editNotes { if !$0.contains(was) { $0.append(was) } } }
            return ""
        case "routine":
            let name = Words.joined(step.string("name") ?? ""), goals = step.strings("goals").map(\.flat).filter { !$0.isEmpty }
            guard !name.isEmpty, !goals.isEmpty else { throw Trouble("a routine needs a name and at least one goal") }
            guard !Words.isStop(name), Words.verdict(name) == nil else { throw Trouble("\(name.json) already means something else. A routine needs another name") }
            let old = routines.first { $0.name == name }, made = Routine(name: name, goals: Array(goals.prefix(12)))
            put(made); keep { [weak self] in if let old { self?.put(old) } else { self?.lock.withLock { self?.routines.removeAll { $0.name == name } }; self?.save() } }
            return ""
        case "private": return try hush(step, screen)
        case "run": if practice { throw Trouble("run is not available here") }; return try run(step.string("command") ?? "")
        case "find": if practice { throw Trouble("find is not available here") }; return try find(step)
        default:
            guard let k = Knacks.of(step.act) else { throw Trouble("\(step.act) is not available here") }
            return try k.serve(step, moment(screen))
        }
    }
    private func moment(_ s: Screen?) -> Moment {
        Moment(screen: s, store: store, practice: practice, isPrivate: { [weak self] n in self?.isPrivate(n, nil) == true }, stopped: { [weak self] in self?.stopped() ?? true }, keep: { [weak self] back in self?.keep(back) }, erase: { [weak self] since, work in if let self { try self.erase(since, work) } else { throw Halt() } }, tongue: tongue)
    }
    private func erase(_ scope: Helpers.Removal, _ work: () throws -> Void) throws {
        // Behind the lock, or a timer that rings meanwhile would write the old lists once more. Read again also if it broke off.
        defer { changed(); erased(scope) }
        try lock.withLock {
            defer { _alarms = store.load("timers", []); _notes = store.load("memory", []); _routines = store.load("routines", []) }
            try work()
        }
    }
    /// What the knacks want to tell or do now. It may read files, so not on the main thread.
    public func dueKnacks() -> [Due] { let m = moment(nil); return Knacks.all.flatMap { $0.due(m) } }

    /// The last thing could not be written, for instance on a full disk.
    public private(set) var unsaved = false
    private func save() { lock.withLock { let ok = [store.save("timers", alarms), store.save("routines", routines), store.save("private", closed.all)]; unsaved = ok.contains(false) }; changed() }

    /// Reapply only this edit to the latest notes. A failed write never
    /// publishes an in-memory change or registers an undo for it.
    private func editNotes<T>(_ change: (inout [String]) throws -> T) throws -> T {
        let result = try lock.withLock {
            var list = store.load("memory", [String]())
            let result = try change(&list)
            guard store.save("memory", list) else {
                throw Trouble("I couldn't save that note. Check the file and try again.")
            }
            _notes = list
            return result
        }
        changed()
        return result
    }

    public func put(_ r: Routine) { lock.withLock { if let i = routines.firstIndex(where: { $0.id == r.id || $0.name == r.name }) { routines[i] = r } else { routines.append(r) } }; save() }
    public func remove(routine: UUID) { lock.withLock { routines.removeAll { $0.id == routine } }; save() }
    @discardableResult public func remove(note: String) -> Bool {
        do { try editNotes { $0.removeAll { $0 == note } }; return true }
        catch { return false }
    }
    public func remove(alarm: UUID) { lock.withLock { alarms.removeAll { $0.id == alarm } }; save() }
    /// The timers that are due now. They are taken off the list.
    public func due() -> [Alarm] {
        let now = Date(), hit = lock.withLock { alarms.filter { $0.at <= now } }
        if !hit.isEmpty { lock.withLock { alarms.removeAll { $0.at <= now } }; save() }
        return hit
    }
    /// The routine that goes by these words.
    public func routine(for text: String) -> Routine? {
        let said = Reflexes.plain(text), bare = Rule(#"^(?:run|start|do|begin) (?:the |my )?|^(?:it's|its) | routine$"#).replace(said, "")
        return lock.withLock { routines.first { [said, bare].contains($0.name) } }
    }

    // MARK: what is private

    private func entry(_ name: String, _ s: Screen?) -> Shut? {
        if name.hasPrefix("this") { return s?.cover }
        let want = Words.joined(name), a = app(name)?.bundle
        return closed.all.first { $0.id == want || a != nil && $0.bundle == a } ?? closed.all.first { Shut.isSite($0.name) && Shut.core($0.name) == want }
    }
    public func isPrivate(_ name: String, _ s: Screen?) -> Bool { entry(name, s) != nil }
    /// Gives what to say.
    private func hush(_ step: Step, _ s: Screen?) throws -> String {
        let name = (step.string("name") ?? "").flat
        if step.bool("list") {
            let all = closed.all.map(\.name)
            return "I stay out of password managers" + (all.isEmpty ? ". To add an app or a site, say “never look at” and its name." : ", and out of " + (all.count > 1 ? all.dropLast().joined(separator: ", ") + " and " : "") + all.last! + ".")
        }
        if step.bool("off") {
            guard let e = entry(name, s) else { throw Trouble("\(name.json) is not on the list of what is private") }
            remove(shut: e)
            return "Okay, I look at \(e.name) again."
        }
        if name.hasPrefix("this") {
            guard let s else { throw Trouble("there is no window in front") }
            if let c = s.cover { return "I already stay out of \(c.name)." }
            guard s.isBrowser, name != "this app" else { return add(Shut(name: s.app, bundle: s.bundle.isEmpty ? nil : s.bundle)) }
            let site = Shut.site(s.url)
            guard Shut.isSite(site) else { throw Trouble("I can't see which site this is. Say “never look at” and its name") }
            return add(Shut(name: site))
        }
        return try shut(name)
    }
    /// By its name, as it is said or typed: an app, an address, or a word that stands in the title.
    @discardableResult public func shut(_ said: String) throws -> String {
        let name = said.flat, w = Words.clean(name)
        if let a = app(name) { return add(Shut(name: a.name, bundle: a.bundle)) }
        let site = Shut.site(name)
        if !name.contains(" "), Shut.isSite(site) { return add(Shut(name: site)) }
        // "Chase and Slack" are two, unless something is called that.
        let parts = Rule(#",? and |, "#, .caseInsensitive).split(name).filter { !Words.clean($0).isEmpty }
        if parts.count > 1 { return try parts.map { try shut($0) }.joined(separator: " ") }
        guard w.joined().count > 2, w.count < 6 else { throw Trouble("say the name of an app or a site") }
        return add(Shut(name: name.prefix(1) == name.prefix(1).lowercased() ? name.capital : name))
    }
    private func add(_ e: Shut) -> String {
        guard !closed.all.contains(where: { $0.id == e.id }) else { return "I already stay out of \(e.name)." }
        closed.all.append(e); save()
        return e.bundle != nil ? "Okay, from now on I stay out of \(e.name)." : Shut.isSite(e.name) ? "Okay, from now on I stay out of \(e.name)." : "Okay, from now on I stay out of every window and page with “\(e.name)” in its name."
    }
    public func remove(shut e: Shut) { closed.all.removeAll { $0.id == e.id }; save() }

    private func timer(_ step: Step) throws -> String {
        if let c = step.string("cancel") {
            func name(_ s: String) -> String { let w = Words.joined(s); return w.hasPrefix("to ") ? String(w.dropFirst(3)) : w }          // "to call mom" is the reminder "call mom"
            let want = name(c)
            let all = alarms, same = all.filter { name($0.what) == want }, plain = want.isEmpty || ["timer", "the timer", "it", "that", "reminder", "true", "1"].contains(want)
            if same.count > 1 { throw Trouble("there are \(same.count) timers called \(c.json)") }
            guard let a = same.first ?? (all.count == 1 && plain ? all[0] : nil) else { throw Trouble("there is no timer called \(c.json)") }
            remove(alarm: a.id); keep { [weak self] in self?.lock.withLock { self?.alarms.append(a); self?.alarms.sort { $0.at < $1.at } }; self?.save() }
            return ""
        }
        guard let m = step.double("seconds").map({ $0 / 60 }) ?? step.double("minutes"), m > 0, m <= 60 * 24 * 30 else { throw Trouble("a timer needs a number of minutes") }
        let a = Alarm(at: Date().addingTimeInterval(m * 60), what: (step.string("for") ?? "").flat.cut(80))
        lock.withLock { alarms.append(a); alarms.sort { $0.at < $1.at } }
        save(); keep { [weak self] in self?.remove(alarm: a.id) }
        return ""
    }

    /// A folder a person would call one. An app or a document made of files is none.
    static func isFolder(_ path: String) -> Bool { var is_ = ObjCBool(false); return FileManager.default.fileExists(atPath: path, isDirectory: &is_) && is_.boolValue && !NSWorkspace.shared.isFilePackage(atPath: path) }
    /// What is called exactly that comes first, then the newest: "harbor" is Harbor, not a newer harbor_old. And how many are called exactly that.
    static func ranked(_ hits: [(String, Date)], _ words: [String]) -> ([String], Int) {
        let want = words.joined(separator: " ")
        func same(_ p: String) -> Bool { let u = URL(fileURLWithPath: p); return [u.lastPathComponent, u.deletingPathExtension().lastPathComponent].contains { Words.joined($0) == want } }
        let all = hits.map { (path: $0.0, at: $0.1, same: same($0.0)) }.sorted { $0.same != $1.same ? $0.same : $0.at > $1.at }
        return (all.prefix(8).map(\.path), all.filter(\.same).count)
    }

    private func find(_ step: Step) throws -> String {
        var words = Words.clean(step.string("words") ?? "").filter { !["the", "my", "file", "files", "a"].contains($0) }
        // "The harbor folder" is a folder called Harbor.
        let folder = step.string("kind") == "folder" || words.count > 1 && ["folder", "folders"].contains(words.last!)
        if folder, words.count > 1 { words.removeAll { ["folder", "folders"].contains($0) } }
        words = Array(words.prefix(6))
        guard !words.isEmpty else { throw Trouble("say which words are in the name") }
        // The words are cut to letters and digits above, so they cannot leave the quotes of the query.
        let q = words.map { "kMDItemDisplayName == \"*\($0)*\"cd" }.joined(separator: " && ")
        let p = Process(), out = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/mdfind")
        p.arguments = ["-onlyin", FileManager.default.homeDirectoryForCurrentUser.path, q]
        p.standardOutput = out; p.standardError = FileHandle.nullDevice
        try p.run()
        let stop = stopped, end = Date().addingTimeInterval(6)
        DispatchQueue.global().async { while p.isRunning { if Date() > end || stop() { p.terminate(); return }; Thread.sleep(forTimeInterval: 0.05) } }
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        let hits = String(decoding: out.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self).split(separator: "\n").map(String.init).filter { !$0.contains("/Library/") && !$0.contains("/node_modules/") && !$0.contains("/.") }
            .filter { !folder || Self.isFolder($0) }
        p.waitUntilExit()
        if stopped() { throw Halt() }
        // Ended before it was through: then nothing found does not mean that there is nothing.
        guard !hits.isEmpty || p.terminationReason == .exit else { throw Trouble("Spotlight took too long to search") }
        guard !hits.isEmpty else { return "No \(folder ? "folder" : "file") in the home folder has \(words.joined(separator: " and ")) in its name." }
        let date = { (p: String) in (try? FileManager.default.attributesOfItem(atPath: p)[.modificationDate] as? Date) ?? .distantPast }
        let (best, exact) = Self.ranked(hits.prefix(5000).map { ($0, date($0)) }, words), first = URL(fileURLWithPath: best[0])
        // Going into a folder changes nothing. A file, or an app, is only shown.
        let goes = folder && (exact == 1 || hits.count == 1) && NSWorkspace.shared.open(first)
        if !goes { NSWorkspace.shared.activateFileViewerSelecting([first]) }
        return "Found \(hits.count). \(goes ? "The first is open in the Finder." : exact > 0 ? "The first has exactly that name and is selected in the Finder." : "The newest is selected in the Finder.") " + best.map { $0.replacingOccurrences(of: home, with: "~").json }.joined(separator: ", ")
    }

    // MARK: commands. Each one was shown to the user, whole, and got a yes.

    private static let groups = OSAllocatedUnfairLock<Set<pid_t>>(initialState: [])
    /// The app is quit: a command that still runs ends with it.
    public static func endCommands() { for g in groups.withLock({ $0 }) { kill(-g, SIGKILL) } }
    func run(_ command: String, _ most: Double = 180) throws -> String {
        let c = command.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !c.isEmpty else { throw Trouble("there is no command") }
        guard !Rule(#"(?:^|[\s;&|(`/\\'"$={])sudo\b|with administrator privileges"#, .caseInsensitive).has(c) else { throw Trouble("I don't run commands as the administrator") }
        // The question shows it whole. What cannot be shown is not run.
        guard c.count <= 3000 else { throw Trouble("that command is too long to show. Make it shorter") }
        guard !c.unicodeScalars.contains(where: { $0 != "\n" && $0 != "\t" && [.control, .format, .lineSeparator, .paragraphSeparator].contains($0.properties.generalCategory) }) else { throw Trouble("that command has characters in it that nobody can see") }
        let out = Pipe(), got = Got()
        out.fileHandleForReading.readabilityHandler = { h in let d = h.availableData; if d.isEmpty { h.readabilityHandler = nil } else { got.add(d) } }
        // In a group of its own, so that all it starts can be ended with it.
        var files: posix_spawn_file_actions_t?, how: posix_spawnattr_t?, pid = pid_t(0), status = Int32(0), over = false
        posix_spawn_file_actions_init(&files); posix_spawnattr_init(&how)
        defer { posix_spawn_file_actions_destroy(&files); posix_spawnattr_destroy(&how) }
        let to = out.fileHandleForWriting.fileDescriptor
        posix_spawn_file_actions_addopen(&files, 0, "/dev/null", O_RDONLY, 0); posix_spawn_file_actions_adddup2(&files, to, 1); posix_spawn_file_actions_adddup2(&files, to, 2)
        posix_spawn_file_actions_addchdir_np(&files, FileManager.default.homeDirectoryForCurrentUser.path)
        posix_spawnattr_setflags(&how, Int16(POSIX_SPAWN_SETPGROUP | POSIX_SPAWN_CLOEXEC_DEFAULT)); posix_spawnattr_setpgroup(&how, 0)
        let env = ProcessInfo.processInfo.environment.merging(["PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"]) { $1 }.map { "\($0)=\($1)" }
        func copied(_ all: [String]) -> [UnsafeMutablePointer<CChar>?] { all.map { strdup($0) } + [nil] }
        var argv = copied(["/bin/zsh", "-c", c]), envp = copied(env)
        defer { (argv + envp).forEach { free($0) } }
        let failed = posix_spawn(&pid, "/bin/zsh", &files, &how, &argv, &envp)
        try? out.fileHandleForWriting.close()
        guard failed == 0 else { throw Trouble("the command could not be started") }
        let group = pid
        Self.groups.withLock { _ = $0.insert(group) }; defer { Self.groups.withLock { _ = $0.remove(group) } }
        func runs() -> Bool { if !over, waitpid(pid, &status, WNOHANG) != 0 { over = true }; return !over }
        func end() { kill(-pid, SIGTERM); for _ in 0..<10 where runs() { Thread.sleep(forTimeInterval: 0.025) }; kill(-pid, SIGKILL); if !over { waitpid(pid, &status, 0); over = true } }
        let late = Date().addingTimeInterval(most)
        while runs() {
            if stopped() { end(); throw Halt() }
            if Date() > late { end(); throw Unsure("the command was still running after \(Int(most)) seconds, so I ended it") }
            Thread.sleep(forTimeInterval: 0.02)
        }
        Thread.sleep(forTimeInterval: 0.05)
        let text = got.text.trimmingCharacters(in: .whitespacesAndNewlines)
        let code = status & 0x7f == 0 ? status >> 8 & 0xff : status & 0x7f
        // What was to come after it may need what it did not do.
        guard code == 0 else { throw Failed("the command ended with error \(code)", printed: text.count > 1500 ? String(text.prefix(400)) + " … " + String(text.suffix(1000)) : text) }
        return "The command worked." + (text.isEmpty ? "" : " It printed: " + (text.count > 3500 ? String(text.prefix(2000)) + " … " + String(text.suffix(1400)) : text))
    }
    private final class Got: @unchecked Sendable {
        private let lock = NSLock(); private var d = Data()
        func add(_ x: Data) { lock.withLock { if d.count < 400_000 { d.append(x) } } }
        var text: String { lock.withLock { String(decoding: d, as: UTF8.self) } }
    }
    /// One of macOS's own small programs.
    @discardableResult private func tool(_ path: String, _ args: [String], polls: Int = 600) throws -> String {
        let p = Process(), out = Pipe()
        p.executableURL = URL(fileURLWithPath: path); p.arguments = args; p.standardOutput = out; p.standardError = FileHandle.nullDevice; p.standardInput = FileHandle.nullDevice
        try p.run()
        for _ in 0..<polls where p.isRunning { if stopped() { p.terminate(); throw Halt() }; Thread.sleep(forTimeInterval: 0.02) }
        if p.isRunning { p.terminate(); throw Unsure("macOS did not say whether that worked. It may be asking you something, or still be busy with it") }
        guard p.terminationStatus == 0 else { throw Trouble("macOS did not let me do that") }
        return String(decoding: out.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
    }
    /// The name macOS has for Wi-Fi, such as en0.
    static func wifi(_ list: String) -> String? { Rule(#"Hardware Port: (?:Wi-Fi|AirPort)\s+Device: (\w+)"#).find(list)?[1] }

    // MARK: the Mac itself

    private static let windowed: Set<String> = ["minimize", "maximize", "restore", "left half", "right half", "other screen", "full screen", "leave full screen", "close"]
    private static let inBrowser: [String: String] = ["back": "cmd+[", "forward": "cmd+]", "reload": "cmd+r"]
    private static let inTabs: [String: String] = ["close tab": "cmd+w", "new tab": "cmd+t", "next tab": "ctrl+tab", "previous tab": "ctrl+shift+tab"]

    static func targetsWindow(_ step: Step) -> Bool {
        guard step.act == "pc", let action = step.string("act")?.lowercased() else { return false }
        return windowed.contains(action) || inBrowser[action] != nil || inTabs[action] != nil
    }

    private func pc(_ step: Step, _ s: Screen?) throws -> String {
        let act = (step.string("act") ?? "").lowercased()
        if practice, !Self.windowed.contains(act) { throw Trouble("\(act) is not available here") }
        if Self.windowed.contains(act) {
            guard let s else { throw Trouble("there is no window in front") }
            let was = s.place
            try s.window(act)
            if ["maximize", "left half", "right half", "other screen"].contains(act), let was { keep { try s.move(to: was) } }
            if act == "full screen" { keep { try s.window("leave full screen") } }
            return ""
        }
        if let k = Self.inBrowser[act] {
            // Command R runs the program in Xcode, so elsewhere only where the menu says that it reloads.
            guard let s, s.isBrowser || Chord(k).flatMap({ s.command($0)?.last }).map({ Rule(#"\b(?:reload|refresh|back|forward)\b"#, .caseInsensitive).has($0) }) ?? false else { throw Trouble("there is no page in front") }
            try s.key(k); return ""
        }
        if let k = Self.inTabs[act] {
            guard let s else { throw Trouble("there is no window in front") }
            // Command W on a window without tabs would close the window.
            if !s.isBrowser, !(Chord(k).flatMap { s.command($0) }.map { ($0.last ?? "").lowercased().contains("tab") } ?? false) { throw Trouble("this app has no tabs that I know of") }
            if act == "close tab" && s.isBrowser { try? s.read(); if s.tabs.count < 2 { throw Trouble("this is the only tab. Say close the window to close it") } }
            try s.key(k); return ""
        }
        switch act {
        case "volume", "louder", "quieter":
            guard let now = Self.volume() else { throw Trouble("this sound device has no volume of its own") }
            let to = act == "volume" ? step.int("to") ?? now : now + (act == "louder" ? 10 : -10), aim = min(100, max(0, to))
            let silent = Self.muted() == true
            if aim > 0 { Self.mute(false) }
            Self.volume(aim)
            var got = Self.volume()
            for _ in 0..<10 where abs((got ?? -99) - aim) > 7 { Thread.sleep(forTimeInterval: 0.03); got = Self.volume() }       // some devices take a moment, and many know only 16 steps
            guard let got, abs(got - aim) <= 7 else { throw Trouble("the volume did not change") }
            keep { Self.volume(now); if silent { Self.mute(true) } }
        case "mute", "unmute":
            let was = Self.muted()
            guard Self.mute(act == "mute") else { throw Trouble("this sound device cannot be muted") }
            if let was, was != (act == "mute") { keep { Self.mute(was) } }
        case "play song":
            try Self.playSong { try self.tool("/usr/bin/osascript", ["-e", $0], polls: 200) }
        case "play", "pause":
            if let why = Self.leftAlone(act, Self.sounding()) {
                if act == "play" { throw Trouble(why) }         // it does not play, so what was to come after it waits
                return tongue == .de && act == "pause" ? "Es läuft gerade nichts." : why.capital + "."
            }
            Self.media(16)
        case "next": Self.media(17)
        case "previous": Self.media(18)
        case "brighter": for _ in 0..<2 { Self.media(2) }
        case "darker": for _ in 0..<2 { Self.media(3) }
        case "screen off": try tool("/usr/bin/pmset", ["displaysleepnow"])
        case "sleep": try tool("/usr/bin/pmset", ["sleepnow"])
        case "restart", "shut down", "log out":
            do { try tool("/usr/bin/osascript", ["-e", "tell application \"System Events\" to \(act)"]) } catch let h as Halt { throw h } catch let u as Unsure { throw u } catch { throw Trouble("macOS did not let me do that. Allow TerpPilot to control System Events in System Settings, Privacy, Automation") }
        case "empty trash":
            do { try tool("/usr/bin/osascript", ["-e", "tell application \"Finder\" to empty trash"]) } catch let h as Halt { throw h } catch let u as Unsure { throw u } catch { throw Trouble("the Trash could not be emptied. Allow TerpPilot to control the Finder in System Settings, Privacy, Automation") }
        case "wifi on", "wifi off":
            guard let d = Self.wifi(try tool("/usr/sbin/networksetup", ["-listallhardwareports"])) else { throw Trouble("this Mac has no Wi-Fi") }
            let on = act == "wifi on"
            try tool("/usr/sbin/networksetup", ["-setairportpower", d, on ? "on" : "off"])
            guard try tool("/usr/sbin/networksetup", ["-getairportpower", d]).contains(on ? ": On" : ": Off") else { throw Trouble("Wi-Fi did not change") }
        case "mission control": try tool("/usr/bin/open", ["-a", "Mission Control"])
        case "dark mode", "light mode": try dark(act == "dark mode")
        case "screenshot":
            guard CGPreflightScreenCaptureAccess() else { throw Trouble("Terp needs Screen Recording access for a screenshot") }
            let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "yyyy-MM-dd 'at' HH.mm.ss"
            let file = FileManager.default.urls(for: .desktopDirectory, in: .userDomainMask)[0].appendingPathComponent("Screenshot \(f.string(from: Date())).png")
            let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture"); p.arguments = ["-x", file.path]
            try p.run()
            for _ in 0..<200 where p.isRunning { Thread.sleep(forTimeInterval: 0.05) }
            if p.isRunning { p.terminate() }
            guard FileManager.default.fileExists(atPath: file.path) else { throw Trouble("the screenshot was not saved") }
            return tongue == .de ? "Der Screenshot liegt auf dem Schreibtisch." : "The screenshot is on the desktop."
        case "lock":
            for down in [true, false] { let e = CGEvent(keyboardEventSource: nil, virtualKey: Keys.code("q") ?? 12, keyDown: down); e?.flags = [.maskCommand, .maskControl]; e?.post(tap: .cghidEventTap) }
        default: throw Trouble("I don't know how to do \(act.json)")
        }
        return ""
    }

    /// In a process of its own: AppleScript belongs to the main thread, and macOS may ask the user first.
    private static func appearance(_ script: String) throws -> String {
        let p = Process(), out = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
        p.arguments = ["-e", "tell application \"System Events\" to tell appearance preferences to \(script)"]
        p.standardOutput = out; p.standardError = FileHandle.nullDevice; p.standardInput = FileHandle.nullDevice
        try p.run()
        for _ in 0..<600 where p.isRunning { Thread.sleep(forTimeInterval: 0.05) }
        if p.isRunning { p.terminate() }
        guard !p.isRunning, p.terminationStatus == 0 else { throw Trouble("macOS did not let me change that. Allow TerpPilot to control System Events in System Settings, Privacy, Automation") }
        return String(decoding: out.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self).flat
    }
    private func dark(_ on: Bool) throws {
        let was = try Self.appearance("get dark mode") == "true"
        if was == on { return }
        _ = try Self.appearance("set dark mode to \(on)")
        guard try Self.appearance("get dark mode") == "\(on)" else { throw Trouble("the appearance did not change") }
        keep { _ = try Self.appearance("set dark mode to \(was)") }
    }

    /// For an unspecified song use the user's Music queue or library. A
    /// global media toggle could pause a video or restart a different player.
    static func playSong(_ run: (String) throws -> String) throws {
        let script = """
        tell application id "com.apple.Music"
            if player state is playing then return "playing"
            try
                play
            on error
                if not (exists track 1 of library playlist 1) then return "empty"
                play track 1 of library playlist 1
            end try
            repeat 15 times
                if player state is playing then return "playing"
                delay 0.1
            end repeat
            if not (exists track 1 of library playlist 1) then return "empty"
            return "stopped"
        end tell
        """
        let result: String
        do { result = try run(script).flat }
        catch is Halt { throw Halt() }
        catch { throw Trouble("Music did not answer. Check TerpPilot’s access to Music in Privacy & Security, Automation") }
        switch result {
        case "playing": return
        case "empty": throw Trouble("Music has no song ready. Choose a song or playlist in Music first")
        default: throw Trouble("Music did not confirm playback. Choose a song in Music and try again")
        }
    }

    /// The media keys of the keyboard: whatever is playing answers.
    private static func media(_ key: Int) {
        for down in [true, false] {
            NSEvent.otherEvent(with: .systemDefined, location: .zero, modifierFlags: NSEvent.ModifierFlags(rawValue: down ? 0xa00 : 0xb00), timestamp: 0, windowNumber: 0, context: nil, subtype: 8,
                               data1: key << 16 | (down ? 0xa : 0xb) << 8, data2: -1)?.cgEvent?.post(tap: .cghidEventTap)
        }
    }

    // MARK: sound

    /// The key only switches between playing and not. Pausing what is silent would start it, and playing what plays would stop it.
    static func leftAlone(_ act: String, _ sounding: Bool?) -> String? {
        switch (act, sounding) {
        case ("pause", false): "nothing is playing"
        case ("play", true): "another app has its sound on already. I can't tell whether that is your music, so I left it alone"
        default: nil
        }
    }
    /// Does any other program make a sound right now? Nothing if macOS does not say.
    private static func sounding() -> Bool? {
        func list(_ of: AudioObjectID, _ what: AudioObjectPropertySelector) -> [AudioObjectID]? {
            var a = AudioObjectPropertyAddress(mSelector: what, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain), size = UInt32(0)
            guard AudioObjectGetPropertyDataSize(of, &a, 0, nil, &size) == noErr else { return nil }
            var out = [AudioObjectID](repeating: 0, count: Int(size) / MemoryLayout<AudioObjectID>.size)
            return AudioObjectGetPropertyData(of, &a, 0, nil, &size, &out) == noErr ? out : nil
        }
        func number(_ of: AudioObjectID, _ what: AudioObjectPropertySelector) -> UInt32 {
            var a = AudioObjectPropertyAddress(mSelector: what, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain), v = UInt32(0), size = UInt32(4)
            return AudioObjectGetPropertyData(of, &a, 0, nil, &size, &v) == noErr ? v : 0
        }
        return list(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyProcessObjectList)?.contains { number($0, kAudioProcessPropertyIsRunningOutput) != 0 && number($0, kAudioProcessPropertyPID) != UInt32(getpid()) }
    }

    private static func device() -> AudioDeviceID? {
        var id = AudioDeviceID(0), size = UInt32(MemoryLayout<AudioDeviceID>.size)
        var a = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyDefaultOutputDevice, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
        return AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &a, 0, nil, &size, &id) == noErr && id != 0 ? id : nil
    }
    private static func address(_ s: AudioObjectPropertySelector) -> AudioObjectPropertyAddress { AudioObjectPropertyAddress(mSelector: s, mScope: kAudioDevicePropertyScopeOutput, mElement: kAudioObjectPropertyElementMain) }
    public static func volume() -> Int? {
        guard let d = device() else { return nil }
        var v = Float32(0), size = UInt32(4), a = address(kAudioHardwareServiceDeviceProperty_VirtualMainVolume)
        return AudioObjectGetPropertyData(d, &a, 0, nil, &size, &v) == noErr ? Int((v * 100).rounded()) : nil
    }
    static func volume(_ to: Int) {
        guard let d = device() else { return }
        var v = Float32(to) / 100, a = address(kAudioHardwareServiceDeviceProperty_VirtualMainVolume)
        AudioObjectSetPropertyData(d, &a, 0, nil, 4, &v)
    }
    static func muted() -> Bool? {
        guard let d = device() else { return nil }
        var v = UInt32(0), size = UInt32(4), a = address(kAudioDevicePropertyMute)
        return AudioObjectGetPropertyData(d, &a, 0, nil, &size, &v) == noErr ? v != 0 : nil
    }
    @discardableResult static func mute(_ on: Bool) -> Bool {
        guard let d = device() else { return false }
        var v = UInt32(on ? 1 : 0), a = address(kAudioDevicePropertyMute)
        return AudioObjectSetPropertyData(d, &a, 0, nil, 4, &v) == noErr
    }
}

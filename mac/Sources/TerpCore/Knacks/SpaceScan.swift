import Foundation

/// What takes the room in the home folder, as far as one can see in a few seconds and without macOS asking about every folder.
final class SpaceScan {
    final class Node {
        let name: String, deep: Int; weak var up: Node?; var size: Int64 = 0, kids: [Node] = []
        init(_ name: String, _ up: Node?) { self.name = name; self.up = up; deep = (up?.deep ?? -1) + 1 }
    }
    let home: String, only: String?, full: Bool, open: Set<String>
    private(set) var top: Node, files: [(size: Int64, path: String)] = [], left: [String] = [], old: Int64 = 0, done = false, seen = 0
    static let big: Int64 = 50_000_000, deepest = 7

    init(_ home: URL, only: String? = nil, full: Bool = false, open: Set<String> = []) {
        self.home = home.path; self.only = only; self.full = full; self.open = open
        top = Node(only ?? "", nil)
    }

    // MARK: what is left alone

    /// macOS asks for each of these by itself, or keeps them shut. With Full Disk Access it does neither.
    static let shut: [(String, String)] = [
        ("Desktop", "Desktop"), ("Documents", "Documents"), ("Downloads", "Downloads"), ("Music/Music", "the Music library"), ("Movies/TV", "the TV library"),
        ("Library/Application Support/MobileSync", "iPhone and iPad backups"), (".Trash", "the Trash"),
        ("Library/Containers", "the data of other apps"), ("Library/Group Containers", "the data of other apps"), ("Library/Daemon Containers", "the data of other apps"),
        ("Library/Mail", "mail, messages and the like"), ("Library/Messages", "mail, messages and the like"), ("Library/Calendars", "mail, messages and the like"), ("Library/Reminders", "mail, messages and the like"),
        ("Library/Safari", "mail, messages and the like"), ("Library/Application Support/AddressBook", "mail, messages and the like"), ("Library/Application Support/CallHistoryDB", "mail, messages and the like"),
        ("Library/HomeKit", "mail, messages and the like"), ("Library/Application Support/com.apple.TCC", "mail, messages and the like"), ("Library/Photos", "the Photos library"),
    ]
    /// Looking into these can fetch what is only in the cloud.
    static let cloud = ["Library/Mobile Documents": "iCloud Drive", "Library/CloudStorage": "cloud drives"]
    static let libraries: [String: String] = ["photoslibrary": "the Photos library", "photolibrary": "the Photos library", "aplibrary": "the Photos library", "musiclibrary": "the Music library", "tvlibrary": "the TV library"]
    private static let shutNames = Dictionary(shut.map { ($0.0, $0.1) }, uniquingKeysWith: { a, _ in a })

    func why(_ rel: String) -> String? {
        if let c = Self.cloud[rel] { return c }
        if full || rel == only || open.contains(rel) { return nil }
        return Self.shutNames[rel] ?? Self.libraries[(rel as NSString).pathExtension.lowercased()]
    }
    /// Only a program with Full Disk Access can open this file. The others get a plain no, and nobody is asked.
    static func seesAll(_ home: URL) -> Bool {
        guard let f = fopen(home.appendingPathComponent("Library/Application Support/com.apple.TCC/TCC.db").path, "r") else { return false }
        fclose(f)
        return true
    }

    // MARK: the walk

    static let packages: Set<String> = ["app", "photoslibrary", "photolibrary", "musiclibrary", "tvlibrary", "imovielibrary", "fcpbundle", "logicx", "band", "bundle", "framework", "pkg", "mpkg", "rtfd", "pages", "numbers", "key", "sparsebundle", "utm", "pvm", "vmwarevm", "xcarchive", "download"]
    private static let late: Set<String> = ["node_modules", "site-packages", "__pycache__", ".git", ".venv", "venv"]         // very many small files: these come last

    /// Entries of a folder, or nothing if it is shut.
    static func names(_ path: String) -> [String]? {
        guard let d = opendir(path) else { return nil }
        defer { closedir(d) }
        var out: [String] = []
        while let e = readdir(d) {
            let n = withUnsafePointer(to: &e.pointee.d_name) { p in p.withMemoryRebound(to: CChar.self, capacity: 1) { String(cString: $0) } }
            if n != ".", n != ".." { out.append(n) }
        }
        return out
    }

    func run(seconds: Double, now: Date = Date(), check: () throws -> Void) throws {
        let end = Date().addingTimeInterval(seconds), start = only.map { home + "/" + $0 } ?? home
        typealias Job = (path: String, rel: String, node: Node, sum: Node?)
        var todo: [Job] = [(start, only ?? "", top, nil)], last: [Job] = [], at = 0, twice: Set<UInt64> = [], whole: [(Node, String)] = []
        guard let base = SpaceFile((start as NSString).resolvingSymlinksInPath) else { throw Trouble("there is no folder \(only ?? "of yours")") }
        // Level by level, so that a cut in the middle has still seen a bit of everything.
        while true {
            let job: Job
            if at < todo.count { job = todo[at]; at += 1; if at > 20000 { todo.removeFirst(at); at = 0 } } else if let l = last.popLast() { job = l } else { done = true; break }
            try check()
            if seen > 0, Date() > end { break }
            guard let all = Self.names(job.path) else {
                if job.path == start { throw Trouble("macOS does not let me see \(only ?? "your home folder"). Allow it in System Settings, Privacy & Security, Files & Folders, TerpPilot") }
                continue
            }
            seen += 1
            var here: Int64 = 0
            let isDownloads = job.path == home + "/Downloads", inPackage = job.sum != nil
            for name in all {
                let rel = job.rel.isEmpty ? name : job.rel + "/" + name, path = job.path + "/" + name
                if !inPackage, let w = why(rel) { if !left.contains(w), SpaceFile(path) != nil { left.append(w) }; continue }
                guard let f = SpaceFile(path), f.device == base.device else { continue }
                if f.isFolder {
                    if f.isFar { continue }
                    if inPackage { todo.append((path, rel, job.node, job.sum)); continue }
                    let isPackage = Self.packages.contains((name as NSString).pathExtension.lowercased())
                    if isPackage { let n = Node(name, job.node); whole.append((n, path)); todo.append((path, rel, n, n)); continue }
                    var kid = job.node
                    if kid.deep < Self.deepest { kid = Node(name, job.node); job.node.kids.append(kid) }
                    if Self.late.contains(name) { last.append((path, rel, kid, nil)) } else { todo.append((path, rel, kid, nil)) }
                } else if f.isFile {
                    if f.names > 1, !twice.insert(f.id).inserted { continue }           // one file under two names takes its room once
                    here += f.room
                    if f.room >= Self.big, !inPackage { files.append((f.room, path)) }
                    if isDownloads, now.timeIntervalSince(f.changed) > 90 * 86400 { old += f.room }
                }
            }
            var up: Node? = job.node
            while let n = up { n.size += here; up = n.up }
        }
        files += whole.filter { $0.0.size >= Self.big }.map { ($0.0.size, $0.1) }
        files.sort { $0.size > $1.size }
    }

    // MARK: the words for it

    /// Their names say nothing, what is in them does.
    private static let holders: Set<String> = ["", "Library", "Library/Application Support", "Library/Developer", "Library/Developer/Xcode", "Library/Containers", "Library/Group Containers"]
    private static let known: [String: String] = [
        "Library/Caches": "caches, which apps build again by themselves", ".cache": "caches of command line tools", "Library/Application Support/MobileSync": "backups of an iPhone or iPad",
        "Library/Developer/Xcode/DerivedData": "leftovers of Xcode's builds, which it makes again", "Library/Developer/Xcode/Archives": "app archives from Xcode", "Library/Developer/Xcode/iOS DeviceSupport": "Xcode's files for iPhones you connected",
        "Library/Developer/CoreSimulator": "Xcode's simulators", ".Trash": "the Trash", "Library/Logs": "logs", "Library/Mail": "mail", "Library/Messages": "messages and their pictures",
        ".ollama": "Ollama's models", ".lmstudio": "LM Studio's models", ".npm": "npm's cache", ".gradle": "Gradle's cache", ".cargo": "Rust's packages", ".docker": "Docker's files", "Library/Containers/com.docker.docker": "Docker's data", "Library/Android": "Android's developer files",
    ]
    static func called(_ rel: String) -> String {
        if let k = known[rel] { return k }
        let p = rel.split(separator: "/").map(String.init)
        if p.count >= 3, p[0] == "Library", ["Application Support", "Containers", "Group Containers"].contains(p[1]) { return "the data of " + SpacePlan.shown(p[2]) }
        guard let last = p.last else { return "your home folder" }
        return SpacePlan.shown(last) + (p.count > 1 ? " in " + SpacePlan.shown(p[p.count - 2]) : "")
    }
    static func size(_ n: Int64) -> String {
        func one(_ d: Double, _ u: String) -> String { let r = (d * 10).rounded() / 10; return (r >= 10 || r == r.rounded() ? String(Int(d.rounded())) : String(format: "%.1f", r)) + " " + u }
        let d = Double(max(0, n))
        return d >= 999.5e9 ? one(d / 1e12, "TB") : d >= 999.5e6 ? one(d / 1e9, "GB") : d >= 999.5e3 ? one(d / 1e6, "MB") : one(d / 1e3, "KB")
    }

    /// The folders that explain the most, the biggest first: not "Library", but what is in there.
    func folders(_ most: Int = 4) -> [(rel: String, size: Int64)] {
        var heap: [(Node, String)] = [(top, only ?? "")], out: [(rel: String, size: Int64)] = []
        while out.count < most, let i = heap.indices.max(by: { heap[$0].0.size < heap[$1].0.size }) {
            let (n, rel) = heap.remove(at: i)
            if n.size < 1_000_000 { break }
            let widest = n.kids.map(\.size).max() ?? 0
            if !n.kids.isEmpty, Self.known[rel] == nil, rel == (only ?? "") || Self.holders.contains(rel) || Double(widest) > 0.8 * Double(n.size) {
                heap += n.kids.map { ($0, rel.isEmpty ? $0.name : rel + "/" + $0.name) }
            } else if rel != (only ?? "") { out.append((rel, n.size)) }
        }
        return out
    }
    /// The user's own big files: not those that an app keeps in the Library or in a hidden folder.
    func mine(_ most: Int = 2) -> [(size: Int64, path: String)] {
        Array(files.lazy.filter { f in let rel = f.path.dropFirst(self.home.count + 1); return !rel.hasPrefix("Library/") && !rel.hasPrefix(".") && !rel.contains("/.") }.prefix(most))
    }

    func says(free: Int64? = nil, isPrivate: (String) -> Bool = { _ in false }) -> String {
        func hidden(_ rel: String) -> Bool { rel.split(separator: "/").contains { isPrivate(String($0)) || isPrivate(($0 as NSString).deletingPathExtension) } }
        let place = only ?? "your home folder"
        var s = ""
        let f = folders(6).filter { !hidden($0.rel) }.prefix(4), b = mine(6).filter { !hidden(String($0.path.dropFirst(home.count + 1))) }.prefix(2)
        if f.isEmpty { s = "I see \(Self.size(top.size)) in \(place)." }
        else { s = "I see \(Self.size(top.size)) in \(place). The most is in " + SpacePlan.list(f.map { "\(Self.called($0.rel)): \(Self.size($0.size))" }) + "." }
        if !b.isEmpty { s += " The biggest \(b.count == 1 ? "file is" : "files are") " + SpacePlan.list(b.map { "\(Self.called(String($0.path.dropFirst(home.count + 1)))) with \(Self.size($0.size))" }) + "." }
        if old >= 1_000_000 { s += " Old downloads, from more than three months ago, take \(Self.size(old))." }
        if let free { s += " \(Self.size(free)) of the disk are free." }
        if !done { s += " I stopped after a few seconds, so there may be more." }
        if !left.isEmpty {
            s += " I did not look into " + SpacePlan.list(left.sorted()) + "."
            if !full, left.contains(where: { !Self.cloud.values.contains($0) }) { s += " For that, switch on TerpPilot in System Settings, Privacy & Security, Full Disk Access." }
        }
        return s
    }
}

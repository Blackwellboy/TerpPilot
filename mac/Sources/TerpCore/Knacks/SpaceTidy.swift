import Foundation

/// One entry of a folder as it is itself: a link is a link, and not what it leads to.
struct SpaceFile {
    let id: UInt64, size: Int64, room: Int64, changed: Date, isFile: Bool, isFolder: Bool, isLink: Bool, isFar: Bool, device: Int64, names: Int
    init?(_ path: String) {
        var s = stat()
        guard lstat(path, &s) == 0 else { return nil }
        let kind = s.st_mode & S_IFMT
        id = UInt64(s.st_ino); size = Int64(s.st_size); room = Int64(s.st_blocks) * 512; device = Int64(s.st_dev); names = Int(s.st_nlink)
        isFile = kind == S_IFREG; isFolder = kind == S_IFDIR; isLink = kind == S_IFLNK
        #if canImport(Darwin)
        // A file that was made elsewhere keeps its date there. The day it came here is the later one.
        changed = Date(timeIntervalSince1970: TimeInterval(max(s.st_mtimespec.tv_sec, s.st_birthtimespec.tv_sec)))
        isFar = s.st_flags & 0x4000_0000 != 0           // only in the cloud: opening it would fetch it
        #else
        changed = Date(timeIntervalSince1970: TimeInterval(s.st_mtim.tv_sec)); isFar = false
        #endif
    }
}

/// From where to where, and which file it was.
struct SpaceMove: Codable, Equatable, Sendable { var from: String, to: String, id: UInt64 }
/// One sorting. `whole`: it came to its end. If not, some of the moves may never have happened.
struct SpaceLog: Codable, Sendable {
    var id = UUID(), at = Date()
    var folder: String, moves: [SpaceMove], made: [String], whole: Bool
    init(folder: String, moves: [SpaceMove], made: [String], whole: Bool) { self.folder = folder; self.moves = moves; self.made = made; self.whole = whole }
}

/// What putting Downloads in order would do. Only what lies right in it: the user's own folders stay as they are.
struct SpacePlan {
    var folder = "", moves: [SpaceMove] = [], coming = 0, more = 0
    static let most = 500           // more than anybody reads in one question

    static let kinds: [(name: String, folder: String, ends: Set<String>)] = [
        ("installers", "Installers", ["dmg", "pkg", "mpkg", "xip", "exe", "msi"]),
        ("archives", "Archives", ["zip", "rar", "7z", "tar", "gz", "tgz", "bz2", "tbz", "xz", "txz", "zst", "iso"]),
        ("pictures", "Pictures", ["jpg", "jpeg", "png", "gif", "webp", "heic", "heif", "tif", "tiff", "bmp", "svg", "avif", "ico", "dng", "cr2", "cr3", "nef", "arw", "raf", "psd"]),
        ("videos", "Videos", ["mp4", "mov", "m4v", "mkv", "avi", "webm", "wmv", "mpg", "mpeg", "3gp"]),
        ("music", "Music", ["mp3", "m4a", "wav", "aif", "aiff", "flac", "ogg", "opus", "aac", "mid", "midi", "m4b"]),
        ("documents", "Documents", ["pdf", "doc", "docx", "txt", "md", "rtf", "odt", "pages", "xls", "xlsx", "csv", "tsv", "ods", "numbers", "ppt", "pptx", "odp", "key", "epub", "html", "htm", "ics", "vcf", "eml"]),
    ]
    static let half: Set<String> = ["crdownload", "part", "partial", "download", "opdownload", "tmp", "aria2", "!ut"]

    static func make(_ folder: URL, older: Int? = nil, kind: String? = nil, now: Date = Date()) throws -> SpacePlan {
        let fm = FileManager.default, all: [String]
        do { all = try fm.contentsOfDirectory(atPath: folder.path) } catch { throw Trouble(fm.fileExists(atPath: folder.path) ? SpaceKnack.denied : "there is no Downloads folder") }
        guard !all.contains(".git") else { throw Trouble("Downloads is a project of its own, and its files have to stay where they are") }
        var plan = SpacePlan(folder: folder.path), taken: Set<String> = [], into: [String: String] = [:]
        let names = Set(all.map { $0.lowercased() })
        for name in all.sorted(by: { $0.localizedStandardCompare($1) == .orderedAscending }) where !name.hasPrefix(".") && !name.hasPrefix("~") && name != "Icon\r" {
            let path = folder.path + "/" + name
            let ext = (name as NSString).pathExtension.lowercased()
            // While one is on its way, the browser may already keep its name with an empty file.
            if half.contains(ext) { plan.coming += 1; continue }
            guard let f = SpaceFile(path), f.isFile else { continue }           // links, folders, and packages, which only look like files
            if now.timeIntervalSince(f.changed) < 120 || half.contains(where: { names.contains(name.lowercased() + "." + $0) }) { plan.coming += 1; continue }
            if let older, now.timeIntervalSince(f.changed) < Double(older) * 86400 { continue }
            let hit = kinds.first { $0.ends.contains(ext) }
            if let kind, hit?.name != kind { continue }
            if plan.moves.count == most { plan.more += 1; continue }
            let sort = hit?.folder ?? "Other", dir = into[sort] ?? place(sort, in: folder.path, all)
            into[sort] = dir
            plan.moves.append(SpaceMove(from: path, to: SpaceMover.free(dir + "/" + name, &taken), id: f.id))
        }
        return plan
    }
    /// The folder for a kind: one that is there, however it is written, or a new one. A link would lead the files out of Downloads.
    static func place(_ name: String, in folder: String, _ all: [String]) -> String {
        var n = 1, want = name
        while let there = all.first(where: { $0.lowercased() == want.lowercased() }) {
            if SpaceFile(folder + "/" + there)?.isFolder == true { return folder + "/" + there }
            n += 1; want = "\(name) \(n)"
        }
        return folder + "/" + want
    }

    /// A name from the disk, so that it cannot pass for a part of the question: no line breaks, and nothing that turns the writing around.
    static func shown(_ path: String) -> String {
        let bad: Set<Unicode.GeneralCategory> = [.control, .format, .lineSeparator, .paragraphSeparator]
        let n = String(String.UnicodeScalarView((path as NSString).lastPathComponent.unicodeScalars.map { bad.contains($0.properties.generalCategory) ? " " : $0 }))
        return n.replacingOccurrences(of: "“", with: "'").replacingOccurrences(of: "”", with: "'").flat.cut(90)
    }
    static func many(_ n: Int) -> String { n == 1 ? "one file" : "\(n) files" }
    static func list(_ a: [String]) -> String { a.count < 2 ? a.first ?? "" : a.dropLast().joined(separator: ", ") + " and " + a.last! }
    /// The folders these go to, each once, the fullest first.
    static func names(_ moves: [SpaceMove]) -> [String] { groups(moves).map(\.name) }
    static func groups(_ moves: [SpaceMove]) -> [(name: String, moves: [SpaceMove])] {
        Dictionary(grouping: moves) { (($0.to as NSString).deletingLastPathComponent as NSString).lastPathComponent }.map { (name: $0.key, moves: $0.value) }.sorted { ($1.moves.count, $0.name) < ($0.moves.count, $1.name) }
    }

    var leaves: String { coming == 0 ? "" : " \(coming) may still be downloading, so I leave \(coming == 1 ? "it" : "them")." }
    /// First how many go where, which is what is read aloud, then every single name.
    func question(older: Int?) -> String {
        let g = Self.groups(moves)
        var s = "Sort \(Self.many(moves.count))\(older.map { " older than \($0) \($0 == 1 ? "day" : "days")" } ?? "") in Downloads into folders: " + g.map { "\($0.name) \($0.moves.count)" }.joined(separator: ", ") + "." + leaves
        if more > 0 { s += " \(more) more are for another time." }
        for x in g {
            s += "\n\(x.name): " + x.moves.map { m in
                let a = Self.shown(m.from), b = Self.shown(m.to)
                return a == b ? "“\(a)”" : "“\(a)” as “\(b)”"
            }.joined(separator: ", ")
        }
        return s
    }
}

/// Moves files, and never puts one in the place of another.
enum SpaceMover {
    struct Result { var done: [SpaceMove] = [], failed: [String] = [], made: [String] = [], rest: [SpaceMove] = [], gone = 0, halted = false }

    /// This name, or the next one nobody has: report (2).pdf.
    static func free(_ path: String, _ taken: inout Set<String>) -> String {
        let p = path as NSString, ext = p.pathExtension, stem = p.deletingPathExtension
        var n = 1, out = path
        while taken.contains(out.lowercased()) || SpaceFile(out) != nil { n += 1; out = "\(stem) (\(n))" + (ext.isEmpty ? "" : "." + ext) }
        taken.insert(out.lowercased())
        return out
    }
    static func free(_ path: String) -> String { var none: Set<String> = []; return free(path, &none) }

    private static func carry(_ m: SpaceMove) -> SpaceMove? {
        guard let f = SpaceFile(m.from), f.isFile, f.id == m.id else { return nil }        // another file has this name by now
        let to = free(m.to)
        guard (try? FileManager.default.moveItem(atPath: m.from, toPath: to)) != nil, SpaceFile(to)?.id == m.id else { return nil }
        return SpaceMove(from: m.from, to: to, id: m.id)
    }

    static func forth(_ list: [SpaceMove], in folder: String, stopped: () -> Bool) -> Result {
        var r = Result()
        for m in list {
            if stopped() { r.halted = true; break }
            let dir = (m.to as NSString).deletingLastPathComponent
            if let d = SpaceFile(dir) { if !d.isFolder { r.failed.append(m.from); continue } }
            else if (try? FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: false)) != nil { r.made.append(dir) }
            if let done = carry(m) { r.done.append(done) } else { r.failed.append(m.from) }
        }
        return r
    }

    /// Back to where they were. `rest` is what is still to be done.
    static func home(_ log: SpaceLog, stopped: () -> Bool) -> Result {
        var r = Result()
        for (i, m) in log.moves.enumerated().reversed() {
            if stopped() { r.halted = true; r.rest += log.moves[0...i]; break }
            guard let f = SpaceFile(m.to), f.isFile, f.id == m.id else {
                // An editor that saves writes a new file under the same name. Where the sorting was cut short, it is one that never moved.
                if log.whole, let f = SpaceFile(m.to), f.isFile, let done = carry(SpaceMove(from: m.to, to: m.from, id: f.id)) { r.done.append(SpaceMove(from: done.to, to: m.to, id: f.id)) }
                else if log.whole || SpaceFile(m.from)?.id != m.id { r.gone += 1 }
                continue
            }
            if let done = carry(SpaceMove(from: m.to, to: m.from, id: m.id)) { r.done.append(SpaceMove(from: done.to, to: m.to, id: m.id)) } else { r.failed.append(m.to); r.rest.append(m) }
        }
        // Only a folder made for this, and only if nothing at all is in it: rmdir refuses everything else.
        if !r.halted { for d in log.made { rmdir(d) } }
        return r
    }
}

/// An installer that has done its work.
struct SpaceOld {
    let path: String, id: UInt64, size: Int64, why: String
    static let ends: Set<String> = ["dmg", "pkg", "mpkg", "xip"]

    /// In Downloads itself, and in the folder that sorting makes for them.
    static func find(_ downloads: URL, apps: [String], now: Date = Date()) throws -> [SpaceOld] {
        let fm = FileManager.default
        guard let top = try? fm.contentsOfDirectory(atPath: downloads.path) else { throw Trouble(fm.fileExists(atPath: downloads.path) ? SpaceKnack.denied : "there is no Downloads folder") }
        var every = top.map { downloads.path + "/" + $0 }
        for d in top where d.lowercased() == "installers" && SpaceFile(downloads.path + "/" + d)?.isFolder == true {
            every += ((try? fm.contentsOfDirectory(atPath: downloads.path + "/" + d)) ?? []).map { downloads.path + "/" + d + "/" + $0 }
        }
        let have = Dictionary(apps.map { (bare($0), $0) }, uniquingKeysWith: { a, _ in a }), here = Set(every.map { $0.lowercased() })
        return every.sorted().compactMap { p in
            guard ends.contains((p as NSString).pathExtension.lowercased()), !(p as NSString).lastPathComponent.hasPrefix("."), let f = SpaceFile(p), f.isFile, !SpacePlan.half.contains(where: { here.contains(p.lowercased() + "." + $0) }) else { return nil }
            let days = Int(now.timeIntervalSince(f.changed) / 86400), key = bare(((p as NSString).lastPathComponent as NSString).deletingPathExtension)
            // One from today may be the update that is not put in yet.
            if days >= 2, key.count > 2, let app = have[key] { return SpaceOld(path: p, id: f.id, size: f.size, why: "\(SpacePlan.shown(app)) is installed") }
            return days > 30 ? SpaceOld(path: p, id: f.id, size: f.size, why: "\(days) days old") : nil
        }
    }
    private static let noise = Rule(#"^(?:v?\d[\d.]*[a-z]?\d*|mac|macos|osx|os|x|darwin|arm|arm64|aarch64|x64|x86|64|amd64|intel|universal|apple|silicon|installer|install|setup|latest|stable|release|copy)$"#), tail = Rule("(?:installer|setup)$")
    /// "Slack-4.38.125-macOS.dmg" and "Slack.app" are both "slack".
    static func bare(_ name: String) -> String {
        let w = name.lowercased().split { " _-()[]+,".contains($0) }.map(String.init), left = w.filter { !noise.has($0) }
        return tail.replace((left.isEmpty ? w : left).joined().filter { $0.isLetter || $0.isNumber }, "")
    }
    static func question(_ a: [SpaceOld]) -> String {
        "Move \(a.count == 1 ? "one installer" : "\(a.count) installers") to the Trash, \(SpaceScan.size(a.reduce(0) { $0 + $1.size })): " + a.map { "“\(SpacePlan.shown($0.path))” (\($0.why))" }.joined(separator: ", ")
    }
}

/// Reads what macOS' own tools say about open files.
enum SpaceBusy {
    /// lsof -F i: a line "i12345" with the number of each open file. Names would come with some letters written in another way.
    static func open(_ said: String, _ paths: [String]) -> Set<String> {
        let ids = Set(said.split(separator: "\n").compactMap { $0.first == "i" ? UInt64($0.dropFirst()) : nil })
        return Set(paths.filter { p in SpaceFile(p).map { ids.contains($0.id) } ?? false })
    }
    /// hdiutil info -plist: the images that are mounted.
    static func mounted(_ plist: Data, _ paths: [String]) -> Set<String> {
        let all = (try? PropertyListSerialization.propertyList(from: plist, options: [], format: nil)) as? [String: Any]
        let ids = Set(((all?["images"] as? [[String: Any]]) ?? []).compactMap { ($0["image-path"] as? String).flatMap { SpaceFile($0)?.id } })
        return Set(paths.filter { p in SpaceFile(p).map { ids.contains($0.id) } ?? false })
    }
}

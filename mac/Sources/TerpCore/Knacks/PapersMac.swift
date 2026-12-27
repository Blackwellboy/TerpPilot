import AppKit
import PDFKit

/// The half of `PapersKnack` that needs a Mac: Spotlight, PDFKit and textutil. Everything here only reads.
enum PapersMac {
    private static let letters = 600_000, pages = 400

    static func shelf(_ m: Moment) -> PapersKnack.Shelf {
        let home: String = FileManager.default.homeDirectoryForCurrentUser.path
        return PapersKnack.Shelf(
            find: { q in
                let end = Date().addingTimeInterval(4)
                guard let d = try output("/usr/bin/mdfind", ["-0", "-onlyin", home, q], most: 4_000_000, until: end, m) else { throw Trouble("Spotlight does not answer. Try again in a moment") }
                return d.split(separator: 0).map { String(decoding: $0, as: UTF8.self) }.filter { PapersKnack.open($0, home: home, isPrivate: m.isPrivate) }
            },
            changed: { p in ((try? FileManager.default.attributesOfItem(atPath: p))?[.modificationDate] as? Date) ?? .distantPast },
            read: { p, end in try read(p, end, m) })
    }

    static func show(_ path: String) { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)]) }

    private static func read(_ path: String, _ end: Date, _ m: Moment) throws -> PapersKnack.Paper {
        func no(_ why: String) -> PapersKnack.Paper { PapersKnack.Paper(path: path, note: why) }
        let ext: String = (path as NSString).pathExtension.lowercased()
        if PapersKnack.dark.contains(ext) { return no("only its own app reads that kind of file") }
        var s = stat()
        guard lstat(path, &s) == 0, s.st_mode & S_IFMT == S_IFREG else { return no("it is no ordinary file") }
        if s.st_flags & 0x4000_0000 != 0 { return no("it is only in the cloud") }          // SF_DATALESS. To open it would load it down first
        if s.st_size > (ext == "pdf" ? 80_000_000 : 20_000_000) { return no("it is too big") }
        let fd: Int32 = Darwin.open(path, O_RDONLY | O_NONBLOCK)
        guard fd >= 0 else { return no(errno == EPERM || errno == EACCES ? "TerpPilot may not. Allow its folder in System Settings, Privacy and Security, Files and Folders" : "it cannot be opened") }
        close(fd)

        if ext == "pdf" {
            return try PapersKnack.aside(until: end, m.check) { over in pdf(path, over) } ?? no("that takes too long")
        }
        var data: Data?
        if PapersKnack.turned.contains(ext) {
            data = try output("/usr/bin/textutil", ["-convert", "txt", "-noload", "-encoding", "UTF-8", "-stdout", path], most: 3_000_000, until: end, m)
        } else {
            data = try PapersKnack.aside(until: end, m.check) { _ -> Data in plain(path) ?? Data() }
        }
        guard let d = data else { return no("it could not be read in time") }
        let text = words(d)
        guard !text.contains("\0"), !text.flat.isEmpty else { return no("there is no text in it") }
        return PapersKnack.Paper(path: path, pages: [(0, String(text.prefix(letters)))], cut: text.count > letters)
    }

    private static func plain(_ path: String) -> Data? {
        guard let h = FileHandle(forReadingAtPath: path) else { return nil }
        defer { try? h.close() }
        return try? h.read(upToCount: 3_000_000)
    }
    private static func words(_ d: Data) -> String {
        if d.starts(with: [0xFF, 0xFE]) || d.starts(with: [0xFE, 0xFF]) { return String(data: d, encoding: .utf16) ?? "" }
        return String(decoding: d, as: UTF8.self)
    }

    private static func pdf(_ path: String, _ over: () -> Bool) -> PapersKnack.Paper {
        var out = PapersKnack.Paper(path: path)
        guard let doc = PDFDocument(url: URL(fileURLWithPath: path)) else { out.note = "it is damaged"; return out }
        if doc.isLocked { out.note = "it is locked with a password"; return out }
        var size = 0
        let n: Int = doc.pageCount
        for i in 0..<n {
            if over() || i >= pages || size > letters { out.cut = true; break }
            autoreleasepool {
                let t: String = doc.page(at: i)?.string ?? ""
                size += t.count
                if !t.isEmpty { out.pages.append((i + 1, t)) }
            }
        }
        if size < 10 * max(1, min(n, pages)) && !out.cut { out.note = "it is a scan, only pictures of pages" }
        return out
    }

    /// What a program of the system prints, up to so much. Nothing if it failed or took too long.
    private static func output(_ exe: String, _ args: [String], most: Int, until end: Date, _ m: Moment) throws -> Data? {
        let p = Process(), out = Pipe()
        p.executableURL = URL(fileURLWithPath: exe)
        p.arguments = args
        p.standardOutput = out; p.standardError = FileHandle.nullDevice; p.standardInput = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return nil }
        defer { if p.isRunning { p.terminate() } }
        let h: FileHandle = out.fileHandleForReading
        return try PapersKnack.aside(until: end, m.check) { over in
            var d = Data()
            while !over(), d.count < most {
                let more: Data = h.availableData
                if more.isEmpty { break }
                d.append(more)
            }
            return d
        }
    }
}

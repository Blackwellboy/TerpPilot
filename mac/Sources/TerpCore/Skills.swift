import CryptoKit
import Darwin
import Foundation

/// Compact metadata for one local `SKILL.md` guide.
public struct SkillEntry: Equatable, Sendable {
    public let name: String
    public let description: String
    public let url: URL
    public let hash: String
    let nameTokens: Set<String>
    let tokens: Set<String>

    public init(name: String, description: String, url: URL, hash: String = "") {
        self.name = name
        self.description = description
        self.url = url
        self.hash = hash
        self.nameTokens = Set(Words.clean(name))
        self.tokens = Set(Words.clean(name + " " + description))
    }

    public var promptLine: String { "- \(name): \(description)" }
}

/// Full read result returned after verifying a local skill file and hash on disk.
public struct SkillDocument: Equatable, Sendable {
    public let name: String
    public let hash: String
    public let body: String

    public init(name: String, hash: String, body: String) {
        self.name = name
        self.hash = hash
        self.body = body
    }
}

/// A local lookup exposes data only. Disclosure and action consent belong to the caller.
public protocol SkillHost: AnyObject, Sendable {
    var count: Int { get }
    func relevant(for goal: String, limit: Int) -> [SkillEntry]
    func search(_ query: String, limit: Int) -> [SkillEntry]
    func verify(names: [String]) throws
    func read(name: String) throws -> SkillDocument
}

/// Construct off the main thread, using only the roots explicitly supplied by the app.
/// No guide text or approval survives in this immutable snapshot.
public final class SkillIndex: SkillHost {
    public static let maxFileBytes = 200_000
    public static let maxBodyBytes = 5_000
    private static let maxChildren = 256
    private let entries: [SkillEntry]

    public convenience init(directory: URL) {
        self.init(directories: [directory])
    }

    public init(directories: [URL]) {
        entries = Self.discover(directories)
    }

    public var count: Int { entries.count }

    private static func discover(_ roots: [URL]) -> [SkillEntry] {
        guard roots.count <= maxChildren else { return [] }
        var remaining = maxChildren
        var seen = Set<String>(), duplicates = Set<String>()
        var loaded: [SkillEntry] = []
        for root in roots {
            // A partial listing could silently choose one of two guides with the same name.
            guard !Task.isCancelled, let folders = children(of: root, remaining: &remaining) else { return [] }
            for folder in folders {
                guard !Task.isCancelled else { return [] }
                guard let data = bytes(in: root, folder: folder),
                      let text = String(data: data, encoding: .utf8) else { continue }
                let parsed = parseFrontmatter(text)
                let name = parsed.name ?? folder
                guard validName(name) else { continue }
                let key = lookupKey(name)
                guard seen.insert(key).inserted else { duplicates.insert(key); continue }
                let raw = parsed.description?.flat ?? ""
                let desc = raw.isEmpty || raw.utf8.count > 560 ? "Local skill guide." : raw.cut(140)
                let file = root.appendingPathComponent(folder, isDirectory: true).appendingPathComponent("SKILL.md", isDirectory: false)
                loaded.append(SkillEntry(name: name, description: desc, url: file, hash: sha256Hex(data)))
            }
        }
        return Task.isCancelled ? [] : loaded.filter { !duplicates.contains(lookupKey($0.name)) }
    }

    private static func lookupKey(_ name: String) -> String {
        name.folding(options: .caseInsensitive, locale: Locale(identifier: "en_US_POSIX"))
    }

    // Validate the same spelling at discovery and approval. Filesystems may
    // decompose an accented letter; preserve the original spelling for display.
    private static let visibleName = Rule(#"\A[\p{L}\p{N}]+(?:(?:[ .]|[-_]+)[\p{L}\p{N}]+)*\z"#)
    private static func validName(_ name: String) -> Bool {
        name.utf8.count <= 80 && !name.unicodeScalars.contains { $0.properties.isDefaultIgnorableCodePoint }
            && visibleName.has(name.precomposedStringWithCanonicalMapping)
    }

    static func validNames(_ names: [String]) -> Bool {
        (1...3).contains(names.count) && names.allSatisfy(validName) && Set(names.map(lookupKey)).count == names.count
    }

    public func relevant(for goal: String, limit: Int = 6) -> [SkillEntry] {
        guard limit > 0, !Task.isCancelled else { return [] }
        let hits = match(goal, limit: limit)
        if !hits.isEmpty { return hits }
        let tokens = Set(Words.clean(goal))
        if !Task.isCancelled && !tokens.isDisjoint(with: ["skill", "skills", "fähigkeit", "fähigkeiten", "fahigkeit", "fahigkeiten"]) {
            return Array(entries.prefix(limit))
        }
        return []
    }

    public func search(_ query: String, limit: Int = 8) -> [SkillEntry] {
        match(query, limit: limit)
    }

    private func entry(named name: String) -> SkillEntry? {
        let key = Self.lookupKey(name.trimmingCharacters(in: .whitespacesAndNewlines))
        return entries.first { Self.lookupKey($0.name) == key }
    }

    private func verified(_ name: String) throws -> (entry: SkillEntry, bytes: Data) {
        try Task.checkCancellation()
        guard let entry = entry(named: name) else {
            throw Trouble("I couldn't find a unique local guide with that name.")
        }
        let folder = entry.url.deletingLastPathComponent()
        let data = Self.bytes(in: folder.deletingLastPathComponent(), folder: folder.lastPathComponent)
        try Task.checkCancellation()
        guard let data, Self.sha256Hex(data) == entry.hash else {
            throw Trouble("The local guide changed or is unavailable. Refresh the guides and ask again.")
        }
        return (entry, data)
    }

    /// All approved names must still match their original snapshots. A name
    /// disclosure neither parses nor requires shareable instructions.
    public func verify(names: [String]) throws {
        try Task.checkCancellation()
        guard Self.validNames(names) else { throw Trouble("Invalid local skill names.") }
        for name in names {
            let current = try verified(name).entry
            guard current.name.utf8.elementsEqual(name.utf8) else { throw Trouble("The local guide name changed.") }
        }
        try Task.checkCancellation()
    }

    public func read(name: String) throws -> SkillDocument {
        let (entry, data) = try verified(name)
        guard let text = String(data: data, encoding: .utf8) else { throw Trouble("The local guide is unavailable.") }
        let body = Self.parseFrontmatter(text).body
        guard !body.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw Trouble("The local guide has no usable instructions.")
        }
        guard body.utf8.count <= Self.maxBodyBytes else {
            throw Trouble("The local guide exceeds 5,000 UTF-8 bytes of instructions. Shorten it before sharing.")
        }
        try Task.checkCancellation()
        return SkillDocument(name: entry.name, hash: entry.hash, body: body)
    }

    // Open each component relative to an already opened directory. Checking a path
    // and then reopening it by name would lose the no-link guarantee during a rename.
    private static let directoryFlags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC

    private static func openRoot(_ root: URL) -> Int32? {
        let parts = root.pathComponents
        guard root.isFileURL, root.host?.isEmpty != false, parts.first == "/", parts.count > 1,
              !root.lastPathComponent.hasPrefix("."), !parts.contains(".."), !root.path.contains("\0") else { return nil }
        var fd = Darwin.open("/", directoryFlags)
        guard fd >= 0 else { return nil }
        for part in parts.dropFirst() {
            let next = Darwin.openat(fd, part, directoryFlags)
            Darwin.close(fd)
            guard next >= 0 else { return nil }
            fd = next
        }
        guard visible(fd, kind: mode_t(S_IFDIR)) != nil else { Darwin.close(fd); return nil }
        return fd
    }

    private static func children(of root: URL, remaining: inout Int) -> [String]? {
        guard let fd = openRoot(root) else { return [] }
        guard let stream = fdopendir(fd) else { Darwin.close(fd); return nil }
        defer { closedir(stream) }
        var names: [String] = []
        while !Task.isCancelled {
            errno = 0
            guard let child = readdir(stream) else { return errno == 0 ? names.sorted() : nil }
            let name = withUnsafePointer(to: &child.pointee.d_name) {
                String(validatingUTF8: UnsafeRawPointer($0).assumingMemoryBound(to: CChar.self))
            }
            guard let name, name != ".", name != ".." else { continue }
            guard remaining > 0 else { return nil }
            remaining -= 1
            if !name.hasPrefix(".") { names.append(name) }
        }
        return nil
    }

    private static func visible(_ fd: Int32, kind: mode_t) -> stat? {
        var info = stat()
        guard fstat(fd, &info) == 0, info.st_mode & mode_t(S_IFMT) == kind, info.st_flags & UInt32(UF_HIDDEN) == 0 else { return nil }
        return info
    }

    private static func bytes(in root: URL, folder: String) -> Data? {
        guard !folder.isEmpty, !folder.hasPrefix("."), !folder.contains("/"), !folder.contains("\0"),
              let parent = openRoot(root) else { return nil }
        defer { Darwin.close(parent) }
        let dir = Darwin.openat(parent, folder, directoryFlags)
        guard dir >= 0 else { return nil }
        defer { Darwin.close(dir) }
        guard visible(dir, kind: mode_t(S_IFDIR)) != nil else { return nil }
        let fd = Darwin.openat(dir, "SKILL.md", O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK)
        guard fd >= 0 else { return nil }
        defer { Darwin.close(fd) }
        guard let info = visible(fd, kind: mode_t(S_IFREG)), info.st_nlink == 1,
              info.st_size > 0, info.st_size <= maxFileBytes, !Task.isCancelled else { return nil }
        var data = Data(count: Int(info.st_size) + 1)
        let count = data.withUnsafeMutableBytes { (buffer: UnsafeMutableRawBufferPointer) in
            Darwin.read(fd, buffer.baseAddress!, buffer.count)
        }
        guard count == info.st_size, !Task.isCancelled else { return nil }
        data.removeLast()
        return data
    }

    static func sha256Hex(_ data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    static func parseFrontmatter(_ raw: String) -> (name: String?, description: String?, body: String) {
        let normalized = raw.replacingOccurrences(of: "\r\n", with: "\n")
        let lines = normalized.components(separatedBy: "\n")
        guard lines.first?.trimmingCharacters(in: .whitespaces) == "---" else {
            return (nil, nil, normalized)
        }
        var endIndex: Int?
        for i in 1..<lines.count where lines[i].trimmingCharacters(in: .whitespaces) == "---" {
            endIndex = i
            break
        }
        guard let endIndex else { return (nil, nil, normalized) }

        var name: String?
        var description: String?
        var i = 1
        while i < endIndex {
            let line = lines[i]
            if line.first == " " || line.first == "\t" || !line.contains(":") {
                i += 1
                continue
            }
            let parts = line.split(separator: ":", maxSplits: 1, omittingEmptySubsequences: false)
            let key = parts[0].trimmingCharacters(in: .whitespaces).lowercased()
            let valPart = parts[1].trimmingCharacters(in: .whitespaces)
            if [">", ">-", "|", "|-"].contains(valPart) {
                let fold = valPart.hasPrefix(">")
                var block: [String] = []
                i += 1
                while i < endIndex {
                    let next = lines[i]
                    if next.isEmpty {
                        block.append("")
                        i += 1
                    } else if next.first == " " || next.first == "\t" {
                        block.append(next.trimmingCharacters(in: .whitespaces))
                        i += 1
                    } else {
                        break
                    }
                }
                let joined = fold
                    ? block.filter { !$0.isEmpty }.joined(separator: " ")
                    : block.joined(separator: "\n")
                if key == "name" { name = joined }
                else if key == "description" { description = joined }
                continue
            }
            let stripped = stripQuotes(valPart)
            if key == "name" { name = stripped }
            else if key == "description" { description = stripped }
            i += 1
        }
        let body = lines[(endIndex + 1)...].joined(separator: "\n")
        return (name, description, body)
    }

    private static func stripQuotes(_ s: String) -> String {
        guard s.count >= 2 else { return s }
        if (s.hasPrefix("\"") && s.hasSuffix("\"")) || (s.hasPrefix("'") && s.hasSuffix("'")) {
            return String(s.dropFirst().dropLast())
        }
        return s
    }

    private static let stopwords: Set<String> = [
        "was", "ist", "sind", "war", "die", "der", "das", "den", "dem", "ein", "eine", "einen", "einem",
        "und", "oder", "aber", "mein", "meine", "meinem", "meinen", "mir", "mich", "dir", "dich",
        "wie", "wer", "wo", "wann", "warum", "bitte", "kannst", "konntest", "magst", "wurdest",
        "soll", "muss", "gibt", "steht", "uber", "nach", "von", "mit", "auf", "fur", "aus", "bei",
        "zum", "zur", "hab", "habe", "the", "and", "for", "with", "what", "how", "from", "that",
        "this", "can", "you", "are", "about", "please", "tell", "show", "check", "find", "my",
        "have", "has", "use", "skill", "skills",
    ]

    private static let synonyms: [String: [String]] = [
        "kalender": ["calendar"],
        "termin": ["calendar"],
        "termine": ["calendar"],
        "mail": ["mail", "gmail"],
        "mails": ["mail", "gmail"],
        "email": ["mail", "gmail"],
        "emails": ["mail", "gmail"],
        "nachricht": ["message", "imessage"],
        "nachrichten": ["message", "imessage"],
        "aufgabe": ["task"],
        "aufgaben": ["task"],
        "notiz": ["note"],
        "notizen": ["note"],
        "wetter": ["weather"],
        "sicherheit": ["security"],
        "zusammenfassung": ["briefing"],
        "dokument": ["pdf", "parse"],
        "dokumente": ["pdf", "parse"],
    ]

    private func match(_ query: String, limit: Int) -> [SkillEntry] {
        guard limit > 0, !Task.isCancelled else { return [] }
        let exact = entry(named: query)
        let words = Words.clean(query)
        let baseTokens = words.filter { $0.count >= 3 && !Self.stopwords.contains($0) }
        guard !Task.isCancelled else { return [] }
        guard !baseTokens.isEmpty else { return exact.map { [$0] } ?? [] }
        var expanded = Set(baseTokens)
        for tok in baseTokens {
            if let extra = Self.synonyms[tok] { expanded.formUnion(extra) }
        }
        let joinedQuery = words.joined(separator: " ")

        var scored: [(entry: SkillEntry, score: Int)] = []
        for entry in entries {
            if Task.isCancelled { return [] }
            var score = 0
            let cleanName = Words.clean(entry.name).joined(separator: " ")
            if entry.name == exact?.name
                || (!cleanName.isEmpty && (cleanName == joinedQuery || expanded.contains(cleanName))) {
                score += 6
            }
            let descOnly = entry.tokens.subtracting(entry.nameTokens)
            for tok in expanded {
                if entry.nameTokens.contains(tok) {
                    score += 4
                } else if descOnly.contains(tok) {
                    score += 2
                } else if tok.count >= 4, entry.tokens.contains(where: { $0.count >= 4 && ($0.hasPrefix(tok) || tok.hasPrefix($0)) }) {
                    score += 1
                }
            }
            if score >= 2 { scored.append((entry, score)) }
        }
        return Array(scored.sorted { ($0.score, $1.entry.name) > ($1.score, $0.entry.name) }.prefix(limit).map(\.entry))
    }
}

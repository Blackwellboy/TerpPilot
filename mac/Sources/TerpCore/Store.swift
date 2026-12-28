import Foundation
#if canImport(Darwin)
import Darwin
#endif

/// What is kept between starts. Plain JSON files in the user's own Library, readable by the user only.
public struct Store: Sendable {
    public let folder: URL
    // Only settings and memory are edited this way. A failed read is never
    // permission to replace the file with a set of defaults.
    private enum Revision: Equatable { case missing, bytes(Data), unavailable }
    private final class Observed: @unchecked Sendable {
        let lock = NSLock()
        var files: [String: Revision] = [:]
    }
    private let observed = Observed()
    private init(existing: URL) { folder = existing }
    /// A separate editor of the same files must not advance this one's revision.
    public func editor() -> Store { Store(existing: folder) }

    private func revision(_ file: URL) -> Revision {
        for _ in 0..<2 {
            do { return .bytes(try Data(contentsOf: file)) }
            catch let e as CocoaError where e.code == .fileReadNoSuchFile {
                // A broken symbolic link is an existing entry too.
                return (try? FileManager.default.destinationOfSymbolicLink(atPath: file.path)) == nil ? .missing : .unavailable
            } catch { continue }
        }
        return .unavailable
    }

    // Atomic replacement changes the file's inode. Coordinate the check
    // and replacement on the stable containing directory instead.
    private func replace(_ file: URL, expecting expected: Revision, _ work: () throws -> Void) -> Bool {
        guard expected != .unavailable else { return false }
        let fd = open(folder.path, O_RDONLY | O_DIRECTORY | O_CLOEXEC)
        guard fd >= 0 else { return false }
        defer { _ = close(fd) }
        guard flock(fd, LOCK_EX | LOCK_NB) == 0, revision(file) == expected else { return false }
        do { try work(); return true } catch { return false }
    }
    public init(folder: URL? = nil) {
        self.folder = folder ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("TerpPilot", isDirectory: true)
        try? FileManager.default.createDirectory(at: self.folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        try? FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: self.folder.path)         // also if it was there before
    }
    private static var writer: JSONEncoder { let j = JSONEncoder(); j.dateEncodingStrategy = .iso8601; j.outputFormatting = [.prettyPrinted, .sortedKeys]; return j }
    public func load<T: Codable>(_ name: String, _ or: T) -> T {
        let file = folder.appendingPathComponent(name + ".json")
        let guarded = name == "memory" || name == "settings"
        if guarded { observed.lock.lock() }
        defer { if guarded { observed.lock.unlock() } }
        let read = guarded ? revision(file) : (try? Data(contentsOf: file)).map(Revision.bytes) ?? .unavailable
        if guarded { observed.files[name] = read }
        guard case .bytes(var d) = read else { return or }
        let j = JSONDecoder(); j.dateDecodingStrategy = .iso8601
        // A newer version may know settings the file does not have yet. Those get their default; the rest is kept.
        if let kept = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let base = try? Self.writer.encode(or), let all = try? JSONSerialization.jsonObject(with: base) as? [String: Any],
           let both = try? JSONSerialization.data(withJSONObject: all.merging(kept) { $1 }) { d = both }
        if let v = try? j.decode(T.self, from: d) { return v }
        // Not readable. It is put aside, not written over: it may hold years of notes.
        let first = folder.appendingPathComponent("\(name).unreadable.json")
        let aside = FileManager.default.fileExists(atPath: first.path) ? folder.appendingPathComponent("\(name).unreadable-\(UUID().uuidString).json") : first
        let move = { try FileManager.default.moveItem(at: file, to: aside) }
        if guarded {
            observed.files[name] = replace(file, expecting: read, move) ? .missing : .unavailable
        } else { try? move() }
        return or
    }
    /// False if it could not be written, such as on a full disk.
    @discardableResult public func save<T: Encodable>(_ name: String, _ value: T) -> Bool {
        let file = folder.appendingPathComponent(name + ".json")
        guard let d = try? Self.writer.encode(value) else { return false }
        if name == "memory" || name == "settings" {
            return observed.lock.withLock {
                guard replace(file, expecting: observed.files[name] ?? .missing, {
                    try d.write(to: file, options: .atomic)
                    try? FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: file.path)
                }) else { return false }
                observed.files[name] = .bytes(d)
                return true
            }
        }
        guard (try? d.write(to: file, options: .atomic)) != nil else { return false }
        try? FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: file.path)
        return true
    }
}

public struct Record: Codable, Identifiable, Sendable, Equatable {
    /// Older records and launches of background helpers have no measurements.
    /// Only these three integers are stored, never a prompt or a clock reading.
    public struct Timing: Codable, Equatable, Sendable {
        public let elapsedMS: Int, modelCalls: Int, plannerCalls: Int
        public init(_ outcome: Pilot.Outcome, since start: ContinuousClock.Instant, until end: ContinuousClock.Instant = .now) {
            let elapsed = start.duration(to: end).components
            elapsedMS = max(0, Int(elapsed.seconds * 1000 + elapsed.attoseconds / 1_000_000_000_000_000))
            modelCalls = outcome.modelCalls
            plannerCalls = outcome.plannerCalls
        }
    }
    public var timing: Timing?
    public var id = UUID(), at: Date, goal: String, say: String, status: Pilot.Status, steps: [String], ms: Int, usedModel: Bool, app: String
    /// Missing in older history. An empty list means we know this request started no helper.
    public private(set) var startedHelpers: [UUID]?
    public init(at: Date = Date(), goal: String, say: String, status: Pilot.Status, steps: [String], ms: Int, usedModel: Bool, app: String, timing: Timing? = nil, startedHelper: UUID? = nil) {
        startedHelpers = startedHelper.map { [$0] } ?? []
        self.timing = timing
        self.at = at; self.goal = goal; self.say = say; self.status = status; self.steps = steps; self.ms = ms; self.usedModel = usedModel; self.app = app
    }
}
public struct Alarm: Codable, Identifiable, Sendable, Equatable {
    public var id = UUID(), at: Date, what: String
    public init(at: Date, what: String) { self.at = at; self.what = what }
}
public struct Routine: Codable, Identifiable, Sendable, Equatable {
    public var id = UUID(), name: String, goals: [String]
    public init(name: String, goals: [String]) { self.name = name; self.goals = goals }
}

import CryptoKit
import Darwin
import Foundation

/// A browser Create can outlive the process that pressed it. Keep a local
/// warning until the same request verifies its receipt or the user checks it.
/// No approval, site name, form data, window identifier or task text is stored.
public struct CreationJournal: Sendable {
    private let folder: URL
    private var file: URL { folder.appendingPathComponent("pending-creates.json") }
    private static let unavailable = Unsure("I couldn't check earlier Create requests, so I didn't submit the form")

    public init(store: Store) { folder = store.folder }

    enum Resource: String, Codable { case compute, database, cluster, deployment }

    struct Entry: Codable, Equatable {
        let site: String
        let resource: Resource?
        let id: UUID
    }

    struct Hold {
        let entry: Entry
        fileprivate let gate: FileHandle
        func close() { try? gate.close() }
    }

    private struct State: Codable {
        let version: Int
        let key: Data
        var pending: [Entry]

        func matches(_ site: String, _ resource: Resource?) -> [Entry] {
            pending.filter { $0.site == site && (resource == nil || $0.resource == nil || $0.resource == resource) }
        }

        func tag(_ origin: String) -> String {
            Data(HMAC<SHA256>.authenticationCode(for: Data(origin.utf8), using: SymmetricKey(data: key))).base64EncodedString()
        }
    }

    // Keep the lock on a separate inode. Atomic replacement of the data
    // file must not let a second process enter during a submission.
    private func lock() throws -> FileHandle {
        let path = folder.appendingPathComponent("pending-creates.lock").path
        let fd = Darwin.open(path, O_CREAT | O_RDWR | O_EXLOCK | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW, mode_t(0o600))
        guard fd >= 0 else { throw Self.unavailable }
        return FileHandle(fileDescriptor: fd, closeOnDealloc: true)
    }

    private func read() throws -> State {
        do {
            let state = try JSONDecoder().decode(State.self, from: Data(contentsOf: file))
            guard state.version == 1, state.key.count == 32,
                  state.pending.allSatisfy({ Data(base64Encoded: $0.site)?.count == 32 }),
                  Set(state.pending.map(\.id)).count == state.pending.count else { throw Self.unavailable }
            return state
        } catch CocoaError.fileReadNoSuchFile {
            let key = SymmetricKey(size: .bits256).withUnsafeBytes { Data($0) }
            return State(version: 1, key: key, pending: [])
        } catch { throw Self.unavailable }
    }

    private func write(_ state: State) throws {
        do {
            try JSONEncoder().encode(state).write(to: file, options: .atomic)
        } catch { throw Self.unavailable }
    }

    func pending(on origin: String, resource: Resource? = nil) throws -> Entry? {
        let gate = try lock()
        defer { try? gate.close() }
        let state = try read(), site = state.tag(origin)
        let matches = state.matches(site, resource)
        guard matches.count < 2 else { throw Unsure("Several earlier creations are unconfirmed. Open a form for one specific resource") }
        return matches.first
    }

    /// Reserve after approval, before dispatch. Keep the hold until the press
    /// returns or throws. Closing the hold never removes the warning.
    func reserve(on origin: String, resource: Resource? = nil) throws -> Hold {
        let gate = try lock()
        do {
            var state = try read()
            let site = state.tag(origin)
            guard state.matches(site, resource).isEmpty else { throw Unsure(WebCreation.uncertain) }
            let entry = Entry(site: site, resource: resource, id: UUID())
            state.pending.append(entry)
            try write(state)
            return Hold(entry: entry, gate: gate)
        } catch {
            try? gate.close()
            throw error
        }
    }

    func resolve(_ entry: Entry) throws -> Bool {
        let gate = try lock()
        defer { try? gate.close() }
        var state = try read()
        guard let index = state.pending.firstIndex(of: entry) else { return false }
        state.pending.remove(at: index)
        try write(state)
        return true
    }
}

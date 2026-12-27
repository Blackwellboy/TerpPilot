import Foundation

/// One setup confirmation. Originals live only on this stack. A missing
/// item is nil, never a failed read or an existing zero-length password.
public struct SetupKeys {
    public enum Failure: Error, Equatable { case unavailable, changed, refused, incomplete }

    private let read: (String) throws -> Data?
    private let replace: (String, Data?, Data?) -> Bool

    public init(read: @escaping (String) throws -> Data?,
                replace: @escaping (String, Data?, Data?) -> Bool) {
        self.read = read
        self.replace = replace
    }

    private struct Edit {
        let slot: String
        let before, after: Data?
    }

    public func commit(_ changes: [(String, String)]) throws {
        var seen = Set<String>()
        let edits = try changes.map { slot, value in
            guard seen.insert(slot).inserted else { throw Failure.changed }
            return Edit(slot: slot, before: try read(slot), after: value.isEmpty ? nil : Data(value.utf8))
        }
        var written: [Edit] = []
        do {
            for edit in edits where edit.before != edit.after {
                guard try read(edit.slot) == edit.before else { throw Failure.changed }
                guard replace(edit.slot, edit.before, edit.after) else { throw Failure.refused }
                written.append(edit)
            }
            for edit in edits {
                guard try read(edit.slot) == edit.after else { throw Failure.changed }
            }
        } catch {
            var restored = true
            for edit in written.reversed() {
                do {
                    let current = try read(edit.slot)
                    if current == edit.before { continue }
                    // Never undo an intervening change by another writer.
                    guard current == edit.after, replace(edit.slot, current, edit.before),
                          try read(edit.slot) == edit.before else { restored = false; continue }
                } catch { restored = false }
            }
            if !restored { throw Failure.incomplete }
            throw error
        }
    }
}

import Carbon.HIToolbox

/// Preferences store the index. Append new choices without moving old ones.
public enum TalkShortcut {
    public static let choices: [(name: String, code: Int, mods: Int)] = [
        ("⌃⌥L", kVK_ANSI_L, controlKey | optionKey),
        ("⌥Space", kVK_Space, optionKey),
        ("⌃⌥Space", kVK_Space, controlKey | optionKey),
        ("⇧⌘J", kVK_ANSI_J, shiftKey | cmdKey),
        ("F6", kVK_F6, 0),
        ("⇧⌘Space", kVK_Space, shiftKey | cmdKey),
        ("⌃⌥J", kVK_ANSI_J, controlKey | optionKey)
    ]
}

/// A failed change must never give away the key that still works.
/// The app supplies Carbon handles. Tests can exercise the same transitions without claiming global keys.
public final class HotKeyBinding<Handle> {
    private var current: (index: Int, handle: Handle)?
    private let release: (Handle) -> Bool
    public var active: Int? { current?.index }

    public init(release: @escaping (Handle) -> Bool) { self.release = release }
    deinit { if let current { _ = release(current.handle) } }

    @discardableResult public func select(_ index: Int, refresh: Bool = false, register: () -> Handle?) -> Bool {
        if let held = current, held.index == index {
            guard refresh else { return true }
            // We own this exact combination. Release it before reclaiming
            // it, and never report it active if the reclaim fails.
            guard release(held.handle) else { return false }
            current = nil
        }
        guard let next = register() else { return false }
        if let current, !release(current.handle) {
            _ = release(next)
            return false
        }
        current = (index, next)
        return true
    }
}

/// A sleep, a locked screen and an inactive login session can overlap.
/// Recover the shortcut once, when all three interruptions have ended.
/// Dropping a press never synthesizes a release or submits an answer.
public struct TalkKeyState {
    public enum Interruption: Hashable, Sendable { case sleep, lock, session }
    private var away: Set<Interruption> = []
    private var began: Double?
    public var available: Bool { away.isEmpty }
    public var down: Bool { began != nil }

    public init() {}

    public mutating func suspend(_ reason: Interruption) {
        away.insert(reason)
        discard()
    }

    public mutating func resume(_ reason: Interruption) -> Bool {
        away.remove(reason) != nil && available
    }

    public mutating func discard() { began = nil }

    /// Carbon timestamps are in seconds. A busy main thread must not
    /// turn a quick tap into a push-to-talk recording.
    public mutating func press(at time: Double) -> Bool {
        guard available, !down, time.isFinite else { return false }
        began = time
        return true
    }

    public mutating func release(at time: Double) -> Double? {
        guard let began, time.isFinite, time >= began else { return nil }
        discard()
        return time - began
    }
}

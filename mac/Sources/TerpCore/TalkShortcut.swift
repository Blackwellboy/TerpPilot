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

    /// Hold-to-dictate keys. Append new choices without moving old ones.
    public static let pens: [(name: String, code: Int, mods: Int)] = [
        ("⌃⌥D", kVK_ANSI_D, controlKey | optionKey),
        ("⌃⌥E", kVK_ANSI_E, controlKey | optionKey),
        ("⌃⌥W", kVK_ANSI_W, controlKey | optionKey),
        ("⌃⌥T", kVK_ANSI_T, controlKey | optionKey),
        ("F7", kVK_F7, 0)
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

    /// Only Automatic (nil) may try another shortcut. Report the actual
    /// registration, including a previous key kept after a failed switch.
    public func selectPen(_ preferred: Int?, take: (Int) -> Bool) -> (index: Int, name: String)? {
        for i in TalkShortcut.pens.indices where preferred == nil || preferred == i {
            if take(i) || active == i { break }
        }
        guard let i = active, TalkShortcut.pens.indices.contains(i) else { return nil }
        return (i, TalkShortcut.pens[i].name)
    }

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

/// Carbon may repeat a down after Stop has discarded the logical press.
/// Only a release rearms the same shortcut. If one is lost, the next
/// press/release pair rearms it without starting another recording.
public struct ShortcutEdges {
    private var down = false
    private var last = -Double.infinity

    public init() {}

    public mutating func accept(press: Bool, at time: Double) -> Bool {
        guard time.isFinite, time >= last else { return false }
        // Even a repeat rules out a delayed release from before it.
        last = time
        guard press != down else { return false }
        down = press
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

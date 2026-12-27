import AppKit
import ApplicationServices

/// A window that tells accessibility nothing about itself, as games and drawing programs often do. It can be looked at, and worked with the real mouse and keys.
final class Bare: Screen, @unchecked Sendable {
    let app: String, bundle: String, isBrowser = false, rows: [Row] = [], url = "", key: Int
    @Locked private var heading = ""
    var title: String { isClosed ? Closed.title : heading }
    private let closed: Closed
    var cover: Shut? { closed.isEmpty && !AXScreen.browsers.contains(bundle) ? nil : closed.cover(app: app, bundle: bundle, title: heading, browser: AXScreen.browsers.contains(bundle)) }
    @Locked private(set) var frame = CGRect.zero
    private let pid: pid_t, of: NSRunningApplication
    var stopped: () -> Bool = { false }

    init(_ a: NSRunningApplication, _ closed: Closed) {
        self.closed = closed; app = a.localizedName ?? "the app"; bundle = a.bundleIdentifier ?? ""; pid = a.processIdentifier; of = a
        let w = Front.largest(pid)
        key = w.map { -$0.number } ?? 0; frame = w?.at ?? .zero; heading = w?.title ?? ""
    }
    private var no: Trouble { Trouble(Trust.why(app, bundle) ?? "\(app) shows no window I can read") }
    private func check() throws { if stopped() { throw Halt() }; if AXScreen.vaults.contains(bundle) { throw Trouble("I stay out of password managers") }; if isClosed { throw Closed.no } }
    /// Always this one window, wherever it is now.
    private func now() -> Front.Shown? { Front.list().first { $0.number == -key && $0.pid == pid } }
    var place: CGRect? { now()?.at }
    func twin() -> Screen { let b = Bare(of, key, heading, frame, closed); b.stopped = stopped; return b }
    private init(_ a: NSRunningApplication, _ k: Int, _ t: String, _ f: CGRect, _ c: Closed) { closed = c; app = a.localizedName ?? "the app"; bundle = a.bundleIdentifier ?? ""; pid = a.processIdentifier; of = a; key = k; heading = t; frame = f }
    func read() throws {
        try check()
        guard Trust.covers(bundle), let w = now() else { throw no }
        frame = w.at; heading = w.title
        if isClosed { throw Closed.no }
    }
    func touch(_ t: Touch) throws { guard Trust.covers(bundle) else { throw no }; try Front.touch(t, pid, app, closed, check) }
    func called(_ at: CGPoint) -> String? { Front.name(at) }
    func key(_ combo: String) throws {
        guard Chord(combo) != nil, let all = Fingers.keys(combo) else { throw Trouble("there is no key called \(combo.json)") }
        try touch(.hold(all, seconds: 0.06))
    }
    func type(_ text: String) throws {
        guard Trust.covers(bundle) else { throw no }
        // All of it, or nothing. A new line could send what stands there, so that is a key of its own, and is judged as one.
        let keys = try text.map { c -> [String] in
            let k = c == " " ? "space" : c.lowercased()
            guard c != "\n", c != "\r", Keys.code(k) != nil else { throw Trouble(c.isNewline ? "one line at a time here, and return with key" : "I can't type \(String(c).json) in this app") }
            return c.isUppercase ? ["shift", k] : [k]
        }
        for k in keys { try touch(.hold(k, seconds: 0.05)) }
    }
    func press(_ row: Row) throws { throw no }
    func set(_ row: Row, _ value: String, add: Bool) throws { throw no }
    func scroll(_ way: String) throws { try touch(.wheel(CGPoint(x: frame.midX, y: frame.midY), way.hasSuffix("up") || way == "top" ? 400 : -400)) }
    func menu(_ path: [String]) throws { throw no }
    func menuCommands() -> [[String]] { [] }
    func focused() -> Row? { nil }
    func window(_ act: String) throws { throw no }
}

/// A whole display, for what belongs to no window: the Dock, the menu bar, things dragged from one app to another.
final class Display: Screen, @unchecked Sendable {
    let app = "macOS", bundle = "", title: String, url = "", key: Int, rows: [Row] = [], isBrowser = false, frame: CGRect
    var stopped: () -> Bool = { false }
    private let closed: Closed
    init(_ n: Int, _ at: CGRect, _ c: Closed) { closed = c; title = n == 1 ? "The whole screen" : "Screen \(n)"; key = -1_000_000 - n; frame = at }
    var place: CGRect? { frame }
    let display = true
    private func check() throws { if stopped() { throw Halt() } }
    func read() throws { try check() }
    func touch(_ t: Touch) throws { try Front.touch(t, nil, app, closed, check) }
    func called(_ at: CGPoint) -> String? { closed.lies(at: at) ? nil : Front.name(at) }
    private var no: Trouble { Trouble("this is the whole screen. Use point, drag and hold here, or look to get back to the window in front") }
    func press(_ row: Row) throws { throw no }
    func set(_ row: Row, _ value: String, add: Bool) throws { throw no }
    func type(_ text: String) throws { throw no }
    func key(_ combo: String) throws { throw no }
    func scroll(_ way: String) throws { throw no }
    func menu(_ path: [String]) throws { throw no }
    func menuCommands() -> [[String]] { [] }
    func focused() -> Row? { nil }
    func window(_ act: String) throws { throw no }
}

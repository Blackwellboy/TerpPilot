import AppKit
import ApplicationServices

/// Something done with the real mouse or keyboard, for places that no control stands for: a game, a drawing, a picture. Places are on the screen, from the top left.
public enum Touch: Equatable, Sendable {
    case click(CGPoint, right: Bool, times: Int, seconds: Double)
    case hover(CGPoint)
    case drag([CGPoint], seconds: Double, right: Bool)
    case hold([String], seconds: Double)
    /// The mouse moves by so much without going anywhere, as games want it that turn the view.
    case turn(dx: Double, dy: Double)
    case wheel(CGPoint, Double)

    public var places: [CGPoint] {
        switch self {
        case .click(let p, _, _, _), .hover(let p), .wheel(let p, _): [p]
        case .drag(let all, _, _): all
        case .hold, .turn: []
        }
    }
}

/// The real mouse and keyboard. What goes down always comes up again, also after a "stop" in the middle.
public enum Fingers {
    /// On every event made here, so that the user's own Escape can be told from one of Terp's.
    public static let mark: Int64 = 0x5465_7270
    /// Where the events go. The practice window has another one, because it may not press anything on this Mac.
    nonisolated(unsafe) public static var post: (CGEvent) -> Void = { $0.post(tap: .cghidEventTap) }
    private static func send(_ e: CGEvent?) throws {
        guard let e else { throw Trouble("the mouse and keys can't be used right now") }
        e.setIntegerValueField(.eventSourceUserData, value: mark)
        let l = Grip.line(e)
        if let l, l.hasPrefix("+") { Grip.tell(l) }
        post(e)
        if let l, l.hasPrefix("-") { Grip.tell(l) }
    }

    static let held: [String: (code: CGKeyCode, flag: CGEventFlags)] = ["shift": (56, .maskShift), "ctrl": (59, .maskControl), "control": (59, .maskControl), "alt": (58, .maskAlternate), "option": (58, .maskAlternate), "cmd": (55, .maskCommand), "command": (55, .maskCommand)]
    private static let far: Set<String> = ["left", "right", "up", "down", "home", "end", "pageup", "pagedown", "forwarddelete"]
    private static let same = ["enter": "return", "backspace": "delete", "esc": "escape", "spacebar": "space", "arrowleft": "left", "arrowright": "right", "arrowup": "up", "arrowdown": "down"]
    /// The AX fallback must restore the pointer, and release a press even
    /// if Stop arrived during the down event. Hover can open another window.
    static func fallbackClick(at p: CGPoint, from origin: CGPoint, check: () throws -> Void) throws {
        func event(_ type: CGEventType, _ point: CGPoint) -> CGEvent? {
            CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: point, mouseButton: .left)
        }
        guard let up = event(.leftMouseUp, p), let back = event(.mouseMoved, origin) else {
            throw Trouble("I couldn't prepare the mouse release")
        }
        try check()
        try send(event(.mouseMoved, p))
        defer { try? send(back) }
        Thread.sleep(forTimeInterval: 0.012)
        try check()
        try send(event(.leftMouseDown, p))
        defer { try? send(up) }
        Thread.sleep(forTimeInterval: 0.012)
    }

    /// "W + Shift" as the names of keys, or nothing if one of them does not exist.
    public static func keys(_ text: String) -> [String]? {
        let all = text.lowercased().split(whereSeparator: { $0 == "+" || $0 == "," || $0.isWhitespace }).map { same[String($0)] ?? String($0) }
        return !all.isEmpty && all.count < 6 && all.allSatisfy { held[$0] != nil || Keys.code($0) != nil } ? all : nil
    }

    /// `check` is asked again and again, and ends it by throwing.
    public static func `do`(_ t: Touch, _ check: () throws -> Void) throws {
        func rest(_ s: Double) throws { let end = Date().addingTimeInterval(s); repeat { try check(); Thread.sleep(forTimeInterval: min(0.015, max(0.001, end.timeIntervalSinceNow))) } while Date() < end }
        func mouse(_ k: CGEventType, _ p: CGPoint, _ right: Bool = false, _ n: Int = 1) throws {
            let e = CGEvent(mouseEventSource: nil, mouseType: k, mouseCursorPosition: p, mouseButton: right ? .right : .left)
            e?.setIntegerValueField(.mouseEventClickState, value: Int64(n)); try send(e)
        }
        switch t {
        case .hover(let p): try mouse(.mouseMoved, CGPoint(x: p.x - 2, y: p.y - 1)); try rest(0.015); try mouse(.mouseMoved, p); try rest(0.05)
        case .click(let p, let right, let times, let seconds):
            try mouse(.mouseMoved, CGPoint(x: p.x - 2, y: p.y - 1)); try rest(0.015); try mouse(.mouseMoved, p); try rest(0.03)
            for n in 1...max(1, min(3, times)) {
                try check(); try mouse(right ? .rightMouseDown : .leftMouseDown, p, right, n)
                defer { try? mouse(right ? .rightMouseUp : .leftMouseUp, p, right, n) }
                try rest(max(0.045, min(10, seconds)))          // a game looks sixty times a second, and must not miss it
            }
            try rest(0.03)
        case .drag(let all, let seconds, let right):
            guard let from = all.first, all.count > 1 else { throw Trouble("a drag needs two places") }
            try check()
            try mouse(.mouseMoved, from); try rest(0.04)
            try check()
            try mouse(right ? .rightMouseDown : .leftMouseDown, from, right)
            var at = from
            defer { try? mouse(right ? .rightMouseUp : .leftMouseUp, at, right) }
            try rest(0.06)
            let long = max(0.15, min(10, seconds)) / Double(all.count - 1)
            for (a, b) in zip(all, all.dropFirst()) {
                let n = max(6, Int(long / 0.012))
                for i in 1...n { try check(); let f = Double(i) / Double(n); at = CGPoint(x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f); try mouse(right ? .rightMouseDragged : .leftMouseDragged, at, right); try rest(long / Double(n)) }
            }
            try rest(0.08)                                   // some let go only of what lies still
        case .turn(let dx, let dy):
            let at = CGEvent(source: nil)?.location ?? .zero, n = max(1, Int(max(abs(dx), abs(dy)) / 12))
            var sent = (0, 0)
            for i in 1...n {
                let to = (Int((dx * Double(i) / Double(n)).rounded()), Int((dy * Double(i) / Double(n)).rounded()))
                let e = CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: CGPoint(x: at.x + Double(to.0), y: at.y + Double(to.1)), mouseButton: .left)
                e?.setIntegerValueField(.mouseEventDeltaX, value: Int64(to.0 - sent.0)); e?.setIntegerValueField(.mouseEventDeltaY, value: Int64(to.1 - sent.1)); sent = to
                try send(e); try rest(0.008)
            }
        case .wheel(let p, let by):
            try mouse(.mouseMoved, p); try rest(0.02)
            for _ in 0..<6 { let e = CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 1, wheel1: Int32(by / 6), wheel2: 0, wheel3: 0); e?.location = p; try send(e); try rest(0.012) }
        case .hold(let names, let seconds):
            var flags: CGEventFlags = [], down: [(CGKeyCode, CGEventFlags, Bool)] = []
            func key(_ c: CGKeyCode, _ on: Bool, _ extra: CGEventFlags, again: Bool = false) throws { let e = CGEvent(keyboardEventSource: nil, virtualKey: c, keyDown: on); e?.flags = flags.union(extra); if again { e?.setIntegerValueField(.keyboardEventAutorepeat, value: 1) }; try send(e) }
            defer { for (c, f, isMod) in down.reversed() { if isMod { flags.subtract(f) }; try? key(c, false, isMod ? [] : f) } }
            for n in names.sorted(by: { held[$0] != nil && held[$1] == nil }) {          // what is held beside it comes first
                try check()
                if let m = held[n] { flags.insert(m.flag); down.append((m.code, m.flag, true)); try key(m.code, true, []) }
                else if let c = Keys.code(n) { let f: CGEventFlags = far.contains(n) ? [.maskSecondaryFn, .maskNumericPad] : []; down.append((c, f, false)); try key(c, true, f) }
                else { throw Trouble("there is no key called \(n.json)") }
            }
            let start = Date(), long = max(0.05, min(20, seconds))
            var next = 0.4                                   // a key that stays down repeats itself, as a real one does
            while Date().timeIntervalSince(start) < long {
                try rest(min(0.03, max(0.001, long - Date().timeIntervalSince(start))))
                if Date().timeIntervalSince(start) > next, let k = down.last(where: { !$0.2 }) { next += 0.035; try key(k.0, true, k.1, again: true) }
            }
        }
    }
}

/// Which window lies where, and who is in front.
enum Front {
    /// The program under that place, without what lets clicks through.
    static func owner(_ p: CGPoint) -> pid_t? {
        var hit: AXUIElement?, owner: pid_t = 0
        if AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(p.x), Float(p.y), &hit) == .success, let hit, AXUIElementGetPid(hit, &owner) == .success { return owner }
        // Some games tell accessibility nothing at all.
        return list().first { $0.layer >= 0 && $0.pid != getpid() && $0.at.contains(p) }?.pid
    }
    struct Shown {
        let number: Int, pid: pid_t, at: CGRect, layer: Int, title: String
        var visible: Bool = true
    }
    /// Front to back. The geometry-only visibility check also needs off-Space collisions.
    static func list(includingHidden: Bool = false) -> [Shown] {
        let options: CGWindowListOption = includingHidden ? [.excludeDesktopElements] : [.optionOnScreenOnly, .excludeDesktopElements]
        return (CGWindowListCopyWindowInfo(options, kCGNullWindowID) as? [[String: Any]] ?? []).compactMap { w in
            guard let n = w[kCGWindowNumber as String] as? Int, let p = w[kCGWindowOwnerPID as String] as? Int32, let b = w[kCGWindowBounds as String] as? NSDictionary, let r = CGRect(dictionaryRepresentation: b) else { return nil }
            let opaque = (w[kCGWindowAlpha as String] as? Double ?? 1) > 0.05
            guard includingHidden || opaque else { return nil }
            let visible = opaque && (!includingHidden || w[kCGWindowIsOnscreen as String] as? Bool == true)
            return Shown(number: n, pid: p, at: r, layer: w[kCGWindowLayer as String] as? Int ?? 0,
                         title: includingHidden ? "" : (w[kCGWindowName as String] as? String ?? ""), visible: visible)
        }
    }
    /// The largest window of a program, also of one that tells accessibility nothing.
    static func largest(_ pid: pid_t) -> Shown? { list().filter { $0.pid == pid && (0..<20).contains($0.layer) && $0.at.width >= 120 && $0.at.height >= 90 }.max { $0.at.size.area < $1.at.size.area } }

    /// Since macOS 14 `activate` is only a request, and may be passed over when it comes from an app that is not in front itself. Accessibility has a switch of its own for it.
    static func activate(_ pid: pid_t) {
        NSRunningApplication(processIdentifier: pid)?.activate()
        if pid != getpid() { AX.set(AXUIElementCreateApplication(pid), kAXFrontmostAttribute, kCFBooleanTrue) }
    }
    /// Real keys go to whoever is in front, so that has to be the right program. It is brought there, once.
    static func bring(_ pid: pid_t, _ name: String, _ check: () throws -> Void) throws {
        func here() -> Bool { NSWorkspace.shared.frontmostApplication?.processIdentifier == pid }
        guard pid != getpid(), !here() else { return }
        activate(pid)
        for _ in 0..<25 { try check(); Thread.sleep(forTimeInterval: 0.04); if here() { Thread.sleep(forTimeInterval: 0.08); return } }
        throw Trouble("\(name) does not come to the front")
    }
    /// The checks every touch needs, then the touch. `pid`: the only program it may reach, or nothing for the whole screen.
    static func touch(_ t: Touch, _ pid: pid_t?, _ name: String, _ closed: Closed, _ check: () throws -> Void) throws {
        try check()
        if let pid { try bring(pid, name, check) }
        for p in t.places where pid != getpid() {
            guard let o = owner(p) else { if pid == nil { continue }; throw Trouble("the window is not at that place any more") }
            if let pid, o != pid { throw Trouble("another window lies over that place") }
            let b = NSRunningApplication(processIdentifier: o)?.bundleIdentifier ?? ""
            if MacDesktop.never.contains(b) || AXScreen.vaults.contains(b) || o == getpid() { throw Trouble("I don't press anything there") }
            if pid == nil, let no = Trust.why(NSRunningApplication(processIdentifier: o)?.localizedName ?? "", b) { throw Trouble(no) }          // it would go nowhere, and nothing would say so
            if !closed.isEmpty || AXScreen.browsers.contains(b) && p == t.places.first, closed.lies(at: p) { throw Closed.no }
        }
        if case .hold(let keys, _) = t, pid != getpid() {
            guard let f = NSWorkspace.shared.frontmostApplication, !MacDesktop.never.contains(f.bundleIdentifier ?? ""), !AXScreen.vaults.contains(f.bundleIdentifier ?? "") else { throw Trouble("I don't press anything there") }
            if pid == nil, let no = Trust.why(f.localizedName ?? "", f.bundleIdentifier ?? "") { throw Trouble(no) }
            if case let a = AXUIElementCreateApplication(f.processIdentifier), closed.covers(AX.element(a, kAXFocusedWindowAttribute) ?? a, f.processIdentifier) { throw Closed.no }
            if keys.contains(where: { $0 != "escape" && $0 != "tab" && Fingers.held[$0] == nil }), let e = AX.element(AXUIElementCreateApplication(f.processIdentifier), kAXFocusedUIElementAttribute), AXScreen.secret(e) { throw Trouble("that is a password field, and I never type in those") }
        }
        // Keys go to whoever is in front, also to one that comes there while they are held.
        let front = NSWorkspace.shared.frontmostApplication?.processIdentifier
        var looked = Date()
        try Fingers.do(t) {
            try check()
            guard pid != getpid(), Date().timeIntervalSince(looked) > 0.08 else { return }
            looked = Date()
            if NSWorkspace.shared.frontmostApplication?.processIdentifier != front { throw Trouble("another app came to the front, so I let go") }
        }
    }
    /// What accessibility calls the thing under that place.
    static func name(_ p: CGPoint) -> String? {
        var hit: AXUIElement?
        guard AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(p.x), Float(p.y), &hit) == .success, var at = hit else { return nil }
        for _ in 0..<5 {
            let t = [kAXTitleAttribute, kAXDescriptionAttribute].lazy.compactMap { AX.string(at, $0) }.first { !$0.isEmpty }
            if AX.actions(at).contains(kAXPressAction) || AX.string(at, kAXRoleAttribute) == "AXButton" { return t }
            guard let up = AX.element(at, kAXParentAttribute) else { return nil }
            at = up
        }
        return nil
    }
}

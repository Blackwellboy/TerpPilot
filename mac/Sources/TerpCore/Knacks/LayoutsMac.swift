import AppKit
import ApplicationServices

/// The windows of all apps, through accessibility.
enum LayoutsMac {
    static func room() throws -> any LayoutsRoom {
        guard AXIsProcessTrusted() else { throw Trouble("Terp may not move windows yet. Switch on TerpPilot in \(HandsPane.place())") }
        return LayoutsRealRoom()
    }
}

/// Only one job at a time uses it, and later the way back.
final class LayoutsRealRoom: LayoutsRoom, @unchecked Sendable {
    private var ids: [AXUIElement: Int] = [:], known: [Int: (window: AXUIElement, pid: pid_t)] = [:]

    func screens() -> [LayoutsScreen] {
        onMain { () -> [LayoutsScreen] in
            let all: [NSScreen] = NSScreen.screens, top: CGFloat = all.first?.frame.height ?? 0          // the first one has the menu bar, and everything is counted from its corner
            func flip(_ f: CGRect) -> CGRect { CGRect(x: f.minX, y: top - f.maxY, width: f.width, height: f.height) }
            return all.enumerated().map { (i: Int, s: NSScreen) -> LayoutsScreen in
                let number = s.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber
                let own: Bool = number.map { CGDisplayIsBuiltin(CGDirectDisplayID($0.uint32Value)) != 0 } ?? false
                return LayoutsScreen(name: s.localizedName, whole: flip(s.frame), free: flip(s.visibleFrame), main: i == 0, own: own)
            }
        }
    }

    func windows() -> [LayoutsWindow] {
        var out: [LayoutsWindow] = []
        for a in NSWorkspace.shared.runningApplications {
            let bundle: String = a.bundleIdentifier ?? "", pid: pid_t = a.processIdentifier
            guard pid != getpid(), !a.isHidden, !a.isTerminated, a.activationPolicy == .regular, !MacDesktop.offLimits(bundle) else { continue }
            let app = AXUIElementCreateApplication(pid)
            AXUIElementSetMessagingTimeout(app, 0.35)           // an app that hangs must not hang this
            for w in AX.elements(app, kAXWindowsAttribute).prefix(12) {
                // Panels, palettes and dialogs come and go with their app.
                guard AX.string(w, kAXRoleAttribute) == kAXWindowRole, AX.string(w, kAXSubroleAttribute) == kAXStandardWindowSubrole else { continue }
                guard let at = AX.frame(w), at.width >= 60, at.height >= 40 else { continue }
                let id: Int = ids[w] ?? ids.count + 1
                ids[w] = id; known[id] = (w, pid)
                let small: Bool = AX.get(w, kAXMinimizedAttribute) as? Bool ?? false, full: Bool = AX.get(w, "AXFullScreen") as? Bool ?? false
                let title: String = (AX.string(w, kAXTitleAttribute) ?? "").flat
                out.append(LayoutsWindow(id: id, pid: pid, app: a.localizedName ?? bundle, bundle: bundle, title: title, at: at, small: small, full: full, browser: MacDesktop.isBrowser(bundle)))
            }
        }
        let stack: [(pid: Int32, at: CGRect)] = Front.list().filter { $0.layer == 0 }.map { (pid: $0.pid, at: $0.at) }
        return LayoutsPlan.stacked(out, stack)
    }

    func move(_ id: Int, to r: CGRect) throws -> CGRect {
        guard let w = known[id]?.window else { throw Trouble("that window is closed") }
        AX.move(w, to: r)
        var got: CGRect?
        for _ in 0..<8 {                                    // some apps take a moment
            got = AX.frame(w)
            if let g = got, abs(g.minX - r.minX) <= 40, abs(g.minY - r.minY) <= 40 { return g }
            Thread.sleep(forTimeInterval: 0.04)
        }
        throw Trouble(got == nil ? "that window is closed" : "that window does not let itself be moved")
    }

    func set(_ id: Int, small: Bool) {
        guard let w = known[id]?.window else { return }
        AX.set(w, kAXMinimizedAttribute, small ? kCFBooleanTrue : kCFBooleanFalse)
    }

    func set(_ id: Int, full: Bool) {
        guard let w = known[id]?.window, AX.set(w, "AXFullScreen", full ? kCFBooleanTrue : kCFBooleanFalse) == .success, !full else { return }
        // It slides back to its old place, and does not listen until it is there.
        Thread.sleep(forTimeInterval: 1.0)
    }

    func raise(_ id: Int) {
        guard let k = known[id] else { return }
        AX.perform(k.window, kAXRaiseAction)
        NSRunningApplication(processIdentifier: k.pid)?.activate()
    }

    func open(_ bundle: String, _ app: String) -> Bool {
        guard !MacDesktop.offLimits(bundle), let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: bundle) else { return false }
        let c = NSWorkspace.OpenConfiguration(); c.activates = true
        NSWorkspace.shared.openApplication(at: url, configuration: c) { _, _ in }
        return true
    }

    func wait(_ seconds: Double) { Thread.sleep(forTimeInterval: seconds) }
}

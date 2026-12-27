import AppKit
import ApplicationServices

/// The windows and menus in which calls are. What they mean is decided in Meetings.swift.
enum MeetingsMac {
    static func places(_ app: String, _ m: Moment) throws -> [any CallPlace] {
        guard AXIsProcessTrusted() else { throw Trouble("I can't see your calls. Switch TerpPilot on in \(HandsPane.place())") }
        let closed = Closed(m.store.load("private", [Shut]()))
        let front: AXUIElement? = (m.screen as? AXScreen)?.window
        var out: [any CallPlace] = []
        for a in NSWorkspace.shared.runningApplications {
            try m.check()
            let id: String = a.bundleIdentifier ?? "", name: String = a.localizedName ?? "", pid: pid_t = a.processIdentifier
            if let call = Meetings.programs[id] {
                guard app.isEmpty || app == call, !m.isPrivate(call), closed.cover(app: name, bundle: id, title: "", browser: false) == nil else { continue }
                out.append(Place(call, pid, nil, a.isActive, closed, m.stopped))
            } else if AXScreen.browsers.contains(id) || id.hasPrefix("com.google.Chrome.app.") {
                for w in windows(pid).prefix(12) {
                    let title: String = AX.string(w, kAXTitleAttribute) ?? ""
                    guard closed.cover(app: name, bundle: id, title: title, browser: true) == nil else { continue }
                    var url: String = Closed.page(w)
                    if url.isEmpty, Meetings.titled(title) {            // Chromium only describes a page once somebody reads it
                        let s = AXScreen(pid: pid, window: w, key: 0, closed: closed)
                        s.stopped = m.stopped
                        try? s.read()
                        url = s.url
                    }
                    guard let call = Meetings.site(url), app.isEmpty || app == call, !m.isPrivate(call), closed.cover(app: name, bundle: id, title: title, url: url, browser: true) == nil else { continue }
                    let isFront: Bool = front.map { CFEqual($0, w) } ?? false
                    out.append(Place(call, pid, w, isFront, closed, m.stopped))
                }
            }
        }
        return out
    }

    private static func windows(_ pid: pid_t) -> [AXUIElement] {
        let app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(app, 0.5)            // an app that hangs must not hang this
        return AX.elements(app, kAXWindowsAttribute).filter { AX.string($0, kAXRoleAttribute) != kAXApplicationRole }
    }

    /// One window of a browser, or all windows and the menu of a program: Zoom asks "end or leave" in a window of its own.
    private final class Place: CallPlace {
        let app: String, front: Bool
        private let pid: pid_t, only: AXUIElement?, closed: Closed, stopped: () -> Bool
        private var made: [(window: AXUIElement, screen: AXScreen)] = [], items: [AXUIElement] = [], patient = false
        private static let step = 1_000_000

        init(_ app: String, _ pid: pid_t, _ only: AXUIElement?, _ front: Bool, _ closed: Closed, _ stopped: @escaping () -> Bool) {
            self.app = app; self.pid = pid; self.only = only; self.front = front; self.closed = closed; self.stopped = stopped
        }

        private func number(_ w: AXUIElement) -> Int {
            if let n = made.firstIndex(where: { CFEqual($0.window, w) }) { return n }
            let s = AXScreen(pid: pid, window: w, key: 0, closed: closed)
            s.stopped = stopped
            made.append((window: w, screen: s))
            return made.count - 1
        }

        func look() throws -> [CallButton] {
            var out: [CallButton] = only == nil && Meetings.menus.contains(app) ? menu() : []
            let all: [AXUIElement] = only.map { [$0] } ?? Array(MeetingsMac.windows(pid).prefix(8))
            var bad: Error?, read = 0
            for w in all {
                if stopped() { throw Halt() }
                let n = number(w), s = made[n].screen
                do {
                    try s.read()
                    // The buttons of a call may stand behind a long chat. Once is enough to find out.
                    if only != nil, s.partial, !patient { patient = true; try s.readAll() }
                } catch let h as Halt { throw h } catch {
                    if AX.string(w, kAXRoleAttribute) != nil { bad = error }           // or else it was closed just now
                    continue
                }
                read += 1
                if only != nil, Meetings.site(s.url) != app { continue }               // another page is in it by now
                for r in s.rows where [Kind.button, .checkbox, .popup, .menu].contains(r.kind) && (only == nil || r.web) {
                    let on: Bool? = r.kind == .checkbox ? r.selected : nil
                    out.append(CallButton(id: (n + 1) * Self.step + r.id, label: r.label, on: on, enabled: r.enabled))
                }
            }
            if let bad, read == 0, out.isEmpty { throw bad }
            return out
        }

        /// The commands for a call in the menu bar. No menu is opened for that.
        private func menu() -> [CallButton] {
            items = []
            let root = AXUIElementCreateApplication(pid)
            AXUIElementSetMessagingTimeout(root, 0.5)
            guard let bar = AX.element(root, kAXMenuBarAttribute) else { return [] }
            var out: [CallButton] = []
            let end = Date().addingTimeInterval(0.8)
            for top in AX.elements(bar, kAXChildrenAttribute).dropFirst() {
                for menu in AX.elements(top, kAXChildrenAttribute) {
                    for e in AX.elements(menu, kAXChildrenAttribute) where Date() < end {
                        let label: String = AX.string(e, kAXTitleAttribute) ?? ""
                        guard !label.isEmpty, Meetings.meant(CallButton(id: 0, label: label, menu: true), app) != nil else { continue }
                        let mark: String = AX.string(e, "AXMenuItemMarkChar") ?? "", enabled: Bool = AX.get(e, kAXEnabledAttribute) as? Bool ?? false
                        // No tick may also mean that the program never makes one, so only a tick says something.
                        items.append(e)
                        out.append(CallButton(id: items.count, label: label, on: mark.isEmpty ? nil : true, enabled: enabled, menu: true))
                    }
                }
            }
            return out
        }

        func press(_ b: CallButton) throws {
            if stopped() { throw Halt() }
            if b.menu {
                guard items.indices.contains(b.id - 1), AX.string(items[b.id - 1], kAXTitleAttribute) == b.label else { throw Trouble("the menu of \(app) changed just now, so I pressed nothing") }
                let got = AX.perform(items[b.id - 1], kAXPressAction)
                if got != .success && got != .cannotComplete { throw Unsure("\(app) reported a problem with \(b.label.json)") }
                return
            }
            let n = b.id / Self.step - 1
            guard made.indices.contains(n), let r = made[n].screen.row(b.id % Self.step), r.label == b.label else { throw Trouble("that button of \(app) is gone, so I pressed nothing") }
            try made[n].screen.press(r)
        }
    }
}

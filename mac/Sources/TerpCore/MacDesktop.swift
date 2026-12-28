import AppKit
import ApplicationServices

/// The selected app's bundle and the process macOS opened, independent of its display name.
struct ExactLaunch {
    let window: Screen, bundle: String, pid: pid_t
}

/// After a watched Close, neither the foreground nor a fuzzy app match is a destination.
protocol WatchDesktop: Desktop {
    func confirmedClosed(_ screen: Screen) -> Bool
    func openExact(_ name: String) throws -> ExactLaunch
    func owner(of screen: Screen) -> pid_t?
}

/// The apps and windows of this Mac.
public final class MacDesktop: Desktop, @unchecked Sendable {
    private let lock = NSRecursiveLock(), brief = NSLock()         // `brief` is never held while another app is asked something: the main thread needs it, too
    private var numbers: [AXUIElement: Int] = [:], made: [Int: AXScreen] = [:], next = 1
    private var front: pid_t?, watch: NSObjectProtocol?
    private var apps: [String: URL]?, scanned = Date.distantPast
    private var ambiguous = Set<String>()
    private var stopped: () -> Bool = { false }
    private let closed: Closed
    private let only: pid_t?            // for the practice window: nothing but that app is ever looked at

    public init(only: pid_t? = nil, closed: Closed = Closed()) {
        self.only = only; self.closed = closed
        AXUIElementSetMessagingTimeout(AXUIElementCreateSystemWide(), 1.5)          // for every element, not only the ones below. macOS would wait 6 s for an app that hangs
        front = only ?? Self.others(NSWorkspace.shared.frontmostApplication)?.processIdentifier
        watch = NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: nil) { [weak self] n in
            guard let self, self.only == nil, let a = Self.others(n.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication) else { return }
            self.brief.withLock { self.front = a.processIdentifier }
        }
    }
    deinit { if let watch { NSWorkspace.shared.notificationCenter.removeObserver(watch) } }

    /// Never Terp itself, and never the windows in which macOS asks for a password or a permission.
    static let never: Set<String> = ["com.apple.SecurityAgent", "com.apple.UserNotificationCenter", "com.apple.coreservices.uiagent", "com.apple.loginwindow", "com.apple.LocalAuthentication.UIAgent", "com.apple.accessibility.universalAccessAuthWarn"]
    /// Never pictured, and never pressed in.
    public static func offLimits(_ bundle: String) -> Bool { never.contains(bundle) || AXScreen.vaults.contains(bundle) }
    public static func isBrowser(_ bundle: String) -> Bool { AXScreen.browsers.contains(bundle) }
    private static func others(_ a: NSRunningApplication?) -> NSRunningApplication? {
        guard let a, a.processIdentifier != getpid(), a.activationPolicy == .regular || a.bundleIdentifier == "com.apple.finder", !never.contains(a.bundleIdentifier ?? "") else { return nil }
        return a
    }

    private func screen(_ pid: pid_t, _ w: AXUIElement) -> AXScreen {
        // No window is asked anything while the lock is held: Terp's own answers on the main thread, and that may be waiting for this lock.
        let (n, old, many) = lock.withLock { () -> (Int, AXScreen?, [AXScreen]) in
            let n = numbers[w] ?? { let n = next; next += 1; numbers[w] = n; return n }()
            return (n, made[n], made[n] == nil && made.count > 300 ? Array(made.values) : [])
        }
        if let old { return old }
        let gone = many.filter { AX.string($0.window, kAXRoleAttribute) == nil }          // windows closed long ago
        let s = AXScreen(pid: pid, window: w, key: n, closed: closed)
        s.stopped = { [weak self] in guard let self else { return true }; return self.brief.withLock { self.stopped }() }
        return lock.withLock {
            for g in gone { made[g.key] = nil; numbers[g.window] = nil }
            if let first = made[n] { return first }          // another thread was quicker
            made[n] = s; numbers[w] = n
            return s
        }
    }

    public func until(_ stop: @escaping () -> Bool) { brief.withLock { stopped = stop } }
    private func check() throws { if brief.withLock({ stopped })() { throw Halt() } }
    private func hold(_ gate: DispatchSemaphore, _ most: Double, _ late: String) throws {
        let end = Date().addingTimeInterval(most)
        while gate.wait(timeout: .now() + 0.1) == .timedOut { try check(); if Date() > end { throw Trouble(late) } }
    }

    /// Names of apps, for the ears.
    public func names() -> [String] { running().compactMap(\.localizedName) + installed().values.map { $0.deletingPathExtension().lastPathComponent } }

    /// While the screen is locked, macOS names the app itself as its window.
    private static func isWindow(_ w: AXUIElement) -> Bool { AX.string(w, kAXRoleAttribute) != kAXApplicationRole }
    private func listed(_ pid: pid_t) -> [AXUIElement] {
        let app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(app, 0.35)           // an app that hangs must not hang this
        return AX.elements(app, kAXWindowsAttribute).filter { w in
            let sub = AX.string(w, kAXSubroleAttribute) ?? ""
            return Self.isWindow(w) && sub != "AXUnknown" && !(AX.frame(w).map { $0.width < 60 || $0.height < 40 } ?? false)
        }
    }

    /// The first window that is not down in the Dock: that one is in the list, too, but nobody sees what is done in it.
    private func up(_ pid: pid_t) -> AXUIElement? { listed(pid).first { AX.get($0, kAXMinimizedAttribute) as? Bool != true } }

    private func running(hidden: Bool = false) -> [NSRunningApplication] {
        if let only { return NSRunningApplication(processIdentifier: only).map { [$0] } ?? [] }
        return NSWorkspace.shared.runningApplications.compactMap(Self.others).filter { hidden || !$0.isHidden }
    }

    /// Files, print, and font panels may be hosted by a system process rather than their app.
    private static let panelHosts: Set<String> = [
        "com.apple.appkit.xpc.openAndSavePanelService",
        "com.apple.printingprivate.framework.PrintingPrivate",
        "com.apple.xpc.TypographyPanelService",
    ]
    private static func hostsPanels(_ pid: pid_t) -> Bool {
        NSRunningApplication(processIdentifier: pid)?.bundleIdentifier.map(panelHosts.contains) ?? false
    }

    /// A frame shared by a visible and a hidden window cannot identify the AX target.
    static func isOnScreen(_ frame: CGRect?, pid: pid_t, among windows: [Front.Shown], hostedBy host: pid_t? = nil) -> Bool {
        guard let frame, frame.size.width > 1, frame.size.height > 1 else { return false }
        var found = false
        for w in windows where w.pid == (host ?? pid) && (0..<20).contains(w.layer) {
            guard abs(w.at.minX - frame.minX) < 3, abs(w.at.minY - frame.minY) < 3,
                  abs(w.at.width - frame.width) < 3, abs(w.at.height - frame.height) < 3 else { continue }
            guard w.visible else { return false }
            found = true
        }
        return found
    }

    private static func visible(_ w: AXUIElement, pid: pid_t, among windows: [Front.Shown]) -> Bool {
        var owner: pid_t = 0
        guard AXUIElementGetPid(w, &owner) == .success, owner > 0,
              owner == pid || hostsPanels(owner),
              AX.get(w, kAXMinimizedAttribute) as? Bool != true else { return false }
        return isOnScreen(AX.frame(w), pid: pid, among: windows, hostedBy: owner == pid ? nil : owner)
    }

    /// Snapshot the window number at key-down without waiting for Accessibility.
    /// A PID alone cannot distinguish two documents in the same app.
    public func frontNumber(_ pid: pid_t) -> Int? {
        guard only == nil || only == pid, NSWorkspace.shared.frontmostApplication?.processIdentifier == pid else { return nil }
        return Front.list().first { $0.pid == pid && $0.layer == 0 && !$0.at.isEmpty }?.number
    }

    public func isShowing(_ screen: Screen) -> Bool {
        if screen.display { return true }
        if let s = screen as? AXScreen { return Self.isOnScreenWindow(s) }
        if let s = screen as? Bare { return s.place != nil }
        return current()?.key == screen.key
    }

    static func isOnScreenWindow(_ screen: AXScreen) -> Bool {
        visible(screen.window, pid: screen.pid, among: Front.list(includingHidden: true))
    }

    /// Count clicks or keystrokes that occurred while macOS was resolving
    /// focus. Only event ages are needed, never the keys or coordinates.
    static func samePress(_ pressed: Double, now: Double, keyAge: Double, clickAge: Double) -> Bool {
        let elapsed = now - pressed
        // The hotkey itself can share the timestamp of the key-down event.
        return elapsed.isFinite && elapsed >= 0 && keyAge + 0.002 >= elapsed && clickAge >= elapsed
    }

    public func dictationSource(_ pid: pid_t, _ number: Int, bundle: String, at press: Double)
        -> (safe: Bool, source: (target: Dictation.Target, text: String?)?) {
        func unchanged() -> Bool {
            guard !Task.isCancelled, Trust.covers(bundle), frontNumber(pid) == number else { return false }
            let now = ProcessInfo.processInfo.systemUptime
            let click = [CGEventType.leftMouseDown, .rightMouseDown, .otherMouseDown].map {
                CGEventSource.secondsSinceLastEventType(.combinedSessionState, eventType: $0)
            }.min() ?? 0
            return Self.samePress(press, now: now,
                keyAge: CGEventSource.secondsSinceLastEventType(.combinedSessionState, eventType: .keyDown), clickAge: click)
        }
        guard !Task.isCancelled, only == nil || only == pid, Trust.covers(bundle) else { return (false, nil) }
        let app = AXUIElementCreateApplication(pid)
        guard AXUIElementSetMessagingTimeout(app, 0.35) == .success else { return (false, nil) }
        let field = AX.element(app, kAXFocusedUIElementAttribute)
        guard unchanged(), let s = dictationWindow(pid, number), s.bundle == bundle, !s.isClosed, unchanged() else { return (false, nil) }
        // A prior rewrite can still be undone with no insertion target.
        guard let field else { return (true, nil) }
        return s.heldSource(field) {
            unchanged() && self.dictationWindow(pid, number)?.key == s.key && !Task.isCancelled
        }
    }

    /// A selection must come from the focused window, never from the main
    /// window behind a dialog or from a fallback chosen while the app was busy.
    private func dictationWindow(_ pid: pid_t, _ number: Int) -> AXScreen? {
        guard !Task.isCancelled, frontNumber(pid) == number else { return nil }
        let app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(app, 0.8)
        guard let w = AX.element(app, kAXFocusedWindowAttribute), !Task.isCancelled, Self.isWindow(w),
              frontNumber(pid) == number, !Task.isCancelled else { return nil }
        return screen(pid, w)
    }

    public func current() -> Screen? {
        let pid = brief.withLock { front }
        // While macOS asks for a password, there is no window for Terp, not even the one behind it.
        if only == nil, Self.never.contains(NSWorkspace.shared.frontmostApplication?.bundleIdentifier ?? "") { return nil }
        guard let pid = only ?? Self.others(NSWorkspace.shared.frontmostApplication)?.processIdentifier ?? pid else { return nil }
        let app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(app, 0.8)
        let windows = Front.list(includingHidden: true)
        var hadWindow = false
        for attribute in [kAXFocusedWindowAttribute, kAXMainWindowAttribute] {
            guard let w = AX.element(app, attribute), Self.isWindow(w) else { continue }
            hadWindow = true
            if Self.visible(w, pid: pid, among: windows) { return screen(pid, w) }
        }
        let others = listed(pid)
        if let w = others.first(where: { Self.visible($0, pid: pid, among: windows) }) { return screen(pid, w) }
        // An AX rejection must not be converted into permission to use pixel controls.
        guard !hadWindow, others.isEmpty else { return nil }
        // A game may show a window and tell accessibility nothing about it.
        guard let a = NSRunningApplication(processIdentifier: pid) else { return nil }
        let b = bare(a)
        return b.frame.width > 1 ? b : nil
    }

    private func bare(_ a: NSRunningApplication) -> Bare { let b = Bare(a, closed); b.stopped = { [weak self] in guard let self else { return true }; return self.brief.withLock { self.stopped }() }; return b }
    public func whole(_ number: Int) throws -> Screen {
        var ids = [CGDirectDisplayID](repeating: 0, count: 8), n = UInt32(0)
        guard only == nil, CGGetActiveDisplayList(8, &ids, &n) == .success, number > 0, number <= Int(n) else { throw Trouble("there is no screen \(number)") }
        guard AXIsProcessTrusted() else { throw Trouble(Trust.why("", any: false)) }
        let w = Display(number, CGDisplayBounds(ids[number - 1]), closed); w.stopped = { [weak self] in guard let self else { return true }; return self.brief.withLock { self.stopped }() }
        return w
    }

    public func windows() -> [WindowInfo] {
        let here = (current() as? AXScreen)?.key
        var out: [WindowInfo] = []
        let mine = only.map { [$0] } ?? running().map(\.processIdentifier)
        for pid in mine where out.count < 40 {
            if AXScreen.vaults.contains(NSRunningApplication(processIdentifier: pid)?.bundleIdentifier ?? "") { continue }          // the titles name accounts
            for w in listed(pid).prefix(12) {
                let s = screen(pid, w), title = (AX.string(w, kAXTitleAttribute) ?? "").flat
                if title.isEmpty && s.key != here { continue }
                out.append(WindowInfo(number: s.key, app: s.app, title: s.isClosed ? Closed.title : title, current: s.key == here))
            }
        }
        return out.sorted { $0.current && !$1.current }
    }

    public func view(_ number: Int) throws -> Screen {
        guard let s = lock.withLock({ made[number] }), AX.string(s.window, kAXRoleAttribute) != nil else { throw Trouble("there is no window \(number)") }
        s.raise()
        brief.withLock { front = s.pid }
        if !s.isClosed { try s.read() }             // it may be brought up, but not read
        return s
    }

    public func peek(_ number: Int) throws -> Screen {
        guard let s = lock.withLock({ made[number] }), AX.string(s.window, kAXRoleAttribute) != nil else { throw Trouble("there is no window \(number)") }
        return s.twin()
    }

    /// Where the windows are that nobody may picture.
    public func hidden() -> [(pid: pid_t, at: CGRect)] {
        running().filter { !closed.isEmpty || Self.isBrowser($0.bundleIdentifier ?? "") }.flatMap { a in listed(a.processIdentifier).filter { closed.covers($0, a.processIdentifier) }.compactMap { w in AX.frame(w).map { (a.processIdentifier, $0) } } }
    }
    // Match the system player independently of display language and directory scan order.
    private static func musicURL() -> URL? {
        guard let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: "com.apple.Music"),
              Bundle(url: url)?.bundleIdentifier == "com.apple.Music" else { return nil }
        return url
    }

    /// The app with exactly this name.
    public func named(_ name: String) -> (name: String, bundle: String)? {
        let want = Self.plain(name)
        if want == "music", only == nil, Self.musicURL() != nil { return ("Music", "com.apple.Music") }
        let matches = running().filter { Words.targetName($0.localizedName ?? "") == want }
        guard matches.count < 2 else { return nil }
        if let a = matches.first, let b = a.bundleIdentifier { return (a.localizedName ?? name, b) }
        let url = lock.withLock { () -> URL? in
            guard only == nil, let u = installed()[want], !ambiguous.contains(want) else { return nil }
            return u
        }
        guard let u = url, let b = Bundle(url: u)?.bundleIdentifier else { return nil }
        return (u.deletingPathExtension().lastPathComponent, b)
    }

    // MARK: apps

    private static let folders: [String: FileManager.SearchPathDirectory] = ["downloads": .downloadsDirectory, "documents": .documentDirectory, "desktop": .desktopDirectory, "pictures": .picturesDirectory, "movies": .moviesDirectory, "music folder": .musicDirectory, "applications": .applicationDirectory]
    private static let nicknames: [String: String] = ["settings": "system settings", "system preferences": "system settings", "chrome": "google chrome", "vs code": "visual studio code", "vscode": "visual studio code", "code": "visual studio code", "word": "microsoft word", "excel": "microsoft excel",
                                                      "powerpoint": "microsoft powerpoint", "outlook": "microsoft outlook", "teams": "microsoft teams", "zoom": "zoom us", "brave": "brave browser", "edge": "microsoft edge", "browser": "", "my browser": ""]

    static func isMicrosoftApp(_ name: String) -> Bool {
        name.hasPrefix("microsoft ") && nicknames.values.contains(name)
    }

    /// Installed apps by the name people say.
    private func installed(refresh: Bool = false) -> [String: URL] {
        lock.lock(); defer { lock.unlock() }
        if !refresh, let apps, Date().timeIntervalSince(scanned) < 300 { return apps }
        var found: [String: URL] = [:]
        ambiguous.removeAll()
        let fm = FileManager.default, home = fm.homeDirectoryForCurrentUser.path
        func scan(_ dir: String, _ depth: Int) {
            for name in (try? fm.contentsOfDirectory(atPath: dir)) ?? [] where !name.hasPrefix(".") {
                let path = dir + "/" + name
                if name.hasSuffix(".app") {
                    let k = Words.targetName(String(name.dropLast(4)))
                    if k.isEmpty { continue }
                    if found[k] != nil { ambiguous.insert(k) }
                    else { found[k] = URL(fileURLWithPath: path) }
                }
                else if depth > 0 { var d: ObjCBool = false; if fm.fileExists(atPath: path, isDirectory: &d), d.boolValue { scan(path, depth - 1) } }
            }
        }
        for d in ["/Applications", "\(home)/Applications", "/System/Applications", "/System/Cryptexes/App/System/Applications"] { scan(d, 1) }
        found["finder"] = URL(fileURLWithPath: "/System/Library/CoreServices/Finder.app")
        apps = found; scanned = Date()
        return found
    }

    static func plain(_ name: String) -> String {
        var w = Words.targetName(name)
        if w.hasSuffix("music folder") { return "music folder" }
        for p in ["the ", "my "] where w.hasPrefix(p) { w = String(w.dropFirst(p.count)) }
        for p in [" app", " folder"] where w.hasSuffix(p) { w = String(w.dropLast(p.count)) }
        return nicknames[w].flatMap { $0.isEmpty ? nil : $0 } ?? w
    }

    /// Is each word the beginning of the word there?
    static func half(_ said: String, _ name: String) -> Bool {
        guard said.utf8.allSatisfy({ $0 < 128 }), name.utf8.allSatisfy({ $0 < 128 }) else { return false }
        let a = said.split(separator: " "), b = name.split(separator: " ")
        return a.count > 1 && a.count == b.count && said.count > 4 && zip(a, b).allSatisfy { $1.hasPrefix($0) }
            && Words.numbersMatch(said, name)
    }
    /// Match a normalized request against installed names without touching running apps.
    static func installedMatch(_ want: String, in all: [String: URL]) -> (String, URL)? {
        if let u = all[want] { return (want, u) }
        guard want.utf8.allSatisfy({ $0 < 128 }) else { return nil }
        let compact = want.replacingOccurrences(of: " ", with: "")
        if let u = all[compact], Words.numbersMatch(want, compact) { return (compact, u) }
        func eligible(_ key: String) -> Bool { key.utf8.allSatisfy { $0 < 128 } && Words.numbersMatch(want, key) }
        let ends = all.filter { ($0.key.hasSuffix(" " + want) || $0.key.hasPrefix(want + " ")) && eligible($0.key) }
        if ends.count == 1 { return ends.first.map { ($0.key, $0.value) } }
        // A long shared name can hide a missing or different edition in a
        // whole-string score. Require every word to match, including the last.
        let close = all.filter { $0.key.first == want.first && eligible($0.key) && Reflexes.nearly(want, $0.key) }
        return close.count == 1 ? close.first.map { ($0.key, $0.value) } : nil
    }

    private func match(_ name: String) -> (String, URL)? {
        let want = Self.plain(name)
        if want.isEmpty { return nil }
        if want == "music" { return Self.musicURL().map { (want, $0) } }
        let (all, duplicates) = lock.withLock { (installed(), ambiguous) }
        if let match = Self.installedMatch(want, in: all) { return duplicates.contains(match.0) ? nil : match }
        // "B Brows": half heard. It counts for an app that is open.
        let half = running().compactMap { a in a.localizedName.map(Words.targetName).flatMap { n in all[n].map { (n, $0) } } }.filter { Self.half(want, $0.0) }
        return half.count == 1 && !duplicates.contains(half[0].0) ? half[0] : nil
    }

    public func has(_ app: String) -> Bool { only == nil && (["browser", "my browser"].contains(Words.joined(app)) || Self.folders[Self.plain(app)] != nil || match(app) != nil) }

    private func found(_ name: String, hidden: Bool = false) -> NSRunningApplication? {
        let want = Self.plain(name), all = running(hidden: hidden)
        if want == "music" {
            let players = all.filter { $0.bundleIdentifier == "com.apple.Music" }
            return players.count == 1 ? players[0] : nil
        }
        let exact = all.filter { Words.targetName($0.localizedName ?? "") == want }
        if !exact.isEmpty { return exact.count == 1 ? exact[0] : nil }
        guard let m = match(name) else { return nil }
        let samePath = all.filter { $0.bundleURL?.resolvingSymlinksInPath().path == m.1.resolvingSymlinksInPath().path }
        return samePath.count == 1 ? samePath[0] : nil
    }
    public func isRunning(_ app: String) -> Bool { only == nil && found(app, hidden: true) != nil }

    public func quit(_ app: String) throws {
        guard only == nil, let a = found(app, hidden: true) else { throw Trouble("\(app) is not open") }
        try quit(a)
    }

    /// Never look up a pronoun by a fuzzy display name. Another app may have
    /// the same name, or another copy may have launched in the meantime.
    public func quitOpened(_ target: Screen) throws {
        guard only == nil, !target.bundle.isEmpty else { throw Trouble("I could not identify the app") }
        let matches = NSRunningApplication.runningApplications(withBundleIdentifier: target.bundle)
        guard matches.count == 1, let app = matches.first,
              let now = current(), now.key == target.key, now.bundle == target.bundle,
              (now as? AXScreen)?.pid == app.processIdentifier else { throw Trouble("the app in front changed") }
        try quit(app)
    }

    private func quit(_ a: NSRunningApplication) throws {
        try check()
        guard a.bundleIdentifier != "com.apple.finder" else { throw Trouble("the Finder stays open") }
        a.terminate()                                       // politely: an app with unsaved work still asks
        let end = Date().addingTimeInterval(3)
        while !a.isTerminated && Date() < end {
            try check(); Thread.sleep(forTimeInterval: 0.05) }
        if !a.isTerminated { throw Trouble("\(a.localizedName ?? "The app") is still open. It may be asking about unsaved work") }
    }

    func confirmedClosed(_ screen: Screen) -> Bool {
        guard let source = screen as? AXScreen else { return false }
        // A Save sheet, focus change or timeout does not invalidate the original window.
        var role: CFTypeRef?
        return AXUIElementCopyAttributeValue(source.window, kAXRoleAttribute as CFString, &role) == .invalidUIElement
    }

    func owner(of screen: Screen) -> pid_t? {
        var pid: pid_t = 0
        guard let s = screen as? AXScreen, AXUIElementGetPid(s.window, &pid) == .success, s.pid == pid else { return nil }
        return pid
    }

    func openExact(_ name: String) throws -> ExactLaunch {
        let url = lock.withLock { () -> URL? in
            guard only == nil, let url = installed(refresh: true)[name], !ambiguous.contains(name) else { return nil }
            return url
        }
        guard let url, let bundle = Bundle(url: url)?.bundleIdentifier, !bundle.isEmpty,
              !Self.offLimits(bundle) else { throw Trouble("I couldn't identify one app called \(name.json)") }
        guard let app = try start(url, name), app.bundleIdentifier == bundle, app.processIdentifier > 0,
              app.bundleURL?.resolvingSymlinksInPath().path == url.resolvingSymlinksInPath().path else {
            throw Trouble("I couldn't verify the app I opened")
        }
        let target = try wait(bundle, 10, launched: app)
        return ExactLaunch(window: target, bundle: bundle, pid: app.processIdentifier)
    }

    /// A choice lasts for one command. Do not repeat a fuzzy lookup after choosing it.
    struct Choice {
        let name: String, url: URL, path: String, bundle: String?
        init(_ name: String, _ url: URL) {
            self.name = name; self.url = url
            path = url.resolvingSymlinksInPath().path
            bundle = Bundle(url: url)?.bundleIdentifier
        }
        func currentBundle() throws -> String {
            // Bundle(url:) may return cached metadata even after the app has changed.
            let info = url.appendingPathComponent("Contents/Info.plist")
            guard let bundle, !bundle.isEmpty, path == url.resolvingSymlinksInPath().path,
                  let data = try? Data(contentsOf: info),
                  let plist = try? PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any],
                  plist["CFBundleIdentifier"] as? String == bundle else {
                throw Trouble("the app I found changed or is no longer available")
            }
            return bundle
        }
    }

    func select(_ name: String, keeping choice: inout Choice?) -> Bool {
        guard only == nil else { return false }
        if ["browser", "my browser"].contains(Words.joined(name)) || Self.folders[Self.plain(name)] != nil { return true }
        guard let (_, url) = match(name) else { return false }
        choice = Choice(name, url)
        return true
    }

    func open(_ choice: Choice) throws -> Screen {
        try check()
        guard only == nil, !choice.name.contains("/"), !choice.name.contains(":"), !Words.clean(choice.name).isEmpty else {
            throw Trouble("that is not the name of an app")
        }
        let bundle = try choice.currentBundle()
        let launched = try start(choice.url, choice.name)
        try check()
        guard let app = launched, !app.isTerminated, app.processIdentifier > 0,
              app.bundleIdentifier == bundle, app.bundleURL?.resolvingSymlinksInPath().path == choice.path else {
            throw Trouble("I couldn't verify the app I opened")
        }
        let target = try wait(bundle, 10, launched: app)
        try check()
        // Positive keys are accessibility windows. Bare screens are constructed from app itself.
        guard !app.isTerminated, target.bundle == bundle,
              target.key <= 0 || owner(of: target) == app.processIdentifier else {
            throw Trouble("the window does not belong to the app I opened")
        }
        return target
    }

    public func open(_ name: String) throws -> Screen {
        guard only == nil else { throw Trouble("opening apps is not possible here") }
        guard !name.contains("/"), !name.contains(":"), !Words.clean(name).isEmpty else { throw Trouble("that is not the name of an app") }
        let want = Self.plain(name)
        let url: URL
        if let f = Self.folders[want] {
            url = want == "applications" ? URL(fileURLWithPath: "/Applications") : FileManager.default.urls(for: f, in: .userDomainMask)[0]
            NSWorkspace.shared.open(url)
            return try wait("com.apple.finder", 6)
        } else if ["browser", "my browser"].contains(Words.joined(name)) {
            guard let b = NSWorkspace.shared.urlForApplication(toOpen: URL(string: "https://example.com")!) else { throw Trouble("there is no browser") }
            url = b
        } else if let m = match(name) { url = m.1 }
        else { throw Trouble("no installed app is called \(name.json)") }
        return try launch(url, name)
    }

    public func openChrome() throws -> Screen {
        guard only == nil, let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: "com.google.Chrome"),
              Bundle(url: url)?.bundleIdentifier == "com.google.Chrome" else { throw Trouble("Google Chrome is not available here") }
        return try launch(url, "Google Chrome")
    }

    private func launch(_ url: URL, _ name: String) throws -> Screen {
        _ = try start(url, name)
        return try wait(Bundle(url: url)?.bundleIdentifier ?? "", 10)
    }

    private func start(_ url: URL, _ name: String) throws -> NSRunningApplication? {
        try check()
        let c = NSWorkspace.OpenConfiguration(); c.activates = true
        let gate = DispatchSemaphore(value: 0)
        let reply = Locked<(NSRunningApplication?, Error?)>(wrappedValue: (nil, nil))
        NSWorkspace.shared.openApplication(at: url, configuration: c) { app, e in reply.wrappedValue = (app, e); gate.signal() }
        try hold(gate, 12, "\(name) is taking too long to open")
        let (app, bad) = reply.wrappedValue
        if let bad { throw Trouble("\(name) could not be opened: \(bad.localizedDescription.cut(120))") }
        return app
    }

    public func window(of name: String) throws -> Screen {
        if only == nil, let a = found(name), let w = up(a.processIdentifier) { return screen(a.processIdentifier, w) }
        return try open(name)
    }

    /// Until that app is in front and has a window.
    private func wait(_ bundle: String, _ most: Double, launched: NSRunningApplication? = nil) throws -> Screen {
        let end = Date().addingTimeInterval(most), patient = Date().addingTimeInterval(min(1, most / 2))
        while Date() < end {
            try check()
            if launched?.isTerminated == true { throw Trouble("the app I opened closed") }
            if let a = launched ?? NSRunningApplication.runningApplications(withBundleIdentifier: bundle).first {
                brief.withLock { front = a.processIdentifier }
                let app = AXUIElementCreateApplication(a.processIdentifier)
                AXUIElementSetMessagingTimeout(app, 0.5)
                if let w = AX.element(app, kAXFocusedWindowAttribute) ?? AX.element(app, kAXMainWindowAttribute) ?? up(a.processIdentifier) { return screen(a.processIdentifier, w) }
                // Most apps bring a window back by themselves when they are opened. If all of them stay in the Dock, one is fetched.
                if Date() > patient, let w = listed(a.processIdentifier).first { AX.set(w, kAXMinimizedAttribute, kCFBooleanFalse); return screen(a.processIdentifier, w) }
                // It runs, but without access its windows cannot be seen. Opening it still worked.
                if !Trust.covers(bundle), a.isFinishedLaunching { return bare(a) }
            }
            Thread.sleep(forTimeInterval: 0.08)
        }
        if launched == nil, let a = NSRunningApplication.runningApplications(withBundleIdentifier: bundle).first { return bare(a) }
        throw Trouble("it was started, but did not come up")
    }

    // MARK: the web

    public func go(_ url: String, from: Screen?) throws -> Screen {
        guard only == nil, let u = Gate.address(url) else { throw Trouble("that is not a web address I can open") }
        let here = (from as? AXScreen).flatMap { $0.isBrowser ? NSRunningApplication(processIdentifier: $0.pid)?.bundleURL : nil }
        guard let browser = here ?? NSWorkspace.shared.urlForApplication(toOpen: u) else { throw Trouble("there is no browser") }
        let c = NSWorkspace.OpenConfiguration(); c.activates = true
        let gate = DispatchSemaphore(value: 0)
        var bad: Error?
        NSWorkspace.shared.open([u], withApplicationAt: browser, configuration: c) { _, e in bad = e; gate.signal() }
        try hold(gate, 12, "the browser did not answer")
        if let bad { throw Trouble("the page could not be opened: \(bad.localizedDescription.cut(120))") }
        let s = try wait(Bundle(url: browser)?.bundleIdentifier ?? "", 8)
        guard s is AXScreen else { return s }
        let want = Self.site(u.host), end = Date().addingTimeInterval(8)
        while Date() < end {
            try check()                                     // the address appears once the site has answered
            let now = current() ?? s
            try? now.read()
            if Self.same(Self.site(URL(string: (now as? AXScreen)?.site ?? now.url)?.host), want), now.rows.count > 3 || now.isClosed { return now }
            Thread.sleep(forTimeInterval: 0.12)
        }
        // A site may send its visitors elsewhere, so what the browser shows now is what counts. But only the browser: the user may be in another app by now.
        if let now = current() as? AXScreen, now.pid == (s as? AXScreen)?.pid { return now }
        return s
    }
    private static func site(_ h: String?) -> String { let a = (h ?? "").lowercased().replacingOccurrences(of: "twitter.com", with: "x.com"); return a.hasPrefix("www.") ? String(a.dropFirst(4)) : a }
    private static func same(_ a: String, _ b: String) -> Bool { !a.isEmpty && !b.isEmpty && (a == b || a.hasSuffix("." + b) || b.hasSuffix("." + a)) }
}

extension MacDesktop: WatchDesktop {}

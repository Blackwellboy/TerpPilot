import AppKit
import SwiftUI
import TerpCore

@main enum Start {
    static func main() { if CommandLine.arguments.contains("--let-go") { Grip.serve() } else if CommandLine.arguments.contains("--doctor") { DoctorChecks.serve(CommandLine.arguments) } else if CommandLine.arguments.dropFirst().first == "--mcp" { OutsideBridge.run() } else { TerpPilotApp.main() } }          // see Grip
}

struct TerpPilotApp: App {
    @NSApplicationDelegateAdaptor(Delegate.self) private var delegate
    var body: some Scene {
        // The windows are made by the delegate; this scene only brings the menus.
        Settings { EmptyView() }
            .commands {
                CommandGroup(replacing: .appSettings) { Button(ui("Settings…", "Réglages…")) { delegate.open("settings") }.keyboardShortcut(",") }
                CommandGroup(replacing: .newItem) { Button(ui("Open TerpPilot", "Ouvrir TerpPilot")) { delegate.open("home") }.keyboardShortcut("0") }
                CommandGroup(replacing: .help) { Link(ui("TerpPilot on GitHub", "TerpPilot sur GitHub"), destination: URL(string: "https://github.com/OnlyTerp/TerpPilot")!) }
            }
    }
}

@MainActor final class Delegate: NSObject, NSApplicationDelegate, NSWindowDelegate, NSMenuDelegate {
    private(set) var terp: Assistant!
    private let nav = Nav()
    private var window: NSWindow?, bar: CapsulePanel?, item: NSStatusItem?

    func applicationDidFinishLaunching(_ n: Notification) {
        #if DEBUG
        if let i = CommandLine.arguments.firstIndex(of: "--shots") { Shots.run(to: CommandLine.arguments[i + 1]); return }
        if let i = CommandLine.arguments.firstIndex(of: "--models") {       // what a server offers, asked as the app asks it
            Task { do { let m = try await WebBrain.models(address: CommandLine.arguments[i + 1], key: ""); print(m.address, m.names) } catch { print("BAD", error) }; exit(0) }; return
        }
        if let i = CommandLine.arguments.firstIndex(of: "--type") { Shots.type(Int(CommandLine.arguments[i + 1]) ?? 10); return }
        if let i = CommandLine.arguments.firstIndex(of: "--idle") { Shots.idle(Double(CommandLine.arguments[i + 1]) ?? 5); return }
        if let i = CommandLine.arguments.firstIndex(of: "--drag") { Shots.drag(to: CommandLine.arguments[i + 1]); return }
        if let i = CommandLine.arguments.firstIndex(of: "--demo") { Demo.run(to: CommandLine.arguments[i + 1]); return }
        if let i = CommandLine.arguments.firstIndex(of: "--try") { Shots.live(to: CommandLine.arguments[i + 1]); return }
        #endif
        Grip.helper = Bundle.main.executableURL.map { ($0, ["--let-go"]) }
        terp = Assistant()
        terp.show = { [weak self] in self?.open($0) }
        terp.start(); DoctorChecks.ready(terp)
        bar = CapsulePanel(terp)
        Task.detached(priority: .utility) { await AntigravityBrain.tidy() }          // what was still open when it was quit
        let s = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        s.button?.image = Self.icon(); s.button?.setAccessibilityLabel("TerpPilot")
        let m = NSMenu(); m.delegate = self; s.menu = m; item = s; sign()
        // Opened by hand: show the window. Opened at login: stay in the menu bar.
        let byLogin = NSAppleEventManager.shared().currentAppleEvent?.paramDescriptor(forKeyword: keyAEPropData)?.enumCodeValue == keyAELaunchedAsLogInItem
        let quietly = byLogin || CommandLine.arguments.contains("--quiet")            // --quiet: start in the menu bar only
        let first = doors; doors = []
        if !quietly && first.isEmpty || !terp.prefs.ready { open("home") } else { NSApp.setActivationPolicy(.accessory) }
        first.forEach { terp.enter($0.door, from: $0.browser) }
    }
    /// terppilot://ask?text=… and terppilot://listen, see Door. If the link starts Terp, it comes before the rest is there.
    func application(_ a: NSApplication, open urls: [URL]) {
        let sender: Int32? = NSAppleEventManager.shared().currentAppleEvent?.attributeDescriptor(forKeyword: AEKeyword(keySenderPIDAttr))?.int32Value
        let app: NSRunningApplication? = sender.flatMap { NSRunningApplication(processIdentifier: $0) }
        let browser: Bool = !Door.trusts(app?.bundleIdentifier, sent: sender != nil)          // or anything else that shows links
        guard let door = urls.lazy.compactMap({ Door($0) }).first else { return }          // one at a time
        if let terp { terp.enter(door, from: browser) } else { doors = [(door, browser)] }
    }
    private var doors: [(door: Door, browser: Bool)] = []
    func applicationShouldHandleReopen(_ a: NSApplication, hasVisibleWindows v: Bool) -> Bool { open(nav.at.rawValue); return false }
    func applicationShouldTerminateAfterLastWindowClosed(_ a: NSApplication) -> Bool { false }

    func applicationWillTerminate(_ n: Notification) { terp?.quit(); terp?.shutGate(); MacServices.endCommands() }          // nothing that Terp started stays behind
    func open(_ page: String) {
        nav.at = Nav.Place(rawValue: page) ?? .home
        if window == nil {
            let w = Self.window(MainView(terp: terp, nav: nav))
            w.delegate = self; w.setFrameAutosaveName("main"); window = w
        }
        NSApp.setActivationPolicy(.regular)
        window?.makeKeyAndOrderFront(nil); NSApp.activate()
    }
    func windowWillClose(_ n: Notification) { terp?.cancelSetup(); window?.contentView = nil; window = nil; NSApp.setActivationPolicy(.accessory) }       // it lives on in the menu bar, and nothing in the closed window goes on moving

    static func window(_ v: some View) -> NSWindow {
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 960, height: 700), styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        w.title = "TerpPilot"; w.titleVisibility = .hidden; w.titlebarAppearsTransparent = true; w.isReleasedWhenClosed = false; w.appearance = NSAppearance(named: .darkAqua)
        w.backgroundColor = NSColor(Look.deep); w.minSize = NSSize(width: 860, height: 640); w.isMovableByWindowBackground = true
        let host = NSHostingView(rootView: v); host.sizingOptions = []; w.contentView = host; w.setContentSize(NSSize(width: 960, height: 700)); w.center()
        return w
    }

    /// The icon shows that the microphone is open for the phrase.
    private func sign() {
        let on = withObservationTracking { terp.awaits } onChange: { [weak self] in Task { @MainActor in self?.sign() } }
        item?.button?.image = Self.icon(waits: on)
        item?.button?.setAccessibilityLabel(on ? ui("TerpPilot, waiting for \(Wake.phrase)", "TerpPilot, en attente de \(Wake.phrase)") : "TerpPilot")
        item?.button?.toolTip = on ? ui("The microphone is open for “\(Wake.phrase)”", "Le microphone est ouvert pour « \(Wake.phrase) »") : nil
    }

    /// The five bars, as macOS wants them: one colour, which it picks itself. `waits`: with a dot.
    static func icon(waits: Bool = false) -> NSImage {
        let i = NSImage(size: NSSize(width: 18, height: 18), flipped: false) { _ in
            for (n, h) in [4.0, 8.5, 14, 8.5, 4].enumerated() { NSColor.black.setFill(); NSBezierPath(roundedRect: NSRect(x: 1.6 + Double(n) * 3.2, y: 9 - h / 2, width: 2, height: h), xRadius: 1, yRadius: 1).fill() }
            if waits { NSBezierPath(ovalIn: NSRect(x: 13, y: 13, width: 4.5, height: 4.5)).fill() }
            return true
        }
        i.isTemplate = true
        return i
    }

    func menuNeedsUpdate(_ m: NSMenu) {
        m.removeAllItems()
        func add(_ t: String, _ a: Selector, _ k: String = "") { let i = m.addItem(withTitle: t, action: a, keyEquivalent: k); i.target = self }
        add(terp.open ? ui("Stop Listening", "Arrêter l'écoute") : (terp.shortcut.map { ui("Talk (\($0))", "Parler (\($0))") } ?? ui("Talk", "Parler")), #selector(talk)); add(ui("Type…", "Écrire…"), #selector(type))
        if terp.open { add(terp.muted ? ui("Unmute", "Réactiver le micro") : ui("Mute", "Couper le micro"), #selector(mute)) }
        if terp.awaits { m.addItem(withTitle: ui("Microphone Open for “\(Wake.phrase)”", "Microphone ouvert pour « \(Wake.phrase) »"), action: nil, keyEquivalent: "") }
        if terp.prefs.wake { add(ui("Stop Waiting for “\(Wake.phrase)”", "Ne plus attendre « \(Wake.phrase) »"), #selector(unwake)) }
        if terp.phase == .holding {             // the way to answer with the keyboard alone
            func answer(_ title: String, _ action: Selector) {
                let item = m.addItem(withTitle: title, action: action, keyEquivalent: "")
                item.target = self
                item.representedObject = terp.questionID
            }
            m.addItem(.separator())
            var lines = [""]
            for w in terp.question.flat.split(separator: " ") { if lines.last!.count + w.count > 58 { lines.append("") }; lines[lines.count - 1] += (lines.last!.isEmpty ? "" : " ") + w }
            lines.prefix(12).forEach { m.addItem(withTitle: $0.cut(90), action: nil, keyEquivalent: "") }
            let german = terp.prefs.language == .de
            answer(german ? "Nein, lassen" : ui("No, Leave It", "Non, laissez"), #selector(no(_:)))
            // Nobody should agree to something that is not shown.
            if lines.count > 12 || lines.contains(where: { $0.count > 90 }) { add(german ? "Alles lesen und antworten …" : ui("Read All of It and Answer…", "Tout lire et répondre…"), #selector(home)) } else { answer(german ? "Ja, ausführen" : ui("Yes, Do It", "Oui, faites-le"), #selector(yes(_:))) }
            m.addItem(.separator())
        }
        if terp.busy || terp.speaking { add(ui("Stop What Terp Is Doing", "Arrêter ce que fait Terp"), #selector(stop)) }
        m.addItem(.separator())
        add(ui("Open TerpPilot", "Ouvrir TerpPilot"), #selector(home)); add(ui("Settings…", "Réglages…"), #selector(settings))
        m.addItem(.separator())
        m.addItem(withTitle: ui("Quit TerpPilot", "Quitter TerpPilot"), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
    }
    @objc private func talk() { terp.toggle() }
    @objc private func unwake() { terp.prefs.wake = false }
    @objc private func mute() { terp.mute() }
    @objc private func type() { terp.typing = true }
    @objc private func yes(_ sender: NSMenuItem) {
        if let asked = sender.representedObject as? UUID { terp.click(true, asked: asked) }
    }
    @objc private func no(_ sender: NSMenuItem) {
        if let asked = sender.representedObject as? UUID { terp.click(false, asked: asked) }
    }
    @objc private func stop() { terp.stop() }
    @objc private func home() { open("home") }
    @objc private func settings() { open("settings") }
}

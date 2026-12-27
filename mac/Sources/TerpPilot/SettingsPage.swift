import AppKit
import AVFoundation
import ServiceManagement
import SwiftUI
import TerpCore

private struct Line<Right: View>: View {
    var title: String, about = ""
    @ViewBuilder var right: Right
    var body: some View {
        HStack(alignment: .center, spacing: 18) {
            VStack(alignment: .leading, spacing: 3) {
                Text(title).font(.system(size: 15, weight: .medium))
                if !about.isEmpty { Text(about).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true) }
            }
            Spacer(minLength: 12)
            right
        }
    }
}

struct SettingsPage: View {
    private var shortcutHelp: String {
        guard terp.shortcutTaken else { return "Works in every app. Tap to talk, or hold it while you speak." }
        if let active = terp.shortcut { return "The selected shortcut is unavailable. \(active) still works." }
        return "The selected shortcut is unavailable. Click the microphone to talk, or choose a different shortcut."
    }
    private var unknownPen: Int? {
        guard let n = terp.prefs.penShortcut, !Shortcut.pens.indices.contains(n) else { return nil }
        return n
    }
    private var dictationHelp: String {
        let key = terp.penName
        if unknownPen != nil {
            return "Choose a new shortcut for dictation." + (key.isEmpty ? " The saved choice is unavailable." : " \(key) still works.")
        }
        if terp.penTaken {
            if !key.isEmpty { return "The selected shortcut is unavailable. \(key) still works." }
            let why = terp.prefs.penShortcut == nil ? "No shortcut is available." : "The selected shortcut is unavailable."
            return "\(why) Choose another key, retry, or say “start dictation” in a call."
        }
        if terp.prefs.penShortcut == nil, key != Shortcut.pens.first?.name {
            return "Hold \(key) until Dictating appears, speak, then let go. Retry after freeing ⌃⌥D to use it again."
        }
        return "Hold \(key) until Dictating appears, speak, then let go. Select text first to change it, for example “shorter”."
    }
    private var spoken: String {
        let t = terp.prefs.language
        if deaf { return "macOS cannot turn spoken \(t.english) into text on this Mac. You can still type it." }
        if t == .en || terp.prefs.buttonApprovals { return "What you speak with Terp, and what it answers in." }
        return "Say yes and no in \(t.english), and short commands too. Terp's own short lines and this window stay English."
    }
    @Bindable var terp: Assistant
    @State private var login = SMAppService.mainApp.status == .enabled
    @State private var voices: [AVSpeechSynthesisVoice] = []
    @State private var deaf = false                 // this Mac cannot hear the chosen language
    var body: some View {
        Page(title: "Settings") {
            Heading(text: "Brain").padding(.top, -26)
            BrainPicker(terp: terp)
            Heading(text: "Talking")
            Block {
                Line(title: "Shortcut", about: shortcutHelp) {
                    Button("Retry") { terp.retryShortcut() }.accessibilityLabel("Retry selected shortcut")
                    Picker("Shortcut", selection: $terp.prefs.shortcut) { ForEach(Shortcut.choices.indices, id: \.self) { Text(Shortcut.choices[$0].name).tag($0) } }.labelsHidden().fixedSize()
                }
                Line(title: "Language", about: spoken) {
                    Picker("Language", selection: $terp.prefs.language) { ForEach(Tongue.allCases, id: \.self) { Text($0.name).tag($0) } }.labelsHidden().fixedSize()
                }
                Line(title: "Dictation", about: dictationHelp) {
                    if unknownPen == nil {
                        Button("Retry") { terp.retryDictation() }.accessibilityLabel("Retry dictation shortcut")
                    }
                    Picker("Dictation shortcut", selection: $terp.prefs.penShortcut) {
                        if let unknownPen { Text("Unavailable").tag(Optional(unknownPen)).disabled(true) }
                        Text("Automatic").tag(Int?.none)
                        ForEach(Shortcut.pens.indices, id: \.self) { Text(Shortcut.pens[$0].name).tag(Optional($0)) }
                    }.labelsHidden().fixedSize()
                }
                Line(title: "Start with a phrase", about: "Say “\(Wake.phrase), open YouTube”, without a key. The microphone is then open all the time, and the bar and the menu bar show it. It is closed while the screen is locked and while the Mac sleeps, and Terp does not listen while it speaks. Voices become text on this Mac only. What does not follow the phrase is forgotten within seconds, never saved and never sent. Anybody near your Mac can say it, and it takes some battery.") {
                    Toggle("Start with a phrase", isOn: Binding(get: { terp.prefs.wake }, set: { on in terp.prefs.wake = on; if on, !terp.permits.mic { terp.permits.askMic() } })).labelsHidden().toggleStyle(Switch())
                }
                Line(title: "Require a click to approve", about: "A video or someone nearby can say “yes” when the microphone is on. Turn this on to approve only with the Yes button or menu item. You can still say “no” or “stop”.") {
                    Toggle("Require a click to approve", isOn: $terp.prefs.buttonApprovals).labelsHidden().toggleStyle(Switch())
                }
                Line(title: "Answer out loud", about: "The speaker button on the bar does the same.") { Toggle("Answer out loud", isOn: $terp.prefs.speaks).labelsHidden().toggleStyle(Switch()) }
                if terp.prefs.speaks {
                    Line(title: "Mac voice", about: voices.isEmpty ? "This Mac has no \(terp.prefs.language.english) voice yet. They are free in System Settings, Accessibility, Spoken Content." : "Previews use this Mac. This voice also handles approvals and takes over if the reply server is unavailable.") {
                        Picker("Voice", selection: Binding(get: { Voice.best(terp.prefs.voice, terp.prefs.language)?.identifier ?? "" }, set: { terp.prefs.voice = $0; terp.sample($0) })) {
                            ForEach(voices, id: \.identifier) { Text($0.name).tag($0.identifier) }
                        }.labelsHidden().fixedSize()
                    }
                    Line(title: "Voice speed", about: "Or say “speak faster”, “speak 20 percent slower”, or “set voice speed to 1.5”.") {
                        Picker("Voice speed", selection: Binding(
                            get: { terp.prefs.voiceSpeed },
                            set: { terp.prefs.voiceSpeed = $0; terp.sample(terp.prefs.voice, speed: $0) }
                        )) {
                            ForEach(Set(Voice.speeds + [terp.prefs.voiceSpeed]).sorted(), id: \.self) { Text(Voice.speedLabel($0)).tag($0) }
                        }.labelsHidden().fixedSize()
                    }
                }
            }
            Heading(text: "Hearing")
            SpeechServerSettings(terp: terp)
            Heading(text: "Spoken replies")
            Block {
                VStack(alignment: .leading, spacing: 10) {
                    Text("Your Mac speaks by default. If enabled, this server can receive the text of replies, reminders and anything you ask Terp to read aloud, including words from your windows. Reading a helper’s answer aloud can send it here even with “Answer out loud” off. Your Mac speaks approval prompts and their results locally.")
                        .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                    HStack {
                        Text("Reply server address").font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
                        Box(text: $terp.prefs.speechServer.ttsAddress, hint: "https://example.com/v1").accessibilityLabel("Reply server address")
                    }
                    // Only the address field survives an edit. A draft key or an old voice list belongs to one destination.
                    ReplyServerSettings(terp: terp, address: terp.prefs.speechServer.ttsAddress).id(terp.prefs.speechServer.ttsAddress)
                }
            }
            Heading(text: "On screen")
            Block {
                Line(title: "Show what Terp presses", about: "A pointer of its own glides to each control. Your mouse stays where it is.") { Toggle("Show what Terp presses", isOn: $terp.prefs.pointer).labelsHidden().toggleStyle(Switch()) }
                Line(title: "Keep the bar on screen", about: "Otherwise it shows up when you talk.") { Toggle("Keep the bar on screen", isOn: $terp.prefs.bar).labelsHidden().toggleStyle(Switch()) }
                Line(title: "Place of the bar", about: terp.prefs.spot == nil ? "Drag the bar anywhere on the screen. It stays there." : "Where you dragged it.") { if terp.prefs.spot != nil { Button("Put it back") { terp.prefs.spot = nil }.buttonStyle(Pill()) } }
                Line(title: "Show in recordings", about: "Off asks macOS to leave the bar and the pointer out of screen shares and recordings. Newer versions of macOS may show them all the same, so try it before you rely on it.") { Toggle("Show in recordings", isOn: $terp.prefs.recorded).labelsHidden().toggleStyle(Switch()) }
                Line(title: "Open at login") {
                    Toggle("Open at login", isOn: Binding(get: { login }, set: { on in try? on ? SMAppService.mainApp.register() : SMAppService.mainApp.unregister(); login = SMAppService.mainApp.status == .enabled; if on, SMAppService.mainApp.status == .requiresApproval { SMAppService.openSystemSettingsLoginItems() } })).labelsHidden().toggleStyle(Switch())
                }
            }
            Heading(text: "What Terp may do")
            Permissions(terp: terp, all: true)
            DoctorView(terp: terp)
            Heading(text: terp.prefs.language == .de ? "Lokale Anleitungen" : "Local skills")
            GuideSettings(terp: terp)
            Heading(text: terp.prefs.language == .de ? "MCP-Tools" : "MCP tools")
            MCPSettings(terp: terp)
            Heading(text: "Never look at")
            Privates(terp: terp)
            Heading(text: "Other agents")
            Agents(terp: terp)
            Text("Terp asks before it sends, posts, deletes, buys or allows something, and before it types into a terminal. That is decided by its code, not by a model, and it can't be turned off.")
                .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(3).padding(.top, 14).padding(.horizontal, 2)
        }
        .task(id: terp.prefs.language) {
            let t = terp.prefs.language
            voices = Voice.all(t); deaf = false
            let none = await Ears.locale(t) == nil
            if t == terp.prefs.language { deaf = none }
        }
        .onAppear { terp.permits.look(); login = SMAppService.mainApp.status == .enabled }
    }
}

private struct GuideSettings: View {
    @Bindable var terp: Assistant
    private var german: Bool { terp.prefs.language == .de }
    private var status: String {
        switch terp.guides {
        case .off: return german ? "Aus" : "Off"
        case .loading: return german ? "Wird geladen…" : "Loading…"
        case .empty: return german ? "Keine Anleitungen gefunden" : "No guides found"
        case .ready(let count): return german ? "\(count) geladen" : "\(count) loaded"
        }
    }
    private var sharing: String {
        guard terp.prefs.brain.supportsLocalTools else {
            return german
                ? "Apple Intelligence kann lokale Anleitungen weder suchen noch lesen. Wähle ein anderes Modell und lade die Anleitungen erneut. Deine Dateien bleiben erhalten."
                : "Apple Intelligence can’t search or read local guides. Choose another brain and load the guides to use them. Your files stay in place."
        }
        guard let destination = terp.prefs.skillDestination else {
            return german ? "Prüfe den Modellnamen unter „Brain“. Nutze bei einem Server den vollständigen Hostnamen, localhost oder eine IP-Adresse."
                : "Check the model name under Brain. For a server, use a full host name, localhost or an IP address."
        }
        return german
            ? "Laden erstellt eine lokale Liste für diese Sitzung. Vor jeder Übermittlung an \(destination) musst du klicken. Eine Suche teilt nur die passenden Namen, das Lesen teilt Name und Inhalt der Anleitung."
            : "Load builds a local list for this session. Each transfer to \(destination) requires your click. A search shares matching names only. Reading shares the guide’s name and contents."
    }
    var body: some View {
        Block {
            Line(title: status, about: sharing) {
                HStack(spacing: 8) {
                    if terp.guides != .off {
                        Button(german ? "Ausschalten" : "Disable") { terp.disableSkills() }.buttonStyle(Pill(tall: 30))
                    }
                    if case .loading = terp.guides {
                        ProgressView().controlSize(.small)
                    } else {
                        Button(terp.guides == .off ? (german ? "Laden" : "Load") : (german ? "Neu laden" : "Reload")) {
                            terp.reloadSkills()
                        }.buttonStyle(Pill(tall: 30)).disabled(!terp.canLoadSkills)
                    }
                }
            }
            VStack(alignment: .leading, spacing: 6) {
                Text(german ? "Lege hier pro Unterordner eine SKILL.md ab. Laden ist nur außerhalb eines Anrufs möglich, wenn Terp nichts ausführt."
                     : "Put one SKILL.md in each subfolder here. Load when Terp is idle and the call has ended.")
                    .font(.system(size: 13)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
                Text(terp.skillsFolder.path).font(.system(size: 12.5, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

/// Local stdio MCP servers that Terp itself can call while working.
struct MCPSettings: View {
    @Bindable var terp: Assistant
    private var german: Bool { terp.prefs.language == .de }
    private var guidance: String? {
        switch terp.mcpFile {
        case .unread, .missing:
            return german
                ? "Lege hier eine mcp.json mit vertrauenswürdigen lokalen Servern und erlaubten Tools an. Keine Schlüssel oder Passwörter eintragen. Erst „Neu laden“ liest die Datei. Es startet kein Programm."
                : "Create mcp.json here with trusted local servers and the tools you allow. Leave out keys and passwords. Reload reads the file without starting any programs."
        case .invalid:
            return german ? "Die Datei konnte nicht geladen werden. Prüfe den vollständigen Programmpfad und die Tool-Liste. Alle Server sind aus."
                : "Couldn’t load the file. Check the absolute program path and tool list. All servers are off."
        case .loaded:
            if terp.mcpSession.servers.isEmpty { return german ? "Keine Server eingetragen." : "No servers listed." }
            guard terp.prefs.brain.supportsLocalTools else { return nil }
            if !terp.canStartMCP { return german ? "Beende den Anruf und warte, bis Terp fertig ist, bevor du einen Server startest." : "End the call and wait for Terp to finish before starting a server." }
            return german ? "Server stoppen beim Wechsel zu Apple Intelligence, beim Sperren, im Ruhezustand, beim Neuladen oder Beenden. Terp fragt vor jedem Tool-Aufruf."
                : "Servers stop when you switch to Apple Intelligence, lock, sleep, reload or quit. Terp asks before each tool call."
        }
    }

    private func status(_ server: MCPServerConfig) -> String {
        guard server.enabled else { return german ? "Aus" : "Off" }
        let value = terp.mcpStatus[server.name] ?? "Starting…"
        switch value {
        case "Starting…": return german ? "Startet…" : value
        case "No matching tools": return german ? "Keine passenden Tools" : value
        case "Stopped", "Off": return german ? "Gestoppt" : "Stopped"
        case "Could not connect": return german ? "Verbindung fehlgeschlagen" : value
        default:
            if let count = Int(value.prefix(while: \.isNumber)), value == "\(count) tools ready" {
                return german ? "\(count) Tools bereit" : value
            }
            return german ? "Nicht verfügbar" : "Unavailable"
        }
    }

    var body: some View {
        let session = terp.mcpSession
        Block {
            if !terp.prefs.brain.supportsLocalTools {
                Text(german
                     ? "Apple Intelligence kann keine MCP-Tools aufrufen. Wähle ein anderes Modell, um einen Server zu starten. Die Konfiguration bleibt erhalten."
                     : "Apple Intelligence can’t call MCP tools. Choose another brain to start a server. Your configuration stays saved.")
                    .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            }
            ForEach(session.servers) { s in
                Line(title: s.name, about: status(s)) {
                    if s.enabled {
                        Button(german ? "Stoppen" : "Stop") { terp.stopMCP(s, from: session.revision) }.buttonStyle(Pill(tall: 30))
                    } else {
                        Button(german ? "Prüfen…" : "Review…") { terp.reviewMCP(s, from: session.revision) }
                            .buttonStyle(Pill(tall: 30)).disabled(!terp.canStartMCP)
                    }
                }
            }.id(session.revision)
            VStack(alignment: .leading, spacing: 9) {
                if let guidance {
                    Text(guidance).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                }
                Text(terp.mcpConfigURL.path).font(.system(size: 12.5, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 8) {
                    Button(german ? "Neu laden" : "Reload") { terp.reloadMCP() }.buttonStyle(Pill())
                    if terp.mcpFile == .loaded || terp.mcpFile == .invalid {
                        Button(german ? "Im Finder zeigen" : "Show in Finder") {
                            NSWorkspace.shared.activateFileViewerSelecting([terp.mcpConfigURL])
                        }.buttonStyle(Pill())
                    }
                }
            }
        }
    }

    /// Display literal JSON, not a shell command or an abbreviated preview.
    static func details(_ server: MCPServerConfig) -> String? {
        let allowed = server.tools.filter { server.allowWrite || server.readOnly.contains($0) }
        let fields: [String: Any] = ["name": server.name, "command": server.command, "args": server.args, "tools": allowed]
        guard !allowed.isEmpty, let data = try? JSONSerialization.data(withJSONObject: fields, options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]) else { return nil }
        return String(decoding: data, as: UTF8.self)
    }

    static func confirmation(_ server: MCPServerConfig, german: Bool) -> NSAlert? {
        guard let details = details(server) else { return nil }
        let alert = NSAlert()
        alert.alertStyle = .warning
        alert.messageText = german ? "„\(server.name)“ für diese Sitzung starten?" : "Start “\(server.name)” for this session?"
        alert.informativeText = german
            ? "Dieses Programm läuft sofort mit deinen Benutzerrechten. Starte es nur, wenn du dem Programm und allen Argumenten vertraust. Die Liste begrenzt nur Terps Aufrufe. Das Modell erhält die Tool-Beschreibungen, Eingabeschemata und Ergebnisse. Jeder Aufruf braucht deine Bestätigung per Klick."
            : "This program runs immediately with your user permissions. Only start it if you trust the program and all arguments. The tool list limits only what Terp can request. The model receives tool descriptions, input schemas and results. Every call needs your click."
        let scroll = NSTextView.scrollableTextView()
        scroll.frame = NSRect(x: 0, y: 0, width: 460, height: 200)
        guard let text = scroll.documentView as? NSTextView else { return nil }
        text.isRichText = false; text.isEditable = false
        text.font = .monospacedSystemFont(ofSize: 12.5, weight: .regular)
        text.string = details
        alert.accessoryView = scroll
        alert.addButton(withTitle: german ? "Abbrechen" : "Cancel").keyEquivalent = "\r"
        alert.addButton(withTitle: german ? "Server starten" : "Start server").keyEquivalent = ""
        return alert
    }
}

/// Claude Code, Codex and the like may ask Terp for something. Off until the user switches it on, here and nowhere else.
struct Agents: View {
    @Bindable var terp: Assistant
    @State private var copied = false
    private let about = "Programs such as Claude Code and Codex can then read your windows and give Terp goals to work on. You let each one in, the bar shows what it does, and Terp asks you, not them, before anything that needs a yes. What they read, most of them send to their own model. Windows you keep private stay private."
    var body: some View {
        Block {
            Line(title: "Let other agents use this Mac", about: about) { Toggle("Let other agents use this Mac", isOn: $terp.prefs.outside).labelsHidden().toggleStyle(Switch()) }
            if terp.prefs.outside {
                VStack(alignment: .leading, spacing: 9) {
                    Text("For Claude Code, paste this into a terminal once. Other programs that speak MCP start the same command.").font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                    HStack(spacing: 8) {
                        Text(terp.gateLine).font(.system(size: 12.5, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 8)
                        Button(copied ? "Copied" : "Copy") { NSPasteboard.general.clearContents(); copied = NSPasteboard.general.setString(terp.gateLine, forType: .string) }.buttonStyle(Pill())
                    }
                }
            }
            if FileManager.default.fileExists(atPath: terp.gateBook.path) {
                Line(title: "What they asked for", about: "Who, what and when. What was on the screen is not in it.") { Button("Show") { _ = NSWorkspace.shared.open(terp.gateBook) }.buttonStyle(Pill()) }
            }
        }
    }
}

/// Optional local or LAN OpenAI-compatible speech recognition server (Whisper, Parakeet, etc.), with automatic Apple fallback.
struct SpeechServerSettings: View {
    @Bindable var terp: Assistant
    @State private var key = ""
    @State private var finding = false
    @State private var testing = false
    @State private var pending: Task<Void, Never>?
    @State private var models: [String] = []
    @State private var note: (ok: Bool, text: String)?

    private var keyName: String { Keychain.speechServer(terp.prefs.speechServer.address) }

    private var secret: Binding<String> {
        let slot = keyName
        return Binding(get: { key }, set: { value in
            guard slot == keyName else { return }
            invalidate()
            guard Keychain.set(slot, value.trimmingCharacters(in: .whitespacesAndNewlines)) else {
                note = (false, "The key could not be saved. The previous key is still in use.")
                return
            }
            key = value
            terp.applySpeechServer()
        })
    }

    private func invalidate() {
        pending?.cancel(); pending = nil
        finding = false; testing = false; models = []; note = nil
    }

    var body: some View {
        Block {
            Line(
                title: "Use your own speech server",
                about: "Apple transcribes speech on this Mac by default. Turn this on to send audio to an OpenAI-compatible speech server. Apple handles spoken approvals on this Mac."
            ) {
                Toggle("Use your own speech server", isOn: $terp.prefs.speechServer.enabled).labelsHidden().toggleStyle(Switch())
            }
            if terp.prefs.speechServer.enabled {
                VStack(alignment: .leading, spacing: 10) {
                    field("Address", $terp.prefs.speechServer.address, "http://127.0.0.1:8000/v1")
                    HStack(spacing: 8) {
                        field("Model", $terp.prefs.speechServer.model, "whisper-1 or parakeet")
                        Button(finding ? "Looking" : "Find", action: discover).buttonStyle(Pill()).disabled(finding || testing)
                        Button(testing ? "Trying" : "Try", action: testServer).buttonStyle(Pill()).disabled(testing || finding)
                    }
                    if !models.isEmpty {
                        HStack(spacing: 6) {
                            Text("Found").font(.system(size: 13)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading)
                            Menu(terp.prefs.speechServer.model.isEmpty ? models[0] : terp.prefs.speechServer.model) {
                                ForEach(models, id: \.self) { m in Button(m) { terp.prefs.speechServer.model = m } }
                            }.menuStyle(.button).buttonStyle(Pill()).fixedSize()
                            Spacer(minLength: 0)
                        }
                    }
                    HStack {
                        Text("Key, if it needs one").font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
                        Box(text: secret, hint: "Optional", secret: true).accessibilityLabel("Speech server key")
                    }
                    if let note {
                        Text(note.text).font(.system(size: 13)).foregroundStyle(note.ok ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true)
                    }
                    Text("Use HTTPS to protect your audio. A key requires HTTPS unless the server runs on this Mac. Changing transcription settings switches the rest of this call to Apple. The new server starts on your next call.")
                        .font(.system(size: 12.5)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                }
                .padding(.top, 2)
            }
        }
        .onAppear { key = Keychain.get(keyName) }
        .onChange(of: terp.prefs.speechServer.address) { _, _ in invalidate(); key = Keychain.get(keyName) }
        .onChange(of: terp.prefs.speechServer.enabled) { _, _ in invalidate() }
        .onDisappear { invalidate() }
    }

    private func field(_ t: String, _ v: Binding<String>, _ hint: String) -> some View {
        HStack {
            Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
            Box(text: v, hint: hint).accessibilityLabel(t)
        }
    }

    private func discover() {
        finding = true; note = nil; models = []
        let address = terp.prefs.speechServer.address
        let apiKey = Keychain.get(Keychain.speechServer(address))
        pending = Task {
            let result: Result<[String], Error>
            do {
                try Task.checkCancellation()
                result = .success(try await SpeechServer.discoverModels(address: address, apiKey: apiKey))
            } catch { result = .failure(error) }
            guard !Task.isCancelled, terp.prefs.speechServer.address == address else { return }
            finding = false; pending = nil
            switch result {
            case .success(let found):
                models = found
                if terp.prefs.speechServer.model.isEmpty, let first = found.first {
                    terp.prefs.speechServer.model = first
                }
                note = (true, found.isEmpty ? "Connected. Enter the model name if your server needs one." : "Found \(found.count) model\(found.count == 1 ? "" : "s").")
            case .failure(let error):
                note = (false, (error as? Down)?.description ?? "The speech server could not be reached.")
            }
        }
    }

    private func testServer() {
        testing = true; note = nil
        let cfg = terp.prefs.speechServer.transcription
        let apiKey = Keychain.get(Keychain.speechServer(cfg.address))
        pending = Task {
            let result: (ok: Bool, text: String)
            do {
                try Task.checkCancellation()
                let ms = try await SpeechServer.test(config: cfg, apiKey: apiKey)
                result = (true, "It works (\(ms) ms).")
            } catch {
                result = (false, (error as? Down)?.description ?? "The speech server could not be reached.")
            }
            guard !Task.isCancelled else { return }
            testing = false; pending = nil
            if cfg == terp.prefs.speechServer.transcription { note = result }
        }
    }

}

private struct ReplyServerSettings: View {
    @Bindable var terp: Assistant
    let address: String
    @State private var key = ""
    @State private var saved: Bool?
    @State private var voices: [String] = []
    @State private var pending: Task<Void, Never>?
    @State private var note: String?

    private var current: Bool { address == terp.prefs.speechServer.ttsAddress }
    private var enabled: Bool { current && terp.prefs.speechServer.ttsEnabled }
    private var destination: URL? { try? SpeechServer.validatedVoiceURL(address) }
    private var slot: String { Keychain.speechVoice(address.trimmingCharacters(in: .whitespacesAndNewlines)) }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if destination != nil {
                HStack {
                    label("Reply server key")
                    Box(text: $key, hint: saved == true ? "Saved in your Keychain" : "Optional, separate from hearing", secret: true)
                        .accessibilityLabel("Reply server key")
                    Button(saved == true && key.isEmpty ? "Remove" : "Save", action: saveKey)
                        .buttonStyle(Pill()).disabled(saved == nil || (key.isEmpty && saved != true))
                }
                HStack {
                    label("Voice model")
                    Box(text: $terp.prefs.speechServer.ttsModel, hint: "Optional, e.g. tts-1").accessibilityLabel("Voice model")
                }
                HStack {
                    label("Server voice")
                    Box(text: $terp.prefs.speechServer.ttsVoice, hint: "Default is alloy").accessibilityLabel("Server voice")
                    if enabled {
                        Button(pending == nil ? "Find voices" : "Looking", action: discover)
                            .buttonStyle(Pill()).disabled(pending != nil || !key.isEmpty || saved == nil)
                        if !voices.isEmpty {
                            Menu("Choose") {
                                ForEach(voices, id: \.self) { name in
                                    Button(name) {
                                        guard enabled, voices.contains(name) else { return }
                                        terp.prefs.speechServer.ttsVoice = name
                                    }
                                }
                            }.menuStyle(.button).buttonStyle(Pill()).fixedSize()
                        }
                    }
                }
            }
            if let note { Text(note).font(.system(size: 13)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true) }
            Line(title: "Use this server for spoken replies", about: destination?.absoluteString ?? "Enter an HTTPS address or a server on this Mac. Changing the address turns this off.") {
                Toggle("Use this server for spoken replies", isOn: Binding(get: { enabled }, set: { on in
                    guard current, !on || (destination != nil && key.isEmpty && saved != nil) else { return }
                    invalidate()
                    terp.prefs.speechServer.ttsEnabled = on
                })).labelsHidden().toggleStyle(Switch()).disabled(!enabled && (destination == nil || !key.isEmpty || saved == nil))
            }
        }
        .task {
            guard destination != nil else { return }
            try? await Task.sleep(for: .milliseconds(200))
            guard current, !Task.isCancelled else { return }
            let name = slot
            let haveKey = await Task.detached { !Keychain.get(name).isEmpty }.value
            guard current, !Task.isCancelled else { return }
            saved = haveKey
        }
        .onChange(of: key) { invalidate() }
        .onDisappear { invalidate() }
    }

    private func label(_ title: String) -> some View {
        Text(title).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
    }

    private func invalidate() {
        pending?.cancel(); pending = nil; voices = []; note = nil
    }

    private func saveKey() {
        guard current, destination != nil, saved != nil else { return }
        invalidate()
        let value = key.trimmingCharacters(in: .whitespacesAndNewlines)
        guard key.isEmpty || !value.isEmpty, value.rangeOfCharacter(from: .controlCharacters) == nil else {
            note = "Check the reply server key."
            return
        }
        guard Keychain.set(slot, value) else {
            note = "The Keychain could not be changed. The previous key is still in use."
            return
        }
        key = ""; saved = !value.isEmpty
        terp.applySpeechServer()
    }

    private func discover() {
        guard enabled, destination != nil, key.isEmpty, pending == nil else { return }
        invalidate()
        let name = slot
        pending = Task {
            defer { if !Task.isCancelled { pending = nil } }
            let apiKey = await Task.detached { Keychain.get(name) }.value
            guard enabled, !Task.isCancelled else { return }
            do {
                let found = try await SpeechServer.discoverVoices(address: address, apiKey: apiKey)
                guard enabled, !Task.isCancelled else { return }
                voices = found
                if found.isEmpty { note = "No voices listed. Enter the voice name manually." }
            } catch {
                guard enabled, !Task.isCancelled else { return }
                note = "Could not list voices. Check the reply server address and key, or enter a voice name manually."
            }
        }
    }
}

/// Apps and sites that Terp stays out of.
struct Privates: View {
    var terp: Assistant
    @State private var name = ""
    @State private var wrong: String?
    private func add() { guard !name.trimmingCharacters(in: .whitespaces).isEmpty else { return }; wrong = terp.neverLook(at: name); if wrong == nil { name = "" } }
    var body: some View {
        Block {
            ForEach(terp.privates) { s in
                Line(title: s.name, about: s.bundle != nil ? "The app" + (s.bundle!.hasPrefix("com.apple.") ? "" : " and its site") : s.name.contains(".") ? "This site" : "Every window and page with this in its name") {
                    Button("Allow again") { terp.look(at: s) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Look at \(s.name) again")
                }
            }
            VStack(alignment: .leading, spacing: 9) {
                HStack(spacing: 8) {
                    Box(text: $name, hint: "An app, a site or a name").accessibilityLabel("An app, a site or a name to stay out of").onSubmit(add)
                    Button("Add", action: add).buttonStyle(Pill()).disabled(name.trimmingCharacters(in: .whitespaces).isEmpty)
                }
                Text(wrong ?? "Or say “never look at Chase”. Terp then reads, pictures and presses nothing there. Password managers are always left alone, also their pages in a browser.").font(.system(size: 13)).foregroundStyle(wrong == nil ? Look.dim : Look.red).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

struct HandsRecovery: View {
    let recovery: HandsPane.Recovery
    var body: some View {
        if let app = recovery.app {
            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 4) {
                    if let hint = recovery.hint { Text(hint).lineSpacing(2).fixedSize(horizontal: false, vertical: true) }
                    Text(verbatim: "Running: \(app.path)").lineLimit(1).truncationMode(.middle).textSelection(.enabled).help(app.path)
                }
                .font(.system(size: 12.5)).foregroundStyle(Look.dim)
                Spacer(minLength: 8)
                Button("Show app") { NSWorkspace.shared.activateFileViewerSelecting([app]) }.buttonStyle(Pill(tall: 28)).help("Show this copy in Finder")
            }
        }
    }
}

struct Permissions: View {
    @Bindable var terp: Assistant
    var all = false
    private var handsHelp: String {
        terp.permits.recovery.install ?? HandsPane.help(terp.permits.appName, bundled: terp.permits.isAppBundle, terp.permits.reach)
    }
    var body: some View {
        Block {
            VStack(alignment: .leading, spacing: 10) {
                row(HandsPane.name, handsHelp, terp.permits.reach == .all, label: terp.permits.handsLabel) { terp.permits.askHands() }
                HandsRecovery(recovery: terp.permits.recovery)
            }
            let capture = terp.prefs.wake ? "Open while you talk to Terp, and to wait for “\(Wake.phrase)”. The wake phrase stays on this Mac." : "Open only while you talk to Terp."
            row("Microphone", capture + " Apple transcribes locally unless you choose a speech server.", terp.permits.mic) { terp.permits.askMic() }
            if all {
                Line(title: "Pictures of windows", about: terp.prefs.brain == .apple ? "For games, drawings and apps without readable buttons. The brain on this Mac gets only the words in them." : "For games, drawings and apps without readable buttons. The picture goes to the brain you chose.") {
                    if terp.prefs.pictures && !terp.permits.picture { Button("Allow") { terp.permits.askPicture() }.buttonStyle(Pill()) }
                    Toggle("Pictures of windows", isOn: $terp.prefs.pictures).labelsHidden().toggleStyle(Switch())
                }
            }
        }
    }
    private func row(_ t: String, _ about: String, _ on: Bool, label: String = "Allow", _ ask: @escaping () -> Void) -> some View {
        Line(title: t, about: about) {
            if on { Label("Allowed", systemImage: "checkmark").font(.system(size: 13.5, weight: .medium)).foregroundStyle(Look.lime).frame(height: 34) } else { Button(label, action: ask).buttonStyle(Pill(kind: .main)) }
        }
    }
}

/// Keep a list attached to the address that answered, including when Find
/// fills in /v1 and SwiftUI reports that change on the next update.
struct ServerModels {
    let address: String, model: String, names: [String]

    static func current(_ asked: Preferences, _ now: Preferences) -> Bool {
        now.brain == .server && asked.brain == .server &&
            now.serverAddress == asked.serverAddress && now.serverModel == asked.serverModel
    }

    init(_ found: (address: String, names: [String]), for asked: Preferences) throws {
        // The key is already scoped to the origin. Discovery cannot move it.
        guard Keychain.server(found.address) == Keychain.server(asked.serverAddress) else {
            throw Down("The server address changed. Check the address and try again.")
        }
        let base = try WebBrain.serverBase(asked.serverAddress)
        address = found.address == base ? asked.serverAddress : found.address
        names = found.names
        model = names.contains(asked.serverModel) ? asked.serverModel : (names.first ?? asked.serverModel)
    }

    func at(_ address: String) -> Self? { address == self.address ? self : nil }
}

/// A retry can see a different external account, even for the same provider.
/// The previous check's model names must expire with its sign-in result.
struct AccountStatus {
    let check: DoctorMac.AccountCheck
    var signed: Doctor.Sign?
    private(set) var gemini: [(id: String, title: String)] = []

    init(_ check: DoctorMac.AccountCheck) { self.check = check }

    var offersModels: Bool { check.provider == .antigravity && signed == .yes }

    mutating func receive(_ models: [(id: String, title: String)], from source: DoctorMac.AccountCheck) {
        guard source == check, offersModels else { return }
        gemini = models
    }
}

struct BrainPicker: View {
    @Bindable var terp: Assistant
    var short = false
    @State private var offered: ServerModels?
    @State private var key = ""
    @State private var saved = false
    @State private var testing = false
    @State private var result: (Bool, String)?
    @State private var account: AccountStatus?
    @State private var accountTask: Task<Void, Never>?
    private var signed: Doctor.Sign? { account?.signed }
    private var slot: String { terp.prefs.brain == .anthropic ? "anthropic" : Keychain.server(terp.prefs.serverAddress) }
    private var kinds: [BrainKind] { short ? BrainKind.allCases.filter { $0 != .anthropic } : BrainKind.allCases }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if short {
                ScrollView { choices }.scrollBounceBehavior(.basedOnSize)
            } else { choices }
            if let check = currentCheck { accountRow(check) }
            if !short { details } else if terp.prefs.brain == .server { mine }
        }
        .onChange(of: terp.prefs.serverAddress) { old, new in
            if Keychain.server(old) != Keychain.server(new) { key = "" }
            offered = offered?.at(new)
            if offered == nil { result = nil }
        }
        .onChange(of: terp.prefs.serverModel) { _, new in if offered?.model != new { result = nil } }
        .onChange(of: terp.prefs.brain) {
            offered = nil; key = ""; result = nil
            if account?.check.provider != terp.prefs.brain.account { checkAccount() }
        }
        .onChange(of: terp.prefs.claudeModel) { result = nil }
        .onChange(of: terp.prefs.chatgptModel) { result = nil }
        .onAppear { checkAccount() }
        .onDisappear { cancelAccountCheck() }
        // Not at every letter, and not while the window waits for it: the Keychain can take its time.
        .task(id: slot) {
            saved = false; let s = slot
            try? await Task.sleep(for: .milliseconds(200)); if Task.isCancelled { return }
            let have = await Task.detached { !Keychain.get(s).isEmpty }.value
            if s == slot { saved = have }
        }
    }

    private var choices: some View { Block { ForEach(kinds) { k in choice(k) } } }

    private func choice(_ k: BrainKind) -> some View {
        let on = terp.prefs.brain == k, no = k.missing
        return Button {
            guard terp.prefs.brain != k else { return }
            terp.prefs.brain = k
            checkAccount()      // invalidate immediately, even if SwiftUI combines two changes
        } label: {
            HStack(alignment: .top, spacing: 13) {
                ZStack { Circle().strokeBorder(on ? Look.lime : Look.off, lineWidth: 1.5); if on { Circle().fill(Look.lime).padding(4.5) } }.frame(width: 18, height: 18).padding(.top, 1)
                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 8) { Text(k.title).font(.system(size: 15, weight: .medium)); if k.staysHere { Label("Private", systemImage: "lock.fill").font(.system(size: 11.5, weight: .medium)).foregroundStyle(Look.lime) } }
                    Text(no ?? k.about).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
            }.contentShape(.rect)
        }
        .buttonStyle(.plain).disabled(no != nil).opacity(no == nil ? 1 : 0.5).accessibilityAddTraits(on ? .isSelected : [])
    }

    private var currentCheck: DoctorMac.AccountCheck? {
        guard let request = account?.check, request.provider == terp.prefs.brain.account else { return nil }
        return request
    }

    private func cancelAccountCheck() {
        accountTask?.cancel(); accountTask = nil
        account = nil
    }

    private func checkAccount(signIn: Bool = false) {
        cancelAccountCheck()
        let k = terp.prefs.brain
        guard let provider = k.account, k.missing == nil else { return }
        let check = DoctorMac.AccountCheck(provider, signIn: signIn)
        account = AccountStatus(check); result = nil
        accountTask = Task { @MainActor in
            let answer = await check.read(current: { currentCheck })
            guard let answer, !Task.isCancelled, currentCheck == check else { return }
            account?.signed = answer
            if check.signing { terp.renew() }
            if !short, account?.offersModels == true {
                let models = await AntigravityBrain.models()
                guard !Task.isCancelled, currentCheck == check else { return }
                account?.receive(models, from: check)
            }
        }
    }

    private func accountRow(_ check: DoctorMac.AccountCheck) -> some View {
        let provider = check.provider
        return HStack(spacing: 10) {
            VStack(alignment: .leading, spacing: 3) {
                if let signed {
                    Text(provider.message(signed))
                    if provider == .chatgpt, signed != .yes {
                        Link("Terminal instructions", destination: URL(string: "https://github.com/OnlyTerp/TerpPilot/blob/main/mac/docs/PROBLEMS.md#the-brain")!)
                    }
                } else {
                    Text(check.signing ? "Finish signing in to \(provider.name) in your browser." : "Checking \(provider.name) sign-in…")
                }
            }.font(.system(size: 13.5)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            if let signed {
                Button("Check again") {
                    if check == currentCheck { checkAccount() }
                }.buttonStyle(Pill()).disabled(testing)
                if signed != .yes, provider.login != nil {
                    Button("Sign in") {
                        if check == currentCheck { checkAccount(signIn: true) }
                    }.buttonStyle(Pill(kind: .main)).disabled(testing)
                }
            }
        }
    }
    /// A model from the list the plan offers, or by name while there is no list.
    @ViewBuilder private func pick(_ t: String, _ v: Binding<String>, _ hint: String) -> some View {
        if let check = currentCheck, let gemini = account?.gemini, !gemini.isEmpty {
            HStack {
                Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
                Menu(gemini.first { $0.id == v.wrappedValue }?.title ?? v.wrappedValue) {
                    ForEach(gemini, id: \.id) { m in
                        Button(m.title) { if check == currentCheck { v.wrappedValue = m.id } }
                    }
                }.menuStyle(.button).buttonStyle(Pill()).fixedSize().accessibilityLabel(t)
                Spacer(minLength: 0)
            }
        } else { field(t, v, hint) }
    }

    @ViewBuilder private var details: some View {
        let k = terp.prefs.brain
        VStack(alignment: .leading, spacing: 10) {
            switch k {
            case .apple: EmptyView()
            case .chatgpt: field("Model", $terp.prefs.chatgptModel, "Best available")
            case .claude, .anthropic:
                if k == .anthropic { secret("Key") }
                field("Model for steps", $terp.prefs.claudeModel, "claude-sonnet-5-6"); field("Model for hard questions", $terp.prefs.thinkerModel, "claude-opus-5-6")
            case .antigravity: pick("Model for steps", $terp.prefs.geminiModel, "gemini-4-hydrogen-low"); pick("Model for hard questions", $terp.prefs.geminiThinker, "gemini-4-neon-medium")
            case .server:
                field("Address", $terp.prefs.serverAddress, "http://127.0.0.1:11434/v1"); HStack(spacing: 8) { field("Model", $terp.prefs.serverModel, "Name of the model"); find }; secret("Key, if it needs one")
                Toggle("It can look at pictures", isOn: $terp.prefs.serverSees).font(.system(size: 13.5))
                Toggle("Let it think before each step (slower, and better for some small models)", isOn: $terp.prefs.serverThinks).font(.system(size: 13.5))
            }
            HStack(spacing: 12) {
                Button(testing ? "Trying" : k == .claude ? "Try steps model" : "Try this brain") {
                    let asked = terp.prefs, check = currentCheck
                    testing = true; result = nil
                    Task {
                        defer { testing = false }
                        guard !Task.isCancelled, check == currentCheck, k == terp.prefs.brain, asked.sameBrain(as: terp.prefs) else { return }
                        let no = await terp.test()
                        guard !Task.isCancelled, check == currentCheck, k == terp.prefs.brain, asked.claudeModel == terp.prefs.claudeModel, asked.chatgptModel == terp.prefs.chatgptModel,
                              k != .server || ServerModels.current(asked, terp.prefs) else { return }
                        result = (no == nil, no ?? (k == .claude ? "The steps model answered." : "It works."))
                    }
                }.buttonStyle(Pill()).disabled(testing || ((k == .claude || k == .chatgpt) && (signed == nil || signed == .key || signed == .no)))
                if let result { Text(result.1).font(.system(size: 13.5)).foregroundStyle(result.0 ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true) }
            }
        }.padding(.top, 2)
    }
    /// The same on the welcome screen, in one row.
    private var mine: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) { Box(text: $terp.prefs.serverAddress, hint: "http://127.0.0.1:11434/v1").frame(width: 215).accessibilityLabel("Address"); Box(text: $terp.prefs.serverModel, hint: "Name of the model").accessibilityLabel("Model"); find }
            if let result { Text(result.1).font(.system(size: 13)).foregroundStyle(result.0 ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true) }
        }
    }
    /// Asks the server what it has. One model is filled in, several can be picked from.
    @ViewBuilder private var find: some View {
        if let list = offered?.at(terp.prefs.serverAddress), list.names.count > 1 {
            Menu("Choose") {
                ForEach(list.names, id: \.self) { n in
                    Button(n) {
                        guard terp.prefs.brain == .server, terp.prefs.serverAddress == list.address else { return }
                        result = nil; terp.prefs.serverModel = n
                    }
                }
                Divider()
                Button("Look again") { offered = nil; result = nil }
            }.menuStyle(.button).buttonStyle(Pill()).fixedSize()
        } else {
            Button(testing ? "Looking" : "Find models") {
                testing = true; result = nil
                let asked = terp.prefs
                Task {
                    defer { testing = false }
                    do {
                        let found = try await WebBrain.models(address: asked.serverAddress, key: Keychain.get(Keychain.server(asked.serverAddress)))
                        guard !Task.isCancelled, ServerModels.current(asked, terp.prefs) else { return }
                        let list = try ServerModels(found, for: asked), names = list.names
                        var updated = terp.prefs
                        updated.serverAddress = list.address; updated.serverModel = list.model
                        offered = list; terp.prefs = updated
                        result = names.isEmpty ? (false, "The server answers but has no model yet.") : (true, names.count == 1 ? "Found it." : "Found \(names.count) models.")
                    } catch {
                        guard !Task.isCancelled, ServerModels.current(asked, terp.prefs) else { return }
                        result = (false, (error as? Down)?.description ?? "That did not work.")
                    }
                }
            }.buttonStyle(Pill()).disabled(testing)
        }
    }
    private func field(_ t: String, _ v: Binding<String>, _ hint: String) -> some View { HStack { Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true); Box(text: v, hint: hint).accessibilityLabel(t) } }
    private func secret(_ t: String) -> some View {
        HStack {
            Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
            Box(text: $key, hint: saved ? "Saved in your Keychain" : "Paste it here", secret: true).accessibilityLabel(t)
            Button(saved && key.isEmpty ? "Remove" : "Save") {
                let k = key.trimmingCharacters(in: .whitespacesAndNewlines)
                if k.isEmpty && !key.isEmpty { key = ""; return }
                let s = slot            // macOS may ask about the old entry first, and the window goes on meanwhile
                Task {
                    let done = await Task.detached { Keychain.set(s, k) }.value
                    if done { if s == slot { saved = !k.isEmpty; key = "" }; terp.renew() } else { result = (false, "macOS did not let me change the Keychain.") }
                }
            }.buttonStyle(Pill()).disabled(key.isEmpty && !saved)
        }
    }
}

// MARK: the first start

struct Welcome: View {
    @Bindable var terp: Assistant
    @State var step = 0
    var body: some View {
        VStack(spacing: 0) {
            Field(levels: terp.levels, mood: step == 0 || step == 3 ? .on : .off, speaking: step == 0 || step == 3).frame(height: step == 0 ? 270 : step == 3 ? 220 : step == 2 ? (terp.prefs.brain == .server ? 24 : 96) : 130).opacity(step == 2 && terp.prefs.brain == .server ? 0 : 1).padding(.top, step == 0 ? 44 : 30).padding(.horizontal, 60)
            VStack(spacing: 24) {
                switch step {
                case 0: title("Talk to your Mac.\nIt does the rest.", "Terp presses the real buttons in the apps you already have open, in the background, without touching your mouse.")
                case 1: title("Two things to allow", "macOS needs your okay for each. You can take it back at any time."); Permissions(terp: terp).frame(width: 540)
                case 2: title("Who does the thinking?", "Short commands never need it. For longer ones, choose where the text of your window may go."); BrainPicker(terp: terp, short: true).frame(width: 540)
                default:
                    if let shortcut = terp.shortcut {
                        title("Tap this and talk", "It works in every app. Say “open Calculator”, or “set a timer for ten minutes”. Say “stop” to end anything.")
                        Key(text: shortcut).scaleEffect(1.9).padding(.vertical, 18)
                    } else {
                        title("The talk shortcut is unavailable", "After setup, click the microphone or type a request. You can choose a different shortcut in Settings.")
                        Button("Retry shortcut") { terp.retryShortcut() }.buttonStyle(Pill(tall: 42))
                    }
                }
            }.padding(.top, step == 0 ? 20 : 8).id(step).transition(.opacity)
            Spacer(minLength: 16)
            HStack {
                if step > 0 { Button("Back") { withAnimation(Look.ease) { step -= 1 } }.buttonStyle(Pill(tall: 42)) }
                if step > 0 { Spacer() }
                Button(step == 0 ? "Get started" : step == 3 ? "Done" : step == 1 && !terp.permits.enough ? "Skip for now" : "Continue") { if step == 3 { withAnimation(Look.ease) { terp.prefs.ready = true } } else { withAnimation(Look.ease) { step += 1 } } }
                    .buttonStyle(Pill(kind: step == 1 && !terp.permits.enough ? .quiet : .main, tall: 42)).keyboardShortcut(.defaultAction).disabled(step == 2 && terp.prefs.brain.missing != nil)
            }.frame(width: 540).padding(.bottom, 40)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
    private func title(_ t: String, _ sub: String) -> some View {
        VStack(spacing: 12) {
            Text(t).font(.wide(step == 0 ? 38 : 28)).multilineTextAlignment(.center).lineSpacing(2).accessibilityAddTraits(.isHeader)
            Text(sub).font(.system(size: 16)).foregroundStyle(Look.dim).multilineTextAlignment(.center).lineSpacing(4).frame(maxWidth: 500).fixedSize(horizontal: false, vertical: true)
        }
    }
}

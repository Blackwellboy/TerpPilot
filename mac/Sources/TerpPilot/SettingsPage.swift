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
    @State private var live = LiveReadiness()
    @State private var deaf = false                 // this Mac cannot hear the chosen language
    var body: some View {
        Page(title: "Settings") {
            Button("Run setup again") {
                terp.restartSetup()
            }.buttonStyle(Pill()).disabled(!terp.canRestartSetup)
                .help("Finish active calls, tasks and watches first. Your history stays in place.")
        } content: {
            Heading(text: "Brain").padding(.top, -26)
            BrainPicker(terp: terp)
            Heading(text: "Talking")
            Block { CallChoice(terp: terp, live: $live) }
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
                Line(title: "Dictation vocabulary", about: "Opt-in names and words for \(terp.prefs.language.english). Improves on-device recognition and fixes spellings in dictated text without changing commands or approvals.") {
                    Toggle("Dictation vocabulary", isOn: $terp.prefs.vocabulary.enabled).labelsHidden().toggleStyle(Switch())
                }
                if terp.prefs.vocabulary.enabled {
                    DictationVocabularyEditor(terp: terp)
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
                    if terp.prefs.speechServer.ttsAddress != SpeechServer.grok {
                        ReplyServerSettings(terp: terp, address: terp.prefs.speechServer.ttsAddress).id(terp.prefs.speechServer.ttsAddress)
                    }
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
        .onChange(of: terp.prefs.speechServer.enabled) { _, on in
            if on { terp.prefs.liveVoice = false }
            invalidate()
        }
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
                    Box(text: $key, hint: saved == true ? (terp.pendingKey(slot) == nil ? "Saved in your Keychain" : "Ready to save") : "Optional, separate from hearing", secret: true)
                        .accessibilityLabel("Reply server key")
                    Button(saved == true && key.isEmpty ? "Remove" : "Save", action: saveKey)
                        .buttonStyle(Pill()).disabled(saved == nil || (key.isEmpty && saved != true))
                }
                if address != SpeechServer.grok { HStack {
                    label("Voice model")
                    Box(text: $terp.prefs.speechServer.ttsModel, hint: "Optional, e.g. tts-1").accessibilityLabel("Voice model")
                } }
                HStack {
                    label("Server voice")
                    Box(text: $terp.prefs.speechServer.ttsVoice, hint: "Default is alloy").accessibilityLabel("Server voice")
                    if enabled && address != SpeechServer.grok {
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
                    if on { terp.prefs.liveVoice = false }
                    terp.prefs.speechServer.ttsEnabled = on
                })).labelsHidden().toggleStyle(Switch()).disabled(!enabled && (destination == nil || !key.isEmpty || saved == nil || (address == SpeechServer.grok && saved != true)))
            }
        }
        .task {
            guard destination != nil else { return }
            try? await Task.sleep(for: .milliseconds(200))
            guard current, !Task.isCancelled else { return }
            let name = slot
            if let staged = terp.pendingKey(name) { saved = !staged.isEmpty; return }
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
        if terp.setupOriginal != nil {
            terp.stageKey(slot, value)
            key = ""; saved = !value.isEmpty
            if value.isEmpty { terp.prefs.speechServer.ttsEnabled = false }
            return
        }
        guard Keychain.set(slot, value) else {
            note = "The Keychain could not be changed. The previous key is still in use."
            return
        }
        key = ""; saved = !value.isEmpty
        if address == SpeechServer.grok && value.isEmpty { terp.prefs.speechServer.ttsEnabled = false }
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

/// Opt-in per-language words for on-device recognition hints and dictation-only spelling fixes.
struct DictationVocabularyEditor: View {
    var terp: Assistant
    @State private var term = ""
    @State private var spoken = ""
    @State private var wrong: String?

    private var language: Tongue { terp.prefs.language }
    private var entries: [DictationVocabulary.Entry] { terp.prefs.vocabulary.entries(for: language) }

    private func add() {
        guard !term.trimmingCharacters(in: .whitespaces).isEmpty else { return }
        wrong = terp.addVocabulary(term: term, spoken: spoken)
        if wrong == nil { term = ""; spoken = "" }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if !entries.isEmpty {
                HStack {
                    Text("\(language.english) list (\(entries.count))")
                        .font(.system(size: 13, weight: .medium)).foregroundStyle(Look.dim)
                    Spacer()
                    Button("Clear") { terp.clearVocabulary(); wrong = nil }
                        .buttonStyle(Pill(tall: 26))
                        .accessibilityLabel("Clear \(language.english) dictation vocabulary")
                }
                ForEach(entries) { entry in
                    Line(title: entry.term,
                         about: entry.spoken.isEmpty
                            ? "Recognition hint only"
                            : "Replaces “\(entry.spoken)” in dictated text") {
                        Button("Remove") { terp.removeVocabulary(entry.id) }
                            .buttonStyle(Pill(tall: 28))
                            .accessibilityLabel("Remove \(entry.term)")
                    }
                }
            }
            HStack(spacing: 8) {
                Box(text: $term, hint: "Word or name (e.g. BigQuery)")
                    .accessibilityLabel("Vocabulary word or name")
                    .onSubmit(add)
                Box(text: $spoken, hint: "Heard as, optional (e.g. big query)")
                    .accessibilityLabel("Optional misheard phrase to replace")
                    .onSubmit(add)
                Button("Add", action: add)
                    .buttonStyle(Pill())
                    .disabled(term.trimmingCharacters(in: .whitespaces).isEmpty)
            }
            Text(wrong ?? "Saved per language and used on this Mac only. Leave “Heard as” blank to add a recognition hint without rewriting text.")
                .font(.system(size: 13))
                .foregroundStyle(wrong == nil ? Look.dim : Look.red)
                .lineSpacing(2)
                .fixedSize(horizontal: false, vertical: true)
        }
        .onChange(of: language) { wrong = nil }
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
            let recognition = terp.prefs.liveVoice ? "Clicking the mic sends call audio to OpenAI. The shortcut uses Apple on this Mac." : "Apple transcribes locally unless you choose a speech server."
            row("Microphone", capture + " " + recognition, terp.permits.mic) { terp.permits.askMic() }
            if all {
                let help = Doctor.captureHelp + (terp.permits.picture ? "" : " " + Doctor.captureFix + ".")
                row("Screen Recording", help, terp.permits.picture) { terp.permits.askPicture() }
                Line(title: "Pictures of windows", about: terp.prefs.windowInput.sharing(pictures: terp.prefs.pictures) + ".") {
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

private func setupStatus(_ provider: DoctorMac.AccountCheck.Provider, _ status: Doctor.Sign) -> String {
    switch (provider, status) {
    case (.chatgpt, .yes): "ChatGPT is connected."
    case (.chatgpt, .no): "Choose Sign in and continue with your ChatGPT account in the browser."
    case (.chatgpt, .key): "API billing detected. Sign in with your ChatGPT plan to avoid API charges."
    case (.chatgpt, _): "Couldn’t verify ChatGPT. Sign in or check again after updating the app."
    case (.claude, .no): "Choose Sign in to connect your Claude plan. You may need to confirm it in your browser even if the Claude app is open."
    case (.claude, .yes): "Claude is connected."
    default: provider.message(status)
    }
}

struct BrainPicker: View {
    @Bindable var terp: Assistant
    var short = false
    var connected: ((BrainKind?) -> Void)? = nil
    @State private var refreshed = 0
    @State private var offered: ServerModels?
    @State private var key = ""
    @State private var saved = false
    @State private var testing = false
    @State private var result: (Bool, String)?
    @State private var account: AccountStatus?
    @State private var accountTask: Task<Void, Never>?
    private var signed: Doctor.Sign? { account?.signed }
    private var slot: String { terp.prefs.brain == .anthropic ? "anthropic" : Keychain.server(terp.prefs.serverAddress) }
    private var kinds: [BrainKind] { BrainKind.allCases }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if !short { choices }
            if let check = currentCheck { accountRow(check) }
            if short {
                setup.id(refreshed)
                if signed == .yes && currentCheck != nil {
                    testModel
                    Text("Optional. Sends a short test request without your screen or audio.")
                        .font(.system(size: 13)).foregroundStyle(Look.dim)
                }
            } else { details }
        }
        .onChange(of: saved) { _, hasKey in
            if short && [.server, .anthropic].contains(terp.prefs.brain) { connected?(hasKey ? terp.prefs.brain : nil) }
        }
        .onChange(of: terp.prefs.serverAddress) { old, new in
            if Keychain.server(old) != Keychain.server(new) { key = ""; saved = false; connected?(nil) }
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
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            if short && accountTask == nil && terp.prefs.brain.account != nil { checkAccount() }
        }
        .onAppear { checkAccount() }
        .onDisappear { cancelAccountCheck() }
        // Not at every letter, and not while the window waits for it: the Keychain can take its time.
        .task(id: terp.prefs.brain.title + slot) {
            guard [.anthropic, .server].contains(terp.prefs.brain) else { return }
            saved = false; let s = slot
            try? await Task.sleep(for: .milliseconds(200)); if Task.isCancelled { return }
            if let staged = terp.pendingKey(s) { saved = !staged.isEmpty; return }
            let have = await Task.detached { !Keychain.get(s).isEmpty }.value
            if !Task.isCancelled && s == slot && terp.pendingKey(s) == nil { saved = have }
        }
    }

    @ViewBuilder private var setup: some View {
        let kind = terp.prefs.brain
        if let reason = kind.missing {
            Text(reason).fixedSize(horizontal: false, vertical: true)
            HStack {
                switch kind {
                case .chatgpt: Link("Get ChatGPT for Mac", destination: URL(string: "https://openai.com/chatgpt/desktop/")!)
                case .claude: Link("Get Claude", destination: URL(string: "https://claude.com/download")!)
                case .antigravity: Link("Get Antigravity", destination: URL(string: "https://antigravity.google/")!)
                default: EmptyView()
                }
                Button("Check again") { checkAccount() }.buttonStyle(Pill())
            }
        } else {
            if kind == .claude {
                Block {
                    role("Everyday tasks", $terp.prefs.claudeModel)
                    role("Hard questions", $terp.prefs.thinkerModel)
                }
                Button("Use Sonnet for steps and Opus for questions") {
                    terp.prefs.claudeModel = "claude-sonnet-5-6"
                    terp.prefs.thinkerModel = "claude-opus-5-6"
                }.buttonStyle(Pill())
            } else if kind == .chatgpt {
                Text(terp.prefs.chatgptModel.isEmpty ? "Model chosen by ChatGPT" : terp.prefs.chatgptModel)
                DisclosureGroup("Choose a specific model") {
                    field("Model", $terp.prefs.chatgptModel, "Automatic")
                }
            } else if kind == .antigravity && signed == .yes {
                pick("Everyday tasks", $terp.prefs.geminiModel, "Automatic")
                pick("Hard questions", $terp.prefs.geminiThinker, "Automatic")
            } else if kind == .anthropic {
                details
            } else if kind == .server {
                Text("Save your key, then choose Find to see available models. Cloud providers may charge per request.")
                secret(apiProviders.values.contains(terp.prefs.serverAddress) ? "API key" : "Optional API key")
                mine
            }
        }
    }

    private func role(_ title: String, _ value: Binding<String>) -> some View {
        HStack {
            Text(title)
            Spacer()
            Picker(title, selection: value) {
                let options = ["claude-sonnet-5-6", "claude-opus-5-6"]
                ForEach(options, id: \.self) { id in Text(modelName(id)).tag(id) }
                if !options.contains(value.wrappedValue) {
                    Text(modelName(value.wrappedValue)).tag(value.wrappedValue)
                }
            }.labelsHidden().frame(width: 180)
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
        refreshed += 1
        connected?(nil)
        let k = terp.prefs.brain
        guard k.missing == nil else { return }
        guard let provider = k.account else { connected?(k == .apple || saved ? k : nil); return }
        let check = DoctorMac.AccountCheck(provider, signIn: signIn)
        account = AccountStatus(check); result = nil
        accountTask = Task { @MainActor in
            let answer = await check.read(current: { currentCheck })
            guard let answer, !Task.isCancelled, currentCheck == check else { return }
            account?.signed = answer
            if answer == .yes { connected?(k) }
            accountTask = nil
            if check.signing { terp.renew() }
            if account?.offersModels == true {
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
                    Text(setupStatus(provider, signed)).foregroundStyle(signed == .yes ? Look.lime : Look.ink)
                } else {
                    Text(check.signing ? "Finish signing in to \(provider.name) in your browser." : "Checking \(provider.name) sign-in…")
                }
            }.font(.system(size: 13.5)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            if let signed {
                Button("Check again") {
                    if check == currentCheck { checkAccount() }
                }.buttonStyle(Pill()).disabled(testing)
                if signed != .yes, provider == .chatgpt || provider.login != nil {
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
            testModel
        }.padding(.top, 2)
    }

    private var testModel: some View {
        let k = terp.prefs.brain
        return HStack(spacing: 12) {
                Button(testing ? "Trying…" : k == .claude ? "Test everyday model" : "Test model") {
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
                let asked = terp.prefs, revision = terp.setupRevision
                Task {
                    defer { testing = false }
                    do {
                        guard revision == terp.setupRevision else { return }
                        let name = Keychain.server(asked.serverAddress)
                        let found = try await WebBrain.models(address: asked.serverAddress, key: terp.pendingKey(name) ?? Keychain.get(name))
                        guard !Task.isCancelled, revision == terp.setupRevision, ServerModels.current(asked, terp.prefs) else { return }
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
            Box(text: $key, hint: saved ? (terp.pendingKey(slot) == nil ? "Saved in your Keychain" : "Ready to save") : "Paste it here", secret: true).accessibilityLabel(t)
            Button(saved && key.isEmpty ? "Remove" : "Save") {
                let k = key.trimmingCharacters(in: .whitespacesAndNewlines)
                if k.isEmpty && !key.isEmpty { key = ""; return }
                if terp.setupOriginal != nil {
                    terp.stageKey(slot, k)
                    saved = !k.isEmpty; key = ""; result = nil
                    return
                }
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

private struct CallChoice: View {
    @Bindable var terp: Assistant
    @Binding var live: LiveReadiness
    private var planner: String { terp.prefs.brain.rawValue }
    private var grok: Bool { terp.prefs.speechServer.ttsAddress == SpeechServer.grok }
    private var selection: String {
        if terp.prefs.liveVoice { return "live" }
        if grok { return "grok" }
        return "mac"
    }

    private func choose(_ id: String) {
        live.reset()
        terp.prefs.liveVoice = id == "live"
        terp.prefs.speechServer.ttsEnabled = false
        terp.prefs.speechServer.enabled = false
        if grok || id == "grok" {
            terp.prefs.speechServer.ttsAddress = id == "grok" ? SpeechServer.grok : ""
            terp.prefs.speechServer.ttsVoice = id == "grok" ? "eve" : ""
            terp.prefs.speechServer.ttsModel = ""
        }
        if id != "mac" { terp.prefs.speaks = true }
        if id == "live" { live.check(for: planner) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Picker("Voice", selection: Binding(get: { selection }, set: choose)) {
                Text("Mac").tag("mac")
                Text("ChatGPT live").tag("live")
                Text("Grok replies").tag("grok")
            }.pickerStyle(.segmented)
            if terp.prefs.liveVoice {
                Text("Click the mic to send call audio and spoken replies to OpenAI through ChatGPT for Mac. The keyboard shortcut uses Mac speech recognition, including when you hold it to talk. Your chosen model handles tasks. Live voice requires a supported ChatGPT plan.")
                if let reason = BrainKind.chatgpt.missing {
                    Text(reason)
                    Link("Get ChatGPT for Mac", destination: URL(string: "https://openai.com/chatgpt/desktop/")!)
                } else if let status = live.status {
                    Text(status == .yes ? "ChatGPT sign-in confirmed." : setupStatus(.chatgpt, status))
                } else {
                    Text(live.request?.signing == true ? "Finish signing in through your browser." : "Checking ChatGPT sign-in…")
                }
                if let passed = live.passed {
                    Text(passed ? "ChatGPT accepted the live connection. The microphone stayed off." :
                            "Couldn’t start live voice. Update ChatGPT and check your plan, or choose Mac.")
                }
                HStack {
                    if live.status == .yes {
                        Button(live.probe == nil ? "Test voice connection" : "Testing…") { testVoice() }
                            .buttonStyle(Pill(kind: .main)).disabled(live.probe != nil)
                    } else if live.status != nil && BrainKind.chatgpt.missing == nil {
                        Button("Sign in to ChatGPT") { live.check(for: planner, signIn: true) }.buttonStyle(Pill(kind: .main))
                    }
                    Button("Check again") { live.check(for: planner) }.buttonStyle(Pill())
                }
                if live.status == .yes { Text("Testing opens a brief voice session with your microphone off. Plan limits may apply.").foregroundStyle(Look.dim) }
            } else if grok {
                Text("Mac listens. Grok reads reply text aloud using a separately billed API key. Save the key and turn on spoken replies below.")
                ReplyServerSettings(terp: terp, address: SpeechServer.grok)
            } else {
                Text(terp.prefs.speechServer.enabled || terp.prefs.speechServer.ttsEnabled ? "Custom speech servers are configured below." : "Your Mac handles speech. No extra account needed.")
            }
        }.font(.system(size: 14)).fixedSize(horizontal: false, vertical: true)
        .onAppear { if terp.prefs.liveVoice { live.check(for: planner) } }
        .onChange(of: planner) { if terp.prefs.liveVoice { live.check(for: planner) } }
        .onChange(of: terp.prefs.liveVoice) {
            if !terp.prefs.liveVoice { live.reset() }
            else if live.request == nil { live.check(for: planner) }
        }
        // A completed check travels to the setup summary. No work does.
        .onDisappear { if !live.ready(for: planner) { live.reset() } }
        .task(id: live.request) { [active = live.request] in
            guard let active, let result = await active.read(current: { live.request }),
                  !Task.isCancelled, terp.prefs.liveVoice else { return }
            live.receive(result, from: active)
        }
    }

    private func testVoice() {
        guard terp.prefs.liveVoice else { return }
        let selected = planner
        let call = LiveMicrophone()
        guard let attempt = live.beginProbe(for: selected, close: call.close) else { return }
        Task { @MainActor in
            guard live.probe == attempt, !Task.isCancelled, terp.prefs.liveVoice, selected == planner else {
                live.finish(attempt, connected: false)
                return
            }
            do {
                try await call.verify()
                live.finish(attempt, connected: !Task.isCancelled && terp.prefs.liveVoice && selected == planner)
            } catch {
                live.finish(attempt, connected: false)
            }
        }
    }
}

private let apiProviders = [
    "Grok": SpeechServer.grok, "DeepSeek": "https://api.deepseek.com/v1",
    "OpenAI": "https://api.openai.com/v1", "OpenRouter": "https://openrouter.ai/api/v1",
    "Gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "Mistral": "https://api.mistral.ai/v1"
]

struct Welcome: View {
    @Bindable var terp: Assistant
    @State var step = 0
    @State private var confirmed: BrainKind?
    @State private var live = LiveReadiness()
    private var voiceReady: Bool {
        if terp.prefs.liveVoice { return live.ready(for: kind.rawValue) && terp.permits.mic }
        return terp.prefs.speechServer.ttsAddress != SpeechServer.grok || terp.prefs.speechServer.ttsEnabled
    }
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scene

    private var kind: BrainKind { terp.prefs.brain }
    private var available: Bool {
        guard kind.missing == nil else { return false }
        if kind == .anthropic || (kind == .server && apiProviders.values.contains(terp.prefs.serverAddress)) {
            guard confirmed == kind else { return false }
        }
        if kind == .server {
            return !terp.prefs.serverModel.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
                !terp.prefs.serverAddress.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
        return kind.account == nil || confirmed == kind
    }

    private func go(_ next: Int) {
        if next == 1 { confirmed = nil }
        if next < 3 { live.reset() }
        withAnimation(reduceMotion ? nil : Look.ease) { step = next }
    }

    var body: some View {
        VStack(spacing: 20) {
            HStack {
                Label("TerpPilot", systemImage: "waveform").font(.system(size: 15, weight: .semibold))
                Spacer()
                if terp.setupOriginal != nil {
                    Button("Cancel") { live.reset(); terp.cancelSetup() }.buttonStyle(Pill()).keyboardShortcut(.cancelAction)
                }
                HStack(spacing: 5) {
                    ForEach(0..<4) { n in
                        Capsule().fill(n <= step ? Look.lime : Look.off).frame(width: 25, height: 4)
                    }
                }.accessibilityElement().accessibilityLabel("Step \(step + 1) of 4")
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    switch step {
                    case 0:
                        title("What do you already use?", "Choose your apps. We’ll check your accounts and guide you through sign-in.")
                        Block {
                            plan(.claude, "ChatGPT + Claude", "ChatGPT live voice, Sonnet for steps and Opus for hard questions.", live: true)
                            plan(.claude, "Claude", "Sonnet for everyday tasks, Opus for harder questions.")
                            plan(.chatgpt, "ChatGPT", "Use your ChatGPT plan for tasks and questions.")
                            plan(.apple, "Apple Intelligence", "Simple tasks on this Mac. No account needed.")
                            plan(.antigravity, "Gemini", "Connect your Google plan through Antigravity.")
                            Menu("Use an API key") {
                                Button("Claude") { terp.prefs.liveVoice = false; terp.prefs.brain = .anthropic; go(1) }
                                ForEach(apiProviders.keys.sorted(), id: \.self) { name in
                                    Button(name) {
                                        terp.prefs.brain = .server
                                        terp.prefs.liveVoice = false
                                        if let address = apiProviders[name], address != terp.prefs.serverAddress {
                                            terp.prefs.serverAddress = address
                                            let original = terp.setupOriginal
                                            terp.prefs.serverModel = original?.serverAddress == address ? original?.serverModel ?? "" : ""
                                            terp.prefs.serverSees = original?.serverAddress == address && original?.serverSees == true
                                        }
                                        go(1)
                                    }
                                }
                            }
                            plan(.server, "My own model", "Connect Ollama, LM Studio or a compatible server.")
                        }
                    case 1:
                        title(kind.account == nil ? kind.title : "Connect \(kind.title)", kind.about)
                        BrainPicker(terp: terp, short: true, connected: { confirmed = $0 })
                    case 2:
                        title("How do you want to talk?", "You can always type. Allow the microphone to speak and Accessibility to control apps.")
                        Block {
                            CallChoice(terp: terp, live: $live)
                            Line(title: "Speak replies", about: "You can always read the answer.") {
                                Toggle("Speak replies", isOn: $terp.prefs.speaks).labelsHidden().toggleStyle(Switch())
                            }
                        }
                        Permissions(terp: terp)
                    default:
                        title("Your setup", "Change any of these choices later in Settings.")
                        Block {
                            summary("Planning", kind == .server ? (apiProviders.first { $0.value == terp.prefs.serverAddress }?.key ?? kind.title) : kind.title)
                            if kind == .claude {
                                summary("Steps", modelName(terp.prefs.claudeModel))
                                summary("Hard questions", modelName(terp.prefs.thinkerModel))
                            }
                            if kind == .server { summary("Model", terp.prefs.serverModel) }
                            summary("Input", terp.permits.mic ? (terp.prefs.liveVoice ? "ChatGPT live or typing" : "Voice or typing") : "Typing")
                            summary("Replies", terp.prefs.speaks ? "Spoken and written" : "Written")
                            summary("App control", HandsPane.summary(terp.permits.reach))
                            ForEach(terp.setupRemovals, id: \.self) { slot in
                                summary("Remove key", slot == Keychain.speechVoice(SpeechServer.grok) ? "Grok replies" : slot)
                            }
                        }
                        if terp.permits.mic, let key = terp.shortcut {
                            HStack { Key(text: key); Text("Try saying “Open Calculator”.") }
                        } else if terp.permits.mic {
                            Button("Retry voice shortcut") { terp.retryShortcut() }.buttonStyle(Pill())
                            Text("Click the microphone or type on Home.")
                        } else {
                            Text("Try typing “Open Calculator” on Home.")
                        }
                    }
                }.frame(maxWidth: .infinity, alignment: .leading).padding(4)
            }.scrollBounceBehavior(.basedOnSize).id(step)
            if let error = terp.setupError, step == 3 {
                Text(error).font(.system(size: 13)).foregroundStyle(Look.red)
            }
            if step > 0 {
                HStack(spacing: 12) {
                    Button("Back") { go(step - 1) }.buttonStyle(Pill(tall: 42))
                    Spacer()
                    if step == 1 && !available {
                        Text(kind.account == nil ? "Check your model settings." : "Confirm sign-in to continue.")
                            .font(.system(size: 13)).foregroundStyle(Look.dim)
                    }
                    if step >= 2 && !voiceReady {
                        if step == 3 { Button("Review voice") { go(2) }.buttonStyle(Pill()) }
                        else if terp.prefs.liveVoice && !live.ready(for: kind.rawValue) {
                            Text(live.status == .yes ? "Test the voice connection or choose Mac." : "Check ChatGPT sign-in or choose Mac.").foregroundStyle(Look.dim)
                        }
                        else { Text(terp.prefs.liveVoice && !terp.permits.mic ? "Allow the mic or choose Mac." : "Finish voice setup or choose Mac.").foregroundStyle(Look.dim) }
                    } else if step > 1 && !available {
                        Button("Review account") { go(1) }.buttonStyle(Pill(kind: .main, tall: 42))
                    } else {
                        Button(step == 3 ? "Open TerpPilot" : step == 2 && !terp.permits.enough ? "Continue with limited access" : "Continue") {
                            guard available, step < 2 || voiceReady else { return }
                            if step == 3 { terp.completeSetup() } else { go(step + 1) }
                        }.buttonStyle(Pill(kind: .main, tall: 42)).disabled(!available)
                    }
                }
            }
        }.frame(width: 580).padding(.top, 44).padding(.bottom, 30)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .onChange(of: scene) { if scene == .active { terp.permits.look() } }
        .onChange(of: kind) { if step == 3 { live.reset() } }
        .onChange(of: terp.prefs.liveVoice) { if step == 3 { live.reset() } }
        .onChange(of: step) { if step >= 2 { terp.permits.look() } }
    }

    private func plan(_ k: BrainKind, _ name: String, _ hint: String, live: Bool = false) -> some View {
        Button {
            terp.prefs.liveVoice = live
            if live {
                terp.prefs.speaks = true
                terp.prefs.speechServer.ttsEnabled = false
                terp.prefs.speechServer.enabled = false
                terp.prefs.claudeModel = "claude-sonnet-5-6"
                terp.prefs.thinkerModel = "claude-opus-5-6"
            }
            if k == .server && apiProviders.values.contains(terp.prefs.serverAddress) {
                terp.prefs.serverAddress = "http://127.0.0.1:11434/v1"; terp.prefs.serverModel = ""
            }
            terp.prefs.brain = k
            go(1)
        } label: {
            HStack(spacing: 16) {
                VStack(alignment: .leading, spacing: 4) {
                    Text(name).font(.system(size: 16, weight: .semibold))
                    Text(hint).font(.system(size: 13.5)).foregroundStyle(Look.dim)
                }
                Spacer()
                Image(systemName: "chevron.right").foregroundStyle(Look.lime).accessibilityHidden(true)
            }.contentShape(.rect)
        }.buttonStyle(.plain)
    }

    private func title(_ text: String, _ subtitle: String) -> some View {
        VStack(alignment: .leading, spacing: 9) {
            Text(text).font(.wide(30)).accessibilityAddTraits(.isHeader)
            Text(subtitle).font(.system(size: 15)).foregroundStyle(Look.dim).lineSpacing(3)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func summary(_ label: String, _ value: String) -> some View {
        HStack {
            Text(label).foregroundStyle(Look.dim)
            Spacer()
            Text(value).multilineTextAlignment(.trailing)
        }.font(.system(size: 14))
    }
}

private func modelName(_ id: String) -> String {
    switch id {
    case "claude-sonnet-5-6": "Sonnet 5.6"
    case "claude-opus-5-6": "Opus 5.6"
    case "": "Automatic"
    default: id
    }
}

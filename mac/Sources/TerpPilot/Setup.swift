import AppKit
import AVFoundation
import Carbon.HIToolbox
import ScreenCaptureKit
import Security
import TerpCore

enum BrainKind: String, Codable, CaseIterable, Identifiable {
    case apple, chatgpt, claude, antigravity, anthropic, server
    var id: String { rawValue }
    var title: String { switch self { case .apple: interfaceText("On this Mac", "Sur ce Mac"); case .chatgpt: "ChatGPT"; case .claude: "Claude Code"; case .antigravity: interfaceText("Gemini, through Antigravity", "Gemini via Antigravity"); case .anthropic: interfaceText("Claude API key", "Clé API Claude"); case .server: interfaceText("Local or cloud model", "Modèle local ou distant") } }
    var about: String {
        switch self {
        case .apple: interfaceText("Apple Intelligence. Free, and nothing leaves your Mac. Best for short jobs in one window.", "Apple Intelligence. Gratuit. Rien ne quitte votre Mac. Convient aux tâches courtes dans une seule fenêtre.")
        case .chatgpt: interfaceText("Use your ChatGPT subscription. Best for longer jobs. What you ask, that window's text, other windows' titles and your notes go to OpenAI.", "Utilise votre abonnement ChatGPT. Adapté aux tâches longues. OpenAI reçoit votre demande, le texte de la fenêtre active, les titres des autres fenêtres et vos notes.")
        case .claude: interfaceText("Use your Claude subscription. Best for longer jobs. What you ask, that window's text, other windows' titles and your notes go to Anthropic.", "Utilise votre abonnement Claude. Adapté aux tâches longues. Anthropic reçoit votre demande, le texte de la fenêtre active, les titres des autres fenêtres et vos notes.")
        case .antigravity: interfaceText("Your Google plan, through Antigravity. Best for longer jobs. What you ask, that window's text, other windows' titles and your notes go to Google. Terp deletes its own conversations from Antigravity's history after each job.", "Utilise votre forfait Google via Antigravity. Adapté aux tâches longues. Google reçoit votre demande, le texte de la fenêtre active, les titres des autres fenêtres et vos notes. Terp efface ses conversations de l’historique d’Antigravity après chaque tâche.")
        case .anthropic: interfaceText("Billed per use. What you ask, that window's text, other windows' titles and your notes go to Anthropic.", "Facturation à l’usage. Anthropic reçoit votre demande, le texte de la fenêtre active, les titres des autres fenêtres et vos notes.")
        case .server: interfaceText("Use a compatible API or a local server like Ollama. What you ask, that window's text, other windows' titles and your notes go to the address you enter. One in your own network reads the window in front while you speak, so that it answers sooner.", "Utilisez une API compatible ou un serveur local comme Ollama. Votre demande, le texte de la fenêtre active, les titres des autres fenêtres et vos notes sont envoyés à l’adresse indiquée. Un serveur sur votre réseau lit la fenêtre active pendant que vous parlez pour répondre plus vite.")
        }
    }
    /// Why it cannot be chosen right now, or nothing.
    var missing: String? {
        switch self {
        case .apple: AppleBrain.trouble
        case .chatgpt: CodexBrain.installed ? nil : interfaceText("Install or update ChatGPT in Applications, then choose Check again.", "Installez ou mettez à jour ChatGPT dans Applications, puis relancez la vérification.")
        case .claude: ClaudeBrain.installed ? nil : interfaceText("Open the Claude desktop app and select its Code tab once. Then choose Check again.", "Ouvrez l’app Claude et sélectionnez une fois l’onglet Code. Relancez ensuite la vérification.")
        case .antigravity: AntigravityBrain.installed ? nil : interfaceText("Needs agy, the command line program of Google's Antigravity, from antigravity.google.", "Nécessite agy, l’outil en ligne de commande de Google Antigravity, disponible sur antigravity.google.")
        default: nil
        }
    }
    var account: DoctorMac.AccountCheck.Provider? {
        switch self { case .chatgpt: .chatgpt; case .claude: .claude; case .antigravity: .antigravity; default: nil }
    }
    /// Codex uses its own browser command and account status reader in AccountCheck.
    var login: Login? { account?.login }
    var staysHere: Bool { self == .apple }
    /// Can it look something up on the web?
    var searches: Bool { self != .apple && self != .server }
}

struct Preferences: Codable, Equatable {
    var ready = false                   // first-run setup is done
    var brain = BrainKind.apple
    var chatgptModel = "", claudeModel = "claude-sonnet-5-6", thinkerModel = "claude-opus-5-6", geminiModel = "gemini-4-hydrogen-low", geminiThinker = "gemini-4-neon-medium", serverAddress = "http://127.0.0.1:11434/v1", serverModel = "", serverSees = false, serverThinks = false
    var liveVoice = false
    var speaks = true, voice = "", voiceSpeed = 1.0, voiceProcessing = false
    var language = Tongue.en            // what the user speaks, and what the brains answer in
    var speechServer = SpeechServerConfig()
    var shortcut = 0
    var penShortcut: Int? = nil         // nil: first free key in Shortcut.pens (⌃⌥D first)
    var vocabulary = DictationVocabulary()
    var bar = false                     // stays on screen while Terp is asleep
    var spot: Spot?                     // where the user dragged it
    var wake = false                    // waits for "Hey Terp", with the microphone open
    var buttonApprovals = false         // require the Yes button for actions and new agents
    var pointer = true, recorded = true, pictures = false
    var outside = false                 // other programs may ask Terp for something

    var windowInput: Doctor.WindowInput {
        switch brain {
        case .apple: .apple
        case .antigravity: .antigravity
        case .server: serverSees ? .images : .textServer
        case .chatgpt, .claude, .anthropic: .images
        }
    }

    init() {}
    /// Settings from an older version may lack what is new. Those keep their defaults.
    init(from d: Decoder) throws {
        self.init()
        let c = try d.container(keyedBy: CodingKeys.self)
        func get<T: Decodable>(_ k: CodingKeys, _ v: inout T) { if let x = try? c.decode(T.self, forKey: k) { v = x } }
        get(.ready, &ready); get(.brain, &brain); get(.chatgptModel, &chatgptModel); get(.claudeModel, &claudeModel); get(.thinkerModel, &thinkerModel); get(.geminiModel, &geminiModel); get(.geminiThinker, &geminiThinker); get(.serverAddress, &serverAddress); get(.serverModel, &serverModel); get(.serverSees, &serverSees); get(.serverThinks, &serverThinks)
        get(.liveVoice, &liveVoice)
        get(.speaks, &speaks); get(.voice, &voice); get(.speechServer, &speechServer); get(.voiceSpeed, &voiceSpeed); get(.voiceProcessing, &voiceProcessing); get(.language, &language); get(.bar, &bar); get(.wake, &wake); get(.spot, &spot); get(.pointer, &pointer); get(.recorded, &recorded); get(.pictures, &pictures); get(.outside, &outside)
        get(.buttonApprovals, &buttonApprovals)
        get(.vocabulary, &vocabulary)
        // Keep the defaults on upgrade, but don't bind a new microphone
        // key when the saved value is present and unreadable.
        if c.contains(.shortcut) { shortcut = (try? c.decode(Int.self, forKey: .shortcut)) ?? -1 }
        do { penShortcut = try c.decodeIfPresent(Int.self, forKey: .penShortcut) }
        catch { penShortcut = -1 }
    }

    /// Compare the complete settings used by Brains, not the short label a
    /// person sees. Two endpoints behind the same host can be different.
    func sameBrain(as other: Preferences) -> Bool {
        brain == other.brain && chatgptModel == other.chatgptModel &&
            claudeModel == other.claudeModel && thinkerModel == other.thinkerModel &&
            geminiModel == other.geminiModel && geminiThinker == other.geminiThinker &&
            serverAddress == other.serverAddress && serverModel == other.serverModel &&
            serverSees == other.serverSees && serverThinks == other.serverThinks
    }

    /// Only the steps model receives local guides. Never put a whole URL,
    /// credentials, a local file path or arbitrary model text in a prompt.
    var skillDestination: String? {
        let provider: String, model: String
        switch brain {
        case .apple: return brain.supportsLocalTools ? "Apple Intelligence" : nil
        case .chatgpt: provider = "ChatGPT"; model = chatgptModel.isEmpty ? "auto" : chatgptModel
        case .claude: provider = "Claude Code"; model = claudeModel
        case .anthropic: provider = "Anthropic"; model = claudeModel
        case .antigravity: provider = "Gemini"; model = geminiModel
        case .server:
            guard let url = URLComponents(string: serverAddress), let scheme = url.scheme?.lowercased(),
                  scheme == "http" || scheme == "https", url.user == nil, url.password == nil,
                  // A short hostname could be retried as a different .local host.
                  let name = url.host, name == "localhost" || name.contains(".") || name.contains(":"),
                  let host = url.url?.host, !host.isEmpty, !host.contains(where: { "() ".contains($0) }) else { return nil }
            provider = scheme + " " + host + (url.port.map { ":\($0)" } ?? "")
            model = serverModel
        }
        let parts = model.components(separatedBy: "/")
        guard parts.count <= 2, !model.contains(where: { "()".contains($0) }),
              parts.allSatisfy({ !$0.isEmpty && !$0.hasPrefix(".") }) else { return nil }
        let label = "\(provider) (\(parts.joined(separator: ":")))"
        return Gate.validSkillDestination(label) ? label : nil
    }
}

/// Keys live in the Keychain, never in a file.
enum Keychain {
    private static func query(_ name: String) -> [String: Any] { [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "com.onlyterp.TerpPilot", kSecAttrAccount as String: name] }
    static func get(_ name: String) -> String {
        guard let d = try? read(name) else { return "" }
        return String(decoding: d, as: UTF8.self)
    }
    private static func read(_ name: String) throws -> Data? {
        var out: CFTypeRef?
        let status = SecItemCopyMatching(query(name).merging([kSecReturnData as String: true]) { $1 } as CFDictionary, &out)
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess, let data = out as? Data else { throw SetupKeys.Failure.unavailable }
        return data
    }

    // Setup knows whether each item exists. Do not upsert: if an item
    // appears while adding, or disappears while updating, stop instead.
    static var setup: SetupKeys {
        SetupKeys(read: read) { name, before, after in
            let item = query(name)
            guard let after else { return before != nil && SecItemDelete(item as CFDictionary) == errSecSuccess }
            let data = [kSecValueData as String: after]
            if before != nil { return SecItemUpdate(item as CFDictionary, data as CFDictionary) == errSecSuccess }
            var new = item
            new[kSecValueData as String] = after
            new[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
            return SecItemAdd(new as CFDictionary, nil) == errSecSuccess
        }
    }
    /// False if macOS did not keep it. The old key stays then.
    static func set(_ name: String, _ value: String) -> Bool {
        if value.isEmpty { return [errSecSuccess, errSecItemNotFound].contains(SecItemDelete(query(name) as CFDictionary)) }
        let new: [String: Any] = [kSecValueData as String: Data(value.utf8), kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlockedThisDeviceOnly]
        let s = SecItemUpdate(query(name) as CFDictionary, new as CFDictionary)
        return s == errSecSuccess || s == errSecItemNotFound && SecItemAdd(query(name).merging(new) { $1 } as CFDictionary, nil) == errSecSuccess
    }
    /// A key belongs to one server. Another address does not get it.
    static func server(_ address: String) -> String {
        guard let c = URLComponents(string: address.trimmingCharacters(in: .whitespaces)), let h = c.host else { return "server" }
        return "server \(c.scheme ?? "")://\(h.lowercased())" + (c.port.map { ":\($0)" } ?? "")
    }
    static func speechServer(_ address: String) -> String {
        guard let c = URLComponents(string: address.trimmingCharacters(in: .whitespaces)), let h = c.host else { return "speech-server" }
        return "speech-server \(c.scheme ?? "")://\(h.lowercased())" + (c.port.map { ":\($0)" } ?? "")
    }
    /// A reply server may share a host with transcription or another service behind a proxy.
    static func speechVoice(_ address: String) -> String {
        guard let base = try? SpeechServer.validatedVoiceURL(address) else { return "speech-voice" }
        return "speech-voice " + base.absoluteString
    }
}

/// The key that works in every app. A tap opens or ends a call; holding it is push to talk.
final class Shortcut {
    static let choices = TalkShortcut.choices
    var down: @MainActor (Double) -> Void = { _ in }, up: @MainActor (Double) -> Void = { _ in }
    /// Hold it, speak, let go: it is written where the cursor is.
    static let pens = TalkShortcut.pens
    private let binding = HotKeyBinding<EventHotKeyRef> { UnregisterEventHotKey($0) == noErr }
    private var handler: EventHandlerRef?
    private var nextID: UInt32
    private var listening: UInt32?
    private var generation: UInt64 = 0
    private var edges = ShortcutEdges()

    // Discard events already enqueued for an interrupted call.
    func discardEvents() { generation &+= 1; edges = ShortcutEdges() }

    /// Every one of them hears of every key, so each has a number of its own.
    init(_ id: UInt32 = 1) {
        nextID = id
        var kinds = [EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed)), EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyReleased))]
        InstallEventHandler(GetApplicationEventTarget(), { _, e, me in
            let s = Unmanaged<Shortcut>.fromOpaque(me!).takeUnretainedValue()
            var which = EventHotKeyID()
            let told = GetEventParameter(e, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID), nil, MemoryLayout<EventHotKeyID>.size, nil, &which)
            guard told == noErr, which.signature == 0x54455250, which.id == s.listening else { return OSStatus(eventNotHandledErr) }
            let time = GetEventTime(e), press = GetEventKind(e) == UInt32(kEventHotKeyPressed)
            guard s.edges.accept(press: press, at: time) else { return noErr }
            let generation = s.generation, id = which.id
            // Enqueue both edges in Carbon delivery order. Do not keep EventRef.
            DispatchQueue.main.async { [weak s] in
                guard let s, generation == s.generation, id == s.listening else { return }
                if press { s.down(time) } else { s.up(time) }
            }
            return noErr
        }, 2, &kinds, Unmanaged.passUnretained(self).toOpaque(), &handler)
    }
    deinit { if let handler { RemoveEventHandler(handler) } }
    /// On a collision, report the previous binding or none at all. Never pick a new microphone key unasked.
    func use(_ n: Int, refresh: Bool = false) -> String? {
        if Self.choices.indices.contains(n) { take(n, Self.choices[n], refresh: refresh) }
        return binding.active.map { Self.choices[$0].name }
    }
    @discardableResult private func take(_ index: Int, _ c: (name: String, code: Int, mods: Int), refresh: Bool = false) -> Bool {
        if !refresh, binding.active == index { return true }
        // Never reuse the old registration's ID on retry. A late event
        // from it must not reach a new call. Talk uses odd IDs, pen even.
        let candidate = nextID
        nextID &+= 2
        let previous = binding.active
        let success = binding.select(index, refresh: refresh) {
            var key: EventHotKeyRef?
            let hotKey = EventHotKeyID(signature: 0x54455250, id: candidate)
            // Carbon otherwise lets another app share the microphone shortcut.
            // An occupied chord must fail before we give up the previous one.
            guard handler != nil, RegisterEventHotKey(UInt32(c.code), UInt32(c.mods), hotKey, GetApplicationEventTarget(), UInt32(kEventHotKeyExclusive), &key) == noErr else { return nil }
            return key
        }
        if success { listening = candidate }
        if binding.active == nil { listening = nil }
        // A pending Retry can reclaim the same key while it is still held.
        if binding.active != previous { edges = ShortcutEdges() }
        return success
    }
    func usePen(_ preferred: Int? = nil, refresh: Bool = false) -> (index: Int, name: String)? {
        binding.selectPen(preferred) { take($0, Self.pens[$0], refresh: refresh) }
    }
}

/// macOS's own voice, or an optional reply server with automatic macOS fallback.
@MainActor final class Voice: NSObject, AVSpeechSynthesizerDelegate {
    private struct RemoteItem { let clean: String, voice: String, tongue: Tongue, speed: Double }
    private let mouth = AVSpeechSynthesizer()
    var changed: (Bool) -> Void = { _ in }
    var queuedText: (String) -> Void = { _ in }
    private var queued: [ObjectIdentifier] = [], last = Date.distantPast
    private var speechConfig = SpeechServerConfig(), speechKey = "", ttsCooldownUntil = Date.distantPast
    private var remoteQueue: [RemoteItem] = [], playing: Playback?
    // Capture only this identifier when work starts, never a key or URL.
    // A helper may finish off the main thread before its notice is delivered.
    private nonisolated let revision = Locked(wrappedValue: UUID())
    nonisolated var replyID: UUID { revision.wrappedValue }
    var wakeReplies = WakeReplies()
    private var sounding = false
    override init() { super.init(); mouth.delegate = self }

    func configureSpeechServer(_ config: SpeechServerConfig, key: String) {
        let changed = config.ttsEnabled != speechConfig.ttsEnabled ||
            !config.effectiveTTSAddress.utf8.elementsEqual(speechConfig.effectiveTTSAddress.utf8) ||
            config.ttsModel != speechConfig.ttsModel || config.ttsVoice != speechConfig.ttsVoice || !key.utf8.elementsEqual(speechKey.utf8)
        guard changed else { return }
        discardRemote()
        speechConfig = config
        speechKey = key
        ttsCooldownUntil = .distantPast
        invalidateReplies()
        updateSounding()
    }

    private func invalidateReplies() {
        wakeReplies.clear()
        revision.wrappedValue = UUID()
    }

    /// Stop also withdraws text not yet handed to a player. An ordinary
    /// pause between jobs must keep deferred replies from the same call.
    func stopReplies() {
        invalidateReplies()
        hush()
    }

    // Keep the language of the words as written, even across a change of settings.
    struct Notice {
        let text: String
        let language: Tongue
        let reply: UUID?
        var helper: Helpers.Completion? = nil
    }

    func sayNotices(_ notices: [Notice], voice: String, speed: Double) {
        for notice in notices where notice.reply == replyID {
            say(notice.text, voice: voice, notice.language, speed: speed)
        }
    }

    func result(_ text: String, from captured: UUID?, voice: String, _ t: Tongue, speed: Double,
                wakeCall: Int?, listening: Bool, localOnly: Bool = false) -> UUID? {
        guard captured == replyID else { return nil }
        if let wakeCall, wakeReplies.hold(text, by: t, call: wakeCall, listening: listening, localOnly: localOnly) {
            return wakeReplies.last
        }
        enqueue(text, voice: voice, t, speed: speed, local: localOnly)
        return nil
    }

    func speakHeld(call: Int, listening: Bool, enabled: Bool, voice: String, speed: Double) {
        let local = wakeReplies.localSpeechOnly
        let lines = wakeReplies.take(call: call, listening: listening)
        guard enabled else { return }
        for line in lines {
            enqueue(line.text, voice: voice, line.tongue, speed: speed, local: local)
        }
    }

    func preview(_ text: String, voice: String, _ t: Tongue, speed: Double) {
        hush()
        sayLocal(text, voice: voice, t, speed: speed)
    }

    static func all(_ t: Tongue) -> [AVSpeechSynthesisVoice] {
        AVSpeechSynthesisVoice.speechVoices().filter { t.fits($0.language) && !$0.voiceTraits.contains(.isNoveltyVoice) && !$0.identifier.contains("eloquence") }
            .sorted { ($0.quality.rawValue, $1.name) > ($1.quality.rawValue, $0.name) }
    }
    /// The chosen one, if it speaks that language.
    static func best(_ id: String, _ t: Tongue) -> AVSpeechSynthesisVoice? {
        if let v = AVSpeechSynthesisVoice(identifier: id), t.fits(v.language) { return v }
        let available = all(t)
        if let better = available.first(where: { $0.quality != .default }) { return better }
        if let preferred = AVSpeechSynthesisVoice(language: t.region.replacingOccurrences(of: "_", with: "-")),
           t.fits(preferred.language) { return preferred }
        return available.first
    }
    static let speeds: [Double] = [0.75, 0.90, 1.00, 1.15, 1.25, 1.40, 1.50, 1.75, 2.00]
    static func speedLabel(_ s: Double) -> String { String(format: "%.2f×", s) }
    static func rate(for speed: Double) -> Float { Float(min(0.80, max(0.35, 0.52 + (speed - 1.0) * 0.28))) }
    private static let marks = Rule(#"[*_`#]+"#), links = Rule(#"https?://\S+"#)
    /// Several in a row are spoken one after the other.
    func say(_ text: String, voice: String, _ t: Tongue, speed: Double = 1.0) {
        enqueue(text, voice: voice, t, speed: speed, local: false)
    }

    /// An approval or Apple preview must never reach a server or overlap its audio.
    func sayLocal(_ text: String, voice: String, _ t: Tongue, speed: Double = 1.0) {
        enqueue(text, voice: voice, t, speed: speed, local: true)
    }

    private func enqueue(_ text: String, voice: String, _ t: Tongue, speed: Double, local: Bool) {
        let clean = Self.marks.replace(Self.links.replace(text, t == .de ? "ein Link" : "a link"), "")
        guard !clean.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        if local { discardRemote() }
        if !local, speechConfig.ttsEnabled, !speechConfig.effectiveTTSAddress.isEmpty, currentTime >= ttsCooldownUntil {
            remoteQueue.append(RemoteItem(clean: clean, voice: voice, tongue: t, speed: speed))
            playNext()
        } else {
            speakLocal(clean, voice: voice, t, speed: speed)
        }
        updateSounding()
        // Include the text actually queued for local and remote speech,
        // including replies held until after the microphone went quiet.
        if sounding { queuedText(clean) }
    }

    private func speakLocal(_ clean: String, voice: String, _ t: Tongue, speed: Double) {
        #if DEBUG
        if let localForTest { localForTest(clean, t); return }
        #endif
        let u = AVSpeechUtterance(string: clean)
        u.voice = Self.best(voice, t)
        if t == .zh && u.voice == nil { return }  // Leave the text visible instead of using a different spoken language.
        u.rate = Self.rate(for: speed); u.postUtteranceDelay = 0
        guard !u.speechString.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        let id = ObjectIdentifier(u), long = 12 + Double(u.speechString.count) * 0.13
        said[id] = u; queued.append(id)
        updateSounding()
        mouth.speak(u)
        // Should the voice never report back, Terp must not stay deaf for ever.
        last = max(last, Date()).addingTimeInterval(long)
        let end = last
        Task {
            try? await Task.sleep(for: .seconds(end.timeIntervalSinceNow))
            for _ in 0..<600 where queued.contains(id) && mouth.isSpeaking { try? await Task.sleep(for: .seconds(1)) }          // only a slow voice
            over(id)
        }
    }

    /// Each request has its own player, delegate and timeout. A late callback
    /// cannot finish the next clip, even if Stop was immediately followed by Say.
    @MainActor private final class Playback: NSObject, AVAudioPlayerDelegate {
        var task: Task<Void, Never>?
        private var player: AVAudioPlayer?
        private let finish: (Playback, Bool) -> Void

        init(_ finish: @escaping (Playback, Bool) -> Void) { self.finish = finish }

        func play(_ wav: Data) throws -> TimeInterval {
            let p = try AVAudioPlayer(data: wav)
            guard p.duration.isFinite, p.duration > 0, p.duration <= 300 else { throw Down("Invalid speech duration.") }
            player = p
            p.delegate = self
            guard p.play() else { throw Down("Audio playback failed.") }
            return max(4.0, p.duration + 2.0)
        }

        func cancel() {
            task?.cancel(); task = nil
            player?.delegate = nil
            player?.stop(); player = nil
        }

        func complete(_ success: Bool) { finish(self, success) }
        nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
            Task { @MainActor [weak self] in self?.complete(flag) }
        }
        nonisolated func audioPlayerDecodeErrorDidOccur(_ player: AVAudioPlayer, error: (any Error)?) {
            Task { @MainActor [weak self] in self?.complete(false) }
        }
    }

    #if DEBUG
    var localForTest: ((String, Tongue) -> Void)?
    var playbackForTest: ((String, String, String, @escaping (Bool) -> Void) -> Task<Void, Never>)?
    var nowForTest: (() -> Date)?
    #endif

    private var currentTime: Date {
        #if DEBUG
        if let nowForTest { return nowForTest() }
        #endif
        return Date()
    }

    private func playNext() {
        guard playing == nil, queued.isEmpty, !remoteQueue.isEmpty else { return }
        let item = remoteQueue.removeFirst()
        let clip = Playback { [weak self] clip, success in
            guard let self, self.playing === clip else { return }
            self.playing = nil
            clip.cancel()
            if !success {
                self.ttsCooldownUntil = self.currentTime.addingTimeInterval(SpeechServer.retryCooldown)
                let fallback = [item] + self.remoteQueue
                self.remoteQueue.removeAll()
                for line in fallback {
                    self.speakLocal(line.clean, voice: line.voice, line.tongue, speed: line.speed)
                }
            }
            self.playNext()
            self.updateSounding()
        }
        playing = clip
        let config = speechConfig, key = speechKey
        #if DEBUG
        if let playbackForTest {
            clip.task = playbackForTest(item.clean, config.effectiveTTSAddress, key, clip.complete)
            return
        }
        #endif
        clip.task = Task { @MainActor [weak clip] in
            do {
                try Task.checkCancellation()
                let wav = try await SpeechServer.synthesize(text: item.clean, config: config, apiKey: key,
                                                          language: item.tongue, speed: item.speed)
                try Task.checkCancellation()
                guard let clip else { return }
                let limit = try clip.play(wav)
                try await Task.sleep(for: .seconds(limit))
            } catch {
                // A cancelled clip has no fallback. Other errors and timeouts use Apple.
            }
            if !Task.isCancelled { clip?.complete(false) }
        }
    }

    private func discardRemote() {
        remoteQueue.removeAll()
        let clip = playing
        playing = nil
        clip?.cancel()
    }

    private func updateSounding() {
        let active = !queued.isEmpty || playing != nil
        guard sounding != active else { return }
        sounding = active
        changed(active)
    }

    private var said: [ObjectIdentifier: AVSpeechUtterance] = [:]
    /// Silent at once. Says so only if there was something to end, because Terp listens anew after speaking.
    func hush() {
        discardRemote()
        if !queued.isEmpty {
            queued = []; said = [:]; last = .distantPast; mouth.stopSpeaking(at: .immediate)
        }
        updateSounding()
    }
    private func over(_ id: ObjectIdentifier) {
        guard let i = queued.firstIndex(of: id) else { return }
        queued.remove(at: i); said[id] = nil
        if queued.isEmpty { last = .distantPast; playNext(); updateSounding() }
    }
    nonisolated func speechSynthesizer(_ s: AVSpeechSynthesizer, didFinish u: AVSpeechUtterance) { let id = ObjectIdentifier(u); Task { @MainActor in self.over(id) } }
    nonisolated func speechSynthesizer(_ s: AVSpeechSynthesizer, didCancel u: AVSpeechUtterance) { let id = ObjectIdentifier(u); Task { @MainActor in self.over(id) } }
}

/// What macOS has to allow, and how to ask for it.
@MainActor @Observable final class Permits {
    var hands = AXIsProcessTrusted()
    var reach = Trust.reach                      // `hands` is on as soon as it is one app
    var mic = AVCaptureDevice.authorizationStatus(for: .audio) == .authorized
    var picture = CGPreflightScreenCaptureAccess()
    private var askedHands = false
    private var askedPicture = false
    func look() {
        let h = AXIsProcessTrusted(), r = Trust.reach, m = AVCaptureDevice.authorizationStatus(for: .audio) == .authorized, p = CGPreflightScreenCaptureAccess()
        if h != hands { hands = h }; if r != reach { reach = r }; if m != mic { mic = m }; if p != picture { picture = p }
    }
    var enough: Bool { hands && mic }
    var isAppBundle: Bool { Bundle.main.bundleURL.pathExtension == "app" }
    private let readOnlyVolume = (try? Bundle.main.bundleURL.resourceValues(forKeys: [.volumeIsReadOnlyKey]))?.volumeIsReadOnly ?? false
    var appName: String {
        (Bundle.main.object(forInfoDictionaryKey: "CFBundleDisplayName") as? String)
            ?? (Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String)
            ?? "TerpPilot"
    }
    static func open(_ pane: String) {
        let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_\(pane)")!
        if !NSWorkspace.shared.open(url) {
            NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security")!)
        }
    }
    var recovery: HandsPane.Recovery {
        HandsPane.Recovery(Bundle.main.bundleURL, named: appName, reach: reach, asked: askedHands,
                           readOnly: readOnlyVolume, language: InterfaceLanguage.shared.language)
    }
    var handsLabel: String { recovery.label }

    /// Prompting is asynchronous. Recheck on return to TerpPilot, without removing anyone's choices.
    func askHands() {
        look()
        if recovery.install != nil {
            if let folder = FileManager.default.urls(for: .applicationDirectory, in: .localDomainMask).first {
                NSWorkspace.shared.open(folder)
            }
            return
        }
        if recovery.prompt {
            askedHands = true
            _ = AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary)
            look()
        }
        if reach != .all { Self.open("Accessibility") }
    }
    func askMic() { if AVCaptureDevice.authorizationStatus(for: .audio) == .notDetermined { AVCaptureDevice.requestAccess(for: .audio) { _ in Task { @MainActor in self.look() } } } else { Self.open("Microphone") } }
    /// Here, too, the entry of an older build would stand in the way.
    func askPicture() {
        guard !CGPreflightScreenCaptureAccess() else { return look() }
        let first = !askedPicture
        askedPicture = true
        let id = first && isAppBundle ? Bundle.main.bundleIdentifier : nil
        Task.detached {
            if let id {
                let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/bin/tccutil"); p.arguments = ["reset", "ScreenCapture", id]
                p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
                if (try? p.run()) != nil { p.waitUntilExit() }
            }
            await MainActor.run {
                let allowed = CGRequestScreenCaptureAccess()
                self.look()
                if !allowed { Self.open("ScreenCapture") }
            }
        }
    }
}

/// A look at a window, or at a whole display, as it is drawn. The words in it are read on this Mac.
enum Camera {
    /// `keep`: the picture itself may go to the brain. Otherwise only its words are used.
    static func of(_ s: Screen, keep: Bool, language: Tongue = .en, hidden: () -> [(pid: pid_t, at: CGRect)] = { [] }, closed: Closed? = nil) async -> Sight? {
        guard !s.isClosed else { return nil }
        let at = s.place ?? s.frame, app = s.bundle, display = s.display
        guard CGPreflightScreenCaptureAccess(), at.width > 1, let all = try? await SCShareableContent.excludingDesktopWindows(!display, onScreenWindowsOnly: true) else { return nil }
        func near(_ f: CGRect) -> Bool { abs(f.minX - at.minX) < 4 && abs(f.minY - at.minY) < 4 && abs(f.width - at.width) < 4 && abs(f.height - at.height) < 4 }
        let filter: SCContentFilter, rect: CGRect
        if display {
            guard let d = all.displays.first(where: { near($0.frame) }) else { return nil }
            // What is private is left out: by its title, and a page by its address, which only accessibility tells.
            let out = hidden(), secret = all.windows.filter { w in
                guard let a = w.owningApplication else { return false }
                return a.processID == getpid() || MacDesktop.offLimits(a.bundleIdentifier) || closed?.cover(app: a.applicationName, bundle: a.bundleIdentifier, title: w.title ?? "", browser: MacDesktop.isBrowser(a.bundleIdentifier)) != nil
                    || out.contains { $0.pid == a.processID && abs($0.at.minX - w.frame.minX) < 4 && abs($0.at.minY - w.frame.minY) < 4 && abs($0.at.width - w.frame.width) < 4 && abs($0.at.height - w.frame.height) < 4 }
            }
            rect = d.frame; filter = SCContentFilter(display: d, excludingWindows: secret)
        } else {
            // Exactly the window that this is about, or none.
            guard !app.isEmpty || s.key < 0, !MacDesktop.offLimits(app), case let hits = all.windows.filter({ s.key < 0 ? Int($0.windowID) == -s.key : $0.owningApplication?.bundleIdentifier == app && near($0.frame) }), let w = hits.count == 1 ? hits[0] : hits.first(where: { $0.title == s.title }) else { return nil }
            rect = w.frame; filter = SCContentFilter(desktopIndependentWindow: w)
        }
        let c = SCStreamConfiguration(), scale = min(2, 1900 / max(rect.width, rect.height))
        c.width = Int(rect.width * scale); c.height = Int(rect.height * scale); c.showsCursor = false; c.ignoreShadowsSingleWindow = true
        guard let i = try? await SCScreenshotManager.captureImage(contentFilter: filter, configuration: c) else { return nil }
        return await Task.detached { Eyes.read(i, frame: rect, keep: keep, language: language) }.value
    }
}

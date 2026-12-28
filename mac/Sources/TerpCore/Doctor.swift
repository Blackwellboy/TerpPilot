import Foundation

/// Is everything here that Terp needs? What was found is plain data (`Facts`), so what follows from it can be tested anywhere.
/// The looking itself is in the app, in DoctorChecks.swift. It opens nothing, changes nothing and asks macOS for nothing.
public enum Doctor {
    public struct Check: Codable, Equatable, Sendable {
        public var name: String, ok: Bool, needed: Bool, seen: String, fix: String
        public init(_ name: String, _ ok: Bool, seen: String = "", fix: String = "", needed: Bool = true) {
            self.name = name; self.ok = ok; self.needed = needed; self.seen = seen; self.fix = ok ? "" : fix
        }
        var bad: Bool { !ok && needed }
        var mark: String { ok ? "PASS" : needed ? "FIX " : "NOTE" }
    }

    /// `unknown`: macOS answers for the program that started this one, such as Terminal, so the answer would be about that.
    public enum Permit: Sendable { case yes, no, unasked, unknown }
    /// Screen Recording lets Terp read drawn text locally. Sending an image
    /// also depends on the selected brain and the Pictures switch.
    public enum WindowInput: Sendable {
        case apple, antigravity, textServer, images

        public func sharing(pictures: Bool, language: Tongue = .en) -> String {
            if language == .fr {
                switch self {
                case .apple: return "Apple Intelligence utilise uniquement le texte sur ce Mac"
                case .antigravity: return "Antigravity accepte uniquement du texte. Même si les captures sont désactivées, le texte des fenêtres peut être envoyé à Google"
                case .textServer: return "Votre serveur accepte uniquement du texte. Même si les captures sont désactivées, il peut recevoir le texte des fenêtres"
                case .images: return pictures
                    ? "Si l’accès à l’écran est autorisé, Terp peut envoyer les captures et le texte des fenêtres au modèle sélectionné"
                    : "Le modèle sélectionné peut recevoir le texte même si les captures sont désactivées. Activez les captures pour partager aussi les images"
                }
            }
            return switch self {
            case .apple: "Apple Intelligence uses only the words, on this Mac"
            case .antigravity: "Antigravity accepts text only. Words read from windows can go to Google even with Pictures off"
            case .textServer: "Your server is set to text only. Words read from windows can go to it even with Pictures off"
            case .images: pictures
                ? "With screen access, Terp can send pictures and words from windows to the selected brain"
                : "With Pictures off, the selected brain can still receive words. Turn on Pictures to share images too"
            }
        }
    }

    public static let captureHelp = "Optional for ordinary controls. Allows screenshots and lets Terp read text drawn in windows on this Mac, even with Pictures off."
    public static let captureFix = "For screen access, turn on TerpPilot in System Settings → Privacy & Security → Screen & System Audio Recording, then quit and reopen TerpPilot"

    public enum Signature: Sendable { case none, broken, adhoc, certificate }
    /// `key`: signed in with a key that costs per use, where a plan was meant.
    public enum Sign: Sendable { case notNeeded, yes, no, key, unknown }

    /// A setting, never the level of a recording. Some devices expose neither control.
    public struct Input: Sendable {
        let way: SoundDevice.Way, muted: Bool?, gain: Float?
        var source: String {
            switch way {
            case .builtIn: "built-in input"
            case .bluetooth: "Bluetooth input"
            case .usb: "USB input"
            case .made: "virtual or aggregate input"
            default: "default input"
            }
        }
    }

    /// What was found on this Mac. It starts as a Mac where all is well.
    public struct Facts: Sendable {
        public var system = "26.0", major = 26, silicon = true
        public var place = "/Applications/TerpPilot.app", home = "/Users/me", readOnly = false
        public var signature = Signature.certificate
        public var hands = Permit.yes, mic = Permit.yes, microphone = true, picture = Permit.yes, pictures = false
        public var windowInput = WindowInput.apple
        private(set) var selectedAppsOnly = false
        public mutating func accessibility(_ reach: Trust.Reach) {
            hands = reach == .none ? .no : .yes
            selectedAppsOnly = reach == .some
        }
        public var input: Input?
        /// The apps that Terp steers by AppleScript, by name.
        public var automation: [(app: String, permit: Permit)] = []
        /// `speech`: this Mac can turn speech into text. `model`: its model is here already.
        public var speech = true, model = true
        public var language = Tongue.en
        var supportsLanguage = true, serverSpeech = false
        public mutating func recognition(_ language: Tongue, available: Bool, locale: Locale?, installed: [Locale], server: SpeechServerConfig = .init()) {
            self.language = language; speech = available
            // Match Ears.beginBatch for Talk. Do not keep a server address, model name or key.
            serverSpeech = server.enabled && !server.address.trimmingCharacters(in: .whitespaces).isEmpty
            supportsLanguage = locale.map { language.fits($0.identifier) } ?? false
            model = supportsLanguage && installed.contains { $0.identifier(.bcp47) == locale?.identifier(.bcp47) }
        }
        public var brain = "", trouble: String?, untried = false, signed = Sign.notNeeded
        /// Nothing: not known from here.
        public var shortcut: Bool? = true
        public var shortcutName = "⌃⌥L", speaks = true, voice = true
        // Registration is observable inside the running app. A command-line
        // report cannot infer it from the Talk key or the saved preference.
        fileprivate var pen: Check?
        public mutating func dictation(preferred: Int?, active: Int?) {
            let keys = TalkShortcut.pens
            let retry = "In Settings under Talking, retry Dictation or choose another key"
            guard let active, keys.indices.contains(active) else {
                pen = Check(Doctor.dictationKey, false, seen: "no key registered", fix: retry, needed: false)
                return
            }
            let key = keys[active].name
            let wanted = preferred ?? 0
            if active == wanted {
                pen = Check(Doctor.dictationKey, true, seen: "\(key) registered", needed: false)
            } else {
                let requested = keys.indices.contains(wanted) ? keys[wanted].name : "saved key"
                let state = preferred == nil ? "automatic fallback" : "previous key retained"
                pen = Check(Doctor.dictationKey, false, seen: "\(key) registered (\(state), \(requested) unavailable)",
                            fix: retry, needed: false)
            }
        }
        public var free: Int64? = 50_000_000_000, writable = true
        public init() {}
    }

    static let elsewhere = "In TerpPilot open Settings and press Check everything: here macOS answers for the program that started this check"

    public static func checks(_ f: Facts) -> [Check] {
        var all = [Check("macOS", f.major >= 26, seen: f.system, fix: "TerpPilot needs macOS 26 or newer. System Settings, General, Software Update shows whether this Mac can have it"),
                   Check("Apple silicon", f.silicon, fix: "TerpPilot needs a Mac with an M1 chip or newer"), place(f), signature(f.signature)]
        let hands = f.place.hasSuffix(".app")
            ? "Turn on the copy shown by Show app in TerpPilot Settings. Already on? Quit and reopen that copy. If still blocked, remove the old entry, add this copy and reopen it"
            : "macOS checks the terminal that started TerpPilot. To grant access to TerpPilot alone, build and open the app"
        let installation = HandsPane.Installation(f.place, readOnly: f.readOnly)
        if f.hands == .yes && f.selectedAppsOnly {
            all.append(Check("Accessibility", false, seen: selected,
                             fix: "If dictation cannot insert text in an app you want to use, check that app under “Choose Apps” in \(HandsPane.place())",
                             needed: false))
        } else {
            all.append(permit("Accessibility", f.hands, fix: installation?.fix ?? "\(HandsPane.place()). \(hands)"))
        }
        let microphoneRecovery = f.place.hasSuffix(".app")
            ? "switch TerpPilot on"
            : "switch on the terminal or app that started TerpPilot"
        all.append(permit("Microphone allowed", f.mic, fix: "System Settings, Privacy & Security, Microphone: \(microphoneRecovery). Until then you can type"))
        all.append(microphone(f))
        all.append(screenRecording(f))
        for a in f.automation {
            let what = "Controlling \(a.app)"
            switch a.permit {
            case .yes: all.append(Check(what, true))
            case .unasked: all.append(Check(what, true, seen: "not known until it is used. macOS asks the first time"))
            case .no: all.append(Check(what, false, fix: "System Settings, Privacy & Security, Automation: switch on \(a.app) below TerpPilot", needed: false))
            case .unknown: all.append(Check(what, false, seen: "not known from here", fix: elsewhere, needed: false))
            }
        }
        if f.serverSpeech {
            all.append(Check(server, false, seen: "selected for Talk. Not contacted", fix: "To test it, press Try under Use your own speech server in Settings", needed: false))
        }
        all.append(recognition(f))
        all += brain(f)
        if let free = f.shortcut { all.append(Check("Shortcut", free, seen: f.shortcutName, fix: "Retry or choose a different shortcut in TerpPilot's Settings, under Talking")) }
        else { all.append(Check("Shortcut", false, seen: "\(f.shortcutName), not known from here whether it is free", fix: elsewhere, needed: false)) }
        if let pen = f.pen { all.append(pen) }
        else if f.shortcut == nil { all.append(Check(dictationKey, false, seen: "registration not known from here", fix: elsewhere, needed: false)) }
        if f.speaks { all.append(Check("\(f.language.english) voice", f.voice, fix: "In System Settings under Accessibility, Spoken Content, add a voice for \(f.language.english)", needed: false)) }
        if let b = f.free { all.append(Check("Disk space", b >= 2_000_000_000, seen: size(b), fix: "Empty the Trash or move something big away. System Settings, General, Storage shows what is big", needed: b < 300_000_000)) }
        all.append(Check("Its own folder", f.writable, fix: "Settings and history cannot be saved. In your Library, Application Support, select the folder TerpPilot, press ⌘I, and allow yourself to read and write"))
        return all
    }

    private static let dictationKey = "Dictation shortcut"
    private static let server = "Speech server"
    private static let selected = "access is limited to selected apps"
    private static func recognition(_ f: Facts) -> Check {
        let name = f.serverSpeech ? "Apple model for fallback and spoken approvals" : "Speech recognition"
        if !f.speech {
            return Check(name, false, seen: "Apple speech recognition is unavailable", fix: "You can still type and use the buttons for approvals", needed: !f.serverSpeech)
        }
        if !f.supportsLanguage {
            return Check(name, false, seen: "macOS cannot transcribe \(f.language.english) here", fix: "Choose another language in TerpPilot Settings under Talking, or type instead", needed: !f.serverSpeech)
        }
        let seen = "\(f.language.english) model " + (f.model ? "installed" : "not installed yet")
        let fix: String
        if f.serverSpeech {
            fix = "Use the buttons for approvals. To request the Apple model, first turn off Use your own speech server, then start Talk online with microphone access"
        } else if f.mic != .yes {
            fix = "Check microphone access in TerpPilot Settings first. Then start Talk online to request the Apple speech model"
        } else {
            fix = "Start Talk online to request the Apple speech model"
        }
        return Check(name, f.model, seen: seen, fix: fix, needed: false)
    }

    private static func microphone(_ f: Facts) -> Check {
        let settings = "System Settings → Sound → Input"
        guard f.microphone else { return Check("Microphone", false, seen: "no default input found", fix: "Connect a microphone or headset and choose it in \(settings). You can also type", needed: false) }
        let source = f.input?.source ?? "default input"
        if f.input?.muted == true {
            return Check("Microphone", false, seen: "\(source) is muted", fix: "Unmute the microphone or choose another in \(settings)", needed: false)
        }
        if f.input?.gain == 0 {
            return Check("Microphone", false, seen: "\(source) volume is zero", fix: "Raise Input volume in \(settings) or choose another microphone", needed: false)
        }
        return Check("Microphone", true, seen: "\(source) detected. Audio not tested. In \(settings), choose your microphone and watch Input level as you speak")
    }

    private static func screenRecording(_ f: Facts) -> Check {
        let name = "Screen Recording"
        guard f.picture != .unknown else { return Check(name, false, seen: "not known from here", fix: elsewhere, needed: false) }
        let allowed = f.picture == .yes
        let access = allowed ? "allowed" : "unavailable for screenshots and reading drawn text on this Mac"
        let sharing = f.windowInput.sharing(pictures: f.pictures)
        return Check(name, allowed, seen: "\(access). \(sharing)", fix: captureFix,
                     needed: f.pictures && f.windowInput == .images)
    }

    private static func permit(_ name: String, _ p: Permit, fix: String) -> Check {
        switch p {
        case .yes: Check(name, true)
        case .no: Check(name, false, seen: "not allowed", fix: fix)
        case .unasked: Check(name, false, seen: "not asked for yet", fix: "Press Allow in TerpPilot's Settings, under What Terp may do")
        case .unknown: Check(name, false, seen: "not known from here", fix: elsewhere, needed: false)
        }
    }
    /// Only ever says what kind of place it is, not its path.
    private static func place(_ f: Facts) -> Check {
        let n = "Where it is"
        if let issue = HandsPane.Installation(f.place, readOnly: f.readOnly) {
            return Check(n, false, seen: issue.seen, fix: issue.fix)
        }
        if !f.place.hasSuffix(".app") { return Check(n, false, seen: "not an app, but a program from a build folder", fix: "For daily use, run ./build.sh --install in the folder mac", needed: false) }
        if f.place.hasPrefix("/Applications/") || f.place.hasPrefix(f.home + "/Applications/") { return Check(n, true, seen: "in Applications") }
        return Check(n, false, seen: f.place.hasPrefix("/Volumes/") ? "on another disk" : "outside of Applications", fix: "It works there, but its permissions hold better in Applications: quit it, drag it there in the Finder, and open it again", needed: false)
    }
    private static func signature(_ s: Signature) -> Check {
        let again = "Build it again with ./build.sh --install, or get a fresh copy"
        switch s {
        case .certificate: return Check("Signature", true, seen: "with a certificate")
        case .adhoc: return Check("Signature", true, seen: "for this Mac only, so after each new build macOS wants its permissions again")
        case .broken: return Check("Signature", false, seen: "something in the app was changed after it was signed", fix: again)
        case .none: return Check("Signature", false, seen: "none, so macOS keeps no permission for it", fix: again)
        }
    }
    private static func brain(_ f: Facts) -> [Check] {
        guard !f.brain.isEmpty else { return [] }
        if let t = f.trouble { return [Check("Brain, \(f.brain)", false, seen: t, fix: "Settings, Brain: put it right there, or choose another one. Short commands work without it")] }
        let test = f.brain == "Claude Code" ? "Try steps model" : "Try this brain"
        let blocked = f.brain == "Claude Code" && f.untried && f.signed != .yes
        let detail = blocked ? "model not asked. Verify sign-in before using \(test)" : "model not asked. Press \(test) in Settings to test it"
        var all = [Check("Brain, \(f.brain)", !blocked, seen: f.untried ? detail : "", fix: "Check Claude Code sign-in below", needed: !blocked)]
        switch f.signed {
        case .notNeeded: break
        case .yes: all.append(Check(signin, true))
        case .no: all.append(Check(signin, false, fix: f.brain == "ChatGPT" ? "Run codex login in Terminal and choose ChatGPT" : "Press Sign in in TerpPilot's Settings, under Brain"))
        case .key: all.append(Check(signin, false, seen: "API access can cost per use", fix: f.brain == "Claude Code" ? "Press Sign in under Settings, Brain and choose your Claude plan" : "Run codex login in Terminal and choose your ChatGPT plan"))
        case .unknown:
            if f.brain == "Claude Code" {
                all.append(Check("Claude Code account check", false, seen: "could not verify Claude Code sign-in", fix: "Check your account and plan in Claude Code, then run Check everything again"))
            } else {
                all.append(Check(signin, false, seen: "it did not say", fix: "Press \(test) in TerpPilot's Settings", needed: false))
            }
        }
        return all
    }
    private static let signin = "Signed in"
    static func size(_ b: Int64) -> String { b >= 1_000_000_000 ? "\(b / 1_000_000_000) GB free" : "\(b / 1_000_000) MB free" }

    // MARK: how it is told

    public static func fine(_ all: [Check]) -> Bool { !all.contains { $0.bad } }
    /// For whoever started it: 0 nothing needed is missing, 2 only a sign-in is, 1 anything else.
    public static func code(_ all: [Check]) -> Int32 { fine(all) ? 0 : all.allSatisfy { !$0.bad || $0.name == signin } ? 2 : 1 }

    public static func text(_ all: [Check]) -> String {
        let lines = all.map { c in "    \(c.mark)  \(c.name)\(c.seen.isEmpty ? "" : ": " + c.seen)" + (c.ok ? "" : "\n          \(c.fix)") }
        return (lines + ["", verdict(all)]).joined(separator: "\n")
    }
    /// Keep the same voice and dictation notes in the heading and the spoken answer.
    private static func voiceSummary(_ all: [Check]) -> (heading: String, spoken: String)? {
        let notes = all.filter { !$0.ok && !$0.needed }
        var parts: [(heading: String, brief: String, detail: String)] = []
        if let mic = notes.first(where: { $0.name == "Microphone" }) {
            parts.append(("Check the microphone for voice input", mic.fix, "For voice input, check the microphone. \(mic.fix)"))
        }
        if let access = notes.first(where: { $0.name == "Accessibility" && $0.seen == selected }) {
            parts.append(("Accessibility is limited to selected apps",
                          "If dictation is blocked, check your selected apps under “Choose Apps” in System Settings",
                          "I can work in selected apps only. \(access.fix)"))
        }
        if let pen = notes.first(where: { $0.name == dictationKey && $0.fix != elsewhere }) {
            let spoken = pen.seen.replacingOccurrences(of: "⌃⌥", with: "Control Option ")
            let brief = "For dictation, " + spoken
            parts.append(("Check the dictation shortcut", brief, brief + ". " + pen.fix))
        }
        if let speech = notes.first(where: { $0.name == server }) {
            parts.append(("Speech server not tested", "I didn't test the speech server", "I didn't test the speech server. \(speech.fix)"))
        }
        guard let first = parts.first else { return nil }
        let spoken = parts.count == 1 ? first.detail : parts.map { $0.brief }.joined(separator: ". ")
        return (parts.map { $0.heading }.joined(separator: ". "), spoken + ".")
    }
    public static func verdict(_ all: [Check]) -> String {
        let n = all.filter(\.bad).count
        if n > 0 { return "Not right yet: \(n)" }
        return voiceSummary(all)?.heading ?? "All that it needs is here"
    }
    public static func json(_ all: [Check]) -> String {
        struct Out: Codable { var ok: Bool, checks: [Check] }
        let j = JSONEncoder(); j.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return (try? j.encode(Out(ok: fine(all), checks: all))).map { String(decoding: $0, as: UTF8.self) } ?? #"{"ok": false, "checks": []}"#
    }
    /// Give required fixes first, then a short summary when there are only notes.
    public static func spoken(_ all: [Check]) -> String {
        let bad = all.filter(\.bad), notes = all.filter { !$0.ok && !$0.needed }
        func one(_ c: Check) -> String { "\(c.name): \(c.fix.prefix(1).lowercased() + c.fix.dropFirst())." }
        if let first = bad.first { return bad.count == 1 ? "One thing is not right. " + one(first) : "\(bad.count) things are not right. The first is \(one(first)) Check everything in my Settings shows the rest." }
        let shortcut = all.first { $0.name == dictationKey && $0.ok }.map {
            " For dictation, " + $0.seen.replacingOccurrences(of: "⌃⌥", with: "Control Option ") + "."
        } ?? ""
        if let summary = voiceSummary(all) { return summary.spoken + shortcut }
        if let first = notes.first {
            // Optional screen access should not displace a concrete setup fix.
            let advice = first.fix == captureFix
                ? notes.first { !$0.fix.isEmpty && $0.fix != captureFix && $0.fix != elsewhere } ?? first
                : first
            return "Everything I need is here. " + (notes.count == 1 ? "One thing could be better. " : "\(notes.count) things could be better. ") + one(advice) + shortcut
        }
        return "I checked, and everything I need is here." + shortcut
    }

    // MARK: the report

    /// The revision is optional on copies built from a source archive.
    /// Do not put arbitrary build-machine text into a shareable report.
    public static func buildDescription(_ info: [String: Any]) -> String {
        let version = info["CFBundleShortVersionString"] as? String ?? "from a build folder"
        let number = info["CFBundleVersion"] as? String ?? ""
        let name = "TerpPilot for Mac \(version)" + (number.isEmpty ? "" : " (\(number))")
        guard let revision = info["TerpPilotRevision"] as? String,
              Rule(#"[0-9a-f]{12}(?:-modified)?"#).full(revision) != nil else { return name }
        return name + " · " + revision
    }

    /// To paste into a request for help. `facts`: what kind of Mac this is, a line each. Nothing is sent anywhere.
    public static func report(_ all: [Check], facts: [String], names: [String], secrets: [String]) -> String {
        func c(_ t: String) -> String { clean(t, names: names, secrets: secrets) }
        return (facts.map(c) + [verdict(all)] + all.map { "\($0.mark)  \(c($0.name))" + ($0.seen.isEmpty ? "" : ": " + c($0.seen).cut(200)) }).joined(separator: "\n") + "\n"
    }

    private static let keys = Rule(#"\bbearer\s+\S+|\beyJ[\w.-]{10,}|\b(?:sk|pk|rk|gh[pousr]|github_pat|hf|xox[abeprs]|AIza)[-_]?[\w-]{12,}|(?<![\w/+-])(?=[\w/+]*\d)(?=[\w/+]*[a-z])[\w/+]{32,}={0,2}|\b(?=\w*\d)(?=\w*[a-z])[a-z\d_]{24,}\b|\b[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}\b"#, .caseInsensitive)
    private static let told = Rule(#"\b((?:api[ _-]?)?key|token|secret|password|passwd)(["']?\s*[:=]\s*)(?!<)\S+"#, .caseInsensitive)
    private static let mail = Rule(#"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"#)
    private static let web = Rule(#"\b([a-z][a-z\d+.-]*://)(?!(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?(?:/v1)?/?(?:[\s,;)]|\.?$|\.\s))\S+"#, .caseInsensitive)
    /// Up to the next sign that ends a path. Names of folders have blanks in them, so rather too much goes than too little.
    private static let path = Rule(#"(?:\bfile:/+|(?<![\w/:.~>])(?:~/|/(?=[\w.\x{E000}])))[^,;:"<>|()]*?(?=[,;:"<>|()]|\.\s|\.?$)"#)
    private static let address = Rule(#"(?<![\d.])(?!127\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])|\b[\w-]+\.(?:local|lan|home|internal|corp|ts\.net)\b|(?<![\w:])(?!::1\b)(?:[\da-f]{0,4}:){2,7}[\da-f]{1,4}(?:%\w+)?(?![\w:])"#, .caseInsensitive)
    private static let words = Rule(#"[^\s,]+"#)

    /// Without what is nobody's business: who somebody is, folders, addresses, keys. Rather too much taken out than too little.
    public static func clean(_ text: String, names: [String], secrets: [String]) -> String {
        var t = text.flat.replacingOccurrences(of: "’", with: "'")
        for s in secrets.sorted(by: { $0.count > $1.count }) where s.count > 7 { t = t.replacingOccurrences(of: s, with: "<key>") }
        t = told.replace(keys.replace(t, "<key>"), "$1$2<key>")
        t = mail.replace(t, "<e-mail>")
        // The whole name and each part of it, the longest first. A sign of its own stands in for it until the paths are gone.
        let who = names.map { $0.flat.replacingOccurrences(of: "’", with: "'") }
        let parts = Set(who + who.flatMap { words.all($0).map { m in String(m.groups[0] ?? "") } }).filter { $0.count > 1 }
        for n in parts.sorted(by: { $0.count > $1.count }) where !common.contains(n.lowercased()) {
            t = Rule(#"(?<!\p{L})"# + NSRegularExpression.escapedPattern(for: n) + #"(?:'?s)?(?!\p{L})"#, .caseInsensitive).replace(t, "\u{E000}")
        }
        t = web.replace(path.replace(t, "<folder>"), "$1<address>")
        return address.replace(t, "<address>").replacingOccurrences(of: "\u{E000}", with: "<name>")
    }
    /// Parts of a computer's name that say nothing about anybody.
    private static let common: Set<String> = ["mac", "macbook", "imac", "studio", "mini", "pro", "air", "max", "ultra", "the", "of", "local", "macbook pro", "macbook air", "mac mini", "mac studio"]

    // MARK: from the engine

    /// Does the looking. The app sets it; nothing: there is no app, as in tests.
    nonisolated(unsafe) public static var look: (@Sendable () async -> [Check])?

    /// Waits for it, but not for ever: a program that is asked something may hang.
    public static func wait(_ seconds: Double, stopped: () throws -> Void = {}, _ work: @escaping @Sendable () async -> [Check]) throws -> [Check] {
        let box = Locked<[Check]?>(wrappedValue: nil), end = Date().addingTimeInterval(seconds)
        let t = Task.detached { box.wrappedValue = await work() }
        while Date() < end {
            if let got = box.wrappedValue { return got }
            do { try stopped() } catch { t.cancel(); throw error }
            Thread.sleep(forTimeInterval: 0.03)
        }
        t.cancel()
        throw Trouble("the check took too long. Something that I asked does not answer")
    }
}

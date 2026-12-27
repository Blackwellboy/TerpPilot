import AppKit
import AVFoundation
import Security
import Speech
import SwiftUI
import SystemConfiguration
import TerpCore

/// Looks at this Mac for `Doctor`, which decides what follows from it. Everything here only asks how things are:
/// nothing in it may make macOS show a question, open the microphone, read a key or take a picture.
enum DoctorChecks {
    /// `own`: macOS answers about permissions for TerpPilot itself. When Terminal started this program, it answers for Terminal.
    static func facts(_ p: Preferences, shortcut: Bool?, own: Bool) async -> Doctor.Facts {
        var f = Doctor.Facts()
        let v = ProcessInfo.processInfo.operatingSystemVersion
        f.major = v.majorVersion; f.system = system
        f.silicon = number("hw.optional.arm64") == 1
        let at = Bundle.main.bundleURL, home = FileManager.default.homeDirectoryForCurrentUser
        f.place = at.path; f.home = home.path
        f.readOnly = (try? at.resourceValues(forKeys: [.volumeIsReadOnlyKey]))?.volumeIsReadOnly ?? false
        f.signature = signature()

        if own {
            f.accessibility(Trust.reach)
            f.mic = microphone()
            f.picture = CGPreflightScreenCaptureAccess() ? .yes : .no
            f.automation = [("System Events", automation("com.apple.systemevents")), ("Finder", automation("com.apple.finder"))]
        } else {
            f.hands = .unknown; f.mic = .unknown; f.picture = .unknown
        }
        f.input = DoctorMac.selectedInput()
        f.microphone = f.input != nil || AVCaptureDevice.default(for: .audio) != nil
        f.pictures = p.pictures
        f.windowInput = p.windowInput

        let available = SpeechTranscriber.isAvailable
        let locale = available ? await Ears.locale(p.language) : nil
        let installed: [Locale] = locale == nil ? [] : await SpeechTranscriber.installedLocales
        f.recognition(p.language, available: available, locale: locale, installed: installed, server: p.speechServer)

        f.brain = p.brain.title
        await brain(p, &f)

        f.shortcut = shortcut
        f.shortcutName = Shortcut.choices.indices.contains(p.shortcut) ? Shortcut.choices[p.shortcut].name : "Unknown shortcut"
        f.speaks = p.speaks
        f.voice = AVSpeechSynthesisVoice.speechVoices().contains { p.language.fits($0.language) }
        f.free = (try? home.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]))?.volumeAvailableCapacityForImportantUsage
        // Not there yet is fine: the first start makes it.
        f.writable = !FileManager.default.fileExists(atPath: folder.path) || FileManager.default.isWritableFile(atPath: folder.path)
        return f
    }

    private static func brain(_ p: Preferences, _ f: inout Doctor.Facts) async {
        if let no = p.brain.missing { f.trouble = no; return }
        switch p.brain {
        case .apple: break
        case .chatgpt: f.untried = true; f.signed = await DoctorMac.codex()
        case .claude: await DoctorMac.claude(&f, steps: p.claudeModel, questions: p.thinkerModel)
        case .antigravity: f.untried = true; f.signed = await p.brain.login?.status() ?? .unknown
        case .anthropic:
            f.untried = true
            if !keeps("anthropic") { f.trouble = "It has no key yet." }
        case .server:
            f.brain += p.serverModel.isEmpty ? "" : ", " + p.serverModel
            if p.serverModel.isEmpty { f.trouble = "No model is named yet."; return }
            // Only this Mac itself is asked. For any other machine macOS might want a permission for the local network first.
            guard let h = URL(string: p.serverAddress)?.host, ["127.0.0.1", "localhost", "::1"].contains(h) else { f.untried = true; return }
            do {
                let probe = try await WebBrain.probeModels(address: p.serverAddress, key: "")
                try checkModels(probe, p, &f, hasKey: keeps(Keychain.server(p.serverAddress)))
            } catch {
                f.trouble = (error as? Down)?.description ?? "It does not answer."
            }
        }
    }

    /// Only a challenge at the configured route warrants checking whether a
    /// key exists. Doctor never reads the key or changes the address.
    static func checkModels(_ probe: WebBrain.ModelProbe, _ p: Preferences, _ f: inout Doctor.Facts,
                            hasKey: @autoclosure () -> Bool) throws {
        switch probe {
        case .listed(let address, let names):
            f.trouble = try modelTrouble(p, (address, names))
        case .needsKey(_, viaFallback: true):
            f.trouble = "The configured address returned no model list and /v1 denied access. Check the key and use Find models in Settings under Brain."
        case .needsKey(let host, viaFallback: false):
            if hasKey() { f.untried = true } else { f.trouble = "\(host) wants a key." }
        }
    }

    /// Doctor never changes Settings. Chat will still use the configured base.
    static func modelTrouble(_ p: Preferences, _ found: (address: String, names: [String])) throws -> String? {
        guard try WebBrain.serverBase(p.serverAddress) == found.address else {
            return "The server lists models under /v1. Use Find models in Settings under Brain to update the address."
        }
        if found.names.isEmpty { return "The server answers but has no model yet." }
        if !found.names.contains(p.serverModel), !found.names.contains(p.serverModel + ":latest") {
            return "The server answers, but does not have this model."
        }
        return nil
    }

    // MARK: asking macOS, without its asking anybody

    private static func microphone() -> Doctor.Permit {
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .authorized: return .yes
        case .notDetermined: return .unasked
        default: return .no
        }
    }
    /// The last `false` is what keeps macOS from asking the user. An app that is not running gives no answer, and is not started for this.
    private static func automation(_ id: String) -> Doctor.Permit {
        let to = NSAppleEventDescriptor(bundleIdentifier: id)
        guard let at = to.aeDesc else { return .unasked }
        let s: OSStatus = withExtendedLifetime(to) { AEDeterminePermissionToAutomateTarget(at, typeWildCard, typeWildCard, false) }
        return s == noErr ? .yes : s == -1743 ? .no : .unasked           // errAEEventNotPermitted
    }
    private static func signature() -> Doctor.Signature {
        let bundle = Bundle.main.bundleURL, me: URL = bundle.pathExtension == "app" ? bundle : Bundle.main.executableURL ?? bundle
        var code: SecStaticCode?
        guard SecStaticCodeCreateWithPath(me as CFURL, SecCSFlags(), &code) == errSecSuccess, let code else { return .none }
        var info: CFDictionary?
        guard SecCodeCopySigningInformation(code, SecCSFlags(rawValue: kSecCSSigningInformation), &info) == errSecSuccess, let all = info as? [String: Any], all[kSecCodeInfoIdentifier as String] != nil else { return .none }
        guard SecStaticCodeCheckValidity(code, SecCSFlags(), nil) == errSecSuccess else { return .broken }
        let flags = (all[kSecCodeInfoFlags as String] as? NSNumber)?.uint32Value ?? 0
        return flags & 2 != 0 ? .adhoc : .certificate                    // kSecCodeSignatureAdhoc
    }
    /// Is there such a key? It is not read, so the Keychain has nothing to ask.
    private static func keeps(_ name: String) -> Bool {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "com.onlyterp.TerpPilot", kSecAttrAccount as String: name]
        return SecItemCopyMatching(q as CFDictionary, nil) == errSecSuccess
    }
    private static func number(_ name: String) -> Int32 {
        var n: Int32 = 0, size = MemoryLayout<Int32>.size
        return sysctlbyname(name, &n, &size, nil, 0) == 0 ? n : 0
    }
    private static func word(_ name: String) -> String {
        var size = 0
        guard sysctlbyname(name, nil, &size, nil, 0) == 0, size > 0 else { return "" }
        var b = [UInt8](repeating: 0, count: size)
        guard sysctlbyname(name, &b, &size, nil, 0) == 0 else { return "" }
        return String(decoding: b.prefix { $0 != 0 }, as: UTF8.self)
    }
    private static var system: String { ProcessInfo.processInfo.operatingSystemVersionString }

    // MARK: the report

    static func report(_ all: [Doctor.Check]) async -> String {
        let screens: [String] = await MainActor.run { NSScreen.screens.map { "\(Int($0.frame.width)) x \(Int($0.frame.height)) at \(Int($0.backingScaleFactor))x" } }
        let info = Bundle.main.infoDictionary ?? [:]
        let build = Doctor.buildDescription(info)
        let memory = ProcessInfo.processInfo.physicalMemory / 1_073_741_824
        let lines = [build, "macOS \(system)", "Chip: " + word("machdep.cpu.brand_string"), "Memory: \(memory) GB", "Screens: " + screens.joined(separator: ", ")]
        var host = [CChar](repeating: 0, count: 256)
        gethostname(&host, 255)
        let computer = SCDynamicStoreCopyComputerName(nil, nil) as String? ?? ""
        let machine = String(cString: host)
        let names = [NSUserName(), NSFullUserName(), computer, machine, machine.components(separatedBy: ".")[0]]
        let hidden = Rule("key|token|secret|passw", .caseInsensitive)
        let secrets = ProcessInfo.processInfo.environment.filter { hidden.has($0.key) }.map { $0.value }
        return Doctor.report(all, facts: lines, names: names, secrets: secrets)
    }

    // MARK: in the app

    @MainActor static func look(_ t: Assistant) async -> [Doctor.Check] {
        let p = t.prefs, active = t.shortcut
        var f = await Task.detached { await facts(p, shortcut: active != nil, own: true) }.value
        if let active { f.shortcutName = active }
        f.dictation(preferred: t.prefs.penShortcut, active: t.penShortcutIndex)
        return Doctor.checks(f)
    }
    /// So that "is everything working?" can be answered.
    @MainActor static func ready(_ t: Assistant) {
        Doctor.look = { [weak t] in
            guard let t else { return [] }
            return await look(t)
        }
    }

    // MARK: on the command line

    private static var folder: URL { FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("TerpPilot", isDirectory: true) }
    /// The settings as they are. `Store` would make its folder and put a file aside that it cannot read.
    private static func settings() -> Preferences {
        guard let d = try? Data(contentsOf: folder.appendingPathComponent("settings.json")), let p = try? JSONDecoder().decode(Preferences.self, from: d) else { return Preferences() }
        return p
    }
    /// TerpPilot --doctor [--json | --report]
    static func serve(_ arguments: [String]) -> Never {
        Task.detached {
            let late = Task { try await Task.sleep(for: .seconds(45)); FileHandle.standardError.write(Data("The check took too long. Something that was asked does not answer.\n".utf8)); exit(1) }
            let f = await facts(settings(), shortcut: nil, own: getppid() == 1)
            let all = Doctor.checks(f)
            if arguments.contains("--json") { print(Doctor.json(all)) }
            else if arguments.contains("--report") { print(await report(all)) }
            else { print(Doctor.text(all)) }
            late.cancel(); fflush(stdout)
            exit(Doctor.code(all))
        }
        dispatchMain()
    }
}

/// interfaceText("Check everything", "Tout vérifier") and interfaceText("Copy report", "Copier le rapport"), with what was found below.
struct DoctorView: View {
    var terp: Assistant
    @State private var found: [Doctor.Check] = []
    @State private var looking = false
    @State private var copied = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Heading(text: interfaceText("Is everything working?", "Diagnostic"))
            Block {
                HStack(spacing: 10) {
                    Text(line).font(.system(size: 13)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 12)
                    Button(looking ? interfaceText("Looking", "Vérification…") : interfaceText("Check everything", "Tout vérifier")) { Task { await look() } }.buttonStyle(Pill()).disabled(looking)
                    Button(copied ? interfaceText("Copied", "Copié") : interfaceText("Copy report", "Copier le rapport")) { Task { await copy() } }.buttonStyle(Pill()).disabled(looking)
                }
                ForEach(found.indices, id: \.self) { i in row(found[i]) }
            }
        }
    }
    private var line: String {
        if copied { return interfaceText("Look it over, then paste it where you ask for help. Nothing was sent.", "Relisez le rapport avant de le joindre à votre demande d’aide. Rien n’a été envoyé.") }
        return found.isEmpty ? interfaceText("Looks at permissions, microphone, brain and more. The report leaves out names, folders, addresses and keys.", "Vérifie notamment les autorisations, le micro et le modèle. Le rapport exclut les noms, dossiers, adresses et clés.") : Doctor.verdict(found) + "."
    }
    private func row(_ c: Doctor.Check) -> some View {
        let sign: String = c.ok ? "checkmark" : c.needed ? "exclamationmark.triangle.fill" : "info.circle"
        let colour: Color = c.ok ? Look.lime : c.needed ? Look.amber : Look.dim
        let about: String = [c.seen.capital, c.fix].filter { !$0.isEmpty }.joined(separator: ". ")
        let state: String = c.ok ? interfaceText("fine", "OK") : c.needed ? interfaceText("needs fixing", "à corriger") : interfaceText("a hint", "conseil")
        return HStack(alignment: .firstTextBaseline, spacing: 12) {
            Image(systemName: sign).font(.system(size: 12, weight: .semibold)).foregroundStyle(colour).frame(width: 18).accessibilityLabel(state)
            VStack(alignment: .leading, spacing: 3) {
                Text(c.name).font(.system(size: 14, weight: .medium))
                if !about.isEmpty { Text(about).font(.system(size: 13)).foregroundStyle(Look.dim).textSelection(.enabled).fixedSize(horizontal: false, vertical: true) }
            }
            Spacer(minLength: 0)
        }
    }
    private func look() async {
        looking = true; copied = false
        found = await DoctorChecks.look(terp)
        looking = false
    }
    private func copy() async {
        await look()                 // as it is now, not as it was
        let text = await DoctorChecks.report(found)
        NSPasteboard.general.clearContents()
        copied = NSPasteboard.general.setString(text, forType: .string)
    }
}

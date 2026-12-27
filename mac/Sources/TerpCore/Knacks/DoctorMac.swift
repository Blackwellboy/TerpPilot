import AppKit
import Foundation

public enum DoctorMac {
    public static func selectedInput() -> Doctor.Input? { SpeakersMac.selectedInput() }

    /// A new selection or retry owns a new check, even when the same account is selected again.
    public struct AccountCheck: Equatable, Sendable {
        public enum Provider: Sendable {
            case chatgpt, claude, antigravity
            public var name: String {
                switch self { case .chatgpt: "ChatGPT"; case .claude: "Claude Code"; case .antigravity: "Antigravity" }
            }
            public var login: Login? {
                switch self { case .chatgpt: nil; case .claude: ClaudeBrain.login; case .antigravity: AntigravityBrain.login }
            }
            public func message(_ status: Doctor.Sign) -> String {
                switch (self, status) {
                case (_, .yes): "\(name) sign-in confirmed."
                case (.chatgpt, .no): "Codex is signed out. Run codex login in Terminal and choose ChatGPT."
                case (.chatgpt, .key): "Codex reports API access. To avoid charges, run codex login in Terminal and choose ChatGPT."
                case (.chatgpt, _): "Couldn’t verify ChatGPT sign-in. Check codex login status in Terminal."
                case (.claude, .no): "Claude Code is signed out. Sign in here even if you already use the Claude app."
                case (_, .no): "\(name) is signed out."
                case (_, .key): "\(name) reports API access. Sign in with your plan to avoid API charges."
                default: "Couldn’t verify \(name) sign-in. Check your account and try again."
                }
            }
        }

        public let provider: Provider, signing: Bool
        private let id = UUID()
        public init(_ provider: Provider, signIn: Bool = false) {
            self.provider = provider
            signing = signIn && (provider == .chatgpt || provider.login != nil)
        }
        @MainActor public func read(current: () -> Self?) async -> Doctor.Sign? {
            await read(current: current, status: {
                if provider == .chatgpt { return await DoctorMac.codex() }
                return await provider.login?.status() ?? .unknown
            }, signIn: {
                if provider == .chatgpt {
                    guard let exe = Program.find("codex") else { return .unknown }
                    // Codex owns browser authorization. Never parse a login URL or save its output.
                    _ = await Program.once(exe, ["login"], drop: CodexBrain.keys, seconds: 300)
                    guard !Task.isCancelled, current() == self else { return .unknown }
                    return await DoctorMac.codex(exe)
                }
                return await provider.login?.signInStatus() ?? .unknown
            })
        }
        @MainActor func read(current: () -> Self?, status: @MainActor () async -> Doctor.Sign,
                             signIn: @MainActor () async -> Doctor.Sign) async -> Doctor.Sign? {
            guard !Task.isCancelled, current() == self else { return nil }
            let answer: Doctor.Sign
            if signing { answer = await signIn() } else { answer = await status() }
            guard !Task.isCancelled, current() == self else { return nil }
            return answer == .notNeeded ? .unknown : answer
        }
    }

    /// Codex says how it is signed in, in words. It gives no key away. Nothing is asked of a model.
    public static func codex() async -> Doctor.Sign {
        guard let exe = Program.find("codex") else { return .unknown }
        return await codex(exe)
    }
    static func codex(_ exe: URL, seconds: Double = 10) async -> Doctor.Sign {
        guard let result = await Program.once(exe, ["login", "status"], drop: CodexBrain.keys, seconds: seconds, statusOutput: true) else { return .unknown }
        return codexStatus(result.said, ok: result.ok)
    }
    static func codexStatus(_ text: String, ok: Bool = true) -> Doctor.Sign {
        let plan = Rule(#"logged in (?:using|with|via) chatgpt\.?"#)
        let key = Rule(#"logged in (?:using|with|via) (?:an? )?api key(?: - .+)?\.?"#)
        let configured = Rule(#"api key configured(?: - \S+)?\.?"#)
        let out = Rule(#"(?:not logged in|logged out|signed out)\.?"#)
        let account = Rule(#"\b(?:logged|signed|login|authentication|chatgpt|api key|expired|failed)\b"#)
        var result: Doctor.Sign?
        for line in text.lowercased().split(whereSeparator: \.isNewline) {
            let s = line.trimmingCharacters(in: .whitespaces)
            let sign: Doctor.Sign
            if out.full(s) != nil { sign = .no }
            else if plan.full(s) != nil { sign = .yes }
            else if key.full(s) != nil || configured.full(s) != nil { sign = .key }
            else if result == .key && s == "authentication is checked when you send a request." { continue }
            else if s.isEmpty || s.hasPrefix("warning:") && !account.has(s) { continue }
            else { return .unknown }
            if let result, result != sign { return .unknown }
            result = sign
        }
        // Codex exits nonzero when explicitly signed out. No failure can establish a sign-in.
        return ok || result == .no ? result ?? .unknown : .unknown
    }

    /// The planner requires its own model even if the hard-question model is set.
    public static func claude(_ facts: inout Doctor.Facts, steps: String, questions: String,
                              status: () async -> Doctor.Sign = { await ClaudeBrain.login.status() }) async {
        let model = ClaudeBrain.Role.steps.model(steps: steps, questions: questions)
        guard !ClaudeBrain.modelName(model).isEmpty else {
            facts.trouble = "Model for steps is empty. Enter a Claude Code model in Settings under Brain."
            return
        }
        facts.untried = true
        facts.signed = await status()
    }
}

import AppKit
import Foundation

public enum DoctorMac {
    public static func selectedInput() -> Doctor.Input? { SpeakersMac.selectedInput() }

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

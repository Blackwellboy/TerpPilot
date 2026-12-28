import Foundation
import Testing
@testable import TerpCore

@Suite struct PlanBrains {
    private func folder() -> URL { FileManager.default.temporaryDirectory.appendingPathComponent("terp-brains-\(UUID().uuidString)") }
    private func program(_ at: URL, _ text: String = "#!/bin/sh\nexit 0\n") throws {
        try FileManager.default.createDirectory(at: at.deletingLastPathComponent(), withIntermediateDirectories: true)
        try Data(text.utf8).write(to: at); try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: at.path)
    }

    @Test func claudeInsideTheClaudeApp() throws {
        let f = folder(), in_ = "claude.app/Contents/MacOS/claude"; defer { try? FileManager.default.removeItem(at: f) }
        #expect(Program.newest(in: f) == nil)
        try program(f.appendingPathComponent("2.1.99/abc/\(in_)")); try program(f.appendingPathComponent("2.1.355/def/\(in_)")); try program(f.appendingPathComponent("2.1.40/\(in_)"))
        try FileManager.default.createDirectory(at: f.appendingPathComponent("2.1.400/half"), withIntermediateDirectories: true)            // still being downloaded
        try Data("x".utf8).write(to: f.appendingPathComponent("predownload-version"))
        #expect(Program.newest(in: f)?.path.hasSuffix("2.1.355/def/\(in_)") == true)
        try FileManager.default.removeItem(at: f.appendingPathComponent("2.1.355")); try FileManager.default.removeItem(at: f.appendingPathComponent("2.1.99"))
        #expect(Program.newest(in: f)?.path.hasSuffix("2.1.40/\(in_)") == true)
    }
    @Test func claudeStartsClean() {
        #expect(Set(ClaudeBrain.drop(["CLAUDECODE", "CLAUDE_CODE_MESSAGING_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN", "HOME", "PATH"])) == ["CLAUDECODE", "CLAUDE_CODE_MESSAGING_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY"])
        #expect("\(ClaudeBrain.down("Not logged in · Please run /login"))".contains("signed out"))
    }
    @Test func codexNeedsAPlanAndAnOfferedModel() throws {
        #expect(CodexBrain.missing.contains("Codex CLI") && CodexBrain.missing.contains("codex login"))
        #expect(Set(CodexBrain.keys) == ["OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN"])
        try CodexBrain.requirePlan(["type": "chatgpt"])
        #expect(throws: Down.self) { try CodexBrain.requirePlan(nil) }
        for type in ["apiKey", "", "other"] {
            #expect(throws: Down.self) { try CodexBrain.requirePlan(["type": type]) }
        }
        #expect(try CodexBrain.availableModel([["model": "first"], ["model": "default", "isDefault": true]]) == "default")
        #expect(try CodexBrain.availableModel([["model": "first"], ["model": "gpt-6.2-sol"]]) == "gpt-6.2-sol")
        #expect(try CodexBrain.availableModel([["model": " ", "isDefault": true], ["model": "first"]]) == "first")
        #expect(throws: Down.self) { try CodexBrain.availableModel([["model": "  "], ["model": 7]]) }
        #expect(throws: Down.self) { try CodexBrain.availableModel([]) }
        #expect(CodexBrain(model: " explicit \n", rules: "").name == "explicit")
        #expect(CodexBrain(model: " \n", rules: "").name.isEmpty)
    }
    @Test func claudeChecksOnlyTheStepsModel() {
        func answers(_ role: ClaudeBrain.Role, _ steps: String, _ questions: String) -> Bool {
            role.model(steps: steps, questions: questions) == "available"
        }
        #expect(answers(.check, "available", "denied"))
        #expect(answers(.steps, "available", "denied"))
        #expect(!answers(.questions, "available", "denied"))
        #expect(!answers(.check, "denied", "available"))
        #expect(!answers(.steps, "denied", "available"))
        #expect(answers(.questions, "denied", "available"))
    }
    @Test func modelFailuresAreActionableAndPrivate() {
        for problem in ["The 'm' model is not supported when using Codex with a ChatGPT account", "model_not_found", "Invalid model", "The model may not exist or you may not have access to it"] {
            let reason = problem + " secret@example.com"
            let chat = CodexBrain.down(reason).description, claude = ClaudeBrain.down(reason).description
            #expect(chat.contains("Best available") && !chat.contains("secret"))
            #expect(claude.contains("Settings") && !claude.contains("secret"))
        }
        for reason in ["401 model_not_found", "usage limit reached", "unknown option", "unexpected message"] {
            let message = reason + " secret@example.com"
            #expect(!CodexBrain.down(message).description.contains("secret"))
            #expect(!ClaudeBrain.down(message).description.contains("secret"))
        }
        #expect(CodexBrain.down("401 model_not_found").description.contains("codex login"))
        #expect(ClaudeBrain.down("401 model_not_found").description.contains("Sign in"))
        #expect(CodexBrain.down("unknown feature").description.contains("Update"))
        #expect(ClaudeBrain.down("unknown option").description.contains("Update"))
    }
    @Test func cliRecoveryDependsOnTheFailureAndNeverEchoesIt() throws {
        let detail = " private@example.invalid https://example.invalid/login-token"
        for (reason, hint) in [("context_length_exceeded", "shorter request"), ("prompt is too long", "shorter request"),
                               ("rate_limit_error", "Wait a moment"), ("HTTP 429", "Wait a moment"),
                               ("usageLimitExceeded", "Check usage"), ("ECONNREFUSED", "connection problem")] {
            for error in [CodexBrain.down(reason + detail), ClaudeBrain.down(reason + detail)] {
                #expect(error.description.contains(hint) && !error.description.contains("example.invalid"))
            }
        }
        #expect(CodexBrain.down("refresh_token_reused").description.contains("codex login"))
        #expect(ClaudeBrain.down("invalid_grant").description.contains("Sign in"))
        #expect(ClaudeBrain.down("You've hit your limit").description.contains("usage limit"))
        // A successful answer can discuss the same errors.
        let answer = "HTTP 429 means too many requests."
        #expect(try CodexBrain.completed(["status": "completed"], answer: answer) == answer)
        #expect(try ClaudeBrain.result(["is_error": false, "result": answer]) == answer)
        #expect(throws: Down.self) { try CodexBrain.completed(["status": "completed"], answer: "\n") }
        #expect(throws: Down.self) { try ClaudeBrain.result(["result": 42]) }
        do {
            _ = try CodexBrain.completed(["status": "failed", "error": ["codexErrorInfo": "contextWindowExceeded", "message": detail]], answer: "partial")
            Issue.record("A failed Codex turn returned partial text")
        } catch let error as Down { #expect(error.description.contains("shorter request") && !error.description.contains("example.invalid")) }
        do {
            _ = try ClaudeBrain.result(["is_error": true, "result": detail, "errors": ["overloaded_error"]])
            Issue.record("A Claude error became an answer")
        } catch let error as Down { #expect(error.description.contains("temporarily unavailable") && !error.description.contains("example.invalid")) }
    }

    @Test func serverErrorsStayOutOfHistory() {
        let line = #"data: {"error":{"code":"insufficient_quota","message":"private@example.invalid https://example.invalid/key"}}"#
        guard case .failed(let reason) = WebBrain.read(line, .openai) else { Issue.record("Expected a stream error"); return }
        let quota = WebBrain.failure(.openai, reason).description
        #expect(quota.contains("usage limit") && !quota.contains("example.invalid"))
        #expect(WebBrain.failure(.openai, reason, status: 429).description == quota)
        #expect(WebBrain.failure(.openai, "https://example.invalid/key").description.contains("example.invalid") == false)
        #expect(WebBrain.failure(.openai, "missing", status: 404).description.contains("Find models"))
        #expect(WebBrain.failure(.anthropic, "missing", status: 401).description.contains("key"))
        #expect(WebBrain.why(URLError(.notConnectedToInternet), "api.anthropic.com", "m").contains("internet connection"))
        #expect(WebBrain.why(URLError(.cannotConnectToHost), "localhost", "m").contains("port"))
        let blocked = URLError(.appTransportSecurityRequiresSecureConnection)
        let tip = WebBrain.why(blocked, "model.example.TS.NET", "m")
        #expect(tip.contains("App Transport Security") && tip.contains("Tailscale Serve"))
        #expect(!WebBrain.why(blocked, "model.ts.net.example.org", "m").contains("Tailscale"))
        #expect(!WebBrain.why(URLError(.timedOut), "model.example.ts.net", "m").contains("Tailscale"))
        #expect(WebBrain.read(#"data: {"choices":[{"delta":{"content":"insufficient_quota"}}]}"#, .openai) == .text("insufficient_quota"))
    }
    @Test func magicDNSResolutionFailureKeepsTheHTTPSName() {
        for code in [URLError.Code.cannotFindHost, .dnsLookupFailed] {
            for host in ["model.example.ts.net", "Model.Example.TS.NET."] {
                let tip = WebBrain.why(URLError(code), host, "m")
                #expect(tip.contains("Tailscale") && tip.contains("MagicDNS"))
                #expect(tip.contains(host) && tip.contains("HTTPS") && !tip.contains("IP address"))
            }
            let unrelated = WebBrain.why(URLError(code), "model.ts.net.example.org", "m")
            #expect(!unrelated.contains("Tailscale"))
        }
    }

    @Test func tailnetNamesWithAFinalDotKeepLocalTrustAndTailscaleHint() {
        for host in ["model.example.ts.net", "model.example.TS.NET", "model.example.ts.net.", "Model.Example.TS.NET."] {
            #expect(WebBrain.isHome("http://\(host):8000/v1"))
            let tip = WebBrain.why(URLError(.appTransportSecurityRequiresSecureConnection), host, "m")
            #expect(tip.contains("Tailscale Serve"))
        }
        for host in ["model.ts.net.example.org", "model.example.ts.net.example", "model.example.ts.net.."] {
            #expect(!WebBrain.isHome("http://\(host):8000/v1"))
            #expect(!WebBrain.why(URLError(.appTransportSecurityRequiresSecureConnection), host, "m").contains("Tailscale"))
        }
    }
    @Test func claudeStatusIsNotJustAnExitCode() async throws {
        let f = folder(), exe = f.appendingPathComponent("tool"); defer { try? FileManager.default.removeItem(at: f) }
        let login = Login(find: { exe }, check: ["status"], start: ["in"], drop: { [] }, interpret: { ClaudeBrain.status($0, $1) })
        try program(exe, "#!/bin/sh\nprintf '%s' '{\"loggedIn\":true,\"authMethod\":\"api_key\"}'\n")
        #expect(await login.status() == .key)
        #expect(await !login.signedIn())
        #expect(ClaudeBrain.status(true, #"{"loggedIn":true,"authMethod":"claude.ai"}"#) == .yes)
        #expect(ClaudeBrain.status(true, #"{"loggedIn":false}"#) == .no)
        #expect(ClaudeBrain.status(false, #"{"loggedIn":true,"authMethod":"claude.ai"}"#) == .unknown)
        #expect(ClaudeBrain.status(true, #"{"loggedIn":true,"authMethod":"other"}"#) == .unknown)
        #expect(ClaudeBrain.status(false, "command failed") == .unknown)
    }
    @Test func codexAccountRequiresACompleteStatus() async throws {
        let f = folder(), exe = f.appendingPathComponent("status-fixture")
        defer { try? FileManager.default.removeItem(at: f) }
        func status(_ script: String, seconds: Double = 5) async throws -> Doctor.Sign {
            try program(exe, "#!/bin/sh\n[ \"$*\" = 'login status' ] || exit 2\n" + script + "\n")
            return await DoctorMac.codex(exe, seconds: seconds)
        }
        let yes = "printf '%s' 'Logged in using ChatGPT'"
        #expect(try await status(yes) == .yes)
        #expect(try await status("printf 'WARNING: PATH unavailable\\n'; " + yes) == .yes)
        #expect(try await status("exec 1>&-; " + yes + " >&2") == .yes)
        #expect(try await status("printf '%s' 'Logged in using an API key - synthetic' >&2") == .key)
        let configured = "printf '%s' 'API key configured - ***' >&2"
        let note = "printf '\\nAuthentication is checked when you send a request.' >&2"
        #expect(try await status(configured) == .key)
        #expect(try await status(configured + "; " + note) == .key)
        #expect(try await status(note) == .unknown)
        #expect(try await status(configured + "; " + note + "; exit 1") == .unknown)
        #expect(try await status(yes + "; " + configured + "; " + note) == .unknown)
        #expect(try await status(configured + "; printf '\\nNot logged in' >&2") == .unknown)
        #expect(try await status("printf 'Not logged in' >&2; exit 1") == .no)
        #expect(try await status(yes + "; exit 1") == .unknown)
        #expect(try await status(yes + "; printf 'Not logged in' >&2") == .unknown)
        #expect(try await status(yes + "; printf 'Logged in with an API key' >&2") == .unknown)
        #expect(try await status(yes + "; printf '%20001s' '' >&2") == .unknown)
        #expect(try await status(yes + "; exec sleep 30", seconds: 0.3) == .unknown)
    }

    @Test func signingIn() async throws {
        let f = folder(), exe = f.appendingPathComponent("tool"); defer { try? FileManager.default.removeItem(at: f) }
        try program(exe, "#!/bin/sh\nif [ \"$1\" = in ]; then touch \"$(dirname \"$0\")/yes\"; else [ -e \"$(dirname \"$0\")/yes\" ]; fi\n")
        let l = Login(find: { exe }, check: ["status"], start: ["in"], drop: { [] })
        #expect(l.installed); #expect(await !l.signedIn()); #expect(await l.signIn()); #expect(await l.signedIn())
        let none = Login(find: { nil }, check: [], start: [], drop: { [] })
        #expect(!none.installed); #expect(await !none.signIn())
        try program(exe, "#!/bin/sh\nexec sleep 30\n"); let from = Date()
        #expect(await Program.once(exe, [], seconds: 0.3) == nil && Date().timeIntervalSince(from) < 5)
    }

    private func read(_ s: String, web: Bool = false) -> AntigravityBrain.Event { AntigravityBrain.read(try! JSONSerialization.jsonObject(with: Data(s.utf8)) as! [String: Any], web: web) }
    @Test func antigravityAnswers() {
        #expect(read(#"{"event":"init","init":{"tools":["run_command"]}}"#) == .nothing)
        #expect(read(#"{"event":"step_update","step_update":{"step_type":"user_input","state":"DONE"}}"#) == .nothing)
        #expect(read(#"{"event":"step_update","step_update":{"step_type":"agent_response","state":"ACTIVE","text_delta":"rea"}}"#) == .text("rea"))
        #expect(read(#"{"event":"result","result":{"status":"SUCCESS","response":"ready\n"}}"#) == .done("ready"))
        #expect(read(#"{"event":"result","result":{"status":"ERROR","response":"","error":"quota exceeded"}}"#) == .failed("quota exceeded"))
        #expect(read(#"{"event":"result","result":{"status":"CANCELED"}}"#) == .failed("CANCELED"))
    }
    @Test func antigravityGetsNoTools() throws {
        let run = #"{"event":"step_update","step_update":{"step_type":"tool","state":"ERROR","tool_name":"run_command"}}"#, search = #"{"event":"step_update","step_update":{"step_type":"tool","state":"DONE","tool_name":"search_web"}}"#
        #expect(read(run) == .tool && read(run, web: true) == .tool && read(search) == .tool && read(search, web: true) == .nothing)
        #expect(read(#"{"event":"step_update","step_update":{"step_type":"agent_response","subagent_info":{}}}"#, web: true) == .tool)
        let a = AntigravityBrain.agent("Rules.", web: false), b = AntigravityBrain.agent("Rules.", web: true)
        #expect(a.text.contains("\ntools: []\n") && a.text.contains("excludeDefaultComponents: true") && a.text.contains("name: \(a.name)\n") && a.text.hasSuffix("---\nRules.\n"))
        #expect(b.text.contains("\ntools: [search_web]\n") && a.name != b.name && a.name == AntigravityBrain.agent("Rules.", web: false).name && a.name != AntigravityBrain.agent("Other.", web: false).name)
        let s = try JSONSerialization.jsonObject(with: Data(AntigravityBrain.locked.utf8)) as! [String: Any], p = s["permissions"] as! [String: [String]]
        #expect(p["allow"] == [] && Set(p["deny"]!).isSuperset(of: ["command(*)", "read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "mcp(*)"]))
    }
    @Test func antigravityTroubles() {
        func t(_ s: String) -> String { "\(AntigravityBrain.down(s, model: "m1"))" }
        #expect(t("invalid model selection (--model \"m1\")").contains("no model called m1")); #expect(t("error: authentication required").contains("signed out"))
        #expect(t("RESOURCE_EXHAUSTED: quota").contains("limit")); #expect(t("boom").contains("once more"))
        #expect(AntigravityBrain.models(in: "Fetching available models...\ngemini-4-neon-low\tGemini Neon (Low)\ngemini-3.1-pro-high           Gemini 3.1 Pro (High)\n").map(\.id) == ["gemini-4-neon-low", "gemini-3.1-pro-high"])
        #expect(AntigravityBrain.models(in: "gemini-4-neon-low\tGemini Neon (Low)").first?.title == "Gemini Neon (Low)")
    }
}

@Suite struct TracesTests {
    /// A made-up Antigravity: conversations and transcripts, and a delete command that notes what it was asked for.
    private final class Asked: @unchecked Sendable { let lock = NSLock(); var all: [[String]] = []; func add(_ i: [String]) { lock.withLock { all.append(i) } } }
    private func made(_ ids: [String], works: Bool = true) throws -> (Traces, URL, URL, Asked) {
        let home = FileManager.default.temporaryDirectory.appendingPathComponent("terp-traces-\(UUID().uuidString)"), list = home.appendingPathComponent("opened.txt"), asked = Asked()
        for i in ids {
            try FileManager.default.createDirectory(at: home.appendingPathComponent("brain/\(i)/logs"), withIntermediateDirectories: true); try FileManager.default.createDirectory(at: home.appendingPathComponent("conversations"), withIntermediateDirectories: true)
            try Data("x".utf8).write(to: home.appendingPathComponent("conversations/\(i).db"))
        }
        return (Traces(list: list, home: home) { ids in asked.add(ids); if works { for i in ids { try? FileManager.default.removeItem(at: home.appendingPathComponent("conversations/\(i).db")) } } }, home, list, asked)
    }
    private func id() -> String { UUID().uuidString.lowercased() }
    private func there(_ home: URL, _ i: String) -> [Bool] { ["conversations/\(i).db", "brain/\(i)"].map { FileManager.default.fileExists(atPath: home.appendingPathComponent($0).path) } }

    @Test func onlyItsOwnAndOnlyWhenOver() async throws {
        let mine = id(), running = id(), yours = id(), (t, home, list, asked) = try made([mine, running, yours]); defer { try? FileManager.default.removeItem(at: home) }
        t.began(mine); t.began(running); await t.tidy()
        #expect(asked.all.isEmpty && there(home, mine) == [true, true])
        await t.ended(mine)
        #expect(asked.all == [[mine]] && there(home, mine) == [false, false] && there(home, running) == [true, true] && there(home, yours) == [true, true])
        await t.ended(running); await t.tidy()
        #expect(asked.all == [[mine], [running]] && there(home, yours) == [true, true] && !FileManager.default.fileExists(atPath: list.path))
    }
    @Test func neverWithoutAnID() async throws {
        let yours = id(), (t, home, list, asked) = try made([yours]); defer { try? FileManager.default.removeItem(at: home) }
        for bad in ["", "*", "..", "../\(yours)", yours.uppercased(), "--older-than"] { #expect(!Traces.good(bad)); t.began(bad); await t.ended(bad) }
        try Data("\n * 999999\n.. 999999\n\(yours)\n\(yours) x\n--yes 999999\n".utf8).write(to: list); await t.tidy()
        #expect(asked.all.isEmpty && there(home, yours) == [true, true])
        #expect(AntigravityBrain.opened(#"{"event":"init","conversation_id":"\#(yours)","init":{}}"#) == yours && AntigravityBrain.opened(#"{"event":"init","conversation_id":"","init":{}}"#) == nil && AntigravityBrain.opened(#"{"event":"result","result":{"response":"\"init\""},"conversation_id":"\#(yours)"}"#) == nil)
    }
    @Test func leftBehind() async throws {
        let old = id(), other = id(), (t, home, list, asked) = try made([old, other]); defer { try? FileManager.default.removeItem(at: home) }
        try Data("\(old) 99999999\n\(other) 1\n".utf8).write(to: list); await t.tidy()            // of a Terp that is gone, and of a program that runs
        #expect(asked.all == [[old]] && there(home, old) == [false, false] && there(home, other) == [true, true])
        #expect(try String(contentsOf: list, encoding: .utf8) == "\(other) 1\n")
    }
    @Test func triedAgain() async throws {
        let mine = id(), (t, home, list, asked) = try made([mine], works: false); defer { try? FileManager.default.removeItem(at: home) }
        t.began(mine); await t.ended(mine)
        #expect(there(home, mine) == [true, true] && FileManager.default.fileExists(atPath: list.path)); await t.tidy(); #expect(asked.all.count == 2)
        // A link in place of the folder is left alone.
        try FileManager.default.removeItem(at: home.appendingPathComponent("conversations/\(mine).db")); try FileManager.default.removeItem(at: home.appendingPathComponent("brain/\(mine)"))
        let away = home.appendingPathComponent("away"); try FileManager.default.createDirectory(at: away, withIntermediateDirectories: true); try FileManager.default.createSymbolicLink(at: home.appendingPathComponent("brain/\(mine)"), withDestinationURL: away)
        await t.tidy(); #expect(FileManager.default.fileExists(atPath: away.path))
    }
}

@Suite struct SpotTests {
    let area = CGRect(x: 100, y: 50, width: 1500, height: 900)
    @Test func staysAndFits() {
        for (x, y, side, top) in [(110.0, 60.0, -1, false), (820, 60, 0, false), (1500, 60, 1, false), (110, 880, -1, true), (820, 880, 0, true), (1500, 880, 1, true), (-300, 2000, -1, true)] as [(Double, Double, Int, Bool)] {
            let bar = CGRect(x: x, y: y, width: 60, height: 44), s = Spot(bar, in: area, screen: "a"), p = s.point(in: area, wide: 420)
            #expect(s.side == side && s.top == top)
            let wide = CGRect(x: side < 0 ? p.x : side > 0 ? p.x - 420 : p.x - 210, y: top ? p.y - 200 : p.y, width: 420, height: 200)
            #expect(area.contains(wide), "\(x), \(y)")
            if x > 0, y < 900 { let edge = CGPoint(x: side < 0 ? bar.minX : side > 0 ? bar.maxX : bar.midX, y: top ? bar.maxY : bar.minY); #expect(hypot(edge.x - p.x, edge.y - p.y) < 0.01, "\(x), \(y)") }
        }
    }
    @Test func anotherScreen() throws {
        let s = Spot(CGRect(x: 1500, y: 880, width: 60, height: 44), in: area, screen: "a"), small = CGRect(x: 0, y: 0, width: 1280, height: 700)
        #expect(small.contains(s.point(in: small, wide: 420)) && s.point(in: small, wide: 420).x > 1200)
        #expect(try JSONDecoder().decode(Spot.self, from: JSONEncoder().encode(s)) == s)
    }
}

import CryptoKit
import Foundation

/// Gemini through `agy`, the official program of Google's Antigravity, as the user signed it in. One long-lived process per conversation.
/// Its own agent is replaced by one that has Terp's rules and no tools, and whatever is left of them is denied as well.
public final class AntigravityBrain: Brain, @unchecked Sendable {
    public let name: String, room = 48_000, sees = false            // its streaming input takes text only
    private let rules: String, web: Bool, once: Bool
    private let lock = NSRecursiveLock()
    private var p: Program?, spare: Program?, told = 0
    private static let keys = ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_API_KEY"]          // the plan it is signed in with, never a key that is billed
    /// Deny wins over whatever the user allows Antigravity itself. For this process only: nothing is saved.
    static let locked = #"{"permissions":{"allow":[],"deny":["command(*)","read_file(*)","write_file(*)","read_url(*)","execute_url(*)","download_url(*)","mcp(*)"]},"allowNonWorkspaceAccess":false,"agentMode":"","toolPermission":"strict"}"#
    /// An empty folder of Terp's own to work in. It holds nothing but the agent.
    nonisolated(unsafe) public static var folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("TerpPilot/antigravity")

    /// `once`: there will be no second conversation, so none is kept ready.
    public init(model: String, rules: String, web: Bool = false, once: Bool = false) { name = model; self.rules = rules; self.web = web; self.once = once }
    public static let login = Login(find: { Program.find("agy") }, check: ["login", "--status"], start: ["login"], drop: { keys })
    public static var installed: Bool { login.installed }

    private static let traces = Traces(list: folder.appendingPathComponent("opened.txt"), home: FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".gemini/antigravity-cli")) { ids in
        guard let exe = Program.find("agy"), !ids.isEmpty, ids.allSatisfy(Traces.good) else { return }
        _ = await Program.once(exe, ["conversations", "clean", "-y"] + ids, drop: keys, seconds: 30)
    }
    /// Deletes what is over of the conversations Terp opened in Antigravity.
    public static func tidy() async { await traces.tidy() }
    /// The one conversation of one process.
    private final class Talk: @unchecked Sendable {
        private let lock = NSLock()
        private var id: String?, over = false
        func hear(_ line: String) {
            guard lock.withLock({ id == nil }), let new = AntigravityBrain.opened(line) else { return }
            lock.withLock { id = new }
            AntigravityBrain.traces.began(new)
            if lock.withLock({ over }) { Task { await AntigravityBrain.traces.ended(new) } }          // its last words came after its end
        }
        func end() { if let id = lock.withLock({ over = true; return id }) { Task { await AntigravityBrain.traces.ended(id) } } }
    }
    /// The ID in the line it begins with.
    static func opened(_ line: String) -> String? {
        guard line.contains(#""init""#), let e = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any], e["event"] as? String == "init", let id = e["conversation_id"] as? String, Traces.good(id) else { return nil }
        return id
    }

    /// The agent's file. Its name changes with what is in it, so an old one is never taken for a new one.
    static func agent(_ rules: String, web: Bool) -> (name: String, text: String) {
        let rest = "description: Answers TerpPilot in plain text.\nexcludeDefaultComponents: true\nsubagent: false\ntools: [\(web ? "search_web" : "")]\n---\n\(rules)\n"
        let name = "terp-" + SHA256.hash(data: Data(rest.utf8)).prefix(5).map { String(format: "%02x", $0) }.joined()
        return (name, "---\nname: \(name)\n" + rest)
    }
    private func make() throws -> Program {
        guard let exe = Program.find("agy") else { throw Down("Antigravity's command line program, agy, is not installed on this Mac.") }
        let a = Self.agent(rules, web: web), at = Self.folder.appendingPathComponent(".agents/agents/\(a.name)")
        do {
            try FileManager.default.createDirectory(at: at, withIntermediateDirectories: true)
            try Data(a.text.utf8).write(to: at.appendingPathComponent("agent.md"), options: .atomic)
        } catch { throw Down("I could not write the folder Antigravity works in.") }
        let mine = Talk()
        return try Program(exe, ["--model", name, "--agent", a.name, "--sandbox", "--disable-slash-commands", "--settings", Self.locked, "--input-format", "stream-json", "--output-format", "stream-json"], drop: Self.keys, at: Self.folder, heard: { mine.hear($0) }, gone: { mine.end() })
    }
    private func start() throws -> Program {
        lock.lock(); defer { lock.unlock() }
        if let p, p.running { return p }
        told = 0
        let made = try spare.flatMap { $0.running ? $0 : nil } ?? make()
        spare = nil; p = made
        return made
    }

    public func warm() async throws { _ = try start() }
    /// As with Claude Code: each request gets a conversation of its own, and the next one was started while the last was answering.
    public func fresh() { lock.withLock { if told > 0 { p?.kill(); p = nil } } }

    public func ask(_ text: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String {
        let p = try lock.withLock { () -> Program in
            let p = try start()
            told += text.count
            if !once, spare?.running != true { spare = try? make() }
            return p
        }
        do { try p.send(["event": "user", "message": ["content": text]]) } catch { throw down(p.said) }
        while true {
            let e: [String: Any]
            do { e = try await p.json() } catch { throw down(p.said) }
            switch Self.read(e, web: web) {
            case .text(let t): onText(t)
            case .tool: close(); throw Down("Antigravity tried to use a tool of its own, so I stopped it.")
            case .failed(let why): stop(); throw down(why)
            case .done(let t): return t
            case .nothing: break
            }
        }
    }
    enum Event: Equatable { case text(String), tool, failed(String), done(String), nothing }
    /// One line of what it writes.
    static func read(_ e: [String: Any], web: Bool) -> Event {
        if let s = e["step_update"] as? [String: Any] {
            let kind = s["step_type"] as? String ?? ""
            if s["subagent_info"] != nil || kind == "tool" && !(web && s["tool_name"] as? String == "search_web") { return .tool }
            if kind == "agent_response", let t = s["text_delta"] as? String, !t.isEmpty { return .text(t) }
        } else if let r = e["result"] as? [String: Any] {
            guard r["status"] as? String == "SUCCESS" else { return .failed(r["error"] as? String ?? r["status"] as? String ?? "") }
            return .done((r["response"] as? String ?? "").trimmingCharacters(in: .newlines))
        }
        return .nothing
    }
    private func down(_ why: String) -> Down { Self.down(why, model: name) }
    static func down(_ why: String, model: String) -> Down {
        if Rule(#"invalid model|not recognized as a known model"#, .caseInsensitive).has(why) { return Down("Antigravity has no model called \(model). Choose another in Settings.") }
        if Rule(#"authentication required|unauthenticated|not (?:signed|logged) in|sign in|\b401\b"#, .caseInsensitive).has(why) { return Down("Antigravity is signed out on this Mac. Press Sign in under Settings, Brain, then ask me again.") }
        if Rule(#"quota|resource.?exhausted|usage limit|rate limit|\b429\b"#, .caseInsensitive).has(why) { return Down("Antigravity says your plan's limit is reached for now.") }
        return Down("Antigravity stopped working on that. Ask me once more.")
    }
    public func stop() { lock.withLock { p?.kill(); p = nil } }
    public func close() { stop(); lock.withLock { spare?.kill(); spare = nil } }

    /// What the user's plan offers: the name it goes by, and the one to show.
    public static func models() async -> [(id: String, title: String)] {
        guard let exe = Program.find("agy"), let r = await Program.once(exe, ["models"], drop: keys, seconds: 20), r.ok else { return [] }
        return models(in: r.said)
    }
    static func models(in text: String) -> [(id: String, title: String)] {
        text.split(separator: "\n").compactMap { l in Rule(#"^([a-z0-9][a-z0-9.-]+)(?:\t| {2,})\s*(\S.*)$"#).find(String(l)).flatMap { m in m[1].flatMap { id in m[2].map { (id, $0) } } } }
    }
}

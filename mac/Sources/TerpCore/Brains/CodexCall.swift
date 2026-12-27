import Foundation

public enum LiveVoice {
    /// At key-down it is too soon to distinguish a tap from a hold. Only the
    /// standard recognizer can drain a held phrase after the key is released.
    public static func useLive(enabled: Bool, shortcut: Bool, dictating: Bool, customSpeech: Bool) -> Bool {
        enabled && !shortcut && !dictating && !customSpeech
    }

    public enum Hearing: Equatable { case stop, ignore, request }

    /// Final user transcripts only. An interruption can arrive during a reply.
    public static func hearing(_ text: String, tongue: Tongue, rolling: Bool, speaking: Bool) -> Hearing {
        if tongue.isStop(text) || rolling && tongue.isEnough(text) { return .stop }
        if speaking {
            let command = tongue.command(text)
            if Words.mode(command) != .hush && !Words.isGoodbye(command) { return .ignore }
        }
        return .request
    }

    /// A thread can carry several replies. Only a new audio item can start
    /// the next one. Older servers may omit the item ID; after one such reply
    /// we must keep listening but use local speech until the next call.
    public struct Playback {
        public private(set) var queued = 0
        public private(set) var pending = false
        public private(set) var cancelled = false
        private var awaitingAudio = false
        private var current: String?
        private var retired = Set<String>()
        private var deadline = Date.distantPast

        public init() {}

        public mutating func request(at now: Date) -> Bool {
            guard !cancelled else { return false }
            if pending {
                guard !active(at: now), let current else { cancel(); return false }
                retired.insert(current)
                self.current = nil
            }
            pending = true
            awaitingAudio = true
            deadline = now.addingTimeInterval(12)
            return true
        }

        // A timeout alone cannot prove that an unanswered request finished.
        public func active(at now: Date) -> Bool { pending && (awaitingAudio || queued > 0 || now <= deadline) }

        public mutating func enqueue(_ samples: Int, item: String? = nil, at now: Date) -> Bool {
            guard pending, now <= deadline, samples > 0, samples <= 24_000 * 30 - queued else { return false }
            if awaitingAudio {
                if let item {
                    guard !retired.contains(item) else { return false }
                } else if !retired.isEmpty { return false }
                current = item
            } else if item != current { return false }
            awaitingAudio = false
            queued += samples
            deadline = now.addingTimeInterval(2)
            return true
        }

        public mutating func played(_ samples: Int, item: String? = nil) {
            guard pending, item == current, samples > 0, samples <= queued else { return }
            queued -= samples
        }

        public mutating func cancel() {
            cancelled = true
            pending = false
            awaitingAudio = false
            queued = 0
        }
    }
}

/// A single microphone session. One reader, serialized writes, no login material in the app.
/// Only the provider's final user transcript can become a request. Never run a model's
/// handoff summary or respond to a server tool request with permission.
public final class CodexCall: @unchecked Sendable {
    public enum Event: Equatable, Sendable {
        case ready, words(String), audio(Data, item: String? = nil), ended
    }
    private let lock = NSLock()
    private let writes = DispatchQueue(label: "TerpPilot.live.writes")
    private var process: Program?
    private var speechCancelled = false
    private var stopped = false, next = 10, outstanding = 0
    private var thread = ""
    private let launch: @Sendable () throws -> Program

    public init() { launch = { try CodexBrain.voiceProgram() } }
    init(launch: @escaping @Sendable () throws -> Program) { self.launch = launch }

    static func start(_ id: String) -> [String: Any] {
        ["threadId": id, "version": "v3", "outputModality": "audio",
         "transport": ["type": "websocket"], "includeStartupContext": false,
         "clientManagedHandoffs": true, "delegationAckFiller": false,
         "prompt": """
         Transcribe the user's speech for TerpPilot. Delegate every request to TerpPilot.
         Never act on your own, answer a request, acknowledge or predict a result.
         Speak only replies explicitly supplied by TerpPilot. Read those words exactly.
         """]
    }

    static func decode(_ message: [String: Any], thread: String) -> Event? {
        guard !thread.isEmpty, let p = message["params"] as? [String: Any],
              p["threadId"] as? String == thread else { return nil }
        switch message["method"] as? String {
        case "thread/realtime/started":
            return p["version"] as? String == "v3" ? .ready : .ended
        case "thread/realtime/closed", "thread/realtime/error": return .ended
        case "thread/realtime/transcript/done":
            guard p["role"] as? String == "user", let text = p["text"] as? String,
                  !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty, text.utf8.count <= 16_384 else { return nil }
            return .words(text)
        case "thread/realtime/outputAudio/delta":
            guard let a = p["audio"] as? [String: Any], a["sampleRate"] as? Int == 24000,
                  a["numChannels"] as? Int == 1, let encoded = a["data"] as? String, encoded.utf8.count <= 256_000,
                  let pcm = Data(base64Encoded: encoded), !pcm.isEmpty, pcm.count % 2 == 0 else { return .ended }
            if let raw = a["itemId"], !(raw is NSNull) {
                guard let id = raw as? String, id.utf8.count <= 256,
                      !id.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return .ended }
                return .audio(pcm, item: id)
            }
            return .audio(pcm)
        default: return nil
        }
    }

    /// Prove voice availability before asking the user to open a microphone.
    public func verify() async throws {
        try await connect(probe: true) { _ in }
    }

    public func run(_ deliver: @escaping @MainActor @Sendable (Event) -> Void) async throws {
        try await connect(probe: false, deliver)
    }

    private func connect(probe: Bool, _ deliver: @escaping @MainActor @Sendable (Event) -> Void) async throws {
        // A hang-up may have won before the reader task was even scheduled.
        try Task.checkCancellation()
        guard lock.withLock({ !stopped && process == nil }) else { throw CancellationError() }
        let p = try launch()
        guard lock.withLock({ if stopped || process != nil { return false }; process = p; return true })
        else { p.kill(); throw CancellationError() }
        defer { close() }
        let timeout = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(30)); self?.close() } catch {}
        }
        defer { timeout.cancel() }
        func receive() async throws -> [String: Any] {
            while true {
                let m = try await p.json()
                try Task.checkCancellation()
                guard !lock.withLock({ stopped }) else { throw CancellationError() }
                if m["error"] != nil { throw Down("ChatGPT live voice is unavailable. Check your plan and update Codex.") }
                if m["method"] != nil, m["id"] != nil { throw Down("No tools in voice mode.") }
                return m
            }
        }
        func send(_ id: Int, _ method: String, _ params: [String: Any]) throws {
            try p.send(["jsonrpc": "2.0", "id": id, "method": method, "params": params])
        }
        func rpc(_ id: Int, _ method: String, _ params: [String: Any]) async throws -> [String: Any] {
            try send(id, method, params)
            while true {
                let m = try await receive()
                if m["id"] as? Int == id { return m["result"] as? [String: Any] ?? [:] }
            }
        }
        _ = try await rpc(1, "initialize", ["clientInfo": ["name":"terppilot","version":"1","title":"TerpPilot"],
                                             "capabilities": ["experimentalApi": true]])
        try p.send(["jsonrpc": "2.0", "method": "initialized"])
        let account = try await rpc(2, "account/read", [:])
        try CodexBrain.requirePlan(account["account"] as? [String: Any])
        let servers = try await rpc(3, "mcpServerStatus/list", [:])
        guard let tools = servers["data"] as? [[String: Any]], tools.isEmpty else { throw Down("Disable Codex tool servers for voice.") }
        let result = try await rpc(4, "thread/start", ["ephemeral":true, "approvalPolicy":"never", "sandbox":"read-only",
            "cwd": FileManager.default.temporaryDirectory.path, "baseInstructions":"Never use tools."])
        guard let id = (result["thread"] as? [String: Any])?["id"] as? String, !id.isEmpty else { throw Down("No voice thread.") }
        try send(5, "thread/realtime/start", Self.start(id))
        var started = false, accepted = false, listening = false
        while true {
            let m = try await receive()
            if m["id"] as? Int == 5, m["result"] != nil { accepted = true }
            if let event = Self.decode(m, thread: id) {
                if event == .ended { throw Down("ChatGPT live voice ended.") }
                if event == .ready { started = true }
                else if listening { await deliver(event) }
            }
            if started && accepted && !listening {
                timeout.cancel()
                try Task.checkCancellation()
                if probe { return }
                lock.withLock { thread = id }
                listening = true
                await deliver(.ready)
            }
        }
    }

    public func feed(_ pcm: Data) {
        guard !pcm.isEmpty, pcm.count <= 96_000, pcm.count % 2 == 0 else { return }
        post("appendAudio", ["audio": ["data": pcm.base64EncodedString(), "sampleRate": 24000,
                                     "numChannels": 1, "samplesPerChannel": pcm.count / 2]])
    }

    public func say(_ text: String) { post("appendSpeech", ["text": text]) }

    public func cancelSpeech() { lock.withLock { speechCancelled = true } }

    private func post(_ method: String, _ fields: [String: Any]) {
        let full = lock.withLock { () -> Bool in
            guard !stopped, !thread.isEmpty, method != "appendSpeech" || !speechCancelled else { return false }
            if outstanding >= 24 { return true }
            outstanding += 1
            next += 1
            let n = next, id = thread
            writes.async { [weak self] in
                guard let self else { return }
                defer { self.lock.withLock { self.outstanding -= 1 } }
                guard let p = self.lock.withLock({ method == "appendSpeech" && self.speechCancelled ? nil : self.process }) else { return }
                var params = fields
                params["threadId"] = id
                do { try p.send(["jsonrpc":"2.0", "id": n, "method": "thread/realtime/" + method, "params": params]) }
                catch { self.close() }
            }
            return false
        }
        if full { close() }
    }

    public func close() {
        let old = lock.withLock { () -> Program? in
            stopped = true
            defer { process = nil; thread = "" }
            return process
        }
        old?.kill()
    }
    deinit { close() }
}

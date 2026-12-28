import Foundation

/// A streamed answer can produce several sentences before WebRTC drains
/// the first. Only the head has a reservation on the shared audio track.
package struct LiveReplyQueue {
    package struct Part {
        package let key = UUID().uuidString
        package let text: String
        fileprivate let unheard: () -> Void
    }

    private var pending: [Part] = []
    private var retired = false
    package var current: Part? { pending.first }

    package init() {}

    package mutating func append(_ text: String, unheard: @escaping () -> Void) -> Bool {
        guard !retired else { return false }
        pending.append(Part(text: text, unheard: unheard))
        return true
    }

    /// A stale event changes nothing. Only an unheard reservation falls
    /// back to local speech. A deliberate interruption drops all pieces.
    package mutating func finish(_ key: String, state: String) -> [() -> Void]? {
        guard current?.key == key else { return nil }
        if state == "drained" {
            pending.removeFirst()
            return []
        }
        retired = true
        defer { pending.removeAll() }
        return state == "unheard" ? pending.map(\.unheard) : []
    }
}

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
            let command = tongue.command(Sayings.resolve(text, language: tongue))
            if Words.mode(command) != .hush && !Words.isGoodbye(command) { return .ignore }
        }
        return .request
    }

    public static let playbackScript = #"""
    // One WebRTC track carries every turn. Once interrupted it must never be
    // unmuted again: queued RTP can outlive a server-side cancellation.
    function replyGate(gain, notice, send) {
        let current, timer, retired = false
        const seen = new Set()
        const mute = () => { gain.value = 0; clearTimeout(timer) }
        function finish(state) {
            const reply = current
            current = null
            mute()
            if (reply) notice({state, key:reply.key})
        }
        function retire(state) {
            retired = true
            const id = current?.id
            finish(state)
            if (id) {
                send({type:'response.cancel', response_id:id})
                send({type:'output_audio_buffer.clear'})
            }
        }
        function reserve(key) {
            if (retired || current || !key) return false
            const reply = current = {key}
            timer = setTimeout(() => {
                // No identified audio reached the speaker. It is safe to read
                // the reply on this Mac once we have permanently muted the track.
                if (current === reply && !reply.playing) retire('unheard')
            }, 8000)
            return true
        }
        function event(raw) {
            if (retired || typeof raw !== 'string' || raw.length > 131072) return
            let m
            try { m = JSON.parse(raw) } catch { return }
            const type = m?.type
            if (type !== 'response.created' && type !== 'output_audio_buffer.started' &&
                type !== 'output_audio_buffer.stopped' && type !== 'output_audio_buffer.cleared') return
            const id = type === 'response.created' ? m.response?.id : m.response_id
            if (typeof id !== 'string' || !id || id.length > 256) return
            const reply = current
            if (type === 'response.created') {
                if (seen.has(id)) return
                // The ordered data channel can repeat events. Keep recent ids
                // without imposing a lifetime limit on a healthy conversation.
                if (seen.size >= 1024) seen.delete(seen.values().next().value)
                seen.add(id)
                if (reply && reply.id) return retire(reply.playing ? 'interrupted' : 'unheard')
                if (reply) reply.id = id
                return
            }
            if (type === 'output_audio_buffer.started') {
                if (!reply || id !== reply.id) {
                    // Never adopt an earlier turn or a response whose start we missed.
                    return retire(reply?.playing ? 'interrupted' : 'unheard')
                }
                if (reply.ending) return retire('interrupted')
                if (reply.playing) return
                reply.playing = true
                clearTimeout(timer)
                gain.value = 1
                timer = setTimeout(() => { if (current === reply && !reply.ending) retire('interrupted') }, 60000)
            } else if (reply && id === reply.id) {
                if (type === 'output_audio_buffer.cleared' || !reply.playing) return retire('interrupted')
                // The server drained its buffer. Allow the tail already in transit
                // to play, keeping the microphone echo guard on through that tail.
                if (reply.ending) return
                reply.ending = true
                clearTimeout(timer)
                timer = setTimeout(() => { if (current === reply) finish('drained') }, 350)
            }
        }
        mute()
        return {reserve, event, cancel:() => retire('interrupted')}
    }
    """#
}

/// A single microphone session. One reader, serialized writes, no login material in the app.
/// Only the provider's final user transcript can become a request. Never run a model's
/// handoff summary or respond to a server tool request with permission.
public final class CodexCall: @unchecked Sendable {
    public enum Event: Equatable, Sendable {
        case ready, answer(String), words(String), ended
    }
    private let lock = NSLock()
    private let writes = DispatchQueue(label: "TerpPilot.live.writes")
    private var process: Program?
    private enum Phase { case idle, starting, listening, closed, timedOut }
    private var phase = Phase.idle
    private var speechCancelled = false
    private var next = 10, outstanding = 0
    private var thread = ""
    private let startupTimeout: Duration
    private let launch: @Sendable () throws -> Program

    public convenience init() { self.init { try CodexBrain.voiceProgram() } }
    init(startupTimeout: Duration = .seconds(30), launch: @escaping @Sendable () throws -> Program) {
        self.startupTimeout = startupTimeout
        self.launch = launch
    }

    // Newer CLI versions keep disabled servers in the list with empty inventories.
    // Never accept unknown inventory shapes, partial pages or usable capabilities.
    static func isolated(_ result: [String: Any]) -> Bool {
        guard result["nextCursor"] == nil || result["nextCursor"] is NSNull,
              let rows = result["data"] as? [[String: Any]] else { return false }
        return rows.allSatisfy { row in
            let emptyTools = (row["tools"] as? [String: Any])?.isEmpty ?? (row["tools"] as? [Any])?.isEmpty ?? false
            return emptyTools && (row["resources"] as? [Any])?.isEmpty == true &&
                (row["resourceTemplates"] as? [Any])?.isEmpty == true
        }
    }

    static func start(_ id: String, offer: String) -> [String: Any] {
        ["threadId": id, "version": "v3", "outputModality": "audio",
         "transport": ["type": "webrtc", "sdp": offer], "includeStartupContext": false,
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
        case "thread/realtime/sdp":
            guard let sdp = p["sdp"] as? String, sdp.hasPrefix("v=0"), sdp.utf8.count < 128_000 else { return .ended }
            return .answer(sdp)
        default: return nil
        }
    }

    public func run(offer: String, _ deliver: @escaping @MainActor @Sendable (Event) -> Void) async throws {
        try Task.checkCancellation()
        guard offer.hasPrefix("v=0"), offer.utf8.count < 128_000 else { throw Down("Could not start WebRTC.") }
        // Reserve the single reader before launching. A rejected reader must
        // never install a cancellation handler that closes the first one's pipe.
        guard lock.withLock({ if phase != .idle { return false }; phase = .starting; return true })
        else { throw CancellationError() }
        defer { close() }
        let timeout = Task { [weak self, startupTimeout] in
            do { try await Task.sleep(for: startupTimeout); self?.shutdown(onlyStarting: true) } catch {}
        }
        defer { timeout.cancel() }
        do {
            try await withTaskCancellationHandler {
                try Task.checkCancellation()
                guard lock.withLock({ phase == .starting }) else { throw CancellationError() }
                let p = try launch()
                guard lock.withLock({ if phase != .starting { return false }; process = p; return true })
                else { p.kill(); throw CancellationError() }
                try await listen(p, offer: offer, timeout: timeout, deliver)
            } onCancel: { self.close() }   // also wake a reader waiting on a silent pipe
        } catch {
            try Task.checkCancellation()
            if lock.withLock({ phase == .timedOut }) { throw Down("ChatGPT live voice took too long to start.") }
            throw error
        }
    }

    private func listen(_ p: Program, offer: String, timeout: Task<Void, Never>,
                        _ deliver: @escaping @MainActor @Sendable (Event) -> Void) async throws {
        func check() throws {
            try Task.checkCancellation()
            guard lock.withLock({ process === p }) else { throw CancellationError() }
        }
        func receive() async throws -> [String: Any] {
            try check()
            let m = try await p.json()
            try check()
            if m["error"] != nil { throw Down("ChatGPT live voice is unavailable. Check your plan and update Codex.") }
            if m["method"] != nil, m["id"] != nil { throw Down("No tools in voice mode.") }
            return m
        }
        func send(_ id: Int, _ method: String, _ params: [String: Any]) throws {
            try check()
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
        try check()
        try p.send(["jsonrpc": "2.0", "method": "initialized"])
        let account = try await rpc(2, "account/read", [:])
        try CodexBrain.requirePlan(account["account"] as? [String: Any])
        let servers = try await rpc(3, "mcpServerStatus/list", [:])
        guard Self.isolated(servers) else { throw Down("Disable Codex tool servers for voice.") }
        let result = try await rpc(4, "thread/start", ["ephemeral":true, "approvalPolicy":"never", "sandbox":"read-only",
            "cwd": FileManager.default.temporaryDirectory.path, "baseInstructions":"Never use tools."])
        guard let id = (result["thread"] as? [String: Any])?["id"] as? String, !id.isEmpty else { throw Down("No voice thread.") }
        try send(5, "thread/realtime/start", Self.start(id, offer: offer))
        var answer: String?
        var accepted = false, listening = false
        while true {
            let m = try await receive()
            if m["id"] as? Int == 5, m["result"] != nil { accepted = true }
            if let event = Self.decode(m, thread: id) {
                if event == .ended { throw Down("ChatGPT live voice ended.") }
                if case .answer(let sdp) = event { answer = sdp }
                if listening, case .words = event { try await publish(event, from: p, thread: id, deliver) }
            }
            if let answer, accepted && !listening {
                try await publish(.answer(answer), from: p, thread: id, deliver)
                timeout.cancel()
                listening = true
            }
        }
    }

    /// Stop can run during the hop to the main actor. Check ownership here,
    /// then release the lock before a callback that may itself close the call.
    @MainActor private func publish(_ event: Event, from p: Program, thread id: String,
                                    _ deliver: @MainActor @Sendable (Event) -> Void) throws {
        try Task.checkCancellation()
        let current = lock.withLock {
            guard process === p else { return false }
            if case .answer = event { thread = id; phase = .listening }
            return thread == id
        }
        guard current else { throw CancellationError() }
        deliver(event)
    }

    /// Retire the output track without ending transcription.
    public func cancelSpeech() { lock.withLock { speechCancelled = true } }

    public func say(_ text: String) { post("appendSpeech", ["text": text]) }

    private func post(_ method: String, _ fields: [String: Any]) {
        let full = lock.withLock { () -> Bool in
            guard phase == .listening, !speechCancelled else { return false }
            if outstanding >= 24 { return true }
            outstanding += 1
            next += 1
            let n = next, id = thread
            writes.async { [weak self] in
                guard let self else { return }
                defer { self.lock.withLock { self.outstanding -= 1 } }
                guard let p = self.lock.withLock({ self.speechCancelled ? nil : self.process }) else { return }
                var params = fields
                params["threadId"] = id
                do { try p.send(["jsonrpc":"2.0", "id": n, "method": "thread/realtime/" + method, "params": params]) }
                catch { self.close() }
            }
            return false
        }
        if full { close() }
    }

    public func close() { shutdown(onlyStarting: false) }

    private func shutdown(onlyStarting: Bool) {
        let old = lock.withLock { () -> Program? in
            guard phase != .closed, phase != .timedOut, !onlyStarting || phase == .starting else { return nil }
            phase = onlyStarting ? .timedOut : .closed
            defer { process = nil; thread = "" }
            return process
        }
        old?.kill()
    }
    deinit { close() }
}

import Accelerate
import Foundation

/// Settings for an optional local or LAN OpenAI-compatible speech server (`/v1/audio/transcriptions` and `/v1/audio/speech`).
/// Apple's on-device speech recognition and synthesis stay the defaults (`enabled == false`, `ttsEnabled == false`) and take over automatically if the server is off.
public struct SpeechServerConfig: Codable, Equatable, Sendable {
    public var enabled = false
    public var address = "http://127.0.0.1:8000/v1" {
        didSet { if address != oldValue { model = "" } }    // a model belongs to the previous endpoint
    }
    public var model = ""
    public var ttsEnabled = false
    public var ttsAddress = "" {
        didSet {
            if ttsAddress != oldValue {
                ttsEnabled = false
                ttsModel = ""
                ttsVoice = ""
            }
        }
    }
    public var ttsModel = ""
    public var ttsVoice = ""

    // Audio input and spoken replies are separate permissions, even on the same host.
    public var effectiveTTSAddress: String { ttsAddress.trimmingCharacters(in: .whitespacesAndNewlines) }

    public var transcription: SpeechServerConfig {
        SpeechServerConfig(enabled: enabled, address: address, model: model)
    }

    public init(
        enabled: Bool = false,
        address: String = "http://127.0.0.1:8000/v1",
        model: String = "",
        ttsEnabled: Bool = false,
        ttsAddress: String = "",
        ttsModel: String = "",
        ttsVoice: String = ""
    ) {
        self.enabled = enabled
        self.address = address
        self.model = model
        self.ttsAddress = ttsAddress
        self.ttsEnabled = ttsEnabled
        self.ttsModel = ttsModel
        self.ttsVoice = ttsVoice
    }

    public init(from d: Decoder) throws {
        self.init()
        let c = try d.container(keyedBy: CodingKeys.self)
        if let v = try? c.decode(Bool.self, forKey: .enabled) { enabled = v }
        if let v = try? c.decode(String.self, forKey: .address) { address = v }
        if let v = try? c.decode(String.self, forKey: .model) { model = v }
        if let v = try? c.decode(String.self, forKey: .ttsAddress) { ttsAddress = v }
        if !effectiveTTSAddress.isEmpty, let v = try? c.decode(Bool.self, forKey: .ttsEnabled) { ttsEnabled = v }
        if let v = try? c.decode(String.self, forKey: .ttsModel) { ttsModel = v }
        if let v = try? c.decode(String.self, forKey: .ttsVoice) { ttsVoice = v }
    }
}

/// Client and WAV/multipart helpers for OpenAI-compatible speech recognition servers (Whisper, Parakeet, Speaches, KoboldCpp, whisper.cpp, LocalAI).
public enum SpeechServer {
    public static let grok = "https://api.grok.com/v1"
    public static let sampleRate = 16_000
    public static let retryCooldown: TimeInterval = 20

    private static let asrModelPattern = Rule(
        #"whisper|parakeet|canary|transcri|\basr\b|\bstt\b|moonshine|sensevoice|paraformer|voxtral"#,
        .caseInsensitive
    )
    private static let ttsModelPattern = Rule(
        #"tts|kokoro|piper|orpheus|chatterbox|\bbark\b|\bdia\b|\bcsm\b|text-to-speech|embed|rerank"#,
        .caseInsensitive
    )

    public typealias Sender = @Sendable (URLRequest) async throws -> (Data, URLResponse)

    public static func isCancellation(_ error: Error) -> Bool {
        if error is CancellationError { return true }
        if (error as? URLError)?.code == .cancelled { return true }
        let ns = error as NSError
        return ns.domain == NSURLErrorDomain && ns.code == NSURLErrorCancelled
    }

    /// Only canonical loopback literals and the exact localhost name. A LAN address,
    /// host prefix, or name that happens to resolve to loopback is not a credential boundary.
    static func loopback(_ url: URL, raw: String) -> Bool {
        guard let host = url.host?.lowercased(), let start = raw.range(of: "://")?.upperBound else { return false }
        let authority = raw[start...].prefix { $0 != "/" }.lowercased()
        let literal = host == "::1" ? "[::1]" : host
        guard authority == literal + (url.port.map { ":\($0)" } ?? "") else { return false }
        if literal == "localhost" || literal == "[::1]" { return true }
        let parts = literal.split(separator: ".", omittingEmptySubsequences: false)
        return parts.count == 4 && parts.first == "127" && parts.allSatisfy { part in
            guard let octet = UInt8(part) else { return false }
            return String(octet) == String(part)
        }
    }

    /// Validates the server base URL, allowing plain HTTP only on this Mac or a private network (`WebBrain.isHome`),
    /// and rejecting names that resolve to public addresses (`WebBrain.leadsAway`).
    public static func validatedBaseURL(_ raw: String, resolveHost: Bool = true, apiKey: String = "") throws -> URL {
        let trimmed = raw.trimmingCharacters(in: CharacterSet(charactersIn: " /\n\t"))
        guard !trimmed.isEmpty, let url = URL(string: trimmed),
              let scheme = url.scheme?.lowercased(), (scheme == "http" || scheme == "https"),
              let host = url.host, !host.isEmpty, url.user == nil, url.password == nil,
              url.query == nil, url.fragment == nil else {
            throw Down("Give the server's address, such as http://127.0.0.1:8000/v1.")
        }
        if scheme == "http", !loopback(url, raw: trimmed) {
            guard apiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                throw Down("Use HTTPS to send a speech server key to another machine.")
            }
            if !WebBrain.isHome(trimmed) {
                throw Down("Use https for a speech server outside your network.")
            }
            if resolveHost, !WebBrain.isPrivate(host), host.lowercased() != "localhost" {
                let addrs = WebBrain.stands(for: host)
                if !addrs.isEmpty && WebBrain.leadsAway(addrs) {
                    throw Down("Use https for a speech server outside your network.")
                }
            }
        }
        return url
    }

    /// Replies may contain text from a document. Only this Mac can receive it over HTTP.
    public static func validatedVoiceURL(_ raw: String, apiKey: String = "") throws -> URL {
        let address = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !address.isEmpty else { throw Down("Enter a server address for spoken replies.") }
        let base = try validatedBaseURL(address, resolveHost: false, apiKey: apiKey)
        guard base.scheme?.lowercased() == "https" || loopback(base, raw: address) else {
            throw Down("Use HTTPS for spoken replies unless the server runs on this Mac.")
        }
        return base
    }

    private static func request(_ address: String, path: String, key: String, timeout: TimeInterval, voice: Bool = false) throws -> URLRequest {
        let token = key.trimmingCharacters(in: .whitespacesAndNewlines)
        guard token.rangeOfCharacter(from: .controlCharacters) == nil else { throw Down("Check the speech server key.") }
        let base = try (voice ? validatedVoiceURL(address, apiKey: token) : validatedBaseURL(address, apiKey: token))
        var req = URLRequest(url: base.appendingPathComponent(path), timeoutInterval: timeout)
        if !token.isEmpty { req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        return req
    }

    /// Resamples mono Float32 PCM from `sourceRate` to 16 kHz mono using linear interpolation.
    public static func resampleTo16k(_ samples: [Float], from sourceRate: Double) -> [Float] {
        guard !samples.isEmpty, sourceRate > 0 else { return [] }
        if abs(sourceRate - Double(sampleRate)) < 1.0 { return samples }
        let ratio = sourceRate / Double(sampleRate)
        let outCount = max(1, Int((Double(samples.count) / ratio).rounded()))
        var out = [Float](repeating: 0, count: outCount)
        let last = samples.count - 1
        for i in 0..<outCount {
            let pos = Double(i) * ratio
            let idx = min(last, Int(pos))
            let next = min(last, idx + 1)
            let frac = Float(pos - Double(idx))
            out[i] = samples[idx] + (samples[next] - samples[idx]) * frac
        }
        return out
    }

    /// Encodes 16 kHz mono Float32 samples (`-1.0...1.0`) into a standard 16-bit signed PCM RIFF/WAV file.
    public static func encodeWAV(samples: [Float], sampleRate: Int = SpeechServer.sampleRate) -> Data {
        let dataSize = UInt32(samples.count * 2)
        let chunkSize = 36 + dataSize
        let byteRate = UInt32(sampleRate * 2)
        var out = Data(capacity: Int(44 + dataSize))
        func appendLE<T: FixedWidthInteger>(_ v: T) {
            var le = v.littleEndian
            withUnsafeBytes(of: &le) { out.append(contentsOf: $0) }
        }
        out.append(contentsOf: "RIFF".utf8)
        appendLE(chunkSize)
        out.append(contentsOf: "WAVE".utf8)
        out.append(contentsOf: "fmt ".utf8)
        appendLE(UInt32(16))             // PCM subchunk size
        appendLE(UInt16(1))              // PCM format
        appendLE(UInt16(1))              // mono
        appendLE(UInt32(sampleRate))
        appendLE(byteRate)
        appendLE(UInt16(2))              // block align
        appendLE(UInt16(16))             // bits per sample
        out.append(contentsOf: "data".utf8)
        appendLE(dataSize)
        for s in samples {
            let clamped = max(-1.0, min(1.0, s))
            let scaled = Int16((clamped * 32767.0).rounded())
            appendLE(scaled)
        }
        return out
    }

    /// Builds a standard `multipart/form-data` payload for OpenAI's `/v1/audio/transcriptions`.
    public static func multipartBody(wav: Data, model: String, language: Tongue? = nil, boundary: String) -> Data {
        var body = Data()
        func addField(_ name: String, _ value: String) {
            body.append(contentsOf: "--\(boundary)\r\n".utf8)
            body.append(contentsOf: "Content-Disposition: form-data; name=\"\(name)\"\r\n\r\n".utf8)
            body.append(contentsOf: "\(value)\r\n".utf8)
        }
        body.append(contentsOf: "--\(boundary)\r\n".utf8)
        body.append(contentsOf: "Content-Disposition: form-data; name=\"file\"; filename=\"speech.wav\"\r\n".utf8)
        body.append(contentsOf: "Content-Type: audio/wav\r\n\r\n".utf8)
        body.append(wav)
        body.append(contentsOf: "\r\n".utf8)

        let cleanModel = model.trimmingCharacters(in: .whitespacesAndNewlines)
        addField("model", cleanModel.isEmpty ? "whisper-1" : cleanModel)
        addField("response_format", "json")
        if let language { addField("language", language.rawValue) }
        body.append(contentsOf: "--\(boundary)--\r\n".utf8)
        return body
    }

    /// Queries `<address>/models` and returns ASR model IDs first (Whisper, Parakeet, Canary, etc.).
    public static func discoverModels(
        address: String,
        apiKey: String = "",
        send: Sender? = nil
    ) async throws -> [String] {
        var req = try request(address, path: "models", key: apiKey, timeout: 5)
        req.httpMethod = "GET"

        let (data, resp) = try await perform(req, timeout: 5, send: send)
        let status = (resp as? HTTPURLResponse)?.statusCode ?? 0
        guard (200...299).contains(status) else {
            throw Down(errorMessage(status: status, data: data))
        }
        guard let root = try? JSONSerialization.jsonObject(with: data) else { return [] }
        let rows: [Any]
        if let dict = root as? [String: Any] {
            rows = (dict["data"] as? [Any]) ?? (dict["models"] as? [Any]) ?? []
        } else if let list = root as? [Any] {
            rows = list
        } else {
            return []
        }
        var ids: [String] = []
        var seen = Set<String>()
        for row in rows {
            let id: String?
            if let s = row as? String { id = s }
            else if let d = row as? [String: Any] { id = (d["id"] as? String) ?? (d["name"] as? String) }
            else { id = nil }
            if let id, !id.isEmpty, id.count <= 200, seen.insert(id).inserted {
                ids.append(id)
            }
        }
        let asr = ids.filter { asrModelPattern.has($0) }
        if !asr.isEmpty { return asr }
        return ids.filter { !ttsModelPattern.has($0) }
    }

    /// Queries `<address>/audio/voices` and returns available TTS voice identifiers.
    public static func discoverVoices(
        address: String,
        apiKey: String = "",
        send: Sender? = nil
    ) async throws -> [String] {
        var req = try request(address, path: "audio/voices", key: apiKey, timeout: 5, voice: true)
        req.httpMethod = "GET"

        let (data, resp) = try await perform(req, timeout: 5, send: send, limit: 512 * 1024)
        let status = (resp as? HTTPURLResponse)?.statusCode ?? 0
        guard (200...299).contains(status) else {
            throw Down(voiceError(status, endpoint: "/audio/voices"))
        }
        guard let root = try? JSONSerialization.jsonObject(with: data) else { return [] }
        let rows: [Any]
        if let dict = root as? [String: Any] {
            rows = (dict["voices"] as? [Any]) ?? (dict["data"] as? [Any]) ?? []
        } else if let list = root as? [Any] {
            rows = list
        } else {
            return []
        }
        var ids: [String] = []
        var seen = Set<String>()
        for row in rows {
            let candidates: [String]
            if let s = row as? String { candidates = [s] }
            else if let d = row as? [String: Any] {
                candidates = ["id", "voice_id", "name", "voice"].compactMap { d[$0] as? String }
            } else { continue }
            // A broken identifier can fall through to a valid one, but a duplicate
            // is the same voice and must never be advertised again under its label.
            let trimmed = candidates.lazy.map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            if let id = trimmed.first(where: {
                !$0.isEmpty && $0.count <= 200 && $0.rangeOfCharacter(from: .controlCharacters) == nil
            }), seen.insert(id).inserted {
                ids.append(id)
                if ids.count == 512 { break }
            }
        }
        return ids
    }

    /// Synthesizes spoken audio via `<effectiveTTSAddress>/audio/speech` and returns the audio bytes (WAV).
    public static func synthesize(
        text: String,
        config: SpeechServerConfig,
        apiKey: String = "",
        language: Tongue? = nil,
        speed: Double = 1.0,
        send: Sender? = nil
    ) async throws -> Data {
        let input = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !input.isEmpty else { return Data() }
        guard config.ttsEnabled else { throw Down("Spoken replies are turned off for this server.") }
        guard input.utf8.count <= 32_768 else { throw Down("This reply is too long for the speech server.") }
        let isGrok = config.effectiveTTSAddress == grok
        if isGrok && apiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { throw Down("Save a Grok API key for spoken replies.") }
        var req = try request(config.effectiveTTSAddress, path: isGrok ? "tts" : "audio/speech", key: apiKey, timeout: 15, voice: true)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")

        let voice = config.ttsVoice.trimmingCharacters(in: .whitespacesAndNewlines)
        let ttsModel = config.ttsModel.trimmingCharacters(in: .whitespacesAndNewlines)
        guard voice.utf8.count <= 1024, ttsModel.utf8.count <= 1024 else { throw Down("Check the voice and model names.") }
        var payload: [String: Any] = [
            "input": input,
            "voice": voice.isEmpty ? "alloy" : voice,
            "response_format": "wav",
            "speed": min(2.0, max(0.5, speed)),
        ]
        // Other servers may supply their own model and accept a language hint.
        let openAI = req.url.map {
            $0.scheme?.lowercased() == "https" && $0.host?.lowercased() == "api.openai.com" &&
                ($0.port ?? 443) == 443 && $0.path == "/v1/audio/speech"
        } ?? false
        if !ttsModel.isEmpty { payload["model"] = ttsModel }
        else if openAI { payload["model"] = "tts-1" }
        if let language, !openAI { payload["language"] = language.rawValue }
        if isGrok {
            // The reply can be in a different language from the interface.
            payload = ["text": input, "voice_id": voice.isEmpty ? "eve" : voice, "language": "auto"]
        }
        req.httpBody = try JSONSerialization.data(withJSONObject: payload, options: [.sortedKeys, .withoutEscapingSlashes])

        let (data, resp) = try await perform(req, timeout: 15, send: send, limit: 12 * 1024 * 1024)
        let status = (resp as? HTTPURLResponse)?.statusCode ?? 0
        guard (200...299).contains(status) else { throw Down(voiceError(status, endpoint: isGrok ? "/tts" : "/audio/speech")) }
        if isGrok {
            guard data.count > 44, data.starts(with: "ID3".utf8) || (data[0] == 255 && (data[1] & 224) == 224) else {
                throw Down("Grok didn’t return MP3 audio.")
            }
            return data
        }
        // We never request a byte range. A partial response can end on a
        // complete frame while leaving both WAV sizes unknown.
        guard status != 206, hasWAVAudio(data) else {
            throw Down("The speech server did not return complete WAV audio.")
        }
        return data
    }

    // AVAudioPlayer can play a truncated response as a successful shorter
    // clip. Check both declared lengths before handing it the reply.
    private static func hasWAVAudio(_ data: Data) -> Bool {
        guard data.count > 44, data.starts(with: "RIFF".utf8), data.dropFirst(8).starts(with: "WAVE".utf8) else { return false }
        // A streaming writer can use all ones until the final size is known.
        func size(_ chunk: Data) -> Int? {
            let length = chunk.dropFirst(4).prefix(4).reversed().reduce(0) { ($0 << 8) | Int($1) }
            return length == Int(UInt32.max) ? nil : length
        }
        let length = size(data) ?? (data.count - 8)
        guard length >= 4, length <= data.count - 8 else { return false }
        var chunks = data.dropFirst(12).prefix(length - 4)
        var frameBytes: Int?
        while chunks.count >= 8 {
            let payload = chunks.dropFirst(8)
            if chunks.starts(with: "data".utf8) {
                let count = size(chunks) ?? payload.count
                guard let frameBytes, count > 0, count <= payload.count else { return false }
                return count.isMultiple(of: frameBytes)
            }
            // Metadata can precede the samples. Odd-sized chunks have a pad byte.
            guard let count = size(chunks), count <= payload.count else { return false }
            if chunks.starts(with: "fmt ".utf8) {
                guard frameBytes == nil, count >= 16 else { return false }
                func word(_ offset: Int) -> Int {
                    payload.dropFirst(offset).prefix(2).reversed().reduce(0) { ($0 << 8) | Int($1) }
                }
                let channels = word(2), alignment = word(12), bits = word(14)
                guard channels > 0, alignment > 0, word(4) != 0 || word(6) != 0 else { return false }
                var format = word(0)
                if format == 0xfffe { // WAVEFORMATEXTENSIBLE carries the subtype at offset 24.
                    guard count >= 40, word(16) >= 22, word(16) <= count - 18 else { return false }
                    format = word(24)
                }
                // Uncompressed PCM and float must end on a whole frame. A pad
                // byte after an odd payload is never part of the final sample.
                if format == 1 || format == 3 {
                    guard bits > 0, alignment == channels * ((bits + 7) / 8) else { return false }
                    frameBytes = alignment
                } else {
                    frameBytes = 1 // Leave compressed packet validation to the decoder.
                }
            }
            chunks = payload.dropFirst(count + count % 2)
        }
        return false
    }

    // A server can echo the input or its Authorization header in an error body.
    private static func voiceError(_ status: Int, endpoint: String) -> String {
        if status == 401 || status == 403 { return "Check the key for the spoken replies server." }
        if status == 404 { return "That server has no \(endpoint) endpoint. Check the address (including /v1)." }
        return "The spoken replies server answered with error \(status)."
    }

    /// Sends 16 kHz mono PCM samples to `<address>/audio/transcriptions` and returns the recognized text.
    public static func transcribe(
        samples: [Float],
        sampleRate: Int = SpeechServer.sampleRate,
        config: SpeechServerConfig,
        apiKey: String = "",
        language: Tongue? = nil,
        send: Sender? = nil
    ) async throws -> String {
        guard !samples.isEmpty else { return "" }
        var req = try request(config.address, path: "audio/transcriptions", key: apiKey, timeout: 10)
        let boundary = "TerpPilot-\(UUID().uuidString)"
        let wav = encodeWAV(samples: samples, sampleRate: sampleRate)
        let body = multipartBody(wav: wav, model: config.model, language: language, boundary: boundary)

        req.httpMethod = "POST"
        req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        req.httpBody = body

        let (data, resp) = try await perform(req, timeout: 10, send: send)
        let status = (resp as? HTTPURLResponse)?.statusCode ?? 0
        guard (200...299).contains(status) else {
            throw Down(errorMessage(status: status, data: data))
        }
        return try parseTranscript(data)
    }

    /// Probes `<address>/audio/transcriptions` with a short silent WAV and returns round-trip latency in milliseconds.
    public static func test(
        config: SpeechServerConfig,
        apiKey: String = "",
        send: Sender? = nil
    ) async throws -> Int {
        let started = Date()
        let silence = [Float](repeating: 0, count: sampleRate / 2) // 0.5s
        _ = try await transcribe(samples: silence, config: config, apiKey: apiKey, send: send)
        return max(1, Int((Date().timeIntervalSince(started) * 1000).rounded()))
    }

    /// Parses JSON `{"text": "..."}` or plain-text responses from `/v1/audio/transcriptions`.
    public static func parseTranscript(_ data: Data) throws -> String {
        let raw = String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
        if raw.first == "{" || raw.first == "[" || raw.first == "<" {
            guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any], let text = obj["text"] as? String else {
                throw Down("The speech server did not return a transcript.")
            }
            return text.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        return raw
    }

    private static func perform(_ req: URLRequest, timeout: TimeInterval, send: Sender?, limit: Int? = nil) async throws -> (Data, URLResponse) {
        do {
            try Task.checkCancellation()
            let tooLarge = Down("The speech server returned too much data.")
            if let send {
                let (data, response) = try await send(req)
                try Task.checkCancellation()
                if let limit, data.count > limit || response.expectedContentLength > Int64(limit) { throw tooLarge }
                return (data, response)
            }
            let cfg = URLSessionConfiguration.ephemeral
            cfg.timeoutIntervalForRequest = timeout
            cfg.timeoutIntervalForResource = limit == nil ? timeout + 2 : timeout
            cfg.urlCredentialStorage = nil
            cfg.httpShouldSetCookies = false
            if let url = req.url, WebBrain.isHome(url.absoluteString) || loopback(url, raw: url.absoluteString) {
                cfg.connectionProxyDictionary = [:]          // local or LAN speech servers never go through a proxy
            }
            let session = URLSession(configuration: cfg)
            defer { session.invalidateAndCancel() }
            guard let limit else {
                let result = try await session.data(for: req, delegate: WebBrain.Stay())
                try Task.checkCancellation()
                return result
            }
            // Enforce the cap while receiving chunked or compressed audio too.
            return try await withTaskCancellationHandler {
                let (bytes, response) = try await session.bytes(for: req, delegate: WebBrain.Stay())
                guard response.expectedContentLength <= Int64(limit) else { throw tooLarge }
                var data = Data(capacity: max(0, Int(response.expectedContentLength)))
                for try await byte in bytes {
                    guard data.count < limit else { throw tooLarge }
                    if data.count.isMultiple(of: 16_384) { try Task.checkCancellation() }
                    data.append(byte)
                }
                try Task.checkCancellation()
                return (data, response)
            } onCancel: { session.invalidateAndCancel() }
        } catch let e as Down {
            throw e
        } catch is CancellationError {
            throw CancellationError()
        } catch let e as URLError where e.code == .cancelled {
            throw e
        } catch let e as URLError {
            switch e.code {
            case .timedOut: throw Down("The speech server took too long to answer.")
            case .cannotConnectToHost, .networkConnectionLost: throw Down("Nothing is running at that speech server address.")
            case .cannotFindHost, .dnsLookupFailed: throw Down("There is no machine with that name.")
            default: throw Down("The speech server could not be reached.")
            }
        } catch {
            throw Down("The speech server could not be reached.")
        }
    }

    private static func errorMessage(status: Int, data: Data) -> String {
        if let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            if let err = obj["error"] as? [String: Any], let msg = err["message"] as? String, !msg.isEmpty {
                return String(msg.prefix(160))
            }
            for k in ["error", "detail", "message"] {
                if let s = obj[k] as? String, !s.isEmpty { return String(s.prefix(160)) }
            }
        }
        if status == 404 { return "That server has no /audio/transcriptions endpoint. Check the address (including /v1)." }
        return "The speech server answered with error \(status)."
    }
}

/// Thread-safe energy-gated 16 kHz utterance buffer for local speech servers.
/// Keeps a short pre-roll so word starts are not clipped, and emits a complete utterance after a brief silence.
public final class ServerSpeechBuffer: @unchecked Sendable {
    private let lock = NSLock()
    private let speechThreshold: Float
    private let silenceSamples: Int
    private let preRollSamples: Int
    private let minSpeechSamples: Int
    private let maxUtteranceSamples: Int
    private let adaptiveNoiseFloor: Bool
    private let noiseMultiplier: Float
    private let tailPadSamples: Int?

    private var preRoll: [Float] = []
    private var active: [Float] = []
    private var inSpeech = false
    private var trailingQuiet = 0
    private var voicedSamples = 0
    private var noiseFloor: Float = 0
    private var cooldownUntil = Date.distantPast

    public init(
        speechThreshold: Float = 0.012,
        silenceSeconds: Double = 0.38,
        preRollSeconds: Double = 0.25,
        minSpeechSeconds: Double = 0.18,
        maxUtteranceSeconds: Double = 25.0,
        adaptiveNoiseFloor: Bool = true,
        noiseMultiplier: Float = 2.2,
        tailPadSeconds: Double? = nil
    ) {
        self.speechThreshold = speechThreshold
        let rate = Double(SpeechServer.sampleRate)
        self.silenceSamples = max(1, Int(silenceSeconds * rate))
        self.preRollSamples = max(1, Int(preRollSeconds * rate))
        self.minSpeechSamples = max(1, Int(minSpeechSeconds * rate))
        self.maxUtteranceSamples = max(1, Int(maxUtteranceSeconds * rate))
        self.adaptiveNoiseFloor = adaptiveNoiseFloor
        self.noiseMultiplier = noiseMultiplier
        self.tailPadSamples = tailPadSeconds.map { max(0, Int($0 * rate)) }
    }

    /// Returns true while the speech server is in fallback cooldown after an error.
    public func inCooldown(at now: Date = Date()) -> Bool {
        lock.withLock { now < cooldownUntil }
    }

    /// Marks the server unavailable for `seconds` (default 20s) so Apple speech takes over cleanly.
    public func markFailed(cooldown seconds: TimeInterval = SpeechServer.retryCooldown, now: Date = Date()) {
        lock.withLock {
            cooldownUntil = now.addingTimeInterval(seconds)
        }
    }

    public var hasSpeech: Bool { lock.withLock { inSpeech } }

    /// Clears fallback cooldown after a successful server transcription.
    public func markHealthy() {
        lock.withLock { cooldownUntil = .distantPast }
    }

    /// Discard audio at a cut. Relearn the room when the input session changes.
    public func reset(keepingNoiseFloor: Bool = true) {
        lock.withLock {
            preRoll = []; active = []; inSpeech = false; trailingQuiet = 0; voicedSamples = 0
            if !keepingNoiseFloor { noiseFloor = 0 }
        }
    }

    /// Appends 16 kHz mono samples and returns a finalized utterance once trailing silence (or max length) is reached.
    public func append(_ samples: [Float]) -> [Float]? {
        guard !samples.isEmpty else { return nil }
        let rms = vDSP.rootMeanSquare(samples)
        return lock.withLock {
            let threshold = adaptiveNoiseFloor && noiseFloor > 0
                ? max(speechThreshold, noiseFloor * noiseMultiplier)
                : speechThreshold
            let voiced = rms >= threshold
            if !inSpeech {
                if voiced {
                    inSpeech = true
                    trailingQuiet = 0
                    voicedSamples = samples.count
                    active = preRoll + samples
                    preRoll = []
                } else {
                    // Learn room noise only while idle. A sustained voice must never raise its own threshold.
                    if adaptiveNoiseFloor {
                        noiseFloor = noiseFloor == 0 ? rms : min(0.15, noiseFloor * 0.88 + rms * 0.12)
                    }
                    preRoll.append(contentsOf: samples)
                    if preRoll.count > preRollSamples {
                        preRoll.removeFirst(preRoll.count - preRollSamples)
                    }
                    return nil
                }
            } else {
                active.append(contentsOf: samples)
                if voiced {
                    trailingQuiet = 0
                    voicedSamples += samples.count
                } else {
                    trailingQuiet += samples.count
                }
            }

            if active.count >= maxUtteranceSamples || trailingQuiet >= silenceSamples {
                let captured = trimTrailingSilence()
                let enough = voicedSamples >= minSpeechSamples
                active = []; preRoll = []; inSpeech = false; trailingQuiet = 0; voicedSamples = 0
                return enough ? captured : nil
            }
            return nil
        }
    }

    /// Forces any in-progress spoken audio to flush immediately.
    public func flush() -> [Float]? {
        lock.withLock {
            // Only an automatic endpoint has a full silence interval.
            // At key-up a soft last syllable may still be in a quiet block.
            let enough = inSpeech && voicedSamples >= minSpeechSamples
            let captured = enough ? active : nil
            active = []; preRoll = []; inSpeech = false; trailingQuiet = 0; voicedSamples = 0
            return captured
        }
    }

    private func trimTrailingSilence() -> [Float] {
        guard let tailPadSamples else { return active }
        let excess = max(0, trailingQuiet - tailPadSamples)
        guard excess > 0, active.count > excess else { return active }
        return Array(active.dropLast(excess))
    }
}

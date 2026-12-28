import Accelerate
import AVFoundation
import Foundation
import Testing
@testable import TerpCore

@Suite struct SpeechServerTests {

    @Test func encodesValid16kMonoWAVHeaderAndSamples() {
        let samples: [Float] = [0.0, 0.5, -0.5, 1.0, -1.0]
        let wav = SpeechServer.encodeWAV(samples: samples, sampleRate: 16_000)
        #expect(wav.count == 44 + samples.count * 2)
        #expect(String(decoding: wav[0..<4], as: UTF8.self) == "RIFF")
        #expect(String(decoding: wav[8..<12], as: UTF8.self) == "WAVE")
        #expect(String(decoding: wav[36..<40], as: UTF8.self) == "data")
    }

    @Test func resamples48kTo16kMono() {
        let input = (0..<480).map { sin(Float($0) * 0.1) }
        let out = SpeechServer.resampleTo16k(input, from: 48_000)
        #expect(out.count == 160)
    }

    @Test func validatesLocalHTTPAndBlocksCleartextInternet() throws {
        _ = try SpeechServer.validatedBaseURL("http://127.0.0.1:8000/v1")
        _ = try SpeechServer.validatedBaseURL("http://192.168.1.25:8000/v1")
        _ = try SpeechServer.validatedBaseURL("https://asr.example.com/v1")
        #expect(throws: Down.self) {
            _ = try SpeechServer.validatedBaseURL("http://asr.example.com/v1")
        }
    }

    @Test(arguments: [
        "192.168.1.25", "10.0.0.5", "box.local", "localhost.example.com", "127.0.0.1.local",
        "127.0.0.1@192.168.1.2", "127.1", "127.0.0.01", "127.0.0.999", "127.0.0.1%2elocal",
        "localhost.evil.lan", "2130706433", "[::ffff:192.168.1.1]"
    ])
    func refusesCleartextKeysBeforeAnyRequest(_ host: String) async {
        let cfg = SpeechServerConfig(enabled: true, address: "http://\(host):8000/v1")
        let reject: SpeechServer.Sender = { _ in
            Issue.record("A request reached the sender for \(host)")
            throw Down("unexpected request")
        }
        do {
            _ = try await SpeechServer.discoverModels(address: cfg.address, apiKey: " example ", send: reject)
            Issue.record("Discovery accepted \(host)")
        } catch { #expect(error is Down) }
        do {
            _ = try await SpeechServer.transcribe(samples: [0.2], config: cfg, apiKey: "example", send: reject)
            Issue.record("Transcription accepted \(host)")
        } catch { #expect(error is Down) }
        do {
            _ = try await SpeechServer.test(config: cfg, apiKey: "example", send: reject)
            Issue.record("The probe accepted \(host)")
        } catch { #expect(error is Down) }
    }

    @Test(arguments: [
        "https://speech.example.com/v1", "http://localhost:8000/v1", "http://127.0.0.1:8000/v1",
        "http://127.0.0.2:8000/v1", "http://[::1]:8000/v1", "http://192.168.1.25:8000/v1"
    ])
    func supportsSecureAndLocalServers(_ address: String) async throws {
        let cfg = SpeechServerConfig(enabled: true, address: address)
        let lan = address.hasPrefix("http://192."), key = lan ? "  " : " example "
        let sender: SpeechServer.Sender = { req in
            let auth = req.value(forHTTPHeaderField: "Authorization")
            #expect(auth == (lan ? nil : "Bearer example"))
            let url = try #require(req.url)
            let ok = try #require(HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil, headerFields: nil))
            let body = req.httpMethod == "GET" ? #"{"data":[{"id":"whisper"}]}"# : #"{"text":"hello"}"#
            return (Data(body.utf8), ok)
        }
        let models = try await SpeechServer.discoverModels(address: address, apiKey: key, send: sender)
        let text = try await SpeechServer.transcribe(samples: [0.2], config: cfg, apiKey: key, send: sender)
        #expect(models == ["whisper"])
        #expect(text == "hello")
    }

    @Test func changingServerDropsTheSelectedModel() throws {
        var cfg = SpeechServerConfig(enabled: true, model: "whisper")
        let same = cfg.address
        cfg.address = same
        #expect(cfg.model == "whisper")
        let saved = try JSONEncoder().encode(cfg)
        #expect(try JSONDecoder().decode(SpeechServerConfig.self, from: saved) == cfg)
        cfg.address = "https://other.example.com/v1"
        #expect(cfg.model.isEmpty)
    }

    @Test func discoversASRModelsBeforeChatAndTTSModels() async throws {
        let ok = HTTPURLResponse(url: URL(string: "http://127.0.0.1:8000/v1/models")!, statusCode: 200, httpVersion: nil, headerFields: nil)!
        let payload = #"{"data":[{"id":"llama-3-8b"},{"id":"kokoro-tts"},{"id":"nvidia/parakeet-tdt-0.6b-v3"},{"id":"Systran/faster-whisper-small"}]}"#
        let found = try await SpeechServer.discoverModels(address: "http://127.0.0.1:8000/v1") { req in
            #expect(req.url?.path.hasSuffix("/v1/models") == true)
            return (Data(payload.utf8), ok)
        }
        #expect(found == ["nvidia/parakeet-tdt-0.6b-v3", "Systran/faster-whisper-small"])
    }

    @Test func transcribesMultipartRequestAndParsesJSON() async throws {
        let cfg = SpeechServerConfig(enabled: true, address: "http://127.0.0.1:8000/v1", model: "parakeet-tdt-0.6b-v3")
        let ok = HTTPURLResponse(url: URL(string: "http://127.0.0.1:8000/v1/audio/transcriptions")!, statusCode: 200, httpVersion: nil, headerFields: nil)!
        let text = try await SpeechServer.transcribe(
            samples: [0.1, -0.1, 0.2, -0.2],
            config: cfg,
            apiKey: "test-key"
        ) { req in
            let body = String(decoding: req.httpBody ?? Data(), as: UTF8.self)
            #expect(req.value(forHTTPHeaderField: "Content-Type")?.hasPrefix("multipart/form-data; boundary=") == true)
            #expect(req.value(forHTTPHeaderField: "Authorization") == "Bearer test-key")
            #expect(body.contains("name=\"model\"\r\n\r\nparakeet-tdt-0.6b-v3"))
            #expect(body.contains("filename=\"speech.wav\""))
            #expect(!body.contains("name=\"prompt\""))
            return (Data(#"{"text":"  open Safari  "}"#.utf8), ok)
        }

        #expect(text == "open Safari")
    }

    @Test func badResponseIsNotACommand() throws {
        #expect(throws: Down.self) { try SpeechServer.parseTranscript(Data(#"{"error":"yes"}"#.utf8)) }
        #expect(throws: Down.self) { try SpeechServer.parseTranscript(Data("<html>yes</html>".utf8)) }
        #expect(try SpeechServer.parseTranscript(Data("hello ".utf8)) == "hello")
        #expect(throws: Down.self) { try SpeechServer.validatedBaseURL("https://server.example/v1?key=example") }
    }

    @Test func speechBufferPreRollsFlushesOnSilenceAndTracksCooldown() {
        let buf = ServerSpeechBuffer(speechThreshold: 0.05, silenceSeconds: 0.2, preRollSeconds: 0.05, minSpeechSeconds: 0.05, maxUtteranceSeconds: 5.0)
        let quiet = [Float](repeating: 0.001, count: 1600) // 100ms
        let loud = [Float](repeating: 0.2, count: 1600)    // 100ms

        #expect(buf.append(quiet) == nil)
        #expect(buf.append(loud) == nil)
        #expect(buf.append(quiet) == nil) // 100ms trailing quiet (< 200ms)
        let emitted = buf.append(quiet)   // 200ms trailing quiet -> flushes!
        #expect(emitted != nil)
        #expect((emitted?.count ?? 0) >= 4800)

        let t0 = Date(timeIntervalSince1970: 1_700_000_000)
        #expect(!buf.inCooldown(at: t0))
        buf.markFailed(cooldown: 20, now: t0)
        #expect(buf.inCooldown(at: t0.addingTimeInterval(10)))
        #expect(!buf.inCooldown(at: t0.addingTimeInterval(21)))
        buf.markHealthy()
        #expect(!buf.inCooldown(at: t0))
    }

    @Test func speechServerConfigDefaultsToAppleBuiltIn() throws {
        let decoded = try JSONDecoder().decode(SpeechServerConfig.self, from: Data("{}".utf8))
        #expect(decoded.enabled == false)
        #expect(decoded.address == "http://127.0.0.1:8000/v1")
        #expect(decoded.model == "")
    }

    @Test func testProbeSendsWAVAndMeasuresLatency() async throws {
        let cfg = SpeechServerConfig(enabled: true, address: "http://127.0.0.1:8000/v1", model: "whisper-1")
        let ok = HTTPURLResponse(url: URL(string: "http://127.0.0.1:8000/v1/audio/transcriptions")!, statusCode: 200, httpVersion: nil, headerFields: nil)!
        let ms = try await SpeechServer.test(config: cfg) { req in
            #expect((req.httpBody?.count ?? 0) > 16_000)
            return (Data(#"{"text":""}"#.utf8), ok)
        }
        #expect(ms >= 1)
    }

    /// Inject recognition at the network and local model boundaries. No microphone, model or server.
    private final class Events: @unchecked Sendable {
        private let lock = NSLock()
        private var entries: [String] = []
        var log: [String] { lock.withLock { entries } }
        func add(_ entry: String) { lock.withLock { entries.append(entry) } }
        private var windows: [Task<Int?, Never>] = []
        var targets: [Task<Int?, Never>] { lock.withLock { windows } }
        func keep(_ target: Task<Int?, Never>?) { if let target { lock.withLock { windows.append(target) } } }
        weak var ears: Ears?
    }

    @Test func listeningForTheWakePhraseIsAlwaysLocal() {
        let ears = Ears(sieve: WakeSieve())
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(!ears.beginBatch())
    }

    @Test func failedSpeechAndFollowingPhraseStayInOrder() async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in
            events.add("remote")
            // A second utterance has begun when the first request fails.
            if let e = events.ears { e.capture([Float](repeating: 0.3, count: 4000), age: e.age) }
            throw Down("offline")
        }, local: { samples in samples.first == Float(0.2) ? "first" : "second" })
        events.ears = ears
        ears.heard = { text, _ in events.add(text) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        #expect(ears.transcribing)
        await ears.flush()
        #expect(events.log == ["remote", "first", "first second"])
        #expect(!ears.transcribing)
    }

    @Test(arguments: [false, true])
    func aConsumedFragmentSurvivesFallbackButNotLostSpeech(localFails: Bool) async throws {
        let events = Events()
        let ears = Ears(recognize: { samples, _, _ in
            if samples.first == Float(0.2) { return "Can you delete" }
            if samples.first == Float(0.4) { return "Copy" }
            events.add("remote failed")
            throw Down("offline")
        }, local: { samples in
            if samples.first == Float(0.4) { return "Copy" }
            events.add("local retry")
            if localFails { throw Down("unavailable") }
            return "the draft"
        })
        ears.serverHeard = { phrase, _ in events.add(phrase.text) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())

        // The controller has already settled and held the unfinished request.
        var beginning = Words.Beginning()
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        let first = try #require(ears.latest)
        let start = try #require(ears.consume(first))
        #expect(start.text == "Can you delete")
        #expect(beginning.take(start.text, listening: true, phrase: start) == nil)
        #expect(beginning.waiting())
        #expect(ears.latest == nil && ears.age == first.age)

        ears.capture([Float](repeating: 0.3, count: 4000), age: ears.age)
        await ears.flush()
        if localFails {
            #expect(ears.latest == nil && ears.age != first.age)
            #expect(events.log == ["Can you delete", "remote failed", "local retry"])
        } else {
            let retry = try #require(ears.latest)
            #expect(retry.age == first.age)
            beginning.discardBefore(retry.age) // Successful local retry, even if the notice came first.
            let tail = try #require(ears.consume(retry))
            #expect(tail.text == "the draft")
            #expect(beginning.take(tail.text, listening: true, phrase: tail) == "Can you delete the draft")
            #expect(events.log == ["Can you delete", "remote failed", "local retry", "the draft"])
        }

        // A fresh command must identify the gap even before a notice reaches the UI.
        ears.capture([Float](repeating: 0.4, count: 4000), age: ears.age)
        await ears.flush()
        let fresh = try #require(ears.latest)
        #expect((fresh.age != first.age) == localFails)
        #expect(!ears.accept(first))
        let command = try #require(ears.consume(fresh))
        #expect(command.text == "Copy")
        #expect(beginning.take(command.text, listening: true, phrase: command) == "Copy")
        #expect(!beginning.waiting())
    }

    @Test func anOverflowDropsTheOldBeginningButALateNoticeKeepsTheNewOne() async throws {
        let events = Events()
        let ears = Ears(recognize: { samples, _, _ in
            if samples.first == Float(0.2) { return "Can you delete" }
            if samples.first == Float(0.4) { return "Click" }
            if samples.first == Float(0.5) { return "Copy" }
            guard let e = events.ears else { throw Down("no ears") }
            // Fill the queue while this recognition is still in flight.
            let age = e.age
            for _ in 0..<5 {
                e.capture([Float](repeating: 0.3, count: 4000), age: age)
                e.capture([Float](repeating: 0, count: 8000), age: age)
            }
            return "the draft"
        }, local: { _ in Issue.record("Retried dropped audio"); return "" })
        events.ears = ears
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        var beginning = Words.Beginning()
        func send(_ level: Float) async {
            ears.capture([Float](repeating: level, count: 4000), age: ears.age)
            await ears.flush()
        }
        await send(0.2)
        let first = try #require(ears.latest)
        let start = try #require(ears.consume(first))
        #expect(beginning.take(start.text, listening: true, phrase: start) == nil)
        await send(0.3)
        let notice = ears.age
        #expect(notice != first.age && ears.latest == nil)
        await send(0.4)
        let click = try #require(ears.latest)
        let held = try #require(ears.consume(click))
        #expect(beginning.take(held.text, listening: true, phrase: held) == nil)
        beginning.discardBefore(notice)
        #expect(beginning.waiting())
        await send(0.5)
        let last = try #require(ears.latest)
        #expect(!ears.accept(first) && !ears.accept(click))
        let tail = try #require(ears.consume(last))
        #expect(beginning.take(tail.text, listening: true, phrase: tail) == "Click Copy")
    }

    @Test(arguments: ["stop", "cut", "mute", "newAddress", "disable"])
    func staleFailureCannotReplayAudio(_ action: String) async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in
            guard let e = events.ears else { throw Down("no ears") }
            events.add("remote")
            switch action {
            case "stop": await e.stop()
            case "cut": e.cut(question: true)
            case "mute": e.muted = true
            case "newAddress": e.configureSpeechServer(SpeechServerConfig(enabled: true, address: "https://other.example"), key: "")
            default: e.configureSpeechServer(SpeechServerConfig(), key: "")
            }
            throw Down("late failure")
        }, local: { _ in events.add("local"); return "next" })
        events.ears = ears
        ears.heard = { text, _ in events.add(text) }
        ears.onServerNotice = { _, _ in events.add("notice") }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let old = ears.age, samples = [Float](repeating: 0.2, count: 4000)
        ears.capture(samples, age: old)
        await ears.flush()
        #expect(ears.age != old)
        ears.capture(samples, age: old)
        await ears.flush()
        #expect(events.log == ["remote"])
        if action == "disable" || action == "newAddress" {
            ears.capture(samples, age: ears.age)
            await ears.flush()
            #expect(events.log == ["remote", "local", "next"])
        }
    }

    @Test(arguments: [false, true])
    func wakingForAnOpenQuestionKeepsItsAnswerLocal(dismissed: Bool) async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in events.add("remote"); return "no" },
                        local: { _ in events.add("local"); return "yes" })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        ears.cut(question: true)
        let previous = ears.age
        // Keep the physical microphone closed. Exercise the actual open path
        // and deliver synthetic speech before releasing the old wake listener.
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let before = Task { for await _ in wait {} }
        let start = ears.open(after: before, answering: true)
        if dismissed { ears.answered() }
        #expect(ears.beginBatch())
        let sound = [Float](repeating: 0.2, count: 4000)
        ears.capture(sound, age: previous)
        ears.capture(sound, age: ears.age)
        await ears.flush()
        let answer = ears.latest.flatMap { ears.consumeApproval($0) }
        #expect(events.log == (dismissed ? ["remote"] : ["local"]))
        #expect(answer?.text == (dismissed ? nil : "yes"))
        let closing = ears.close()
        gate.finish()
        _ = await start.value
        await closing.value
    }

    @Test(arguments: ["answer", "reconfigure", "localFailure"])
    func confirmationCannotComeFromTheServer(_ action: String) async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in events.add("remote"); return "yes" }, local: { _ in
            events.add("local")
            if action == "localFailure" { throw Down("unavailable") }
            return "no"
        })
        ears.heard = { text, _ in events.add(text) }
        ears.onServerNotice = { _, _ in events.add("notice") }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let sound = [Float](repeating: 0.2, count: 4000)
        let before = ears.age
        ears.cut(question: true)
        ears.cut() // Discard the sound of the question itself.
        ears.capture(sound, age: before)
        ears.capture(sound, age: ears.age)
        await ears.flush()
        if action == "localFailure" {
            #expect(events.log == ["local", "notice"])
            ears.capture(sound, age: ears.age)
            await ears.flush()
            #expect(events.log == ["local", "notice", "local", "notice"])
            return
        }
        #expect(events.log == ["local", "no"])
        if action == "reconfigure" { ears.configureSpeechServer(SpeechServerConfig(), key: "") }
        let during = ears.age
        ears.capture(sound, age: during) // A button beats an unfinished utterance.
        ears.answered()
        ears.capture(sound, age: during)
        await ears.flush()
        #expect(events.log == ["local", "no"])
        ears.capture(sound, age: ears.age)
        await ears.flush()
        if action == "reconfigure" { #expect(events.log == ["local", "no", "local", "no"]) }
        else { #expect(events.log == ["local", "no", "remote", "yes"]) }
    }

    @Test func punctuationAloneIsNotADictation() async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in " . … " }, local: { _ in "." })
        ears.serverHeard = { phrase, _ in events.add(phrase.latest) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.trackDictation { 17 }
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log.isEmpty)
    }

    @Test func aTapAtAnApprovalStillEndsTheCall() async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in events.add("remote"); return "yes" },
                        local: { _ in events.add("local"); return "yes" })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.finishCapture()
        ears.cut(question: true)
        let speaking = ears.pressForAnswer(when: false)
        #expect(speaking.release(after: 0.18) == .hangUp)
        #expect(speaking.release(after: 0.8) == .ignore)
        ears.muted = true
        let muted = ears.pressForAnswer(when: true)
        #expect(muted.release(after: 0.4) == .hangUp)
        #expect(muted.release(after: 1) == .ignore)
        ears.muted = false
        let ready = ears.pressForAnswer(when: true)
        #expect(ready.release(after: 0.401) == .submit)
        #expect(ready.release(after: 0.4) == .hangUp)
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.close().value
        await ears.flush()
        #expect(events.log.isEmpty)
    }

    @Test(arguments: [false, true])
    func anUndecodableAnswerTailWithdrawsYesButKeepsFreshSpeech(queued: Bool) async throws {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in Issue.record("Uploaded an approval"); return "" },
                        local: { samples in
            guard samples.first == Float(0.3) else { return "yes" }
            // A fresh answer can already be queued when the empty result arrives.
            if queued, let e = events.ears {
                e.capture([Float](repeating: 0.4, count: 4000), age: e.age)
                e.capture([Float](repeating: 0, count: 8000), age: e.age)
            }
            return queued ? "." : ""
        })
        events.ears = ears
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.cut(question: true)
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        let old = try #require(ears.latest)
        #expect(old.text == "yes" && !ears.transcribing)
        // Simulate capture racing a timer which already checked transcribing.
        ears.capture([Float](repeating: 0.3, count: 4000), age: ears.age)
        #expect(ears.transcribing && ears.latest === old)
        #expect(ears.consumeApproval(old) == nil)
        await ears.flush()
        #expect(ears.consumeApproval(old) == nil)
        if !queued {
            #expect(ears.latest == nil)
            ears.capture([Float](repeating: 0.4, count: 4000), age: ears.age)
            await ears.flush()
        }
        let fresh = try #require(ears.latest)
        #expect(fresh !== old && fresh.text == "yes")
        #expect(ears.consumeApproval(fresh)?.text == "yes")
    }

    @Test(arguments: ["yes", "no"])
    func aShortVoicedTailAtKeyUpCannotAuthorizeAnAction(_ answer: String) async throws {
        let ears = Ears(recognize: { _, _, _ in Issue.record("Uploaded an approval"); return "" },
                        local: { _ in answer })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.finishCapture()
        ears.cut(question: true)
        #expect(ears.holdForAnswer())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        let first = try #require(ears.latest)
        ears.capture([Float](repeating: 0.3, count: 400), age: ears.age)
        ears.finishCapture()
        await ears.flush()
        #expect(!ears.transcribing)
        if answer == "yes" {
            #expect(ears.consumeApproval(first) == nil)
            #expect(ears.latest == nil)
        } else {
            #expect(ears.consume(first, finishing: true)?.text == "no")
        }
    }

    @Test func aFreshHoldAnswersLocallyAndNeverResumesUploads() async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in events.add("remote"); return "yes" },
                        local: { _ in events.add("local"); return "no" })
        ears.serverHeard = { phrase, _ in events.add(phrase.latest) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let sound = [Float](repeating: 0.2, count: 4000)
        ears.finishCapture()
        #expect(!ears.holdForAnswer())
        ears.cut(question: true)
        ears.capture(sound, age: ears.age)
        await ears.flush()
        #expect(events.log.isEmpty)
        #expect(ears.holdForAnswer())
        ears.capture(sound, age: ears.age)
        ears.finishCapture()
        await ears.flush()
        #expect(events.log == ["local", "no"])
        #expect(ears.holdForAnswer())
        ears.capture(sound, age: ears.age)
        ears.answered()   // a click wins while the answer key is down
        ears.capture(sound, age: ears.age)
        #expect(!ears.holdForAnswer())
        await ears.flush()
        #expect(events.log == ["local", "no"])
    }

    @Test func approvalDuringTheFirstPressDoesNotTakeItsTailAsAnAnswer() async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in events.add("remote"); return "yes" },
                        local: { _ in events.add("local"); return "no" })
        ears.serverHeard = { phrase, _ in events.add(phrase.latest) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let sound = [Float](repeating: 0.2, count: 4000)
        ears.cut(question: true)
        ears.capture(sound, age: ears.age)
        ears.finishCapture()
        ears.cut(question: true)
        await ears.flush()
        #expect(events.log.isEmpty)
        #expect(ears.holdForAnswer())
        ears.capture(sound, age: ears.age)
        ears.finishCapture()
        await ears.flush()
        #expect(events.log == ["local", "no"])
    }

    @Test func releaseDrainsOnlyWhatWasSpokenBeforeIt() async {
        let events = Events()
        let ears = Ears(recognize: { samples, _, _ in
            events.add("sent \(samples.count)")
            if let e = events.ears { e.capture([Float](repeating: 0.9, count: 4000), age: e.age) }
            return "last words"
        }, local: { _ in "unexpected" })
        events.ears = ears
        ears.serverHeard = { phrase, _ in events.add(phrase.latest) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let sound = [Float](repeating: 0.2, count: 4000)
        ears.capture(sound, age: ears.age)
        ears.finishCapture()
        ears.capture(sound, age: ears.age)
        await ears.flush()
        #expect(!ears.transcribing)
        await ears.flush()
        #expect(events.log == ["sent 4000", "last words"])
        // A pending microphone start or hardware change cannot reopen the gate.
        #expect(ears.beginBatch())
        ears.capture(sound, age: ears.age)
        await ears.flush()
        #expect(events.log == ["sent 4000", "last words"])
    }

    @Test func quickCutPreservesBufferedAndAlreadyRecognizedSpeech() async throws {
        let events = Events()
        let ears = Ears(recognize: { samples, _, _ in
            samples.first == Float(0.2) ? "open Music" : "scroll down"
        }, local: { _ in "unexpected" })
        ears.heard = { text, _ in events.add(text) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let age = ears.age
        ears.capture([Float](repeating: 0.2, count: 4000), age: age)
        await ears.flush()
        let position = ears.place
        let opening = try #require(ears.latest)
        ears.capture([Float](repeating: 0.3, count: 4000), age: age)
        let tail = ears.cut(position, tell: false)
        #expect(tail.isEmpty && ears.transcribing && ears.age == age)
        #expect(ears.closeWakeIfIdle() == nil)
        await ears.flush()
        #expect(events.log == ["open Music", "scroll down"])
        let followUp = try #require(ears.latest)
        #expect(ears.closeWakeIfIdle() == nil)
        #expect(!ears.accept(opening))
        #expect(ears.latest === followUp)
        let rest = ears.cut(position, tell: false)
        #expect(rest == "scroll down")
        let remaining = try #require(ears.latest)
        #expect(!ears.accept(followUp))
        #expect(ears.accept(remaining))
        #expect(ears.latest == nil && ears.age == age)
        ears.cut()
        #expect(ears.age != age)
        #expect(ears.cut(ears.place, tell: false).isEmpty)
    }

    @Test func serverDictationRecognizesAddressedDone() {
        for s in ["turp pilot done", "type turp pilot done", "turp pilot done with the report"] {
            let phrase = Ears.ServerPhrase(text: s, latest: s, window: nil)
            let expected = s == "turp pilot done"
            #expect(Words.endsDictation(Tongue.en.command(Words.mend(s))) == expected)
            #expect(phrase.endsDictation(.en) == expected)
        }
    }

    @Test func serverDictationRecognizesAddressedStop() {
        for s in ["turp pilot stop", "type turp pilot stop", "turp pilot stop the timer"] {
            let phrase = Ears.ServerPhrase(text: s, latest: s, window: nil)
            let expected = s == "turp pilot stop"
            #expect(Tongue.en.isStop(Words.mend(s)) == expected)
            #expect(phrase.stops(.en, dictating: true) == expected)
        }
    }

    @Test(arguments: [Tongue.es, Tongue.pt])
    func aFinalStopIsNeverWrittenIntoADraft(_ language: Tongue) {
        let stop = Ears.ServerPhrase(text: "Para", latest: "Para", window: nil)
        #expect(stop.stops(language, dictating: true))
        #expect(!stop.stops(language, dictating: false))
        let phrase = Ears.ServerPhrase(text: "Para mañana", latest: "Para mañana", window: nil)
        #expect(!phrase.stops(language, dictating: true))
    }

    @Test func anOpenCallAndAReleasedKeyAskDifferently() {
        let ears = Ears()
        ears.cut(question: true)
        #expect(!ears.needsAnswerHold)
        ears.finishCapture()
        #expect(ears.needsAnswerHold)
        #expect(ears.pressForAnswer(when: true) == .listening)
    }

    @Test(arguments: ["stop", "done"])
    func voiceControlsAreSeparateAndBoundToTheCaptureWindow(_ control: String) async {
        let events = Events()
        let ears = Ears(recognize: { samples, _, _ in
            samples.first == Float(0.2) ? "the draft" : control
        }, local: { _ in "unexpected" })
        ears.serverHeard = { phrase, _ in
            if phrase.stops(.en, dictating: true) { events.add("cancel") }
            else if Words.endsDictation(phrase.latest) { events.add("end") }
            else { events.add(phrase.latest) }
            events.keep(phrase.window)
        }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.trackDictation { 17 }
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        ears.trackDictation { 29 }
        await ears.flush()
        ears.capture([Float](repeating: 0.3, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log == ["the draft", control == "stop" ? "cancel" : "end"])
        let targets = events.targets
        var windows: [Int?] = []
        for task in targets { windows.append(await task.value) }
        #expect(windows == [17, 29])
    }

    @Test func previousYesIsDiscardedEvenWhenServerIgnoresCancellation() async {
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in
            events.add("remote")
            events.ears?.cut(question: true)
            return "yes"
        }, local: { _ in events.add("local"); return "yes" })
        events.ears = ears
        ears.heard = { text, _ in events.add(text) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log == ["remote"])
    }

    @Test func backwardCompatibleConfigAndTTSSynthesisAndVoices() async throws {
        let legacy = try JSONDecoder().decode(SpeechServerConfig.self, from: Data(#"{"enabled":true,"address":"http://127.0.0.1:8000/v1","model":"whisper-1"}"#.utf8))
        #expect(legacy.enabled == true)
        #expect(legacy.ttsEnabled == false)
        #expect(legacy.ttsAddress == "")
        #expect(legacy.ttsVoice == "")
        #expect(legacy.effectiveTTSAddress.isEmpty)
        #expect(legacy.transcription == legacy)

        let voiceJSON = #"{"voices":[{"id":"voice-a","name":"Voice A"},"voice-b"]}"#
        let voices = try await SpeechServer.discoverVoices(address: "http://127.0.0.1:8000/v1") { req in
            #expect(req.url?.path.hasSuffix("/v1/audio/voices") == true)
            #expect(req.timeoutInterval == 5)
            let ok = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
            return (Data(voiceJSON.utf8), ok)
        }
        #expect(voices == ["voice-a", "voice-b"])

        let cfg = SpeechServerConfig(
            enabled: true,
            address: "http://127.0.0.1:8000/v1",
            ttsEnabled: true,
            ttsAddress: "https://tts.example.com/v1",
            ttsModel: "tts-1",
            ttsVoice: "speaker-1"
        )
        let fakeWav = SpeechServer.encodeWAV(samples: [0.1, -0.1, 0.2, -0.2])
        let audio = try await SpeechServer.synthesize(text: "Hallo Welt", config: cfg, apiKey: "secret", language: .de, speed: 1.25) { req in
            #expect(req.url?.absoluteString == "https://tts.example.com/v1/audio/speech")
            #expect(req.timeoutInterval == 15)
            #expect(req.value(forHTTPHeaderField: "Authorization") == "Bearer secret")
            let body = try #require(JSONSerialization.jsonObject(with: req.httpBody ?? Data()) as? [String: Any])
            #expect(body["input"] as? String == "Hallo Welt")
            #expect(body["voice"] as? String == "speaker-1")
            #expect(body["model"] as? String == "tts-1")
            #expect(body["language"] as? String == "de")
            #expect(body["response_format"] as? String == "wav")
            #expect(body["speed"] as? Double == 1.25)
            let ok = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
            return (fakeWav, ok)
        }
        #expect(audio == fakeWav)

        let insecureCfg = SpeechServerConfig(enabled: true, ttsEnabled: true, ttsAddress: "http://192.168.1.25:8000/v1", ttsVoice: "speaker-1")
        let reject: SpeechServer.Sender = { _ in
            Issue.record("HTTP+key should be rejected before request")
            throw Down("unexpected")
        }
        do {
            _ = try await SpeechServer.synthesize(text: "Hi", config: insecureCfg, apiKey: "secret", send: reject)
            Issue.record("Expected cleartext key rejection")
        } catch {
            #expect(error is Down)
        }
    }

    @Test func discoversVoiceIdentifiersBeforeDisplayNames() async throws {
        let rows = #"""
        [
            {"id":" first ","voice_id":"not-first","name":"First Voice"},
            {"voice_id":"second","name":"Second Voice"},
            {"id":" \t ","voice_id":" third ","name":"Third Voice"},
            {"id":null,"voice_id":" ","name":" Fourth "},
            {"voice":"fifth"}, " sixth ", "  ", {"id":" ","voice_id":"\n","name":" "},
            {"id":"second","name":"Duplicate"}, {"voice_id":"bad\u0000id"}, 42,
            {"voice_id":"bad\u0000id","name":"Seventh"},
            {"id":"broken\u0007","voice_id":"eighth","name":"Eight"},
            {"id":"\#(String(repeating: "x", count: 201))","name":" Ninth "},
            {"id":"bad\u0001","voice_id":"eighth","name":"Ignore duplicate fallback"}
        ]
        """#
        for json in [rows, "{\"voices\":\(rows)}", "{\"data\":\(rows)}"] {
            let voices = try await SpeechServer.discoverVoices(address: "https://speaker.example/v1") { req in
                #expect(req.httpMethod == "GET")
                #expect(req.url?.path == "/v1/audio/voices")
                let ok = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
                return (Data(json.utf8), ok)
            }
            #expect(voices == ["first", "second", "third", "Fourth", "fifth", "sixth", "Seventh", "eighth", "Ninth"])
        }
    }

    @Test func blankModelUsesTTS1OnlyOnOpenAISpeechEndpoint() async throws {
        let cases: [(String, String, String?, Bool)] = [
            ("https://api.openai.com/v1", "", "tts-1", true),
            ("https://API.OPENAI.COM:443/v1/", " \t ", "tts-1", true),
            ("https://api.openai.com/v1", " tts-1-hd ", "tts-1-hd", true),
            ("http://127.0.0.1:8000/v1", "", nil, false),
            ("https://api.openai.com.example/v1", " ", nil, false),
            ("https://api.openai.com:8443/v1", "", nil, false),
            ("https://api.openai.com/custom/v1", "", nil, false),
            ("https://speaker.example/v1", " custom ", "custom", false)
        ]
        let wav = SpeechServer.encodeWAV(samples: [0.1, -0.1])
        for (address, model, expected, openAI) in cases {
            let cfg = SpeechServerConfig(ttsEnabled: true, ttsAddress: address, ttsModel: model)
            let audio = try await SpeechServer.synthesize(text: "Hallo", config: cfg, language: .de) { req in
                #expect(req.httpMethod == "POST")
                let body = try #require(JSONSerialization.jsonObject(with: req.httpBody ?? Data()) as? [String: Any])
                if let expected { #expect(body["model"] as? String == expected) }
                else { #expect(body["model"] == nil) }
                if openAI { #expect(body["language"] == nil) }
                else { #expect(body["language"] as? String == "de") }
                #expect(body["voice"] as? String == "alloy")
                #expect(body["input"] as? String == "Hallo")
                let ok = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
                return (wav, ok)
            }
            #expect(audio == wav)
        }
    }

    @Test func changingVoiceDoesNotDropBufferedSpeech() async throws {
        var cfg = SpeechServerConfig(enabled: true, model: "whisper", ttsEnabled: true, ttsAddress: "https://speaker.example/v1",
                                     ttsModel: "tts-1", ttsVoice: "speaker-1")
        let saved = try JSONEncoder().encode(cfg)
        #expect(try JSONDecoder().decode(SpeechServerConfig.self, from: saved) == cfg)
        let events = Events()
        let ears = Ears(recognize: { _, _, _ in events.add("remote"); return "first" },
                        local: { _ in events.add("local"); return "fallback" })
        ears.heard = { text, _ in events.add(text) }
        ears.configureSpeechServer(cfg, key: "input")
        try #require(ears.beginBatch())
        let old = ears.age, input = cfg.transcription
        ears.capture([Float](repeating: 0.2, count: 4000), age: old)
        cfg.ttsVoice = "speaker-2"
        #expect(!ears.configureSpeechServer(cfg, key: "input"))
        cfg.ttsAddress = "https://other.example/v1"
        #expect(!cfg.ttsEnabled && cfg.ttsVoice.isEmpty && cfg.ttsModel.isEmpty)
        #expect(cfg.transcription == input)
        #expect(!ears.configureSpeechServer(cfg, key: "input"))
        #expect(ears.age == old)
        await ears.flush()
        #expect(events.log == ["remote", "first"])
        #expect(ears.configureSpeechServer(cfg, key: "changed input key"))
        #expect(ears.age != old)
    }

    @Test func voiceNeedsIndependentConsentAndASecureDestination() async throws {
        let reject: SpeechServer.Sender = { _ in
            Issue.record("Sent text without a valid voice destination and opt-in")
            throw Down("unexpected request")
        }
        let voice = "https://speaker.example/v1"
        for cfg in [SpeechServerConfig(enabled: true, ttsAddress: voice),
                    SpeechServerConfig(enabled: true, ttsEnabled: true, ttsAddress: "  "),
                    SpeechServerConfig(ttsEnabled: true, ttsAddress: "http://192.168.1.25:8000/v1"),
                    SpeechServerConfig(ttsEnabled: true, ttsAddress: "https://user@speaker.example/v1")] {
            do {
                _ = try await SpeechServer.synthesize(text: "reply", config: cfg, send: reject)
                Issue.record("Missing or insecure voice setting accepted")
            } catch { #expect(error is Down) }
        }
        let cfg = SpeechServerConfig(ttsEnabled: true, ttsAddress: voice)
        let wav = SpeechServer.encodeWAV(samples: [0.1, -0.1])
        let data = try await SpeechServer.synthesize(text: "reply", config: cfg) { req in
            #expect(req.url?.absoluteString == voice + "/audio/speech")
            #expect(req.value(forHTTPHeaderField: "Authorization") == nil)
            return (wav, HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
        }
        #expect(data == wav)
    }

    @Test(arguments: ["html", "oversize", "error", "cancelled"])
    func invalidVoiceResponsesCannotPlayOrEchoSecrets(_ kind: String) async {
        let cfg = SpeechServerConfig(ttsEnabled: true, ttsAddress: "https://speaker.example/v1")
        do {
            _ = try await SpeechServer.synthesize(text: "private-reply", config: cfg) { req in
                if kind == "cancelled" { throw URLError(.cancelled) }
                let response = HTTPURLResponse(url: req.url!, statusCode: kind == "error" ? 401 : 200, httpVersion: nil, headerFields: nil)!
                if kind == "html" { return (Data(String(repeating: "<html>", count: 20).utf8), response) }
                if kind == "error" { return (Data(#"{"error":{"message":"private-reply"}}"#.utf8), response) }
                var audio = SpeechServer.encodeWAV(samples: [0.1, 0.2])
                audio.append(Data(count: 12 * 1024 * 1024))
                return (audio, response)
            }
            Issue.record("An invalid reply reached playback")
        } catch {
            #expect(SpeechServer.isCancellation(error) == (kind == "cancelled"))
            #expect(!String(describing: error).contains("private-reply"))
        }
    }

    @Test func cancelledVoiceIgnoresLateSuccessfulResponse() async {
        let cfg = SpeechServerConfig(ttsEnabled: true, ttsAddress: "http://127.0.0.1:8000/v1")
        let request = Task {
            try await SpeechServer.synthesize(text: "reply", config: cfg) { req in
                withUnsafeCurrentTask { $0?.cancel() }
                let response = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
                return (SpeechServer.encodeWAV(samples: [0.1, 0.2]), response)
            }
        }
        do {
            _ = try await request.value
            Issue.record("Played a response after cancellation")
        } catch { #expect(SpeechServer.isCancellation(error)) }
    }

    @Test(arguments: ["connectionLost", "cannotConnect", "serviceUnavailable", "headerOnlyWAV", "truncatedRIFF", "partialAudio", "partialDataChunk"])
    func kokoroLocalTTSAndMidReplyDropFailCleanlyForMacFallback(_ failure: String) async throws {
        let base = "http://127.0.0.1:8880/v1"
        let voices = try await SpeechServer.discoverVoices(address: base) { req in
            #expect(req.httpMethod == "GET")
            #expect(req.url?.absoluteString == "\(base)/audio/voices")
            #expect(req.value(forHTTPHeaderField: "Authorization") == nil)
            let ok = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
            return (Data(#"{"voices":["af_heart","bf_lily"]}"#.utf8), ok)
        }
        #expect(voices == ["af_heart", "bf_lily"])

        let cfg = SpeechServerConfig(ttsEnabled: true, ttsAddress: base, ttsModel: "kokoro", ttsVoice: "bf_lily")
        let validWAV = SpeechServer.encodeWAV(samples: Array(repeating: 0.1, count: 24_000), sampleRate: 24_000)
        let calls = Locked(wrappedValue: 0)
        let send: SpeechServer.Sender = { req in
            calls.wrappedValue += 1
            let n = calls.wrappedValue
            #expect(req.httpMethod == "POST")
            #expect(req.url?.absoluteString == "\(base)/audio/speech")
            #expect(req.value(forHTTPHeaderField: "Authorization") == nil)
            let body = try #require(JSONSerialization.jsonObject(with: req.httpBody ?? Data()) as? [String: Any])
            #expect(body["model"] as? String == "kokoro")
            #expect(body["voice"] as? String == "bf_lily")
            #expect(body["response_format"] as? String == "wav")
            #expect(body["speed"] as? Double == 1.25)
            if n == 1 {
                let ok = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
                return (validWAV, ok)
            }
            switch failure {
            case "connectionLost":
                throw URLError(.networkConnectionLost)
            case "cannotConnect":
                throw URLError(.cannotConnectToHost)
            case "serviceUnavailable":
                let resp = HTTPURLResponse(url: req.url!, statusCode: 503, httpVersion: nil, headerFields: nil)!
                return (Data(#"{"error":"second-sentence-secret"}"#.utf8), resp)
            case "headerOnlyWAV":
                let resp = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
                return (SpeechServer.encodeWAV(samples: []), resp)
            case "partialAudio", "partialDataChunk":
                // A full header and half a second of playable audio, but a second was promised.
                var partial = Data(validWAV.prefix(44 + 24_000))
                if failure == "partialDataChunk" {
                    // Only the inner data size is known on this stream.
                    partial.replaceSubrange(4..<8, with: [255, 255, 255, 255])
                }
                return (partial, HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
            default:
                let resp = HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
                return (Data("RIFF\u{00}\u{00}\u{00}\u{00}WAVE".utf8), resp)
            }
        }

        // First sentence succeeds on Kokoro.
        let first = try await SpeechServer.synthesize(text: "First sentence.", config: cfg, language: .en, speed: 1.25, send: send)
        #expect(first == validWAV)

        // Second sentence drops offline mid-reply: must throw a non-cancellation error so Voice falls back to Mac.
        do {
            _ = try await SpeechServer.synthesize(text: "second-sentence-secret", config: cfg, language: .en, speed: 1.25, send: send)
            Issue.record("Expected mid-reply drop (\(failure)) to fail for Mac fallback")
        } catch {
            #expect(!SpeechServer.isCancellation(error))
            #expect(!String(describing: error).contains("second-sentence-secret"))
        }
        #expect(calls.wrappedValue == 2)
    }

    @Test(arguments: ["noFormat", "shortFormat", "missingFrame", "stereo", "stream", "badAlignment",
                      "zeroChannels", "zeroRate", "zeroAlignment", "shortExtension", "partialExtension"])
    func invalidSampleFramesCannotPlay(_ kind: String) async {
        var audio = SpeechServer.encodeWAV(samples: [0.2, -0.2, 0.1])
        switch kind {
        case "noFormat": audio.replaceSubrange(12..<16, with: "JUNK".utf8)
        case "shortFormat":
            audio.replaceSubrange(16..<20, with: [14, 0, 0, 0])
            audio.removeSubrange(34..<36)
            audio[4] = 40
        case "missingFrame":
            audio[40] = 5 // the sixth byte is padding
            audio[49] = 0
        case "stereo":
            audio[22] = 2
            audio[28] = 0; audio[29] = 250
            audio[32] = 4
        case "stream":
            audio.removeLast()
            for i in [4, 40] { audio.replaceSubrange(i..<(i + 4), with: [255, 255, 255, 255]) }
        case "badAlignment": audio[32] = 1
        case "zeroChannels": audio[22] = 0
        case "zeroRate": audio[24] = 0; audio[25] = 0
        case "zeroAlignment": audio[32] = 0
        case "shortExtension": audio[20] = 254; audio[21] = 255
        default:
            audio[20] = 254; audio[21] = 255
            audio[4] = 66; audio[16] = 40
            audio.insert(contentsOf: [22, 0, 16, 0, 4, 0, 0, 0, 1, 0, 0, 0, 0, 0, 16, 0,
                                      128, 0, 0, 170, 0, 56, 155, 113] as [UInt8], at: 36)
            audio[64] = 5
        }
        let wav = audio, config = SpeechServerConfig(ttsEnabled: true, ttsAddress: "http://127.0.0.1:8880/v1")
        do {
            _ = try await SpeechServer.synthesize(text: "Test", config: config) { req in
                (wav, HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
            }
            Issue.record("Invalid WAV reached playback for \(kind)")
        } catch {
            #expect(!SpeechServer.isCancellation(error))
            #expect(String(describing: error).contains("complete WAV audio"))
        }
    }

    @Test func aPartialHTTPReplyCannotMasqueradeAsACompleteStream() async {
        let config = SpeechServerConfig(ttsEnabled: true, ttsAddress: "http://127.0.0.1:8880/v1")
        var audio = SpeechServer.encodeWAV(samples: [0.2, -0.2, 0.1, -0.1])
        for i in [4, 40] { audio.replaceSubrange(i..<(i + 4), with: [255, 255, 255, 255]) }
        let wav = audio
        do {
            _ = try await SpeechServer.synthesize(text: "Test", config: config) { req in
                let headers = ["Content-Range": "bytes 0-51/96044"]
                return (wav, HTTPURLResponse(url: req.url!, statusCode: 206, httpVersion: nil, headerFields: headers)!)
            }
            Issue.record("An incomplete stream reached playback")
        } catch {
            #expect(String(describing: error).contains("complete WAV audio"))
        }
    }

    @Test func paddedEightBitSamplesCanPlay() async throws {
        var audio = SpeechServer.encodeWAV(samples: [0.2, -0.2])
        audio[28] = 128; audio[29] = 62 // 16,000 bytes a second
        audio[32] = 1; audio[34] = 8
        audio[40] = 3; audio[47] = 0
        let wav = audio, config = SpeechServerConfig(ttsEnabled: true, ttsAddress: "http://127.0.0.1:8880/v1")
        let result = try await SpeechServer.synthesize(text: "Test", config: config) { req in
            (wav, HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
        }
        #expect(result == wav)
    }

    @Test func streamedWAVWithPaddedMetadataCanPlay() async throws {
        let config = SpeechServerConfig(ttsEnabled: true, ttsAddress: "http://127.0.0.1:8880/v1")
        var audio = SpeechServer.encodeWAV(samples: [0.2, -0.2], sampleRate: 24_000)
        // Streaming writers may leave both sizes unknown. Skip the odd-sized
        // metadata chunk and its padding to find the audio.
        audio.replaceSubrange(4..<8, with: [255, 255, 255, 255])
        audio.replaceSubrange(40..<44, with: [255, 255, 255, 255])
        audio.insert(contentsOf: Array("JUNK".utf8) + [1, 0, 0, 0, 42, 0], at: 36)
        let wav = audio
        let result = try await SpeechServer.synthesize(text: "Test", config: config) { req in
            (wav, HTTPURLResponse(url: req.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
        }
        #expect(result == wav)
    }

    @Test func releaseKeepsASoftEndingAfterAShortPause() async {
        // Four 64 ms quiet blocks, then a soft consonant in part of
        // the last block. Its average level is below the speech threshold.
        let speech = [Float](repeating: 0.08, count: 3072)
        let quiet = [Float](repeating: 0, count: 1024)
        let end = [Float](repeating: 0, count: 768) + [Float](repeating: 0.02, count: 256)
        let ears = Ears(recognize: { samples, _, _ in
            #expect(samples.suffix(256).allSatisfy { $0 == 0.02 })
            #expect(samples.count == 8192)
            return "fixture"
        }, local: { _ in Issue.record("Unexpected local fallback"); return "" })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.capture(speech, age: ears.age)
        for _ in 0..<4 { ears.capture(quiet, age: ears.age) }
        ears.capture(end, age: ears.age)
        ears.finishCapture()
        await ears.flush()
        #expect(ears.latest?.text == "fixture")
    }

    @Test func mutingBeforeReleaseDiscardsTheEntireTail() async {
        let ears = Ears(recognize: { _, _, _ in Issue.record("Uploaded muted speech"); return "yes" },
                        local: { _ in Issue.record("Processed muted speech"); return "yes" })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.08, count: 3072), age: ears.age)
        ears.muted = true
        ears.finishCapture()
        await ears.flush()
        ears.muted = false
        await ears.flush()
        #expect(!ears.transcribing && ears.latest == nil)
    }

    @Test func quietReleaseNeverUploadsAnUnrecognizedTail() async {
        let buf = ServerSpeechBuffer(speechThreshold: 0.05, silenceSeconds: 0.5, preRollSeconds: 0.05, minSpeechSeconds: 0.1, maxUtteranceSeconds: 5.0)
        let quiet = [Float](repeating: 0.001, count: 1600) // 100ms
        #expect(buf.append(quiet) == nil)
        #expect(buf.append(quiet) == nil) // 200ms total >= minSpeechSeconds
        #expect(buf.flush() == nil)
        #expect(buf.append(quiet) == nil)
        #expect(buf.append(quiet) == nil)
        #expect(buf.flush() == nil)
        buf.reset()

        let loud = [Float](repeating: 0.2, count: 1600)
        #expect(buf.append(loud) == nil)
        for _ in 0..<4 { #expect(buf.append(quiet) == nil) }
        #expect(buf.append(quiet) == loud + [Float](repeating: 0.001, count: 8000))
        #expect(buf.flush() == nil)

        let ears = Ears(recognize: { _, _, _ in Issue.record("Uploaded silence"); return "yes" },
                        local: { _ in Issue.record("Treated silence as speech"); return "yes" })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.capture(quiet + quiet, age: ears.age)
        ears.finishCapture()
        await ears.flush()
        #expect(!ears.transcribing && ears.latest == nil)
    }

    @Test func cancellationLeavesNoCooldownOrStalledQueue() async {
        let events = Events()
        let ears = Ears(recognize: { samples, _, _ in
            if samples.first == Float(0.2) { throw CancellationError() }
            events.add("second")
            return "second"
        }, local: { _ in
            events.add("local-fallback")
            return "fallback"
        })
        ears.onServerNotice = { note, _ in events.add("notice:\(note)") }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log.isEmpty)
        #expect(!ears.transcribing && ears.latest == nil)
        ears.capture([Float](repeating: 0.3, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log == ["second"])
        #expect(!ears.transcribing && ears.latest?.text == "second")
    }

    @Test func multipartIncludesLanguageFieldOnlyWhenProvided() {
        let wav = SpeechServer.encodeWAV(samples: [0.1, -0.1])
        let withLang = String(decoding: SpeechServer.multipartBody(wav: wav, model: "whisper-1", language: .de, boundary: "B"), as: UTF8.self)
        #expect(withLang.contains("name=\"language\"\r\n\r\nde\r\n"))

        let withoutLang = String(decoding: SpeechServer.multipartBody(wav: wav, model: "whisper-1", boundary: "B"), as: UTF8.self)
        #expect(!withoutLang.contains("name=\"language\""))
    }

    @Test func transcribeSendsLanguageFieldInMultipartBody() async throws {
        let cfg = SpeechServerConfig(enabled: true, address: "http://127.0.0.1:8000/v1", model: "whisper-1")
        let ok = HTTPURLResponse(url: URL(string: "http://127.0.0.1:8000/v1/audio/transcriptions")!, statusCode: 200, httpVersion: nil, headerFields: nil)!
        let text = try await SpeechServer.transcribe(
            samples: [0.2, -0.2],
            config: cfg,
            language: .de
        ) { req in
            let body = String(decoding: req.httpBody ?? Data(), as: UTF8.self)
            #expect(body.contains("name=\"language\"\r\n\r\nde\r\n"))
            return (Data(#"{"text":"Wie spät ist es"}"#.utf8), ok)
        }
        #expect(text == "Wie spät ist es")
    }

    @Test func earsForwardsSelectedTongueToSpeechServer() async {
        let events = Events()
        let ears = Ears(recognizeWithLanguage: { _, _, _, tongue in
            events.add(tongue.rawValue)
            return "Wie spät ist es"
        })
        ears.tongue = .de
        ears.heard = { text, _ in events.add(text) }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log == ["de", "Wie spät ist es"])
    }

    @Test func speechServerUsesTheLanguageOfTheCapturedCallThroughRelease() async {
        let events = Events()
        let ears = Ears(recognizeWithLanguage: { _, _, _, language in
            events.add(language.rawValue)
            return "fixture"
        })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        ears.tongue = .de
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        ears.tongue = .fr
        await ears.flush()
        #expect(events.log == ["de"])
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log == ["de", "fr"])

        // An asynchronous batch setup can run after the next language was chosen.
        ears.tongue = .de
        ears.pretendCall()
        ears.tongue = .fr
        #expect(ears.beginBatch())
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        #expect(events.log == ["de", "fr", "de"])
        await ears.stop()
    }

    @Test(arguments: [160, 320, 341, 342, 371, 372, 512, 1024, 1600], [350, 400])
    func aPauseBeforeStopDoesNotDependOnTheTapPacket(_ packet: Int, _ pauseMS: Int) async {
        let events = Events()
        let ears = Ears(recognize: { samples, _, _ in
            // Distinct synthetic levels stand for two spoken segments.
            if samples.contains(0.2) { return samples.contains(0.3) ? "draft stop" : "draft" }
            return "stop"
        })
        ears.serverHeard = { phrase, _ in
            events.add(phrase.stops(.en, dictating: true) ? "cancel" : phrase.latest)
        }
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let pcm = [Float](repeating: 0.2, count: 3200) + [Float](repeating: 0, count: pauseMS * 16)
            + [Float](repeating: 0.3, count: 3200)
        for start in stride(from: 0, to: pcm.count, by: packet) {
            ears.capture(Array(pcm[start..<min(start + packet, pcm.count)]), age: ears.age)
        }
        await ears.flush()
        #expect(events.log == (pauseMS == 400 ? ["draft", "cancel"] : ["draft stop"]))
    }

    @Test func sparseImpulsesCannotInflateToTheMinimumVoicedDuration() async {
        let ears = Ears(recognize: { _, _, _ in Issue.record("Uploaded impulses"); return "" },
                        local: { _ in Issue.record("Recognized impulses"); return "" })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let pulse = [Float](repeating: 0.2, count: 160) + [Float](repeating: 0, count: 864)
        for _ in 0..<3 { ears.capture(pulse, age: ears.age) }
        ears.capture([Float](repeating: 0, count: 7000), age: ears.age)
        await ears.flush()
        #expect(!ears.transcribing && ears.latest == nil)
    }

    @Test func resampleForServerUsesAntiAliased16kMonoConversion() throws {
        let format48k = try #require(AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 48_000, channels: 2, interleaved: false))
        let count = 4800 // 100 ms
        func makeTone(hz: Float) throws -> AVAudioPCMBuffer {
            let buf = try #require(AVAudioPCMBuffer(pcmFormat: format48k, frameCapacity: AVAudioFrameCount(count)))
            buf.frameLength = AVAudioFrameCount(count)
            let data = try #require(buf.floatChannelData)
            for i in 0..<count {
                let sample = sin(2.0 * Float.pi * hz * Float(i) / 48_000.0) * 0.5
                data[0][i] = sample
                data[1][i] = 0.0
            }
            return buf
        }

        var conv1: AVAudioConverter?
        var single1: AVAudioConverter?
        let firstSpeech = try #require(Ears.resampleForServer(try makeTone(hz: 1_000), converter: &conv1, single: &single1))
        let secondSpeech = try #require(Ears.resampleForServer(try makeTone(hz: 1_000), converter: &conv1, single: &single1))

        var conv2: AVAudioConverter?
        var single2: AVAudioConverter?
        let firstHigh = try #require(Ears.resampleForServer(try makeTone(hz: 12_000), converter: &conv2, single: &single2))
        let secondHigh = try #require(Ears.resampleForServer(try makeTone(hz: 12_000), converter: &conv2, single: &single2))

        #expect((firstSpeech.count + secondSpeech.count) >= 2900 && (1580...1632).contains(secondSpeech.count))
        #expect((firstHigh.count + secondHigh.count) >= 2900 && (1580...1632).contains(secondHigh.count))
        let speechRMS = vDSP.rootMeanSquare(secondSpeech)
        let highRMS = vDSP.rootMeanSquare(secondHigh)
        #expect(speechRMS > 0.25)
        #expect(highRMS < speechRMS * 0.10)
    }

    @Test func sustainedSpeechDoesNotBecomeRoomNoise() throws {
        let buffer = ServerSpeechBuffer(tailPadSeconds: 0.25)
        let voice = [Float](repeating: 0.06, count: 320) // 20 ms at 16 kHz
        let quiet = [Float](repeating: 0.004, count: 320)
        #expect(buffer.append(quiet) == nil)
        for _ in 0..<250 { try #require(buffer.append(voice) == nil) } // five seconds, uninterrupted
        for _ in 0..<18 { #expect(buffer.append(quiet) == nil) }
        let utterance = try #require(buffer.append(quiet)) // 380 ms of silence
        #expect(utterance.count == quiet.count + 250 * voice.count + 4000)
        #expect(!buffer.hasSpeech)

        let softer = [Float](repeating: 0.02, count: 320)
        for _ in 0..<10 { #expect(buffer.append(softer) == nil) }
        #expect(buffer.flush()?.count == 10 * softer.count)
    }

    @Test func speechBufferAdaptsToNoiseFloorRejectsImpulsesAndTrimsTailPad() {
        // 1. Adaptive noise floor: quiet baseline followed by 0.05 RMS floor prevents 0.06 RMS from triggering.
        let adaptive = ServerSpeechBuffer(
            speechThreshold: 0.04,
            silenceSeconds: 0.2,
            preRollSeconds: 0.05,
            minSpeechSeconds: 0.05,
            maxUtteranceSeconds: 5.0,
            adaptiveNoiseFloor: true,
            noiseMultiplier: 2.2,
            tailPadSeconds: 0.1
        )
        let noise03 = [Float](repeating: 0.03, count: 1600) // < 0.04, establishes noise floor ~0.03 -> threshold ~0.066
        for _ in 0..<10 { #expect(adaptive.append(noise03) == nil) }
        let music05 = [Float](repeating: 0.05, count: 1600) // above 0.04 static, below ~0.066 adapted
        #expect(adaptive.append(music05) == nil)
        #expect(!adaptive.hasSpeech)

        // Real speech at 0.25 triggers and flushes once signal drops back to noise floor; tail is trimmed to 0.1s (1600 samples).
        let speech = [Float](repeating: 0.25, count: 1600)
        #expect(adaptive.append(speech) == nil)
        #expect(adaptive.hasSpeech)
        #expect(adaptive.append(music05) == nil) // 100 ms quiet
        let flushed = adaptive.append(music05)  // 200 ms quiet >= silenceSeconds -> flushes with 100 ms tail pad
        #expect(flushed != nil)
        #expect((flushed?.count ?? 0) == 800 + 1600 + 1600) // 0.05s preRoll + 0.1s speech + 0.1s tailPad

        // 2. Impulse gate: 20 ms loud impulse + 200 ms silence has < minSpeechSeconds (50 ms) voiced audio -> nil.
        let impulse = [Float](repeating: 0.25, count: 320) // 20 ms
        #expect(adaptive.append(impulse) == nil)
        #expect(adaptive.append(music05) == nil)
        #expect(adaptive.append(music05) == nil)
    }

    @Test func resetKeepsLearnedIdleNoiseFloor() {
        let buffer = ServerSpeechBuffer(
            speechThreshold: 0.04,
            silenceSeconds: 0.2,
            preRollSeconds: 0.05,
            minSpeechSeconds: 0.05,
            maxUtteranceSeconds: 5.0,
            adaptiveNoiseFloor: true,
            noiseMultiplier: 2.2
        )
        let room = [Float](repeating: 0.03, count: 1600)
        for _ in 0..<5 { #expect(buffer.append(room) == nil) }
        let belowAdapted = [Float](repeating: 0.05, count: 1600)
        #expect(buffer.append(belowAdapted) == nil)
        #expect(!buffer.hasSpeech)
        buffer.reset()
        #expect(buffer.append(belowAdapted) == nil)
        #expect(!buffer.hasSpeech)
        buffer.reset(keepingNoiseFloor: false)
        #expect(buffer.append(belowAdapted) == nil)
        #expect(buffer.hasSpeech)
    }
}

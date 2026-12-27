import CoreMedia
import Foundation
import Testing
@testable import TerpCore

@Test func onlyFinalUserSpeechCanBecomeACommand() {
    func parse(_ method: String, _ fields: [String: Any]) -> CodexCall.Event? {
        CodexCall.decode(["method": "thread/realtime/" + method, "params": fields], thread: "a")
    }
    let user = ["threadId":"a", "role":"user", "text":"open Calculator"]
    #expect(parse("transcript/done", user) == .words("open Calculator"))
    #expect(parse("transcript/delta", user) == nil)
    #expect(parse("transcript/done", ["threadId":"b","role":"user","text":"stop"]) == nil)
    #expect(parse("transcript/done", ["threadId":"a","role":"assistant","text":"stop"]) == nil)
    #expect(parse("itemAdded", user) == nil)
    #expect(parse("outputAudio/delta", ["threadId":"a","audio":["data":"AA==","sampleRate":24000,"numChannels":1]]) == .ended)
}

@Suite struct LiveVoiceTurns {
    private let now = Date(timeIntervalSinceReferenceDate: 100)

    @Test(arguments: [0, 1, 2])
    func cancellationRetiresEvenAnApparentlyIdleReply(_ buffers: Int) {
        var playback = LiveVoice.Playback()
        let unsolicited = playback.enqueue(1, at: now)
        let requested = playback.request(at: now)
        #expect(!unsolicited && requested)
        for _ in 0..<buffers {
            let accepted = playback.enqueue(120, at: now)
            #expect(accepted)
        }
        // No first packet yet, already played, or still queued. In all three
        // cases a late untagged packet could still belong to this reply.
        if buffers == 1 { playback.played(120) }
        #expect(playback.pending && playback.active(at: now))
        #expect(playback.queued == (buffers == 2 ? 240 : 0))
        // No packets yet is not proof that the reply has finished.
        #expect(playback.active(at: now.addingTimeInterval(15)) == (buffers != 1))
        playback.cancel()
        #expect(!playback.pending && !playback.active(at: now) && playback.queued == 0)
        let delayed = playback.enqueue(120, at: now.addingTimeInterval(0.1))
        let rearmed = playback.request(at: now.addingTimeInterval(0.2))
        #expect(!delayed && !rearmed)
        var next = LiveVoice.Playback()
        let fresh = next.request(at: now) && next.enqueue(80, at: now)
        #expect(fresh)
        if buffers == 2 {
            playback.played(120)
            playback.played(120)
        }
        let stale = playback.enqueue(120, at: now.addingTimeInterval(0.3))
        #expect(!stale && playback.queued == 0)
        playback.cancel()
        #expect(playback.queued == 0 && next.queued == 80)
    }

    @Test func onlyFreshAudioItemsCanFollowADrainedReply() {
        var voice = LiveVoice.Playback()
        let later = now.addingTimeInterval(4)
        let first = voice.request(at: now) && voice.enqueue(72, item: "A", at: now)
        voice.played(72, item: "A")
        let second = voice.request(at: later)
        let late = voice.enqueue(72, item: "A", at: later)
        let anonymous = voice.enqueue(72, at: later)
        let next = voice.enqueue(120, item: "B", at: later)
        let stray = voice.enqueue(72, item: "C", at: later)
        voice.played(72, item: "A")
        #expect(first && second && next && !late && !anonymous && !stray)
        #expect(voice.queued == 120)
        voice.played(120, item: "B")
        let last = later.addingTimeInterval(4)
        let third = voice.request(at: last)
        let stale = voice.enqueue(120, item: "A", at: last)
        let fresh = voice.enqueue(120, item: "D", at: last)
        #expect(third && !stale && fresh && voice.queued == 120)
    }

    @Test(arguments: ["untagged", "waiting", "playing"])
    func anotherReplyCannotAdoptOldAudio(_ mode: String) {
        var voice = LiveVoice.Playback()
        let first = voice.request(at: now)
        if mode == "untagged" {
            let ok = voice.enqueue(120, at: now)
            #expect(ok)
            voice.played(120)
        } else if mode == "playing" {
            let ok = voice.enqueue(120, item: "A", at: now)
            #expect(ok)
        }
        let later = now.addingTimeInterval(4)
        let second = voice.request(at: later)
        let stale = voice.enqueue(120, at: later)
        #expect(first && !second && !stale && voice.cancelled && voice.queued == 0)
    }

    @Test func audioIdentityIsOptionalButNeverGuessed() {
        func read(_ id: Any) -> CodexCall.Event? {
            let chunk: [String: Any] = ["data": "AAA=", "numChannels": 1, "sampleRate": 24000, "itemId": id]
            let params: [String: Any] = ["threadId": "t", "audio": chunk]
            return CodexCall.decode(["method": "thread/realtime/outputAudio/delta", "params": params], thread: "t")
        }
        #expect(read("turn-2") == .audio(Data([0, 0]), item: "turn-2"))
        #expect(read(NSNull()) == .audio(Data([0, 0])))
        #expect(read(4) == .ended)
        #expect(read(" ") == .ended)
    }

    @Test func lateAudioAndOversizedQueuesCannotStartPlayback() {
        var delayed = LiveVoice.Playback()
        let requested = delayed.request(at: now)
        let late = delayed.enqueue(120, at: now.addingTimeInterval(13))
        let reopened = delayed.request(at: now.addingTimeInterval(14))
        let stale = delayed.enqueue(120, at: now.addingTimeInterval(15))
        #expect(requested && !late && !reopened && !stale && delayed.queued == 0)
        var gap = LiveVoice.Playback()
        let started = gap.request(at: now) && gap.enqueue(240, at: now.addingTimeInterval(10))
        let continued = gap.enqueue(240, at: now.addingTimeInterval(11))
        #expect(started && continued)
        gap.played(240)
        let afterGap = gap.enqueue(240, at: now.addingTimeInterval(14))
        #expect(!afterGap && gap.queued == 240)
        var full = LiveVoice.Playback()
        let playing = full.request(at: now)
        let filled = (0..<30).allSatisfy { _ in full.enqueue(24_000, at: now) }
        let overflow = full.enqueue(1, at: now)
        #expect(playing && filled && !overflow && full.queued == 24_000 * 30)
    }

    @Test(arguments: [true, false])
    func stopCanInterruptSpeechAndScrolling(_ speaking: Bool) {
        #expect(LiveVoice.hearing("Stop!", tongue: .en, rolling: false, speaking: speaking) == .stop)
        for words in ["Stop scrolling.", "That's enough."] {
            #expect(LiveVoice.hearing(words, tongue: .en, rolling: true, speaking: speaking) == .stop)
            #expect(LiveVoice.hearing(words, tongue: .en, rolling: false, speaking: speaking) != .stop)
        }
        #expect(LiveVoice.hearing("para mañana", tongue: .es, rolling: true, speaking: speaking)
                == (speaking ? .ignore : .request))
        // These terminate output through their own handlers in the app.
        #expect(LiveVoice.hearing("Quiet mode.", tongue: .en, rolling: false, speaking: speaking) == .request)
        #expect(LiveVoice.hearing("Hang up.", tongue: .en, rolling: false, speaking: speaking) == .request)
        #expect(LiveVoice.hearing("Open Notes.", tongue: .en, rolling: false, speaking: speaking)
                == (speaking ? .ignore : .request))
    }

    @Test func liveVoiceIsOnlyForAnExplicitEligibleCall() {
        #expect(LiveVoice.useLive(enabled: true, shortcut: false, dictating: false, customSpeech: false))
        #expect(!LiveVoice.useLive(enabled: false, shortcut: false, dictating: false, customSpeech: false))
        #expect(!LiveVoice.useLive(enabled: true, shortcut: false, dictating: true, customSpeech: false))
        #expect(!LiveVoice.useLive(enabled: true, shortcut: false, dictating: false, customSpeech: true))
    }

    @Test func holdingTheShortcutWithLiveVoiceKeepsTheFinalWordsOnce() async throws {
        var key = TalkKeyState()
        let pressed = key.press(at: 1)
        try #require(pressed)
        try #require(!LiveVoice.useLive(enabled: true, shortcut: key.down, dictating: false, customSpeech: false))
        let ears = Ears()
        let duration = CMTime(value: 1, timescale: 1)
        let range = CMTimeRange(start: .zero, duration: duration)
        ears.pretendCall(at: duration)
        ears.got("Open", range, false)
        let partial = try #require(ears.latest)
        let released = key.release(at: 2)
        let held = try #require(released)
        try #require(held > 0.4)
        ears.finishCapture()
        let drained = await ears.flush()
        #expect(drained)
        // The last callback can reach the app after key-up and the audio flush.
        ears.got("Open Calculator.", range, true)
        let result = try #require(ears.consume(partial, finishing: true))
        #expect(result.isFinal && result.text == "Open Calculator.")
        #expect(ears.consume(partial, finishing: true) == nil)
        await ears.stop()
    }
}

@Test @MainActor func liveCallUsesAnIsolatedProgram() async throws {
    let script = #"""
    set -e
    read -r init
    echo '{"id":1,"result":{}}'
    read -r initialized
    read -r account
    echo '{"id":2,"result":{"account":{"type":"chatgpt"}}}'
    read -r servers
    echo '{"id":3,"result":{"data":[]}}'
    read -r start
    echo '{"id":4,"result":{"thread":{"id":"a"}}}'
    read -r live
    echo '{"method":"thread/realtime/started","params":{"threadId":"a","version":"v3"}}'
    echo '{"id":5,"result":{}}'
    read -r audio
    case "$audio" in *appendAudio*) ;; *) exit 1;; esac
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"hello"}}'
    read -r reply
    case "$reply" in *appendSpeech*) ;; *) exit 1;; esac
    echo '{"method":"thread/realtime/outputAudio/delta","params":{"threadId":"a","audio":{"data":"AAA=","numChannels":1,"sampleRate":24000}}}'
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"quiet mode"}}'
    read -r next
    case "$next" in *appendAudio*) ;; *) exit 1;; esac
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"stop scrolling"}}'
    """#
    func fixture(_ input: String) -> CodexCall {
        CodexCall { try Program(URL(fileURLWithPath: "/bin/sh"), ["-c", input]) }
    }
    let head = script.components(separatedBy: "read -r audio")[0]
    try await fixture(head).verify()
    await #expect(throws: Down.self) {
        try await fixture(head.replacingOccurrences(of: "chatgpt", with: "apiKey")).verify()
    }
    await #expect(throws: Down.self) {
        try await fixture(head.replacingOccurrences(of: "v3", with: "v2")).verify()
    }
    let call = fixture(script)
    var events = [CodexCall.Event]()
    let timer = Task { try await Task.sleep(for: .seconds(5)); call.close() }
    defer { timer.cancel(); call.close() }
    do {
        try await call.run { event in
            events.append(event)
            if event == .ready { call.feed(Data([0,0])) }
            if event == .words("hello") { call.say("hi") }
            if event == .words("quiet mode") {
                call.cancelSpeech()
                // The fixture rejects an appendSpeech arriving before this input.
                call.say("stale reply")
                call.feed(Data([0,0]))
            }
        }
    } catch is Down { /* The fixture closes its pipe after the response. */ }
    #expect(events == [.ready, .words("hello"), .audio(Data([0,0])), .words("quiet mode"), .words("stop scrolling")])
}

@Test func grokUsesOnlyItsOwnSpeechEndpoint() async throws {
    let config = SpeechServerConfig(ttsEnabled: true, ttsAddress: SpeechServer.grok)
    let bytes = Data("ID3".utf8) + Data(repeating: 0, count: 64)
    let output = try await SpeechServer.synthesize(text: "Test", config: config, apiKey: "test", send: { request in
        #expect(request.url?.absoluteString == "https://api.grok.com/v1/tts")
        let body = try JSONSerialization.jsonObject(with: request.httpBody!) as? [String: String]
        #expect(body == ["voice_id":"eve", "text":"Test"])
        return (bytes, HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
    })
    #expect(output == bytes)
    await #expect(throws: Down.self) {
        _ = try await SpeechServer.synthesize(text: "Test", config: config, send: { _ in
            Issue.record("No request without a key")
            throw Down("Missing key")
        })
    }
}

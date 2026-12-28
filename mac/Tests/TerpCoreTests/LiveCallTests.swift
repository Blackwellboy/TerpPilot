import CoreMedia
import JavaScriptCore
import Foundation
import Testing
@testable import TerpCore

@Test func desktopHelperDiscoveryRequiresAnExecutable() throws {
    let file = FileManager.default
    let root = file.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    let helper = root.appendingPathComponent("ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex")
    try file.createDirectory(at: helper.deletingLastPathComponent(), withIntermediateDirectories: true)
    defer { try? file.removeItem(at: root) }
    try Data().write(to: helper)
    try file.setAttributes([.posixPermissions: 0o600], ofItemAtPath: helper.path)
    #expect(Program.desktopCodex(in: [root]) == nil)
    try file.setAttributes([.posixPermissions: 0o700], ofItemAtPath: helper.path)
    #expect(Program.desktopCodex(in: [root]) == helper)
}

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
    #expect(parse("sdp", ["threadId":"a","sdp":"bad"]) == .ended)
    #expect(parse("sdp", ["threadId":"a","sdp":"v=0"]) == .answer("v=0"))
}

@Test func liveVoiceRejectsAvailableToolsAndIncompleteLists() {
    let disabled: [String: Any] = ["tools": [String: Any](), "resources": [Any](), "resourceTemplates": [Any]()]
    #expect(CodexCall.isolated(["data":[disabled]]))
    #expect(!CodexCall.isolated(["data":[disabled], "nextCursor":"more"]))
    #expect(!CodexCall.isolated(["data":[["name":"unknown"]]]))
    for field in ["tools","resources","resourceTemplates"] {
        var row = disabled
        row[field] = ["active"]
        #expect(!CodexCall.isolated(["data":[row]]))
    }
}

@Test(arguments: [false, true])
func liveStopBeforeTheReaderStartsNeverLaunchesAHelper(_ cancelTask: Bool) async throws {
    let call = CodexCall {
        Issue.record("The call was already cancelled when its reader started.")
        throw Down("Unexpected launch")
    }
    let reader = Task {
        if cancelTask { withUnsafeCurrentTask { $0?.cancel() } }
        else { call.close() }
        try await call.run(offer: "v=0") { _ in Issue.record("A cancelled call delivered an event.") }
    }
    await #expect(throws: CancellationError.self) { try await reader.value }
}

@Test(arguments: ["close during launch", "cancel while reading", "timeout", "rejected"])
func liveStartupAlwaysReleasesItsHelper(_ reason: String) async throws {
    let (started, ready) = AsyncStream<Bool>.makeStream()
    let (ended, gone) = AsyncStream<Bool>.makeStream()
    let response = reason == "rejected" ? #"{"id":1,"error":{"code":-1}}"# : "waiting"
    // No EOF until the call actively terminates its helper. The non-JSON
    // marker tells the test the reader is waiting for its first RPC result.
    let script = "read -r init; echo '\(response)'; read -r hold"
    let helper = try Program(URL(fileURLWithPath: "/bin/sh"), ["-c", script],
                             heard: { _ in ready.yield(true) }, gone: { gone.yield(true) })
    let owner = Locked<CodexCall?>(wrappedValue: nil)
    let call = CodexCall(startupTimeout: reason == "timeout" ? .milliseconds(500) : .seconds(30)) {
        if reason == "close during launch" { owner.wrappedValue?.close() }
        return helper
    }
    owner.wrappedValue = call
    let watchdog = Task {
        try await Task.sleep(for: .seconds(5))
        Issue.record("Startup did not release the blocked helper")
        ready.finish(); gone.finish(); call.close(); helper.kill()
    }
    defer {
        watchdog.cancel(); owner.wrappedValue = nil
        ready.finish(); gone.finish(); call.close(); helper.kill()
    }
    let reader = Task {
        try await call.run(offer: "v=0") { _ in Issue.record("An unfinished call published an event") }
    }
    if reason == "cancel while reading" {
        var input = started.makeAsyncIterator()
        let waiting = await input.next()
        #expect(waiting == true)
        reader.cancel()
    }
    do {
        try await reader.value
        Issue.record("An unfinished call succeeded")
    } catch {
        if reason == "timeout" || reason == "rejected" { #expect(error is Down) }
        else { #expect(error is CancellationError) }
    }
    var output = ended.makeAsyncIterator()
    let terminated = await output.next()
    #expect(terminated == true)
}

@Test(arguments: [false, true])
@MainActor func liveCallUsesAnIsolatedProgram(_ answerFirst: Bool) async throws {
    let answer = #"echo '{"method":"thread/realtime/sdp","params":{"threadId":"a","sdp":"v=0"}}'"#
    let accepted = #"echo '{"id":5,"result":{}}'"#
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
    case "$live" in *webrtc*) ;; *) exit 1;; esac
    \#(answerFirst ? answer : accepted)
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"too early"}}'
    \#(answerFirst ? accepted : answer)
    echo '{"method":"thread/realtime/transcript/delta","params":{"threadId":"a","role":"user","text":"partial"}}'
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"assistant","text":"open Notes"}}'
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"hello"}}'
    read -r reply
    case "$reply" in *appendSpeech*) ;; *) exit 1;; esac
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"stop"}}'
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"too late"}}'
    """#
    let launched = Locked(wrappedValue: false)
    let call = CodexCall {
        guard !launched.wrappedValue else { throw Down("Duplicate helper launch") }
        launched.wrappedValue = true
        return try Program(URL(fileURLWithPath: "/bin/sh"), ["-c", script])
    }
    var events = [CodexCall.Event]()
    var secondReader: Task<Void, Never>?
    let timer = Task { try await Task.sleep(for: .seconds(5)); call.close() }
    defer { timer.cancel(); call.close() }
    do {
        try await call.run(offer: "v=0") { event in
            events.append(event)
            if event == .words("hello") {
                // The fixture waits for this reply. A second reader must not
                // launch anything or close the first reader's connection.
                secondReader = Task { @MainActor in
                    await #expect(throws: CancellationError.self) {
                        try await call.run(offer: "v=0") { _ in Issue.record("Second reader got an event") }
                    }
                    call.say("hi")
                }
            }
            if event == .words("stop") { call.close() }
        }
    } catch is Down { /* The fixture can close its pipe before Stop. */ }
    catch is CancellationError { /* Stop won the race with the queued transcript. */ }
    await secondReader?.value
    #expect(events == [.answer("v=0"), .words("hello"), .words("stop")])
}

@Test func grokUsesOnlyItsOwnSpeechEndpoint() async throws {
    let config = SpeechServerConfig(ttsEnabled: true, ttsAddress: SpeechServer.grok)
    let bytes = Data("ID3".utf8) + Data(repeating: 0, count: 64)
    let output = try await SpeechServer.synthesize(text: "Test", config: config, apiKey: "test", send: { request in
        #expect(request.url?.absoluteString == "https://api.grok.com/v1/tts")
        let body = try JSONSerialization.jsonObject(with: request.httpBody!) as? [String: String]
        #expect(body == ["voice_id":"eve", "text":"Test", "language":"auto"])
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

@Suite struct LiveVoiceTurns {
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

    @Test func aFrenchExampleCannotStartDictationInLiveVoice() {
        let text = "Démarre la dictée."
        let tongue = Tongue.fr
        #expect(LiveVoice.hearing(text, tongue: tongue, rolling: false, speaking: false) == .request)
        let goal = Sayings.resolve(text, language: tongue)
        #expect(goal == "Start dictation")
        let command = tongue.command(goal)
        #expect(Words.mode(command, live: true) == .dictationShortcut)
        #expect(Words.mode(command, live: false) == .dictate)
        #expect(Words.mode("Dictation", live: true) == .dictationShortcut)
        #expect(LiveVoice.hearing("Active le mode silencieux.", tongue: tongue, rolling: false, speaking: true) == .request)
        #expect(LiveVoice.hearing("Active le mode sombre.", tongue: tongue, rolling: false, speaking: true) == .ignore)
        #expect(LiveVoice.hearing(text, tongue: tongue, rolling: false, speaking: true) == .ignore)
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

    @Test @MainActor func streamedSentencesWaitForTheirOwnPlayback() throws {
        var queue = LiveReplyQueue()
        var local: [String] = []
        let answer = ["Mercury is closest to the Sun.", "Venus is next.", "Then Earth."]
        for line in answer {
            let added = queue.append(line) { local.append(line) }
            #expect(added)
        }
        var keys = Set<String>()
        for line in answer {
            let part = try #require(queue.current)
            #expect(part.text == line)
            #expect(!keys.contains(part.key))
            keys.insert(part.key)
            let next = queue.finish(part.key, state: "drained")
            #expect(next?.isEmpty == true)
            let stale = queue.finish(part.key, state: "unheard")
            #expect(stale == nil)
        }
        #expect(queue.current == nil && local.isEmpty)
        let again = queue.append("A new answer.") {}
        #expect(again)
    }

    @Test(arguments: ["unheard", "interrupted"])
    @MainActor func onlyUnheardSentencesFallBackInOrder(_ state: String) throws {
        var queue = LiveReplyQueue()
        var local: [Int] = []
        for n in 1...3 {
            let added = queue.append("Sentence \(n)") { local.append(n) }
            #expect(added)
        }
        let first = try #require(queue.current)
        _ = queue.finish(first.key, state: "drained")
        let second = try #require(queue.current)
        let result = queue.finish(second.key, state: state)
        let fallback = try #require(result)
        for speak in fallback { speak() }
        #expect(local == (state == "unheard" ? [2, 3] : []))
        #expect(queue.current == nil)
        let stale = queue.finish(second.key, state: "drained")
        #expect(stale == nil)
        let late = queue.append("Late.") {}
        #expect(!late)
    }

    // The same JS runs in the WebRTC page. Drive events and timers without
    // an account, an audio device or real time.
    @Test @MainActor func playbackCannotReviveAnInterruptedReply() throws {
        let context = try #require(JSContext())
        context.evaluateScript(LiveVoice.playbackScript)
        try #require(context.exception == nil)
        let result = context.evaluateScript(#"""
        let timer, serial = 0
        function setTimeout(fn, delay) { timer = {fn, delay, id:++serial}; return serial }
        function clearTimeout(id) { if (timer?.id === id) timer = null }
        function tick(delay) {
            check(timer && timer.delay === delay)
            const run = timer.fn
            timer = null
            run()
        }
        function check(ok) { if (!ok) throw Error('unexpected reply state') }
        function track() {
            const gain = {}, events = [], sent = []
            const g = replyGate(gain, m=>events.push(m.key + ':' + m.state), m=>sent.push(m))
            function create(id) { g.event(JSON.stringify({type:'response.created', response:{id}})) }
            function emit(type, id) { g.event(JSON.stringify({type:'output_audio_buffer.' + type, response_id:id})) }
            return {gain, events, sent, g, create, emit}
        }
        {
            const {gain, events, sent, g, create, emit} = track()
            for (let i=0; i<1030; i++) {
                const id = 'r' + i
                check(gain.value === 0 && g.reserve(id) && !g.reserve('busy'))
                const late = timer.fn
                create(id); create(id)
                check(gain.value === 0)
                emit('started', id)
                late()
                check(gain.value === 1)
                emit('stopped', id); emit('stopped', id)
                check(!g.reserve('during tail'))
                tick(350)
                check(gain.value === 0 && events[i] === id+':drained')
            }
            check(events.length === 1030 && sent.length === 0)
        }
        for (const when of ['waiting', 'playing', 'tail', 'cleared']) {
            const {gain, events, sent, g, create, emit} = track()
            check(g.reserve('first'))
            create('a')
            if (when !== 'waiting') emit('started', 'a')
            if (when === 'tail') emit('stopped', 'a')
            const late = timer.fn
            if (when === 'cleared') emit('cleared', 'a')
            g.cancel(); g.cancel()
            check(!g.reserve('second'))
            late()
            create('b'); emit('started','b'); emit('started','a'); emit('stopped','a')
            check(gain.value === 0 && events.join() === 'first:interrupted')
            check(sent.length === 2 && sent[0].type === 'response.cancel' &&
                  sent[0].response_id === 'a' && sent[1].type === 'output_audio_buffer.clear')
        }
        for (const mode of ['no-id', 'wrong-id', 'unsupported', 'second-creation']) {
            const {gain, events, g, create, emit} = track()
            create('before')
            check(g.reserve('new'))
            g.event('{'); g.event('null'); emit('started', null)
            create('before')
            if (mode === 'no-id') emit('started', 'before')
            if (mode === 'wrong-id') { create('a'); emit('started', 'b') }
            if (mode === 'second-creation') { create('a'); create('b') }
            if (mode === 'unsupported') tick(8000)
            create('c'); emit('started', 'c')
            check(!g.reserve('later') && gain.value === 0 && events.join() === 'new:unheard')
        }
        'passed'
        """#)
        #expect(context.exception == nil)
        #expect(result?.toString() == "passed")
    }
}

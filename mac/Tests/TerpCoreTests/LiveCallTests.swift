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
        }
    } catch is Down { /* The fixture closes its pipe after the response. */ }
    #expect(events == [.ready, .words("hello"), .audio(Data([0,0]))])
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

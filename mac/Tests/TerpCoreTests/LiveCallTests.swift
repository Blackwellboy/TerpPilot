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
    case "$live" in *webrtc*) ;; *) exit 1;; esac
    echo '{"method":"thread/realtime/sdp","params":{"threadId":"a","sdp":"v=0"}}'
    echo '{"method":"thread/realtime/transcript/done","params":{"threadId":"a","role":"user","text":"hello"}}'
    read -r reply
    case "$reply" in *appendSpeech*) ;; *) exit 1;; esac
    """#
    func fixture(_ input: String) -> CodexCall {
        CodexCall { try Program(URL(fileURLWithPath: "/bin/sh"), ["-c", input]) }
    }
    let call = fixture(script)
    var events = [CodexCall.Event]()
    let timer = Task { try await Task.sleep(for: .seconds(5)); call.close() }
    defer { timer.cancel(); call.close() }
    do {
        try await call.run(offer: "v=0") { event in
            events.append(event)
            if event == .words("hello") { call.say("hi") }
        }
    } catch is Down { /* The fixture closes its pipe after the response. */ }
    #expect(events == [.answer("v=0"), .words("hello")])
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

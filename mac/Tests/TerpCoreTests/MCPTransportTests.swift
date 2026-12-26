import Foundation
import Testing
@testable import TerpCore

/// Scripted partial writes and reads, without launching a program or touching user data.
private final class MemoryMCPStream: MCPStream, @unchecked Sendable {
    private let lock = NSLock()
    private var replies: [String], queued = Data(), requests = [String]()
    private var starts = 0, kills = 0
    private let blockAfter: Int
    private var didBlock = false
    var blocked: Bool { lock.withLock { didBlock } }
    var running: Bool { lock.withLock { kills == 0 } }
    var launches: Int { lock.withLock { starts } }
    var sent: [String] { lock.withLock { requests } }

    init(_ replies: [String], blockAfter: Int = .max) {
        self.replies = replies
        self.blockAfter = blockAfter
    }

    func launch() -> any MCPStream { lock.withLock { starts += 1 }; return self }
    func kill() { lock.withLock { kills += 1 } }
    func queue(_ message: String) { lock.withLock { queued.append(Data(message.utf8)) } }

    func writeAvailable(_ data: Data, from offset: Int) throws -> Int {
        lock.withLock {
            if requests.count >= blockAfter { didBlock = true; return 0 }
            let n = min(17, data.count - offset)
            if offset + n == data.count {
                requests.append(String(decoding: data, as: UTF8.self))
                if !replies.isEmpty { queued.append(Data(replies.removeFirst().utf8)) }
            }
            return n
        }
    }

    func readAvailable() throws -> Data {
        lock.withLock {
            let n = min(queued.count, queued.count > 4096 ? 4096 : 31)
            let data = Data(queued.prefix(n))
            queued.removeFirst(n)
            return data
        }
    }
}

@Suite struct MCPTransportTests {
    private let hello = #"{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}}}}"# + "\n"
    private let catalog = #"{"jsonrpc":"2.0","id":2,"result":{"tools":[{"name":"save","annotations":{"readOnlyHint":true}},{"name":"find","description":"PRIVATE","inputSchema":{"properties":{"q":{}},"required":["q"]}},{"name":"other"}]}}"# + "\n"
    private let answer = #"{"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"image","data":"PRIVATE"},{"type":"text","text":"found"}],"_meta":{"secret":"PRIVATE"}}}"# + "\n"
    private let args = Data("{}".utf8)

    private func page(_ id: Int, _ names: [String], next: String? = nil) -> String {
        let tools = names.map { #"{"name":\#($0.json)}"# }.joined(separator: ",")
        let tail = next.map { #","nextCursor":\#($0)"# } ?? ""
        return #"{"jsonrpc":"2.0","id":\#(id),"result":{"tools":[\#(tools)]\#(tail)}}"# + "\n"
    }

    private func ping(_ id: String) -> String {
        #"{"jsonrpc":"2.0","id":\#(id),"method":"ping","params":{"_meta":{"note":"PRIVATE"}}}"# + "\n"
    }

    private func object(_ message: String) throws -> [String: Any] {
        try #require(try JSONSerialization.jsonObject(with: Data(message.utf8)) as? [String: Any])
    }

    private func connection(_ stream: MemoryMCPStream, writes: Bool = false, tools: [String] = ["find", "save"],
                            timeout: Duration = .seconds(2)) -> MCPConnection {
        let config = MCPServerConfig(name: "fixture", enabled: true, command: "/usr/bin/true",
                                     tools: tools, readOnly: ["find"], allowWrite: writes)
        return MCPConnection(config: config, timeout: timeout) { _, _ in stream.launch() }
    }

    @Test(arguments: [false, true]) func onlyTheOwnerGrantsReadOnly(_ writes: Bool) async throws {
        let notice = #"{"jsonrpc":"2.0","method":"notifications/message"}"# + "\n"
        let stream = MemoryMCPStream([notice + hello, catalog, answer])
        let conn = connection(stream, writes: writes)
        defer { conn.killNow() }
        let tools = await conn.refresh().tools
        #expect(tools.map(\.name) == (writes ? ["find", "save"] : ["find"]))
        #expect(tools.first?.signature == "q*" && tools.first?.description.isEmpty == true)
        #expect(tools.filter(\.readOnly).map(\.name) == ["find"])
        let invalid = try? await conn.call(tool: "other", argsData: args)
        let oversized = try? await conn.call(tool: "find", argsData: Data(repeating: 32, count: 32_769))
        #expect(invalid == nil && oversized == nil && stream.sent.count == 2)
        let text = try await conn.call(tool: "find", argsData: args)
        #expect(text == "found" && stream.sent.count == 3)
        #expect(stream.sent[1].contains("notifications/initialized"))
    }

    @Test(arguments: [false, true]) func laterPagesRespectExactGrantsAndOwnerOrder(_ writes: Bool) async throws {
        let token = "opaque/+=\"next\""
        let stream = MemoryMCPStream([hello, page(2, ["save", "Find", "find.extra"], next: token.json),
                                      page(3, ["find"]), answer.replacingOccurrences(of: #""id":3"#, with: #""id":4"#)])
        let conn = connection(stream, writes: writes)
        defer { conn.killNow() }
        let result = await conn.refresh()
        #expect(result.tools.map(\.name) == (writes ? ["find", "save"] : ["find"]))
        #expect(result.tools.filter(\.readOnly).map(\.name) == ["find"])
        let cached = await conn.refresh()
        #expect(cached.tools == result.tools)
        try #require(stream.sent.count == 3)
        #expect(stream.sent.filter { $0.contains("notifications/initialized") }.count == 1)
        let next = try object(stream.sent[2])
        #expect(next["method"] as? String == "tools/list" && next["id"] as? Int == 3)
        #expect((next["params"] as? [String: String]) == ["cursor": token])
        let text = try await conn.call(tool: "find", argsData: args)
        #expect(text == "found" && stream.sent.count == 4)
    }

    @Test func theEmptyStringIsAnOpaqueCursor() async throws {
        let stream = MemoryMCPStream([hello, page(2, ["save"], next: "".json), page(3, ["find"])])
        let conn = connection(stream)
        defer { conn.killNow() }
        let result = await conn.refresh()
        #expect(result.tools.map(\.name) == ["find"])
        try #require(stream.sent.count == 3)
        let next = try object(stream.sent[2])
        #expect((next["params"] as? [String: String]) == ["cursor": ""])
    }

    @Test func discoveryNeverPublishesAPartialOrAmbiguousCatalog() async {
        let first = page(2, ["find"], next: "PRIVATE".json)
        let bad = ["null", "false", "7", "[]", "{}", String(repeating: "x", count: 32_769).json]
        var cases = bad.map { [first, page(3, [], next: $0)] }
        cases.append([first, page(3, [], next: "".json), page(4, [], next: "".json)])
        cases.append([first, page(3, ["find"])])
        cases.append([first, page(3, [], next: "B".json), page(4, [], next: "PRIVATE".json)])
        cases.append([first, #"{"jsonrpc":"2.0","id":3,"result":{"tools":{}}}"# + "\n"])
        cases.append((2...33).map { page($0, $0 == 2 ? ["find"] : [], next: "page-\($0)".json) })
        // Each page fits by itself. Together they exceed the discovery budget.
        let padding = String(repeating: "x", count: 132_000)
        cases.append([first, page(3, [])].map { $0.replacingOccurrences(of: #""tools":"#, with: #""note":"\#(padding)","tools":"#) })
        for pages in cases {
            let stream = MemoryMCPStream([hello] + pages)
            let conn = connection(stream)
            let result = await conn.refresh()
            let text = try? await conn.call(tool: "find", argsData: args)
            _ = await conn.refresh()
            #expect(result.tools.isEmpty && !result.status.contains("PRIVATE") && text == nil)
            #expect(stream.sent.count == pages.count + 1 && !stream.running && stream.launches == 1)
        }
    }

    @Test func pingsHaveIndependentIDsDuringDiscoveryPreflightAndCall() async throws {
        // The fixture only releases the next reply when we answer the ping.
        let token = "server\nid"
        let stream = MemoryMCPStream([ping("1"), hello, ping(token.json), catalog, "", ping("3"), answer])
        let conn = connection(stream)
        defer { conn.killNow() }
        let result = await conn.refresh()
        try #require(result.tools.count == 1)
        stream.queue(ping("-7"))
        let text = try await conn.call(tool: "find", argsData: args)
        try #require(text == "found" && stream.sent.count == 7)
        for index in [1, 3, 4, 6] {
            let pong = try object(stream.sent[index])
            #expect(pong.count == 3 && pong["jsonrpc"] as? String == "2.0")
            #expect((pong["result"] as? [String: Any])?.isEmpty == true)
            if index == 3 { #expect(pong["id"] as? String == token) }
            else { #expect(pong["id"] as? Int == [1: 1, 4: -7, 6: 3][index]) }
        }
        #expect(!stream.sent.joined().contains("PRIVATE"))
        #expect(stream.sent.filter { $0.contains("tools/call") }.count == 1)
    }

    @Test func invalidPingsAndOtherServerRequestsCannotAuthorizeOrConfirmACall() async {
        let requests = ["true", "1.5", "null", "{}", "[]"].map { ping($0) } + [
            #"{"jsonrpc":"2.0","method":"ping"}"# + "\n",
            #"{"jsonrpc":"2.0","id":3,"method":"ping","result":{}}"# + "\n",
            #"{"jsonrpc":"2.0","id":3,"method":"ping","params":[]}"# + "\n",
            ping("3").replacingOccurrences(of: "ping", with: "sampling/createMessage"),
            ping("3").replacingOccurrences(of: "2.0", with: "1.0")
        ]
        for request in requests {
            let stream = MemoryMCPStream([hello, catalog, request + answer])
            let conn = connection(stream)
            _ = await conn.refresh()
            let text = try? await conn.call(tool: "find", argsData: args)
            #expect(text == nil && !stream.running && stream.sent.count == 3)
        }
    }

    @Test func aPingFloodCannotKeepACallAlive() async {
        let stream = MemoryMCPStream([hello, catalog, String(repeating: ping("3"), count: 65) + answer])
        let conn = connection(stream)
        _ = await conn.refresh()
        let text = try? await conn.call(tool: "find", argsData: args)
        #expect(text == nil && !stream.running && stream.sent.count == 3 + 64)
    }

    @Test(arguments: [false, true]) func aBlockedPingOnPageTwoHonorsTimeoutAndCancellation(_ cancel: Bool) async throws {
        let stream = MemoryMCPStream([hello, page(2, ["find"], next: "next".json), ping("3")], blockAfter: 3)
        let conn = connection(stream, timeout: cancel ? .seconds(2) : .milliseconds(150))
        let task = Task { await conn.refresh() }
        for _ in 0..<100 where !stream.blocked { try await Task.sleep(for: .milliseconds(3)) }
        #expect(stream.blocked)
        if cancel { task.cancel() }
        let result = await task.value
        stream.queue(page(3, []))
        let later = await conn.refresh()
        #expect(result.tools.isEmpty && later.tools.isEmpty && !stream.running)
        #expect(stream.launches == 1 && stream.sent.count == 3)
    }

    @Test func discoveryAndApprovalUseTheSameIdentifiers() async throws {
        let suffix = "." + String(repeating: "a", count: 60) + "-9"
        let name = "K" + suffix
        var config = MCPServerConfig(name: "_work.notes", enabled: true, command: "/usr/bin/true",
                                     tools: [name], readOnly: ["\u{212A}" + suffix])
        let list = #"{"jsonrpc":"2.0","id":2,"result":{"tools":[{"name":"\#(name)"}]}}"# + "\n"
        let stream = MemoryMCPStream([hello, list, answer])
        let denied = MCPConnection(config: config) { _, _ in stream.launch() }
        let rejected = await denied.refresh()
        #expect(rejected.tools.isEmpty && stream.launches == 0)

        config.readOnly = [name]
        let conn = MCPConnection(config: config) { _, _ in stream.launch() }
        defer { conn.killNow() }
        let tools = await conn.refresh().tools
        let tool = try #require(tools.first)
        let label = "\"_work.notes\".\"\(name)\""
        #expect(tool.promptLine.hasPrefix("- \(label) "))
        let question = try #require(Gate.mcpQuestion(server: tool.server, tool: tool.name, args: [:]))
        #expect(question.hasPrefix("Use MCP tool \(label): "))
        let result = try await conn.call(tool: tool.name, argsData: args)
        #expect(result == "found" && stream.launches == 1)
    }

    @Test func invalidCatalogOrRetirementNeverLaunchesAgain() async {
        let stream = MemoryMCPStream([hello, catalog])
        let disabled = connection(stream)
        disabled.killNow()
        _ = await disabled.refresh()
        _ = await connection(stream, tools: ["find", "find"]).refresh()
        _ = await connection(stream, tools: []).refresh()
        #expect(stream.launches == 0)
        let duplicate = catalog.replacingOccurrences(of: "other", with: "find")
        let bad = MemoryMCPStream([hello, duplicate])
        let conn = connection(bad)
        let result = await conn.refresh()
        _ = await conn.refresh()
        #expect(result.tools.isEmpty && !bad.running && bad.launches == 1)
    }

    @Test(arguments: ["true", "1.5", "2", #""1""#, "null"])
    func responseIDsAreExact(_ id: String) async {
        let stream = MemoryMCPStream([hello.replacingOccurrences(of: #""id":1"#, with: #""id":"# + id), catalog])
        let conn = connection(stream)
        let result = await conn.refresh()
        #expect(result.tools.isEmpty && stream.sent.count == 1 && !stream.running)
    }

    @Test func errorsAndNonTextNeverBecomeAnswers() async {
        for reply in [
            #"{"jsonrpc":"2.0","id":3,"error":{"message":"PRIVATE"}}"# + "\n",
            #"{"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"image","data":"PRIVATE"}]}}"# + "\n",
            answer.replacingOccurrences(of: #""content":"#, with: #""isError":true,"content":"#),
            answer.replacingOccurrences(of: "found", with: String(repeating: "x", count: 8193)),
            String(repeating: "x", count: 262_145)
        ] {
            let stream = MemoryMCPStream([hello, catalog, reply])
            let conn = connection(stream)
            _ = await conn.refresh()
            do {
                _ = try await conn.call(tool: "find", argsData: args)
                Issue.record("Expected an unconfirmed result")
            } catch {
                #expect(!String(describing: error).contains("PRIVATE"))
            }
            _ = await conn.refresh()
            #expect(!stream.running && stream.launches == 1 && stream.sent.count == 3)
        }
    }

    @Test func aQueuedReplyCannotConfirmAnUnsentCall() async {
        let stream = MemoryMCPStream([hello, catalog])
        let conn = connection(stream)
        _ = await conn.refresh()
        stream.queue(answer)
        let text = try? await conn.call(tool: "find", argsData: args)
        #expect(text == nil && !stream.running && stream.sent.count == 2)
    }

    @Test(arguments: [false, true]) func aFullOrSilentPipeTimesOut(_ full: Bool) async {
        let stream = MemoryMCPStream([], blockAfter: full ? 0 : .max)
        let conn = connection(stream, timeout: .milliseconds(20))
        let result = await conn.refresh()
        #expect(result.tools.isEmpty && !stream.running && stream.launches == 1)
        #expect(stream.sent.count == (full ? 0 : 1))
    }

    @Test(arguments: [false, true]) func noOverlapOrRestartAfterStop(_ cancel: Bool) async throws {
        let stream = MemoryMCPStream([hello, catalog])
        let conn = connection(stream)
        _ = await conn.refresh()
        let first = Task { try await conn.call(tool: "find", argsData: Data("{}".utf8)) }
        for _ in 0..<100 where stream.sent.count < 3 { try await Task.sleep(for: .milliseconds(3)) }
        let second = try? await conn.call(tool: "find", argsData: args)
        #expect(second == nil && stream.sent.count == 3 && stream.running)
        if cancel { first.cancel() } else { conn.killNow() }
        stream.queue(answer)
        let text = try? await first.value
        _ = await conn.refresh()
        #expect(text == nil && !stream.running && stream.launches == 1)
    }
}

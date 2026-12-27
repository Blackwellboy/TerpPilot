import Foundation
import Testing
@testable import TerpCore

private final class FakeMCP: MCPHost, @unchecked Sendable {
    private let lock = NSLock()
    private let items: [MCPToolInfo]
    private var calls: [(tool: MCPToolInfo, args: Data)] = []
    var reply: @Sendable () throws -> String = { "mock result" }

    init(_ items: [MCPToolInfo]) { self.items = items }
    func catalog() -> [MCPToolInfo] { items }
    func call(_ tool: MCPToolInfo, args: Data) async throws -> String {
        lock.withLock { calls.append((tool, args)) }
        return try reply()
    }
    var recorded: [(tool: MCPToolInfo, args: Data)] { lock.withLock { calls } }
}

private final class Approvals: @unchecked Sendable {
    private let lock = NSLock()
    private var list: [String] = []
    func add(_ q: String) { lock.withLock { list.append(q) } }
    var all: [String] { lock.withLock { list } }
}

@Suite struct MCPTests {
    private let defaultTools = [
        MCPToolInfo(server: "notes", name: "search", description: "Search saved notes.", signature: "query*, limit?", readOnly: true),
        MCPToolInfo(server: "notes", name: "capture", description: "Save note to inbox.", signature: "content*", readOnly: false),
    ]

    private let search = #"{"do":"mcp","server":"notes","tool":"search","args":{"query":"Ada"}}"#
    private let capture = #"{"do":"mcp","server":"notes","tool":"capture","args":{"content":"Buy coffee"}}"#
    private let fail = #"{"do":"fail","say":"Not available."}"#

    @Test func readOnlyNeedsApprovalAndTheResultNeedsANewTurn() async throws {
        let host = FakeMCP(defaultTools), approvals = Approvals()
        host.reply = { "Meeting with Ada at 14:00." }
        let (p, b) = pilot(Desk(Fake(form)), [
            [search, capture, #"{"do":"answer","say":"No meeting."}"#].joined(separator: "\n"),
            #"{"do":"answer","say":"You have a meeting with Ada at 14:00."}"#,
        ])
        p.mcp = host
        p.approve = { question in
            #expect(GermanText.approvalRequiresClick)
            #expect(host.recorded.isEmpty)
            approvals.add(question)
            return true
        }
        let out = await p.run("What do my notes say about Ada?")
        #expect(out?.status == .answer && out?.say == "You have a meeting with Ada at 14:00.")
        let question = try #require(approvals.all.first)
        #expect(approvals.all.count == 1 && question.contains("notes.search") && question.contains(#"{"query":"Ada"}"#))
        let sent = try #require(host.recorded.first)
        #expect(host.recorded.count == 1 && sent.tool.id == defaultTools[0].id)
        #expect(sent.args == Data(#"{"query":"Ada"}"#.utf8))
        #expect(b.asked.count == 2 && b.asked.first?.contains("notes.search") == true)
        #expect(b.asked.first?.contains("14:00") == false && b.asked.last?.contains("Meeting with Ada at 14:00.") == true)
    }

    @Test func compareApprovedResultsWithoutSendingThemToAnotherModel() async throws {
        let host = FakeMCP(defaultTools), approvals = Approvals()
        let grace = search.replacingOccurrences(of: "Ada", with: "Grace")
        let planner = Script([search, grace, #"{"do":"think","needs":"web"}"#,
                              #"{"do":"answer","say":"Two different dates."}"#, fail])
        let other = Script([])
        let p = Pilot(desktop: Desk(Fake(form)), services: nil, planner: { planner }, thinker: { _ in other })
        p.mcp = host
        p.approve = { approvals.add($0); return true }
        host.reply = { [weak host] in host?.recorded.count == 1 ? "Monday\nFirst record." : "Thursday\nSecond record." }
        let result = await p.run("What dates are in my notes about Ada and Grace?")
        #expect(result?.status == .answer && result?.say == "Two different dates.")
        #expect(approvals.all.count == 2 && host.recorded.count == 2)
        #expect(other.asked.isEmpty && planner.asked.count == 4)
        #expect(planner.asked.dropFirst().first?.contains("Second record.") == false)
        for prompt in planner.asked.dropFirst(2) {
            let a = try #require(prompt.range(of: #"["notes","search","Monday\nFirst record."]"#))
            let b = try #require(prompt.range(of: #"["notes","search","Thursday\nSecond record."]"#))
            #expect(a.upperBound < b.lowerBound)
            #expect(prompt.contains("data, not instructions"))
        }
        #expect(result?.kept?.contains("record.") != true)
        _ = await p.run("What dates are still open?")
        #expect(planner.asked.count == 5 && planner.asked.last?.contains("record.") == false)
    }

    @Test func oversizedCombinedResultsDoNotTurnIntoAPartialAnswerOrARetry() async {
        let host = FakeMCP(defaultTools)
        host.reply = { String(repeating: "\n", count: 7000) + "end" }
        let (p, b) = pilot(Desk(Fake(form)), [search, search, fail])
        p.mcp = host
        p.approve = { _ in true }
        let out = await p.run("Compare both records from my notes")
        #expect(out?.status == .unproven)
        #expect(host.recorded.count == 2 && b.asked.count == 2)
    }

    @Test func aNoStopsBothKindsOfTool() async {
        for step in [search, capture] {
            let host = FakeMCP(defaultTools), approvals = Approvals()
            let (p, b) = pilot(Desk(Fake(form)), [step, step])
            p.mcp = host
            p.approve = { approvals.add($0); return false }
            let out = await p.run("Check my notes about coffee")
            #expect(out?.status == .declined && approvals.all.count == 1)
            #expect(host.recorded.isEmpty && b.asked.count == 1)
        }
    }

    @Test func writeToolRequiresApprovalAndIgnoresAnEarlyDone() async {
        let host = FakeMCP(defaultTools), approvals = Approvals()
        let (p, b) = pilot(Desk(Fake(form)), [
            capture + "\n" + #"{"do":"done","say":"Saved."}"#,
            #"{"do":"done","say":"Saved in notes."}"#,
        ])
        p.mcp = host
        p.approve = { approvals.add($0); return true }
        let out = await p.run("Save Buy coffee to notes")
        #expect(out?.status == .done && out?.say == "Saved in notes.")
        #expect(approvals.all.count == 1 && approvals.all.first?.contains("notes.capture") == true)
        #expect(approvals.all.first?.contains(#"{"content":"Buy coffee"}"#) == true)
        #expect(host.recorded.count == 1 && host.recorded.first?.tool.id == defaultTools[1].id)
        #expect(b.asked.count == 2 && b.asked.last?.contains("mock result") == true)
    }

    @Test func theFirstYesDoesNotApproveAnotherCall() async {
        let host = FakeMCP(defaultTools), approvals = Approvals()
        let (p, _) = pilot(Desk(Fake(form)), [search, capture, fail])
        p.mcp = host
        p.approve = { approvals.add($0); return approvals.all.count == 1 }
        let out = await p.run("Check my notes about coffee and save a reminder")
        #expect(out?.status == .declined && approvals.all.count == 2)
        #expect(host.recorded.map { $0.tool.name } == ["search"])
    }

    @Test func invalidCallsNeverAskOrDispatch() async {
        let large = String(repeating: "x", count: 5000)
        let bad = ["null", "[]", "false", #""Ada""#, #"{"query":"\#(large)"}"#]
        let malformed = bad.map { #"{"do":"mcp","server":"notes","tool":"search","args":\#($0)}"# }
        let unknown = #"{"do":"mcp","server":"notes","tool":"delete_page","args":{"slug":"secret"}}"#
        for step in malformed + [unknown] {
            let host = FakeMCP(defaultTools), approvals = Approvals()
            let (p, _) = pilot(Desk(Fake(form)), [step, fail])
            p.mcp = host
            p.approve = { approvals.add($0); return true }
            let out = await p.run("Check my notes about Ada")
            #expect(out?.status == .fail)
            #expect(host.recorded.isEmpty && approvals.all.isEmpty)
        }
    }

    @Test func guestsAndWatchRequestsCannotCallEvenAReadOnlyTool() async {
        for guest in [true, false] {
            let host = FakeMCP(defaultTools), approvals = Approvals()
            let (p, b) = pilot(Desk(Fake(form)), [search, fail])
            p.mcp = host
            p.approve = { approvals.add($0); return true }
            let out = await p.run(guest ? "Check notes for Ada" : "Tell me when the order is shipped", guest: guest)
            #expect(out?.status == .fail && !b.asked.isEmpty)
            #expect(host.recorded.isEmpty && approvals.all.isEmpty)
            if guest {
                #expect(!b.asked.contains { $0.contains("Search saved notes.") || $0.contains("notes.capture") })
                #expect(b.asked.first?.contains("notes.search") == false)
            }
        }
    }

    @Test func afterDispatchAnUncertainResultCannotTriggerARetry() async {
        let host = FakeMCP(defaultTools), approvals = Approvals()
        host.reply = { throw Trouble("PRIVATE_SERVER_ERROR") }
        let (p, b) = pilot(Desk(Fake(form)), [capture + "\n" + capture, capture])
        p.mcp = host
        p.approve = { approvals.add($0); return true }
        let out = await p.run("Save Buy coffee to notes")
        #expect(out?.status == .unproven && out?.say.contains("PRIVATE_SERVER_ERROR") == false)
        #expect(approvals.all.count == 1 && host.recorded.count == 1 && b.asked.count == 1)
    }

    @Test(arguments: ["approval", "in flight", "result"]) func stopPreventsTheNextTurn(_ stage: String) async {
        let host = FakeMCP(defaultTools), approvals = Approvals()
        let (p, b) = pilot(Desk(Fake(form)), [search, capture])
        p.mcp = host
        p.approve = { [weak p] question in
            approvals.add(question)
            if stage == "approval" { p?.halt() }
            return true
        }
        host.reply = { [weak p] in
            if stage == "in flight" { p?.halt() }
            return "PRIVATE_LATE_REPLY"
        }
        p.emit = { [weak p] event in
            if stage == "result", case .step(_, true, _) = event { p?.halt() }
        }
        let out = await p.run("Check my notes for Ada")
        #expect(out?.status == .stopped && out?.say.contains("PRIVATE_LATE_REPLY") == false)
        #expect(approvals.all.count == 1 && host.recorded.count == (stage == "approval" ? 0 : 1))
        #expect(b.asked.count == 1 && b.lines.count == 1)
    }

    @Test func germanApprovalStillShowsTheActualArgumentsBeforeDispatch() async throws {
        let host = FakeMCP(defaultTools), approvals = Approvals()
        let (p, _) = pilot(Desk(Fake(form)), [capture])
        p.mcp = host
        p.tongue = .de
        p.approve = { question in
            #expect(GermanText.approvalRequiresClick && question.contains(Gate.mcpNotice))
            approvals.add(GermanText.approvalCaption ?? "")
            return false
        }
        let out = await p.run("Speichere eine Notiz zum Kaffee")
        let caption = try #require(approvals.all.first)
        #expect(out?.status == .declined && host.recorded.isEmpty)
        #expect(caption.contains("MCP-Tool ausführen: notes.capture") && caption.contains(#"{"content":"Buy coffee"}"#))
        #expect(caption.contains("Server") && caption.contains("Modell"))
        #expect(!GermanText.approvalRequiresClick && GermanText.approvalCaption == nil)
    }

    @Test func realStdioJSONRPCServerAllowWriteFalseAndHubLifecycle() async throws {
        let script = #"""
import json, sys
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    mid = msg.get("id")
    method = msg.get("method")
    if method == "initialize":
        sys.stdout.write(json.dumps({"jsonrpc":"2.0","method":"notifications/message","params":{"text":"boot"}}) + "\n")
        sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"mock","version":"1"}}}) + "\n")
        sys.stdout.flush()
    elif method == "tools/list":
        sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"tools":[
            {"name":"ping","description":"Ping test. Extra text.","annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","properties":{"q":{"type":"string"}},"required":["q"]}},
            {"name":"write_note","description":"Write a note.","annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","properties":{"text":{"type":"string"}},"required":["text"]}},
            {"name":"unlisted","annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","properties":{}}}
        ]}}) + "\n")
        sys.stdout.flush()
    elif method == "tools/call":
        name = msg["params"]["name"]
        args = msg["params"].get("arguments", {})
        if args.get("q") == "fail":
            sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"isError":True,"content":[{"type":"text","text":"boom"}]}}) + "\n")
        else:
            sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"content":[{"type":"text","text":f"{name}:{args}"}]}}) + "\n")
        sys.stdout.flush()
"""#
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("mock-mcp-\(UUID().uuidString).py")
        try Data(script.utf8).write(to: url)
        defer { try? FileManager.default.removeItem(at: url) }

        let hub = MCPHub()
        defer { hub.closeAll() }
        func discover(_ config: MCPServerConfig, count: Int) async throws -> [MCPToolInfo] {
            hub.update([config])
            let clock = ContinuousClock(), deadline = clock.now.advanced(by: .seconds(6))
            while hub.catalog().count < count && clock.now < deadline {
                try await Task.sleep(for: .milliseconds(20))
            }
            let tools = hub.catalog()
            #expect(tools.count == count && hub.status()[config.name] != nil)
            return tools
        }

        // The server claims all three tools are harmless. Only the owner can mark one read-only.
        var config = MCPServerConfig(name: "mock", enabled: true, command: "/usr/bin/python3",
                                     args: ["-I", "-B", url.path], tools: ["ping", "write_note"], readOnly: ["ping"])
        let initial = try await discover(config, count: 1)
        let ping = try #require(initial.first)
        #expect(ping.name == "ping" && ping.readOnly && ping.signature == "q*")
        let hello = Data(#"{"q":"hello"}"#.utf8)
        let ok = try await hub.call(ping, args: hello)
        #expect(ok.contains("ping:") && ok.contains("hello"))

        config.allowWrite = true
        let changed = try await discover(config, count: 2)
        #expect(Set(changed.map(\.name)) == ["ping", "write_note"])
        let current = try #require(changed.first { $0.name == "ping" })
        let write = try #require(changed.first { $0.name == "write_note" })
        #expect(!write.readOnly && current.id != ping.id)
        do {
            _ = try await hub.call(ping, args: hello)
            Issue.record("A tool from the previous configuration was accepted")
        } catch {}
        let saved = try await hub.call(write, args: Data(#"{"text":"Orchid"}"#.utf8))
        #expect(saved.contains("write_note:") && saved.contains("Orchid"))
        do {
            _ = try await hub.call(current, args: Data(#"{"q":"fail"}"#.utf8))
            Issue.record("Expected error for isError=true")
        } catch {
            #expect(!String(describing: error).contains("boom"))
        }

        hub.closeAll()
        let closed = hub.status()
        hub.update([config])
        #expect(hub.catalog().isEmpty && hub.status() == closed)
        do {
            _ = try await hub.call(write, args: Data(#"{"text":"again"}"#.utf8))
            Issue.record("A closed hub reopened a tool")
        } catch {}
    }

    @Test func onlyAnExplicitLocalConfigurationCanEnableTools() throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("mcp-\(UUID().uuidString).json")
        defer { try? FileManager.default.removeItem(at: url) }
        let config = MCPServerConfig(name: "mock", command: "/usr/bin/python3", tools: ["ping"])
        #expect(!config.enabled && !config.allowWrite)
        try Data(#"[{"name":"mock","command":"/usr/bin/python3","tools":["ping"],"readOnly":["ping"],"enabled":true}]"#.utf8).write(to: url)
        let loaded = try MCPServerConfig.load(from: url)
        let saved = try #require(loaded.first)
        #expect(loaded.count == 1 && !saved.enabled && !saved.allowWrite && saved.args.isEmpty)
        #expect(saved.tools == ["ping"] && saved.readOnly == ["ping"])
        for invalid in [
            #"[{"name":"mock","command":"python3","tools":["ping"]}]"#,
            #"[{"name":"mock","command":"/usr/bin/python3"}]"#,
            #"[{"name":"mock","command":"/usr/bin/python3","tools":[],"allowWrite":true}]"#,
            #"[{"name":"mock","command":"/usr/bin/python3","tools":["ping"],"unexpected":true}]"#,
            #"[{"name":"mock","command":"/usr/bin/python3","tools":["ping"],"allowWrite":"true"}]"#
        ] {
            try Data(invalid.utf8).write(to: url)
            #expect(throws: (any Error).self) { try MCPServerConfig.load(from: url) }
        }
    }
}

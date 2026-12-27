import Foundation
import CoreFoundation

/// Only nonblocking operations. Tests supply a memory-backed pipe.
protocol MCPStream: AnyObject, Sendable {
    var running: Bool { get }
    func writeAvailable(_ data: Data, from offset: Int) throws -> Int
    func readAvailable() throws -> Data
    func kill()
}

extension Program: MCPStream {}

/// One immutable server and one child for the lifetime of this connection.
/// A failed or cancelled exchange is never replayed, even after another refresh.
actor MCPConnection {
    typealias Launch = @Sendable (URL, [String]) throws -> any MCPStream

    /// Retirement and each individual write share a lock. No pipe wait holds it.
    private final class Lifetime: @unchecked Sendable {
        private let lock = NSLock()
        private var child: (any MCPStream)?
        private var closed = false
        var retired: Bool { lock.withLock { closed } }

        func start(_ config: MCPServerConfig, launch: Launch) throws {
            try lock.withLock {
                try Task.checkCancellation()
                guard !closed, child == nil else { throw CancellationError() }
                child = try launch(URL(fileURLWithPath: config.command), config.args)
            }
        }

        func use<T>(_ operation: (any MCPStream) throws -> T) throws -> T {
            try lock.withLock {
                try Task.checkCancellation()
                guard !closed, let child, child.running else { throw CancellationError() }
                return try operation(child)
            }
        }

        func stop() {
            let old = lock.withLock {
                closed = true
                defer { child = nil }
                return child
            }
            old?.kill()
        }
    }

    private let config: MCPServerConfig
    private let lifetime = Lifetime()
    private let launch: Launch
    private let timeout: Duration
    private var busy = false
    private var discovered: [MCPToolInfo]?
    private var nextID = 1

    init(config: MCPServerConfig, timeout: Duration = .seconds(30),
         launch: @escaping Launch = { try Program(isolated: $0, args: $1) }) {
        self.config = config
        self.launch = launch
        self.timeout = min(timeout, .seconds(30))
    }

    nonisolated func killNow() { lifetime.stop() }
    deinit { lifetime.stop() }

    func refresh() async -> (tools: [MCPToolInfo], status: String) {
        guard config.enabled else { return ([], "Off") }
        guard config.valid, !lifetime.retired else { return ([], "Stopped") }
        guard !busy else { return ([], "Starting…") }
        busy = true
        defer { busy = false }
        do {
            let tools: [MCPToolInfo] = try await withTaskCancellationHandler {
                if let discovered {
                    return discovered
                }
                try lifetime.start(config, launch: launch)
                var handshake = Exchange(min(timeout, .seconds(12)))
                let ready = try await request("initialize", [
                    "protocolVersion": "2024-11-05",
                    "capabilities": [String: Any](),
                    "clientInfo": ["name": "TerpPilot", "version": "1.0"],
                ], within: &handshake)
                guard ready["protocolVersion"] as? String == "2024-11-05",
                      let capabilities = ready["capabilities"] as? [String: Any],
                      capabilities["tools"] is [String: Any] else { throw Trouble("MCP tools unavailable.") }
                return try await listTools()
            } onCancel: { [lifetime] in lifetime.stop() }
            try lifetime.use { _ in return }
            discovered = tools
            return (tools, tools.isEmpty ? "No matching tools" : "\(tools.count) tools ready")
        } catch {
            lifetime.stop()
            return ([], error is CancellationError ? "Stopped" : "Could not connect")
        }
    }

    func call(tool: String, argsData: Data) async throws -> String {
        guard !busy, !lifetime.retired, MCPServerConfig.validName(tool), discovered?.contains(where: { $0.name == tool }) == true,
              argsData.count <= 32_768,
              let args = try? JSONSerialization.jsonObject(with: argsData) as? [String: Any] else {
            throw Trouble("MCP tool unavailable or arguments invalid.")
        }
        busy = true
        defer { busy = false }
        do {
            return try await withTaskCancellationHandler {
                var exchange = Exchange(timeout)
                let result = try await request("tools/call", ["name": tool, "arguments": args], within: &exchange)
                let text = try Self.extractText(result)
                return try lifetime.use { _ in text }
            } onCancel: { [lifetime] in lifetime.stop() }
        } catch {
            lifetime.stop()
            try Task.checkCancellation()
            throw Trouble("I couldn't confirm the MCP result. Check for changes before trying again.")
        }
    }

    private func check(_ deadline: ContinuousClock.Instant) throws {
        try Task.checkCancellation()
        guard !lifetime.retired else { throw CancellationError() }
        guard ContinuousClock().now < deadline else { throw Trouble("MCP timed out.") }
    }

    /// Notifications, pings and additional pages never renew these limits.
    private struct Exchange {
        let deadline: ContinuousClock.Instant
        var bytes = 262_144, lines = 64
        init(_ timeout: Duration) { deadline = ContinuousClock().now.advanced(by: timeout) }
    }

    private func listTools() async throws -> [MCPToolInfo] {
        var exchange = Exchange(min(timeout, .seconds(12)))
        var params: [String: Any] = [:], seen = Set<Data>()
        var listed: [String: MCPToolInfo] = [:]
        for _ in 0..<32 {
            let page = try await request("tools/list", params, within: &exchange)
            guard let items = page["tools"] as? [[String: Any]] else { throw Trouble("MCP tools unavailable.") }
            try collect(items, into: &listed)
            try check(exchange.deadline)
            guard let next = page["nextCursor"] else { return config.tools.compactMap { listed[$0] } }
            // A cursor is opaque. Preserve its exact spelling, including Unicode.
            guard let cursor = next as? String, seen.insert(Data(cursor.utf8)).inserted else {
                throw Trouble("Invalid MCP cursor.")
            }
            params = ["cursor": cursor]
        }
        throw Trouble("Too many MCP pages.")
    }

    private func request(_ method: String, _ params: [String: Any], within exchange: inout Exchange) async throws -> [String: Any] {
        let id = nextID
        nextID += 1
        let message: [String: Any] = ["jsonrpc": "2.0", "id": id, "method": method, "params": params]
        var wire = Data()
        if method == "tools/list", params["cursor"] == nil {
            wire = Data(#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#.utf8)
            wire.append(10)
        }
        wire.append(try JSONSerialization.data(withJSONObject: message, options: .withoutEscapingSlashes))
        wire.append(10)
        // Reject stale replies and catalog changes already queued before dispatch.
        if method != "initialize" { _ = try await receive(id: nil, within: &exchange) }
        try await write(wire, until: exchange.deadline)
        guard let reply = try await receive(id: id, within: &exchange) else { throw Trouble("Missing MCP reply.") }
        return reply
    }

    private func write(_ wire: Data, until deadline: ContinuousClock.Instant) async throws {
        guard wire.count <= 32_768 else { throw Trouble("MCP request too large.") }
        var offset = 0
        while offset < wire.count {
            try check(deadline)
            let n = try lifetime.use { try $0.writeAvailable(wire, from: offset) }
            if n == 0 { try await Task.sleep(for: .milliseconds(10)) }
            offset += n
        }
    }

    private func receive(id: Int?, within exchange: inout Exchange) async throws -> [String: Any]? {
        // Cap the entire exchange, including unterminated lines and notifications.
        var buffer = Data()
        var reply: [String: Any]?
        while true {
            try check(exchange.deadline)
            let chunk = try lifetime.use { try $0.readAvailable() }
            if chunk.isEmpty {
                if id == nil, buffer.isEmpty { return nil }
                try await Task.sleep(for: .milliseconds(10))
                continue
            }
            exchange.bytes -= chunk.count
            guard exchange.bytes >= 0 else { throw Trouble("MCP reply too large.") }
            buffer.append(chunk)
            while let end = buffer.firstIndex(of: 10) {
                exchange.lines -= 1
                guard exchange.lines >= 0, let msg = try JSONSerialization.jsonObject(with: buffer[..<end]) as? [String: Any] else {
                    throw Trouble("Invalid MCP reply.")
                }
                buffer.removeSubrange(...end)
                // Server requests have their own ID space, even if a ping
                // carries the exact number of our outstanding request.
                if msg["method"] as? String == "ping" {
                    try await write(Self.pong(msg), until: exchange.deadline)
                    continue
                }
                if let result = try Self.response(msg, id: id) {
                    guard reply == nil else { throw Trouble("Duplicate MCP reply.") }
                    reply = result
                }
            }
            if let reply, buffer.isEmpty {
                try check(exchange.deadline)
                return reply
            }
        }
    }

    private static func integer(_ number: NSNumber) -> Bool {
        CFGetTypeID(number) != CFBooleanGetTypeID() && !["d", "f"].contains(String(cString: number.objCType))
    }

    private static func pong(_ msg: [String: Any]) throws -> Data {
        guard msg["jsonrpc"] as? String == "2.0", msg["result"] == nil, msg["error"] == nil,
              msg["params"] == nil || msg["params"] is [String: Any],
              let id = msg["id"], id is String || (id as? NSNumber).map(integer) == true else {
            throw Trouble("Invalid MCP ping.")
        }
        let reply: [String: Any] = ["jsonrpc": "2.0", "id": id, "result": [String: Any]()]
        var wire = try JSONSerialization.data(withJSONObject: reply, options: .withoutEscapingSlashes)
        wire.append(10)
        return wire
    }

    /// An unrelated request, mismatched id or ambiguous envelope cannot complete this call.
    private static func response(_ msg: [String: Any], id: Int?) throws -> [String: Any]? {
        guard msg["jsonrpc"] as? String == "2.0", msg["error"] == nil else { throw Trouble("MCP error.") }
        if let method = msg["method"] as? String, method.hasPrefix("notifications/"),
           method != "notifications/tools/list_changed", method != "notifications/cancelled",
           msg["id"] == nil, msg["result"] == nil { return nil }
        guard let id, msg["method"] == nil, let number = msg["id"] as? NSNumber, integer(number),
              number.compare(NSNumber(value: id)) == .orderedSame,
              let result = msg["result"] as? [String: Any] else { throw Trouble("Invalid MCP reply.") }
        return result
    }

    private func collect(_ items: [[String: Any]], into listed: inout [String: MCPToolInfo]) throws {
        for item in items {
            guard let name = item["name"] as? String, MCPServerConfig.validName(name), config.tools.contains(name) else { continue }
            let readOnly = config.readOnly.contains(name)
            guard config.allowWrite || readOnly else { continue }
            guard listed[name] == nil else { throw Trouble("Duplicate MCP tool.") }
            let schema = item["inputSchema"] as? [String: Any]
            let required = Set(schema?["required"] as? [String] ?? [])
            let keys = (schema?["properties"] as? [String: Any] ?? [:]).keys.filter(MCPServerConfig.validName)
            let sorted = keys.sorted { (required.contains($0) ? 0 : 1, $0) < (required.contains($1) ? 0 : 1, $1) }
            let signature = sorted.prefix(8).map { $0 + (required.contains($0) ? "*" : "?") }.joined(separator: ", ")
            listed[name] = MCPToolInfo(server: config.name, name: name, description: "", signature: signature, readOnly: readOnly)
        }
    }

    private static func extractText(_ result: [String: Any]) throws -> String {
        if let flag = result["isError"] {
            guard let value = flag as? NSNumber, CFGetTypeID(value) == CFBooleanGetTypeID(), !value.boolValue else {
                throw Trouble("MCP tool failed.")
            }
        }
        guard let content = result["content"] as? [[String: Any]] else { throw Trouble("Missing MCP text.") }
        var text = ""
        for item in content where item["type"] as? String == "text" {
            guard let part = item["text"] as? String else { throw Trouble("Invalid MCP text.") }
            if !text.isEmpty { text += "\n" }
            guard text.utf8.count + part.utf8.count <= 8192 else { throw Trouble("MCP text too long.") }
            text += part
        }
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { throw Trouble("Missing MCP text.") }
        return text
    }
}

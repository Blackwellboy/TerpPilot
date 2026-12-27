import Foundation

/// This file is a menu of programs a person can review in Settings. Reading
/// the file never authorizes starting a program, even if it says enabled.
public struct MCPServerConfig: Decodable, Equatable, Identifiable, Sendable {
    public var id: String { name }
    public var name: String
    public var enabled: Bool
    public var command: String
    public var args: [String]
    public var tools: [String]
    public var readOnly: [String]
    public var allowWrite: Bool

    public init(name: String, enabled: Bool = false, command: String, args: [String] = [],
                tools: [String], readOnly: [String] = [], allowWrite: Bool = false) {
        self.name = name
        self.enabled = enabled
        self.command = command
        self.args = args
        self.tools = tools
        self.readOnly = readOnly
        self.allowWrite = allowWrite
    }

    private enum Key: String, CodingKey, CaseIterable {
        case name, enabled, command, args, tools, readOnly, allowWrite
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Key.self)
        if c.contains(.enabled) { _ = try c.decode(Bool.self, forKey: .enabled) }
        name = try c.decode(String.self, forKey: .name)
        enabled = false
        command = try c.decode(String.self, forKey: .command)
        args = c.contains(.args) ? try c.decode([String].self, forKey: .args) : []
        tools = try c.decode([String].self, forKey: .tools)
        readOnly = c.contains(.readOnly) ? try c.decode([String].self, forKey: .readOnly) : []
        allowWrite = c.contains(.allowWrite) ? try c.decode(Bool.self, forKey: .allowWrite) : false
        guard valid else { throw Trouble("Check the command and allowed tools in mcp.json.") }
    }

    /// Server and tool names use the same short ASCII identifiers from discovery to approval.
    static func validName(_ name: String) -> Bool {
        !name.hasPrefix("-") && !name.hasPrefix(".") && (1...64).contains(name.utf8.count) && name.utf8.allSatisfy {
            switch $0 {
            case 65...90, 97...122, 48...57, 45, 46, 95: true
            default: false
            }
        }
    }

    private static func visible(_ s: String) -> Bool {
        !s.unicodeScalars.contains {
            $0.properties.isDefaultIgnorableCodePoint || CharacterSet.controlCharacters.contains($0) ||
            CharacterSet.newlines.contains($0)
        }
    }

    var valid: Bool {
        guard Self.validName(name), command.hasPrefix("/"), !command.hasPrefix("//"),
              command.utf8.count <= 1024, Self.visible(command),
              args.count <= 32, args.allSatisfy(Self.visible), args.reduce(0, { $0 + $1.utf8.count }) <= 4096,
              (1...20).contains(tools.count), tools.allSatisfy(Self.validName),
              // Swift Set compares canonically equivalent strings as equal (e.g. K and K).
              // Validate both lists before checking that grants belong to the allowlist.
              readOnly.allSatisfy(Self.validName),
              Set(tools).count == tools.count, Set(readOnly).count == readOnly.count,
              Set(readOnly).isSubset(of: Set(tools)) else { return false }
        return allowWrite || !readOnly.isEmpty
    }

    static func validList(_ list: [Self]) -> Bool {
        list.count <= 12 && Set(list.map(\.name)).count == list.count && list.allSatisfy(\.valid)
    }

    public static func load(from url: URL) throws -> [Self] {
        let bad = Trouble("Check the format and allowed tools in mcp.json.")
        guard url.isFileURL else { throw bad }
        let values = try url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey])
        guard values.isRegularFile == true, values.isSymbolicLink != true else { throw bad }
        let file = try FileHandle(forReadingFrom: url)
        defer { try? file.close() }
        // Unknown keys can be misspelled policy or secrets copied from
        // another app. Never accept them or look up an environment by name.
        let keys = Set(Key.allCases.map(\.rawValue))
        guard let data = try file.read(upToCount: 65_537), data.count <= 65_536,
              let items = try JSONSerialization.jsonObject(with: data) as? [[String: Any]],
              items.allSatisfy({ keys.isSuperset(of: $0.keys) }) else { throw bad }
        let servers = try JSONDecoder().decode([Self].self, from: data)
        guard validList(servers) else { throw bad }
        return servers
    }
}

/// The ID is fresh for every discovery. Two programs advertising tools with
/// the same name are not interchangeable while an approval is on screen.
public struct MCPToolInfo: Equatable, Sendable {
    public let id = UUID()
    public let server: String
    public let name: String
    public let description: String
    public let signature: String
    public let readOnly: Bool

    public init(server: String, name: String, description: String, signature: String, readOnly: Bool) {
        self.server = server
        self.name = name
        self.description = description
        self.signature = signature
        self.readOnly = readOnly
    }

    /// Quote dotted components so work.notes/add and work/notes.add never look alike.
    static func label(server: String, tool: String) -> String? {
        guard MCPServerConfig.validName(server), MCPServerConfig.validName(tool) else { return nil }
        func part(_ name: String) -> String { name.contains(".") ? name.json : name }
        return "\(part(server)).\(part(tool))"
    }

    public var promptLine: String {
        guard let label = Self.label(server: server, tool: name) else { return "" }
        return "- \(label) (server \(server.json), tool \(name.json), inputs \(signature.json)) [asks]"
    }
}

public protocol MCPHost: AnyObject, Sendable {
    func catalog() -> [MCPToolInfo]
    func call(_ tool: MCPToolInfo, args: Data) async throws -> String
}

/// Settings owns enablement. Discovery may finish in any order, and a
/// response for a retired connection can never re-enable its names.
public final class MCPHub: MCPHost, @unchecked Sendable {
    private struct Entry {
        let config: MCPServerConfig
        let connection: MCPConnection
        var tools: [MCPToolInfo] = []
    }

    private let lock = NSLock()
    private var entries: [String: Entry] = [:]
    private var statuses: [String: String] = [:]
    private var closed = false
    private var changed: (@Sendable () -> Void)?
    public var onChange: (@Sendable () -> Void)? {
        get { lock.withLock { changed } }
        set { lock.withLock { changed = newValue } }
    }

    public init() {}

    public func catalog() -> [MCPToolInfo] {
        lock.withLock { entries.keys.sorted().flatMap { entries[$0]?.tools ?? [] } }
    }

    public func status() -> [String: String] { lock.withLock { statuses } }

    public func update(_ configs: [MCPServerConfig]) {
        let list = MCPServerConfig.validList(configs) ? configs : []
        var start: [Entry] = []
        var retired: [MCPConnection] = []
        lock.withLock {
            guard !closed else { return }
            let keep = Set(list.map(\.name))
            for name in Array(entries.keys) {
                guard let old = entries[name], !list.contains(old.config) else { continue }
                retired.append(old.connection)
                entries[name] = nil
            }
            statuses = statuses.filter { keep.contains($0.key) }
            for config in list {
                guard config.enabled else { statuses[config.name] = "Off"; continue }
                guard entries[config.name] == nil else { continue }
                let entry = Entry(config: config, connection: MCPConnection(config: config))
                entries[config.name] = entry
                statuses[config.name] = "Starting…"
                start.append(entry)
            }
        }
        for connection in retired { connection.killNow() }
        for entry in start {
            Task.detached(priority: .utility) { [weak self] in
                let result = await entry.connection.refresh()
                self?.publish(entry, tools: result.tools, status: result.status)
            }
        }
    }

    private func publish(_ entry: Entry, tools: [MCPToolInfo], status: String) {
        let name = entry.config.name
        let current = lock.withLock {
            guard entries[name]?.connection === entry.connection else { return false }
            entries[name]?.tools = tools
            statuses[name] = status
            return true
        }
        if current { onChange?() }
    }

    public func call(_ tool: MCPToolInfo, args: Data) async throws -> String {
        try Task.checkCancellation()
        guard let entry = lock.withLock({ entries[tool.server] }), entry.tools.contains(tool) else {
            throw Trouble("The approved tool is no longer available.")
        }
        do {
            let answer = try await entry.connection.call(tool: tool.name, argsData: args)
            try Task.checkCancellation()
            guard lock.withLock({ entries[tool.server]?.connection === entry.connection }) else {
                throw CancellationError()
            }
            return answer
        } catch {
            // No reconnect or replay. Keep the failed entry visible until
            // the owner explicitly turns it off and starts it again.
            entry.connection.killNow()
            publish(entry, tools: [], status: "Stopped")
            throw error
        }
    }

    public func closeAll() {
        let all = lock.withLock {
            closed = true
            let all = entries.values.map(\.connection)
            for name in entries.keys { statuses[name] = "Stopped" }
            entries.removeAll()
            return all
        }
        for connection in all { connection.killNow() }
    }

    deinit { closeAll() }
}

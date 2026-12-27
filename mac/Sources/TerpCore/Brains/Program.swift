import Foundation

/// A program this app starts and talks to line by line.
final class Program: @unchecked Sendable {
    private let p = Process(), into = Pipe(), out = Pipe(), err = Pipe()
    private let lock = NSLock()
    private var buffer = Data(), waiting: [CheckedContinuation<String?, Never>] = [], ready: [String] = [], over = false, trouble = Data()
    private var stdoutClosed = false, stderrClosed = false, oversized = false

    private let heard: (@Sendable (String) -> Void)?

    /// Only the explicitly enabled, absolute MCP command. No inherited environment,
    /// PATH additions, stderr capture or unbounded background line buffering.
    init(isolated exe: URL, args: [String]) throws {
        heard = nil
        guard exe.isFileURL, FileManager.default.isExecutableFile(atPath: exe.path) else { throw Down("Cannot start MCP.") }
        p.executableURL = exe
        p.arguments = args
        p.environment = [:]
        p.currentDirectoryURL = FileManager.default.temporaryDirectory
        p.standardInput = into; p.standardOutput = out; p.standardError = FileHandle.nullDevice
        let input = into.fileHandleForWriting.fileDescriptor
        let output = out.fileHandleForReading.fileDescriptor
        guard fcntl(input, F_SETNOSIGPIPE, 1) == 0, fcntl(input, F_SETFL, O_NONBLOCK) == 0,
              fcntl(output, F_SETFL, O_NONBLOCK) == 0 else { throw Down("Cannot open MCP pipes.") }
        try p.run()
    }

    /// The isolated connection polls these nonblocking descriptors only while
    /// awaiting a reply. A full pipe must not prevent Stop or a timeout.
    func writeAvailable(_ data: Data, from offset: Int) throws -> Int {
        let fd = into.fileHandleForWriting.fileDescriptor
        let n = data.withUnsafeBytes { bytes in
            Darwin.write(fd, bytes.baseAddress!.advanced(by: offset), bytes.count - offset)
        }
        if n < 0 && (errno == EAGAIN || errno == EINTR) { return 0 }
        guard n > 0 else { throw Down("MCP input closed.") }
        return n
    }

    func readAvailable() throws -> Data {
        let fd = out.fileHandleForReading.fileDescriptor
        var chunk = Data(count: 8192)
        let n = chunk.withUnsafeMutableBytes { bytes in Darwin.read(fd, bytes.baseAddress!, bytes.count) }
        if n < 0 && (errno == EAGAIN || errno == EINTR) { return Data() }
        guard n > 0 else { throw Down("MCP output closed.") }
        chunk.count = n
        return chunk
    }

    /// `heard` gets every line as it comes, `gone` is told once when the program has ended.
    init(_ exe: URL, _ args: [String], drop: [String] = [], add: [String: String] = [:], at folder: URL? = nil, statusOutput: Bool = false, heard: (@Sendable (String) -> Void)? = nil, gone: (@Sendable () -> Void)? = nil) throws {
        self.heard = heard
        p.executableURL = exe
        p.arguments = args
        var env = ProcessInfo.processInfo.environment.filter { !drop.contains($0.key) }
        // An app opened from the Finder has a bare PATH, and these programs start helpers of their own.
        env["PATH"] = ([exe.deletingLastPathComponent().path] + Program.places + [env["PATH"] ?? "/usr/bin:/bin"]).joined(separator: ":")
        p.environment = env.merging(add) { $1 }
        p.currentDirectoryURL = folder ?? FileManager.default.temporaryDirectory
        p.standardInput = into; p.standardOutput = out; p.standardError = err
        out.fileHandleForReading.readabilityHandler = { [weak self] h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil }
            if statusOutput { self?.collectStatus(d, error: false) }
            else if d.isEmpty { self?.ended() } else { self?.got(d) }
        }
        err.fileHandleForReading.readabilityHandler = { [weak self] h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil }
            if statusOutput { self?.collectStatus(d, error: true) }
            else if !d.isEmpty { self?.lock.withLock { if (self?.trouble.count ?? 0) < 20000 { self?.trouble.append(d) } } }
        }
        _ = fcntl(into.fileHandleForWriting.fileDescriptor, F_SETNOSIGPIPE, 1)          // writing to a program that is gone is an error, not the end of this app
        p.terminationHandler = { [weak self] _ in gone?(); DispatchQueue.global().asyncAfter(deadline: .now() + 1) { self?.ended() } }         // after its last words
        try p.run()
    }

    static let places: [String] = {
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        return ["\(home)/.local/bin", "/opt/homebrew/bin", "/usr/local/bin", "\(home)/.claude/local", "\(home)/.npm-global/bin", "\(home)/.bun/bin", "\(home)/.volta/bin"]
    }()
    /// Where a command line program is installed, if it is.
    static func find(_ name: String) -> URL? {
        let env = (ProcessInfo.processInfo.environment["PATH"] ?? "").split(separator: ":").map(String.init)
        let paths = (places + env).map { URL(fileURLWithPath: $0).appendingPathComponent(name) }
        if let executable = paths.first(where: runnable) { return executable }
        guard name == "codex" else { return nil }
        return desktopCodex(in: FileManager.default.urls(for: .applicationDirectory, in: [.localDomainMask, .userDomainMask]))
    }

    private static func runnable(_ url: URL) -> Bool {
        var folder: ObjCBool = false
        return FileManager.default.fileExists(atPath: url.path, isDirectory: &folder) &&
            !folder.boolValue && FileManager.default.isExecutableFile(atPath: url.path)
    }

    /// ChatGPT ships a signed helper even when the user never installed a shell command.
    /// Use its own account protocol. No access to browser or desktop session storage.
    static func desktopCodex(in folders: [URL]) -> URL? {
        let paths = [
            "ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex",
            "Codex.app/Contents/Resources/codex"
        ]
        return folders.flatMap { root in paths.map { root.appendingPathComponent($0) } }.first(where: runnable)
    }

    /// The `claude` program: installed for the Terminal, or else the copy that the Claude app brings along.
    static func claude() -> URL? {
        find("claude") ?? newest(in: FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/Claude/claude-code"))
    }
    /// The app keeps it in VERSION/SOMETHING/claude.app, and older ones in VERSION/claude.app.
    static func newest(in folder: URL) -> URL? {
        func inside(_ u: URL) -> [URL] { ((try? FileManager.default.contentsOfDirectory(at: u, includingPropertiesForKeys: nil)) ?? []).sorted { $0.path < $1.path } }
        let versions = inside(folder).filter { $0.lastPathComponent.first?.isNumber == true }.sorted { $0.lastPathComponent.compare($1.lastPathComponent, options: .numeric) == .orderedDescending }
        return versions.lazy.flatMap { [$0] + inside($0) }.map { $0.appendingPathComponent("claude.app/Contents/MacOS/claude") }.first { FileManager.default.isExecutableFile(atPath: $0.path) }
    }
    /// A short status reply can be on either pipe, without a newline. Never interpret a truncated reply.
    private func collectStatus(_ data: Data, error: Bool) {
        let done = lock.withLock {
            if data.isEmpty {
                if error { stderrClosed = true } else { stdoutClosed = true }
            } else if data.count > 20_000 - buffer.count - trouble.count {
                oversized = true
            } else if !oversized {
                if error { trouble.append(data) } else { buffer.append(data) }
            }
            return oversized || (stdoutClosed && stderrClosed)
        }
        if done { ended() }
    }

    /// Runs it to its end: whether it was content, and what it wrote. Nothing if it could not start or took too long.
    static func once(_ exe: URL, _ args: [String], drop: [String] = [], seconds: Double, statusOutput: Bool = false) async -> (ok: Bool, said: String)? {
        let began = ContinuousClock.now
        guard let p = try? Program(exe, args, drop: drop, statusOutput: statusOutput) else { return nil }
        let late = Task { try await Task.sleep(for: .seconds(seconds)); p.kill() }
        defer { late.cancel() }
        var said: [String] = []
        while let l = await p.line() { said.append(l) }
        if statusOutput, !p.lock.withLock({ p.stdoutClosed && p.stderrClosed && !p.oversized }) { p.kill(); return nil }
        for _ in 0..<150 where p.running { try? await Task.sleep(for: .milliseconds(20)) }         // it closed its mouth, now it goes
        guard !p.running else { p.kill(); return nil }
        guard p.p.terminationReason == .exit else { return nil }         // it was ended
        if statusOutput {
            guard !Task.isCancelled, ContinuousClock.now - began < .seconds(seconds) else { return nil }
            return p.lock.withLock {
                guard let stdout = String(data: p.buffer, encoding: .utf8), let stderr = String(data: p.trouble, encoding: .utf8) else { return nil }
                return (p.p.terminationStatus == 0, stdout + "\n" + stderr)
            }
        }
        // A status command can write a JSON object without a final newline.
        let tail = p.lock.withLock { String(decoding: p.buffer, as: UTF8.self) }
        if !tail.isEmpty { said.append(tail) }
        return (p.p.terminationStatus == 0, said.joined(separator: "\n"))
    }

    private func got(_ d: Data) {
        lock.lock()
        buffer.append(d)
        while let i = buffer.firstIndex(of: 10) {
            let l = String(decoding: buffer[buffer.startIndex..<i], as: UTF8.self)
            heard?(l); ready.append(l)
            buffer = Data(buffer[(i + 1)...])
        }
        var wake: [(CheckedContinuation<String?, Never>, String)] = []
        while !waiting.isEmpty, !ready.isEmpty { wake.append((waiting.removeFirst(), ready.removeFirst())) }
        lock.unlock()
        wake.forEach { $0.0.resume(returning: $0.1) }
    }
    private func ended() {
        lock.lock(); over = true; let w = waiting; waiting = []; lock.unlock()
        w.forEach { $0.resume(returning: nil) }
    }

    /// The next line, or nothing once the program is gone.
    func line() async -> String? {
        await withCheckedContinuation { c in
            lock.lock()
            if !ready.isEmpty { let l = ready.removeFirst(); lock.unlock(); c.resume(returning: l) }
            else if over { lock.unlock(); c.resume(returning: nil) }
            else { waiting.append(c); lock.unlock() }
        }
    }
    func json() async throws -> [String: Any] {
        while let l = await line() {
            if let o = try? JSONSerialization.jsonObject(with: Data(l.utf8)) as? [String: Any] { return o }
        }
        throw Down("The program stopped before sending a complete reply.")
    }
    func send(_ o: [String: Any]) throws {
        guard p.isRunning else { throw Down("It is not running.") }
        try into.fileHandleForWriting.write(contentsOf: JSONSerialization.data(withJSONObject: o, options: .withoutEscapingSlashes) + [10])
    }
    var said: String { lock.withLock { String(decoding: trouble, as: UTF8.self) } }
    var running: Bool { p.isRunning }
    /// Whoever still waits for a line hears that there will be none, also if a helper of it keeps the pipe open.
    func kill() {
        ended()
        guard p.isRunning else { return }
        p.terminate()
        let p = p
        DispatchQueue.global().asyncAfter(deadline: .now() + 2) { if p.isRunning { Darwin.kill(p.processIdentifier, SIGKILL) } }
    }
    deinit { kill() }
}

/// How the user signs in to a program that brings a plan of theirs. It opens its own page in the browser; Terp sees neither password nor key.
public struct Login: Sendable {
    let find: @Sendable () -> URL?, check: [String], start: [String], drop: @Sendable () -> [String]
    var interpret: @Sendable (Bool, String) -> Doctor.Sign = { ok, _ in ok ? .yes : .no }
    public var installed: Bool { find() != nil }
    public func status() async -> Doctor.Sign {
        guard let exe = find(), let result = await Program.once(exe, check, drop: drop(), seconds: 15) else { return .unknown }
        return interpret(result.ok, result.said)
    }
    public func signedIn() async -> Bool { await status() == .yes }
    /// Waits until it is done in the browser, for five minutes at most.
    public func signInStatus() async -> Doctor.Sign {
        guard let exe = find() else { return .unknown }
        _ = await Program.once(exe, start, drop: drop(), seconds: 300)
        return await status()
    }
    public func signIn() async -> Bool { await signInStatus() == .yes }
}

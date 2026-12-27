import Foundation

/// An app with windows that is open now.
struct HealthApp: Equatable, Sendable { let pid: Int, name: String, path: String }

/// What the health knack asks this Mac. A test puts a stand-in in its place.
protocol HealthTools: Sendable {
    /// Is this the user's own Mac? Then practice touches nothing.
    var real: Bool { get }
    var me: Int { get }
    /// One of macOS's own small programs: how it ended, and what it printed.
    func run(_ path: String, _ args: [String], seconds: Double, stopped: () -> Bool) throws -> (code: Int, text: String)
    func apps() -> [HealthApp]
    /// Asks the app to quit, as its menu does. False if it is still open some seconds later.
    func quit(_ app: HealthApp, stopped: () -> Bool) throws -> Bool
    /// Free bytes, with what macOS clears by itself when room is needed.
    func room() -> Double?
    func hot() -> Bool
    /// The programs that have their sound on, or nothing if macOS does not say.
    func sounding() -> [Int]?
}

struct HealthHere: HealthTools {
    let real = true
    var me: Int { Int(ProcessInfo.processInfo.processIdentifier) }

    func run(_ path: String, _ args: [String], seconds: Double, stopped: () -> Bool) throws -> (code: Int, text: String) {
        #if canImport(AppKit)
        return try Self.start(path, args, seconds: seconds, stopped: stopped)
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }

    private final class Printed: @unchecked Sendable {
        private let lock = NSLock(); private var data = Data(), over = false
        func end(_ d: Data) { lock.withLock { data = d; over = true } }
        var text: String? { lock.withLock { over ? String(decoding: data, as: UTF8.self) : nil } }
    }
    static func start(_ path: String, _ args: [String], seconds: Double, stopped: () -> Bool) throws -> (code: Int, text: String) {
        let p = Process(), out = Pipe(), got = Printed()
        p.executableURL = URL(fileURLWithPath: path); p.arguments = args
        p.standardOutput = out; p.standardError = out; p.standardInput = FileHandle.nullDevice
        // The parsers read English. The printing tools take the language of the Mac unless SOFTWARE says that LANG counts.
        // Only the letters are UTF-8, or `ps` would write "Büro.app" in signs that fit no app.
        var env = ProcessInfo.processInfo.environment.filter { !$0.key.hasPrefix("LC_") }
        env["LANG"] = "C"; env["LC_CTYPE"] = "en_US.UTF-8"; env["SOFTWARE"] = "TerpPilot"
        p.environment = env
        do { try p.run() } catch { throw Trouble("macOS could not start \(URL(fileURLWithPath: path).lastPathComponent)") }
        // Read at once: a long list fills the pipe, and the program would wait for ever.
        // On a thread of its own: when all of the shared ones are busy, the answer would be there and nobody would fetch it.
        Thread.detachNewThread { got.end(out.fileHandleForReading.readDataToEndOfFile()) }
        let late = Date().addingTimeInterval(seconds)
        while true {
            if !p.isRunning, let text = got.text { return (Int(p.terminationStatus), text) }
            if stopped() { p.terminate(); throw Halt() }
            if Date() > late { p.terminate(); throw Trouble("macOS did not answer in time") }
            Thread.sleep(forTimeInterval: 0.01)
        }
    }

    #if canImport(AppKit)
    func apps() -> [HealthApp] { HealthMac.apps() }
    func quit(_ app: HealthApp, stopped: () -> Bool) throws -> Bool { try HealthMac.quit(app, stopped: stopped) }
    func room() -> Double? { HealthMac.room() }
    func hot() -> Bool { HealthMac.hot() }
    func sounding() -> [Int]? { HealthMac.sounding() }
    #else
    func apps() -> [HealthApp] { [] }
    func quit(_ app: HealthApp, stopped: () -> Bool) throws -> Bool { throw Trouble("that only works on a Mac") }
    func room() -> Double? { nil }
    func hot() -> Bool { false }
    func sounding() -> [Int]? { nil }
    #endif
}

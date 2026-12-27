import AppKit

/// The hands of `MusicKnack`: AppleScript in a process of its own, because macOS may ask the user first, and opening a search.
enum MusicMac {
    private final class Heard: @unchecked Sendable { var out = Data(), err = Data() }

    static func box(_ stopped: @escaping () -> Bool) -> MusicBox {
        MusicBox(
            running: { (app: MusicApp) -> Bool in !NSRunningApplication.runningApplications(withBundleIdentifier: app.bundle).isEmpty },
            installed: { (app: MusicApp) -> Bool in NSWorkspace.shared.urlForApplication(withBundleIdentifier: app.bundle) != nil },
            open: { (app: MusicApp, url: String?) throws -> Void in
                let args: [String] = url.map { ["-b", app.bundle, $0] } ?? ["-g", "-b", app.bundle]
                let done = try run("/usr/bin/open", args, 15, stopped)
                if done.status != 0 { throw Trouble("\(app.rawValue) could not be opened") }
            },
            script: { (app: MusicApp, script: String, args: [String]) throws -> String in
                let done = try run("/usr/bin/osascript", ["-e", script] + args, 40, stopped)
                if done.status != 0 { throw Trouble(MusicKnack.why(done.err, app)) }
                return done.out
            },
            wait: { (s: Double) -> Void in Thread.sleep(forTimeInterval: s) })
    }

    /// What it prints is read while it runs: a big library is more than a pipe holds, and it would wait for ever.
    private static func run(_ path: String, _ args: [String], _ limit: Double, _ stopped: () -> Bool) throws -> (status: Int32, out: String, err: String) {
        let p = Process(), out = Pipe(), err = Pipe(), heard = Heard(), group = DispatchGroup()
        p.executableURL = URL(fileURLWithPath: path); p.arguments = args
        p.standardInput = FileHandle.nullDevice; p.standardOutput = out; p.standardError = err
        try p.run()
        let one = out.fileHandleForReading, two = err.fileHandleForReading
        DispatchQueue.global().async(group: group) { heard.out = one.readDataToEndOfFile() }
        DispatchQueue.global().async(group: group) { heard.err = two.readDataToEndOfFile() }
        let end = Date().addingTimeInterval(limit)
        while p.isRunning {
            if stopped() { p.terminate(); throw Halt() }
            if Date() > end { p.terminate(); throw Trouble("the player did not answer. If macOS asks whether TerpPilot may control it, allow that and say it again") }
            Thread.sleep(forTimeInterval: 0.02)
        }
        guard group.wait(timeout: .now() + 3) == .success else { throw Trouble("the player did not answer") }
        return (p.terminationStatus, String(decoding: heard.out, as: UTF8.self), String(decoding: heard.err, as: UTF8.self))
    }
}

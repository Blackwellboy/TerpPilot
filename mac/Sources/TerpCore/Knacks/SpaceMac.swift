import AppKit

/// The Trash, the free room, and which files are open: what only macOS knows.
enum SpaceMac {
    static func trash(_ u: URL) throws -> URL {
        var to: NSURL?
        try FileManager.default.trashItem(at: u, resultingItemURL: &to)
        guard let out = to as URL? else { throw Unsure("move \(u.lastPathComponent) to the Trash") }
        return out
    }
    /// As the Finder counts it, with what macOS clears by itself when it is needed.
    static func free(_ u: URL) -> Int64? {
        let v: URLResourceValues? = try? u.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey])
        return v?.volumeAvailableCapacityForImportantUsage
    }
    /// Those that a program has open, and disk images that are mounted.
    static func busy(_ paths: [String]) throws -> Set<String> {
        let open: Data = try run("/usr/sbin/lsof", ["-w", "-n", "-P", "-F", "i", "--"] + paths)
        let images: Data = try run("/usr/bin/hdiutil", ["info", "-plist"])
        return SpaceBusy.open(String(decoding: open, as: UTF8.self), paths).union(SpaceBusy.mounted(images, paths))
    }
    private static func run(_ exe: String, _ args: [String]) throws -> Data {
        let p = Process(), out = Pipe()
        p.executableURL = URL(fileURLWithPath: exe); p.arguments = args
        p.standardOutput = out; p.standardError = FileHandle.nullDevice; p.standardInput = FileHandle.nullDevice
        do { try p.run() } catch { throw Trouble("I could not see which files are open, so I moved nothing") }
        DispatchQueue.global().asyncAfter(deadline: .now() + 8) { if p.isRunning { p.terminate() } }
        let d: Data = out.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        // lsof ends with 1 when some of the files are not open. Only being cut off means that nobody knows.
        guard p.terminationReason == .exit else { throw Trouble("I could not see in time which files are open, so I moved nothing") }
        return d
    }
}

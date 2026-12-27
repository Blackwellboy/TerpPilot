import AppKit

/// The few things `FilesKnack` needs macOS for.
enum FilesMac {
    static let hand: FilesHand = {
        let fm = FileManager.default, home = fm.homeDirectoryForCurrentUser
        return FilesHand(
            home: home, downloads: fm.urls(for: .downloadsDirectory, in: .userDomainMask).first ?? home.appendingPathComponent("Downloads"),
            front: { NSWorkspace.shared.frontmostApplication?.bundleIdentifier ?? "" },
            selected: { try selected($0) }, place: { try place($0) },
            open: { NSWorkspace.shared.open(URL(fileURLWithPath: $0)) },
            reveal: { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: $0)]) },
            package: { NSWorkspace.shared.isFilePackage(atPath: $0) },
            odd: { odd($0) }, added: { added($0) }, shots: { shots() },
            isShot: { marked($0, "com.apple.metadata:kMDItemIsScreenCapture") },
            trash: { try trash($0) }, untrash: { try untrash($0, $1) },
            clip: { text in NSPasteboard.general.clearContents(); return NSPasteboard.general.setString(text, forType: .string) },
            disks: { disks() },
            eject: { try NSWorkspace.shared.unmountAndEjectDevice(at: URL(fileURLWithPath: $0, isDirectory: true)) },
            zip: { try zip($0, $1, $2) })
    }()

    // The scripts never change. Addresses come back instead of paths, because a name can have a line break in it.
    private static let selection = """
    tell application "Finder"
        set picked to selection
        if (count of picked) > 300 then return "many"
        set out to ""
        repeat with one in picked
            set out to out & (URL of one) & linefeed
        end repeat
        return out
    end tell
    """
    private static let folder = "tell application \"Finder\" to return POSIX path of (insertion location as alias)"
    /// The two paths are handed over beside it, never as a part of it.
    private static let back = """
    on run argv
        set what to (POSIX file (item 1 of argv)) as alias
        set there to (POSIX file (item 2 of argv)) as alias
        tell application "Finder" to move what to there
    end run
    """
    private static let refused = "the Finder did not answer. Allow TerpPilot to control the Finder in System Settings, Privacy & Security, Automation"

    private static func selected(_ stopped: @escaping () -> Bool) throws -> [String] {
        let out = try tool("/usr/bin/osascript", ["-e", selection], seconds: 12, or: refused, stopped)
        if out.trimmingCharacters(in: .whitespacesAndNewlines) == "many" { throw Trouble("more than 300 things are selected, which is too much for me") }
        let lines: [String] = out.split(separator: "\n").map(String.init)
        let paths: [String] = lines.compactMap { URL(string: $0) }.filter(\.isFileURL).map { $0.standardizedFileURL.path }
        guard paths.count == lines.count else { throw Trouble("I can't get at everything that is selected") }
        return paths
    }
    private static func place(_ stopped: @escaping () -> Bool) throws -> String {
        var p = try tool("/usr/bin/osascript", ["-e", folder], seconds: 12, or: refused, stopped)
        if p.hasSuffix("\n") { p.removeLast() }
        while p.count > 1, p.hasSuffix("/") { p.removeLast() }
        return p
    }

    private static func marked(_ path: String, _ name: String) -> Bool { getxattr(path, name, nil, 0, 0, XATTR_NOFOLLOW) >= 0 }
    private static func odd(_ path: String) -> Bool {
        let v = try? URL(fileURLWithPath: path).resourceValues(forKeys: [.isAliasFileKey])
        return v?.isAliasFile ?? true || marked(path, "com.apple.LaunchServices.OpenWith")
    }
    private static func added(_ path: String) -> Date? {
        let v = try? URL(fileURLWithPath: path).resourceValues(forKeys: [.addedToDirectoryDateKey])
        return v?.addedToDirectoryDate
    }
    private static func shots() -> URL? {
        guard let p = UserDefaults(suiteName: "com.apple.screencapture")?.string(forKey: "location"), !p.isEmpty else { return nil }
        return URL(fileURLWithPath: (p as NSString).expandingTildeInPath, isDirectory: true)
    }

    private static func trash(_ path: String) throws -> String {
        var to: NSURL?
        try FileManager.default.trashItem(at: URL(fileURLWithPath: path), resultingItemURL: &to)
        return to?.path ?? ""
    }
    private static func untrash(_ from: String, _ to: String) throws {
        guard !from.isEmpty else { throw Trouble("macOS did not say where in the Trash it is. Take it out by hand") }
        if (try? FileManager.default.moveItem(atPath: from, toPath: to)) != nil { return }
        // macOS guards the Trash. The Finder may always reach into it.
        let dir = (to as NSString).deletingLastPathComponent, middle = dir + "/" + (from as NSString).lastPathComponent
        try FilesKnack.free(middle)
        _ = try tool("/usr/bin/osascript", ["-e", back, from, dir], seconds: 12, or: "it could not be taken out of the Trash. Take it out by hand", { false })
        if middle != to { try FilesKnack.move(middle, to) }
    }

    private static func disks() -> [(name: String, path: String)] {
        let keys: [URLResourceKey] = [.volumeNameKey, .volumeIsEjectableKey, .volumeIsRemovableKey, .volumeIsInternalKey, .volumeIsLocalKey]
        let all: [URL] = FileManager.default.mountedVolumeURLs(includingResourceValuesForKeys: keys, options: [.skipHiddenVolumes]) ?? []
        return all.compactMap { (u: URL) -> (name: String, path: String)? in
            guard u.path.hasPrefix("/Volumes/"), let v = try? u.resourceValues(forKeys: Set(keys)), v.volumeIsLocal == true else { return nil }
            let loose: Bool = v.volumeIsEjectable == true || v.volumeIsRemovable == true || v.volumeIsInternal == false
            return loose ? (name: v.volumeName ?? u.lastPathComponent, path: u.path) : nil
        }
    }

    /// One thing the way the Finder does it, several with zip. Names begin with "./", so none of them is taken for an option.
    private static func zip(_ all: [String], _ to: String, _ stopped: @escaping () -> Bool) throws {
        guard let first = all.first else { return }
        let failed = "the zip could not be made"
        if all.count == 1 { _ = try tool("/usr/bin/ditto", ["-c", "-k", "--sequesterRsrc", "--keepParent", first, to], seconds: 90, or: failed, stopped); return }
        let names: [String] = all.map { "./" + ($0 as NSString).lastPathComponent }
        _ = try tool("/usr/bin/zip", ["-r", "-y", "-q", to] + names, in: (first as NSString).deletingLastPathComponent, seconds: 90, or: failed, stopped)
    }

    private final class Got: @unchecked Sendable { var data = Data() }
    /// One of macOS's own small programs.
    private static func tool(_ path: String, _ args: [String], in dir: String? = nil, seconds: Double, or why: String, _ stopped: () -> Bool) throws -> String {
        let p = Process(), out = Pipe(), got = Got(), read = DispatchSemaphore(value: 0)
        p.executableURL = URL(fileURLWithPath: path); p.arguments = args
        if let dir { p.currentDirectoryURL = URL(fileURLWithPath: dir, isDirectory: true) }
        p.standardOutput = out; p.standardError = FileHandle.nullDevice; p.standardInput = FileHandle.nullDevice
        do { try p.run() } catch { throw Trouble(why) }
        DispatchQueue.global().async { got.data = out.fileHandleForReading.readDataToEndOfFile(); read.signal() }
        let late = Date().addingTimeInterval(seconds)
        while p.isRunning {
            if stopped() { p.terminate(); throw Halt() }
            if Date() > late { p.terminate(); throw Trouble(why) }
            Thread.sleep(forTimeInterval: 0.02)
        }
        guard read.wait(timeout: .now() + 2) == .success, p.terminationStatus == 0 else { throw Trouble(why) }
        return String(decoding: got.data, as: UTF8.self)
    }
}

import Foundation

/// Where in System Settings an app is allowed to press buttons in other apps. macOS has renamed that page twice.
public enum HandsPane {
    static let old = "Accessibility", device = "Device Control and Data Access", split = "System & App Protection Override"
    /// macOS 27.0 gave the page a new name. 27.3 split it: "Accessibility" is for assistive programs only since then, and Terp belongs on the other one.
    static func name(_ major: Int, _ minor: Int) -> String { major < 27 ? old : major == 27 && minor < 3 ? device : split }
    public static let name: String = { let v = ProcessInfo.processInfo.operatingSystemVersion; return name(v.majorVersion, v.minorVersion) }()
    /// For the window.
    public static func path(_ pane: String = name) -> String { "System Settings › Privacy & Security › \(pane)" }
    /// For what is said.
    public static func place(_ pane: String = name) -> String { "System Settings, Privacy & Security, \(pane)" }

    public static func summary(_ reach: Trust.Reach, _ pane: String = name) -> String {
        switch reach {
        case .all: "Allowed"
        case .some: "Allowed in selected apps"
        case .none: "Needs permission in " + pane
        }
    }

    public static func blockedDictation(_ reach: Trust.Reach, _ pane: String = name) -> String {
        switch reach {
        case .some: "To dictate here, add this app under “Choose Apps” in " + place(pane)
        case .none: "Allow TerpPilot in " + place(pane)
        case .all: "I couldn't confirm access to this app. Click in the text box and try dictating again."
        }
    }

    public static func help(_ app: String, bundled: Bool, _ reach: Trust.Reach, _ pane: String = name) -> String {
        let what = "To read the buttons and text of the window in front, and press them."
        switch reach {
        case .all: return what
        case .some:
            let who = bundled ? app : "the terminal that started TerpPilot"
            return "macOS lets \(who) work in some apps only. In \(path(pane)), use “Choose Apps” to add another or “Override System Protections” for all apps."
        case .none: return "\(what) \(turnOn(app, bundled: bundled, pane))"
        }
    }
    /// Since 27.3 macOS does not ask any more, and puts no app into the list by itself.
    public static func turnOn(_ app: String, bundled: Bool, _ pane: String = name) -> String {
        guard bundled else { return "macOS checks the terminal that started TerpPilot in \(path(pane)). To give TerpPilot its own entry, build the app with ./build.sh and open it." }
        return pane == split ? "Add \(app) with + in \(path(pane))." : "Turn on \(app) in \(path(pane))."
    }
    /// A translocated URL identifies the temporary mount, not the user's download.
    /// Never try to reconstruct the original location from the bundle name.
    enum Installation {
        case translocated, readOnlyVolume
        private static let mount = Rule(#"/AppTranslocation/[^/]+/d/"#)

        init?(_ path: String, readOnly: Bool) {
            guard path.hasSuffix(".app") else { return nil }
            if Self.mount.has(path) { self = .translocated }
            else if readOnly && path.hasPrefix("/Volumes/") { self = .readOnlyVolume }
            else { return nil }
        }
        var seen: String {
            self == .translocated ? "macOS is running a temporary copy" : "This copy is on a read-only volume"
        }
        var fix: String {
            let source = self == .translocated ? "the original downloaded app" : "the app from that volume"
            return "Quit TerpPilot. In Finder, copy \(source) into Applications. Open that copy before granting access"
        }
    }

    /// An enabled switch can belong to another copy. Only the system check tells us about this process.
    public struct Recovery {
        public let app: URL?
        public let hint: String?
        public let prompt: Bool
        public let install: String?
        public var label: String { install != nil ? "Open Applications" : prompt ? "Allow" : "Open Settings" }

        public init(_ bundle: URL, named appName: String, reach: Trust.Reach, asked: Bool, pane: String = HandsPane.name, readOnly: Bool = false) {
            let issue = Installation(bundle.path, readOnly: readOnly)
            install = reach == .all ? nil : issue.map { "\($0.seen). \($0.fix)." }
            let bundled = bundle.pathExtension == "app" && issue == nil
            app = bundled && reach != .all ? bundle : nil
            hint = bundled && reach == .none ? HandsPane.hint(appName, pane) : nil
            prompt = bundled && reach == .none && !asked && pane != HandsPane.split
        }
    }

    public static func hint(_ app: String, _ pane: String = name) -> String {
        let first = pane == split ? "Press + and pick “Choose Apps” for selected apps." : "If \(app) is not in the list, add it with +."
        return "\(first) Already on? Quit and reopen this copy. Still blocked? Remove the old entry (−), add this copy (+) and reopen it."
    }
}

import ApplicationServices

/// What macOS lets Terp work in. Since 27.3 that may be some apps only, and `AXIsProcessTrusted` says yes as soon as it is one: in all others nothing can be read, and keys go nowhere without a word.
public enum Trust {
    public enum Reach: Sendable { case none, some, all }

    // Looked up by name, so that it still builds with Xcode 26. Not there: this macOS does not tell apps apart.
    static func constant(_ name: String) -> String? { dlsym(UnsafeMutableRawPointer(bitPattern: -2), name)?.assumingMemoryBound(to: CFString?.self).pointee as String? }
    private static let target = constant("kAXTrustedCheckOptionTargetBundleIdentifier"), every = constant("kAXTrustedCheckTargetAllApplications")
    /// Nothing is shown to the user. Nil: this macOS cannot say.
    private static func ask(_ bundle: String?) -> Bool? {
        guard let target, let bundle, !bundle.isEmpty else { return nil }
        return AXIsProcessTrustedWithOptions([target: bundle] as CFDictionary)
    }
    static func reach(any: Bool, all: Bool?) -> Reach { !any ? .none : all ?? true ? .all : .some }

    public static var reach: Reach { reach(any: AXIsProcessTrusted(), all: ask(every)) }
    public static func covers(_ bundle: String) -> Bool { AXIsProcessTrusted() && ask(bundle) ?? true }

    /// Why Terp cannot work there, or nil if macOS is not the reason.
    static func why(_ app: String, _ bundle: String) -> String? { covers(bundle) ? nil : why(app, any: AXIsProcessTrusted()) }
    static func checkInput(ownWindow: Bool, denial: @autoclosure () -> String?) throws {
        if !ownWindow, let reason = denial() { throw Trouble(reason) }
    }
    static func why(_ app: String, any: Bool, _ pane: String = HandsPane.name) -> String {
        let place = HandsPane.place(pane)
        if any {
            let how = pane == HandsPane.split ? "Use “Choose Apps”" : "You can change that"
            return "macOS lets Terp work in some apps only, and \(app.isEmpty ? "this one" : app) is not one of them. \(how) in \(place)"
        }
        let who = Bundle.main.bundleURL.pathExtension == "app" ? "TerpPilot" : "the terminal that started TerpPilot"
        let how = pane == HandsPane.split ? "Add \(who) with +" : "Turn it on"
        return "macOS does not let Terp work in \(app.isEmpty ? "other apps" : app) yet. \(how) in \(place)"
    }
}

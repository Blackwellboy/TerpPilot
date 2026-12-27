import AppKit

enum AppsMac {
    /// A page in the browser, or a search in the App Store.
    static func open(_ url: String) -> Bool { URL(string: url).map { NSWorkspace.shared.open($0) } ?? false }
}

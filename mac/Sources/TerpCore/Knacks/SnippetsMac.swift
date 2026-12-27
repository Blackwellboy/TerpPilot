import AppKit

/// The clipboard itself.
enum SnippetsMac {
    static func clip() throws -> Clip {
        let board = NSPasteboard.general, count = board.changeCount
        var types: [String] = (board.types ?? []).map(\.rawValue)
        for item in board.pasteboardItems ?? [] { types += item.types.map(\.rawValue) }
        if types.isEmpty { return Clip() }
        // The marks are looked at first, so that a password is never fetched.
        let source: String = types.contains("org.nspasteboard.source") ? board.string(forType: NSPasteboard.PasteboardType("org.nspasteboard.source")) ?? "" : ""
        if SnippetsKnack.isSecret(types, source: source) { return Clip(secret: true) }
        var out = Clip(other: true)
        out.picture = types.contains(NSPasteboard.PasteboardType.png.rawValue) || types.contains(NSPasteboard.PasteboardType.tiff.rawValue)
        if types.contains(NSPasteboard.PasteboardType.fileURL.rawValue) {
            let options: [NSPasteboard.ReadingOptionKey: Any] = [.urlReadingFileURLsOnly: true]
            let urls = board.readObjects(forClasses: [NSURL.self], options: options) as? [URL] ?? []
            out.files = urls.map(\.lastPathComponent)
        }
        if out.files.isEmpty, types.contains(NSPasteboard.PasteboardType.string.rawValue) {
            guard let t = board.string(forType: .string) else { throw Trouble("macOS did not let me read the clipboard. Allow TerpPilot to paste from other apps in System Settings, under Privacy & Security") }
            out.text = t
        }
        guard board.changeCount == count else { throw Trouble("the clipboard changed just now. Say it again") }
        return out
    }
    static func clear() throws {
        let board = NSPasteboard.general
        board.clearContents()
        guard (board.types ?? []).isEmpty else { throw Trouble("something was put on the clipboard again right away") }
    }
}

import AppKit
import Foundation

enum BrowsingMac {
    /// Puts it on the clipboard and reads it back. Gives the way to what was there before, or nothing if it did not take.
    static func copy(_ text: String) -> (() throws -> Void)? {
        let board = NSPasteboard.general
        // What a password manager put there is marked, and is not kept here.
        let hidden = board.types?.contains(NSPasteboard.PasteboardType("org.nspasteboard.ConcealedType")) ?? false
        let old: String? = hidden ? nil : board.string(forType: .string)
        board.clearContents()
        guard board.setString(text, forType: .string), board.string(forType: .string) == text else { return nil }
        return {
            guard board.string(forType: .string) == text else { throw Trouble("something else was copied since then") }
            guard let old else { throw Trouble("what was on the clipboard before was not text that I keep") }
            board.clearContents(); board.setString(old, forType: .string)
        }
    }
}

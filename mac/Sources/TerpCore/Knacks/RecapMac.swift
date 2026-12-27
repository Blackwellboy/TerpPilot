import AppKit
import Foundation

enum RecapMac {
    /// What was on the clipboard before is not looked at: it may be a password.
    static func copy(_ text: String) throws {
        let board = NSPasteboard.general
        board.clearContents()
        guard board.setString(text, forType: .string), board.string(forType: .string) == text else { throw Trouble("the clipboard did not take it") }
    }
}

import CoreGraphics
import Foundation

/// Small decisions the hands and eyes make on a real window, kept apart from macOS so that they can be tested.
enum Lay {
    /// What may be typed as text. Typed as they are, the signs behind Enter, Escape, Delete or an arrow key do what those keys do: a hidden U+0003 would send.
    /// `tabs`: a tab is only a tab in a Mac text box of many lines. In a form it moves the cursor, and the rest would land in the next box.
    static func typed(_ text: String, tabs: Bool) -> String {
        var out = String.UnicodeScalarView()
        for u in text.replacingOccurrences(of: "\r\n", with: "\n").unicodeScalars {
            switch u.value {
            case 0x0A...0x0D, 0x85, 0x2028, 0x2029: out.append("\n")
            case 0x09: out.append(tabs ? u : " ")
            case 0...0x1F, 0x7F...0x9F, 0xF700...0xF8FE: continue           // F700 and up: the keys without a sign of their own, in AppKit
            default: out.append(u)
            }
        }
        return String(out)
    }

    /// A popover, a sheet or an open menu hangs in the window but may stick out of it, so it is its own limit.
    static func clip(_ role: String, web: Bool, _ frame: CGRect, _ clip: CGRect) -> CGRect {
        !web && ["AXPopover", "AXSheet", "AXMenu"].contains(role) ? frame : clip
    }
}

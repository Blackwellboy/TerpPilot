import Foundation

/// What other programs can ask for with an address: `terppilot://ask?text=…` and `terppilot://listen`.
///
/// Any page can hold such a link. So a text is only put into the box, for the user to read and send, and nothing here ever runs one.
public enum Door: Equatable, Sendable {
    case ask(String), listen

    public init?(_ url: URL) {
        guard let c = URLComponents(url: url, resolvingAgainstBaseURL: false), c.scheme?.lowercased() == "terppilot", c.path.isEmpty || c.path == "/" else { return nil }
        switch c.host?.lowercased() {
        case "listen": self = .listen
        case "ask":
            // On one line, and without signs that nobody can see: what is in the box has to be what is sent.
            // A variation selector or a filler letter is no control sign, and nobody sees it either.
            let hidden: Set<Unicode.GeneralCategory> = [.control, .format, .privateUse, .surrogate, .unassigned]
            var kept = String.UnicodeScalarView()
            for u in (c.queryItems?.first { $0.name == "text" }?.value ?? "").unicodeScalars {
                if u.properties.isWhitespace { kept.append(" ") } else if !hidden.contains(u.properties.generalCategory), !u.properties.isDefaultIgnorableCodePoint { kept.append(u) }
            }
            let text = String(kept).flat
            guard text.count <= 1000, text.unicodeScalars.count <= 4000 else { return nil }
            self = .ask(text)
        default: return nil
        }
    }

    /// Programs that start things for the user. All others also show links that somebody else wrote: a browser, a web app, mail, chat.
    private static let launchers = ["com.apple.shortcuts", "com.apple.Automator", "com.apple.ScriptEditor2", "com.raycast.macos", "com.runningwithcrayons.Alfred", "com.elgato.StreamDeck", "com.stairways.keyboardmaestro", "com.hegenberg.BetterTouchTool", "org.hammerspoon.Hammerspoon"]
    /// May this one open the microphone? `sent`: macOS says which program it was. One without a bundle is a command, such as `open`.
    public static func trusts(_ bundle: String?, sent: Bool) -> Bool {
        guard let bundle else { return sent }
        return launchers.contains { bundle == $0 || bundle.hasPrefix($0 + ".") }
    }
}

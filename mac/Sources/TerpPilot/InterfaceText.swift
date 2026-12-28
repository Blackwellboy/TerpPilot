import Foundation
import Observation
import TerpCore

/// The app has one assistant. Views reading this value redraw when the spoken language changes.
/// Do not use display strings as command keys or as input to approval checks.
@Observable final class InterfaceLanguage {
    static let shared = InterfaceLanguage()
    var language: Tongue = .en
}

func ui(_ original: String, _ french: String) -> String { interfaceText(original, french) }

func interfaceText(_ original: String, _ french: String) -> String {
    InterfaceLanguage.shared.language == .fr ? french : original
}

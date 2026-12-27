import Foundation

/// Password managers. What is in them is nobody's business, also not a brain's. An app is known by its identifier, a page in a browser by its address or its title.
struct Vaults: Sendable {
    private static let apps: Set<String> = ["com.apple.Passwords", "com.apple.keychainaccess", "com.apple.Passwords.MenuBarExtra", "in.sinew.Enpass-Desktop", "com.apple.SecurityAgent", "com.outercorner.Secrets", "com.outercorner.Secrets4", "org.padloc.client", "com.buttercup.desktop"]
    private static let makers = Rule(#"1password|agilebits|bitwarden|vaultwarden|lastpass|dashlane|nordpass|keepass|keepersecurity|callpod|enpass|roboform|strongbox|proton\.pass"#, .caseInsensitive)
    func contains(_ bundle: String) -> Bool { Self.apps.contains(bundle) || Self.makers.has(bundle) }

    // "password-manager" is the page of Chrome's own: chrome://password-manager.
    private static let sites: Set<String> = ["vault.bitwarden.com", "vault.bitwarden.eu", "passwords.google.com", "app.dashlane.com", "pass.proton.me", "app.nordpass.com", "online.roboform.com", "vault.zoho.com", "password-manager"]
    private static let open: Set<String> = ["www", "support", "blog", "developer", "releases", "status"]            // what 1Password shows to everybody
    private static let paths = Rule(#"^(?:lastpass\.com/vault|(?:[\w-]+\.)?keepersecurity\.\w+(?:\.\w+)?/vault|(?:www\.)?icloud\.com/passwords|settings/(?:.*/)?passwords|wallet/passwords|preferences/passwords)"#, .caseInsensitive)
    // Somebody who runs one on a machine of their own has it under any address.
    private static let titles = Rule(#"\b(?:bitwarden web vault|vaultwarden web|google password manager|keeper vault|my vault\b.*\b(?:1password|lastpass|nordpass|dashlane|roboform|zoho))\b"#, .caseInsensitive)
    private static let hints = Rule(#"password|passkey|vault|warden|dashlane|lastpass|keeper|nordpass|proton pass|roboform|enpass"#, .caseInsensitive)

    /// Could it be one? Only then is it worth looking up the address again.
    static func hinted(_ title: String) -> Bool { hints.has(title) }
    /// Is this page the inside of one?
    static func holds(url: String, title: String) -> Bool {
        if titles.has(title) { return true }
        let t = url.lowercased()
        if t.hasPrefix("about:logins") { return true }
        guard let c = URLComponents(string: t.contains("//") ? t : "https://" + t), let h = c.host.map({ $0.hasSuffix(".") ? String($0.dropLast()) : $0 }), !h.isEmpty else { return false }
        if sites.contains(h) || sites.contains(where: { h.hasSuffix("." + $0) }) { return true }
        for own in [".1password.com", ".1password.eu", ".1password.ca"] where h.hasSuffix(own) { return !open.contains(String(h.dropLast(own.count))) }
        return paths.start((h.hasPrefix("www.") ? String(h.dropFirst(4)) : h) + c.path) != nil
    }
}

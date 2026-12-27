import AppKit
import ApplicationServices

/// An app or a site the user keeps to themselves.
public struct Shut: Codable, Sendable, Equatable, Identifiable {
    /// As the user says it: "Chase", "chase.com", "Slack".
    public let name: String
    /// The app, if one is called so.
    public let bundle: String?
    public init(name: String, bundle: String? = nil) { self.name = name; self.bundle = bundle }
    public var id: String { Words.joined(name) }

    private static let address = Rule(#"[a-z0-9-]+(?:\.[a-z0-9-]+)+"#, .caseInsensitive)
    /// The part of an address that people say: "chase" in secure.chase.com, "bbc" in bbc.co.uk.
    static func core(_ site: String) -> String {
        var p = site.lowercased().components(separatedBy: ".").dropLast()
        while p.count > 1, ["co", "com", "org", "net", "ac", "gov", "edu"].contains(p.last!) { p.removeLast() }
        return p.last ?? site
    }
    static func isSite(_ t: String) -> Bool { address.full(t) != nil }
    /// "https://www.chase.com/login" is chase.com.
    static func site(_ url: String) -> String {
        var h = (URLComponents(string: url.contains("//") ? url : "https://" + url)?.host ?? "").lowercased()
        if h.hasSuffix(".") { h.removeLast() }          // "chase.com." is the same site
        return h.hasPrefix("www.") ? String(h.dropFirst(4)) : h
    }

    /// The app, its site, and every page with that name in its title. If no app is called so, other windows with it in their title as well: a statement in Preview, for instance.
    func covers(app: String, bundle b: String, title: String, url: String, browser: Bool) -> Bool {
        if let bundle, bundle == b { return true }
        let host = Self.site(url)
        // The app's own name in the title says nothing about the page: "News - Google Chrome".
        func titled(_ want: String) -> Bool { !want.isEmpty && (" " + Words.joined(title) + " ").replacingOccurrences(of: " " + Words.joined(app) + " ", with: " ¦ ").contains(" " + want + " ") }
        if Self.isSite(name) {
            let want = name.lowercased()
            if !host.isEmpty { return host == want || host.hasSuffix("." + want) }
            return browser && titled(Words.joined(Self.core(want)))          // the address is not known yet
        }
        let want = id
        if Words.joined(app) == want { return true }
        if browser {
            if host.split(separator: ".").dropLast().contains(where: { $0.replacingOccurrences(of: "-", with: "") == want.replacingOccurrences(of: " ", with: "") }) { return true }
            return !(bundle?.hasPrefix("com.apple.") ?? false) && titled(want)          // "Notes" and "Messages" stand in many titles
        }
        return bundle == nil && titled(want)
    }
}

/// What Terp stays out of because the user said so. It is not read, not pictured, and nothing is pressed or typed there; no brain can change that. It can still be opened, moved and closed.
public final class Closed: @unchecked Sendable {
    private let lock = NSLock()
    private var list: [Shut]
    public init(_ l: [Shut] = []) { list = l }
    public var all: [Shut] { get { lock.withLock { list } } set { lock.withLock { list = newValue } } }
    var isEmpty: Bool { lock.withLock { list.isEmpty } }
    /// What a brain is told instead of the title.
    public static let title = "(private)"
    public static let no = Trouble("that is private, so I stay out of it")

    public func cover(app: String, bundle: String, title: String, url: String = "", browser: Bool) -> Shut? {
        all.first { $0.covers(app: app, bundle: bundle, title: title, url: url, browser: browser) } ?? (browser && Vaults.holds(url: url, title: title) ? Self.manager : nil)
    }
    /// Password managers are always on the list, also as pages.
    static let manager = Shut(name: "password managers")
    /// For a name on its own: a tab, or a line in the History menu.
    func names(_ t: String) -> Bool { !isEmpty && cover(app: "", bundle: "", title: t, browser: true) != nil }

    func covers(_ w: AXUIElement, _ pid: pid_t) -> Bool {
        let a = NSRunningApplication(processIdentifier: pid), b = a?.bundleIdentifier ?? "", web = AXScreen.browsers.contains(b)
        guard !isEmpty || web else { return false }
        let title = AX.string(w, kAXTitleAttribute) ?? ""
        return cover(app: a?.localizedName ?? "", bundle: b, title: title, url: web && (!isEmpty || Vaults.hinted(title)) ? Self.page(w) : "", browser: web) != nil
    }
    /// The address of the page in this window. Nothing of the page itself is read.
    static func page(_ w: AXUIElement) -> String {
        var next = [w], n = 0
        let end = Date().addingTimeInterval(3)              // a browser that hangs takes 1.5 s for each question
        while !next.isEmpty, n < 400, Date() < end {
            var below: [AXUIElement] = []
            for e in next {
                n += 1; if n > 400 || Date() > end { break }
                if AX.string(e, kAXRoleAttribute) == "AXWebArea" { return (AX.get(e, "AXURL") as? URL)?.absoluteString ?? AX.string(e, "AXURL") ?? "" }
                below += AX.elements(e, kAXChildrenAttribute).prefix(60)
            }
            next = below
        }
        return ""
    }
    /// Is something of that at this place on the screen?
    func lies(at p: CGPoint) -> Bool {
        var hit: AXUIElement?, owner: pid_t = 0
        guard AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(p.x), Float(p.y), &hit) == .success, let hit, AXUIElementGetPid(hit, &owner) == .success else { return false }
        return covers(AX.element(hit, kAXWindowAttribute) ?? hit, owner)
    }
}

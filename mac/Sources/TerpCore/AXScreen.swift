import AppKit
import ApplicationServices

extension Row {
    /// The prefix and the check for later edits must come from the very same AX value.
    mutating func clipField() {
        let start = value.prefix(AXScreen.most)
        clippedTextHash = start.endIndex == value.endIndex ? nil : value.hashValue
        if clippedTextHash != nil { value = String(start) }
    }

    func matchesField(_ text: String) -> Bool {
        guard let clippedTextHash else { return value == text }
        return text.hasPrefix(value) && text.hashValue == clippedTextHash
    }
}

/// Small helpers around the C interface.
public enum AX {
    /// Only for the practice window. A window of this very process has to be worked on the main thread; other apps see to that themselves.
    nonisolated(unsafe) public static var home: ((@escaping () -> Void) -> Void)?
    private static let selfPID = getpid()
    static func isSelf(_ e: AXUIElement) -> Bool {
        var pid: pid_t = 0
        return AXUIElementGetPid(e, &pid) == .success && pid == selfPID
    }
    /// Any AX call targeting this process runs AppKit/SwiftUI accessibility handlers synchronously on the calling thread, so hop to main when off-main.
    private static func at<T>(_ e: AXUIElement, _ f: @escaping () -> T) -> T {
        guard !Thread.isMainThread else { return f() }
        if let home {
            var out: T?
            home { out = f() }
            return out!
        }
        guard isSelf(e) else { return f() }
        // Not `main.sync`: a pop-up that was pressed keeps the main queue busy until it closes, and nothing could read or choose what is in it. Its own loop still runs these blocks.
        var out: T?
        let done = DispatchSemaphore(value: 0)
        CFRunLoopPerformBlock(CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue) { out = f(); done.signal() }
        CFRunLoopWakeUp(CFRunLoopGetMain())
        done.wait()
        return out!
    }

    static func get(_ e: AXUIElement, _ a: String) -> CFTypeRef? {
        at(e) { var v: CFTypeRef?; return AXUIElementCopyAttributeValue(e, a as CFString, &v) == .success ? v : nil }
    }
    static func many(_ e: AXUIElement, _ names: [String]) -> [CFTypeRef]? {
        at(e) { var v: CFArray?; return AXUIElementCopyMultipleAttributeValues(e, names as CFArray, AXCopyMultipleAttributeOptions(), &v) == .success ? v as? [CFTypeRef] : nil }
    }
    @discardableResult static func perform(_ e: AXUIElement, _ action: String) -> AXError { at(e) { AXUIElementPerformAction(e, action as CFString) } }
    static func string(_ e: AXUIElement, _ a: String) -> String? { get(e, a) as? String }
    static func element(_ e: AXUIElement, _ a: String) -> AXUIElement? {
        guard let v = get(e, a), CFGetTypeID(v) == AXUIElementGetTypeID() else { return nil }
        return (v as! AXUIElement)
    }
    static func elements(_ e: AXUIElement, _ a: String) -> [AXUIElement] { get(e, a) as? [AXUIElement] ?? [] }
    @discardableResult static func set(_ e: AXUIElement, _ a: String, _ v: CFTypeRef) -> AXError { at(e) { AXUIElementSetAttributeValue(e, a as CFString, v) } }
    static func settable(_ e: AXUIElement, _ a: String) -> Bool {
        at(e) {
            var b: DarwinBoolean = false
            return AXUIElementIsAttributeSettable(e, a as CFString, &b) == .success && b.boolValue
        }
    }
    static func actions(_ e: AXUIElement) -> [String] {
        at(e) {
            var n: CFArray?
            return AXUIElementCopyActionNames(e, &n) == .success ? n as? [String] ?? [] : []
        }
    }
    static func point(_ v: CFTypeRef?) -> CGPoint? {
        guard let v, CFGetTypeID(v) == AXValueGetTypeID() else { return nil }
        var p = CGPoint.zero
        return AXValueGetValue(v as! AXValue, .cgPoint, &p) ? p : nil
    }
    static func size(_ v: CFTypeRef?) -> CGSize? {
        guard let v, CFGetTypeID(v) == AXValueGetTypeID() else { return nil }
        var s = CGSize.zero
        return AXValueGetValue(v as! AXValue, .cgSize, &s) ? s : nil
    }
    static func frame(_ e: AXUIElement) -> CGRect? {
        guard let p = point(get(e, kAXPositionAttribute)), let s = size(get(e, kAXSizeAttribute)) else { return nil }
        return CGRect(origin: p, size: s)
    }
    static func move(_ w: AXUIElement, to r: CGRect) {
        var p = r.origin, s = r.size
        // Size, place, size: the first may be limited by the screen it is still on.
        for _ in 0..<2 {
            if let v = AXValueCreate(.cgSize, &s) { set(w, kAXSizeAttribute, v) }
            if let v = AXValueCreate(.cgPoint, &p) { set(w, kAXPositionAttribute, v) }
        }
    }
}

/// One real window, read and worked through macOS accessibility. Nothing here moves the mouse, except as a last resort in `press`.
public final class AXScreen: Screen, @unchecked Sendable {
    public private(set) var app = "", bundle = ""
    // Several threads look at these: a job, the scrolling, and what is waited for.
    @Locked private var heading = ""
    @Locked private(set) var site = ""
    public var title: String { isClosed ? Closed.title : heading }
    public var url: String { isClosed ? "" : site }
    @Locked public private(set) var rows: [Row] = []
    @Locked public private(set) var frame = CGRect.zero
    @Locked public private(set) var dialog: [String]? = nil
    @Locked public private(set) var returnPanels: [ReturnPanel] = []
    @Locked public private(set) var partial = false
    public let key: Int, isBrowser: Bool
    let pid: pid_t, root: AXUIElement, window: AXUIElement
    private var elements: [Int: AXUIElement] = [:], numbers: [AXUIElement: Int] = [:], next = 1
    private var scroller: AXUIElement?, scrollArea = 0.0, menus: [[String]]?, shortcuts: [(Chord, [String])] = [], menusAt = Date.distantPast
    private let lock = NSRecursiveLock()
    /// Asked before anything is pressed or typed.
    public var stopped: () -> Bool = { false }
    private func check() throws { if stopped() { throw Halt() }; if vault { throw Trouble("I stay out of password managers") }; if isClosed { throw Closed.no } }
    private func showing() throws {
        guard pid == getpid() || MacDesktop.isOnScreenWindow(self) else { throw Unsure("that window is not on a desktop you are viewing") }
        try check()
    }
    private let closed: Closed
    @Locked private var covered: (at: Date, by: Shut?) = (.distantPast, nil)
    /// Looked up afresh: another page may be in this window by now than when it was read.
    public var cover: Shut? {
        guard !closed.isEmpty || isBrowser else { return nil }
        let was = covered
        if Date().timeIntervalSince(was.at) < 0.25 { return was.by }
        let name = AX.string(window, kAXTitleAttribute) ?? heading, c = closed.cover(app: app, bundle: bundle, title: name, url: !isBrowser ? "" : closed.isEmpty && !Vaults.hinted(name) ? site : Closed.page(window), browser: isBrowser)
        covered = (Date(), c)
        return c
    }
    private var vault: Bool { Self.vaults.contains(bundle) }
    /// The label of a box whose content nobody is told.
    static let hidden = "password field"
    public var currentPage: String { isBrowser && !isClosed ? Closed.page(window) : "" }
    /// The site that is in it right now, for whoever has to stay on one.
    public var host: String {
        guard isBrowser else { return "" }
        let was = hosted
        if Date().timeIntervalSince(was.at) < 0.2 { return was.name }
        let p = Closed.page(window), h = Shut.site(p.isEmpty ? site : p)
        hosted = (Date(), h)
        return h
    }
    @Locked private var hosted: (at: Date, name: String) = (.distantPast, "")
    static func secret(_ e: AXUIElement) -> Bool { AX.string(e, kAXSubroleAttribute) == "AXSecureTextField" || AX.string(e, kAXRoleAttribute) == "AXSecureTextField" }
    private lazy var isElectron = NSRunningApplication(processIdentifier: pid)?.bundleURL.map { FileManager.default.fileExists(atPath: $0.appendingPathComponent("Contents/Frameworks/Electron Framework.framework").path) } ?? false

    private static let chromium: Set<String> = ["com.google.Chrome", "com.google.Chrome.canary", "com.brave.Browser", "com.microsoft.edgemac", "company.thebrowser.Browser",
                                                 "company.thebrowser.dia", "com.vivaldi.Vivaldi", "com.operasoftware.Opera", "org.chromium.Chromium", "com.openai.atlas"]
    static let browsers = chromium.union(["com.apple.Safari", "com.apple.SafariTechnologyPreview", "org.mozilla.firefox", "app.zen-browser.zen", "com.kagi.kagimacOS"])

    /// What is in these is nobody's business, also not a brain's.
    static let vaults = Vaults()

    public init(pid: pid_t, window: AXUIElement, key: Int, closed: Closed = Closed()) {
        self.closed = closed; self.pid = pid; self.window = window; self.key = key
        root = AXUIElementCreateApplication(pid)
        let a = NSRunningApplication(processIdentifier: pid)
        app = a?.localizedName ?? ""; bundle = AX.home != nil && pid == getpid() ? "" : a?.bundleIdentifier ?? ""          // a practice window is not Terp's own, see Gate.own
        isBrowser = Self.browsers.contains(bundle)
        AXUIElementSetMessagingTimeout(root, 1.5)
        heading = AX.string(window, kAXTitleAttribute) ?? ""
    }

    // MARK: eyes

    /// Of a long text only the beginning is kept in a row. `whole` gives all of it.
    static let most = 12_000
    public func whole(_ r: Row) -> String { isClosed ? "" : (lock.withLock { elements[r.id] }).flatMap { AX.get($0, kAXValueAttribute) as? String } ?? r.value }

    private static let wanted = [kAXRoleAttribute, kAXSubroleAttribute, kAXTitleAttribute, kAXDescriptionAttribute, kAXValueAttribute, kAXEnabledAttribute, kAXSelectedAttribute,
                                 kAXPositionAttribute, kAXSizeAttribute, kAXChildrenAttribute, kAXPlaceholderValueAttribute, "AXURL", kAXHelpAttribute, kAXVisibleRowsAttribute]
    private struct Node {
        let role, sub, title, about, hint, help, original: String, value: CFTypeRef?, enabled: Bool, selected: Bool?, frame: CGRect?, kids: [AXUIElement], url: String
    }
    private func node(_ e: AXUIElement) -> Node? {
        guard let v = AX.many(e, Self.wanted), v.count == Self.wanted.count else { return nil }
        func ok(_ i: Int) -> CFTypeRef? {
            let x = v[i]
            if CFGetTypeID(x) == CFNullGetTypeID() { return nil }
            if CFGetTypeID(x) == AXValueGetTypeID(), AXValueGetType(x as! AXValue) == .axError { return nil }
            return x
        }
        func s(_ i: Int) -> String { (ok(i) as? String ?? "").flat }
        let p = AX.point(ok(7)), z = AX.size(ok(8)), rows = ok(13) as? [AXUIElement] ?? []
        let secret = s(1) == "AXSecureTextField" || s(0) == "AXSecureTextField"
        return Node(role: s(0), sub: s(1), title: s(2), about: s(3), hint: s(10), help: s(12),
                    original: secret ? "" : (ok(s(2).isEmpty ? 3 : 2) as? String ?? ""), value: secret ? nil : ok(4), enabled: (ok(5) as? Bool) ?? true, selected: ok(6) as? Bool,
                    frame: p.flatMap { o in z.map { CGRect(origin: o, size: $0) } }, kids: rows.isEmpty ? ok(9) as? [AXUIElement] ?? [] : rows,
                    url: (ok(11) as? URL)?.absoluteString ?? ok(11) as? String ?? "")
    }

    private static let kinds: [String: Kind] = ["AXButton": .button, "AXLink": .link, "AXTextField": .field, "AXTextArea": .area, "AXComboBox": .field, "AXSearchField": .field, "AXStaticText": .text, "AXHeading": .text,
                                                "AXCheckBox": .checkbox, "AXRadioButton": .radio, "AXPopUpButton": .popup, "AXMenuButton": .popup, "AXSlider": .slider, "AXIncrementor": .slider, "AXRow": .row,
                                                "AXMenuItem": .menu, "AXImage": .image, "AXProgressIndicator": .progress, "AXDisclosureTriangle": .button, "AXColorWell": .button, "AXDockItem": .button]

    /// AXHeading can supply its own label or expose it through static text
    /// children. Only mark the text emitted while walking that subtree.
    static func markHeading(_ role: String, in rows: inout [Row], from start: Int) {
        guard role == "AXHeading" else { return }
        for i in start..<rows.count where rows[i].kind == .text { rows[i].isHeading = true }
    }

    static func passageText(_ value: String?, fallback: String) -> (label: String, multiline: Bool) {
        let text = value?.flat ?? ""
        if let value, !text.isEmpty { return (text, value.contains(where: \.isNewline)) }
        return (fallback.flat, fallback.contains(where: \.isNewline))
    }

    /// Only an explicit article or region establishes a scope. Plain groups
    /// can pass it down, but a web root, sidebar or other landmark cannot.
    static func passageGroup(_ role: String, _ subrole: String, parent: Int?, visit: Int) -> Int? {
        switch role {
        case "AXDocumentArticle", "AXArticle", "AXLandmarkRegion": return visit
        case "AXGroup":
            switch subrole {
            case "AXDocumentArticle", "AXArticle", "AXLandmarkRegion": return visit
            case "", "AXParagraph": return parent
            default: return nil
            }
        case "AXHeading", "AXStaticText", "AXParagraph": return parent
        default: return nil
        }
    }

    /// A wrapper starts a new scope. Never infer radio siblings from a common
    /// web area, name, position or more distant ancestor.
    static func radioParent(_ role: String, number: @autoclosure () -> Int) -> Int? {
        role == "AXRadioGroup" ? number() : nil
    }

    static func rowControl(_ role: String, subrole: String, web: Bool) -> Bool {
        if role == "AXRadioButton" { return web && subrole != "AXTabButton" }
        return ["AXButton", "AXCheckBox", "AXPopUpButton", "AXLink", "AXRow", "AXTextArea"].contains(role)
    }

    static func webRadio(_ value: NSNumber?, selected: Bool?, group: Int?, parent: Int?) -> (selected: Bool?, group: Int?) {
        var choice = selected
        if let value {
            guard value.doubleValue == 0 || value.doubleValue == 1,
                  selected == nil || selected == value.boolValue else { return (nil, nil) }
            choice = value.boolValue
        }
        return (choice, group == parent ? group : nil)
    }

    private func number(_ e: AXUIElement) -> Int {
        if let n = numbers[e] { return n }
        numbers[e] = next; next += 1
        return next - 1
    }

    /// Reads the window again. A control keeps its number for as long as it is the same control.
    public func read() throws { try read(isBrowser ? 1.6 : 1.1, 900) }
    public func readAll() throws { try read(5, 4000) }

    /// Retry only the browser's own controls, without walking the page or
    /// replacing its rows. Use the same AX element numbers on both reads.
    public func readNativeTabs() throws -> [Row]? {
        lock.lock(); defer { lock.unlock() }
        guard isBrowser else { return nil }
        try check()
        let end = Date().addingTimeInterval(0.8)
        var result: [Row] = [], visits = 0
        func walk(_ e: AXUIElement, _ depth: Int) throws -> Bool {
            if stopped() { throw Halt() }
            visits += 1
            guard depth < 60, visits <= 1500, Date() < end,
                  let v = AX.many(e, [kAXRoleAttribute, kAXSubroleAttribute, kAXChildrenAttribute]),
                  v.count == 3, let role = v[0] as? String else { return false }
            if ["AXWebArea", "AXMenuBar", "AXMenu", "AXSecureTextField"].contains(role) { return true }
            if v[1] as? String == "AXTabButton" {
                guard let n = node(e), n.sub == "AXTabButton", let f = n.frame,
                      f.width > 1, f.height > 1, frame.intersects(f) else { return false }
                let name = !n.title.isEmpty ? n.title : !n.about.isEmpty ? n.about : n.help
                let selected = (n.value as? NSNumber).map { $0.intValue != 0 } ?? n.selected
                result.append(Row(id: number(e), kind: .tab, label: closed.names(name) ? "private tab" : name,
                                  selected: selected, enabled: n.enabled, frame: f))
                return true
            }
            // A missing container may hide more tabs. Only known leaves can lack children.
            guard let children = v[2] as? [AXUIElement] else { return Self.kinds[role] != nil }
            for child in children {
                guard try walk(child, depth + 1) else { return false }
            }
            return true
        }
        guard try walk(window, 0), Date() < end else { return nil }
        covered.at = .distantPast
        try check()
        return result
    }

    private func read(_ seconds: Double, _ most: Int, hintPage: String? = nil) throws {
        lock.lock(); defer { lock.unlock() }
        covered.at = .distantPast
        returnPanels = []
        do { try check() } catch { rows = []; elements = [:]; dialog = nil; throw error }
        if hintPage != nil, !focusedForHints() { throw Closed.no }
        guard let top = node(window) else {
            rows = []; elements = [:]           // nothing old may be pressed
            throw Trouble((pid == getpid() ? nil : Trust.why(app, bundle)) ?? "the window in front does not answer")
        }
        heading = top.title; frame = top.frame ?? .zero
        var out: [Row] = [], found: [Int: AXUIElement] = [:], address = "", visits = 0, barred = false, asking = top.role == "AXSheet" || ["AXDialog", "AXSystemDialog"].contains(top.sub), short = false
        let topDialog = asking || ["AXApplicationDialog", "AXApplicationAlertDialog"].contains(top.sub)
        var panels: [ReturnPanel] = []
        func rememberPanel(_ element: AXUIElement, from start: Int) {
            let members = out[start...]
            guard members.contains(where: { $0.kind == .field && !$0.web }) else { return }
            let button = AX.element(element, kAXDefaultButtonAttribute)
            panels.append(ReturnPanel(id: number(element), controls: Set(members.map(\.id)), defaultButton: button.map(number)))
        }
        let calls = most * 7
        scroller = nil; scrollArea = 0; page = nil
        var leaf: Page?
        let end = Date().addingTimeInterval(seconds), view = frame.insetBy(dx: -2, dy: -2)

        func more() -> Bool { if barred { return false }; if visits < calls, out.count < most, Date() < end { return true }; short = true; return false }

        /// Everything written below an element, for rows and links without a name of their own.
        var rowName: [Row.NamePart]?, completion: [String]?
        func words(_ e: AXUIElement, _ depth: Int = 0) -> [String] {
            guard depth < 7, more(), let n = node(e) else { return [] }
            visits += 1
            if n.sub == "AXSecureTextField" || n.role == "AXSecureTextField" { return [] }
            if n.role == "AXStaticText" || n.role == "AXHeading" || n.role == "AXTextField" {
                let value = (n.value as? String)?.flat ?? ""
                let word = value.isEmpty ? n.title : value
                if !word.isEmpty { completion?.append(value.isEmpty ? n.original : (n.value as? String ?? word)) }
                if n.role == "AXTextField" {
                    rowName?.append(.init(field: nil, text: n.title.hashValue))
                    rowName?.append(.init(field: number(e), text: value.hashValue))
                } else {
                    rowName?.append(.init(field: nil, text: word.hashValue))
                }
                return word.isEmpty ? [] : [word]
            }
            if n.role == "AXImage" || n.role == "AXButton" {
                rowName?.append(.init(field: nil, text: n.about.hashValue))
                return n.about.isEmpty ? [] : [n.about]
            }
            return n.kids.prefix(40).flatMap { words($0, depth + 1) }
        }

        func walk(_ e: AXUIElement, _ n: Node, web: Bool, depth: Int, clip: CGRect, parent: Int? = nil, radioParent: Int? = nil) {
            visits += 1
            guard depth < 60, more() else { return }
            let group = Self.passageGroup(n.role, n.sub, parent: parent, visit: visits)
            let panel = n.role == "AXSheet" || ["AXDialog", "AXSystemDialog", "AXApplicationDialog", "AXApplicationAlertDialog"].contains(n.sub)
            let start = out.count, nativePanel = panel && !web
            if panel { asking = true }
            defer {
                Self.markHeading(n.role, in: &out, from: start)
                if nativePanel { rememberPanel(e, from: start) }
            }
            var web = web, clip = clip
            if n.role == "AXWebArea" {
                web = true
                if address.isEmpty {
                    address = n.url
                    if let hintPage, address != hintPage { barred = true; return }
                    // The page may have come up while this was being read. Nothing below it is looked at.
                    if isBrowser || !closed.isEmpty, closed.cover(app: app, bundle: bundle, title: heading, url: address, browser: isBrowser) != nil { barred = true; return }
                }
                if let f = n.frame?.intersection(clip), !f.isNull, f.width * f.height > (leaf.map { $0.area.width * $0.area.height } ?? 0) { leaf = Page(element: e, area: f, off: leaf?.off ?? []) }
            }
            if let f = n.frame, f.width > 1, f.height > 1 {
                clip = Lay.clip(n.role, web: web, f, clip)
                // Out of sight. What is in a page's group may stand a little outside of it, but not a whole window away.
                if web, !f.intersects(clip), f.maxX > clip.minX, f.minX < clip.maxX, (leaf?.off.count ?? 999) < 500 { leaf?.off.append((e, f)) }
                if !f.intersects(clip), !["AXGroup", "AXCell"].contains(n.role) || !f.intersects(clip.insetBy(dx: -clip.width, dy: -clip.height)) { return }
                if n.role == "AXScrollArea" {
                    clip = clip.intersection(f)
                    if f.width * f.height > scrollArea { scrollArea = f.width * f.height; scroller = e }
                }
            }
            var kind = Self.kinds[n.role] ?? .other
            if n.sub == "AXTabButton" || n.role == "AXRadioButton" && n.sub == "AXTabButton" { kind = .tab }
            if n.sub == "AXSwitch" || n.sub == "AXToggle" { kind = .checkbox }
            if n.sub == "AXOutlineRow" || n.sub == "AXTableRow" { kind = .row }
            let secret = n.sub == "AXSecureTextField" || n.role == "AXSecureTextField"
            let caption = ["AXCloseButton", "AXMinimizeButton", "AXZoomButton", "AXFullScreenButton"].contains(n.sub)
            guard kind != .other, !secret, !caption else {
                if !secret && !caption && n.role != "AXScrollBar" && n.role != "AXMenuBar" {
                    let direct = web ? Self.radioParent(n.role, number: number(e)) : nil
                    for k in n.kids where more() {
                        if let c = node(k) { walk(k, c, web: web, depth: depth + 1, clip: clip, parent: group, radioParent: direct) }
                    }
                }
                return
            }
            var label = !n.title.isEmpty ? n.title : n.about, value = "", chosen = n.selected
            let visible = n.frame.map { $0.width > 1 && $0.height > 1 && $0.intersects(clip) } ?? false
            var multiline = false
            var radioGroup: Int?
            switch kind {
            case .text:
                (label, multiline) = Self.passageText(n.value as? String, fallback: n.original)
                if label.isEmpty { for k in n.kids where more() { if let c = node(k) { walk(k, c, web: web, depth: depth + 1, clip: clip, parent: group) } }; return }
                chosen = nil
            case .field, .area:
                value = n.value as? String ?? ""; chosen = nil
                if label.isEmpty, let t = AX.element(e, kAXTitleUIElementAttribute) { label = ((AX.get(t, kAXValueAttribute) as? String) ?? AX.string(t, kAXTitleAttribute) ?? "").flat }
            case .radio where web && visible:
                // Require the group and button to identify one another. AX can
                // replace a subtree while we are reading its children.
                let actual = radioParent == nil ? nil : AX.element(e, kAXParentAttribute).flatMap { numbers[$0] }
                (chosen, radioGroup) = Self.webRadio(n.value as? NSNumber, selected: n.selected, group: radioParent, parent: actual)
            case .checkbox, .radio, .tab:
                chosen = (n.value as? NSNumber).map { $0.intValue != 0 } ?? chosen
            case .popup:
                value = (n.value as? String)?.flat ?? ""; chosen = nil
                if label.isEmpty, let t = AX.element(e, kAXTitleUIElementAttribute) { label = ((AX.get(t, kAXValueAttribute) as? String) ?? AX.string(t, kAXTitleAttribute) ?? "").flat }
            case .progress:
                chosen = nil
                let least = (AX.get(e, kAXMinValueAttribute) as? NSNumber)?.doubleValue ?? 0
                if let v = (n.value as? NSNumber)?.doubleValue, let most = (AX.get(e, kAXMaxValueAttribute) as? NSNumber)?.doubleValue, most > least { value = "\(Int((100 * min(1, max(0, (v - least) / (most - least)))).rounded(.down)))%" }
            case .slider: value = (n.value as? NSNumber)?.stringValue ?? ""; chosen = nil
            case .image: if label.isEmpty { return }; chosen = nil
            default: if kind != .row && kind != .menu { chosen = chosen == true ? true : nil }
            }
            let fromCells = kind == .row && label.isEmpty
            rowName = fromCells ? [] : nil
            let chosenFolder = kind == .row && chosen == true && !web && bundle.lowercased() == "com.apple.finder" && (asking || topDialog)
            completion = chosenFolder && fromCells ? [] : nil
            if label.isEmpty && (kind == .link || kind == .button || kind == .row || kind == .menu) { label = words(e).joined(separator: ", ").cut(300) }
            if label.isEmpty { label = n.help }
            if kind == .tab, !web, closed.names(label) { label = "private tab" }
            if visible, !(kind == .button && label.isEmpty), !(kind == .link && label.isEmpty) {
                let id = number(e)
                found[id] = e
                out.append(Row(id: id, kind: kind, label: label, value: value, hint: n.hint, selected: chosen, enabled: n.enabled, frame: n.frame!.intersection(clip), url: n.url, web: web))
                if kind == .button {
                    out[out.count - 1].noteButtonAction(description: n.about, help: n.help, value: n.value as? String)
                }
                if let radioGroup { out[out.count - 1].radioGroup = radioGroup }
                if !web && !asking && !topDialog && n.sub == "AXOutlineRow" { out[out.count - 1].nativeOutline = true }
                if kind == .text {
                    out[out.count - 1].passageGroup = group
                    out[out.count - 1].wasMultiline = multiline
                }
                if kind.holdsText { out[out.count - 1].clipField() }
                if let rowName { out[out.count - 1].nameParts = rowName }
                if chosenFolder { out[out.count - 1].completion = completion?.joined(separator: ", ") ?? n.original }
            }
            // What stands in a row can be worked too, but its plain words were already read.
            if kind == .row { for k in n.kids { inside(k, web: web, depth: depth + 1, clip: clip) } }
        }
        func inside(_ e: AXUIElement, web: Bool, depth: Int, clip: CGRect, radioParent: Int? = nil) {
            guard depth < 40, more(), let n = node(e) else { return }
            visits += 1
            if Self.rowControl(n.role, subrole: n.sub, web: web) || n.role == "AXTextField" && AX.settable(e, kAXValueAttribute) {
                walk(e, n, web: web, depth: depth, clip: clip, radioParent: radioParent)
            } else {
                let direct = web ? Self.radioParent(n.role, number: number(e)) : nil
                for k in n.kids { inside(k, web: web, depth: depth + 1, clip: clip, radioParent: direct) }
            }
        }
        for k in top.kids where more() { if let n = node(k) { walk(k, n, web: false, depth: 1, clip: view) } }
        if topDialog { asking = true; rememberPanel(window, from: 0) }
        // An open menu belongs to the app, not to the window.
        for m in AX.elements(root, kAXChildrenAttribute) where AX.string(m, kAXRoleAttribute) == kAXMenuRole { for k in AX.elements(m, kAXChildrenAttribute) { if let n = node(k) { walk(k, n, web: false, depth: 1, clip: .infinite) } } }
        if barred { rows = []; elements = [:]; site = address; dialog = nil; covered.at = .distantPast; throw Closed.no }
        rows = out; elements = found; site = address; partial = short; page = leaf
        returnPanels = panels
        dialog = asking ? out.filter { $0.kind == .text }.map(\.label) : nil
        if numbers.count > 8000 {       // a page that is open for days
            let live = Set(found.keys).union(out.compactMap(\.radioGroup))
            numbers = numbers.filter { live.contains($0.value) }
        }
        if hintPage == nil, address.isEmpty && isBrowser || out.count < (isElectron ? 12 : 4) { try wake(seconds, most) }
    }

    /// Chromium and Electron only describe a page once somebody asks.
    private var woken = 0, wokenAt = Date.distantPast
    private func requestAccessibility() -> Bool {
        guard woken < 4, Date().timeIntervalSince(wokenAt) > Double(woken) * 2, pid != getpid() else { return false }
        woken += 1; wokenAt = Date()
        AX.set(root, "AXManualAccessibility", kCFBooleanTrue)
        if isBrowser { AX.set(root, "AXEnhancedUserInterface", kCFBooleanTrue) }
        Thread.sleep(forTimeInterval: 0.35)
        return true
    }
    private func wake(_ seconds: Double, _ most: Int) throws {
        guard requestAccessibility() else { return }
        do { try read(seconds, most) } catch let h as Halt { throw h } catch {}
    }

    // Focus checks create fresh twins. A blank tab must not keep enabling
    // Accessibility on every check. Let the original window own this one try.
    private var hintWake = SpeechHints.Wake()
    private func focusedForHints() -> Bool {
        guard !Task.isCancelled, !stopped(), isBrowser, !vault, Trust.covers(bundle), !isClosed,
              let front = AX.element(root, kAXFocusedWindowAttribute), CFEqual(front, window),
              NSWorkspace.shared.frontmostApplication?.processIdentifier == pid else { return false }
        return !Task.isCancelled
    }
    func wakeForHints() -> Bool {
        // Do not call wake(): reading controls must wait for URL verification.
        guard Self.chromium.contains(bundle) else { return false }
        return lock.withLock { focusedForHints() && hintWake.claim() && requestAccessibility() && focusedForHints() }
    }
    func readHintPage(_ page: String) throws {
        guard !page.isEmpty else { throw Closed.no }
        try read(1.6, 900, hintPage: page)
    }

    private func element(_ r: Row) throws -> AXUIElement {
        lock.lock(); defer { lock.unlock() }
        guard let e = elements[r.id] else { throw Trouble("that control is gone") }
        return e
    }

    /// A held shortcut pins the AX object, before any slow window lookup.
    /// This screen is shared, so the restriction belongs only to this read.
    private struct HeldField: @unchecked Sendable { let element: AXUIElement }
    @TaskLocal private static var heldField: HeldField?

    private func liveField() -> AXUIElement? {
        guard let field = AX.element(root, kAXFocusedUIElementAttribute) else { return nil }
        if let held = Self.heldField {
            guard !Task.isCancelled, Trust.covers(bundle), CFEqual(field, held.element), !Self.secret(field) else { return nil }
        }
        return field
    }

    /// A row number belongs to one reading. Keep the actual AX object for
    /// dictation edits without fetching its value or selected text.
    struct Writable: @unchecked Sendable, Equatable {
        let element: AXUIElement
        static func == (a: Self, b: Self) -> Bool { CFEqual(a.element, b.element) }
    }

    func writableFocus() -> (id: Int, field: Writable)? {
        guard !vault, !isClosed, let f = liveField(), !Self.secret(f),
              let role = AX.string(f, kAXRoleAttribute), Self.kinds[role]?.holdsText == true,
              AX.get(f, kAXEnabledAttribute) as? Bool == true,
              AX.settable(f, kAXValueAttribute) || AX.settable(f, kAXSelectedTextAttribute),
              let w = AX.element(root, kAXFocusedWindowAttribute), CFEqual(w, window),
              let now = liveField(), CFEqual(now, f) else { return nil }
        return (lock.withLock { number(f) }, Writable(element: f))
    }

    // A delayed lookup or a nearby observation reused for several buffers
    // cannot prove the onset field across a click or a focus-changing key.
    static func undisturbed(since start: Double) -> Bool {
        let now = ProcessInfo.processInfo.systemUptime
        let click = [CGEventType.leftMouseDown, .rightMouseDown, .otherMouseDown].map {
            CGEventSource.secondsSinceLastEventType(.combinedSessionState, eventType: $0)
        }.min() ?? 0
        return MacDesktop.samePress(start, now: now,
            keyAge: CGEventSource.secondsSinceLastEventType(.combinedSessionState, eventType: .keyDown), clickAge: click)
    }

    func heldSource(_ field: AXUIElement, current: () -> Bool) -> (safe: Bool, source: (target: Dictation.Target, text: String?)?) {
        Self.$heldField.withValue(HeldField(element: field)) {
            guard !vault, !isClosed, current(), liveField() != nil else { return (false, nil) }
            guard let target = Dictation.Target(self) else { return (liveField() != nil && current(), nil) }
            guard target.matches(self), current(), liveField() != nil, !Task.isCancelled else { return (false, nil) }
            // A parent page might have an unrelated selection. Never walk up
            // the AX tree or fetch the selection of a newly focused sibling.
            let text = target.allowsRewrite ? AX.string(field, kAXSelectedTextAttribute) : nil
            guard !Task.isCancelled, current(), target.matches(self), liveField() != nil else { return (false, nil) }
            if target.allowsRewrite, (range(field)?.length ?? 0) > 0, text?.isEmpty != false { return (false, nil) }
            let selected = text?.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty == false ? text : nil
            return (true, (target, selected))
        }
    }

    public func focused() -> Row? {
        guard !vault, !isClosed, let f = liveField() else { return nil }
        lock.lock(); defer { lock.unlock() }
        if let n = numbers[f], let r = rows.first(where: { $0.id == n }) { return r }
        guard let n = node(f) else { return nil }
        if n.sub == "AXSecureTextField" || n.role == "AXSecureTextField" { return Row(id: number(f), kind: .other, label: Self.hidden) }
        let kind = Self.kinds[n.role] ?? .other
        var row = Row(id: number(f), kind: kind, label: n.title.isEmpty ? n.about : n.title, value: kind.holdsText ? n.value as? String ?? "" : "", hint: n.hint, enabled: n.enabled, frame: n.frame ?? .zero)
        if kind == .button { row.noteButtonAction(description: n.about, help: n.help, value: n.value as? String) }
        return row
    }

    /// Check the live editor control without reading its contents or trusting a cached row.
    func editorField() -> Row? {
        guard !vault, !isClosed, Trust.covers(bundle),
              let f = liveField(),
              let box = editorBox(f, id: lock.withLock({ number(f) })),
              let selection = range(f), selection.length == 0 || !Gate.isShell(self, box) else { return nil }
        return box
    }

    private func editorBox(_ f: AXUIElement, id: Int) -> Row? {
        let attributes = [kAXRoleAttribute, kAXSubroleAttribute, kAXEnabledAttribute, kAXTitleAttribute,
                          kAXDescriptionAttribute, kAXPlaceholderValueAttribute]
        guard let v = AX.many(f, attributes), v.count == attributes.count,
              let role = v[0] as? String, role == kAXTextAreaRole || role == kAXTextFieldRole || role == "AXSearchField",
              (v[1] as? String) != "AXSecureTextField", (v[2] as? Bool) == true,
              AX.settable(f, kAXValueAttribute) || AX.settable(f, kAXSelectedTextAttribute) else { return nil }
        let title = (v[3] as? String ?? "").flat, about = (v[4] as? String ?? "").flat
        let box = Row(id: id, kind: role == kAXTextAreaRole ? .area : .field,
                      label: title.isEmpty ? about : title, hint: (v[5] as? String ?? "").flat)
        return Gate.editorInput(box, bundle: bundle, description: about) ? box : nil
    }

    // MARK: hands

    public func press(_ r: Row) throws {
        try check()
        let e = try element(r), can = AX.actions(e)
        try showing()
        if r.kind.holdsText { AX.set(e, kAXFocusedAttribute, kCFBooleanTrue); return }
        if can.contains(kAXPressAction) {
            let before = r.looks, was = heading, count = rows.count
            try check()
            let got = AX.perform(e, kAXPressAction)
            if got == .success { return }
            if got == .cannotComplete { return }            // it is still busy with the press, for instance with a dialog
            // Many apps report a failure for a press that did land. So look before saying it did not, and never press twice.
            for _ in 0..<4 {
                Thread.sleep(forTimeInterval: 0.12)
                if (try? read()) == nil || row(r.id)?.looks != before || heading != was || rows.count != count { return }
            }
            if got == .failure { throw Unsure("\(app) reported a problem with \(r.name.json), and the window shows no change") }
            throw Trouble("\(r.name.json) could not be pressed")
        }
        if r.kind == .row || AX.settable(e, kAXSelectedAttribute) {
            try showing()
            if AX.set(e, kAXSelectedAttribute, kCFBooleanTrue) == .success { return }
        }
        if can.contains("AXOpen") {
            try showing()
            if AX.perform(e, "AXOpen") == .success { return }
        }
        if can.contains(kAXShowMenuAction), r.kind == .popup {
            try showing()
            if AX.perform(e, kAXShowMenuAction) == .success { return }
        }
        try click(r, e)
    }

    /// Only for a control that offers no other way: a real click, and the mouse goes back to where it was.
    private func click(_ r: Row, _ e: AXUIElement) throws {
        let at = CGPoint(x: r.frame.midX, y: r.frame.midY)
        let was = CGEvent(source: nil)?.location ?? at
        try Fingers.fallbackClick(at: at, from: was) {
            try check()
            var hit: AXUIElement?, owner: pid_t = 0
            AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(at.x), Float(at.y), &hit)
            if let hit { AXUIElementGetPid(hit, &owner) }
            // It has to be that control itself, or something in it. A sheet of the same app may lie on top.
            guard owner == pid, let hit, leads(hit, to: e), AX.frame(e).map({ $0.contains(at) }) ?? false else { throw Trouble("\(r.name.json) is covered by another window") }
            try showing()
        }
    }

    /// From what lies under the mouse up to the control, without another control in between that would take the click.
    private func leads(_ hit: AXUIElement, to e: AXUIElement) -> Bool {
        var at: AXUIElement? = hit
        for _ in 0..<9 {
            guard let a = at else { return false }
            if CFEqual(a, e) { return true }
            if AX.actions(a).contains(kAXPressAction) { return false }
            at = AX.element(a, kAXParentAttribute)
        }
        return false
    }

    /// What the field must contain after set, and the part that needs typing.
    static func fieldText(_ r: Row, _ value: String, add: Bool, after was: String) -> (whole: String, insertion: String) {
        let value = r.web && r.kind == .field ? oneLine(value) : value
        guard add else { return (value, value) }
        let gap = was.isEmpty || was.hasSuffix("\n") || was.hasSuffix(" ") || value.hasPrefix("\n") ? "" : " "
        return (was + gap + value, gap + value)
    }

    public func set(_ r: Row, _ value: String, add: Bool) throws {
        try check(); try showing()
        let e = try element(r)
        if Self.secret(e) { throw Trouble("that is a password field, and I never type in those") }
        switch r.kind {
        case .popup: return try choose(r, e, value)
        case .checkbox:
            let on = ["true", "on", "1", "yes", "checked"].contains(value.lowercased())
            if r.selected != on { try press(r) }
            return
        case .slider:
            guard let n = Double(value) else { throw Trouble("a slider needs a number") }
            try showing()
            guard AX.set(e, kAXValueAttribute, n as CFNumber) == .success else { throw Trouble("\(r.name.json) could not be moved") }
            return
        case .field, .area: break
        default: throw Trouble("\(r.name.json) does not hold text")
        }
        let was = r.value, (text, insertion) = Self.fieldText(r, value, add: add, after: r.value)
        // Focus, selection and a failed first attempt can all change the field.
        // Never fall back to the cached row when the live value cannot be read.
        func unchanged() throws {
            try check(); try showing()
            guard !Self.secret(e), let now = AX.get(e, kAXValueAttribute) as? String, now == was else {
                throw Unsure("I could not confirm the original text, so I stopped")
            }
        }
        try unchanged()
        AX.set(e, kAXFocusedAttribute, kCFBooleanTrue)
        // At the end of what is there, so that the rest keeps its fonts and colours.
        if add, !was.isEmpty, !r.web, AX.settable(e, kAXSelectedTextRangeAttribute), AX.settable(e, kAXSelectedTextAttribute) {
            var end = CFRange(location: was.utf16.count, length: 0)
            if let v = AXValueCreate(.cfRange, &end), AX.set(e, kAXSelectedTextRangeAttribute, v) == .success {
                try unchanged()
                if AX.set(e, kAXSelectedTextAttribute, insertion as CFString) == .success, reads(e, text, 0.4) { return }
            }
            if try written(e, text, was, r) { return }
        }
        // Pages listen for typing, not for a value that changes under them. Ordinary fields take the value itself.
        if !r.web, AX.settable(e, kAXValueAttribute) {
            try unchanged()
            if AX.set(e, kAXValueAttribute, text as CFString) == .success {
                if reads(e, text, 0.4) { return }
                if add, try written(e, text, was, r) { return }
            }
        }
        func ready() throws {
            guard let f = AX.element(root, kAXFocusedUIElementAttribute), CFEqual(f, e) || inside(f, e) else { throw Trouble("\(r.name.json) did not take the cursor") }
            try unchanged()
        }
        try ready()
        try key(!add || was.isEmpty ? "cmd+a" : "cmd+down")
        try ready()
        if insertion.isEmpty && (!add || was.isEmpty) { try key("delete") }
        else { try type(insertion) }
        if reads(e, text, 1.5) { return }
        if add, try written(e, text, was, r) { return }
        throw Unsure("\(r.name.json) does not show the text that was written")
    }
    /// After something was added: did it arrive, only written in the field's own way, such as in capitals? No: the old text still stands there, and it can be tried another way. Anything else is not tried twice.
    private func written(_ e: AXUIElement, _ text: String, _ was: String, _ r: Row) throws -> Bool {
        let now = AX.get(e, kAXValueAttribute) as? String ?? ""
        if now == was { return false }
        func bare(_ t: String) -> String { String(t.lowercased().filter { !$0.isWhitespace }) }          // 12.50 is not 1250
        if bare(now) == bare(text) { return true }
        throw Unsure("\(r.name.json) does not show the text as I added it")
    }
    private func inside(_ e: AXUIElement, _ outer: AXUIElement) -> Bool {
        var at = AX.element(e, kAXParentAttribute)
        for _ in 0..<8 { guard let a = at else { return false }; if CFEqual(a, outer) { return true }; at = AX.element(a, kAXParentAttribute) }
        return false
    }
    private func reads(_ e: AXUIElement, _ text: String, _ wait: Double) -> Bool {
        let end = Date().addingTimeInterval(wait), want = text.flat
        repeat {
            if let now = AX.get(e, kAXValueAttribute) as? String, now.flat == want { return true }
            Thread.sleep(forTimeInterval: 0.03)
        } while Date() < end
        return false
    }

    private func choose(_ r: Row, _ e: AXUIElement, _ value: String) throws {
        if r.value.lowercased() == value.lowercased() && !value.isEmpty { return }
        func items() -> [(AXUIElement, String)] {
            AX.elements(e, kAXChildrenAttribute).filter { AX.string($0, kAXRoleAttribute) == kAXMenuRole }.flatMap { AX.elements($0, kAXChildrenAttribute) }.map { ($0, (AX.string($0, kAXTitleAttribute) ?? "").flat) }.filter { !$0.1.isEmpty }
        }
        func close() { if let m = AX.elements(e, kAXChildrenAttribute).first { AX.perform(m, kAXCancelAction) } }
        var all = items()
        if all.isEmpty {
            // Opening it can keep the other app busy until the menu closes, so do not wait for its answer.
            DispatchQueue.global().async { AX.perform(e, kAXPressAction) }
            let end = Date().addingTimeInterval(1.2)
            while all.isEmpty && Date() < end { Thread.sleep(forTimeInterval: 0.04); all = items() }
        }
        let want = Words.joined(value)
        let hit = all.first { Words.joined($0.1) == want } ?? {
            let near = all.filter { let o = Words.joined($0.1); return !want.isEmpty && (o.hasPrefix(want) || o.count > 3 && want.hasPrefix(o) || o.count > 4 && alike(o, want) >= 0.85) }       // "wall clocks" is the Wall clock
            return near.count == 1 ? near[0] : nil
        }()
        guard let hit else {
            close()
            throw Trouble("\(r.name.json) has no option \(value.json). It has: \(all.prefix(40).map(\.1.json).joined(separator: ", "))")
        }
        // "Delete it" must not become "Delete all" by a near match, nor "Délete" the real one without a question.
        if Gate.sly(value, hit.1) { close(); throw Trouble("the option is called \(hit.1.json). Name it exactly") }
        if stopped() { close(); throw Halt() }
        AX.perform(hit.0, kAXPressAction)
        let end = Date().addingTimeInterval(1)
        while Date() < end {
            if ((AX.get(e, kAXValueAttribute) as? String) ?? AX.string(e, kAXTitleAttribute) ?? "").flat == hit.1 { return }
            Thread.sleep(forTimeInterval: 0.04)
        }
        throw Trouble("\(r.name.json) did not change to \(value.json)")
    }

    // MARK: keys. They go to this app only, so they work while it is behind another window.

    public func focus(_ r: Row) throws {
        try check(); try showing(); try mine()
        guard AX.set(try element(r), kAXFocusedAttribute, kCFBooleanTrue) == .success else { throw Trouble("\(r.name.json) does not take the cursor") }
    }

    public func key(_ combo: String) throws {
        guard let c = Chord(combo), let code = Keys.code(c.key) else { throw Trouble("there is no key called \(combo.json)") }
        try check(); try showing(); try mine()
        if Keys.ansi[c.key] != nil, c.mods.isDisjoint(with: [.cmd, .ctrl]) || c.key == "v" { try neverSecret() } else if c.key == "space" || c.erases { try neverSecret() }
        try showing(); try checkWriting()
        for down in [true, false] {
            guard let e = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: down) else { throw Trouble("the key could not be sent") }
            e.flags = c.flags
            e.postToPid(pid)
            Thread.sleep(forTimeInterval: 0.008)
        }
        Thread.sleep(forTimeInterval: 0.03)
    }

    // A dictation uses its own window handle so a new Pilot.arm() cannot
    // re-enable an older writer after Stop. Do not change a shared screen's
    // cancellation callback or bring a former window back to the front.
    private var writing: (permit: Locked<Bool>, field: AXUIElement?, target: Dictation.Target?)?
    public func writer(for target: Dictation.Target?, permit: Locked<Bool>) throws -> AXScreen {
        var field: AXUIElement?
        if let target {
            guard target.matches(self), let f = AX.element(root, kAXFocusedUIElementAttribute),
                  lock.withLock({ numbers[f] }) == target.field, !Self.secret(f),
                  target.focus?.native.map({ CFEqual($0.element, f) }) != false else {
                throw Trouble("the text box changed before I could write")
            }
            field = f
        }
        let copy = AXScreen(pid: pid, window: window, key: key, closed: closed)
        copy.writing = (permit, field, target)
        let stop = stopped
        copy.stopped = { !permit.wrappedValue || stop() }
        return copy
    }
    // A planner may type in an approved editor that doesn't support
    // dictation. Use the same isolated, per-chunk AX checks in either case.
    private var plannedPage: String?
    func type(_ text: String, into id: Int, on page: String) throws {
        guard let field = AX.element(root, kAXFocusedUIElementAttribute),
              lock.withLock({ numbers[field] }) == id, !Self.secret(field) else {
            throw Trouble("the text box changed before I could type")
        }
        let copy = try writer(for: nil, permit: Locked(wrappedValue: true))
        copy.writing?.field = field
        copy.plannedPage = page
        try copy.type(text)
    }

    // The live box has already passed editorBox. Planned typing pins the
    // approved field and page, but has no dictation target. Only dictation
    // may rely on a placeholder, with a separate selection check below.
    static func acceptsEditorWrite(_ box: Row, on screen: Screen, dictation target: Dictation.Target?) -> Bool {
        guard let target else { return !Gate.isShell(screen, box) }
        return target.acceptsEditor(box) && (!target.allowsRewrite || !Gate.isShell(screen, box))
    }

    private func checkWriting() throws {
        // A per-app grant can disappear after the last read. Recheck before
        // each pair of key events, including keys outside a dictation writer.
        try Trust.checkInput(ownWindow: pid == getpid(), denial: Trust.why(app, bundle))
        guard let writing else { return }
        if let plannedPage, plannedPage != currentPage { throw Trouble("the page changed while I was typing") }
        if let field = writing.field {
            if Gate.isEditor(self) {
                guard let box = editorBox(field, id: 0),
                      Self.acceptsEditorWrite(box, on: self, dictation: writing.target) else {
                    throw Trouble("I couldn't verify the editor's text box")
                }
            }
            guard NSWorkspace.shared.frontmostApplication?.processIdentifier == pid,
                  let here = AX.element(root, kAXFocusedWindowAttribute), CFEqual(here, window),
                  let now = AX.element(root, kAXFocusedUIElementAttribute), CFEqual(now, field), !Self.secret(now) else {
                throw Trouble("the text box changed while I was writing")
            }
            if let target = writing.target, !target.allowsRewrite {
                try target.validateMutation(selection: range(now))
            }
        }
        if !writing.permit.wrappedValue || stopped() { throw Halt() }
    }

    /// Keys go to the app, and there to the window that has the cursor. That has to be this one.
    private func mine() throws {
        if writing?.field != nil { return try checkWriting() }
        guard pid != getpid() else { return }
        func here() -> Bool {
            guard let f = AX.element(root, kAXFocusedWindowAttribute) else { return true }
            return CFEqual(f, window) || inside(f, window) || inside(window, f)
        }
        if here() { return }
        AX.perform(window, kAXRaiseAction); AX.set(window, kAXMainAttribute, kCFBooleanTrue)
        for _ in 0..<10 { Thread.sleep(forTimeInterval: 0.04); if here() { return } }
        throw Trouble("another window of \(app) has the cursor")
    }
    private func neverSecret() throws {
        // The cursor may be in a password box without anybody having said so. Terp never types there.
        if let f = AX.element(root, kAXFocusedUIElementAttribute), Self.secret(f) { throw Trouble("that is a password field, and I never type in those") }
    }
    /// Is the cursor in a page? There shift and return make a new line. In a Mac text box they do what return does, which may send, and option makes the line.
    private var inPage: Bool {
        guard var at = AX.element(root, kAXFocusedUIElementAttribute) else { return isBrowser }
        for _ in 0..<40 {
            if AX.string(at, kAXRoleAttribute) == "AXWebArea" { return true }
            guard let up = AX.element(at, kAXParentAttribute) else { return false }
            at = up
        }
        return false
    }
    /// In a page, a new line in a box of one line would send the form.
    static func oneLine(_ t: String) -> String { breaks.replace(t, " ") }
    private static let breaks = Rule(#"[ \t]*[\r\n]\s*"#)
    /// Planned typing also pins a field. Only dictation has a Target
    /// and must reject the raw insertion before any controls are normalized.
    static func typingLines(_ text: String, dictation: Dictation.Target?, single: Bool, tabs: Bool) throws -> [String] {
        try dictation?.validateInsertion(text)
        let typed = Lay.typed(text, tabs: tabs)
        return (single ? oneLine(typed) : typed).components(separatedBy: "\n")
    }
    public func type(_ text: String) throws {
        try check(); try showing(); try mine(); try neverSecret()
        let single = text.contains(where: \.isNewline) && inPage && ["AXTextField", "AXComboBox"].contains(AX.element(root, kAXFocusedUIElementAttribute).flatMap { AX.string($0, kAXRoleAttribute) } ?? "")
        let tabs = text.contains("\t") && !inPage && AX.element(root, kAXFocusedUIElementAttribute).flatMap { AX.string($0, kAXRoleAttribute) } == kAXTextAreaRole
        let lines = try Self.typingLines(text, dictation: writing?.target, single: single, tabs: tabs)
        let newLine = lines.count > 1 ? inPage ? "shift+return" : "alt+return" : ""
        for (n, line) in lines.enumerated() {
            if n > 0 { try key(newLine); try neverSecret() }        // a new line, never "send"
            var rest = Array(line.utf16)[...]
            while !rest.isEmpty {
                try check(); try neverSecret()          // the cursor may move while this is typed
                var take = min(16, rest.count)
                if take < rest.count, UTF16.isLeadSurrogate(rest[rest.startIndex + take - 1]) { take -= 1 }
                let part = Array(rest.prefix(take)); rest = rest.dropFirst(take)
                try showing(); try checkWriting()
                for down in [true, false] {
                    guard let e = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: down) else { throw Trouble("the text could not be typed") }
                    e.flags = []
                    e.keyboardSetUnicodeString(stringLength: part.count, unicodeString: part)
                    e.postToPid(pid)
                }
                Thread.sleep(forTimeInterval: 0.006)
            }
        }
    }

    // MARK: what is selected

    private func holder() -> (AXUIElement, String)? {
        guard !vault, !isClosed, var at = AX.element(root, kAXFocusedUIElementAttribute), !Self.secret(at) else { return nil }
        for _ in 0..<30 {               // in a page it is often the page itself that knows
            if let t = AX.string(at, kAXSelectedTextAttribute), !t.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { return (at, t) }
            guard let up = AX.element(at, kAXParentAttribute), AX.string(up, kAXRoleAttribute) != kAXWindowRole else { return nil }
            at = up
        }
        return nil
    }
    public var selection: String? { holder()?.1 }
    public var textRange: NSRange? {
        guard !vault, !isClosed, let f = liveField(), !Self.secret(f) else { return nil }
        return range(f)
    }

    private func range(_ e: AXUIElement) -> NSRange? {
        var r = CFRange()
        guard let v = AX.get(e, kAXSelectedTextRangeAttribute), CFGetTypeID(v) == AXValueGetTypeID(), AXValueGetValue(v as! AXValue, .cfRange, &r), (0..<1 << 40).contains(r.location), (0..<1 << 40).contains(r.length) else { return nil }          // some say "not found" with the largest number there is
        return NSRange(location: r.location, length: r.length)
    }
    private func select(_ e: AXUIElement, _ at: Int, _ n: Int) -> Bool {
        var r = CFRange(location: at, length: n)
        return AXValueCreate(.cfRange, &r).map { AX.set(e, kAXSelectedTextRangeAttribute, $0) == .success } ?? false
    }
    private func has(_ e: AXUIElement) -> Bool { AX.element(root, kAXFocusedUIElementAttribute).map { CFEqual($0, e) || inside($0, e) } ?? false }

    public func replace(_ text: String) throws -> () throws -> Void {
        try check(); try showing(); try mine(); try neverSecret()
        guard let (e, old) = holder() else { throw Trouble("nothing is selected") }
        func all() -> NSString? { AX.get(e, kAXValueAttribute) as? NSString }
        func put(_ t: String) throws {
            try showing()
            if AX.settable(e, kAXSelectedTextAttribute), AX.set(e, kAXSelectedTextAttribute, t as CFString) == .success { return }
            guard has(e) else { throw Trouble("the cursor went somewhere else") }
            if t.isEmpty { try key("delete") } else { try type(t) }
        }
        let n = (old as NSString).length
        guard AX.settable(e, kAXValueAttribute) || AX.settable(e, kAXSelectedTextAttribute), let r = range(e), r.length == n, let was = all(), r.location + n <= was.length, was.substring(with: NSRange(location: r.location, length: n)) == old else { throw Trouble("the selected text can't be changed here") }
        // With a little of what stands before and after it, so that it is this place and no other that looks the same.
        let from = max(0, r.location - 40), left = was.substring(with: NSRange(location: from, length: r.location - from)), right = was.substring(with: NSRange(location: r.location + n, length: min(40, was.length - r.location - n)))
        func stands(_ t: String) -> Bool { let whole = left + t + right, k = (whole as NSString).length; return all().map { from + k <= $0.length && $0.substring(with: NSRange(location: from, length: k)) == whole } ?? false }
        func waits(_ t: String, _ long: Int) -> Bool { for _ in 0..<30 { if stands(t), all()?.length == long { return true }; Thread.sleep(forTimeInterval: 0.03) }; return false }
        let k = (text as NSString).length
        try put(text)
        guard waits(text, was.length - n + k) else { throw Unsure("\(app) does not show the new text as I wrote it") }
        return { [self] in
            try check(); try showing(); try mine(); try neverSecret()
            guard stands(text), let now = all()?.length else { throw Trouble("that text was changed since I wrote it, so I left it alone") }
            try showing()
            AX.set(e, kAXFocusedAttribute, kCFBooleanTrue)
            guard has(e), select(e, r.location, k) else { throw Trouble("the old text could not be put back") }
            try put(old)
            guard waits(old, now - k + n) else { throw Unsure("the window does not show the old text") }
        }
    }

    /// What was typed last goes away again, if it still stands right before the cursor.
    public func retract(_ text: String) throws {
        try check(); try showing(); try mine(); try neverSecret()
        try writing?.target?.validateMutation(selection: nil, retracting: true)
        guard let e = AX.element(root, kAXFocusedUIElementAttribute), let r = range(e), r.length == 0, let all = AX.get(e, kAXValueAttribute) as? NSString else { throw Trouble("I can't see what stands before the cursor here, so I left it alone") }
        for t in [text, text.trimmingCharacters(in: .whitespaces)] {
            let n = (t as NSString).length
            guard n > 0, r.location >= n, r.location <= all.length, all.substring(with: NSRange(location: r.location - n, length: n)) == t else { continue }
            let from = r.location - n
            try checkWriting()
            if select(e, from, n) {          // one Delete, and only for exactly these words
                var sure = false
                for _ in 0..<15 where !sure { if let now = range(e), now.location == from, now.length == n { sure = true } else { Thread.sleep(forTimeInterval: 0.02) } }
                guard sure else { _ = select(e, r.location, 0); throw Trouble("I could not mark what I wrote, so I left it alone") }
                try key("delete")
            } else { for _ in t { try check(); try key("delete") } }
            for _ in 0..<30 { if (AX.get(e, kAXValueAttribute) as? NSString)?.length == all.length - n { return }; Thread.sleep(forTimeInterval: 0.03) }
            throw Unsure("\(app) does not show that it is gone")
        }
        throw Trouble("something else stands before the cursor now, so I left it alone")
    }

    public func before(_ n: Int) -> String? {
        guard !vault, !isClosed, let e = AX.element(root, kAXFocusedUIElementAttribute), !Self.secret(e), let r = range(e), let all = AX.get(e, kAXValueAttribute) as? NSString, r.location <= all.length else { return nil }
        let from = max(0, r.location - n)
        return all.substring(with: NSRange(location: from, length: r.location - from))
    }

    public func twin() -> Screen {
        let copy = AXScreen(pid: pid, window: window, key: key, closed: closed)
        copy.hintWake = hintWake
        return copy
    }

    // MARK: scrolling

    /// A page in a browser, or in an app made of one. `off`: what is in it, but not in sight.
    private struct Page { let element: AXUIElement; var area: CGRect, off: [(e: AXUIElement, at: CGRect)] }
    private var page: Page?

    // A watch can compare the identities from two readers of one window,
    // but cannot use them to read or act on the underlying control.
    struct WatchIdentity: Equatable {
        fileprivate let element: AXUIElement
        static func == (a: Self, b: Self) -> Bool { CFEqual(a.element, b.element) }
    }

    func watchIdentity(selected: Int?) -> WatchIdentity? {
        lock.withLock {
            guard let selected else { return page.map { WatchIdentity(element: $0.element) } }
            // A native strip read assigns numbers without replacing the page rows.
            let tab = elements[selected] ?? numbers.first(where: { $0.value == selected })?.key
            return tab.map { WatchIdentity(element: $0) }
        }
    }

    public var scrollAnchor: Int? {
        lock.withLock { (scroller ?? page?.element).map { number($0) } }
    }

    /// Never says it scrolled when nothing moved: browsers silently drop a turn of the wheel that is sent to them.
    public func scroll(_ to: String) throws {
        try check(); try showing()
        let creep = to.hasPrefix("creep"), up = to.hasSuffix("up") || to == "top", far = to == "top" || to == "bottom"
        func now() -> (AXUIElement?, Page?) { lock.withLock { (scroller, page) } }          // somebody else may be reading this window
        var (pane, leaf) = now()
        if pane == nil && leaf == nil || !creep && (isBrowser || leaf != nil) { try read(); (pane, leaf) = now() }
        // The scroll bar, unless it belongs to something beside the page.
        if let s = pane, leaf.map({ l in AX.frame(s).map { let i = $0.intersection(l.area); return !i.isNull && i.width * i.height > 0.8 * l.area.width * l.area.height } ?? false }) ?? true,
           let bar = AX.element(s, kAXVerticalScrollBarAttribute), let now = (AX.get(bar, kAXValueAttribute) as? NSNumber)?.doubleValue {
            var part = 0.25
            if let doc = AX.elements(s, kAXContentsAttribute).first.flatMap(AX.frame) ?? AX.elements(s, kAXChildrenAttribute).first.flatMap(AX.frame), let port = AX.frame(s), doc.height > port.height { part = port.height * 0.85 / (doc.height - port.height) }
            if creep { part *= 0.006 }
            let aim = far ? up ? 0 : 1 : min(1, max(0, now + (up ? -part : part)))
            try showing()
            if AX.set(bar, kAXValueAttribute, aim as CFNumber) == .success { return }
        }
        if creep { return try crawl(up) }
        let before = marks()
        if turn(up, far, before) {
            if far { for _ in 0..<5 { try check(); try read(); try showing(); if !turn(up, true, marks()) { break } } }
            return
        }
        try check(); try showing()
        if !far, wheel(up, Int32(max(200, frame.height * 0.7))), moved(before) { return }
        if focused()?.kind.holdsText != true {
            try key(far ? up ? "cmd+up" : "cmd+down" : up ? "pageup" : "pagedown")
            if moved(before) { return }
        }
        guard before.isEmpty else { throw Trouble(up ? "nothing moved, so this may be the top already" : "nothing moved, so this may be the end already") }
        roll(up, Int32(max(200, frame.height * 0.7)))?.postToPid(pid)
        throw Unsure("I can't see whether \(app) scrolled")
    }

    /// A few things in sight, and where they are. If one of them is somewhere else later, the window has moved.
    private func marks() -> [(e: AXUIElement, at: CGRect)] {
        let (all, area) = lock.withLock { (rows.compactMap { r in elements[r.id].map { ($0, r) } }, page?.area) }
        let there = all.filter { area == nil || $0.1.web }
        return stride(from: 0, to: there.count, by: max(1, there.count / 8)).compactMap { i in AX.frame(there[i].0).map { (there[i].0, $0) } }
    }
    private func moved(_ was: [(e: AXUIElement, at: CGRect)], _ wait: Double = 0.7) -> Bool {
        guard !was.isEmpty else { return false }
        let end = Date().addingTimeInterval(wait)
        repeat {
            for m in was { if let f = AX.frame(m.e), abs(f.minY - m.at.minY) > 5 { return true } }
            Thread.sleep(forTimeInterval: 0.04)
        } while Date() < end && !stopped()
        return false
    }

    /// Asks the page to show something that is about a page further on. This is how screen readers do it, and it works behind other windows, too.
    private func turn(_ up: Bool, _ far: Bool, _ was: [(e: AXUIElement, at: CGRect)]) -> Bool {
        guard let p = lock.withLock({ page }), p.area.height > 40 else { return false }
        let ahead = p.off.filter { up ? $0.at.midY < p.area.minY : $0.at.midY > p.area.maxY }
        guard !ahead.isEmpty else { return false }
        let aim = p.area.midY + (up ? -1 : 1) * p.area.height * 0.8
        let to = far ? ahead.max { abs($0.at.midY - aim) < abs($1.at.midY - aim) }! : ahead.min { abs($0.at.midY - aim) < abs($1.at.midY - aim) }!
        var e = to.e, at = to.at
        for _ in 0..<8 where at.height > p.area.height * 0.5 {          // a whole article: something in it
            let kids = AX.elements(e, kAXChildrenAttribute).prefix(60).compactMap { k in AX.frame(k).map { (k, $0) } }.filter { $0.1.height > 1 && (up ? $0.1.midY < p.area.minY : $0.1.midY > p.area.maxY) }
            guard let k = far ? kids.max(by: { abs($0.1.midY - aim) < abs($1.1.midY - aim) }) : kids.min(by: { abs($0.1.midY - aim) < abs($1.1.midY - aim) }) else { break }
            (e, at) = k
        }
        AX.perform(e, "AXScrollToVisible")
        return moved(was)
    }

    private func roll(_ up: Bool, _ n: Int32) -> CGEvent? {
        let e = CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 1, wheel1: up ? n : -n, wheel2: 0, wheel3: 0)
        e?.location = CGPoint(x: frame.midX, y: frame.midY)
        return e
    }
    /// A real turn of the wheel goes to whatever lies under the mouse. So only if that is this window.
    private func wheel(_ up: Bool, _ n: Int32) -> Bool {
        guard pid != getpid(), let at = CGEvent(source: nil)?.location, frame.contains(at) else { return false }
        var hit: AXUIElement?, owner: pid_t = 0
        AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(at.x), Float(at.y), &hit)
        guard let hit, AXUIElementGetPid(hit, &owner) == .success, owner == pid, AX.element(hit, kAXWindowAttribute).map({ CFEqual($0, window) }) ?? false, let e = roll(up, n) else { return false }
        e.location = at
        e.post(tap: .cghidEventTap)
        return true
    }
    /// A page without a scroll bar, a little at a time: with the wheel while the mouse is over it, otherwise a part of the page every few seconds.
    @Locked private var crawled = Date.distantPast
    private func crawl(_ up: Bool) throws {
        if wheel(up, 3) { return }
        guard Date().timeIntervalSince(crawled) > 3 else { return }
        try read(); let before = marks()
        if !turn(up, false, before) { try key(up ? "pageup" : "pagedown"); if !moved(before) { throw Trouble("nothing moves any more") } }
        crawled = Date()
    }

    // MARK: menus

    private func titled(_ e: AXUIElement) -> String { (AX.string(e, kAXTitleAttribute) ?? "").flat }
    private func below(_ e: AXUIElement) -> [AXUIElement] { AX.elements(e, kAXChildrenAttribute).flatMap { AX.string($0, kAXRoleAttribute) == kAXMenuRole ? AX.elements($0, kAXChildrenAttribute) : [$0] } }

    private static let asked = [kAXTitleAttribute, kAXChildrenAttribute, kAXMenuItemCmdCharAttribute, kAXMenuItemCmdModifiersAttribute, kAXMenuItemCmdVirtualKeyAttribute, kAXRoleAttribute]
    /// The shortcut of a menu command. The modifiers are what macOS calls them: command is there unless the 8 is set.
    static func shortcut(_ char: String?, _ mods: Int, _ code: Int?) -> Chord? {
        var m: Set<Chord.Mod> = mods & 8 == 0 ? [.cmd] : []
        if mods & 1 != 0 { m.insert(.shift) }; if mods & 2 != 0 { m.insert(.alt) }; if mods & 4 != 0 { m.insert(.ctrl) }
        if let c = char?.lowercased(), !c.isEmpty {
            if let k = ["\r": "return", "\u{3}": "return", "\u{8}": "delete", "\u{7f}": "delete", "\u{1b}": "escape", " ": "space", "\t": "tab"][c] { return Chord(m, k) }
            if Keys.ansi[c] != nil { return Chord(m, c) }
        }
        return code.flatMap { n in Keys.fixed.first { Int($0.value) == n && n != 0 }?.key }.map { Chord(m, $0) }
    }
    private func readMenus() {
        lock.lock(); defer { lock.unlock() }
        if menus != nil, Date().timeIntervalSince(menusAt) < 30 { return }
        guard !vault, let bar = AX.element(root, kAXMenuBarAttribute) else { return }
        var out: [[String]] = [], keys: [(Chord, [String])] = []
        let end = Date().addingTimeInterval(0.8)
        func item(_ e: AXUIElement, _ path: [String]) {
            guard Date() < end, out.count < 700, let v = AX.many(e, Self.asked), v.count == Self.asked.count else { return }
            let name = (v[0] as? String ?? "").flat
            guard !name.isEmpty else { return }
            let kids = (v[1] as? [AXUIElement] ?? []).flatMap { AX.elements($0, kAXChildrenAttribute) }
            if kids.isEmpty || path.count > 1 {
                out.append(path + [name])
                if let c = Self.shortcut(v[2] as? String, (v[3] as? NSNumber)?.intValue ?? 0, (v[4] as? NSNumber)?.intValue) { keys.append((c, path + [name])) }
            } else { kids.prefix(30).forEach { item($0, path + [name]) } }
        }
        for top in AX.elements(bar, kAXChildrenAttribute).dropFirst() {          // not the Apple menu: shutting down is not for here
            let name = titled(top)
            below(top).forEach { item($0, [name]) }
        }
        // An unfinished list would take a shortcut for unknown. It is made again soon.
        menus = out; shortcuts = keys; menusAt = Date() < end && out.count < 700 ? Date() : Date().addingTimeInterval(-27)
    }
    /// Every command in the menu bar, as full paths. Nothing has to be opened for this.
    public func menuCommands() -> [[String]] {
        if isClosed { return [] }
        readMenus()
        let all = lock.withLock { menus ?? [] }
        return closed.isEmpty ? all : all.filter { !$0.dropFirst().contains(where: closed.names) }          // the History and Window menus name pages
    }
    /// What this shortcut does in this app: the menu command, with its path.
    public func command(_ c: Chord) -> [String]? { readMenus(); return lock.withLock { shortcuts.first { $0.0 == c }?.1 } }
    public func shortcut(_ path: [String]) -> String? { readMenus(); return lock.withLock { shortcuts.first { $0.1 == path }?.0.signs } }
    public func spot(_ path: [String]) -> (at: CGRect, name: String, last: Bool)? {
        guard let bar = AX.element(root, kAXMenuBarAttribute) else { return nil }
        var level = AX.elements(bar, kAXChildrenAttribute), out: (CGRect, String, Bool)?
        for (i, name) in path.enumerated() {
            guard let e = level.first(where: { titled($0) == name }), let f = AX.frame(e), f.width > 1, f.height > 1 else { break }
            out = (f, name, i == path.count - 1)
            guard AX.get(e, kAXSelectedAttribute) as? Bool == true else { break }          // that menu is not open
            level = below(e)
        }
        return out
    }

    private func only(_ all: [AXUIElement]) -> AXUIElement? { all.count == 1 ? all[0] : nil }

    static func exactMenuItem<T>(_ title: String, in items: [T], named: (T) -> String?) throws -> T {
        let matches = items.filter { named($0) == title }
        guard matches.count == 1 else { throw Trouble("I could not verify a unique \(title) menu item in Chrome") }
        return matches[0]
    }

    // A shortcut is evidence for a localized command, never a key to send.
    // A remapped shortcut, a page title in History or a submenu cannot qualify.
    static let newTabMenus = [
        ["File", "New Tab"], ["Ablage", "Neuer Tab"], ["Datei", "Neuer Tab"],
        ["Fichier", "Nouvel onglet"], ["Archivo", "Nueva pestaña"], ["File", "Nuova scheda"],
        ["Arquivo", "Nova guia"], ["Ficheiro", "Novo separador"], ["文件", "打开新的标签页"]
    ]
    static func chromeTabPath(_ s: Screen) -> [String]? {
        guard s.bundle == "com.google.Chrome", s.isBrowser, !s.isClosed else { return nil }
        let paths = s.menuCommands().filter { newTabMenus.contains($0) }
        guard paths.count == 1, let path = paths.first else { return nil }
        let command = s.command(Chord([.cmd], "t"))
        return command == path || (command == nil && path == ["File", "New Tab"]) ? path : nil
    }

    static func chromeTabShortcut(_ path: [String], char: String?, modifiers: Int?) -> Bool {
        if char == nil && modifiers == nil { return path == ["File", "New Tab"] }
        return modifiers == 0 && char?.lowercased() == "t"
    }

    /// Home remembers the last real app. Only relinquish our own foreground,
    /// and only for the same window Chrome already had selected.
    static func prepareChrome<T: Equatable>(_ pid: pid_t, window: T, home: pid_t, front: () -> pid_t?,
                                            selected: () -> T?, activate: () throws -> Void) throws {
        guard let owner = front(), owner == pid || owner == home, selected() == window, front() == owner else {
            throw Trouble("the Chrome window changed")
        }
        if owner == home { try activate() }
    }

    /// A focused-window lookup can take time. Check the foreground process on both sides of it.
    static func pressInChrome<T: Equatable>(_ pid: pid_t, window: T, front: () -> pid_t?, focused: () -> T?, press: () throws -> Void) throws {
        guard front() == pid, let current = focused(), current == window, front() == pid else {
            throw Trouble("the Chrome window changed")
        }
        try press()
    }

    public func pressChromeNewTab(_ path: [String]) throws {
        try check(); try showing()
        guard bundle == "com.google.Chrome", Self.newTabMenus.contains(path) else {
            throw Trouble("I could not verify Chrome's New Tab command")
        }
        try Self.prepareChrome(pid, window: window, home: getpid(), front: { NSWorkspace.shared.frontmostApplication?.processIdentifier },
                               selected: { AX.element(self.root, kAXFocusedWindowAttribute) ?? AX.element(self.root, kAXMainWindowAttribute) }) {
            if self.stopped() { throw Halt() }
            try Front.bring(self.pid, self.app) { try self.check() }
        }
        try check()
        guard let bar = AX.element(root, kAXMenuBarAttribute) else {
            throw Trouble("I could not verify Chrome's menu bar")
        }
        func title(_ item: AXUIElement) -> String? { AX.string(item, kAXTitleAttribute) }
        let file = try Self.exactMenuItem(path[0], in: AX.elements(bar, kAXChildrenAttribute), named: title)
        let menus = AX.elements(file, kAXChildrenAttribute)
        guard AX.string(file, kAXRoleAttribute) == kAXMenuBarItemRole, menus.count == 1,
              AX.string(menus[0], kAXRoleAttribute) == kAXMenuRole else { throw Trouble("Chrome's File menu changed") }
        let item = try Self.exactMenuItem(path[1], in: AX.elements(menus[0], kAXChildrenAttribute), named: title)
        var owner: pid_t = 0
        guard AXUIElementGetPid(item, &owner) == .success, owner == pid,
              AX.string(item, kAXRoleAttribute) == kAXMenuItemRole, AX.get(item, kAXEnabledAttribute) as? Bool == true,
              title(file) == path[0], title(item) == path[1],
              Self.chromeTabShortcut(path, char: AX.string(item, kAXMenuItemCmdCharAttribute),
                                     modifiers: (AX.get(item, kAXMenuItemCmdModifiersAttribute) as? NSNumber)?.intValue)
        else { throw Trouble("Chrome's New Tab command changed") }
        covered.at = .distantPast
        try check()
        try Self.pressInChrome(pid, window: window, front: { NSWorkspace.shared.frontmostApplication?.processIdentifier },
                               focused: { AX.element(self.root, kAXFocusedWindowAttribute) }) {
            if self.stopped() { throw Halt() }
            try showing()
            let got = AX.perform(item, kAXPressAction)
            self.lock.withLock { self.menus = nil }
            guard got == .success || got == .cannotComplete else { throw Unsure("Chrome did not confirm the New Tab command") }
        }
    }

    public func menu(_ path: [String]) throws {
        try check(); try showing()
        guard path.count > 1, let bar = AX.element(root, kAXMenuBarAttribute) else { throw Trouble("give the full path of the menu command") }
        var level = Array(AX.elements(bar, kAXChildrenAttribute).dropFirst()), at: AXUIElement?
        for name in path {
            let want = Words.joined(name)
            guard let hit = level.first(where: { titled($0) == name }) ?? only(level.filter { !want.isEmpty && Words.joined(titled($0)) == want }) else { throw Trouble("there is no menu command \(name.json) there") }
            if titled(hit) != name, Gate.sly(name, titled(hit)) { throw Trouble("the menu command is called \(titled(hit).json). Name it exactly") }
            at = hit; level = below(hit)
        }
        guard let at else { return }
        try check(); try mine()
        if Words.clean(path.last!).contains("paste") { try neverSecret() }
        guard AX.get(at, kAXEnabledAttribute) as? Bool ?? true else { throw Trouble("the menu command \(path.last!.json) is greyed out right now") }
        try showing()
        let got = AX.perform(at, kAXPressAction)
        lock.withLock { menus = nil }           // "Show Sidebar" may be "Hide Sidebar" now
        if got == .failure { throw Unsure("\(app) reported a problem with the menu command \(path.last!.json)") }
        guard [.success, .cannotComplete].contains(got) else { throw Trouble("the menu command \(path.last!.json) could not be chosen") }
    }

    // MARK: the window itself

    public var place: CGRect? { AX.frame(window) }
    public func move(to r: CGRect) throws {
        try check()
        var got = CGRect.zero
        // A browser that was asked for its page (AXEnhancedUserInterface) glides there, so what it says at first is somewhere on the way.
        for _ in 0..<2 {
            try showing()
            AX.move(window, to: r); got = .null
            for _ in 0..<10 { let f = AX.frame(window) ?? .zero; if f == got { break }; got = f; Thread.sleep(forTimeInterval: 0.05) }
            if abs(got.minX - r.minX) < 2, abs(got.minY - r.minY) < 2, abs(got.width - r.width) < 2, abs(got.height - r.height) < 2 { return }
        }
        // Many windows have a smallest or largest size, but they have to end up in that place.
        if abs(got.minX - r.minX) > 40 || abs(got.minY - r.minY) > 40 { throw Trouble("that window does not let itself be moved") }
    }
    private var before: CGRect?
    public func window(_ act: String) throws {
        try check(); try showing()
        // The part of each screen that is not menu bar or Dock, counted from the top left.
        let all = onMain { () -> [(whole: CGRect, free: CGRect)] in
            let top = NSScreen.screens.first?.frame.height ?? 0, flip = { (f: CGRect) in CGRect(x: f.minX, y: top - f.maxY, width: f.width, height: f.height) }
            return NSScreen.screens.map { (flip($0.frame), flip($0.visibleFrame)) }
        }
        let now = AX.frame(window) ?? frame
        guard let a = all.max(by: { $0.whole.intersection(now).size.area < $1.whole.intersection(now).size.area })?.free else { throw Trouble("there is no screen") }
        func put(_ r: CGRect) throws {
            before = now
            try move(to: r)
        }
        try showing()
        switch act {
        case "minimize": guard AX.set(window, kAXMinimizedAttribute, kCFBooleanTrue) == .success else { throw Trouble("that window cannot be minimized") }
        case "maximize": try put(a)
        case "restore": if let b = before { try move(to: b) } else { throw Trouble("I did not move that window") }
        case "left half": try put(CGRect(x: a.minX, y: a.minY, width: a.width / 2, height: a.height))
        case "right half": try put(CGRect(x: a.midX, y: a.minY, width: a.width / 2, height: a.height))
        case "left third", "left two thirds", "right third", "right two thirds":
            let w = (a.width * (act.hasSuffix("two thirds") ? 2 : 1) / 3).rounded()
            try put(CGRect(x: act.hasPrefix("left") ? a.minX : a.maxX - w, y: a.minY, width: w, height: a.height))
        case "other screen":
            guard all.count > 1, let i = all.firstIndex(where: { $0.free == a }) else { throw Trouble("there is only one screen") }
            let o = all[(i + 1) % all.count].free               // with three, it goes round
            let z = CGSize(width: min(now.width, o.width), height: min(now.height, o.height))
            func along(_ v: CGFloat, _ free: CGFloat, _ room: CGFloat) -> CGFloat { free > 1 ? min(1, max(0, v / free)) * room : 0 }      // as far from the edges as before
            try put(CGRect(x: o.minX + along(now.minX - a.minX, a.width - now.width, o.width - z.width), y: o.minY + along(now.minY - a.minY, a.height - now.height, o.height - z.height), width: z.width, height: z.height))
        case "full screen", "leave full screen":
            guard AX.set(window, "AXFullScreen", act == "full screen" ? kCFBooleanTrue : kCFBooleanFalse) == .success else { throw Trouble("that window cannot go full screen") }
        case "close":
            guard let b = AX.element(window, kAXCloseButtonAttribute) else { throw Trouble("that window has no close button") }
            guard [.success, .cannotComplete].contains(AX.perform(b, kAXPressAction)) else { throw Trouble("that window did not close") }
        default: throw Trouble("I can't do \(act.json) with a window")
        }
    }
    public func touch(_ t: Touch) throws { try check(); try showing(); try mine(); try Front.touch(t, pid, app, closed, showing) }
    public func called(_ at: CGPoint) -> String? {
        // First what lies on top there now, which may be a sheet over the rows.
        (pid == getpid() ? nil : Front.name(at)) ?? rows.filter { ($0.kind.pressable || $0.kind.holdsText) && $0.frame.contains(at) }.min { $0.frame.size.area < $1.frame.size.area }?.name
    }
    public func raise() {
        AX.set(window, kAXMinimizedAttribute, kCFBooleanFalse)          // first out of the Dock: what lies there cannot come to the front
        AX.perform(window, kAXRaiseAction)
        Front.activate(pid)
    }
}
/// For the parts of AppKit that belong to the main thread.
func onMain<T>(_ f: () -> T) -> T { Thread.isMainThread ? f() : DispatchQueue.main.sync(execute: f) }
extension CGSize { var area: CGFloat { width * height } }

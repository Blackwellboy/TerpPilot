import Foundation

/// The last thing that was pressed, and the window right before it. A press can go nowhere without a word: something lies over the button, the form says no, a message comes up,
/// the page is not ready. This is found by comparing the window before and after, and costs no question to a brain. What came up is passed on word for word. It can never approve anything.
struct Press {
    let step: Step, name: String, kind: Kind?, key: Int
    private let title: String, url: String, looks: [Int: String], words: Set<String>, written: [String], asked: Bool
    /// Something was written since, so the same press again is a new one.
    var edited = false
    /// The brain said it was done, and the window did not show it.
    var doubt = false
    /// What was passed on already.
    var told: Set<String> = []
    /// The last thing that read like a no.
    var no: String?

    init(_ step: Step, _ row: Row?, _ s: Screen) {
        self.step = step; kind = row?.kind; key = s.key; title = s.title; url = s.url; asked = s.dialog != nil
        name = (row?.name ?? (step.act == "menu" ? step.strings("path").last : step.string("keys")) ?? "").flat.cut(60)
        looks = Self.looks(s); words = Set(Self.texts(s).map { $0.lowercased() })
        written = s.rows.filter { $0.kind.holdsText }.map { $0.value.flat.lowercased() }.filter { $0.count > 2 }
    }
    private static func looks(_ s: Screen) -> [Int: String] { Dictionary(s.rows.map { ($0.id, $0.looks) }, uniquingKeysWith: { a, _ in a }) }
    private static func texts(_ s: Screen) -> [String] { s.rows.filter { $0.kind == .text }.map(\.label.flat).filter { !$0.isEmpty } }

    /// Words that say no, in what came up. A wrong guess costs one more look, never a wrong step.
    private static let wrong = Rule(#"\b(?:errors?|invalid|incorrect|wrong|fail(?:ed|ure|s)?|denied|expired|rejected|declined|unavailable|unable to|required|mandatory|missing|cannot|(?:can|could|did|does|do|is|was|were|has|have|must|may|should)(?:n['’]t| not)|not (?:yet |been )?(?:\w+ed|sent|found|possible|valid|a valid)|too (?:long|short|large|big|small|many|few|weak)|already (?:taken|exists?|in use|used|booked)|must (?:be|have|contain|match)|has to be|try again|(?:log|sign) in (?:again|to|first)|please (?:enter|select|choose|fill|check|provide|correct|add|pick|tick|specify|complete)|no longer|fehler\w*|ungültig\w*|erforderlich|fehlgeschlagen|bitte (?:geben|wählen|füllen)|pflichtfeld|obligatori[oa]s?|inválid[oa]s?|erreurs?|invalides?|obligatoires?|échoué\w*|errore|obbligatori[oa]|verplicht|ongeldig\w*|obrigatóri[oa])\b"#, .caseInsensitive)
    private static let fine = Rule(#"\b(?:no|0|zero|without(?: any)?)\s+(?:\w+\s+)?(?:errors?|problems?|failures?|issues?)\b"#, .caseInsensitive)
    private static let waits = Rule(#"\W*(?:please wait|one moment|(?:loading|saving|sending|submitting|uploading|processing|working|verifying|checking|posting|updating|deleting|creating|connecting|publishing|signing in|placing)(?: (?!was|is|done)[\w'’]+){0,4})\s*(?:\.{2,3}|…)\W*"#, .caseInsensitive)
    /// Twice is not the same as once, even when the first press can be seen to have done something.
    private static let commits = Rule(#"\b(?:save|add|create|send|submit|post|publish|book|order|pay|buy|confirm|register|sign up|upload|import|apply|insert|duplicate|delete|remove|invite|reply|share)\b"#, .caseInsensitive)
    /// Once more does no harm.
    private static let harmless = Rule(#"\b(?:more|next|previous|back|forward|open|show|view|expand|collapse|menu|refresh|reload|search|close|dismiss|cancel|play|pause|zoom|scroll)\b"#, .caseInsensitive)
    /// These often leave nothing to see.
    private static let silent = Rule(#"\b(?:copy|play|pause|mute|unmute|next|previous|volume|print|refresh|reload|bold|italic|underline)\b"#, .caseInsensitive)
    static func bad(_ t: String) -> Bool { wrong.has(fine.replace(t, " ")) }
    var isSilent: Bool { Self.silent.has(name) }

    private func fresh(_ s: Screen) -> [String] {
        var seen = words
        return Self.texts(s).filter { seen.insert($0.lowercased()).inserted }
    }
    /// Did anything in the window become different?
    func moved(_ s: Screen) -> Bool { s.key != key || s.title != title || s.url != url || (s.dialog != nil) != asked || Self.looks(s) != looks || !fresh(s).isEmpty }
    /// Does it say itself that it is not finished yet?
    func isBusy(_ s: Screen) -> Bool { s.key == key && fresh(s).contains { Self.waits.full($0) != nil } }

    /// A dialog that was not there before, in its own words.
    func dialog(_ s: Screen) -> String? {
        guard let d = s.dialog, s.key != key || !asked else { return nil }
        let t = d.joined(separator: " ").flat
        return (t.isEmpty ? s.title.flat : t).cut(300)
    }
    /// What came up and reads like a no, or like a question. Nothing if there is so much new that it is another page.
    func complaint(_ s: Screen) -> String? {
        if let d = dialog(s) { return Self.bad(d) || d.contains("?") ? d : nil }
        let new = fresh(s)
        guard s.key == key, s.url == url, new.count <= 14 else { return nil }
        let hits = new.filter { t in
            // The user's own words, now shown as a message or in a list, can say "wrong" as well.
            let k = t.lowercased()
            guard t.count <= 240, !written.contains(where: { $0.contains(k) && 2 * k.count > $0.count || $0.contains(k) && k.count > 11 }) else { return false }
            return Self.bad(written.reduce(k) { $0.replacingOccurrences(of: $1, with: " ") })
        }
        return hits.isEmpty ? nil : hits.prefix(2).joined(separator: " / ").cut(300)
    }
    /// Is that still to be read there?
    func says(_ t: String, _ s: Screen) -> Bool { complaint(s) == t }

    /// The same control once more, although nobody knows what came of the first time?
    func isAgain(_ step: Step, _ row: Row?, _ s: Screen) -> Bool {
        guard !edited, s.key == key, step.act == self.step.act, !Self.harmless.has(name) else { return false }
        switch step.act {
        case "click": return kind == .button && row?.kind == .button && row?.name.flat.cut(60) == name && step.id == self.step.id
        case "menu": return step.strings("path") == self.step.strings("path")
        default: return false
        }
    }
    var isCommit: Bool { Self.commits.has(name) }
}

/// A form submission can reach the service with little visible change.
/// Only a fresh, affirmative status on the same site can confirm it.
struct WebCreation {
    static let resource = #"(?:(?:compute )?instance|resource|server|cluster|database|deployment|virtual machine|vm)"#
    private static let noun = Rule(#"\b\#(resource)\b"#)
    private static let created = Rule(#"(?:(?:(?:your|the) )?\#(resource)(?: was| has been)? (?:successfully )?created(?: successfully)?|created successfully|successfully created (?:the |an? )?\#(resource))"#)
    static let uncertain = "I couldn't verify whether Create went through. Check the resource list before trying again."
    private let key: Int
    private let origin: String?
    enum Tab: Equatable { case unavailable, standalone, selected(Int) }
    private let tab: Tab
    private let expected: String?
    private let earlier: Set<String>
    private let submittedScope: [String]
    private let submittedQuery: [URLQueryItem]
    private let submittedRoute: Route
    var entry: CreationJournal.Entry?
    var verified = false

    // Only a specific button can separate two kinds of resources. A generic
    // Create, or a different name for a VM, cannot bypass an earlier warning.
    static func resourceKind(_ button: String) -> CreationJournal.Resource? {
        switch subject(button) {
        case "instance", "server", "virtual machine": return .compute
        case "database": return .database
        case "cluster": return .cluster
        case "deployment": return .deployment
        default: return nil
        }
    }

    // Only the journal's local keyed tag survives the call. Keep the URL,
    // including an account query, and visible scope choices. Omit transient
    // accessibility numbers, native tabs, cursor and other unrelated text.
    private static let scopeName = #"(?:account|tenant|project|subscription|organi[sz]ation|workspace|region|location|zone|compartment|namespace|resource[ _-]?group)"#
    private static let scope = Rule(#"\b\#(scopeName)\b"#, .caseInsensitive)
    private static let scopeParameter = Rule(#"(?:\#(scopeName)|org|authuser)(?:[_-]?(?:id|name))?"#, .caseInsensitive)
    static func identifiesScope(_ row: Row) -> Bool {
        row.web && (scope.has(row.label) || scope.has(row.hint) || row.kind == .text && scope.has(row.value))
    }

    private static func scopeQuery(_ s: Screen) -> [URLQueryItem] {
        (URLComponents(string: s.url)?.queryItems ?? []).filter { scopeParameter.full($0.name) != nil }
    }

    // Match explicit scope pairs, not the entire URL. A form can redirect
    // to a resource detail page within the project that submitted it.
    // Keep the hierarchy and identifier case. Never persist these values.
    private static let routeKey = Rule(#"(?:\#(scopeName)|org)s?"#, .caseInsensitive)
    private struct Route: Equatable {
        let path: [URLQueryItem]
        let fragment: [URLQueryItem]
        let query: [URLQueryItem]

        static func pairs(_ path: String) -> [URLQueryItem] {
            // Split before decoding so an escaped slash stays in its ID.
            let parts = path.split(separator: "/", omittingEmptySubsequences: false)
            return parts.indices.compactMap { i in
                guard let key = parts[i].removingPercentEncoding, routeKey.full(key) != nil else { return nil }
                return URLQueryItem(name: key, value: i + 1 < parts.count ? String(parts[i+1]) : nil)
            }
        }

        init(_ s: Screen) {
            let url = URLComponents(string: s.url)
            path = Self.pairs(url?.percentEncodedPath ?? "")
            let hash = url?.percentEncodedFragment ?? ""
            let route = hash.split(separator: "?", maxSplits: 1, omittingEmptySubsequences: false)
            fragment = Self.pairs(String(route[0]))
            query = route.count == 2
                ? (URLComponents(string: "?" + route[1])?.queryItems ?? []).filter { scopeParameter.full($0.name) != nil }
                : []
        }
    }

    // Definition lists can expose “Project” and “Alpha” as separate
    // static nodes. Bind the adjacent value to its key before sorting.
    private static let scopeKey = Rule(#"\#(scopeName)\s*[:：]?"#, .caseInsensitive)
    static func scopeRows(_ s: Screen, includeChoices: Bool = false, textOnly: Bool = false) -> [String] {
        let rows = s.rows
        return rows.indices.compactMap { index -> String? in
            let row = rows[index]
            guard !textOnly || row.kind == .text else { return nil }
            guard identifiesScope(row) || includeChoices && row.web && (row.selected == true || row.kind == .popup) else { return nil }
            let value = row.kind.holdsText ? s.whole(row) : row.value
            var parts = [row.kind.rawValue, row.label, value, row.hint, row.selected == true ? "on" : "off"]
            if row.kind == .text, value.isEmpty, scopeKey.full(row.label.flat) != nil, index + 1 < rows.count {
                let next = rows[index + 1]
                if next.web, next.kind == .text {
                    parts += [next.label, next.value]
                }
            }
            return parts.map(\.json).joined(separator: ",")
        }.sorted()
    }

    static func destination(_ s: Screen) -> String {
        ([s.url.json, s.title.json] + scopeRows(s, includeChoices: true)).joined(separator: "\n")
    }

    private static func subject(_ text: String) -> String? {
        guard let word = noun.find(Words.joined(text))?[0] else { return nil }
        if word == "compute instance" { return "instance" }
        return word == "vm" ? "virtual machine" : word
    }

    // Keep the existing strict review-page comparison. On other forms
    // skip only a standalone clock, never a setting that includes a time.
    private static let clock = Rule(#"(?:clock )?(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?"#, .caseInsensitive)
    static func approvalText(_ s: Screen) -> [String] {
        let strict = isReview(s)
        return s.rows.filter {
            $0.web && $0.kind == .text && (strict || !$0.value.isEmpty || clock.full($0.label.flat) == nil)
        }.flatMap { [$0.label, $0.value] }
    }

    private static let review = Rule(#"\b(?:review|confirmation|confirm|summary|configuration)\b"#, .caseInsensitive)
    private static let setting = Rule(#"\b(?:boot (?:disk|volume|drive)|machine type|os image|monthly cost|estimated cost|hourly rate|billing|instance shape)\b"#, .caseInsensitive)

    /// Some last steps contain only a summary and one plain Create button.
    /// A launcher on a search page or in a document chooser is still ordinary.
    static func isReview(_ s: Screen) -> Bool {
        let words = [s.title] + s.rows.filter { $0.web && $0.kind == .text }.map(\.label)
        let reviewStep = words.contains { review.has($0) }
        let configured = words.contains { setting.has($0) }
        return reviewStep && configured || (reviewStep || configured) && words.contains { subject($0) != nil }
    }

    private static func confirmations(_ s: Screen) -> Set<String> {
        Set(s.rows.compactMap { row in
            guard row.web, row.kind == .text, !row.label.contains("?"), !row.label.contains("？") else { return nil }
            let label = Words.joined(row.label)
            return created.full(label) != nil ? label : nil
        })
    }

    static func site(_ s: Screen) -> String? {
        guard s.currentPage == s.url, let url = URL(string: s.url),
              let scheme = url.scheme?.lowercased(), ["http", "https"].contains(scheme),
              let host = url.host?.lowercased(), !host.isEmpty else { return nil }
        return "\(scheme)://\(host):\(url.port ?? (scheme == "https" ? 443 : 80))"
    }

    /// A browser may expose the tab strip separately from the page.
    /// Once it supplies an identity, neither a matching title nor a URL can replace it.
    static func selectedTab(_ s: Screen) throws -> Tab {
        let seen = s.tabs
        // A failed scan is different from a complete scan of a window without tabs.
        guard let strip = try s.readNativeTabs() else { return .unavailable }
        if strip.isEmpty && seen.isEmpty { return .standalone }
        let selected = strip.filter { $0.selected == true }
        guard selected.count == 1, Set(strip.map(\.id)).count == strip.count,
              strip.allSatisfy({ $0.kind == .tab && !$0.web && $0.selected != nil }),
              seen.allSatisfy({ row in strip.contains { $0.id == row.id && $0.selected == row.selected } })
        else { throw Trouble("I couldn't identify the submitting tab") }
        return .selected(selected[0].id)
    }

    init(_ s: Screen, button: String, goal: String, tab: Tab) {
        key = s.key
        self.tab = tab
        origin = Self.site(s)
        expected = Self.subject(button) ?? Self.subject(goal) ?? Self.subject(s.title)
        earlier = Self.confirmations(s)
        submittedScope = Self.scopeRows(s)
        submittedQuery = Self.scopeQuery(s)
        submittedRoute = Route(s)
    }

    // A new success banner may sit beside an error. Neither a repeated
    // model answer nor the order of the two banners settles that conflict.
    private static let action = Rule(#"\b(?:creat(?:e|ed|ing|ion)|provision(?:ed|ing)?)\b"#)
    private static let denied = Rule(#"\b(?:cancelled|canceled|unsuccessful|aborted|pending|not created|no \#(resource) (?:was )?created)\b"#)
    private static func contradicts(_ text: String, _ expected: String) -> Bool {
        let words = Words.joined(text)
        guard action.has(words), Press.bad(text) || denied.has(words) else { return false }
        guard let other = subject(words) else { return true }
        let compute = ["server", "instance", "virtual machine"]
        return other == expected || other == "resource" || compute.contains(expected) && compute.contains(other)
    }

    // A browser can split “No” from “Instance created” or put “failed”
    // in a separate emphasis node. Never manufacture success by joining
    // fragments. Only use adjacent clauses to disqualify a receipt.
    private static let negative = Rule(#"(?:no|not|not yet|never)"#)
    private static let bridge = Rule(#"(?:has|have|was|is|is still|still|has been|was not|has not)"#)
    private static func conflictingNotice(_ rows: [Row], _ expected: String) -> Bool {
        var prior = ""
        for row in rows {
            guard row.web, row.kind == .text else { prior = ""; continue }
            for part in [row.label, row.value] where !part.flat.isEmpty {
                if contradicts(part, expected) { return true }
                let words = Words.joined(part)
                if negative.full(prior) != nil, created.full(words) != nil,
                   subject(words) == expected { return true }
                if action.has(prior), !action.has(words), subject(words) == nil {
                    if bridge.full(words) != nil { continue }
                    if (Press.bad(part) || denied.has(words)), contradicts(prior + " " + part, expected) { return true }
                }
                prior = words
            }
        }
        return false
    }

    func confirmed(on s: Screen) throws -> Bool {
        guard !s.partial, s.isBrowser, s.key == key, let origin,
              try Self.selectedTab(s) == tab, tab != .unavailable,
              !s.partial, Self.site(s) == origin else { return false }
        // A shared console can change accounts within the very same tab.
        // A receipt may replace the form, but it must retain any known scope.
        guard let expected, submittedScope == Self.scopeRows(s),
              submittedQuery == Self.scopeQuery(s), submittedRoute == Route(s) else { return false }
        guard !Self.conflictingNotice(s.rows, expected),
              !((s.dialog ?? []) + [s.title]).contains(where: { Self.contradicts($0, expected) }) else { return false }
        return Self.confirmations(s).subtracting(earlier).contains { Self.subject($0) == expected }
    }
}

/// Something the brain has to look at before it goes on. No mistake of its own.
struct News: Error, CustomStringConvertible { let description: String }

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
    static let resource = #"(?:instance|resource|server|cluster|database|deployment|virtual machine|vm)"#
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

    static func scopeRows(_ s: Screen, includeChoices: Bool = false) -> [String] {
        s.rows.compactMap { row -> String? in
            guard identifiesScope(row) || includeChoices && row.web && (row.selected == true || row.kind == .popup) else { return nil }
            let value = row.kind.holdsText ? s.whole(row) : row.value
            return [row.kind.rawValue, row.label, value, row.hint, row.selected == true ? "on" : "off"].map(\.json).joined(separator: ",")
        }.sorted()
    }

    static func destination(_ s: Screen) -> String {
        ([s.url.json, s.title.json] + scopeRows(s, includeChoices: true)).joined(separator: "\n")
    }

    private static func subject(_ text: String) -> String? {
        guard let word = noun.find(Words.joined(text))?[0] else { return nil }
        return word == "vm" ? "virtual machine" : word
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
    }

    // A new success banner may sit beside an error. Neither a repeated
    // model answer nor the order of the two banners settles that conflict.
    private static let action = Rule(#"\b(?:creat(?:e|ed|ing|ion)|provision(?:ed|ing)?)\b"#)
    private static let denied = Rule(#"\b(?:cancelled|canceled|unsuccessful|aborted|not created|no \#(resource) (?:was )?created)\b"#)
    private static func contradicts(_ text: String, _ expected: String) -> Bool {
        let words = Words.joined(text)
        guard action.has(words), Press.bad(text) || denied.has(words) else { return false }
        guard let other = subject(words) else { return true }
        let compute = ["server", "instance", "virtual machine"]
        return other == expected || other == "resource" || compute.contains(expected) && compute.contains(other)
    }

    func confirmed(on s: Screen) throws -> Bool {
        guard !s.partial, s.isBrowser, s.key == key, let origin,
              try Self.selectedTab(s) == tab, tab != .unavailable,
              !s.partial, Self.site(s) == origin else { return false }
        // A shared console can change accounts within the very same tab.
        // A receipt may replace the form, but it must retain any known scope.
        guard let expected, submittedScope == Self.scopeRows(s),
              submittedQuery == Self.scopeQuery(s) else { return false }
        let notices = s.rows.filter { $0.web && $0.kind == .text }.flatMap { [$0.label, $0.value] }
        guard !(notices + (s.dialog ?? []) + [s.title]).contains(where: { Self.contradicts($0, expected) }) else { return false }
        return Self.confirmations(s).subtracting(earlier).contains { Self.subject($0) == expected }
    }
}

/// Something the brain has to look at before it goes on. No mistake of its own.
struct News: Error, CustomStringConvertible { let description: String }

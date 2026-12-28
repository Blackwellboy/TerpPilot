import Foundation

/// Opt-in personal words and dictation replacements, stored per language.
/// Hints help on-device speech recognition hear custom names; replacements
/// run only inside `Dictation.Sheet` so commands and approvals stay untouched.
public struct DictationVocabulary: Codable, Equatable, Sendable {
    public struct Entry: Codable, Equatable, Identifiable, Sendable {
        public var id: UUID
        /// The spelling you want recognized and written (for example, "BigQuery").
        public var term: String
        /// Optional misheard form to replace in dictated text only (for example, "big query").
        /// Leave empty to use this entry as an on-device recognition hint only.
        public var spoken: String

        public init(id: UUID = UUID(), term: String, spoken: String = "") {
            self.id = id
            self.term = term
            self.spoken = spoken
        }
    }

    public static let maxEntriesPerLanguage = 100
    public static let maxLength = 80

    /// Explicit opt-in. When off, neither recognition hints nor replacements are used.
    public var enabled = false
    /// Personal lists keyed by spoken language. Entries for one language never apply to another.
    public var lists: [Tongue: [Entry]] = [:]

    public init(enabled: Bool = false, lists: [Tongue: [Entry]] = [:]) {
        self.enabled = enabled
        var sanitized: [Tongue: [Entry]] = [:]
        for (language, entries) in lists {
            let clean = Self.sanitize(entries)
            if !clean.isEmpty { sanitized[language] = clean }
        }
        self.lists = sanitized
    }

    private enum CodingKeys: String, CodingKey { case enabled, lists }

    /// Advance past each row before decoding it. A damaged row or language
    /// list should never erase the other words when settings are saved next.
    private struct StoredList: Decodable {
        var entries: [Entry] = []
        init(from decoder: Decoder) throws {
            guard var rows = try? decoder.unkeyedContainer() else { return }
            while !rows.isAtEnd, let row = try? rows.superDecoder() {
                if let entry = try? Entry(from: row) { entries.append(entry) }
            }
        }
    }

    public init(from decoder: Decoder) throws {
        self.init()
        let c = try decoder.container(keyedBy: CodingKeys.self)
        enabled = (try? c.decode(Bool.self, forKey: .enabled)) ?? false
        if let raw = try? c.decode([String: StoredList].self, forKey: .lists) {
            for (key, list) in raw {
                guard let language = Tongue(rawValue: key) else { continue }
                let clean = Self.sanitize(list.entries)
                if !clean.isEmpty { lists[language] = clean }
            }
        }
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(enabled, forKey: .enabled)
        var raw: [String: [Entry]] = [:]
        for (language, entries) in lists {
            let clean = Self.sanitize(entries)
            if !clean.isEmpty { raw[language.rawValue] = clean }
        }
        try c.encode(raw, forKey: .lists)
    }

    public func entries(for language: Tongue) -> [Entry] {
        lists[language] ?? []
    }

    // Manage the same rows as Settings. Never interpret ordinary editing
    // requests ("replace Alice with Bob") as changes to future dictation.
    public enum Command: Equatable, Sendable {
        case save(term: String, spoken: String)
        case forget(String)
        case list, withdrawn, invalid
    }

    private static let enSave = Rule(#"(?:learn|remember) (?:the |custom )?(?:word|term|name) (.+)"#, .caseInsensitive)
    private static let deSave = Rule(#"(?:lerne|merk(?:e)? dir) (?:das wort|den begriff|den namen) (.+)"#, .caseInsensitive)
    private static let enForget = Rule(#"forget (?:the |custom )?(?:word|term|correction|name) (.+)"#, .caseInsensitive)
    private static let deForget = Rule(#"vergiss (?:das wort|den begriff|die korrektur|den namen) (.+)"#, .caseInsensitive)
    private static let enCorrection = Rule(#"in (?:my |the )?vocabulary[,:]? (?:replace|correct) (.+?) (?:with|to) (.+)"#, .caseInsensitive)
    private static let deCorrection = Rule(#"im (?:wörterbuch|wortschatz)[,:]? (?:ersetze|korrigiere) (.+?) (?:durch|zu|mit) (.+)"#, .caseInsensitive)
    private static let enMeaning = Rule(#"when i say (.+?),? i mean (.+)"#, .caseInsensitive)
    private static let deMeaning = Rule(#"wenn ich (.+?) sage,? meine ich (.+)"#, .caseInsensitive)
    private static let editing = Rule(#"\b(?:this|that|it|text|line|sentence|paragraph|selection|everything|all|das|dies|diesen|diese|dieser|dieses|zeile|satz|absatz|auswahl|alles|markierung)\b"#, .caseInsensitive)
    private static let enList = Rule(#"what custom words do you know|(?:show|list) (?:my )?custom words"#, .caseInsensitive)
    private static let deList = Rule(#"welche eigenen wörter kennst du|zeige meine eigenen wörter|welche wörter hast du dir gemerkt"#, .caseInsensitive)
    private static let withdrawn = Rule(#"(?:^|[\s,.;!?…—–])(?:never ?mind|forget (?:it|that|about it)|cancel(?: that)?|scrap that|scratch that|stop|stopp|abbrechen|doch nicht|vergiss (?:es|das))(?:[\s,.;!?…—–]+(?:please|sorry|thanks|bitte|danke))?$"#, .caseInsensitive)

    private static let polite = Rule(#"^please,?\s+"#, .caseInsensitive)
    private static let bitte = Rule(#"^bitte,?\s+"#, .caseInsensitive)
    public static func command(_ raw: String, for language: Tongue) -> Command? {
        guard language == .en || language == .de else { return nil }
        let de = language == .de
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
            .trimmingCharacters(in: CharacterSet(charactersIn: ".!?")).trimmingCharacters(in: .whitespaces)
        let text = (de ? bitte : polite).replace(trimmed, "")
        if (de ? deList : enList).full(text) != nil { return .list }
        func edit(_ action: Command) -> Command {
            if withdrawn.has(text) { return .withdrawn }
            // A separate trailing clause may be a complete Stop request.
            // Never scan arbitrary substrings of a name for control words.
            if let split = text.lastIndex(where: { ",.;!…—–".contains($0) }),
               language.isStopRequest(String(text[text.index(after: split)...])) { return .withdrawn }
            return Words.questionMark.has(raw) ? .invalid : action
        }
        func name(_ s: String) -> String {
            s.trimmingCharacters(in: CharacterSet(charactersIn: "\"„“”«» "))
        }
        if let word = (de ? deSave : enSave).full(text)?[1] { return edit(.save(term: name(word), spoken: "")) }
        if let word = (de ? deForget : enForget).full(text)?[1] { return edit(.forget(name(word))) }
        if let match = (de ? deCorrection : enCorrection).full(text), let heard = match[1], let term = match[2] {
            return edit(.save(term: name(term), spoken: name(heard)))
        }
        // A conversational explanation like “when I say that, I mean …”
        // isn't permission to remember a sentence.
        if let match = (de ? deMeaning : enMeaning).full(text), let heard = match[1], let term = match[2],
           !(de && name(heard).lowercased() == "es"),
           !editing.has(heard), heard.split(separator: " ").count <= 5, term.split(separator: " ").count <= 5 {
            return edit(.save(term: name(term), spoken: name(heard)))
        }
        return nil
    }

    /// Only an explicit Settings toggle enables management. Replies contain
    /// no saved terms. Open the existing local editor for the actual list.
    public enum Display: Equatable, Sendable {
        case settings, notice(String)
    }

    public mutating func manage(_ command: Command, for language: Tongue, direct: Bool) -> Display {
        let de = language == .de
        guard direct, language == .en || de, enabled else {
            return .notice(de ? "Verwalte dein Diktatwörterbuch in den Einstellungen." : "Manage dictation vocabulary in Settings.")
        }
        let invalid = Display.notice(de ? "Prüfe den Eintrag in den Einstellungen." : "Check the entry in Settings.")
        switch command {
        case .list: return .settings
        case .withdrawn: return .notice(de ? "Abgebrochen." : "Canceled.")
        case .invalid: return invalid
        case .save(let term, let spoken):
            // Keep control-like names editable in Settings, away from spoken commands.
            for name in [term, spoken] where !name.isEmpty {
                if language.isStopRequest(name) || language.verdict(name) != nil ||
                    ["allow", "erlauben"].contains(name.lowercased()) { return invalid }
            }
            do { try add(term: term, spoken: spoken, for: language) }
            catch { return invalid }
            return .notice(de ? "Im Diktatwörterbuch gespeichert." : "Saved to dictation vocabulary.")
        case .forget(let name):
            let matches = entries(for: language).filter {
                !$0.spoken.isEmpty && $0.spoken.caseInsensitiveCompare(name) == .orderedSame ||
                    $0.term.caseInsensitiveCompare(name) == .orderedSame
            }
            guard matches.count == 1, let entry = matches.first else { return invalid }
            remove(id: entry.id, for: language)
            return .notice(de ? "Aus dem Diktatwörterbuch entfernt." : "Removed from dictation vocabulary.")
        }
    }

    /// On-device recognition hints for the selected language only.
    public func hints(for language: Tongue) -> [String] {
        guard enabled, let items = lists[language], !items.isEmpty else { return [] }
        var seen = Set<String>(), out: [String] = []
        for item in items {
            let key = item.term.lowercased()
            if seen.insert(key).inserted { out.append(item.term) }
        }
        return out
    }

    /// Replacement pairs for dictated text in the selected language, longest spoken form first.
    public func replacements(for language: Tongue) -> [(spoken: String, term: String)] {
        guard enabled, let items = lists[language], !items.isEmpty else { return [] }
        return items.enumerated()
            .filter { !$0.element.spoken.isEmpty }
            .sorted { a, b in
                if a.element.spoken.count != b.element.spoken.count {
                    return a.element.spoken.count > b.element.spoken.count
                }
                return a.offset < b.offset
            }
            .map { ($0.element.spoken, $0.element.term) }
    }

    /// Adds or updates one entry in the selected language's list.
    public mutating func add(term rawTerm: String, spoken rawSpoken: String = "", for language: Tongue) throws {
        let term = try Self.validate(rawTerm, required: true, label: "word or phrase")
        var spoken = try Self.validate(rawSpoken, required: false, label: "heard phrase")
        if spoken == term { spoken = "" }
        var current = lists[language] ?? []
        let hint = current.firstIndex { $0.spoken.isEmpty && $0.term.caseInsensitiveCompare(term) == .orderedSame }
        if !spoken.isEmpty,
           let i = current.firstIndex(where: { !$0.spoken.isEmpty && $0.spoken.caseInsensitiveCompare(spoken) == .orderedSame }) {
            current[i].term = term
            current[i].spoken = spoken
            // Retargeting an existing rule may supersede a hint-only row.
            if let hint { current.remove(at: hint) }
        } else if let hint {
            current[hint].term = term
            current[hint].spoken = spoken
        } else if spoken.isEmpty, current.contains(where: { $0.term.caseInsensitiveCompare(term) == .orderedSame }) {
            return
        } else {
            guard current.count < Self.maxEntriesPerLanguage else {
                throw Trouble("You can keep up to \(Self.maxEntriesPerLanguage) words per language.")
            }
            current.append(Entry(term: term, spoken: spoken))
        }
        lists[language] = current
    }

    public mutating func remove(id: UUID, for language: Tongue) {
        guard var current = lists[language] else { return }
        current.removeAll { $0.id == id }
        lists[language] = current.isEmpty ? nil : current
    }

    public mutating func clear(for language: Tongue) {
        lists.removeValue(forKey: language)
    }

    public mutating func clearAll() {
        lists.removeAll()
    }

    /// Applies whole-word/phrase replacements for `language` in a single left-to-right pass
    /// so rules never cascade into each other or rewrite substrings inside larger words.
    public func apply(_ text: String, for language: Tongue) -> String {
        transform(text, for: language, namesOnly: false)
    }

    /// Before the sheet sees the transcript, let "x code" survive a built-in
    /// name correction if it is an explicit spoken form. Do not expand it here.
    public func mendingNames(_ text: String, for language: Tongue) -> String {
        let input = text.trimmingCharacters(in: .whitespacesAndNewlines)
        let ordinary = Words.mend(input)
        guard enabled, ordinary != input else { return ordinary }
        return transform(input, for: language, namesOnly: true)
    }

    private func transform(_ text: String, for language: Tongue, namesOnly: Bool) -> String {
        func gap(_ part: String) -> String { namesOnly ? Words.mendNames(part) : part }
        guard !text.isEmpty else { return text }
        let rules = replacements(for: language)
        guard !rules.isEmpty else { return gap(text) }
        var patterns: [String] = []
        patterns.reserveCapacity(rules.count)
        for rule in rules {
            patterns.append("(" + Self.pattern(for: rule.spoken) + ")")
        }
        guard let regex = try? NSRegularExpression(pattern: patterns.joined(separator: "|"), options: [.caseInsensitive]) else {
            return gap(text)
        }
        let source = text as NSString
        let matches = regex.matches(in: text, options: [], range: NSRange(location: 0, length: source.length))
        guard !matches.isEmpty else { return gap(text) }
        var out = ""
        out.reserveCapacity(text.count)
        var cursor = 0
        for match in matches {
            let range = match.range
            guard range.location >= cursor else { continue }
            if range.location > cursor {
                out += gap(source.substring(with: NSRange(location: cursor, length: range.location - cursor)))
            }
            if namesOnly {
                out += source.substring(with: range)
                cursor = range.location + range.length
                continue
            }
            var replacement: String?
            for i in rules.indices where match.range(at: i + 1).location != NSNotFound {
                replacement = rules[i].term
                break
            }
            out += replacement ?? source.substring(with: range)
            cursor = range.location + range.length
        }
        if cursor < source.length {
            out += gap(source.substring(with: NSRange(location: cursor, length: source.length - cursor)))
        }
        return out
    }

    private static func pattern(for spoken: String) -> String {
        let parts = spoken.split(whereSeparator: \.isWhitespace).map { NSRegularExpression.escapedPattern(for: String($0)) }
        // Formatting has already turned explicit line and paragraph commands into newlines.
        let body = parts.joined(separator: #"\h+"#)
        // Mixed-script dictation may put a Latin term directly beside a CJK character.
        let left = spoken.first.map(needsWordBoundary) == true ? #"(?:(?<![\p{L}\p{N}\p{M}_])|(?<=\p{So}[\uFE0E\uFE0F])|(?<=[\p{Han}\p{Hiragana}\p{Katakana}]))"# : ""
        let right = spoken.last.map(needsWordBoundary) == true ? #"(?:(?![\p{L}\p{N}\p{M}_])|(?=[\p{Han}\p{Hiragana}\p{Katakana}]))"# : ""
        return left + body + right
    }

    /// Latin/Cyrillic/Greek words and digits require word boundaries; CJK ideographs and kana do not use spaces.
    private static func needsWordBoundary(_ c: Character) -> Bool {
        guard c.isLetter || c.isNumber || c == "_" else { return false }
        return !c.unicodeScalars.contains(where: isCJK)
    }

    private static func isCJK(_ s: UnicodeScalar) -> Bool {
        switch s.value {
        case 0x3040...0x30FF, 0x3400...0x4DBF, 0x4E00...0x9FFF, 0xF900...0xFAFF, 0x20000...0x2EBEF: true
        default: false
        }
    }

    private static func normalize(_ raw: String) -> String {
        raw.split(whereSeparator: \.isWhitespace).joined(separator: " ")
    }

    private static func visible(_ s: String) -> Bool {
        !s.unicodeScalars.contains {
            $0.properties.isDefaultIgnorableCodePoint
                || CharacterSet.controlCharacters.contains($0)
                || CharacterSet.newlines.contains($0)
                || (0xF700...0xF8FE).contains($0.value)
        }
    }

    private static func validate(_ raw: String, required: Bool, label: String) throws -> String {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard visible(trimmed) else { throw Trouble("Keep each \(label) on one line without control characters.") }
        let clean = normalize(trimmed)
        if clean.isEmpty {
            if required { throw Trouble("Enter a \(label) first.") }
            return ""
        }
        guard clean.count <= maxLength else {
            throw Trouble("Keep each \(label) under \(maxLength) characters.")
        }
        return clean
    }

    private static func sanitize(_ entries: [Entry]) -> [Entry] {
        var out: [Entry] = []
        var seenSpoken = Set<String>(), seenTerms = Set<String>()
        var hintOnly: [String: Int] = [:]
        for entry in entries {
            guard out.count < maxEntriesPerLanguage,
                  let term = try? validate(entry.term, required: true, label: "word or phrase"),
                  var spoken = try? validate(entry.spoken, required: false, label: "heard phrase") else { continue }
            if spoken == term { spoken = "" }
            let key = term.lowercased()
            let clean = Entry(id: entry.id, term: term, spoken: spoken)
            if spoken.isEmpty {
                guard seenTerms.insert(key).inserted else { continue }
                hintOnly[key] = out.count
            } else {
                guard seenSpoken.insert(spoken.lowercased()).inserted else { continue }
                seenTerms.insert(key)
                if let index = hintOnly.removeValue(forKey: key) {
                    out[index] = clean
                    continue
                }
            }
            out.append(clean)
        }
        return out
    }
}

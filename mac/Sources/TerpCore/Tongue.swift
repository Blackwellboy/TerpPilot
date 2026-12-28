import Foundation

/// The language the user speaks with Terp.
///
/// A short command becomes the English one: "abre YouTube" is "open YouTube", and from there on everything works as it always did.
/// What is not in the tables stays as it was said, and the brain understands it anyway. Stop, yes and no are never translated and never guessed:
/// only the words in the table count, and a yes only in the language that is set. In English every question here goes to the same code as before.
public enum Tongue: String, Codable, CaseIterable, Sendable {
    case en, de, es, fr, pt, it, zh

    /// Its own name, for the settings.
    public var name: String { switch self { case .en: "English"; case .de: "Deutsch"; case .es: "Español"; case .fr: "Français"; case .pt: "Português"; case .it: "Italiano"; case .zh: "普通话（简体中文）" } }
    public var english: String { switch self { case .en: "English"; case .de: "German"; case .es: "Spanish"; case .fr: "French"; case .pt: "Portuguese"; case .it: "Italian"; case .zh: "Mandarin Chinese" } }
    /// What to listen for if the Mac itself runs in another language.
    public var region: String { switch self { case .en: "en_US"; case .de: "de_DE"; case .es: "es_ES"; case .fr: "fr_FR"; case .pt: "pt_BR"; case .it: "it_IT"; case .zh: "zh_CN" } }
    /// Is this language or voice, "pt-BR" or "de_AT", one of it?
    public func fits(_ code: String) -> Bool {
        if self == .zh {
            // A shared language prefix cannot distinguish Mandarin from Cantonese.
            let locale = code.lowercased().replacingOccurrences(of: "_", with: "-")
            return locale == "zh-cn" || locale == "zh-hans-cn"
        }
        return code.lowercased().prefix { $0.isLetter } == rawValue
    }
    /// Shown under a question.
    public var choice: String { switch self { case .en: "Say yes or no"; case .de: "Sag „Ja“ oder „Nein“"; case .es: "Say “sí” or “no”"; case .fr: "Say “oui” or “non”"; case .pt: "Say “sim” or “não”"; case .it: "Say “sì” or “no”"; case .zh: "请说“确认”或“取消”" } }
    public var sample: String {
        switch self {
        case .en: "Hi, this is how I sound."; case .de: "Hallo, so klinge ich."; case .es: "Hola, así sueno yo."; case .fr: "Bonjour, voici ma voix."; case .pt: "Olá, é assim que eu falo."; case .it: "Ciao, questa è la mia voce."
        case .zh: "你好，这是我的声音。"
        }
    }
    /// What a brain is told with each request. Nothing for English.
    var note: String { self == .en ? "" : "\n(The user speaks \(english). Write everything meant for them, such as \"say\", in \(self == .zh ? "Simplified Chinese" : english), also where you were told English. Names on the screen, steps and commands stay as they are.)" }

    // Made ready once, with the first use.
    private static let german = Lingo(.de), spanish = Lingo(.es), french = Lingo(.fr), portuguese = Lingo(.pt), italian = Lingo(.it)
    private static let mandarin = Lingo(.zh)
    var lingo: Lingo? { switch self { case .en: nil; case .de: Self.german; case .es: Self.spanish; case .fr: Self.french; case .pt: Self.portuguese; case .it: Self.italian; case .zh: Self.mandarin } }
    /// It takes a moment, so it is done before the first command.
    public func warm() { _ = lingo }

    // MARK: commands

    // Punctuation is discarded when matching commands. Keep it until a
    // question, a quoted instruction or a signed quantity has been ruled out.
    private static let signedValue = Rule(#"(?:^|\s)[+−\-＋－]\s*\p{N}"#)
    private static let frenchQuantity = Rule(#"\b(?:volume|minuteur|alarme|reveil|reveille|secondes?|minutes?|heures?)\b"#)
    private static let frenchAction = Rule(#"^(?:ouvre|ouvrez|lance|lancez|installe|clique|appuie|presse|ferme|quitte|supprime|envoie|vide|pause|dictee|termine|volume|regle|mets|met|coupe|active|desactive|arrete|efface|ajoute|deplace|renomme|cree|enregistre|avance|recule|affiche)\b"#)
    private static let cited = Rule(#"^\s*["'“„‘«‹].+["'”’»›][.!]?\s*$"#)
    public func needsClarification(_ text: String) -> Bool {
        guard self == .fr else { return false }
        if Self.signedValue.has(text), Self.frenchQuantity.has(Lingo.plain(text)) { return true }
        guard Words.questionMark.has(text) || Self.cited.has(text) else { return false }
        return Self.frenchAction.has(Lingo.plain(text))
    }

    /// The English command for these words, or the words as they are.
    public func command(_ text: String) -> String {
        if needsClarification(text) { return text }
        guard let got = lingo?.turned(text), !got.isEmpty, got.allSatisfy(\.known) else { return text }
        return got.map(\.text).joined(separator: " and ")
    }
    /// What was asked for, one thing after the other. In another language only if the first is a command; what comes behind a search has to be one too.
    func parts(_ text: String) -> [String] {
        if needsClarification(text) { return [text] }
        if let got = lingo?.turned(text), let first = got.first, first.known, got.allSatisfy(\.known) || !first.text.hasPrefix("search ") { return got.map(\.text) }
        if self == .zh, Mandarin.han.has(text) { return [text] }
        return Reflexes.parts(text)
    }
    /// "Nummer drei" as "3", for the numbers on the screen. Anything else as it was.
    func counted(_ text: String) -> String { lingo?.counted(text) ?? text }

    // MARK: stop, yes and no

    /// English stops work in every language, for whoever falls back into it.
    public func isStop(_ text: String) -> Bool { Words.isStop(text) || lingo?.stops(text) ?? false }
    /// A stop, or a clear request to stop that is only honoured while a job is running.
    public func isStopRequest(_ text: String, hearing spoken: String? = nil) -> Bool { lingo?.stops(text) == true || Words.isStopRequest(text, hearing: spoken) }
    public func isEnough(_ text: String) -> Bool { Words.isEnough(command(text)) || isStop(text) }
    /// "Para" stops, but it is also how "para mañana" begins. While a sentence is still being heard, it needs a moment of quiet.
    public func isOpen(_ stop: String) -> Bool { (self == .es || self == .pt) && Lingo.plain(stop) == "para" && !Words.isStop(stop) }

    /// True for a clear yes to this question, false for a clear no, nil for anything else.
    public func verdict(_ text: String, to question: String? = nil) -> Bool? {
        guard let lingo else { return Words.verdict(text, to: question) }
        if isStop(text) { return false }
        guard let v = lingo.verdict(text) else { return nil }
        return v && !(question.map { Words.fits(lingo.deeds(text), $0, german: self == .de) } ?? true) ? nil : v
    }
    /// Nothing in it but an answer. "Nein, das andere" is an answer and a new request.
    public func onlyAnswer(_ text: String) -> Bool { lingo.map { !$0.goesElsewhere(text) } ?? Words.onlyAnswer(text) }

    // MARK: how a sentence is meant

    private func unfinishedGerman(_ text: String) -> Bool {
        guard self == .de else { return false }
        if GermanStart.fragment(text) { return true }
        // A recognized command may lead into an unfinished one. Do not
        // split literal text or a search query just because it contains “und”.
        let parts = Self.german.turned(text)
        guard parts.count > 1, let last = parts.last, !last.known,
              parts.dropLast().allSatisfy({ $0.known && !$0.text.hasPrefix("search ") }) else { return false }
        return GermanStart.fragment(last.text)
    }

    /// How many seconds of quiet mean that this is all.
    public func settles(_ text: String) -> Double {
        if unfinishedGerman(text) { return 1.8 }
        return isOpen(text) ? 0.4 : lingo?.settles(text) ?? Words.settles(text)
    }

    /// A gap in transcript revisions is not necessarily a gap in speech.
    /// Bound the wait in case steady background sound keeps resetting the meter.
    public func speechContinues(quietFor: TimeInterval, unchangedFor: TimeInterval, text: String = "", beginning: Words.Beginning = .init(), partial: Bool = false) -> Bool {
        guard unchangedFor < 4 else { return false }
        if self == .de || self == .zh { return quietFor < 0.65 }
        if self != .en, partial, quietFor < 0.45, !text.isEmpty, !isStop(text),
           Reflexes.mayLaunchApp(command(text)) { return true }
        guard self == .en, quietFor < 0.65, !text.isEmpty else { return false }
        // An artist or condition can follow a seemingly complete shortcut.
        if beginning.needsPause(text, partial: partial) { return quietFor < 0.45 }
        // Leave the early shortcut path alone. At the normal commit point,
        // wait for a real pause before acting on free speech like “I want you to look”.
        return unchangedFor >= Words.settles(text) && !Words.isStop(text) && !Reflexes.shaped(text)
    }

    public func stump(_ text: String) -> String? {
        if self == .en { return Words.stump(text) }
        return unfinishedGerman(text) ? "Wie geht der Satz weiter?" : nil
    }

    public func whole(_ begun: String, _ rest: String) -> String {
        if self == .en { return Words.whole(begun, rest) }
        guard unfinishedGerman(begun), !isStop(rest), verdict(rest) == nil,
              !unfinishedGerman(rest), GermanStart.anew.start(Lingo.plain(rest)) == nil else { return rest }
        let first = Lingo.plain(begun), next = Lingo.plain(rest)
        if first == next || next.hasPrefix(first + " ") { return rest }
        return begun.trimmingCharacters(in: CharacterSet(charactersIn: " .,…!?")) + " " + rest.flat
    }
    /// One spoken phrase for `Dictation.Sheet`, or nil for "scratch that". English signs are put in there, those of the other languages here.
    public func dictated(_ text: String) -> String? {
        guard let lingo else { return Words.isScratch(text) ? nil : text }
        return command(text) == "scratch that" ? nil : lingo.breaks(text)
    }
    func wantsWords(_ text: String) -> Bool { lingo?.wantsWords(text) ?? Words.wantsWords(text) }
    func isLater(_ text: String) -> Bool { Reflexes.isLater(text) || lingo?.isLater(text) ?? false }
    // "Schick es nicht ab", "no lo envíes", "sans l'envoyer". Only small words may stand between, and "no, envíalo" is a yes to sending.
    private static let small = #"(?:[ '’](?:es|das|die|den|sie|ihn|zu|noch|bitte|jetzt|e?-?mail|nachricht|ihm|ihr|lo|la|los|las|le|les|se|me|te|l|o|a|os|as|li|gli|ne|n|il|el|un|une|una|message|mensaje|mensagem|messaggio)){0,3}[ '’]"#
    private static let withholds: [(String, Rule)] = [
        ("share", #"teil(?:e|en)"#), ("reply", #"antwort(?:e|en)"#), ("quit", #"beend(?:e|en)"#),
        ("send", #"(?:ab|ver)?(?:zu)?(?:send|schick)(?:e|en|et|t)?|env(?:ia|ie)\w{0,5}|envo[iy]\w+|invi(?:a|o|i)\w{0,4}|mand(?:a|e|es|en|ar|are|ate|i)(?:lo|la|los|las)?"#), ("publish", #"post(?:e|en|er|es|ez|ar|are)|veroffentlich\w+|publi(?:e|es|er|ez|car|que|ques|quen)(?:lo|la)?|pubblic(?:a|are|ate|hi)"#),
        ("delete", #"losch\w*|borr\w+|elimin\w+|supprim\w+|effac\w+|apag(?:ar|ue|ues|a)|exclu(?:ir|a|as)|cancell(?:a|are|i)"#), ("buy", #"kauf(?:e|en|t)?|compr(?:ar|are|a|e|es|en|i)(?:lo|la|los|las)?|achet(?:e|es|er|ez)|acquist(?:a|are|i)"#), ("order", #"bestell(?:e|en|t)?|command(?:e|es|er|ez)|ordin(?:a|are|i)"#),
        ("save", #"(?:ab|zu)*speicher(?:e|n|t)?|sicher(?:e|n|t)|guard(?:ar|es|e|a)(?:lo|la)?|enregistr\w+|salv(?:a|ar|are|e|es|i)"#), ("close", #"(?:zu)?schlie(?:ß|ss)\w*|cierr\w+|cerrar\w*|ferm(?:e|es|er|ez)|fech(?:e|es|ar)|chiud\w+"#),
    ].map { ($0.0, Rule("\\b(?:nicht|nichts|nie|niemals|ohne|no|nunca|sin|ne|n|sans|jamais|nao|sem|non|mai|senza)" + small + #"(?!\w*[aei](?:lo|la|los|las|le|les|li|melo|selo)\b)(?:"# + $0.1 + #")\b|\b(?:"# + $0.1 + ")" + small + #"(?:nicht|nie|niemals)\b(?! (?:nur|an|vor|bevor)\b)"#, .caseInsensitive)) }
    /// What this forbids, once more in English, or "".
    func withheld(_ text: String) -> String {
        guard self != .en else { return "" }
        if self == .zh { return Mandarin.withheld(text) }
        let t = text.folding(options: .diacriticInsensitive, locale: nil)
        // A bare German imperative such as “lösch” also carries a prohibition.
        return Self.withholds.filter { $0.1.has(t) }.map { ". Don't \($0.0) it" }.joined()
    }
    func goesOn(_ text: String) -> Bool { Reflexes.goesOn(text) || (lingo?.turned(text).count ?? 0) > 1 }
}

/// One language, made ready for comparing. A port of src/tongue.py.
final class Lingo: @unchecked Sendable {
    struct Piece: Equatable { let text: String, known: Bool }

    private let table: TongueTable, tongue: Tongue
    private let front: Rule, back: Rule, yes: Rule, no: Rule, nay: Rule, sounds: Rule, agrees: Rule, nope: Rule, instead: Rule, hail: Rule, between: Rule, answer: Rule
    private let orders: Rule, tells: Rule, asks: Rule, asking: Rule, points: Rule, more: Rule, the: Rule, article: Rule, then: Rule, join: Rule, last: Rule, later: Rule
    private let numbers: [String: Int], stops: Set<String>, lines: [(Rule, String)]
    private var fixed: [String: String] = [:]          // whole sentences, and those with something in them to fill in
    private struct Open { let pattern: String, slots: [String], english: String, starts: String, ends: String }
    private var open: [Open] = []

    private static let name = "terp?[ -]?pilot|terp"          // its own name, however the ears write it
    private static let calls: [String] = [TongueTable.de, .es, .fr, .pt, .it].flatMap(\.calls)

    // MARK: how words are compared

    /// Without capitals and accents, letter by letter, so that it stays as long as it was. Short words keep their accents: "sí" is a yes, "si" is an if.
    private static func fold(_ word: Substring) -> [(Unicode.Scalar, Int)] {
        let all = Array(word.unicodeScalars), short = all.count < 4
        return all.map { c in
            let low = c.properties.lowercaseMapping.unicodeScalars, one = low.count == 1 ? low.first! : c
            return (short ? one : String(Character(one)).decomposedStringWithCanonicalMapping.unicodeScalars.first ?? one, UTF16.width(c))
        }
    }
    private static let word = try! NSRegularExpression(pattern: #"[\p{L}\p{N}\p{M}]+(?:'[\p{L}\p{N}\p{M}]*)*"#)
    /// The words as they are compared, one space between them, and where in the text each letter of that stands.
    static func flat(_ text: String) -> (said: String, at: [Int]) {
        var out = String.UnicodeScalarView(), at: [Int] = []
        for m in word.matches(in: text, range: NSRange(text.startIndex..., in: text)) {
            guard let r = Range(m.range, in: text) else { continue }
            if !at.isEmpty { out.append(" "); at.append(m.range.location) }
            var i = m.range.location
            for (c, width) in fold(text[r]) { out.append(c); for _ in 0..<UTF16.width(c) { at.append(i) }; i += width }
        }
        return (String(out), at)
    }
    static func tidy(_ text: String) -> String { text.precomposedStringWithCanonicalMapping.replacingOccurrences(of: "’", with: "'").replacingOccurrences(of: "ʼ", with: "'") }
    static func plain(_ text: String) -> String { flat(tidy(text)).said }

    private static func esc(_ s: String) -> String { NSRegularExpression.escapedPattern(for: s) }
    /// One of these, the longest first. None at all matches nothing.
    private static func either(_ all: [String]) -> String { all.isEmpty ? "(?!)" : Set(all.map(plain)).sorted { ($0.count, $0) > ($1.count, $1) }.map(esc).joined(separator: "|") }
    /// The same for what can stand several times in a row. Without those that are only others of them in a row, "halt stopp" beside "halt" and "stopp": with each of these the time to find out that it is something else doubles.
    private static func row(_ all: [String]) -> String {
        let every = Set(all.map(plain))
        return either(every.filter { p in Rule("(?:(?:\(either(Array(every.subtracting([p])))))(?: |$))+").full(p) == nil })
    }
    /// All the sentences a pattern stands for.
    private static let group = Rule(#"\[([^\]\[()]*)\]|\(([^\]\[()]*)\)"#)
    static func spread(_ pattern: String) -> [String] {
        guard let m = group.find(pattern) else { return [pattern] }
        let ways = (m[1] ?? m[2] ?? "").components(separatedBy: "|") + (m[1] == nil ? [] : [""])
        return ways.flatMap { spread(pattern[..<m.range.lowerBound] + $0 + pattern[m.range.upperBound...]) }
    }

    private static let ones = ["der", "die", "das", "den", "dem", "ein", "eine", "einen", "einer", "diese", "dieser", "jede", "jeder", "una", "esta", "esa", "cada", "une", "cette", "chaque", "pêche", "pêcher", "della", "nella", "sulla", "questa", "ogni", "uma", "essa", "da", "na", "este", "esse"]
    init(_ t: Tongue) {
        let d: TongueTable = switch t { case .de: .de; case .es: .es; case .fr: .fr; case .pt: .pt; case .zh: .zh; case .en, .it: .it }
        table = d; tongue = t
        let polite = Self.row(d.please), either = Self.either, row = Self.row, calls = Self.calls, name = Self.name
        front = Rule("(?:(?:\(polite)) )+(?=\\S)"); back = Rule("(?: (?:\(polite)))+$")
        yes = Rule("(?=(?:.* )?(?:\(either(d.yes)))(?: |$))(?:(?:\(row(d.yes + d.please)))(?: |$))+"); no = Rule("\\b(?:\(either(d.no)))\\b")
        nay = Rule("(?:(?:\(row(d.no + d.stop + d.please + d.sounds + calls)))(?: |$))+")
        sounds = Rule("^(?:(?:\(row(d.sounds))) )+")
        agrees = Rule("(?:^| )(?:\(either(d.agrees)))$"); nope = Rule("(?:\(Self.esc(Self.plain(d.no[0]))) )+")
        instead = Rule("(?:\(either(d.instead)))(?: |$)")
        hail = Rule("^(?:(?:\(polite)) )*?((?:\(either(calls))) )?(\(name))(?: |$)")
        between = Rule("(?: (?:\(polite)))+(?= )")
        answer = Rule("(?:(?:\(row(d.yes + d.please + d.no + d.stop)))(?: |$))+")
        orders = Rule("(?:\(either(d.orders)))(?: |$)"); tells = Rule("(?:\(either(d.tells)))(?: |$)")
        asks = Rule("(?:^| )(?:\(either(d.asks)))(?: |$)"); asking = Rule("(?:\(either(d.asks)))(?: |$)")
        points = Rule("(?:^| )(?:\(either(d.points)))(?: |$)"); more = Rule("(?:^| )(?:\(either(d.more)))$")
        let articles = d.the.map { Self.esc(Self.plain($0)) + ($0.hasSuffix("'") ? "" : " ") }.joined(separator: "|")
        the = Rule("(?:\(articles))"); article = Rule("^(?:(?:(?:\(polite)) )+(?=\\S)|(?:\(articles)))*")
        then = Rule(" (?:\(either(d.and))) (?=(?:(?:\(polite)) )*(?:\(either(d.orders + d.asks)))(?: |$))")
        join = Rule("\\b(?:\(either(d.and)))\\b"); last = Rule("(?:\(either(d.and)))")
        later = Rule("(?:\(either(d.later.flatMap(Self.spread))))(?: |$)")
        let n = Dictionary(d.numbers.map { (Self.plain($0.key), $0.value) }) { a, _ in a }
        numbers = n; stops = Set(d.stop.map(Self.plain))
        // "La nueva línea de productos" is talked about, and stays.
        let one = (d.the.filter { !$0.hasSuffix("'") } + Self.ones).map(Self.esc).joined(separator: "|")
        let of = switch t { case .de: "von|ist|war"; case .es: "de|del"; case .fr: "de|du|d['’]\\w+"; case .pt: "de|do|da|dos|das"; default: "di|del|dello|della|dei|degli|delle|dell['’]\\w+" }
        func marks(_ all: [String]) -> Rule { Rule("[ ,.]*(?<!\\b(?:\(one)) )\\b(?:\(all.map(Self.esc).joined(separator: "|")))\\b(?! (?:\(of))\\b)[,.]? *", .caseInsensitive) }
        lines = [(marks(d.paragraph), "\n\n"), (marks(d.line), "\n")]
        let slots = ["n": "(\\d+|\(either(Array(n.keys))))", "x": "(\\S+(?: \\S+){0,4})", "words": "(\\S.*)", "site": "(\(Reflexes.engines.keys.sorted { $0.count > $1.count }.joined(separator: "|")))"]
        let slot = Rule(#"\{(\w+)\}"#)
        for (english, patterns) in d.does {
            for p in patterns.flatMap({ Self.spread(Self.tidy($0)) }).map(\.flat).sorted(by: { $0.count > $1.count }) {          // "press the button {x}" before "press {x}"
                let found = slot.all(p)
                if found.isEmpty { let k = Self.plain(p); if fixed[k] == nil { fixed[k] = english }; continue }
                // What stands between the slots, folded, with the spaces around it as they were: "d'{words}" has none.
                let bits = slot.split(p).map { b -> String in
                    let f = Self.plain(b)
                    return f.isEmpty ? (b.isEmpty ? "" : " ") : (b.first == " " ? " " : "") + f + (b.last == " " ? " " : "")
                }
                var rule = Self.esc(bits[0]), names: [String] = []
                for (m, b) in zip(found, bits.dropFirst()) { let s = m[1] ?? ""; names.append(s); rule += (slots[s] ?? "(?!)") + Self.esc(b) }
                open.append(Open(pattern: rule, slots: names, english: english, starts: bits[0], ends: bits.last ?? ""))
            }
        }
    }

    // MARK: one command

    /// Without the politeness around it, and how much of that was in front.
    private func peel(_ said: String) -> (String, Int) {
        var t = said, first = 0
        if let m = front.start(said) { first = said[..<m.range.upperBound].utf16.count; t = String(said[m.range.upperBound...]) }
        if let m = back.find(t), m.range.lowerBound > t.startIndex { t = String(t[..<m.range.lowerBound]) }
        return (t, first)
    }
    private func bare(_ said: String) -> String { peel(hail.start(said).map { String(said[$0.range.upperBound...]) } ?? said).0 }

    /// The text from this place on, counted in the units of `flat`.
    private static func cut(_ text: String, _ from: Int, _ to: Int? = nil) -> String {
        let s = text as NSString, a = min(from, s.length), b = min(to ?? s.length, s.length)
        return s.substring(with: NSRange(location: a, length: max(0, b - a)))
    }
    /// What is wanted, without the name in front: "Hey TerpPilot, YouTube öffnen". Nothing if there is no such name, or if it may be the thing that is talked about: "TerpPilot aktualisieren".
    private func uncalled(_ text: String) -> String? {
        let (said, at) = Self.flat(text)
        guard let m = hail.start(said), m.range.upperBound < said.endIndex else { return nil }
        let end = said[..<m.range.upperBound].utf16.count, a = end - 1 - (m[2] ?? "").utf16.count, rest = String(said[m.range.upperBound...])
        guard a >= 0, end - 2 < at.count, end < at.count else { return nil }
        func empty(_ s: String) -> Bool { s.trimmingCharacters(in: .whitespaces).isEmpty }
        let marked = !empty(Self.cut(text, at[end - 2] + 1, at[end])), greeted = m[1] != nil && a >= 2 && empty(Self.cut(text, at[a - 2] + 1, at[a]))
        return marked || greeted || orders.start(rest) != nil ? Self.cut(text, at[end]) : nil
    }

    private static let ends = CharacterSet(charactersIn: " .,!?;:…\"“”„«»")
    // Two bare app names. A longer phrase can be dictation or a question about the layout.
    private static let frenchShortcut = Rule(#"^(?:lance|lancez|lancer) (?:mon |le |un )?raccourci\b"#)
    private static let frenchLayout = Rule(#"([\p{L}\p{N}]+) [aà] (gauche|droite)(?: et)? ([\p{L}\p{N}]+) [aà] (gauche|droite)"#)
    /// The English command for one of this language, or nothing.
    func command(_ raw: String) -> String? {
        if tongue == .de, let priority = GermanCommands.priorityCommand(raw) { return priority }
        return coreCommand(raw) ?? (tongue == .de ? GermanCommands.command(Self.tidy(raw)) : nil)
    }

    /// Matches only the shared `TongueTable` patterns (`fixed` and `open`).
    private func coreCommand(_ raw: String) -> String? {
        let text = Self.tidy(raw)
        if let left = uncalled(text), let done = coreCommand(left) { return done }
        let (whole, at) = Self.flat(text), (said, first) = peel(whole)
        if let f = fixed[whole] ?? fixed[said] { return f }          // "ya está" as well, though "ya" is only polite elsewhere
        if tongue == .fr {
            // “Lance mon raccourci…” names a shortcut, not an app or a button.
            if Self.frenchShortcut.has(said) { return nil }
            if said == "ouvre calculette" || said == "ouvre la calculette" { return "open Calculator" }
            if said == "previens moi quand ce sera fini" { return "tell me when this is done" }
            if !text.contains("?"), !text.contains("？"), let m = Self.frenchLayout.full(said),
               let a = m[1], let x = m[2], let b = m[3], let y = m[4],
               a != b, x != y, !no.has(said), orders.start(said) == nil, asking.start(said) == nil {
                let one = Words.original(a, in: text).lowercased(), two = Words.original(b, in: text).lowercased()
                return "\(one) \(x == "gauche" ? "left" : "right"), \(two) \(y == "gauche" ? "left" : "right")"
            }
        }
        for o in open where said.hasPrefix(o.starts) && said.hasSuffix(o.ends) {
            guard let r = try? NSRegularExpression(pattern: "^(?:\(o.pattern))$"), let m = r.firstMatch(in: said, range: NSRange(said.startIndex..., in: said)) else { continue }
            var english = o.english
            for (i, slot) in o.slots.enumerated() {
                let r = m.range(at: i + 1)
                guard r.location != NSNotFound else { return nil }
                var got = (said as NSString).substring(with: r), a = first + r.location
                let b = first + r.location + r.length
                if slot == "n" || slot == "site" { english = english.replacingOccurrences(of: "{\(slot)}", with: numbers[got].map(String.init) ?? got); continue }
                if slot == "x" {                                 // "the browser" is the browser
                    if let s = article.start(got), s.range.upperBound > got.startIndex { a += got[..<s.range.upperBound].utf16.count; got = String(got[s.range.upperBound...]) }
                    if no.has(got) || join.has(got) || points.has(got) { return nil }          // more than a name, or a name that is none
                } else if asking.start(got) != nil || o.english == "search for {words}" && the.start(got) != nil { return nil }          // an answer is wanted, or a thing of theirs, not a page of results
                if got.isEmpty || more.has(got) || a >= at.count { return nil }          // not over yet
                let name = Self.cut(text, at[a], b < at.count ? at[b] : nil).trimmingCharacters(in: Self.ends)          // as it was written: "C++" stays that
                english = english.replacingOccurrences(of: "{\(slot)}", with: name)
            }
            return english
        }
        return nil
    }

    // MARK: one after the other

    private static let stopsAt = Rule(#"(?<=[.!?…])\s+"#)
    private let lock = NSLock()
    private var before: [String: [Piece]] = [:]
    /// One request after the other, each in English if it is a command here, and whether it is. Asked for again and again while a sentence grows.
    func turned(_ text: String) -> [Piece] {
        if let p = lock.withLock({ before[text] }) { return p }
        let p = text.count > 400 ? [Piece(text: text, known: false)] : pieces(text)
        lock.withLock { if before.count > 200 { before = [:] }; before[text] = p }
        return p
    }
    private func pieces(_ text: String) -> [Piece] {
        if tongue == .zh { return Mandarin.pieces(text, command: command) }
        var out: [String] = []
        for part in Self.stopsAt.split(Self.tidy(text).trimmingCharacters(in: .whitespacesAndNewlines)) {
            let (said, at) = Self.flat(part)
            if said.isEmpty || hail.full(said) != nil || front.full(said + " ") != nil { continue }
            func place(_ i: String.Index) -> Int { said[..<i].utf16.count }
            var from = 0
            for m in then.all(said) { out.append(Self.cut(part, at[from], at[place(m.range.lowerBound)])); from = place(m.range.upperBound) }
            let left = Self.cut(part, at[from])
            // "YouTube öffnen und nach unten scrollen": where the verb comes last, both halves have to be commands
            var halves: [String]?
            if command(left) == nil {
                for m in join.all(said) where place(m.range.lowerBound) > from && m.range.upperBound < said.endIndex {
                    let x = Self.cut(part, at[from], at[place(m.range.lowerBound)]), y = Self.cut(part, at[place(m.range.upperBound)])
                    if command(x) != nil, command(y) != nil { halves = [x, y]; break }
                }
            }
            out += halves ?? [left]
        }
        return out.map { p in command(p).map { Piece(text: $0, known: true) } ?? Piece(text: p.trimmingCharacters(in: CharacterSet(charactersIn: " ,;")), known: false) }
    }
    func counted(_ text: String) -> String {
        if tongue == .zh {
            guard let n = Mandarin.pick.full(Mandarin.request(text))?[1] else { return text }
            return (Int(n) ?? numbers[n]).map(String.init) ?? text
        }
        var t = bare(Self.plain(text))
        for w in table.number.map(Self.plain).sorted(by: { $0.count > $1.count }) where t.hasPrefix(w + " ") { t = String(t.dropFirst(w.count + 1)); break }
        return Int(t).map(String.init) ?? numbers[t].map(String.init) ?? text
    }

    // MARK: stop, yes and no

    private static let named = Rule("\\b(?:\(name))\\b", .caseInsensitive), split = Rule(#"[,.;:!…—]+"#), twice = Rule(#"^(\S.*?)(?: \1)+$"#)
    func stops(_ text: String) -> Bool {
        if tongue == .zh { return text.count < 160 && stops.contains(Mandarin.request(text)) }
        let cut = Self.named.replace(text, " , ")                // as good as a mark: "Hey TerpPilot stopp", "Não TerpPilot, para"
        if text.count > 160 { return false }
        func ends(_ x: String) -> Bool { [peel(x).0, peel(between.replace(x, "")).0].contains { stops.contains(Self.twice.start($0)?[1] ?? $0) } }          // "para para para", "hör bitte auf"
        func quiet(_ x: String) -> String { sounds.replace(x, "") }          // "äh stopp"
        let said = Self.plain(cut)
        if stops.contains(said) || ends(quiet(said)) { return true }
        // "Nein, stopp!" is one. Without a mark between them "não para" is "don't stop".
        let all = Self.split.split(cut).map(Self.plain).filter { !$0.isEmpty }
        guard let last = all.last, ends(quiet(last)) else { return false }
        return all.dropLast().allSatisfy { nay.full($0) != nil }
    }

    func verdict(_ text: String) -> Bool? {
        if tongue == .zh {
            // Never peel a request ("请确认"), strip a question mark or join
            // clauses into an approval. Only a whole, literal answer counts.
            let reply = Mandarin.statement(text)
            if table.yes.contains(reply) { return true }
            if table.no.contains(reply) || Mandarin.refusal.has(reply) { return false }
            return nil
        }
        let first = Self.plain(text), count = first.split(separator: " ").count
        if first.isEmpty { return nil }
        if count > 8 { return first.hasPrefix(Self.plain(table.no[0]) + " ") ? false : nil }          // "nein, schick es stattdessen an ..."
        let left = spared(text), said = Self.plain(left)
        if no.has(said) { return false }
        // "¿Sí?" is a question, and "sí, y" is not over.
        guard yes.full(said) != nil, !Words.unclearAnswer(left), last.full(String(said.split(separator: " ").last ?? "")) == nil else { return nil }
        return true
    }
    /// Without what has a no in it and is none, at the end: "ja, warum nicht", "sí, ¿por qué no?". What is left says whether that is a yes.
    private func spared(_ text: String) -> String {
        let t = Self.tidy(text), (said, at) = Self.flat(t)
        guard let m = agrees.find(said) else { return text }
        var i = said[..<m.range.lowerBound].utf16.count
        if said[m.range.lowerBound] == " " { i += 1 }
        let behind = Self.cut(t, at[i]).trimmingCharacters(in: CharacterSet(charactersIn: " .?!"))
        return behind.contains(where: { ".?!".contains($0) }) ? text : Self.cut(t, 0, at[i]).replacingOccurrences(of: "¿", with: "").replacingOccurrences(of: "¡", with: "")
    }
    private static let sent = Rule(#"\b(?:schick|sende|envia|mandal|envoie|enviar|mandar|invial)\w*"#), gone = Rule(#"\b(?:losch|borr|elimin|supprim|apag|exclu|cancell)\w*"#)
    /// What a yes says that is to be done, in English: "schick es ab" is no yes to a question about deleting.
    func deeds(_ text: String) -> [String] { let t = Self.plain(text); return (Self.sent.has(t) ? ["send"] : []) + (Self.gone.has(t) ? ["delete"] : []) }

    /// Does this no go on with something else? "Nein, das andere", "no, para Ana", "non, ouvre juste le dossier".
    func goesElsewhere(_ text: String) -> Bool {
        if tongue == .zh { return false }          // a refusal never queues the rest of the answer
        if answer.full(Self.plain(text)) != nil || verdict(text) == true { return false }
        let t = Self.tidy(text)
        var at = t.startIndex, begins = true
        for part in Self.marks.split(t) {
            defer { begins = false }
            if let r = t.range(of: part, range: at..<t.endIndex) { if at > t.startIndex { begins = !t[at..<r.lowerBound].contains(",") }; at = r.upperBound }
            if elsewhere(part, begins) { return true }
        }
        return false
    }
    private static let marks = Rule(#"[.,;:!?…—]+\s*"#)
    private static let soon: Set<String> = ["hold on a second", "that's enough", "done", "i'm back", "hang up"]
    /// `begins`: its first word has a capital anyway.
    private func elsewhere(_ part: String, _ begins: Bool) -> Bool {
        var said = Self.plain(part), stripped = false
        for r in [front, nope, sounds, front, nope, sounds] { if let m = r.start(said) { said = String(said[m.range.upperBound...]).trimmingCharacters(in: .whitespaces); if r === nope { stripped = true } } }
        if said.isEmpty || sounds.full(said + " ") != nil || answer.full(Self.plain(part)) != nil || command(part).map(Self.soon.contains) ?? false { return false }
        let m = instead.start(said)                             // "lieber die blaue", but not "lieber nicht"
        if no.has(m.map { String(said[$0.range.upperBound...]) } ?? said) { return false }
        if m != nil { return true }
        if tells.start(said) != nil { return false }
        if orders.start(said) != nil || the.start(said) != nil { return true }
        let words = part.split(whereSeparator: \.isWhitespace).suffix(said.split(separator: " ").count)
        return words.count < 4 && words.dropFirst(begins && !stripped ? 1 : 0).prefix(2).contains { $0.first?.isUppercase ?? false }          // "ad Anna", "Freitag"
    }

    // MARK: how a sentence is meant

    func settles(_ text: String) -> Double {
        let said = Self.plain(text), t = text.trimmingCharacters(in: .whitespaces)
        if tongue == .zh, table.more.contains(where: { said.hasSuffix($0) }) { return 1.8 }
        if t.hasSuffix("...") || t.hasSuffix("…") || more.has(said) && fixed[said] == nil && verdict(text) == nil { return 1.8 }
        if text.contains("?") { return 0.7 }
        return tells.start(bare(said)) != nil ? 1.4 : 0.75
    }
    func wantsWords(_ text: String) -> Bool {
        if tongue == .de {
            if coreCommand(Self.tidy(text)) != nil { return false }
        } else if turned(text).allSatisfy(\.known) {
            return false
        }
        if tongue == .zh { return text.contains("？") || text.contains("?") || table.asks.contains(where: { text.contains($0) }) }
        let said = Self.plain(text)
        return text.contains("?") && front.start(said) == nil || asks.has(said)
    }
    func isLater(_ text: String) -> Bool {
        if tongue == .zh { return table.later.contains(where: { Mandarin.request(text).hasPrefix($0) }) }
        return later.start(bare(Self.plain(text))) != nil
    }
    /// "Neue Zeile" while something is dictated.
    func breaks(_ text: String) -> String {
        if tongue == .zh { return Mandarin.dictated(text) }
        return lines.reduce(text.trimmingCharacters(in: .whitespaces)) { $1.0.replace($0, $1.1) }
    }
}

// Mandarin does not need spaces at word boundaries. Keep the original text
// for search terms, unknown requests and approvals. Only segment known commands.
private enum Mandarin {
    static let han = Rule(#"\p{Han}"#)
    private static let gaps = Rule(#"(?<=\p{Han})[ \t　]+(?=[\p{Han}0-9])|(?<=[0-9])[ \t　]+(?=\p{Han})"#)
    private static let prefix = Rule("^(?:(?:" + TongueTable.zh.please.sorted { $0.count > $1.count }.joined(separator: "|") + ")[，, ]*)+")
    private static let called = Rule(#"^(?:(?:你好|嘿|嗨|hey)[，, ]*)?Terp(?: ?Pilot)?[，, ]*"#, .caseInsensitive)
    private static let join = Rule(#"[，,、；;。.!！ ]*(?:然后|接着|再(?=打开|启动|显示|隐藏|向|往|刷新)) *"#)
    private static let simple = Rule(#"[\p{Han}0-9]+"#)
    private static let app = Rule(#"(?:打开|启动) *([A-Za-z][A-Za-z0-9+.-]*(?: [A-Za-z0-9+.-]+){0,3})"#)
    private static let search = Rule(#"(?:在 *(Google|YouTube|GitHub|Reddit|Wikipedia) *)?(?:搜索一下|搜索|搜一下|搜一搜) *(.+)"#, .caseInsensitive)
    private static let searchPause = #"[，,；;。.!！]"#
    private static let afterSearch = Rule(searchPause + #" *(?:然后|接着|再) *"#)
    private static let conditional = Rule(#"一旦|如果|假如|要是|除非|直到|等到|只要|若是|等[^，,。；;]{0,20}(?:后|完|好|了|同意|确认)|(?:成功|失败|完成|出现|返回)(?:时|后)|之后|的时候|再说|"#
        + searchPause + #" *(?:(?:然后|接着|再) *)?(?:请)?等"#)
    private static let uncertain = Rule(#"^(?:先别|不要|别|请勿|不许|不准|不可以|不用|取消|停止|等|先|请等)"#)
    private static let quotation = Rule(#"["“”‘’「」『』《》]"#)
    private static let symbols = Rule(#"[+#@$%&/\\*=<>]"#)
    static let pick = Rule(#"(?:点击|选择)?(?:编号|数字|第)?([零一二三四五六七八九十百两0-9]+)(?:号|个)?"#)
    static let refusal = Rule(#"(?:^|[，,。!！ ])(?:不行|不要|不确认|不同意|先别|别|等一下|等等|算了|拒绝|(?:不|取消|停止)(?:$|[，,。！! ]))"#)

    static func statement(_ text: String) -> String {
        var s = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if let last = s.last, "。.!！".contains(last) { s.removeLast() }
        return s.trimmingCharacters(in: .whitespaces)
    }
    static func request(_ text: String) -> String {
        prefix.replace(called.replace(gaps.replace(statement(text), ""), ""), "")
    }
    static func pieces(_ text: String, command: (String) -> String?) -> [Lingo.Piece] {
        let original = [Lingo.Piece(text: text, known: false)]
        let raw = prefix.replace(called.replace(statement(text), ""), "")
        if let m = search.full(raw), var query = m[2], !query.trimmed.isEmpty {
            let site = m[1].map { " " + $0.lowercased() } ?? ""
            // A bare 然后 can be part of the title. Only a marked pause and
            // a complete, separate command can end an unquoted query.
            var next: [Lingo.Piece] = []
            if !quotation.has(query) {
                let boundaries = afterSearch.all(query)
                // A leading 如果 or 等到 can begin a title. Once the query
                // has started, a condition need not have a comma before it.
                if !boundaries.isEmpty {
                    let terms = gaps.replace(query.trimmed, "")
                    if terms.contains("？") || terms.contains("?") || conditional.has(String(terms.dropFirst())) { return original }
                }
                for boundary in boundaries {
                    let words = String(query[..<boundary.range.lowerBound]).trimmed
                    let tail = String(query[boundary.range.upperBound...])
                    if !words.isEmpty, let commands = actions(tail, command: command) {
                        query = words; next = commands
                        break
                    }
                    // A known command followed by an unknown step must not be
                    // swallowed by a later split. 取消静音 itself means unmute.
                    let first = join.split(tail).first ?? ""
                    if uncertain.has(prefix.replace(tail, "")) { break }
                    if actions(first, command: command) != nil { return original }
                }
            }
            // Reflexes.hunting takes quoted text exactly. Otherwise punctuation
            // significant to a search (for example the pluses in C++) is lost.
            if !quotation.has(query), symbols.has(query) || !next.isEmpty && afterSearch.has(query) {
                query = "“" + query + "”"
            }
            return [Lingo.Piece(text: "search\(site) for \(query)", known: true)] + next
        }
        return actions(raw, command: command) ?? original
    }
    private static func actions(_ raw: String, command: (String) -> String?) -> [Lingo.Piece]? {
        var out: [Lingo.Piece] = []
        for part in join.split(gaps.replace(raw, "")) {
            let s = prefix.replace(part, "")
            if let name = app.full(s)?[1] {
                out.append(.init(text: "open " + name, known: true))
            } else if simple.full(s) != nil, let done = command(s) {
                out.append(.init(text: done, known: true))
            } else { return nil }
        }
        return out
    }

    private static let forbidden: [(String, Rule)] = [
        ("send", "发送|发出|发给|寄出|发"), ("share", "分享|共享"), ("publish", "发布|发表"),
        ("delete", "删除|删掉|删|清空|移除"), ("buy", "购买|买|付款|支付"), ("order", "下单|订购"),
        ("save", "保存|存储"), ("close", "关闭|关掉"), ("quit", "退出"), ("reply", "回复"),
    ].map { ($0.0, Rule("(?:不要|别|不能|不准|禁止|不许|不可以|不可|勿|不)(?:再|去|直接|立即|自动)?(?:" + $0.1 + ")")) }
    static func withheld(_ text: String) -> String {
        let compact = gaps.replace(text, "")
        return forbidden.filter { $0.1.has(compact) }.map { ". Don't \($0.0) it" }.joined()
    }

    private static let layout = Dictionary(uniqueKeysWithValues:
        TongueTable.zh.line.map { ($0, "\n") } + TongueTable.zh.paragraph.map { ($0, "\n\n") })
    private static let signs = ["逗号": "，", "句号": "。", "感叹号": "！", "叹号": "！", "问号": "？",
                                "顿号": "、", "冒号": "：", "分号": "；"]
    private static let pause = " ，,\t　", sentence = "。.!！？?；;"
    private static let formatting: Rule = {
        // Look at both boundaries without consuming either. Two commands can
        // share a single comma. Quoted words, even unfinished ones, stay literal.
        let literal = #""[^"]*(?:"|$)|“[^”]*(?:”|$)|‘[^’]*(?:’|$)|「[^」]*(?:」|$)|『[^』]*(?:』|$)|《[^》]*(?:》|$)"#
        let edge = "[" + pause + sentence + "\r\n]"
        let name = "(?:" + layout.keys.joined(separator: "|") + ")"
        // A question particle can finish the second option, but it must
        // still end there. In “换行，不换行的文字…” a new sentence follows.
        let option = "(?:換行|" + name + ")"  // Keep Traditional choices literal too.
        let optionEnd = "(?=\\h*(?:[呢吗嗎]\\h*)?(?:$|[，,、" + sentence + "\r\n]))"
        let alternatives = option + #"\h*[，,、]\h*(?:(?:或[者是]?|[还還]是)\h*(?:不\h*)?|不\h*)"# + option + optionEnd
        let token = "(" + name + ")"
        let separate = "(?:^|(?<=" + edge + ")|(?<=[:：]))" + token + "(?=$|" + edge + ")"
        // 换行 also names word wrap. Without pauses require explicit line numbers.
        let numbered = "(?<=[行段])" + token + "(?=第[零一二三四五六七八九十百0-9]+[行段])"
        let inline = "(?<!的)(" + signs.keys.joined(separator: "|") + ")(?![符键是的怎么])"
        return Rule([literal, alternatives, separate, numbered, inline].joined(separator: "|"))
    }()
    private static let notAnOrder = Rule(#"(?:不要|别|不|不用|无需|请勿|取消|禁止|自动|手动|软|硬)$"#)
    static func dictated(_ text: String) -> String {
        let t = text.trimmingCharacters(in: .whitespaces)
        var out = "", at = t.startIndex
        for m in formatting.all(t) {
            guard let word = m.first, let mark = layout[word] ?? signs[word] else { continue }
            var start = m.range.lowerBound
            while start > at, pause.contains(t[t.index(before: start)]) { t.formIndex(before: &start) }
            let before = String(t[at..<start])
            if notAnOrder.has(before) { continue }
            // A printed colon can introduce a label. A spoken 冒号 was
            // already formatted, so the next 换行 is a separate instruction.
            if layout[word] != nil, !word.hasPrefix("另起"), let last = before.last, ":：".contains(last) { continue }
            out += before + mark
            at = m.range.upperBound
            // A sentence ending before the command belongs to the speaker.
            // Punctuation attached to the command itself is replaced with it.
            let attached = mark == "：" ? "：:" : signs[word] ?? ""
            while at < t.endIndex, pause.contains(t[at]) || sentence.contains(t[at]) || attached.contains(t[at]) {
                t.formIndex(after: &at)
            }
        }
        return out + t[at...]
    }
}

// German phrase boundaries adapted from #83. Reuse the language
// command and approval paths, including their stricter yes/no rules.
enum GermanStart {
    private static let verbs = #"offne|starte|geh(?:e)?|klick(?:e)?|druck(?:e)?|wahl(?:e)?|wechsel|wechsle|schreib(?:e)?|tipp(?:e)?|such(?:e)?|find(?:e)?|zeig(?:e)?|sag(?:e)?|schalt(?:e)?|stell(?:e)?|setz(?:e)?|trag(?:e)?|losch(?:e)?|entfern(?:e)?|verschieb(?:e)?|zieh(?:e)?|scroll(?:e)?|mach(?:e)?|schließ(?:e)?|schliess(?:e)?|schick(?:e)?|send(?:e)?"#
    private static let starts = "(?:\(verbs))(?: (?:mir|mal|auf|nach|zu|zum|zur|in))?(?: (?:der|die|den|dem|ein|eine|einen|mein|meine|meinen))?"
    private static let fragments = #"(?:was|wer|wo|wann|wie|warum|wieso|weshalb|welche[rsnm]?|(?:was|wer|wo|wann|wie|warum|wieso|weshalb) (?:ist|sind|war|waren|wird|werden|hat|haben|kann|kannst|soll|muss|steht|stehen|gibt|liegt|liegen|kommt|kommen|macht|machen|passiert|heisst|heißt|bedeutet|kostet|kosten|braucht|brauchen|sagt|sagen)(?: (?:der|die|den|dem|ein|eine|einen|einem|mein|meine|meinen))?|wie (?:spat|viel|viele|lange|oft|hoch|gross|groß|weit|alt)(?: (?:ist|sind|war|waren))?|(?:kannst|konntest|wurdest|magst|darfst) du(?: (?:mir|mal|bitte))?|ich (?:mochte|will|brauche|hatte gern|wurde gern)(?: (?:ein|eine|einen|den|die|das|mal|bitte))?)"#
    static let begun = Rule("(?:(?:hey|ok|okay|bitte|terp|und|dann|jetzt|also|kannst du|konntest du|ich mochte|ich will) )*(?:\(starts)|\(fragments))")          // "Lösch das" is complete
    static let anew = Rule("^(?:(?:bitte|terp|nein|ok|okay|hey|kannst du|konntest du) )*(?:\(verbs)|spiel(?:e)?|pause|stopp?|halt|abbrechen|vergiss|was|wer|wo|wann|warum|wieso|weshalb|wie|welche[rsnm]?|ja|nein|lies|merk|erinner(?:e)?)\\b")
    static func fragment(_ text: String) -> Bool { begun.full(Lingo.plain(text)) != nil }
}

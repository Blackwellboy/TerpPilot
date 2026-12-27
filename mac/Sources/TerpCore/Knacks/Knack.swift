import Foundation

/// One ability that stands by itself: the words that ask for it, the step a brain writes for it, what it asks first, and the doing.
///
/// A knack keeps nothing in itself. What has to last is in `Moment.store`, so two of them never share a state by accident.
/// What it needs macOS for is in a file of its own beside it, so that everything else can be tested anywhere.
public protocol Knack: Sendable {
    /// The values of "do" that are its own.
    var acts: Set<String> { get }
    /// For the planner: one line for each step, with an example. Nothing if only the user's own words start it.
    var guide: String { get }
    /// The step for these words, without a model, or nothing. `said` is plain: small letters, no signs, no politeness. `text` is as it was heard.
    /// All of the sentence has to be understood. Half of it is the brain's business.
    func asked(_ said: String, _ text: String) -> [String: String]?
    /// Makes a step definite before anything is asked: the exact name of what is meant, for instance. `heard`: the user's own words made it, and no model.
    func ready(_ step: Step, _ m: Moment, heard: Bool) throws -> Step
    /// What to ask before it, or nothing. `spoken`: what the user said, so that a step a page has talked a model into can be told from one they wanted.
    func question(_ step: Step, spoken: String) -> String?
    /// What it did, for the bar and the history.
    func told(_ step: Step) -> String
    /// Is what it says private, such as the clipboard? It is shown and said, but the history and the talk that a brain is given keep only `told`.
    func quiet(_ step: Step) -> Bool
    /// Does it, and gives what to say, or "". Throws `Trouble` if it did not work, and `Pass` if a brain should try.
    func serve(_ step: Step, _ m: Moment) throws -> String
    /// What a brain should know about it, or "".
    func facts(_ m: Moment) -> String
    /// Asked every other second: what is to be told or done now, without anybody asking.
    func due(_ m: Moment) -> [Due]
}
public extension Knack {
    var guide: String { "" }
    func ready(_ step: Step, _ m: Moment, heard: Bool) throws -> Step { step }
    func question(_ step: Step, spoken: String) -> String? { nil }
    func told(_ step: Step) -> String { step.act.capital }
    func quiet(_ step: Step) -> Bool { false }
    func facts(_ m: Moment) -> String { "" }
    func due(_ m: Moment) -> [Due] { [] }
}

/// It is not for this knack after all.
public struct Pass: Error { public init() {} }

public enum Due: Equatable, Sendable {
    case say(String)
    /// With a sound, such as an alarm.
    case ring(String)
    /// A request the user made for this moment. It goes the same way as one that is spoken, so it asks before anything that needs a yes.
    case run(String)
}

/// What a knack gets to work with.
public struct Moment {
    public let screen: Screen?, store: Store
    /// The way back, for "undo".
    public let keep: (@escaping () throws -> Void) -> Void
    /// Asked again and again by whatever takes longer than a moment.
    public let stopped: () -> Bool
    /// Nothing outside of this program is touched.
    public let practice: Bool
    /// Is this app, site or name one that the user keeps private?
    public let isPrivate: (String) -> Bool
    /// Around whatever takes away what Terp keeps: the app holds a part of it in memory, and drops that, too. Since when, or nothing for all of it.
    public let erase: (Date?, () throws -> Void) throws -> Void
    /// Active spoken language, so offline knacks answer in the user's language.
    public let tongue: Tongue

    public init(screen: Screen? = nil, store: Store, practice: Bool = true, isPrivate: @escaping (String) -> Bool = { _ in false }, stopped: @escaping () -> Bool = { false }, keep: @escaping (@escaping () throws -> Void) -> Void = { _ in }, erase: @escaping (Date?, () throws -> Void) throws -> Void = { _, work in try work() }, tongue: Tongue = .en) {
        self.screen = screen; self.store = store; self.practice = practice; self.isPrivate = isPrivate; self.stopped = stopped; self.keep = keep; self.erase = erase; self.tongue = tongue
    }
    public func check() throws { if stopped() { throw Halt() } }
}

public enum Knacks {
    /// Asked in this order.
    public static let all: [any Knack] = [
        PrivacyKnack(),
        AgendaKnack(),
        ListsKnack(),
        WeatherKnack(),
        FilesKnack(),
        SpaceKnack(),
        PicturesKnack(),
        PapersKnack(),
        SnippetsKnack(),
        HealthKnack(),
        AppsKnack(),
        MeetingsKnack(),
        SpeakersKnack(),
        LayoutsKnack(),
        MusicKnack(),
        RecapKnack(),
        RedPenKnack(),
        BrowsingKnack(),
        QuickKnack(),
        DoctorKnack(),
        DiagramKnack(),
        ShortcutsKnack(),
        ApplesKnack(),
        CalendarKnack(),
    ]

    static let acts = all.reduce(into: Set<String>()) { $0.formUnion($1.acts) }
    static func of(_ act: String) -> (any Knack)? { all.first { $0.acts.contains(act) } }

    /// The one step for these words, or nothing.
    static func asked(_ text: String) -> [String: String]? {
        let said = Reflexes.plain(text)
        return said.isEmpty ? nil : all.lazy.compactMap { $0.asked(said, text) }.first
    }
    /// Does it end in words that are free, or in an hour? "Remind me at five to call" may go on after a breath, and so may "at seven" with "thirty". Then nothing is done before the pause that ends every sentence.
    static func open(_ step: [String: String], _ said: String) -> Bool {
        let act = step["do"] ?? "", last = said.split(separator: " ").last.map(String.init) ?? ""
        if ["alarm", "event", "calendar", "reminders"].contains(act), last.first?.isNumber == true && !last.hasSuffix("m") || Reflexes.number(last) != nil { return true }
        if act == "pin", step["note"] != nil { return true }
        return (free[act] ?? []).contains { k in step[k].map(Words.joined).map { !$0.isEmpty && (said == $0 || said.hasSuffix(" " + $0)) } ?? false }
    }
    private static let free: [String: [String]] = [
        "alarm": ["for", "cancel"], "reminders": ["text", "list"], "notes": ["text", "name"], "files": ["name"], "music": ["what", "by"], "papers": ["ask", "file"], "list": ["items", "list"], "pin": ["on"], "layout": ["name"],
        "shortcut": ["name"], "snippet": ["name"], "weather": ["town", "home"], "software": ["name"], "browse": ["text"], "calendar": ["find"], "event": ["title", "place"], "sound": ["to"],
    ]

    /// Makes the regular expressions of the first commands before they are needed. For the background: it takes a moment, and only once.
    public static func warm() {
        for t in ["open notes", "what's on my list today", "remind me to call Ada tomorrow at five", "how much space is left on my mac", "play some music by Ada", "when the page says done, open notes", "what time is it", "turn the volume up", "add milk to my list",
                  "put this window on the left", "copy the file to my desktop", "make this picture smaller", "check my text", "save this as a snippet called ada", "scroll down", "mute my microphone", "search for cats", "find the document about cats", "zoom in", "switch the sound to my headphones"] {
            let said = Reflexes.plain(t)
            for k in all { _ = k.asked(said, t) }
            _ = Reflexes.react(t); _ = Reflexes.shaped(t); _ = Reflexes.find(t, screen: nil, desktop: nil) { [] }
        }
    }
    static func question(_ step: Step, spoken: String) -> String? { of(step.act)?.question(step, spoken: spoken) }

    /// For the planner, below the steps that everybody has.
    static let guide: String = {
        let lines = all.map(\.guide).filter { !$0.isEmpty }
        return lines.isEmpty ? "" : "\n\nMore steps, for what they say. What they find is told to you. End with done and no expect after them:\n" + lines.joined(separator: "\n")
    }()
}

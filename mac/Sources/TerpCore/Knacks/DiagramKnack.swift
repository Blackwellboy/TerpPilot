import Foundation

/// The one place where a diagram is shown. The app puts a window behind it; without one, nothing can be shown and nothing is claimed.
public final class DiagramBoard: @unchecked Sendable {
    public static let shared = DiagramBoard()
    /// `save`: "pdf" or "png". The user says where in the panel that opens.
    public enum Order: Equatable, Sendable { case draw(Diagram), close, bigger, smaller, copy, save(String) }

    private let lock = NSLock()
    private var _open: ((Order) -> Bool)?, _now: Diagram?, _last: Diagram?, _at = Date.distantPast
    public init() {}
    /// Set by the app. Called off the main thread, and answers whether it was done.
    public var open: ((Order) -> Bool)? { get { lock.withLock { _open } } set { lock.withLock { _open = newValue } } }
    /// What is on the screen.
    public var now: Diagram? { lock.withLock { _now } }
    /// What was there last, also after it was closed. Gone when Terp is quit: nothing is written to the disk.
    public var last: Diagram? { lock.withLock { _last } }
    /// So short ago that "it" can only be the diagram.
    var fresh: Bool { lock.withLock { _now != nil && Date().timeIntervalSince(_at) < 60 } }
    /// The user has closed the window by hand.
    public func gone() { lock.withLock { _now = nil } }

    @discardableResult func give(_ o: Order) throws -> Bool {
        guard let open else { throw Trouble("there is no window for a diagram here") }
        guard open(o) else { return false }
        lock.withLock {
            _at = Date()
            switch o { case .draw(let d): _now = d; _last = d; case .close: _now = nil; default: break }
        }
        return true
    }
}

/// "Draw me a diagram of how a rocket gets to orbit." The brain says what is in it, `Diagram.layout` where it goes, and the board shows it.
struct DiagramKnack: Knack {
    var board = DiagramBoard.shared
    let acts: Set<String> = ["diagram"]
    let guide = """
    {"do":"diagram","title":"How a refund works","boxes":[{"id":"a","text":"Customer asks","kind":"start"},{"id":"b","text":"Within 30 days?","kind":"choice"},{"id":"c","text":"Money goes back","kind":"end"}],"arrows":[{"from":"a","to":"b"},{"from":"b","to":"c","text":"yes"}],"way":"down"}   for "draw me a diagram, flowchart, mind map or timeline of ...": drawn in a window of its own. You decide what it says. 4 to 12 boxes of at most 8 words, a word or two on an arrow. kind: step, start, end, choice, data, person, note. way: down, right (a timeline), circle. To change the one that is shown, write all of it again. {"do":"diagram","act":"close"} closes it; also bigger, smaller, copy, pdf, png, again. If they name an app to draw in, use that instead
    """

    private static let thing = #"(?:the|that|this|my) (?:diagram|flow ?chart|mind ?map)"#
    private static let close = Rule(#"(?:close|hide|dismiss|put away|get rid of|take away) "# + thing + #"(?: window)?"#)
    private static let size = Rule(#"(?:make |)(?:"# + thing + #"|(it|that|this))(?: (?:a (?:little|bit|little bit)|a lot|much|even))? (bigger|larger|smaller)"#)
    private static let zoom = Rule(#"(enlarge|zoom in on|zoom into|zoom out of|shrink) "# + thing)
    private static let copy = Rule(#"copy "# + thing + #"(?: as (?:a |an )?(?:picture|image|png))?(?: to (?:the|my) clipboard)?"#)
    private static let save = Rule(#"(?:save|export) "# + thing + #"(?: (?:as|to) (?:a |an )?(pdf|png|picture|image)(?: file)?)?"#)
    private static let again = Rule(#"(?:show(?: me)?|bring back|reopen|open|bring up) "# + thing + #"(?: again)?"#)

    func asked(_ said: String, _ text: String) -> [String: String]? {
        // Without a diagram, all of these words are about something else.
        guard said.count < 70, board.last != nil else { return nil }
        guard board.now != nil else { return Self.again.full(said) == nil ? nil : ["do": "diagram", "act": "again"] }
        if Self.close.full(said) != nil { return ["do": "diagram", "act": "close"] }
        if let m = Self.size.full(said), m[1] == nil || board.fresh { return ["do": "diagram", "act": m[2] == "smaller" ? "smaller" : "bigger"] }
        if let m = Self.zoom.full(said) { return ["do": "diagram", "act": ["shrink", "zoom out of"].contains(m[1]) ? "smaller" : "bigger"] }
        if Self.copy.full(said) != nil { return ["do": "diagram", "act": "copy"] }
        if let m = Self.save.full(said) { return ["do": "diagram", "act": m[1] == nil || m[1] == "pdf" ? "pdf" : "png"] }
        return Self.again.full(said) == nil ? nil : ["do": "diagram", "act": "again"]
    }

    func told(_ step: Step) -> String {
        switch step.string("act") ?? "" {
        case "close": return "Closed the diagram"
        case "bigger": return "Made the diagram bigger"
        case "smaller": return "Made the diagram smaller"
        case "copy": return "Copied the diagram"
        case "pdf", "png", "save": return "Asked where to save the diagram"
        default: let t = (step.string("title") ?? "").flat.cut(48); return t.isEmpty ? "Drew a diagram" : "Drew “\(t)”"
        }
    }

    func serve(_ step: Step, _ m: Moment) throws -> String {
        // In practice only a board of its own, never the user's screen.
        if m.practice, board === DiagramBoard.shared { throw Trouble("a diagram is not available here") }
        try m.check()
        let act = step.string("act") ?? "", board = board, was = board.now
        // Boxes are a drawing, whatever a model writes beside them.
        if step.raw["boxes"] == nil, step.raw["arrows"] == nil, step.raw["nodes"] == nil, !act.isEmpty { return try change(act, was, m) }
        let d = try Diagram(step.raw)
        guard try board.give(.draw(d)) else { throw Trouble("the window for the diagram did not open") }
        m.keep { try board.give(was.map { .draw($0) } ?? .close) }
        return d.title.isEmpty ? "Here is the diagram." : "Here is the diagram: \(d.title)."
    }

    private func change(_ act: String, _ was: Diagram?, _ m: Moment) throws -> String {
        let board = board
        if act == "again" || act == "show" {
            guard let d = board.last else { throw Trouble("there was no diagram yet") }
            guard try board.give(.draw(d)) else { throw Trouble("the window for the diagram did not open") }
            if was == nil { m.keep { try board.give(.close) } }
            return ""
        }
        guard let was else { throw Trouble("no diagram is open") }
        switch act {
        case "close":
            guard try board.give(.close) else { throw Trouble("the diagram did not close") }
            m.keep { try board.give(.draw(was)) }
            return ""
        case "bigger", "smaller":
            let up = act == "bigger"
            guard try board.give(up ? .bigger : .smaller) else { return up ? "It can't get any bigger." : "It can't get any smaller." }
            m.keep { try board.give(up ? .smaller : .bigger) }
            return ""
        case "copy":
            guard try board.give(.copy) else { throw Trouble("the diagram could not be copied") }
            return "Copied as a picture."
        case "pdf", "png", "save":
            guard try board.give(.save(act == "png" ? "png" : "pdf")) else { throw Trouble("the diagram could not be drawn as a file") }
            return "Choose where to save it."
        default: throw Trouble("a diagram can't do \(act.cut(30).json). It knows close, bigger, smaller, copy, pdf, png and again")
        }
    }

    /// So that "take the last one away" can be understood. Only while it is on the screen.
    func facts(_ m: Moment) -> String {
        guard let d = board.now else { return "" }
        let l = d.line
        return "The diagram that you drew and that is shown now: " + (l.count < 6000 ? l : "\(d.title.json), with \(d.boxes.count) boxes")
    }
}

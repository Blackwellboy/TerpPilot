import Foundation

/// Moving a YouTube video by voice, without a model: "skip ahead 30 seconds", "jump to 2:30", "start it over", "skip the ad".
///
/// YouTube's own keys do it: J and L are ten seconds, the arrows five, a digit is that many tenths of the video. They are only
/// pressed while the video's slider has the cursor, because anywhere else they would be letters.
public enum Film: Equatable, Sendable {
    case by(Int), to(Int)       // seconds
    case ad                     // the advert, and nothing else
    case next                   // "skip": the advert while one runs, or else the video

    private static let it = "(?: (?:the|this|that) (?:video|song|clip|movie)| it| this| that)?"
    private static let ahead = "(ahead|forwards?|back|backwards?)"
    private static let much = Rule("(skip|go|jump|move|seek|fast forward|forward|rewind)(?: me)?\(it)(?: \(ahead))?(?: (?:by|about|another))* \(Reflexes.spans)(?: \(ahead))?")
    private static let bit = Rule("(skip|jump|fast forward|rewind)\(it)(?: \(ahead))?(?: a (?:little|bit|little bit))?")
    private static let moment = Rule(#"(?:skip|go|jump|take me|move|seek|fast forward|rewind)\#(it)(?: (?:ahead|forward|back))? to (?:(\d{1,2}(?:[: ]\d\d){1,2})|(?:the )?(.+?)(?: mark)?)"#)
    private static let over = Rule("(?:start|play)\(it) (?:over|again from the (?:start|beginning)|from the (?:very )?(?:start|beginning))|restart(?: (?:the|this|that) (?:video|song|clip)| it| this| that)|(?:go |take me |skip |jump |rewind )?\(it)(?: )?(?:back )?to the (?:start|beginning)(?: of (?:the|this) (?:video|song|clip))?")
    private static let advert = Rule("skip (?:(?:the|this|that|these|those) )?(?:ads?|adverts?|advertisements?|commercials?)")
    private static let on = Rule("skip(?: (?:it|this|that|this one|that one))?")

    /// What these words ask of a video, if one is open.
    static func asked(_ said: String) -> Film? {
        if advert.full(said) != nil { return .ad }
        if on.full(said) != nil { return .next }
        if over.full(said) != nil { return .to(0) }
        if let m = much.full(said), let n = Reflexes.seconds(m[3] ?? ""), n < 1_000_000 {
            let way = m[2] ?? m[m.groups.count - 1]
            if way == nil, ["go", "move", "jump", "seek"].contains(m[1]) { return nil }          // "go 30 seconds": which way?
            return .by(Int(n.rounded()) * (m[1] == "rewind" || way?.hasPrefix("back") == true ? -1 : 1))
        }
        if let m = bit.full(said), m[2] != nil || ["fast forward", "rewind"].contains(m[1]) { return .by(m[1] == "rewind" || m[2]?.hasPrefix("back") == true ? -10 : 10) }
        if let m = moment.full(said) {
            if let clock = m[1] { return .to(clock.split { $0 == ":" || $0 == " " }.reduce(0) { $0 * 60 + (Int($1) ?? 0) }) }
            return m[2].flatMap(Reflexes.seconds).flatMap { $0 < 1_000_000 ? $0 : nil }.map { .to(Int($0.rounded())) }
        }
        return nil
    }
    /// Nothing more is to be expected after these. "Skip ahead" may still go on with "thirty seconds".
    static func complete(_ said: String) -> Bool {
        guard asked(said) != nil else { return false }
        return bit.full(said) == nil && (!Rule(#"\b(?:hours?|minutes?|mins?)$"#).has(said))
    }

    static func isOpen(_ url: String) -> Bool { Rule(#"^(?:https?://)?(?:www\.|m\.)?youtube\.com/(?:watch\?|live/)"#).has(url) }

    // MARK: what the page shows

    private static let skips = Rule(#"(?:skip(?: ads?)?|(?:(?:werbung|anzeige) )?überspringen)"#, .caseInsensitive)
    private static let signs = Rule(#"sponsored(?:\W.*)?|my ad cent(?:er|re)|ad(?: \d+ of \d+)?(?:\s*·.*)?|visit advertiser.*|video will play after ads?.*"#, .caseInsensitive)
    static func slider(_ rows: [Row]) -> Row? { rows.first { $0.kind == .slider && $0.label.lowercased().hasPrefix("seek") } }
    static func skipButton(_ rows: [Row]) -> Row? { rows.first { $0.kind.pressable && $0.enabled && skips.full($0.label.trimmingCharacters(in: .whitespaces)) != nil } }
    /// An advert runs in the video itself. Those beside it have the same words, so the place counts.
    static func hasAd(_ rows: [Row]) -> Bool {
        guard let s = slider(rows)?.frame, s.width > 0 else { return false }
        let player = CGRect(x: s.minX - 20, y: s.minY - s.width * 0.75, width: s.width + 40, height: s.width * 0.75 + 70)
        return rows.contains { signs.full($0.label.trimmingCharacters(in: .whitespaces)) != nil && player.contains($0.frame) }
    }
    /// How long the video is, as its clock says: "0 Minutes 2 Seconds of 10 Minutes 34 Seconds".
    static func length(_ rows: [Row]) -> Int? {
        let clock = Rule(#"\bof (?:(\d+) hours? ?)?(?:(\d+) minutes? ?)?(?:(\d+) seconds?)?$"#, .caseInsensitive)
        for r in rows where r.kind == .button || r.kind == .text {
            if let m = clock.find(r.label), m.first != nil {
                let hours: Int = Int(m[1] ?? "") ?? 0
                let minutes: Int = Int(m[2] ?? "") ?? 0
                let seconds: Int = Int(m[3] ?? "") ?? 0
                return hours * 3600 + minutes * 60 + seconds
            }
        }
        return nil
    }

    // MARK: the keys for it

    private static func steps(_ n: Int, back: Bool = false) -> [String] {
        let near = near(n)
        return Array(repeating: back ? "j" : "l", count: near / 10) + (near % 10 == 5 ? [back ? "left" : "right"] : [])
    }
    /// So many seconds on or back, or nothing when that would be too many keys.
    static func keys(by n: Int) -> [String]? { abs(n) > 900 ? nil : steps(abs(n), back: n < 0) }
    /// To that moment, from anywhere in the video.
    static func keys(to n: Int, of length: Int?) -> [String]? {
        if n < 3 { return ["0"] }
        var tenth = 0, from = 0.0
        if n > 300, let l = length, l > 0 { tenth = min(9, n * 10 / l); from = Double(tenth * l) / 10 }
        let rest = Double(n) - from
        return rest > 900 ? nil : ["\(tenth)"] + (rest < 3 ? [] : steps(Int(rest)))
    }
    /// What the keys can do is every fifth second, so that is what is said as well.
    static func near(_ n: Int) -> Int { max(5, Int((Double(abs(n)) / 5).rounded()) * 5) }
}

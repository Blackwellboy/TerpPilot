import Foundation

/// "Is everything working?" and "what's wrong with you?": Terp looks at itself. It only reads.
struct DoctorKnack: Knack {
    let acts: Set<String> = ["doctor"]
    let guide = #"{"do":"doctor"} checks TerpPilot itself (its permissions, microphone, brain), when they ask what is wrong with you or whether you work. Never for an app, a page or the Mac"#

    private static let you = #"(?:you|yourself|terp(?: ?pilot)?)"#
    private static let own = Rule([
        #"(?:is|does) everything (?:working|work|ok|okay|all right|alright|fine|in order|set up|good)(?: (?:properly|correctly|right|fine|as it should))?(?: (?:with|for|in) \#(you))?"#,
        #"(?:what(?:'s| is|s)|is (?:something|anything|there something|there anything)) (?:wrong|broken|the matter|not working) (?:with|in) \#(you)"#,
        #"(?:are you|is terp(?: ?pilot)?) (?:working|broken|set up|ok|okay)(?: (?:properly|correctly|right|fine))?"#,
        #"(?:why (?:don't|aren't|do|are) you (?:not )?(?:work|working))"#,
        #"(?:check|test|diagnose|examine) (?:yourself|terp(?: ?pilot)?)"#,
        #"(?:run|do|start) (?:a |your )?(?:self|terp(?: ?pilot)?)[ -]?(?:check|test|diagnosis|diagnostics)"#,
        #"(?:run|do) (?:a |your )(?:health ?check|check ?up|check|diagnostics) (?:on|of) \#(you)"#,
        #"(?:run|do) your (?:health ?check|check ?up|diagnostics|own diagnostics)"#,
        #"(?:do you have|have you got) (?:all (?:of )?)?(?:the |your )?permissions(?: (?:that )?you need)?|(?:are|is) (?:any of your |any )?permissions? missing"#,
    ].joined(separator: "|"))
    /// `plain` takes the end off a sentence, "on this page" and "terp" among it. So how it was heard counts as well.
    private static let other = Rule(#"\b(?:page|site|website|tab|screen|window|app|here|there|chrome|safari|browser)\b"#, .caseInsensitive)
    private static let bare = Rule(#"(?:what(?:'s| is|s)|is (?:something|anything)) (?:wrong|the matter) with"#)
    private static let me = Rule(#"\bwith terp(?: ?pilot)?\b"#, .caseInsensitive)

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count < 70, Self.own.full(said) != nil || Self.bare.full(said) != nil && Self.me.has(text), !Self.other.has(text) else { return nil }
        return ["do": "doctor"]
    }
    func told(_ step: Step) -> String { "Checked itself" }
    func serve(_ step: Step, _ m: Moment) throws -> String {
        guard !m.practice, let look = Doctor.look else { throw Trouble("I can check myself only in the app") }
        let all = try Doctor.wait(25, stopped: m.check, look)
        guard !all.isEmpty else { throw Trouble("I could not check myself") }          // never "all is well" from nothing
        return Doctor.spoken(all)
    }
}

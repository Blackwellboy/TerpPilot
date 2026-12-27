import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

// Features that were made apart from each other, in one job or one after the other.

private final class MergedLog: @unchecked Sendable {
    private let lock = NSLock(); private var all: [Pilot.Event] = [], q: [String] = []
    init(_ p: Pilot, yes: Bool = true) {
        p.emit = { [self] e in lock.withLock { all.append(e) } }
        p.approve = { [self] t in lock.withLock { q.append(t) }; return yes }
    }
    private var events: [Pilot.Event] { lock.withLock { all } }
    var asked: [String] { lock.withLock { q } }
    var watches: [Watch] { events.compactMap { if case .watch(let w) = $0 { w } else { nil } } }
    var dropped: [Watch] { events.compactMap { if case .drop(let w) = $0 { w } else { nil } } }
    var grids: [Int] { events.compactMap { if case .grid(let g) = $0 { g.count } else { nil } } }
    var numbers: [Int] { events.compactMap { if case .numbers(let g) = $0 { g.count } else { nil } } }
}
private func mergedForm() -> Fake {
    let s = Fake([Row(id: 1, kind: .field, label: "Message", frame: CGRect(x: 10, y: 10, width: 200, height: 20)), Row(id: 2, kind: .button, label: "Bold", frame: CGRect(x: 10, y: 50, width: 80, height: 20)), Row(id: 3, kind: .button, label: "Senden", frame: CGRect(x: 10, y: 90, width: 80, height: 20))])
    s.place = s.frame; return s
}
private func mergedFeed() -> Fake {
    var rows: [Row] = []
    for (i, t) in ["Cats", "Dogs"].enumerated() {
        let n = (i + 1) * 10, y = 60 + Double(i) * 160
        rows += [Row(id: n + 1, kind: .link, label: t, frame: CGRect(x: 200, y: y, width: 200, height: 20), web: true), Row(id: n + 5, kind: .button, label: "Like", frame: CGRect(x: 200, y: y + 30, width: 50, height: 20), web: true)]
    }
    let s = Fake(rows); s.title = "Feed"
    s.onPress = { s, r in if let i = s.rows.firstIndex(where: { $0.id == r.id }) { s.rows[i].label = "Liked" } }
    return s
}
private let gone = #"{"do":"fail","say":"not for me"}"#

@Suite struct MergedGuests {
    @Test(arguments: ["2", "click 2", "right click 2", "type hello into 1"]) func numbersAreTheUsers(_ t: String) async {
        let s = mergedForm(), (p, _) = pilot(Desk(s), [gone]), log = MergedLog(p)
        #expect(await p.run("show numbers")?.status == .ask); #expect(log.numbers.last == 3)
        _ = await p.run(t, guest: true)
        #expect(s.did.isEmpty && s.touched.isEmpty && log.numbers.last == 0, "\(t)")
    }
    @Test(arguments: ["5", "click", "click 5"]) func soIsTheGrid(_ t: String) async {
        let s = mergedForm(), (p, _) = pilot(Desk(s), [gone]), log = MergedLog(p)
        #expect(await p.run("show grid")?.status == .ask); #expect(log.grids.last == 9)
        _ = await p.run(t, guest: true)
        #expect(s.did.isEmpty && s.touched.isEmpty && log.grids == [9, 0], "\(t)")
    }
    /// What it leaves behind would run later as the user's own words.
    @Test(arguments: ["as soon as it says Uploaded, open Calculator", "open Calculator and press Claim the moment it appears"]) func noWatch(_ t: String) async {
        let d = Desk(mergedForm()), (p, _) = pilot(d, [#"{"do":"watch","shows":"Uploaded"}"#, gone]), log = MergedLog(p)
        _ = await p.run(t, guest: true)
        #expect(log.watches.isEmpty && log.asked.isEmpty)
    }
    @Test func noListAndNoUndo() async {
        let s = mergedFeed(), (p, _) = pilot(Desk(s), [#"{"do":"each","ids":[11,21],"press":"Like"}"#, #"{"do":"undo"}"#, gone]), log = MergedLog(p)
        var back = 0; p.keep { back += 1 }
        #expect(await p.run("like all of them", guest: true)?.status == .fail); #expect(s.pressed.isEmpty && back == 0 && log.asked.isEmpty)
    }
    @Test func theNextJobIsTheUsersAgain() async {
        let s = mergedForm(), (p, _) = pilot(Desk(s), [gone]), log = MergedLog(p)
        _ = await p.run("what is this", guest: true)
        _ = await p.run("show numbers"); _ = await p.run("2")
        #expect(s.pressed == [2] && log.asked.isEmpty)
    }
}

@Suite struct MergedCorrections {
    @Test func theOldWatchGoes() async throws {
        let s = mergedForm(), d = Desk(s), (p, b) = pilot(d, [gone]), log = MergedLog(p)
        let old = "as soon as it says Uploaded, open Calculator", o = try #require(await p.run(old))
        #expect(o.status == .done && log.watches.count == 1)
        _ = await p.run("no", quick: true)
        let fix = Slips.fix(old, steps: o.steps, granted: o.granted, over: true, exact: true)
        #expect(await p.run("as soon as it says Uploaded, open Music", fix: fix)?.status == .done)
        #expect(log.watches.map(\.goal) == ["open Calculator", "open Music"]); #expect(log.dropped == [log.watches[0]])
        #expect(b.asked.isEmpty && d.did.isEmpty)
        s.rows.append(Row(id: 9, kind: .text, label: "Uploaded"))
        for _ in 0..<3 { #expect(log.watches[0].look() == .nothing) }
    }
    @Test func aWatchOfABrainGoesToo() async throws {
        let (p, _) = pilot(Desk(mergedForm()), [#"{"do":"watch","shows":"LIVE"}"#, #"{"do":"watch","shows":"OVER"}"#]), log = MergedLog(p)
        let o = try #require(await p.run("tell me when the stream starts"))
        _ = await p.run("tell me when the stream ends", fix: Slips.fix("tell me when the stream starts", steps: o.steps, granted: [], over: true, exact: true))
        #expect(log.watches.count == 2 && log.dropped == [log.watches[0]])
    }
    @Test func anotherJobLeavesItAlone() async {
        let d = Desk(mergedForm()), (p, _) = pilot(d, [gone]), log = MergedLog(p)
        _ = await p.run("as soon as it says Uploaded, open Music")
        _ = await p.run("click Bold")
        _ = await p.run("open Calculator", fix: Slips.fix("click Bold", steps: ["Pressed Bold"], granted: [], over: true, exact: true))
        #expect(log.dropped.isEmpty)
    }
    /// The brain says which words show it; what comes then stays the user's, also in a correction.
    @Test func aConditionForABrain() async throws {
        let (p, b) = pilot(Desk(mergedForm()), [#"{"do":"watch","shows":"LIVE"}"# + "\n" + #"{"do":"done"}"#]), log = MergedLog(p)
        let fix = Slips.fix("when the stream goes live, open Calculator", steps: ["Pressed Bold"], granted: [], over: true, exact: true)
        #expect(await p.run("when the stream goes live, open Music", fix: fix)?.status == .done)
        #expect(log.watches.map(\.goal) == ["open Music"]); #expect(b.asked.first?.contains("The user corrected") == true && b.asked.first?.contains("open Music") == false)
    }
    @Test func aListInACorrectedJob() async {
        let s = mergedFeed(), (p, _) = pilot(Desk(s), [#"{"do":"each","ids":[11],"press":"Like"}"# + "\n" + #"{"do":"done","say":"ok"}"#, #"{"do":"each","ids":[11,21],"press":"Like"}"# + "\n" + #"{"do":"done","say":"ok"}"#]), log = MergedLog(p)
        let o = await p.run("like the one about cats, please do it")
        let n = await p.run("like both of them, please do it", fix: Slips.fix("x", steps: o?.steps ?? [], granted: [], over: true, exact: true))
        #expect(s.pressed == [15, 25] && log.asked.isEmpty); #expect(n?.say == "Liked it; 1 was like that already.")
    }
    /// Tries with half a sentence come between the two, and still one undo takes back both.
    @Test func undoTakesBackBoth() async {
        let (p, _) = pilot(Desk(mergedForm()), [#"{"do":"set","id":1,"value":"Hi"}"# + "\n" + #"{"do":"done","say":"ok","expect":[{"field":1,"is":"Hi"}]}"#, #"{"do":"fail","say":"no"}"#])
        var back: [String] = []
        _ = await p.run("please write hi there"); p.keep { back.append("old") }
        for t in ["no", "no wait", "no wait make"] { #expect(await p.run(t, quick: true) == nil) }
        _ = await p.run("write hello there", more: true, fix: Slips.fix("x", steps: ["Wrote Hi"], granted: [], over: true, exact: true)); p.keep { back.append("new") }
        _ = await p.run("undo that")
        #expect(back == ["new", "old"])
    }
    @Test func undoTakesBackOnlyTheLast() async {
        let (p, _) = pilot(Desk(mergedForm()), []); var back: [String] = []
        _ = await p.run("click Bold"); p.keep { back.append("old") }
        _ = await p.run("click Bold"); p.keep { back.append("new") }
        _ = await p.run("undo that"); #expect(back == ["new"])
    }
}

@Suite struct MergedState {
    @Test func aListIsNotToldTwice() async {
        let s = mergedFeed(), (p, _) = pilot(Desk(s), [#"{"do":"each","ids":[11,21],"press":"Like"}"# + "\n" + #"{"do":"done","say":"ok"}"#, #"{"do":"answer","say":"A feed"}"#]); _ = MergedLog(p)
        #expect(await p.run("like all of these for me, both")?.say == "Liked all 2.")
        #expect(await p.run("what is this window?")?.say == "A feed")
    }
    @Test func theAnswerAfterAListIsHeard() async {
        let s = mergedFeed(), (p, _) = pilot(Desk(s), [#"{"do":"each","ids":[11,21],"press":"Like"}"# + "\n" + #"{"do":"look"}"#, #"{"do":"answer","say":"Ada wrote the last one."}"#]); _ = MergedLog(p)
        #expect(await p.run("like all of these. Who wrote the last one?")?.say == "Liked all 2. Ada wrote the last one.")
    }
    @Test func numbersAndGridAreNeverUpTogether() async {
        let s = mergedForm(), (p, _) = pilot(Desk(s), []), log = MergedLog(p)
        _ = await p.run("show numbers"); _ = await p.run("show grid", quick: true)
        #expect(log.numbers == [3, 0] && log.grids == [9])
        _ = await p.run("show numbers", quick: true)
        #expect(log.grids == [9, 0] && log.numbers == [3, 0, 3])
        #expect(await p.run("2")?.status == .done); #expect(s.pressed == [2] && s.touched.isEmpty && log.numbers.last == 0)
    }
    /// The words say how to change the text, whatever else they could mean while numbers are up.
    @Test func markedOnlyChangesTheText() async {
        let s = mergedForm(), long = "Hello Ada, I would like to tell you that I am coming at 5 pm."; s.selection = long
        let (p, _) = pilot(Desk(s), ["Hello Ada, I am coming at 5 pm."]), log = MergedLog(p)
        _ = await p.run("show numbers")
        #expect(await p.run("2", marked: long)?.status == .done)
        #expect(s.pressed.isEmpty && s.selection == "Hello Ada, I am coming at 5 pm." && log.numbers.last == 0)
        _ = await p.run("undo that"); #expect(s.selection == long)
    }
    @Test func aBrainsStepsAreNoStepsThere() async {
        let s = mergedForm(); s.selection = "Hello Ada, how are you today my friend?"
        let (p, _) = pilot(Desk(s), [#"{"do":"click","id":3}"#, #"{"do":"click","id":3}"#, #"{"do":"click","id":3}"#]); _ = MergedLog(p)
        _ = await p.run("shorter", marked: s.selection)
        #expect(s.pressed.isEmpty)
    }
}

@Suite struct MergedTongues {
    @Test func theGridInGerman() async {
        let s = mergedForm(), (p, _) = pilot(Desk(s), []), log = MergedLog(p); p.tongue = .de
        _ = await p.run("show grid"); #expect(p.onGrid("fünf"))
        #expect(await p.run("fünf")?.status == .done); #expect(log.grids == [9, 9])
    }
    @Test(arguments: [(Tongue.de, "schreib hallo, aber schick es nicht ab"), (.de, "schreib hallo ohne es abzuschicken"), (.de, "schreib hallo und sende die Nachricht noch nicht"), (.es, "escribe hola pero no lo envíes"), (.es, "escribe hola sin enviarlo"), (.fr, "écris bonjour mais ne l'envoie pas"), (.fr, "écris bonjour sans l'envoyer"), (.pt, "escreve olá mas não envie"), (.pt, "escreve olá sem enviar"), (.it, "scrivi ciao ma non inviarlo"), (.it, "scrivi ciao senza inviare")])
    func whatIsRuledOut(_ t: Tongue, _ goal: String) async {
        for name in ["Senden", "Send", "Enviar", "Envoyer", "Invia"] {
            let s = mergedForm(); s.rows[2].label = name
            let (p, _) = pilot(Desk(s), [#"{"do":"click","id":3}"#, gone]), log = MergedLog(p); p.tongue = t
            _ = await p.run(goal)
            #expect(s.pressed.isEmpty && log.asked.isEmpty, "\(goal) \(name)")
        }
    }
    @Test(arguments: [(Tongue.de, "schreib, dass ich nicht komme, und sende es"), (.de, "sende es nicht nur Ada"), (.es, "no, envíalo"), (.es, "no mandalo ya"), (.es, "ponlo sin fecha"), (.es, "invita a Ana, no a Luis"), (.fr, "envoie-le"), (.it, "no, invialo"), (.pt, "não esqueça, envia"), (.en, "no mandate")])
    func whatIsNot(_ t: Tongue, _ goal: String) { #expect(t.withheld(goal) == "", "\(goal)") }

    @Test(arguments: [
        ("Such die Datei, aber lösch sie nicht", "Löschen"),
        ("Such die Datei, aber lösch sie nicht", "Delete"),
        ("Leg es in den Korb, aber nicht kaufen", "Kaufen"),
        ("Verfasse die Mail und nicht abschicken", "Absenden"),
        ("Schreib Ada, aber schick es nicht ab", "Verschicken"),
        ("Öffne das Bild, aber nicht teilen", "Teilen"),
        ("Lies die Nachricht, aber nicht antworten", "Antworten"),
        ("Zeig die Datei, aber nicht sichern", "Sichern"),
        ("Öffne die App, aber nicht beenden", "Beenden")
    ])
    func respectsGermanInstructionsBeforeOfferingApproval(_ goal: String, _ label: String) async {
        let s = mergedForm(); s.rows[2].label = label
        let (p, _) = pilot(Desk(s), [#"{"do":"click","id":3}"#, gone]), log = MergedLog(p)
        p.tongue = .de
        _ = await p.run(goal)
        #expect(s.pressed.isEmpty && log.asked.isEmpty, "\(goal) \(label)")
        let ruling = goal + Tongue.de.withheld(goal)
        #expect(Gate.forbids(label, ruling))
        #expect(!Gate.forbids("Drucken", ruling))
    }
    @Test func inviteIsNotSend() {
        let s = mergedForm(); s.rows[2].label = "Invite"
        #expect(Gate.ruledOut(Step(["do": "click", "id": 3]), s, goal: "write it but don't send it") == nil)
        s.rows[2].label = "Löschen"; #expect(Gate.ruledOut(Step(["do": "click", "id": 3]), s, goal: "open it but don't delete it") != nil)
    }
}

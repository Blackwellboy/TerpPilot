import Foundation
import Testing
@testable import TerpCore

@Suite struct BatchProgressTests {
    private let click = #"{"do":"click","id":1}"#
    private var advance: String { click + "\n" + #"{"do":"look"}"# }

    private func done(_ status: String) -> String {
        #"{"do":"done","expect":[{"shows":"\#(status)"}]}"#
    }

    private func renderer(_ status: @escaping (Int) -> String) -> Fake {
        let s = Fake([Row(id: 1, kind: .button, label: "Adjust"),
                      Row(id: 2, kind: .text, label: status(0)),
                      Row(id: 3, kind: .text, label: "Scene A"),
                      Row(id: 4, kind: .text, label: "Preview")])
        s.onPress = { page, _ in page.rows[1].label = status(page.pressed.count) }
        return s
    }

    @Test(arguments: ["of", "fraction", "late", "changed", "same reply", "conflicting total"])
    func aFreshCheckDoesNotProveTheWholeBatch(_ mode: String) async {
        func status(_ n: Int) -> String {
            switch mode {
            case "fraction": return "Rendered layer \(n)/12"
            case "late" where n < 3: return "Preparing scene \(n)"
            case "conflicting total" where n == 3: return "Rendered layer 12 of 20"
            default: return "Rendered layer \(n) of 12"
            }
        }
        let s = renderer(status)
        let proof = mode == "changed" ? #"{"do":"done","expect":[{"changed":0}]}"# : done(status(3))
        var replies = [advance, advance]
        if mode == "same reply" { replies.append(click + "\n" + proof) }
        else { replies.append(advance) }
        // Even repeating the same true observation must not certify the batch.
        replies += Array(repeating: proof, count: 4)
        let (p, _) = pilot(Desk(s), replies)
        let result = await p.run("Render all 12 layers")
        #expect(s.pressed == [1, 1, 1] && s.rows[1].label == status(3))
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: [false, true])
    func aVerifiedCounterCanContinueUntilFinishedOrStopped(_ stop: Bool) async {
        let s = renderer { "Rendered layer \($0) of 18" }
        let (p, b) = pilot(Desk(s), Array(repeating: advance, count: 18) + [done("Rendered layer 18 of 18")])
        if stop { s.onRead = { page in if page.pressed.count == 10 { p.halt() } } }
        let result = await p.run("Render all 18 layers")
        if stop {
            #expect(result?.status == .stopped && s.pressed.count == 10)
        } else {
            #expect(result?.status == .done && b.asked.count == 19)
            #expect(s.pressed == Array(repeating: 1, count: 18) && s.rows[1].label == "Rendered layer 18 of 18")
        }
    }

    @Test(arguments: [1, 10])
    func aStalledOrRepeatingCounterRunsOutOfTurns(_ period: Int) async {
        let s = renderer { "Rendered layer \($0 % period) of 18" }
        let (p, b) = pilot(Desk(s), Array(repeating: advance, count: 28))
        let result = await p.run("Render all 18 layers")
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(!s.pressed.isEmpty && b.asked.count <= period - 1 + 7)
        if period > 1 { #expect(s.pressed.count >= period) }
    }

    @Test(arguments: ["Search the log for how to render all 12 layers", "Show the entry titled “Render all 12 layers”"])
    func aSearchResultIsNotARenderRequest(_ goal: String) async {
        let s = renderer { $0 == 0 ? "Ready" : "Rendered layer 3 of 12" }
        s.rows[0].label = "Show entry"
        let (p, _) = pilot(Desk(s), [advance, done("Rendered layer 3 of 12")])
        let result = await p.run(goal)
        #expect(result?.status == .done && s.pressed == [1])
    }

    @Test func aConflictingStartingTotalAllowsNoPress() async {
        let s = renderer { "Rendered layer \($0) of 20" }
        let (p, _) = pilot(Desk(s), [advance, done("Rendered layer 1 of 20")])
        let result = await p.run("Render 12 layers")
        #expect(result?.status == .unproven && s.pressed.isEmpty)
    }

    @Test func aCompletedCounterDuringTheFinalReadBlocksThePress() async {
        let s = renderer { "Rendered layer \($0) of 12" }
        let (p, b) = pilot(Desk(s), [advance, done("Rendered layer 12 of 12")])
        var reads = 0
        s.onRead = { page in
            if !b.asked.isEmpty {
                reads += 1
                if reads >= 2 { page.rows[1].label = "Rendered layer 12 of 12" }
            }
        }
        _ = await p.run("Render 12 layers")
        #expect(reads >= 2 && s.pressed.isEmpty)
    }

    @Test func twoPressesInOneReplySeeTheNewCounterBetweenThem() async {
        let s = renderer { $0 == 0 ? "Ready" : "Rendered layer 12 of 12" }
        let (p, _) = pilot(Desk(s), [click + "\n" + advance, done("Rendered layer 12 of 12")])
        let result = await p.run("Render 12 layers")
        #expect(s.pressed == [1] && result?.status == .done)
    }

    @Test(arguments: [0, 3], [
        #"{"do":"go","url":"https://example.org/","say":"Finished"}"#,
        #"{"do":"open","app":"Calculator","say":"Finished"}"#,
        #"{"do":"window","window":2,"say":"Finished"}"#
    ])
    func navigationCannotFinishAPartialBatch(_ presses: Int, _ move: String) async {
        let s = renderer { "Rendered layer \(3 - presses + $0) of 12" }
        let desk = Desk(s), other = Fake([])
        other.key = 2
        other.title = "Inbox"
        // Desk.view records a switch only when the target really exists.
        desk.possible = [s, other]
        let (p, _) = pilot(desk, Array(repeating: advance, count: presses) + [move])
        let result = await p.run("Render 12 layers")
        #expect(s.pressed.count == presses && s.rows[1].label == "Rendered layer 3 of 12")
        #expect(desk.did.isEmpty && desk.current()?.key == s.key)
        #expect(result != nil && result?.status != .done && result?.status != .answer)
        #expect(result?.say.contains("Finished") == false)
    }

    @Test func anAlreadyVisiblePartialCountIsNotSuccess() async {
        let s = renderer { _ in "Rendered layer 3 of 12" }
        let proof = #"{"do":"done","say":"Finished","expect":[{"shows":"Rendered layer 3 of 12"}]}"#
        let (p, _) = pilot(Desk(s), [proof])
        let result = await p.run("Render 12 layers")
        #expect(result != nil && result?.status != .done && result?.status != .answer)
        #expect(result?.say.contains("Finished") == false && s.did.isEmpty)
    }

    @Test(arguments: ["enter", "space"], ["after click", "final read", "key alone"])
    func aFocusedButtonAdvancesOnlyWhileWorkRemains(_ key: String, _ mode: String) async {
        let s = renderer { "Rendered layer \(11 + $0) of 12" }
        s.isBrowser = true
        s.app = "Safari"
        s.bundle = "com.apple.Safari"
        s.url = "https://example.org/render"
        s.rows[0].web = true
        s.at = 1
        let finished = "Rendered layer 12 of 12"
        s.onKey = { page, _ in
            page.rows[1].label = page.rows[1].label == finished ? "Rendered layer 13 of 12" : finished
        }
        let activate = #"{"do":"key","keys":"\#(key)"}"# + "\n" + #"{"do":"look"}"#
        let reply = mode == "after click" ? click + "\n" + activate : activate
        let (p, b) = pilot(Desk(s), [reply, done(finished)])
        var reads = 0
        if mode == "final read" {
            // The first check still shows 11. The renderer finishes before dispatch.
            s.onRead = { page in
                guard !b.asked.isEmpty else { return }
                reads += 1
                if reads == 2 { page.rows[1].label = finished }
            }
        }
        let result = await p.run("Render 12 layers")
        #expect(s.rows[1].label == finished)
        switch mode {
        case "after click": #expect(s.did == ["press Adjust"])
        case "final read": #expect(reads >= 2 && s.did.isEmpty)
        default: #expect(s.did == ["key \(key)"] && result?.status == .done)
        }
    }

    @Test(arguments: ["changed button", "reached target", "stop"])
    func aHighlightCannotOutliveThePress(_ change: String) async {
        let s = renderer { _ in "Rendered layer 11 of 12" }
        let (p, _) = pilot(Desk(s), [advance])
        var highlighted = false
        p.emit = { event in
            guard case .touch(_, false) = event else { return }
            highlighted = true
            switch change {
            case "changed button": s.rows[0].label = "Publish"
            case "reached target": s.rows[1].label = "Rendered layer 12 of 12"
            default: p.halt()
            }
        }
        let result = await p.run("Render 12 layers")
        #expect(highlighted && s.did.isEmpty)
        if change == "stop" { #expect(result?.status == .stopped) }
        else { #expect(result?.status == .unproven) }
    }

    @Test(arguments: [513, 1026])
    func aFieldDoesNotEarnCreditAgainAfter512OtherEdits(_ distinct: Int) throws {
        let s = Fake([Row(id: 1, kind: .field, label: "Draft")])
        var progress = PlanProgress()
        for turn in 1...1026 {
            let value = "Draft revision \(turn % distinct)"
            let step = Step(["do": "set", "id": 1, "value": value])
            let edit = try #require(PlanProgress.Edit(step, on: s))
            s.rows[0].value = value
            progress.observe([edit], on: s, turn: turn)
        }
        #expect(progress.verified == distinct && progress.last == distinct)
    }
}

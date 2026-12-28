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
    func aCountBeforeTheUnitMustReachTheTarget(_ finish: Bool) async {
        let s = renderer { "Rendered \(4 + $0) of 12 layers" }
        let presses = finish ? 8 : 0
        let status = "Rendered \(4 + presses) of 12 layers"
        let (p, b) = pilot(Desk(s), Array(repeating: advance, count: presses) + [done(status)])
        let result = await p.run("Render 12 layers")
        #expect(b.asked.count == presses + 1 && s.rows[1].label == status)
        #expect(s.pressed == Array(repeating: 1, count: presses))
        if finish { #expect(result?.status == .done) }
        else { #expect(result?.status == .unproven || result?.status == .ask) }
    }

    @Test(arguments: [false, true])
    func aLayerIdentifierIsNotACompletedCount(_ countAppears: Bool) async throws {
        let goal = "Render all 12 layers"
        let s = renderer { _ in "Rendered layer #11" }
        var batch = try #require(BatchProgress(goal, on: s))
        let identifier = "Rendered layer #12", count = "Rendered 12 of 12 layers"
        s.rows[1].label = identifier
        batch.observe(s, control: "adjust", turn: 1)
        #expect(batch.last == 0)

        // Start the actual planner on #12. A later read of the same row may
        // supply a real total without another action on the renderer.
        let replies = countAppears ? [#"{"do":"look"}"#, done(count)] : [done(identifier)]
        let (p, brain) = pilot(Desk(s), replies)
        s.onRead = { page in
            if countAppears && !brain.asked.isEmpty { page.rows[1].label = count }
        }
        let result = await p.run(goal)
        #expect(brain.asked.first?.contains(identifier) == true && s.did.isEmpty)
        if countAppears {
            #expect(brain.asked.last?.contains(count) == true && result?.status == .done)
        } else {
            #expect(result?.status == .unproven || result?.status == .ask)
        }
    }

    @Test(arguments: [false, true])
    func aChatMessageCannotReplaceTheRenderCounter(_ inChat: Bool) async {
        let s = renderer { _ in "Rendered layer 11 of 12" }
        s.rows[1].frame = CGRect(x: 20, y: 50, width: 220, height: 24)
        s.rows[1].passageGroup = 10
        s.rows[3] = Row(id: 4, kind: .text, label: "Chat", frame: CGRect(x: 540, y: 300, width: 200, height: 24))
        s.rows[3].isHeading = true
        s.rows[3].passageGroup = 20
        let finished = "Rendered layer 12 of 12"
        s.onPress = { page, _ in
            if inChat {
                page.rows.remove(at: 1)
                var message = Row(id: 5, kind: .text, label: finished, frame: CGRect(x: 540, y: 340, width: 220, height: 24))
                message.passageGroup = 20
                page.rows.append(message)
            } else {
                page.rows[1].label = finished
            }
        }
        let (p, _) = pilot(Desk(s), [advance, done(finished)])
        let result = await p.run("Render 12 layers")
        #expect(s.pressed == [1] && s.row(inChat ? 5 : 2)?.label == finished)
        if inChat {
            #expect(s.row(2) == nil && (result?.status == .unproven || result?.status == .ask))
        } else {
            #expect(result?.status == .done)
        }
    }

    @Test(arguments: [false, true])
    func aLateFirstCountMustComeFromTheRendererNotChat(_ inChat: Bool) async {
        let s = renderer { _ in "Ready" }
        s.rows[0].frame = CGRect(x: 20, y: 20, width: 100, height: 24)
        s.rows[1].frame = CGRect(x: 20, y: 50, width: 220, height: 24)
        s.rows[0].passageGroup = 10
        s.rows[1].passageGroup = 10
        s.rows[3] = Row(id: 4, kind: .text, label: "Chat", frame: CGRect(x: 540, y: 300, width: 200, height: 24))
        s.rows[3].isHeading = true
        s.rows[3].passageGroup = 20
        s.rows.append(Row(id: 5, kind: .text, label: "Waiting", frame: CGRect(x: 540, y: 340, width: 220, height: 24)))
        s.rows[4].passageGroup = 20
        let finished = "Rendered layer 12"
        let (p, brain) = pilot(Desk(s), [advance, #"{"do":"look"}"#, done(finished)])
        s.onPress = { page, _ in page.rows[1].label = "Saving preview" }
        s.onRead = { page in
            if brain.asked.count >= 2 { page.rows[inChat ? 4 : 1].label = finished }
        }
        let result = await p.run("Render all 12 layers")
        #expect(s.pressed == [1] && brain.asked.first?.contains("Ready") == true)
        #expect(brain.asked.dropFirst().first?.contains("Saving preview") == true)
        #expect(brain.asked.count == 3 && brain.asked.last?.contains(finished) == true)
        if inChat {
            #expect(s.row(2)?.label == "Saving preview" && s.row(5)?.label == finished)
            #expect(result?.status == .unproven || result?.status == .ask)
        } else {
            #expect(s.row(2)?.label == finished && result?.status == .done)
        }
    }

    @Test func aRollbackAfterThreeNewLayersCannotAuthorizeAFourthPress() async {
        let s = renderer { "Rendered layer \(2 + $0) of 12" }
        let look = #"{"do":"look"}"#
        let (p, brain) = pilot(Desk(s), [advance, advance, advance, look, look, advance])
        s.onRead = { page in
            if brain.asked.count == 4 { page.rows[1].label = "Saving preview" }
            if brain.asked.count == 5 { page.rows[1].label = "Rendered layer 4 of 12" }
        }
        let result = await p.run("Render another 3 layers")
        let observations = ["Rendered layer 2 of 12", "Rendered layer 3 of 12", "Rendered layer 4 of 12",
                            "Rendered layer 5 of 12", "Saving preview", "Rendered layer 4 of 12"]
        #expect(brain.asked.count == observations.count)
        for (prompt, status) in zip(brain.asked, observations) {
            #expect(prompt.contains(status))
        }
        #expect(s.pressed == [1, 1, 1] && s.row(2)?.label == "Rendered layer 4 of 12")
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: [false, true])
    func aCheckpointDistinguishesAReachedTargetFromAnUnfinishedRedraw(_ reached: Bool) throws {
        let goal = reached ? "Render another 3 layers" : "Render 98 layers"
        let s = renderer { _ in reached ? "Rendered layer 2 of 12" : "Rendered layer 96 of 98" }
        var batch = try #require(BatchProgress(goal, on: s))
        for n in (reached ? [3, 4, 5] : [97]) {
            s.rows[1].label = "Rendered layer \(n) of \(reached ? 12 : 98)"
            batch.observe(s, control: "adjust", turn: n)
        }
        #expect((batch.gap == nil) == reached)
        s.rows[1].label = "Saving preview"
        batch.observe(s, control: "", turn: 98)
        s.rows[1].label = reached ? "Rendered layer 4 of 12" : "Rendered layer 95 of 98"
        var resumed = try #require(BatchProgress(goal, on: s, resuming: batch.checkpoint))
        #expect(resumed.gap != nil && resumed.unchanged(s) == !reached)
        if reached { return }
        for n in 96...98 {
            s.rows[1].label = "Rendered layer \(n) of 98"
            resumed.observe(s, control: "adjust", turn: n - 95)
            #expect(resumed.last == (n == 98 ? 3 : 0))
        }
        #expect(resumed.gap == nil && !resumed.unchanged(s))
    }

    @Test(arguments: ["Render another 3 layers", "Render the next 3 layers", "Render 3 more layers"])
    func aRelativeRequestKeepsItsOriginalBaselineWhenResumed(_ goal: String) throws {
        let s = renderer { _ in "Rendered layer 2 of 12" }
        var batch = try #require(BatchProgress(goal, on: s))
        s.rows[1].label = "Rendered layer 3 of 12"
        batch.observe(s, control: "adjust", turn: 1)
        #expect(batch.gap != nil)
        var resumed = try #require(BatchProgress(goal, on: s, resuming: batch.checkpoint))
        s.rows[1].label = "Rendered layer 5 of 12"
        resumed.observe(s, control: "adjust", turn: 2)
        #expect(resumed.gap == nil && !resumed.unchanged(s))
        s.rows[1].label = "Rendered layer 5 of 20"
        resumed.observe(s, control: "", turn: 3)
        #expect(resumed.gap != nil)
    }

    @Test(arguments: ["Ready", "Rendered layer 2 of 4"])
    func aRelativeRequestNeedsAVerifiableStartAndRoomToFinish(_ first: String) async {
        let s = renderer { _ in first }
        let (p, _) = pilot(Desk(s), [advance, done(first)])
        let result = await p.run("Render another 3 layers")
        #expect(result?.status != .done && s.pressed.isEmpty)
    }

    @Test func anotherThreeLayersStartsAtTheVisibleCount() async {
        let s = renderer { "Rendered layer \(2 + $0)" }
        let (p, _) = pilot(Desk(s), [advance, done("Rendered layer 3"), advance, advance, done("Rendered layer 5")])
        let result = await p.run("Render another 3 layers")
        #expect(result?.status == .done)
        #expect(s.pressed == [1, 1, 1] && s.rows[1].label == "Rendered layer 5")
    }

    @Test(arguments: ["Render another 3 layers in Practice", #"Render 3 more layers in "Practice""#])
    func aNamedRelativeJobNeedsThreeNewLayersInTheRequestedWindow(_ goal: String) async {
        let s = renderer { "Rendered layer \(2 + $0) of 12" }
        s.title = "Practice"
        let desk = Desk(s)
        desk.possible = [s]
        // The first proposed finish proves the absolute count of three, only one new layer.
        let replies = [advance, done("Rendered layer 3 of 12"), advance, advance, done("Rendered layer 5 of 12")]
        let (p, b) = pilot(desk, replies)
        let result = await p.run(goal)
        #expect(result?.status == .done && b.asked.count == replies.count)
        #expect(s.pressed == [1, 1, 1] && s.rows[1].label == "Rendered layer 5 of 12")
        #expect(desk.did.isEmpty)
    }

    @Test(arguments: ["wrong title", "same title, new window"])
    func aDifferentWindowCannotProveANamedRelativeJob(_ mode: String) async {
        let s = renderer { "Rendered layer \(2 + $0) of 12" }
        s.title = mode == "wrong title" ? "Rehearsal" : "Practice"
        let desk = Desk(s)
        desk.possible = [s]
        let finished = "Rendered layer 5 of 12"
        if mode == "same title, new window" {
            let replacement = renderer { _ in finished }
            replacement.title = s.title
            replacement.key = 2
            let update = s.onPress
            s.onPress = { [weak desk] page, row in
                update(page, row)
                if page.pressed.count == 3 {
                    // The old read and the new window agree on title, controls and count.
                    desk?.possible = [replacement]
                    desk?.front = replacement
                }
            }
        }
        let (p, _) = pilot(desk, [advance, advance, click + "\n" + done(finished)])
        let result = await p.run("Render another 3 layers in Practice")
        #expect(result?.status == .unproven || result?.status == .ask)
        if mode == "same title, new window" {
            #expect(s.pressed == [1, 1, 1] && desk.current()?.key == 2)
            #expect(desk.current()?.row(2)?.label == finished)
        }
    }

    @Test(arguments: ["Render another 3 layers", "Render 12 layers"])
    func anAnswerCannotSkipTheStartingCount(_ goal: String) async {
        let s = renderer { _ in "Rendered layer 2" }
        let (p, _) = pilot(Desk(s), [#"{"do":"answer","say":"Finished"}"#])
        let result = await p.run(goal)
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(result?.say.contains("Finished") == false && s.did.isEmpty)
    }

    @Test func aMissingCounterDoesNotAuthorizeAnotherPress() async {
        let s = renderer { $0 == 0 ? "Rendered layer 2" : ($0 == 1 ? "Saving preview" : "Preview saved") }
        let (p, _) = pilot(Desk(s), [advance, advance, done("Preview saved")])
        let result = await p.run("Render 12 layers")
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(s.pressed == [1] && s.rows[1].label == "Saving preview")
    }

    @Test(arguments: [false, true])
    func onlyTheReturningCounterCanProveTheBatch(_ recovers: Bool) async {
        let s = renderer { $0 == 0 ? "Rendered layer 2" : "Saving preview" }
        let status = recovers ? "Rendered layer 12" : "Preview saved"
        let (p, brain) = pilot(Desk(s), [advance, #"{"do":"look"}"#, done(status)])
        // The preview finishes on its own while the planner waits for a fresh count.
        s.onRead = { page in
            if brain.asked.count >= 2 { page.rows[1].label = status }
        }
        let result = await p.run("Render 12 layers")
        #expect(brain.asked.count == 3 && brain.asked[1].contains("Saving preview"))
        #expect(s.pressed == [1] && s.rows[1].label == status)
        if recovers { #expect(result?.status == .done) }
        else { #expect(result?.status == .unproven || result?.status == .ask) }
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
        // The search shortcut must leave the terminal's field for the planner.
        // Otherwise a successful navigation would never exercise this check.
        s.rows[0].label = "Show entry"
        s.rows.append(Row(id: 5, kind: .field, label: "Search terminal log"))
        #expect(BatchProgress(goal, on: s) == nil)
        let desk = Desk(s)
        let (p, brain) = pilot(desk, [advance, done("Rendered layer 3 of 12")])
        let result = await p.run(goal)
        #expect(brain.asked.count == 2 && desk.did.isEmpty)
        #expect(result?.status == .done && s.pressed == [1])
    }

    @Test(arguments: [3, 12])
    func continuingAfterAFieldEditStillChecksTheRenderCount(_ count: Int) async throws {
        let s = renderer { _ in "Rendered layer 3 of 12" }
        s.rows.append(Row(id: 5, kind: .field, label: "Output name"))
        let look = #"{"do":"look"}"#
        let edit = #"{"do":"set","id":5,"value":"Preview"}"# + "\n" + look
        let pause = [edit] + Array(repeating: look, count: 7)
        let status = "Rendered layer \(count) of 12"
        let (p, brain) = pilot(Desk(s), pause + [done(status)])
        let first = await p.run("Render 12 layers", direct: true)
        #expect(first?.status == .unproven && brain.asked.count == pause.count)
        #expect(s.did == ["set Output name=Preview"] && s.rows[4].value == "Preview")
        try #require(p.continuesPlan("Continue"))

        // The render may finish while paused. A verified output name alone proves no layers.
        s.rows[1].label = status
        let next = await p.run("Continue", direct: true)
        #expect(brain.asked.count == pause.count + 1 && brain.asked.last?.contains("Render 12 layers") == true)
        #expect(s.did == ["set Output name=Preview"])
        if count == 12 {
            #expect(next?.status == .done)
        } else {
            #expect(next?.status == .unproven && next?.say.contains("3 of 12") == true)
        }
    }

    @Test(arguments: [false, true])
    func aBulkPressCannotCrossTheRenderTarget(_ afterClick: Bool) async {
        let start = afterClick ? 11 : 12
        let s = renderer { "Rendered layer \(start + $0) of 12" }
        let bulkStep = #"{"do":"each","ids":[1],"press":"Adjust"}"#
        let proof = done("Rendered layer 12 of 12")
        let reply = (afterClick ? click + "\n" : "") + bulkStep + "\n" + proof
        let (p, brain) = pilot(Desk(s), [reply, proof])
        _ = await p.run("Render 12 layers")
        #expect(!brain.asked.isEmpty)
        #expect(s.pressed == (afterClick ? [1] : []))
        #expect(s.rows[1].label == "Rendered layer 12 of 12")
    }

    @Test(arguments: [false, true])
    func aBulkPressHonorsStopDuringTheHighlight(_ stop: Bool) async {
        let s = renderer { "Rendered layer \(11 + $0) of 12" }
        let bulkStep = #"{"do":"each","ids":[1],"press":"Adjust"}"#
        let (p, _) = pilot(Desk(s), [bulkStep + "\n" + done("Rendered layer 12 of 12")])
        var highlighted = false
        p.emit = { [weak p] event in
            guard case .touch(_, false) = event else { return }
            highlighted = true
            if stop { p?.halt() }
        }
        // Exercise Bulk.run even if a numbered job disallows whole-list actions.
        let result = await p.run("Adjust the scene preview once")
        #expect(highlighted)
        if stop {
            #expect(result?.status == .stopped && s.did.isEmpty)
            #expect(s.rows[1].label == "Rendered layer 11 of 12")
        } else {
            #expect(result?.status == .done && s.pressed == [1])
            #expect(s.rows[1].label == "Rendered layer 12 of 12")
        }
    }

    @Test func aConflictingStartingTotalAllowsNoPress() async {
        let s = renderer { "Rendered layer \($0) of 20" }
        let (p, _) = pilot(Desk(s), [advance, done("Rendered layer 1 of 20")])
        let result = await p.run("Render 12 layers")
        #expect(result?.status == .unproven && s.pressed.isEmpty)
    }

    @Test func aScrollWithEmptyChecksCannotFinishTheLastLayer() async {
        let s = renderer { _ in "Rendered layer 11 of 12" }
        let scroll = #"{"do":"scroll","way":"down"}"#
        let finish = #"{"do":"done","say":"Finished","expect":[]}"#
        let (p, b) = pilot(Desk(s), [scroll + "\n" + finish])
        let result = await p.run("Render 12 layers")
        #expect(b.asked.count == 1 && s.did == ["scroll down"] && s.row(2)?.label == "Rendered layer 11 of 12")
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(result?.say.contains("Finished") == false)
    }

    @Test(arguments: ["delayed", "stop", "never"])
    func theLastClickAndDoneCanWaitForTheCounterWithoutAnotherPress(_ mode: String) async {
        let s = renderer { _ in "Rendered layer 11 of 12" }
        let finished = "Rendered layer 12 of 12"
        let (p, b) = pilot(Desk(s), [click + "\n" + done(finished)])
        var reads = 0
        s.onRead = { [weak p] page in
            guard !page.pressed.isEmpty else { return }
            reads += 1
            // The first read after dispatch still has the old value.
            if reads == 2 {
                if mode == "stop" { p?.halt() }
                if mode == "delayed" { page.rows[1].label = finished }
            }
            // A runaway wait fails the timeout control instead of hanging the suite.
            if reads > 64 { p?.halt() }
        }
        let result = await p.run("Render all 12 layers")
        #expect(s.pressed == [1] && b.asked.count == 1 && reads >= 2 && reads <= 64)
        switch mode {
        case "delayed": #expect(result?.status == .done && s.row(2)?.label == finished)
        case "stop": #expect(result?.status == .stopped)
        default: #expect(result?.status == .unproven || result?.status == .ask)
        }
    }

    @Test(arguments: [false, true])
    func oneApprovalDoesNotEraseProgressFromLaterIndependentPresses(_ allow: Bool) async {
        let s = renderer { _ in "Rendered layer 0 of 8" }
        s.rows.append(Row(id: 5, kind: .button, label: "Allow rendering"))
        s.onPress = { page, row in
            if row.id == 5 { page.rows[4].enabled = false; return }
            page.rows[1].label = "Rendered layer \(page.pressed.count - 1) of 8"
        }
        let setup = #"{"do":"click","id":5,"on":"Allow rendering"}"# + "\n" + #"{"do":"look"}"#
        let replies = [setup] + Array(repeating: advance, count: 8) + [done("Rendered layer 8 of 8")]
        let (p, b) = pilot(Desk(s), replies)
        var questions: [String] = []
        p.approve = { question in questions.append(question); return allow }
        let result = await p.run("Render all 8 layers")
        #expect(questions.count == 1 && questions.first?.contains("Allow rendering") == true)
        if allow {
            #expect(result?.status == .done && b.asked.count == replies.count)
            #expect(s.pressed == [5] + Array(repeating: 1, count: 8) && s.row(2)?.label == "Rendered layer 8 of 8")
        } else {
            #expect(result?.status == .declined && b.asked.count == 1 && s.did.isEmpty)
        }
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

    @Test(arguments: [false, true])
    func aQueuedMenuCannotRepeatTheFinalPress(_ batch: Bool) async {
        let s = renderer { "Rendered layer \(11 + $0) of 12" }
        s.menus = [["Render", "Next Layer"]]
        let menu = #"{"do":"menu","path":["Render","Next Layer"]}"#
        let proof = done("Rendered layer 12 of 12")
        let reply = [click, menu, proof].joined(separator: "\n")
        let (p, b) = pilot(Desk(s), [reply, proof])
        _ = await p.run(batch ? "Render 12 layers" : "Adjust the scene preview and use the next layer menu")
        #expect(!b.asked.isEmpty && s.pressed == [1] && s.rows[1].label == "Rendered layer 12 of 12")
        // The fake records a menu dispatch separately from a numbered press.
        #expect(s.did == (batch ? ["press Adjust"] : ["press Adjust", "menu Render/Next Layer"]))
    }

    @Test(arguments: [true, false], [
        #"{"do":"point","x":500,"y":500,"on":"Adjust"}"#,
        #"{"do":"drag","from":[500,500],"to":[520,500],"on":"Adjust"}"#,
        #"{"do":"hold","keys":"space"}"#
    ])
    func aQueuedGestureCannotRepeatTheFinalPress(_ batch: Bool, _ gesture: String) async {
        let s = renderer { "Rendered layer \(11 + $0) of 12" }
        // A sparse view supplies a picture on the first turn. The numbered
        // button, the centre of that picture and keyboard focus all coincide.
        s.rows.removeLast()
        let box = CGRect(x: s.frame.midX - 30, y: s.frame.midY - 10, width: 60, height: 20)
        s.rows[0].frame = box
        s.at = 1
        let finished = "Rendered layer 12 of 12"
        s.onTouch = { page, _ in
            page.rows[1].label = page.rows[1].label == finished ? "Rendered layer 13 of 12" : finished
        }
        let reply = (batch ? click + "\n" : "") + gesture + "\n" + done(finished)
        let (p, b) = pilot(Desk(s), [reply, done(finished)])
        p.sight = { screen in Sight(image: nil, lines: [Sight.Line("Adjust", box)], frame: screen.frame) }
        let result = await p.run(batch ? "Render 12 layers" : "Adjust the scene preview once")
        #expect(b.asked.first?.contains(#""Adjust" at 500,500"#) == true)
        #expect(s.rows[1].label == finished)
        if batch {
            #expect(s.pressed == [1] && s.touched.isEmpty)
        } else {
            #expect(s.pressed.isEmpty && s.touched.count == 1 && result?.status == .done)
        }
    }

    @Test func aPlannerChosenAppCannotProveAnUnnamedRenderJob() async {
        let launcher = Fake(["Calculator", "Notes", "Practice", "Preview"].enumerated().map {
            Row(id: $0.offset + 1, kind: .row, label: $0.element)
        })
        launcher.app = "Finder"
        launcher.bundle = "com.apple.finder"
        launcher.title = "Applications"
        let calculator = Fake((1...4).map { Row(id: $0, kind: .button, label: String($0)) })
        calculator.key = 2
        calculator.app = "Calculator"
        calculator.bundle = "com.apple.calculator"
        calculator.title = "Calculator"
        let desk = Desk(launcher)
        desk.possible = [launcher]
        desk.onOpen = { [weak desk] _ in
            desk?.front = calculator
            desk?.possible = [launcher, calculator]
            return calculator
        }
        // Separate replies exercise a later done without any evidence beyond the launch.
        let open = #"{"do":"open","app":"Calculator"}"#
        let (p, b) = pilot(desk, [open, #"{"do":"done","say":"Finished"}"#])
        let result = await p.run("Render 12 layers")
        #expect(!b.asked.isEmpty && launcher.did.isEmpty && calculator.did.isEmpty)
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(result?.say.contains("Finished") == false)
    }

    @Test(arguments: ["requested app", "other app", "wrong window", "after press"])
    func openingTheRequestedRendererIsOnlyTheStartOfTheJob(_ mode: String) async {
        let started = mode == "after press"
        let launcher = started ? renderer { _ in "Ready" } : Fake([
            Row(id: 10, kind: .row, label: "Calendar"),
            Row(id: 11, kind: .row, label: "Notes"),
            Row(id: 12, kind: .row, label: "Practice"),
            Row(id: 13, kind: .row, label: "Preview")
        ])
        launcher.app = started ? "Practice" : "Finder"
        launcher.title = started ? "Practice" : "Applications"
        launcher.bundle = started ? "test.practice" : "com.apple.finder"
        let target = renderer { "Rendered layer \(2 + $0) of 12" }
        target.key = 2
        target.ownerPID = 2
        target.app = "Practice"
        target.bundle = "test.practice"
        target.title = mode == "wrong window" ? "Rehearsal" : "Practice"
        let desk = Desk(launcher)
        desk.apps.insert("practice")
        desk.possible = [launcher]
        desk.onOpen = { [weak desk] _ in
            desk?.front = target
            desk?.possible = [launcher, target]
            return target
        }
        let app = mode == "other app" ? "Calculator" : "Practice"
        let open = #"{"do":"open","app":"\#(app)","say":"Finished"}"#
        let replies = (started ? [advance] : []) + [open, advance, advance, advance, done("Rendered layer 5 of 12")]
        let (p, b) = pilot(desk, replies)
        let result = await p.run(started ? "Render 12 layers" : "Render another 3 layers in Practice")
        #expect(!b.asked.isEmpty && launcher.pressed == (started ? [1] : []))
        if mode == "requested app" {
            #expect(desk.did == ["open Practice"] && b.asked.count == replies.count)
            #expect(b.asked.dropFirst().first?.contains("Rendered layer 2 of 12") == true)
            #expect(result?.status == .done && target.pressed == [1, 1, 1] && target.row(2)?.label == "Rendered layer 5 of 12")
        } else {
            #expect(result?.status == .unproven || result?.status == .ask)
            #expect(result?.say.contains("Finished") == false && target.did.isEmpty)
            if mode != "wrong window" { #expect(desk.did.isEmpty) }
        }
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

    @Test(arguments: [false, true])
    func anAlreadyVisiblePartialCountIsNotSuccess(_ partial: Bool) async {
        let s = renderer { _ in "Rendered layer 3 of 12" }
        s.partial = partial
        let proof = #"{"do":"done","say":"Finished","expect":[{"shows":"Rendered layer 3 of 12"}]}"#
        let (p, _) = pilot(Desk(s), [proof])
        let result = await p.run("Render 12 layers")
        #expect(result != nil && result?.status != .done && result?.status != .answer)
        #expect(result?.say.contains("Finished") == false && s.did.isEmpty)
    }

    @Test(arguments: ["enter", "space"], ["after click", "final read", "key alone", "no tab read"])
    func aFocusedButtonAdvancesOnlyWhileWorkRemains(_ key: String, _ mode: String) async {
        let s = renderer { "Rendered layer \(11 + $0) of 12" }
        s.isBrowser = true
        s.app = "Safari"
        s.bundle = "com.apple.Safari"
        s.url = "https://example.org/render"
        s.rows[0].web = true
        s.at = 1
        // A complete scan of a standalone window returns an empty strip.
        // A failed scan (Fake's default) must still prevent every activation.
        if mode != "no tab read" { s.onNativeTabs = { $0.tabs } }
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
        if mode == "no tab read" {
            #expect(s.rows[1].label == "Rendered layer 11 of 12" && s.did.isEmpty)
            #expect(result?.status == .unproven || result?.status == .ask)
            return
        }
        #expect(s.rows[1].label == finished)
        switch mode {
        case "after click": #expect(s.did == ["press Adjust"])
        case "final read": #expect(reads >= 2 && s.did.isEmpty)
        default: #expect(s.did == ["key \(key)"] && result?.status == .done)
        }
    }

    @Test(arguments: ["changed button", "reached target", "initially ready", "stop"])
    func aHighlightCannotOutliveThePress(_ change: String) async {
        let s = renderer { _ in change == "initially ready" ? "Ready" : "Rendered layer 11 of 12" }
        let (p, _) = pilot(Desk(s), [advance])
        var highlighted = false
        p.emit = { event in
            guard case .touch(_, false) = event else { return }
            highlighted = true
            switch change {
            case "changed button": s.rows[0].label = "Publish"
            case "reached target", "initially ready": s.rows[1].label = "Rendered layer 12 of 12"
            default: p.halt()
            }
        }
        let result = await p.run("Render 12 layers")
        #expect(highlighted && s.did.isEmpty)
        if change == "stop" { #expect(result?.status == .stopped) }
        else { #expect(result?.status == .unproven) }
    }

    @Test func anObservedJumpStillSetsTheHighWaterMark() throws {
        let s = renderer { "Rendered layer \($0) of 12" }
        var batch = try #require(BatchProgress("Render 12 layers", on: s))
        func show(_ count: Int, turn: Int) {
            s.rows[1].label = "Rendered layer \(count) of 12"
            batch.observe(s, control: "adjust", turn: turn)
        }
        show(8, turn: 1)
        let last = batch.last
        show(7, turn: 2)
        show(8, turn: 3)
        #expect(batch.last == last)
        show(9, turn: 4)
        #expect(batch.last == 4)
    }

    @Test(arguments: [false, true], ["before press", "before proof", "same tab"])
    func identicalTabsCannotShareAPressOrItsProof(_ separateStrip: Bool, _ change: String) async {
        let finished = "Rendered layer 12 of 12"
        let s = renderer { _ in "Rendered layer 11 of 12" }
        s.isBrowser = true
        s.app = "Safari"
        s.bundle = "com.apple.Safari"
        s.title = "Scene A"
        s.url = "https://example.org/render"
        s.rows[0].web = true
        var strip = [Row(id: 10, kind: .tab, label: s.title, selected: true),
                     Row(id: 11, kind: .tab, label: s.title, selected: false)]
        if !separateStrip { s.rows += strip }
        s.onNativeTabs = { page in separateStrip ? strip : page.tabs }
        func switchTab(_ page: Fake) {
            strip[0].selected = false
            strip[1].selected = true
            if !separateStrip { page.rows = page.rows.filter { $0.kind != .tab } + strip }
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + done(finished)])
        p.emit = { event in
            if case .touch(_, false) = event, change == "before press" { switchTab(s) }
        }
        s.onPress = { page, _ in
            if change == "before proof" { switchTab(page) }
            page.rows[1].label = finished
        }
        let result = await p.run("Render 12 layers")
        #expect(s.pressed == (change == "before press" ? [] : [1]))
        if change == "same tab" {
            #expect(result?.status == .done)
        } else {
            #expect(strip[1].selected == true)
            #expect(result?.status == .ask || result?.status == .unproven)
        }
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

    @Test func aDisabledNumberedFieldCannotCompleteTheFill() throws {
        let s = Fake([Row(id: 1, kind: .field, label: "Row 1"),
                      Row(id: 2, kind: .field, label: "Row 2")])
        s.rows[0].value = "Done"
        s.rows[1].value = "Done"
        s.rows[1].enabled = false
        let fill = try #require(PlanProgress.NumberedFill("Fill each of the 2 rows with Done"))
        var progress = PlanProgress()
        progress.observeFill(fill, on: s)
        #expect(progress.missingField(fill, on: s) != nil)
    }
}

import Foundation
import Testing
@testable import TerpCore

@Test(arguments: [false, true])
func returningPreviewAfterEditAndPause(retarget: Bool) throws {
    let original = Row(id: 7, kind: .button, label: "Preview", url: "https://example.org/preview", web: true)
    let other = Row(id: 2, kind: .field, label: "Other", value: "x", web: true)
    let s = Fake([other, Row(id: 1, kind: .field, label: "Name", web: true), original])
    s.isBrowser = true
    s.url = "https://example.org/form"
    var progress = PlanProgress()
    let step = Step(["do": "set", "id": 1, "value": "Ada"])
    let edit = try #require(PlanProgress.Edit(step, on: s))
    s.rows[1].value = "Ada"
    let scroll = try #require(PlanProgress.Scroll(edit, on: s))
    let updated = s.rows[1]
    s.rows = [other]
    progress.observe([edit], on: s, turn: 1, resumable: true, scroll: scroll)
    let pause = try #require(progress.pause("Fill the form", [step], on: s, prior: nil))
    s.rows = [other, updated, original]
    if retarget { s.rows[2].url = "https://example.org/other" }
    var live = PlanProgress.LiveForm(pause)
    #expect(live.scrolled(s) == !retarget)
}

@Suite struct DynamicWizardTests {
    private let goal = "Prepare a draft instance with Ubuntu and disk size 32. Keep the name and project. Do not submit."
    private let choose = #"{"do":"click","id":2,"on":"Ubuntu"}"# + "\n" + #"{"do":"look"}"#
    private let disk = #"{"do":"set","id":14,"value":"32"}"# + "\n" + #"{"do":"look"}"#
    private let done = #"{"do":"done","say":"Draft prepared.","expect":[{"id":2,"selected":true},{"id":14,"value":"32"}]}"#

    private func wizard(_ redraw: @escaping (Fake) -> Void) -> Fake {
        let s = Fake([Row(id: 1, kind: .field, label: "Name", value: "demo", web: true),
                      Row(id: 2, kind: .radio, label: "Ubuntu", selected: false, web: true),
                      Row(id: 3, kind: .radio, label: "Debian", selected: true, web: true),
                      Row(id: 4, kind: .field, label: "Disk size", web: true),
                      Row(id: 5, kind: .field, label: "Project", value: "test", web: true),
                      Row(id: 6, kind: .button, label: "Create", web: true)])
        s.isBrowser = true
        s.app = "Safari"
        s.bundle = "com.apple.Safari"
        s.title = "New instance"
        s.url = "https://example.org/instances/new"
        s.rows[1].radioGroup = 20
        s.rows[2].radioGroup = 20
        s.onPress = { page, row in
            guard row.id == 2, page.rows[1].selected == false else { return }
            page.rows[1].selected = true
            page.rows[2].selected = false
            // The first read proves the image choice on the original form.
            // The next read sees the dependent controls rebuilt by the page.
            page.onRead = { before in
                before.onRead = { after in
                    after.onRead = { _ in }
                    redraw(after)
                }
            }
        }
        return s
    }

    @Test(arguments: ["immediate", "same reply", "second rebuild", "changed while submitting"])
    func noActionUsesNumbersChosenBeforeARebuild(_ when: String) async {
        let s = wizard { page in
            page.rows[3].id = 14
            if when == "second rebuild" {
                page.onRead = { again in
                    again.onRead = { _ in }
                    again.rows[3].id = 15
                }
            }
        }
        if when == "immediate" || when == "changed while submitting" {
            s.onPress = { page, row in
                guard row.id == 2 else { return }
                page.rows[1].selected = true
                page.rows[2].selected = false
                page.rows[3].id = 14
                if when == "changed while submitting" { page.rows[3].value = "64" }
            }
        }
        let stale = #"{"do":"click","id":2,"on":"Ubuntu"}"# + "\n" + #"{"do":"click","id":6,"on":"Create"}"# + "\n" + #"{"do":"look"}"#
        let (p, _) = pilot(Desk(s), [stale, disk, done])
        var asked = false
        p.approve = { _ in asked = true; return false }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [2] && !asked)
        if when == "immediate" || when == "same reply" {
            #expect(result?.status == .done && s.row(14)?.value == "32")
        } else {
            #expect(result?.status == .ask || result?.status == .unproven)
            #expect(s.did == ["press Ubuntu"])
        }
    }

    @Test(arguments: [false, true])
    func aFreshLookFindsTheNewDiskWithoutPressingUbuntuTwice(_ replay: Bool) async {
        let s = wizard { $0.rows[3].id = 14 }
        let (p, b) = pilot(Desk(s), [choose] + (replay ? [choose] : []) + [disk, done])
        let result = await p.run(goal, direct: true)
        let view = b.asked.dropFirst().first ?? ""
        #expect(view.contains("[14] field \"Disk size\"") && view.contains("[2] radio \"Ubuntu\" (selected)"))
        #expect(s.pressed == [2] && s.row(2)?.selected == true && s.row(3)?.selected == false)
        if replay && result?.status != .done {
            #expect(result?.status == .ask || result?.status == .unproven)
            #expect(s.did == ["press Ubuntu"] && s.row(14)?.value == "")
        } else {
            #expect(result?.status == .done && s.row(14)?.value == "32")
            #expect(s.did == ["press Ubuntu", "set Disk size=32"])
        }
    }

    @Test(arguments: ["continue", "replay", "edited disk", "different account", "different location", "clock tick", "different site", "stop"])
    func continueAfterAQuestionKeepsTheVerifiedImageChoice(_ mode: String) async {
        let s = wizard { $0.rows[3].id = 14 }
        s.rows.append(Row(id: 19, kind: .text, label: mode == "different location" ? "Location: East" : "Account: Alpha", web: true))
        s.rows.append(Row(id: 20, kind: .text, label: "10:01", web: true))
        let question = "Ubuntu selected. Shall I continue?"
        let ask = #"{"do":"ask","say":"Ubuntu selected. Shall I continue?"}"#
        let repeatChoice = ["replay", "different site", "stop"].contains(mode)
        let (p, b) = pilot(Desk(s), [choose, ask] + (repeatChoice ? [choose] : []) + [disk, done])
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .ask && first?.say == question && b.asked.count == 2)
        #expect(s.pressed == [2] && s.row(2)?.selected == true && s.row(14)?.value == "")
        #expect(p.continuesPlan("Continue"))

        p.forgetOpenedApp(keepPlan: true)
        switch mode {
        case "edited disk": s.rows[3].value = "64"
        case "different account": s.rows[6].label = "Account: Beta"
        case "different location": s.rows[6].label = "Location: West"
        case "clock tick": s.rows[7].label = "10:02"
        case "different site": s.url = "https://example.net/instances/new"
        case "stop": p.halt()
        default: break
        }
        let talk = ["user: \(goal)", "assistant: \(question)"]
        let next = await p.run("Continue", talk: talk, direct: true)
        if ["edited disk", "different account", "different location", "different site", "stop"].contains(mode) {
            #expect(next?.status != .done)
            // A second bare Continue must not fall through to a fresh attempt.
            _ = await p.run("Continue", talk: talk, direct: true)
            #expect(s.did == ["press Ubuntu"] && s.row(14)?.value == (mode == "edited disk" ? "64" : ""))
        } else {
            // The original request must be the active goal, even when it also appears in talk.
            let prompt = b.asked.dropFirst(2).first ?? ""
            #expect(prompt.contains("Goal: \(goal.json)"))
            if mode == "replay" && next?.status != .done {
                #expect(s.did == ["press Ubuntu"] && s.row(14)?.value == "")
            } else {
                #expect(next?.status == .done && s.row(14)?.value == "32")
                #expect(s.did == ["press Ubuntu", "set Disk size=32"])
            }
        }
        #expect(s.pressed == [2] && s.row(2)?.selected == true)
    }

    @Test(arguments: ["", "https://example.org/instances/other"])
    func aStaleBrowserSnapshotCannotResumeAQuestion(_ livePage: String) async {
        let s = wizard { $0.rows[3].id = 14 }
        let ask = #"{"do":"ask","say":"Ubuntu selected. Shall I continue?"}"#
        let (p, b) = pilot(Desk(s), [choose, ask, disk, done])
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .ask && p.continuesPlan("Continue"))
        s.livePage = livePage
        let next = await p.run("Continue", direct: true)
        #expect(next?.status == .ask)
        #expect(b.asked.count == 2)
        #expect(s.did == ["press Ubuntu"])
        s.livePage = nil
        _ = await p.run("Continue", direct: true)
        #expect(s.did == ["press Ubuntu"])
    }

    @Test func splitProjectValueInvalidatesContinue() throws {
        let s = Fake([Row(id: 1, kind: .field, label: "Disk", web: true),
                      Row(id: 2, kind: .text, label: "Project", web: true),
                      Row(id: 3, kind: .text, label: "Alpha", web: true),
                      Row(id: 4, kind: .text, label: "12:00", web: true)])
        s.isBrowser = true
        s.url = "https://example.org/instances/new"
        let step = Step(["do": "set", "id": 1, "value": "64"])
        let edit = try #require(PlanProgress.Edit(step, on: s))
        s.rows[0].value = "64"
        var progress = PlanProgress()
        progress.observe([edit], on: s, turn: 1, resumable: true)
        let pause = try #require(progress.pause("Configure", [step], on: s, prior: nil))
        s.rows[3].label = "12:01"
        #expect(pause.stillApplies(s))
        s.rows[2].label = "Beta"
        #expect(!pause.stillApplies(s))
    }

    @Test(arguments: ["128", "another disk"])
    func aResumedEditCanOnlyAccountForItsOwnCell(_ value: String) throws {
        let s = Fake([Row(id: 1, kind: .field, label: "Disk"),
                      Row(id: 2, kind: .row, label: "Disk 64")])
        let step = Step(["do": "set", "id": 1, "value": "64"])
        let edit = try #require(PlanProgress.Edit(step, on: s))
        s.rows[0].value = "64"
        s.rows[1].nameParts = [.init(field: 1, text: "64".hashValue)]
        var progress = PlanProgress()
        progress.observe([edit], on: s, turn: 1, resumable: true)
        let pause = try #require(progress.pause("Configure", [step], on: s, prior: nil))
        var live = PlanProgress.LiveForm(pause)
        let next = try #require(PlanProgress.Edit(Step(["do": "set", "id": 1, "value": "128"]), on: s))
        s.rows[0].value = "128"
        s.rows[1].label = "Disk " + value
        s.rows[1].nameParts = [.init(field: 1, text: value.hashValue)]
        let accepted = live.accept(next, on: s)
        #expect(accepted == (value == "128"))
    }

    @Test func aResumedEditCannotRetargetTheNextButton() async {
        let s = wizard { page in
            page.rows[3].id = 14
            page.onRead = { next in
                if next.row(14)?.value == "32" {
                    next.rows[6].url = "https://example.org/other"
                }
            }
        }
        s.rows.append(Row(id: 7, kind: .button, label: "Preview", web: true))
        s.rows[6].url = "https://example.org/preview"
        let ask = #"{"do":"ask","say":"Ubuntu selected. Shall I continue?"}"#
        let resume = #"{"do":"set","id":14,"value":"32"}"# + "\n" + #"{"do":"click","id":7,"on":"Preview"}"# + "\n" + #"{"do":"look"}"#
        let (p, _) = pilot(Desk(s), [choose, ask, resume, done])
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .ask)
        let next = await p.run("Continue", direct: true)
        #expect(next?.status == .ask || next?.status == .unproven)
        #expect(s.did == ["press Ubuntu", "set Disk size=32"])
        #expect(s.row(7)?.url == "https://example.org/other")
    }

    @Test(arguments: ["same", "retarget", "missing page"])
    func aScrollRechecksOverlappingActions(_ change: String) async {
        let s = wizard { $0.rows[3].id = 14 }
        s.rows.append(Row(id: 7, kind: .button, label: "Preview", url: "https://example.org/preview", web: true))
        let ask = #"{"do":"ask","say":"Ubuntu selected. Shall I continue?"}"#
        let scroll = #"{"do":"scroll","way":"down"}"# + "\n" + #"{"do":"look"}"#
        let preview = #"{"do":"click","id":7,"on":"Preview"}"# + "\n" + #"{"do":"look"}"#
        let (p, b) = pilot(Desk(s), [choose, ask, scroll, preview, ask])
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .ask)
        s.onScroll = { page in
            if change == "retarget" { page.rows[6].url = "https://example.org/other" }
            if change == "missing page" { page.livePage = "" }
            page.rows.append(Row(id: 8, kind: .button, label: "Help", web: true))
        }
        _ = await p.run("Continue", direct: true)
        #expect(s.did.contains("scroll down"))
        if change == "same" { #expect(s.pressed == [2, 7]) }
        else { #expect(s.pressed == [2] && b.asked.count == 3) }
    }

    @Test func anEditOnTheNextPageCannotBuyMoreTurnsByBeingReadAgain() throws {
        let s = wizard { _ in }
        s.rows.removeAll { $0.kind == .radio }
        s.rows.append(Row(id: 19, kind: .text, label: "Location: East", web: true))
        let set = Step(["do": "set", "id": 4, "value": "32"])
        let edit = try #require(PlanProgress.Edit(set, on: s))
        try s.set(try #require(s.row(4)), "32", add: false)
        var progress = PlanProgress()
        for turn in 1...600 { progress.observe([edit], on: s, turn: turn, resumable: true) }
        #expect(progress.verified == 1 && progress.last == 1)
        let pause = try #require(progress.pause(goal, [set], on: s, prior: nil))
        #expect(pause.stillApplies(s))
        s.rows[s.rows.count - 1].label = "Location: West"
        #expect(!pause.stillApplies(s))
    }

    @Test func aQuestionAfterTheDiskWriteKeepsBothVerifiedEdits() async {
        let s = wizard { $0.rows[3].id = 14 }
        let ask = #"{"do":"ask","say":"Ubuntu selected and disk set to 32. Shall I continue?"}"#
        let (p, b) = pilot(Desk(s), [choose, disk, ask, choose])
        let first = await p.run(goal, direct: true)
        let edits = ["press Ubuntu", "set Disk size=32"]
        #expect(first?.status == .ask && b.asked.count == 3 && p.continuesPlan("Continue"))
        #expect(s.did == edits && s.row(14)?.value == "32")

        let next = await p.run("Continue", direct: true)
        let prompt = b.asked.dropFirst(3).first ?? ""
        #expect(prompt.contains("Goal: \(goal.json)") && prompt.contains("2 edits were verified"))
        #expect(next?.status == .ask || next?.status == .unproven)
        #expect(s.did == edits && s.pressed == [2] && s.row(2)?.selected == true && s.row(14)?.value == "32")
    }

    @Test func anotherContinueCannotTreatARejectedReplayAsAnInitialChoice() async {
        let s = wizard { $0.rows[3].id = 14 }
        let ask = #"{"do":"ask","say":"Ubuntu selected. Shall I continue?"}"#
        let (p, b) = pilot(Desk(s), [choose, ask, choose, choose])
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .ask && b.asked.count == 2 && p.continuesPlan("Continue"))
        let next = await p.run("Continue", direct: true)
        #expect(next?.status == .ask && b.asked.count == 3)
        #expect(b.asked.last?.contains("Goal: \(goal.json)") == true && s.pressed == [2])

        // Without the guard a fresh plan can press an already selected group default.
        let again = await p.run("Continue", direct: true)
        #expect(again?.status == .ask || again?.status == .unproven)
        #expect(b.asked.dropFirst(3).allSatisfy { $0.contains("Goal: \(goal.json)") })
        #expect(s.did == ["press Ubuntu"] && s.pressed == [2] && s.row(2)?.selected == true)
        #expect(s.row(14)?.value == "")
    }

    @Test(arguments: ["changed project", "stop"])
    func interruptedDiskEditCannotRestartTheWizardOnAnotherContinue(_ mode: String) async {
        let s = wizard { $0.rows[3].id = 14 }
        let ask = #"{"do":"ask","say":"Ubuntu selected. Shall I continue?"}"#
        // Leave a stale radio press queued if a second Continue starts over.
        let (p, b) = pilot(Desk(s), [choose, ask, disk, choose])
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .ask && p.continuesPlan("Continue") && b.asked.count == 2)
        #expect(s.did == ["press Ubuntu"] && s.row(14)?.value == "" && s.row(5)?.value == "test")

        var highlighted = false
        p.emit = { [weak p] event in
            guard case .touch(_, false) = event, !highlighted else { return }
            highlighted = true
            if mode == "stop" { p?.halt() }
            else { s.rows[4].value = "another project" }
        }
        let resumed = await p.run("Continue", direct: true)
        p.emit = { _ in }
        #expect(highlighted && b.asked.count == 3)
        if mode == "stop" {
            #expect(resumed?.status == .stopped)
        } else {
            #expect(resumed?.status == .ask || resumed?.status == .unproven)
        }
        #expect(s.did == ["press Ubuntu"] && s.row(14)?.value == "")

        let again = await p.run("Continue", direct: true)
        #expect(again?.status == .ask && b.asked.count == 3)
        #expect(s.pressed == [2] && s.row(2)?.selected == true && s.row(14)?.value == "")
        #expect(s.row(5)?.value == (mode == "stop" ? "test" : "another project"))
    }

    @Test(arguments: ["user value", "same id", "different project", "ambiguous disk", "reselect", "submit",
                      "new destination", "button enabled"])
    func aRedrawCannotAuthorizeAnOverwriteOrSubmission(_ mode: String) async {
        let edited = ["same id", "user value", "reselect", "submit"].contains(mode)
        let s = wizard { page in
            if mode != "same id" { page.rows[3].id = 14 }
            if edited { page.rows[3].value = "64" }
            if mode == "different project" { page.rows[4].value = "another project" }
            if mode == "new destination" { page.rows[5].url = "https://example.org/change-project" }
            if mode == "button enabled" { page.rows[5].enabled = true }
            if mode == "ambiguous disk" {
                page.rows.append(Row(id: 15, kind: .field, label: "Disk size", web: true))
            }
        }
        if mode == "button enabled" { s.rows[5].enabled = false }
        let next: String
        switch mode {
        case "same id": next = #"{"do":"set","id":4,"value":"32"}"#
        case "reselect": next = choose
        case "submit": next = #"{"do":"click","id":6,"on":"Create"}"#
        default: next = disk
        }
        let (p, _) = pilot(Desk(s), [choose, next, done])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .ask || result?.status == .unproven)
        #expect(s.did == ["press Ubuntu"] && s.row(2)?.selected == true)
        #expect(s.row(mode == "same id" ? 4 : 14)?.value == (edited ? "64" : ""))
        #expect(s.row(5)?.value == (mode == "different project" ? "another project" : "test"))
    }

    @Test func stopDuringTheRedrawCancelsTheNextEdit() async {
        weak var running: Pilot?
        let s = wizard { page in
            page.rows[3].id = 14
            running?.halt()
        }
        let (p, b) = pilot(Desk(s), [choose, disk, done])
        running = p
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .stopped && b.asked.count == 1)
        #expect(s.did == ["press Ubuntu"] && s.row(14)?.value == "")
    }

    @Test(arguments: ["same blank field", "edited", "different field", "selection lost"])
    func aSecondRedrawDiscardsTheStaleDiskInstruction(_ mode: String) async {
        let s = wizard { page in
            page.rows[3].id = 14
            page.onRead = { next in
                next.onRead = { _ in }
                if mode == "different field" {
                    next.rows[4].id = 15
                } else {
                    next.rows[3].id = 15
                    if mode == "edited" { next.rows[3].value = "64" }
                    if mode == "selection lost" { next.rows[1].selected = false }
                }
            }
        }
        if mode == "different field" { s.rows[4].value = "" }
        let fresh = disk.replacingOccurrences(of: "14", with: "15")
        let receipt = done.replacingOccurrences(of: "14", with: "15")
        let (p, _) = pilot(Desk(s), [choose, disk, fresh, receipt])
        let result = await p.run(goal, direct: true)
        if mode == "same blank field" {
            #expect(result?.status == .done && s.row(15)?.value == "32")
            #expect(s.did == ["press Ubuntu", "set Disk size=32"])
        } else {
            #expect(result?.status != .done && s.did == ["press Ubuntu"])
        }
    }

    @Test func aLateRebuildThatClearsTheImageCannotWriteTheDisk() async {
        let s = wizard { page in
            page.rows[3].id = 14
            // The dependent field renders first; a later refresh clears the image choice.
            page.onRead = { next in
                next.onRead = { _ in }
                next.rows[1].selected = false
                next.rows[2].selected = true
            }
        }
        let (p, _) = pilot(Desk(s), [choose, disk, done])
        let result = await p.run(goal, direct: true)
        #expect(result?.status != .done)
        #expect(s.did == ["press Ubuntu"] && s.row(14)?.value == "")
        #expect(s.row(2)?.selected == false && s.row(3)?.selected == true)
    }
}

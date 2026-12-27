import Foundation
import Testing
@testable import TerpCore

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

    @Test(arguments: ["continue", "replay", "edited disk", "different site", "stop"])
    func continueAfterAQuestionKeepsTheVerifiedImageChoice(_ mode: String) async {
        let s = wizard { $0.rows[3].id = 14 }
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
        case "different site": s.url = "https://example.net/instances/new"
        case "stop": p.halt()
        default: break
        }
        let talk = ["user: \(goal)", "assistant: \(question)"]
        let next = await p.run("Continue", talk: talk, direct: true)
        if ["edited disk", "different site", "stop"].contains(mode) {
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
}

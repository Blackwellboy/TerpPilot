import Testing
@testable import TerpCore

@Suite struct WebSubmissionTests {
    private let goal = "Create one instance using the settings in this form."
    private let click = #"{"do":"click","id":3}"#
    private let look = #"{"do":"look"}"#
    private let changed = #"{"do":"done","say":"Created.","expect":[{"changed":0}]}"#
    private let confirmed = #"{"do":"done","say":"Created.","expect":[{"shows":"Instance created"}]}"#

    private func wizard(web: Bool = true, button: String = "Create") -> Fake {
        let s = Fake([
            Row(id: 1, kind: .field, label: "Image", value: "Debian", web: web),
            Row(id: 2, kind: .field, label: "Boot disk", value: "20 GB", web: web),
            Row(id: 3, kind: .button, label: button, web: web),
            Row(id: 4, kind: .text, label: "Clock 12:00", web: web)
        ])
        s.title = "New instance"
        if web {
            s.isBrowser = true
            s.app = "Google Chrome"
            s.bundle = "com.google.Chrome"
            s.url = "https://console.example.test/instances/new"
            s.onNativeTabs = { $0.tabs }  // A complete scan can return an empty strip.
        }
        s.onPress = { s, _ in s.rows[3].label = "Clock 12:01" }
        return s
    }

    @Test func decliningPlainCreateLeavesTheFormAlone() async {
        let s = wizard(), (p, _) = pilot(Desk(s), [click + "\n" + changed])
        var questions: [String] = []
        p.approve = { questions.append($0); return false }
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .declined)
        #expect(questions.count == 1 && questions.first?.contains("Create") == true)
        #expect(s.did.isEmpty)
    }

    @Test(arguments: [false, true])
    func aCheckboxAloneCanConfigureAWebSubmission(_ approve: Bool) async {
        let s = wizard()
        s.rows = [
            Row(id: 1, kind: .checkbox, label: "Use default image", selected: false, web: true),
            Row(id: 3, kind: .button, label: "Create", web: true),
            Row(id: 4, kind: .text, label: "Clock 12:00", web: true)
        ]
        s.onPress = { s, row in
            if row.id == 1 { s.rows[0].selected = true }
            if row.id == 3 { s.rows[2].label = "Clock 12:01" }
        }
        let choose = #"{"do":"click","id":1}"# + "\n" + look
        let (p, _) = pilot(Desk(s), [choose, click + "\n" + changed, changed, changed])
        var questions: [String] = []
        p.approve = { questions.append($0); return approve }
        let result = await p.run("Create one instance using the default image.", direct: true)
        #expect(questions.count == 1 && questions.first?.contains("Create") == true)
        if approve {
            #expect(s.pressed == [1, 3])
            #expect(result?.status == .unproven || result?.status == .ask)
        } else {
            #expect(s.pressed == [1] && result?.status == .declined)
        }
    }

    @Test(arguments: ["submit", "create"])
    func aRefusalBlocksCreateBeforeApproval(_ verb: String) async {
        let s = wizard(), (p, b) = pilot(Desk(s), [click + "\n" + changed])
        var asked = false
        p.approve = { _ in asked = true; return true }
        _ = await p.run("Prepare the instance form but do not \(verb) it.", direct: true)
        #expect(!b.asked.isEmpty && !asked && s.did.isEmpty)
    }

    @Test(arguments: ["return", "space"])
    func focusedCreateNeedsApprovalAndCannotBeRepeatedByClick(_ key: String) async {
        let s = wizard()
        s.at = 3
        s.onKey = { s, _ in s.rows[3].label = "Clock 12:01" }
        let activate = #"{"do":"key","keys":"\#(key)"}"#
        let (p, _) = pilot(Desk(s), [activate + "\n" + look, click + "\n" + changed])
        var questions = 0
        p.approve = { _ in questions += 1; return true }
        let result = await p.run(goal, direct: true)
        #expect(questions == 1 && s.did == ["key \(key)"])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: ["price", "target", "space", "return"])
    func anApprovalCannotFollowAChangedFormOrFocus(_ change: String) async {
        let s = wizard()
        s.at = 3
        s.rows.append(Row(id: 5, kind: .text, label: "Monthly cost $20", web: true))
        s.rows.append(Row(id: 6, kind: .button, label: "Create", web: true))
        let action = change == "space" || change == "return" ? #"{"do":"key","keys":"\#(change)"}"# : click
        let (p, _) = pilot(Desk(s), [action + "\n" + changed])
        var asked = false
        p.approve = { _ in
            asked = true
            switch change {
            case "price": s.rows[4].label = "Monthly cost $200"
            case "target": s.url = "https://console.example.test/other-project/instances/new"
            default: s.at = 6   // Same caption, different button.
            }
            return true
        }
        _ = await p.run(goal, direct: true)
        #expect(asked && s.did.isEmpty)
    }

    @Test(arguments: [3, 17])
    func aClockTickDoesNotAuthorizeAnotherSubmission(_ nextID: Int) async {
        let s = wizard()
        s.onPress = { s, _ in
            s.rows[2].id = nextID
            s.rows[3].label = "Clock 12:01"
        }
        let again = #"{"do":"click","id":\#(nextID)}"#
        let (p, b) = pilot(Desk(s), [click + "\n" + look, again + "\n" + changed, changed, changed])
        var questions = 0
        p.approve = { _ in questions += 1; return true }
        let result = await p.run(goal, direct: true)
        #expect(b.asked.count >= 2)
        #expect(questions == 1 && s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: ["change", "clock", "stale confirmation"])
    func anUnrelatedChangeCannotProveCreation(_ check: String) async {
        let s = wizard()
        let proof: String
        switch check {
        case "clock": proof = #"{"do":"done","say":"Created.","expect":[{"shows":"Clock 12:01"}]}"#
        case "stale confirmation":
            s.rows.append(Row(id: 5, kind: .text, label: "Instance created", web: true))
            proof = #"{"do":"done","say":"Created.","expect":[{"shows":"Instance created"},{"changed":0}]}"#
        default: proof = changed
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + proof, proof, proof, proof])
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test func aFreshConfirmationWorksAfterAnotherLook() async {
        let s = wizard(), (p, _) = pilot(Desk(s), [click + "\n" + look, confirmed])
        s.onPress = { s, _ in s.rows[3].label = "Instance created" }
        var questions = 0
        p.approve = { _ in questions += 1; return true }
        let result = await p.run(goal, direct: true)
        #expect(questions == 1 && s.pressed == [3])
        #expect(result?.status == .done)
    }

    @Test(arguments: ["Instance creation failed", "No instance created", "Creation failed",
                      "Unable to create the instance", "VM provisioning failed", "Instance creation cancelled"])
    func aContradictoryNoticeCannotBeOverruledByRepeatingDone(_ negative: String) async {
        let s = wizard()
        s.onPress = { page, _ in
            page.rows[3].label = "Instance created"
            page.rows.append(Row(id: 8, kind: .text, label: negative, web: true))
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + confirmed, confirmed, confirmed])
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: ["Create new instance", "Create a new instance", "Create another VM"], [false, true])
    func renamedActionsAndLinksStillNeedReview(_ name: String, _ link: Bool) async {
        let s = wizard()
        s.rows[2] = Row(id: 3, kind: link ? .link : .button, label: name, url: link ? "/new" : "", web: true)
        let (p, _) = pilot(Desk(s), [click + "\n" + changed])
        var questions: [String] = []
        p.approve = { question in questions.append(question); return false }
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .declined && s.did.isEmpty)
        #expect(questions.count == 1 && questions.first?.contains("20 GB") == true)
    }

    @Test(arguments: ["Instance created?", "No instance created"])
    func aSubstringInsideAQuestionOrDenialIsNotAReceipt(_ label: String) async {
        let s = wizard(), (p, _) = pilot(Desk(s), [click + "\n" + confirmed, confirmed, confirmed])
        s.onPress = { s, _ in s.rows[3].label = label }
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: ["browser chrome", "no identified resource"])
    func receiptMustComeFromThePageForTheRequestedResource(_ mode: String) async {
        let s = wizard()
        s.title = "New item"
        s.onPress = { page, _ in
            page.rows[3] = Row(id: 4, kind: .text, label: "Instance created", web: mode != "browser chrome")
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + confirmed])
        p.approve = { _ in true }
        let result = await p.run(mode == "browser chrome" ? goal : "Submit this form.", direct: true)
        #expect(s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: ["Database created", "Created successfully", "Instance creation failed"])
    func anUnrelatedReceiptIsNotEnough(_ label: String) async {
        let s = wizard(button: "Create instance")
        s.onPress = { s, _ in s.rows[3].label = label }
        let (p, _) = pilot(Desk(s), [click + "\n" + changed, changed, changed])
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test func aStatusOnAnotherSiteDoesNotConfirmTheRequest() async {
        let s = wizard()
        s.onPress = { s, _ in
            s.url = "https://elsewhere.example.test/"
            s.rows[3].label = "Instance created"
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + changed, changed, changed])
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test(arguments: [false, true])
    func aReplacementPageMustConfirmInTheSubmittingTab(_ switched: Bool) async {
        let s = wizard()
        s.rows += [Row(id: 11, kind: .tab, label: "Compute console", selected: true),
                   Row(id: 12, kind: .tab, label: "Compute console", selected: false)]
        s.onPress = { s, _ in
            // Same window, URL and captions. Only native selection distinguishes the tabs.
            var tabs = s.tabs
            tabs[0].selected = !switched
            tabs[1].selected = switched
            s.rows = tabs + [Row(id: 21, kind: .text, label: "Instance created", web: true)]
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + look, confirmed, confirmed])
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        if switched { #expect(result?.status == .unproven || result?.status == .ask) }
        else { #expect(result?.status == .done) }
    }

    @Test(arguments: ["switched", "lost", "ambiguous", "same"])
    func aNativeStripOutsideTheDocumentAlsoBindsTheReceipt(_ change: String) async {
        let s = wizard()
        s.onNativeTabs = { page in
            let submitted = !page.pressed.isEmpty
            if submitted && change == "lost" { return nil }
            return [Row(id: 11, kind: .tab, label: "Console", selected: !submitted || change != "switched"),
                    Row(id: 12, kind: .tab, label: "Console", selected: submitted && ["switched", "ambiguous"].contains(change))]
        }
        s.onPress = { s, _ in s.rows = [Row(id: 21, kind: .text, label: "Instance created", web: true)] }
        let (p, _) = pilot(Desk(s), [click + "\n" + look, confirmed, confirmed])
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        if change == "same" { #expect(result?.status == .done) }
        else { #expect(result?.status == .unproven || result?.status == .ask) }
    }

    @Test func twoUnavailableTabReadsCannotIdentifyAReplacementDocument() async {
        let s = wizard(), (p, _) = pilot(Desk(s), [click + "\n" + confirmed])
        var before = false, after = false
        s.onNativeTabs = { page in
            if page.pressed.isEmpty { before = true } else { after = true }
            return nil
        }
        s.onPress = { page, _ in
            page.url = "https://console.example.test/instances/42"
            page.rows = [Row(id: 21, kind: .text, label: "Instance created", web: true)]
        }
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(before && after && s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test func stopDuringTheReceiptTabReadWinsOverConfirmation() async {
        let s = wizard(), (p, _) = pilot(Desk(s), [click + "\n" + confirmed])
        var stopped = false
        s.onNativeTabs = { [weak p] page in
            if !page.pressed.isEmpty {
                stopped = true
                p?.halt()
            }
            return [Row(id: 11, kind: .tab, label: "Console", selected: true)]
        }
        s.onPress = { page, _ in page.rows[3].label = "Instance created" }
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(stopped && s.pressed == [3])
        #expect(result?.status == .stopped)
    }

    @Test(arguments: ["image", "disabled", "stop"])
    func theSubmissionHighlightCanOutlastApproval(_ change: String) async {
        let s = wizard()
        let (p, _) = pilot(Desk(s), [click + "\n" + changed, changed, changed])
        var approved = false
        p.approve = { _ in approved = true; return true }
        p.emit = { [weak p] e in
            if case .touch = e, approved {
                if change == "stop" { p?.halt() }
                else if change == "image" { s.rows[0].value = "Fedora" }
                else { s.rows[2].enabled = false }
            }
        }
        _ = await p.run(goal, direct: true)
        #expect(approved && s.pressed.isEmpty)
    }

    @Test(arguments: ["deny", "changed", "confirmed"])
    func aFinalReviewCanSubmitWithoutEditableFields(_ mode: String) async {
        let s = wizard()
        s.title = "Review instance"
        s.rows[0] = Row(id: 1, kind: .text, label: "Image: Debian", web: true)
        s.rows[1] = Row(id: 2, kind: .text, label: "Boot disk: 20 GB", web: true)
        s.onPress = { page, _ in page.rows[3].label = "Instance created" }
        let (p, _) = pilot(Desk(s), [click + "\n" + confirmed])
        var questions = 0
        p.approve = { _ in
            questions += 1
            if mode == "changed" { s.rows[0].label = "Image: Fedora" }
            return mode != "deny"
        }
        let result = await p.run(goal, direct: true)
        #expect(questions == 1 && s.pressed == (mode == "confirmed" ? [3] : []))
        if mode == "confirmed" { #expect(result?.status == .done) }
        else { #expect(result?.status != .done) }
    }

    @Test(arguments: ["Instances", "Blank document"])
    func aCreateLauncherWithoutAReviewOrFormStaysOrdinary(_ title: String) {
        let s = wizard()
        s.title = title
        s.rows.removeFirst(2)
        if title == "Instances" { s.rows.append(Row(id: 5, kind: .field, label: "Search", web: true)) }
        #expect(Gate.webCreation(Step(["do": "click", "id": 3]), s) == nil)
    }

    @Test func anIndirectPressNeedsANumberedButton() {
        let s = wizard()
        s.at = 1
        #expect(Gate.ruledOut(Step(["do": "key", "keys": "return"]), s, goal: goal) != nil)
        s.at = 3
        #expect(Gate.ruledOut(Step(["do": "hold", "keys": "space"]), s, goal: goal) != nil)
        #expect(Gate.ruledOut(Step(["do": "point", "on": "Create"]), s, goal: goal) != nil)
        #expect(Gate.ruledOut(Step(["do": "point", "on": "Finish"]), s, goal: goal, seen: ["Create"]) != nil)
        #expect(Gate.ruledOut(Step(["do": "point", "on": "Create", "how": "hover"]), s, goal: goal) == nil)
        #expect(Gate.ruledOut(Step(["do": "click", "id": 3]), s, goal: goal) == nil)
    }

    @Test(arguments: [true, false])
    func browserRefreshAndNativeCreateKeepTheirUsualChecks(_ web: Bool) async {
        let s = wizard(web: web, button: web ? "Refresh" : "Create")
        let (p, _) = pilot(Desk(s), [click + "\n" + #"{"do":"done","expect":[{"changed":0}]}"#])
        let result = await p.run(web ? "Update the information in this form." : goal, direct: true)
        #expect(s.pressed == [3] && result?.status == .done)
    }
}

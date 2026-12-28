import Foundation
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

    // Each launch gets new browser identifiers and reopens the same private store.
    private func launch(_ store: Store, window: Int, receipt: Bool = false) -> (Fake, Pilot) {
        let s = wizard()
        s.key = window
        s.rows.append(Row(id: window + 10, kind: .tab, label: "Console", selected: true))
        if receipt { s.onPress = { page, _ in page.rows[3].label = "Instance created" } }
        let (p, _) = pilot(Desk(s), [click + "\n" + (receipt ? confirmed : changed)])
        p.creationJournal = CreationJournal(store: Store(folder: store.folder))
        p.approve = { _ in true }
        return (s, p)
    }

    @Test(arguments: [false, true])
    func anUncertainPressSurvivesRestartEvenAfterStop(_ stop: Bool) async {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (s, p) = launch(store, window: 1)
        if stop { s.onPress = { [weak p] _, _ in p?.halt() } }
        let first = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        if stop { #expect(first?.status == .stopped) }
        else { #expect(first?.status == .unproven || first?.status == .ask) }

        let (other, restarted) = launch(store, window: 2, receipt: true)
        var asked = false
        restarted.approve = { _ in asked = true; return true }
        let retry = await restarted.run(goal, direct: true)
        #expect(retry != nil && retry?.status != .done)
        #expect(!asked && other.did.isEmpty)
    }

    @Test(arguments: [false, true])
    func aReadOnlySummaryCannotBypassAPendingCreateAfterRestart(_ volume: Bool) async {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (form, first) = launch(store, window: 1)
        _ = await first.run(goal, direct: true)
        #expect(form.pressed == [3])

        let (summary, retry) = launch(store, window: 2, receipt: true)
        summary.url = "https://console.example.test/instances/review"
        summary.title = volume ? "Create instance" : "Review instance"
        summary.rows[0] = Row(id: 1, kind: .text, label: "Image: Debian", web: true)
        summary.rows[1] = Row(id: 2, kind: .text, label: volume ? "Boot volume: 20 GB" : "Boot disk: 20 GB", web: true)
        #expect(WebCreation.isReview(summary))
        var approved = false
        retry.approve = { _ in approved = true; return true }
        let result = await retry.run(goal, direct: true)
        #expect(!approved && summary.did.isEmpty)
        #expect(result?.status == .unproven || result?.status == .ask)
    }

    @Test func aSharedConsoleCannotClearAnUnknownWarningAsADatabase() async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (form, first) = launch(store, window: 1)
        form.title = "Cloud Console"
        _ = await first.run(goal, direct: true)
        #expect(form.pressed == [3])
        let journal = CreationJournal(store: store), site = "https://console.example.test:443"
        let warning = try #require(try journal.pending(on: site))
        let (page, retry) = launch(store, window: 2)
        page.title = "Create database"
        page.rows[2].label = "Create database"
        var asked = false
        retry.reviewCreation = { _ in asked = true; return true }
        retry.approve = { _ in asked = true; return true }
        _ = await retry.run("Create a database.", direct: true)
        #expect(!asked && page.did.isEmpty)
        #expect(try journal.pending(on: site) == warning)
    }

    @Test(arguments: [false, true])
    func aBareLauncherCannotClearOrBypassAnEarlierCreate(_ unresolved: Bool) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        if unresolved {
            let (form, first) = launch(store, window: 1)
            form.rows[2].label = "Create instance"
            _ = await first.run(goal, direct: true)
            #expect(form.pressed == [3])
        }
        let journal = CreationJournal(store: Store(folder: store.folder))
        let site = "https://console.example.test:443"
        let before = try journal.pending(on: site, resource: .compute)
        #expect((before != nil) == unresolved)

        let page = wizard()
        page.key = 2
        page.url = "https://console.example.test/"
        page.title = "Home"
        page.rows = [Row(id: 3, kind: .button, label: "Create", web: true)]
        page.onPress = { s, _ in s.rows.append(Row(id: 4, kind: .text, label: "Choose a template", web: true)) }
        let opened = #"{"do":"done","expect":[{"shows":"Choose a template"}]}"#
        let (p, _) = pilot(Desk(page), [click + "\n" + opened])
        p.creationJournal = journal
        var asked = false
        p.reviewCreation = { _ in asked = true; return true }
        p.approve = { _ in asked = true; return true }
        let result = await p.run("Show me the available templates.", direct: true)
        #expect(!asked)
        if unresolved {
            #expect(page.did.isEmpty)
            #expect(result?.status == .unproven || result?.status == .ask)
        } else { #expect(page.pressed == [3] && result?.status == .done) }
        let after = try journal.pending(on: site, resource: .compute)
        #expect(after == before)
    }

    @Test(arguments: ["database list", "changed URL", "changed image", "same instance"])
    func onlyAnIntactMatchingReviewCanClearAnInstanceWarning(_ mode: String) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (form, first) = launch(store, window: 1)
        form.rows[2].label = "Create instance"
        _ = await first.run(goal, direct: true)
        #expect(form.pressed == [3])
        let journal = CreationJournal(store: store), site = "https://console.example.test:443"
        let pending = try #require(try journal.pending(on: site, resource: .compute))

        let (page, review) = launch(store, window: 2)
        if mode == "database list" {
            page.title = "Database list"
            page.url = "https://console.example.test/databases"
            page.rows[0] = Row(id: 1, kind: .popup, label: "Filter by region", value: "All", web: true)
            page.rows[1] = Row(id: 2, kind: .text, label: "Database list", web: true)
        }
        var reviews = 0, approvals = 0
        review.reviewCreation = { _ in
            reviews += 1
            if mode == "changed URL" { page.url = "https://console.example.test/other-project/instances/new" }
            if mode == "changed image" { page.rows[0].value = "Fedora" }
            return true
        }
        review.approve = { _ in approvals += 1; return true }
        _ = await review.run(mode == "database list" ? "Create a database here." : goal, direct: true)
        #expect(approvals == 0 && page.did.isEmpty)
        if mode != "database list" { #expect(reviews == 1) }
        let remaining = try journal.pending(on: site, resource: .compute)
        if mode == "same instance" { #expect(remaining == nil) }
        else { #expect(remaining == pending) }
    }

    @Test(arguments: ["query", "selection", "text value", "same account"])
    func aRestartedReviewMustStillBelongToTheSubmittingAccount(_ mode: String) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (form, first) = launch(store, window: 1)
        form.rows[2].label = "Create instance"
        if mode == "query" { form.url += "?account=alpha" }
        else if mode == "text value" { form.rows.append(Row(id: 5, kind: .text, label: "", value: "Account: Alpha", web: true)) }
        else { form.rows.append(Row(id: 5, kind: .popup, label: "Account", value: "Alpha", web: true)) }
        let outcome = await first.run(goal, direct: true)
        #expect(form.pressed == [3])
        #expect(outcome?.status == .unproven || outcome?.status == .ask)

        let journal = CreationJournal(store: Store(folder: store.folder))
        let site = "https://console.example.test:443"
        let pending = try #require(try journal.pending(on: site, resource: .compute))
        let page = wizard(button: "Create instance")
        page.key = 2
        page.rows.append(Row(id: 12, kind: .tab, label: "Console", selected: true))
        if mode == "query" { page.url += "?account=beta" }
        else if mode == "text value" { page.rows.append(Row(id: 5, kind: .text, label: "", value: "Account: Beta", web: true)) }
        else {
            page.rows.append(Row(id: 5, kind: .popup, label: "Account",
                                 value: mode == "selection" ? "Beta" : "Alpha", web: true))
        }
        // A rebuilt form has new accessibility IDs even for the same account.
        for i in page.rows.indices { page.rows[i].id += 100 }
        let (review, _) = pilot(Desk(page), [#"{"do":"click","id":103}"# + "\n" + changed])
        review.creationJournal = journal
        var reviews = 0, approvals = 0
        review.reviewCreation = { _ in reviews += 1; return true }
        review.approve = { _ in approvals += 1; return true }
        _ = await review.run(goal, direct: true)
        #expect(approvals == 0 && page.did.isEmpty)
        let remaining = try journal.pending(on: site, resource: .compute)
        if mode == "same account" {
            #expect(reviews == 1 && remaining == nil)
        } else {
            #expect(reviews == 0 && remaining == pending)
        }
    }

    @Test(arguments: ["same", "account", "query", "missing", "text value"])
    func aSameTabReceiptMustKeepTheSubmittingScope(_ mode: String) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = wizard(button: "Create instance")
        s.url += "?projectId=alpha"
        s.rows.append(Row(id: 5, kind: .tab, label: "Console", selected: true))
        s.rows.append(mode == "text value"
            ? Row(id: 6, kind: .text, label: "", value: "Account: Alpha", web: true)
            : Row(id: 6, kind: .popup, label: "Account", value: "Alpha", web: true))
        s.onPress = { page, _ in
            page.url = "https://console.example.test/instances/receipt?projectId=" + (mode == "query" ? "beta" : "alpha")
            var account = page.rows[5]
            account.id = 27
            if mode == "account" { account.value = "Beta" }
            if mode == "text value" { account.value = "Account: Beta" }
            page.rows = page.tabs + [Row(id: 26, kind: .text, label: "Instance created", web: true)]
            if mode != "missing" { page.rows.append(account) }
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + confirmed, confirmed, confirmed])
        p.creationJournal = CreationJournal(store: store)
        var approvals = 0
        p.approve = { _ in approvals += 1; return true }
        let result = await p.run(goal, direct: true)
        #expect(approvals == 1 && s.pressed == [3])
        let journal = CreationJournal(store: Store(folder: store.folder))
        let site = "https://console.example.test:443"
        let pending = try journal.pending(on: site, resource: .compute)
        if mode == "same" {
            #expect(result?.status == .done && pending == nil)
            return
        }
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(pending != nil)
        let (other, retry) = launch(store, window: 2, receipt: true)
        retry.approve = { _ in approvals += 1; return true }
        let retried = await retry.run(goal, direct: true)
        #expect(retried?.status != .done && approvals == 1 && other.did.isEmpty)
        #expect(try journal.pending(on: site, resource: .compute) == pending)
    }

    @Test(arguments: ["same", "different", "removed", "case", "fragment", "nested", "same fragment"])
    func aReceiptCannotMoveToAnotherProjectWithinTheSameTab(_ change: String) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = wizard(button: "Create instance")
        let site = "https://console.example.test"
        let root = site + (change.contains("fragment") ? "/console#" : "")
        let tenant = change == "nested" ? "/tenants/first" : ""
        s.url = root + tenant + "/projects/alpha/instances/new"
        s.rows.append(Row(id: 5, kind: .tab, label: "Console", selected: true))
        s.onPress = { page, _ in
            let project = change == "case" ? "Alpha" : ["different", "fragment"].contains(change) ? "beta" : "alpha"
            let scope = change == "removed" ? "" : "/projects/" + project
            page.url = root + (change == "nested" ? "/tenants/other" : "") + scope + "/instances/42"
            page.rows = page.tabs + [Row(id: 26, kind: .text, label: "Instance created", web: true)]
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + confirmed, confirmed, confirmed])
        p.creationJournal = CreationJournal(store: store)
        var approvals = 0
        p.approve = { _ in approvals += 1; return true }
        let result = await p.run(goal, direct: true)
        #expect(approvals == 1 && s.pressed == [3])
        let journal = CreationJournal(store: Store(folder: store.folder))
        let pending = try journal.pending(on: site + ":443", resource: .compute)
        if change.hasPrefix("same") {
            #expect(result?.status == .done && pending == nil)
            return
        }
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(pending != nil)
        let (other, retry) = launch(store, window: 2, receipt: true)
        retry.approve = { _ in approvals += 1; return true }
        let retried = await retry.run(goal, direct: true)
        #expect(retried?.status != .done && approvals == 1 && other.did.isEmpty)
        #expect(try journal.pending(on: site + ":443", resource: .compute) == pending)
    }

    @Test func aChangedReviewTabCannotClearTheEarlierWarning() async {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (_, p) = launch(store, window: 1)
        _ = await p.run(goal, direct: true)
        let (page, review) = launch(store, window: 2)
        var asked = false
        review.reviewCreation = { _ in
            asked = true
            page.rows[4].id = 88
            return true
        }
        _ = await review.run(goal, direct: true)
        let (other, retry) = launch(store, window: 3, receipt: true)
        _ = await retry.run(goal, direct: true)
        #expect(asked && page.pressed.isEmpty && other.pressed.isEmpty)
    }

    @Test func reviewingAnEarlierSubmissionNeverApprovesANewOne() async {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (s, p) = launch(store, window: 1)
        _ = await p.run(goal, direct: true)
        #expect(s.pressed == [3])

        let (page, review) = launch(store, window: 2, receipt: true)
        var reviews = 0, approvals = 0
        review.reviewCreation = { question in
            #expect(question.site == "https://console.example.test:443" && question.resource == .compute)
            reviews += 1
            return true
        }
        review.approve = { _ in approvals += 1; return true }
        _ = await review.run(goal, direct: true)
        #expect(reviews == 1 && approvals == 0 && page.did.isEmpty)

        let (next, fresh) = launch(store, window: 3, receipt: true)
        fresh.approve = { _ in approvals += 1; return false }
        let declined = await fresh.run(goal, direct: true)
        #expect(approvals == 1 && declined?.status == .declined && next.did.isEmpty)
    }

    @Test(arguments: [false, true])
    func onlyUnresolvedSubmissionsOnTheSameOriginBlockCreate(_ otherOrigin: Bool) async {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (s, p) = launch(store, window: 1, receipt: !otherOrigin)
        let first = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        if otherOrigin { #expect(first?.status == .unproven || first?.status == .ask) }
        else { #expect(first?.status == .done) }

        let (page, fresh) = launch(store, window: 2, receipt: true)
        if otherOrigin { page.url = "https://other.example.test/instances/new" }
        var approvals = 0
        fresh.approve = { _ in approvals += 1; return true }
        let result = await fresh.run(goal, direct: true)
        #expect(result?.status == .done && approvals == 1 && page.pressed == [3])
        if otherOrigin {
            let (original, retry) = launch(store, window: 3, receipt: true)
            retry.approve = { _ in approvals += 1; return true }
            _ = await retry.run(goal, direct: true)
            #expect(original.did.isEmpty && approvals == 1)
        }
    }

    @Test(arguments: ["", "/instances/create"])
    func aRemountedLinkCannotRepeatCreateEvenAfterRestart(_ href: String) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = wizard(button: "Create instance")
        s.onPress = { page, _ in
            page.rows[2] = Row(id: 17, kind: .link, label: "Create instance", url: href, web: true)
            page.rows[3].label = "Clock 12:01"
        }
        let again = #"{"do":"click","id":17}"#
        let (p, brain) = pilot(Desk(s), [click + "\n" + look, again + "\n" + changed])
        let journal = CreationJournal(store: store), site = "https://console.example.test:443"
        p.creationJournal = journal
        var approvals = 0
        p.approve = { _ in approvals += 1; return true }
        let first = await p.run(goal, direct: true)
        #expect(brain.asked.count >= 2 && approvals == 1 && s.pressed == [3])
        #expect(first?.status == .unproven || first?.status == .ask)
        let pending = try #require(try journal.pending(on: site, resource: .compute))

        let (page, retry) = launch(store, window: 2, receipt: true)
        page.rows[2] = Row(id: 3, kind: .link, label: "Create instance", url: href, web: true)
        retry.approve = { _ in approvals += 1; return true }
        let result = await retry.run(goal, direct: true)
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(approvals == 1 && page.did.isEmpty)
        let remaining = try journal.pending(on: site, resource: .compute)
        #expect(remaining == pending)
    }

    @Test(arguments: ["Create new instance", "Create a new instance", "Create compute instance", "Create a new compute instance"])
    func aRenamedCreateCannotBypassAnEarlierWarning(_ label: String) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let (form, first) = launch(store, window: 1)
        form.rows[2].label = "Create instance"
        _ = await first.run(goal, direct: true)
        #expect(form.pressed == [3])
        let journal = CreationJournal(store: store), site = "https://console.example.test:443"
        let pending = try #require(try journal.pending(on: site, resource: .compute))

        let (page, retry) = launch(store, window: 2, receipt: true)
        page.rows[2].label = label
        var approved = false
        retry.approve = { _ in approved = true; return true }
        let result = await retry.run(goal, direct: true)
        #expect(result?.status == .unproven || result?.status == .ask)
        #expect(!approved && page.did.isEmpty)
        #expect(try journal.pending(on: site, resource: .compute) == pending)
    }

    @Test(arguments: [false, true])
    func repeatingSuccessCannotSettleContradictoryReceipts(_ conflict: Bool) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = wizard(button: "Create instance")
        s.rows.append(Row(id: 5, kind: .text, label: "Database creation failed", web: true))
        s.onPress = { page, _ in
            page.rows[3].label = "Instance created"
            if conflict { page.rows.append(Row(id: 6, kind: .text, label: "Instance creation failed", web: true)) }
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + confirmed, confirmed, confirmed])
        let journal = CreationJournal(store: store), site = "https://console.example.test:443"
        p.creationJournal = journal
        var approvals = 0
        p.approve = { _ in approvals += 1; return true }
        let result = await p.run(goal, direct: true)
        #expect(approvals == 1 && s.pressed == [3])
        if !conflict {
            #expect(result?.status == .done)
            #expect(try journal.pending(on: site, resource: .compute) == nil)
            return
        }
        #expect(result?.status == .unproven || result?.status == .ask)
        let pending = try #require(try journal.pending(on: site, resource: .compute))
        let (page, retry) = launch(store, window: 2, receipt: true)
        retry.approve = { _ in approvals += 1; return true }
        let restarted = await retry.run(goal, direct: true)
        #expect(restarted?.status == .unproven || restarted?.status == .ask)
        #expect(approvals == 1 && page.did.isEmpty)
        #expect(try journal.pending(on: site, resource: .compute) == pending)
    }

    @Test(arguments: ["", "/instances/create"], [false, true])
    func aCreateLinkReviewsTheFormBeforeSubmission(_ href: String, _ allow: Bool) async {
        let s = wizard(), (p, _) = pilot(Desk(s), [click + "\n" + changed])
        s.rows[2] = Row(id: 3, kind: .link, label: "Create instance", url: href, web: true)
        var questions: [String] = []
        p.approve = { question in
            #expect(s.pressed.isEmpty)
            questions.append(question)
            return allow
        }
        let result = await p.run(goal, direct: true)
        #expect(questions.count == 1 && questions.first?.contains("Create instance") == true)
        #expect(questions.first?.contains("Debian") == true && questions.first?.contains("20 GB") == true)
        if allow {
            #expect(s.pressed == [3])
            #expect(result?.status == .unproven || result?.status == .ask)
        } else { #expect(s.did.isEmpty && result?.status == .declined) }
    }

    @Test func aWebTextControlCanAlsoSubmitTheForm() {
        let s = wizard()
        s.rows[2] = Row(id: 3, kind: .text, label: "Create instance", web: true)
        #expect(Gate.webCreation(Step(["do": "click", "id": 3]), s) == "Create instance")
    }

    @Test func aRelativeGuideLinkStillOpensWithoutApproval() async {
        let s = wizard()
        s.rows[2] = Row(id: 3, kind: .link, label: "Create instance guide", url: "/docs/instances", web: true)
        s.onPress = { page, _ in page.rows[3].label = "Image requirements" }
        let opened = #"{"do":"done","expect":[{"shows":"Image requirements"}]}"#
        let (p, _) = pilot(Desk(s), [click + "\n" + opened])
        let result = await p.run("Show me the image requirements in the guide.", direct: true)
        #expect(result?.status == .done && s.pressed == [3])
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

    @Test(arguments: ["price", "target", "account", "space", "return"])
    func anApprovalCannotFollowAChangedFormOrFocus(_ change: String) async {
        let s = wizard()
        s.at = 3
        s.rows.append(change == "account"
            ? Row(id: 5, kind: .text, label: "", value: "Account: Alpha", web: true)
            : Row(id: 5, kind: .text, label: "Monthly cost $20", web: true))
        s.rows.append(Row(id: 6, kind: .button, label: "Create", web: true))
        let action = change == "space" || change == "return" ? #"{"do":"key","keys":"\#(change)"}"# : click
        let (p, _) = pilot(Desk(s), [action + "\n" + changed])
        var asked = false
        p.approve = { _ in
            asked = true
            switch change {
            case "price": s.rows[4].label = "Monthly cost $200"
            case "account": s.rows[4].value = "Account: Beta"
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

    @Test func splitLabelsStayBoundToTheirValuesAfterCreate() throws {
        let s = wizard(button: "Create instance")
        for value in ["Project", "Alpha", "Region", "North"] {
            s.rows.append(Row(id: s.rows.count + 1, kind: .text, label: value, web: true))
        }
        let submission = WebCreation(s, button: "Create instance", goal: goal, tab: .standalone)
        let destination = WebCreation.destination(s)
        s.rows[3].label = "Instance created"
        #expect(try submission.confirmed(on: s))
        s.rows[5].label = "Beta"
        #expect(WebCreation.destination(s) != destination)
        #expect(try !submission.confirmed(on: s))
        s.rows[5].label = "Alpha"
        s.rows[7].label = "South"
        #expect(try !submission.confirmed(on: s))
    }

    @Test func creationScopeInFragmentQueriesAndPaths() throws {
        for (before, after, accepted) in [
            ("/console#/new?tenant=North", "/console#/done?tenant=South", false),
            ("/console#!/create?tenant=North", "/console#!/done?tenant=North&notice=42", true),
            ("/console#/create?tenant=North", "/console#/done", false),
            ("/orgs/a/projects/b/new", "/orgs/a/projects/b/view", true),
            ("/orgs/a/projects/b/new", "/orgs/b/projects/a/view", false),
            ("/projects/Alpha%2FBeta/new", "/projects/Alpha/Beta/view", false),
            ("/projects/Alpha/new", "/projects/Alpha/42#receipt", true)
        ] {
            let s = wizard(button: "Create compute instance")
            let site = "https://console.example.test"
            s.url = site + before
            let submission = WebCreation(s, button: "Create compute instance", goal: goal, tab: .standalone)
            s.url = site + after
            s.rows = [Row(id: 30, kind: .text, label: "Instance created", web: true)]
            #expect(try submission.confirmed(on: s) == accepted, "\(before) → \(after)")
        }
        let guide = wizard(button: "Create compute instance guide")
        #expect(Gate.webCreation(Step(["do": "click", "id": 3]), guide) == nil)
    }

    @Test func fragmentedSuccessCannotHideAContradiction() throws {
        let s = wizard(button: "Create instance")
        let original = s.rows
        let submission = WebCreation(s, button: "Create instance", goal: goal, tab: .standalone)
        for (parts, accepted) in [
            (["No", "Instance created"], false),
            (["Not yet", "Instance created"], false),
            (["Instance created", "Instance creation", " ", "failed"], false),
            (["Instance created", "Instance creation", "has", "failed"], false),
            (["Instance created", "Instance creation", "is still", "pending"], false),
            (["Instance created", "Database creation", "is still", "pending"], true),
            (["Instance created", "Instance creation pending"], false),
            (["Instance created", "Database creation", "failed"], true),
            (["Instance created", "Database failure"], true),
            (["Instance created", "0 errors"], true)
        ] {
            s.rows = original + parts.enumerated().map {
                Row(id: 10 + $0.offset, kind: .text, label: $0.element, web: true)
            }
            #expect(try submission.confirmed(on: s) == accepted, "\(parts)")
        }
    }

    @Test(arguments: [true, false])
    func anUntitledPlanIsPartOfCreateApproval(_ changes: Bool) async {
        let s = wizard(button: "Create instance")
        s.rows.append(Row(id: 5, kind: .text, label: "Selected plan", web: true))
        s.rows.append(Row(id: 6, kind: .text, label: "Small", web: true))
        let (p, _) = pilot(Desk(s), [click])
        var asked = false
        p.approve = { _ in
            asked = true
            s.rows[3].label = "Clock 12:01"
            if changes { s.rows[5].label = "Large" }
            return true
        }
        _ = await p.run(goal, direct: true)
        #expect(asked)
        #expect(s.pressed == (changes ? [] : [3]))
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

    @Test(arguments: ["receipt", "after look", "wrong resource", "retry", "edit receipt"])
    func aResumedCreateCanReplaceTheCheckedFormWithItsReceipt(_ mode: String) async throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let journal = CreationJournal(store: store), site = "https://console.example.test:443"
        let s = wizard(button: "Create instance")
        s.rows.append(Row(id: 11, kind: .tab, label: "Console", selected: true))
        s.onPress = { page, _ in
            page.at = nil
            let message = mode == "wrong resource" ? "Database created" : "Instance created"
            page.rows = page.tabs + [Row(id: 21, kind: .text, label: mode == "retry" ? "Clock 12:01" : message, web: true),
                                     Row(id: 22, kind: .field, label: "Notes", web: true),
                                     Row(id: 23, kind: .button, label: "Create instance", web: true)]
        }
        // Exhaust the normal allowance after one checked edit. Only Continue can now submit.
        let disk = #"{"do":"set","id":2,"value":"32 GB"}"# + "\n" + look
        let pause = [disk] + Array(repeating: look, count: 7)
        let finish: [String]
        switch mode {
        case "after look": finish = [click + "\n" + look, confirmed]
        case "wrong resource": finish = [click + "\n" + #"{"do":"done","expect":[{"shows":"Database created"}]}"#]
        case "retry": finish = [click + "\n" + look, #"{"do":"click","id":23}"# + "\n" + changed]
        case "edit receipt": finish = [click + "\n" + #"{"do":"set","id":22,"value":"unexpected"}"# + "\n" + confirmed]
        default: finish = [click + "\n" + confirmed]
        }
        let (p, _) = pilot(Desk(s), pause + finish)
        p.creationJournal = journal
        var approvals = 0
        p.approve = { _ in approvals += 1; return true }
        let first = await p.run("Create one instance with a 32 GB boot disk.", direct: true)
        try #require(first?.status == .unproven && p.continuesPlan("Continue"))
        #expect(approvals == 0 && s.did == ["set Boot disk=32 GB"])
        let result = await p.run("Continue", direct: true)
        #expect(approvals == 1 && s.did == ["set Boot disk=32 GB", "press Create instance"])
        let pending = try journal.pending(on: site, resource: .compute)
        if mode == "receipt" || mode == "after look" {
            #expect(result?.status == .done && pending == nil)
        } else if mode == "wrong resource" || mode == "retry" {
            #expect(result?.status == .unproven || result?.status == .ask)
            #expect(pending != nil)
        }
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

    @Test func aPartialReadbackCannotConfirmCreation() async {
        let s = wizard()
        s.onPress = { page, _ in
            page.rows[3].label = "Instance created"
            page.partial = true
        }
        let (p, _) = pilot(Desk(s), [click + "\n" + confirmed])
        p.approve = { _ in true }
        let result = await p.run(goal, direct: true)
        #expect(s.pressed == [3])
        #expect(result?.status == .unproven || result?.status == .ask)
    }
}

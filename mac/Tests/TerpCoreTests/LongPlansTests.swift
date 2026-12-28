import Foundation
import Testing
@testable import TerpCore

@Suite struct LongPlans {
    private func form(_ n: Int = 16) -> Fake {
        Fake((1...n).map { Row(id: $0, kind: .field, label: "Row \($0)") })
    }
    private var edits: [String] {
        (1...16).map { #"{"do":"set","id":\#($0),"value":"Ada"}"# + "\n" + #"{"do":"look"}"# }
    }
    private let goal = "Fill each of the sixteen rows with Ada, one row at a time."
    private let done = #"{"do":"done","say":"Filled the rows.","expect":[{"id":16,"value":"Ada"}]}"#

    @Test func aLongUserTurnKeepsItsEndingRestriction() async {
        let text = "user: " + String(repeating: "check item ", count: 60) + "Do not submit or send the form."
        let (p, b) = pilot(Desk(form()), [done])
        _ = await p.run(goal, talk: [text], direct: true)
        let expected = String(text.prefix(197)) + " … " + String(text.suffix(200))
        #expect(expected.count == 400)
        #expect(b.asked.first?.contains(expected.json) == true)
    }

    @Test func severalFreshViewsOfTheSameForm() async {
        let s = form(), (p, b) = pilot(Desk(s), edits + [done])
        let o = await p.run(goal)
        #expect(o?.status == .done && b.asked.count == 17)
        #expect(s.did.count == 16 && s.rows.allSatisfy { $0.value == "Ada" })
        #expect(b.asked.filter { $0.contains("edits were checked") }.count == 2)
        #expect(b.asked.last?.contains(goal) == true && b.asked.last?.contains("Row 16") == true)
    }

    @Test(arguments: ["once", "twice", "both"])
    func appendingTheSameWordsBeforeAnyPause(_ mode: String) async {
        let s = form(2)
        // Use the full AX append rule, including the space between insertions.
        s.liveText = [1: "", 2: ""]
        func append(_ id: Int) -> String {
            #"{"do":"set","id":\#(id),"value":"Ada","add":true}"# + "\n" + #"{"do":"look"}"#
        }
        let both = mode == "both"
        let request = both ? "In the form, append Ada to row 1 and row 2, once per row."
            : "In the form, append Ada to row 1 " + (mode == "twice" ? "twice." : "exactly once.")
        let proof = both
            ? #"{"do":"done","expect":[{"id":1,"value":"Ada"},{"id":2,"value":"Ada"}]}"#
            : #"{"do":"done","expect":[{"id":1,"value":"Ada Ada"}]}"#
        let (p, _) = pilot(Desk(s), [append(1), append(both ? 2 : 1), proof])
        let result = await p.run(request, direct: true)
        if mode == "once" {
            #expect(result?.status == .ask || result?.status == .unproven)
            #expect(s.did == ["set Row 1=Ada"])
        } else {
            #expect(result?.status == .done && s.did.count == 2)
        }
        #expect(s.liveText[1] == (mode == "twice" ? "Ada Ada" : "Ada"))
        #expect(s.liveText[2] == (both ? "Ada" : ""))
    }

    @Test(arguments: [0, 1, 2])
    func eachRowHasItsOwnAppendCount(_ extra: Int) async {
        let s = form(2)
        s.liveText = [1: "", 2: ""]
        func append(_ id: Int) -> String {
            #"{"do":"set","id":\#(id),"value":"Ada","add":true}"# + "\n" + #"{"do":"look"}"#
        }
        var requests = [append(1), append(1), append(2)]
        if extra != 0 { requests.append(append(extra)) }
        requests.append(#"{"do":"done","expect":[{"id":1,"value":"Ada Ada"},{"id":2,"value":"Ada"}]}"#)
        let (p, _) = pilot(Desk(s), requests)
        let result = await p.run("Append Ada to row 1 twice and to row 2 once", direct: true)
        if extra == 0 { #expect(result?.status == .done) }
        else { #expect(result?.status == .ask || result?.status == .unproven) }
        #expect(s.did == ["set Row 1=Ada", "set Row 1=Ada", "set Row 2=Ada"])
        #expect(s.liveText[1] == "Ada Ada" && s.liveText[2] == "Ada")
    }

    private func namedFields() -> Fake {
        let s = Fake([Row(id: 1, kind: .field, label: "Summary"), Row(id: 2, kind: .area, label: "Notes")])
        s.liveText = [1: "", 2: ""]
        return s
    }

    @Test(arguments: ["complete", "extra summary", "extra notes", "partial", "reversed", "resume", "stale"])
    func namedAppendsNeedEveryRequestedCopy(_ mode: String) async {
        let s = namedFields()
        let goal = mode == "reversed" ? "Append Ada to Notes twice and to Summary once."
            : "Append Ada once to Summary and twice to Notes."
        let look = #"{"do":"look"}"#
        let summary = #"{"do":"set","id":1,"value":"Ada","add":true}"#
        let notes = #"{"do":"set","id":2,"value":"Ada","add":true}"#
        // Even when the model checks only Summary, both copies in Notes are required.
        let done = mode == "resume"
            ? #"{"do":"done","say":"Finished.","expect":[{"id":2,"value":"Ada Ada"}]}"#
            : #"{"do":"done","say":"Finished.","expect":[{"id":1,"value":"Ada"}]}"#
        var replies = [[summary, notes, look].joined(separator: "\n")]
        if mode == "resume" { replies += Array(repeating: look, count: 7) }
        if mode != "partial" { replies.append(notes + "\n" + look) }
        if mode == "extra summary" { replies.append(summary) }
        if mode == "extra notes" { replies.append(notes) }
        replies += Array(repeating: done, count: 3)
        let (p, b) = pilot(Desk(s), replies)
        if mode == "stale" { s.onRead = { page in if b.asked.count >= 3 { page.liveText[2] = "changed" } } }
        var result = await p.run(goal, direct: true)
        if mode == "resume" {
            #expect(p.continuesPlan("continue") && s.liveText[2] == "Ada")
            result = await p.run("continue", direct: true)
        }
        if mode.hasPrefix("extra") { #expect(result?.status == .ask) }
        else if mode == "partial" || mode == "stale" { #expect(result?.status == .unproven) }
        else { #expect(result?.status == .done) }
        #expect(s.liveText[1] == "Ada" && s.did.count == (mode == "partial" ? 2 : 3))
        if mode != "stale" { #expect(s.liveText[2] == (mode == "partial" ? "Ada" : "Ada Ada")) }
    }

    @Test(arguments: ["ambiguous", "per field", "third copy", "newline retry", "wrong field"])
    func appendCountsStayWithTheirOwnField(_ mode: String) async {
        let s = namedFields()
        let look = #"{"do":"look"}"#
        let first = #"{"do":"set","id":1,"value":"Ada","add":true}"# + "\n" + look
        let second = #"{"do":"set","id":2,"value":"Ada","add":true}"# + "\n" + look
        var request = "Append Ada to Summary once."
        var replies = [first]
        switch mode {
        case "ambiguous", "per field":
            s.rows[1].label = "Summary"
            if mode == "per field" { request = "Append Ada once per field." }
            replies += [second, #"{"do":"done","expect":[{"id":2,"value":"Ada"}]}"#]
        case "third copy":
            request = "Append Ada to Summary twice."
            replies += [first, first]
        case "newline retry":
            s.isBrowser = true; s.url = "https://example.org/edit"; s.rows[0].web = true
            replies.append(#"{"do":"set","id":1,"value":"\nAda","add":true}"#)
        default: replies = [second]
        }
        let (p, _) = pilot(Desk(s), replies)
        let result = await p.run(request, direct: true)
        if mode == "per field" {
            #expect(result?.status == .done && s.liveText[1] == "Ada" && s.liveText[2] == "Ada")
        } else {
            #expect(result?.status == .ask && s.liveText[2] == "")
            let expected = mode == "third copy" ? "Ada Ada" : mode == "newline retry" ? "Ada" : ""
            #expect(s.liveText[1] == expected)
        }
    }

    @Test(arguments: ["same plan", "after look", "other text"])
    func oneInsertionIncludesTheTypedSeparator(_ mode: String) async {
        let s = form(1)
        s.liveText = [1: ""]
        let add = #"{"do":"set","id":1,"value":"Ada","add":true}"#
        let other = mode == "other text"
        let second = other ? #"{"do":"set","id":1,"value":"Lee","add":true}"# : #"{"do":"type","text":" Ada"}"#
        let read = #"{"do":"look"}"#
        let proof = #"{"do":"done","expect":[{"id":1,"value":"Ada Lee"}]}"#
        let requests = mode == "same plan" ? [add + "\n" + second, proof] : [add + "\n" + read, second + "\n" + read, proof]
        let (p, _) = pilot(Desk(s), requests)
        let result = await p.run(other ? "Append Ada and Lee to row 1 once." : "Append Ada to row 1 once.", direct: true)
        if other {
            #expect(s.liveText[1] == "Ada Lee" && result?.status == .done)
        } else {
            #expect(s.did == ["set Row 1=Ada"])
            #expect(result?.status == .ask || result?.status == .unproven)
        }
    }

    @Test func aRemovedFieldNeedsANewReadbackUnlessWeScrolled() throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill all 3 rows with Ada."))
        let s = form(3)
        for i in s.rows.indices { s.rows[i].value = "Ada" }
        var progress = PlanProgress()
        #expect(progress.missingField(fill, on: s) == nil)
        let first = s.rows.removeFirst()
        #expect(progress.missingField(fill, on: s) != nil)
        s.rows.insert(first, at: 0)
        #expect(progress.missingField(fill, on: s) == nil)
    }

    @Test func aWholeFormCheckUsesFreshCompleteValues() throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill all 3 rows with Ada."))
        let s = form(3)
        var progress = PlanProgress()
        for i in s.rows.indices { s.rows[i].value = "Ada" }
        #expect(progress.missingField(fill, on: s) == nil)
        s.liveText[2] = "Ada Ada"
        #expect(progress.missingField(fill, on: s)?.contains("row 2") == true)
        s.liveText[2] = nil
        s.partial = true
        #expect(progress.missingField(fill, on: s) != nil)
        s.partial = false
        progress = PlanProgress()
        s.rows.append(Row(id: 4, kind: .field, label: "Row 2", value: "Ada"))
        #expect(progress.missingField(fill, on: s) != nil)
        #expect(PlanProgress.NumberedFill("Fill only row 1 and row 3 with Ada.") == nil)
        #expect(PlanProgress.NumberedFill("Fill all three rows with different names.") == nil)
    }

    @Test func threeNamedFieldsCanProveAWholeFormFill() async throws {
        let request = "Fill all three fields with Unknown"
        let labels = ["Name", "Company", "City"]
        let s = Fake(labels.enumerated().map { Row(id: $0.offset + 1, kind: .field, label: $0.element) })
        let writes = edits.prefix(3).map { $0.replacingOccurrences(of: "Ada", with: "Unknown") }
        let proof = #"{"do":"done","expect":[{"id":3,"value":"Unknown"}]}"#
        let (p, _) = pilot(Desk(s), writes + [proof])
        let result = await p.run(request, direct: true)
        #expect(result?.status == .done)
        #expect(s.did == labels.map { "set \($0)=Unknown" })
        let fill = try #require(PlanProgress.NumberedFill(request))
        var progress = PlanProgress()
        #expect(progress.missingField(fill, on: s) == nil)
        s.liveText[2] = "Other"
        #expect(progress.missingField(fill, on: s) != nil)
        s.liveText[2] = nil
        for names in [["Field 1", "Field 3", "City"], ["Field 1", "Field 2", "Field 2"],
                      ["Name", "Name", "City"], ["Name", "Company", "Row 1"]] {
            progress = PlanProgress()
            for i in s.rows.indices { s.rows[i].label = names[i] }
            #expect(progress.missingField(fill, on: s) != nil)
        }
    }

    @Test func chromeOnlyChecksTheThreeFieldsOnThePage() throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill all three fields with Unknown"))
        let s = ChromeForm()
        var progress = PlanProgress()
        progress.observeFill(fill, on: s)
        #expect(progress.missingField(fill, on: s) == nil)
        #expect(s.reads.sorted() == [2, 3, 4])

        // Even a matching native value cannot stand in for a missing web input.
        s.rows.removeLast()
        s.rows[0].value = "Unknown"
        s.reads.removeAll()
        progress = PlanProgress()
        #expect(progress.missingField(fill, on: s) != nil)
        #expect(!s.reads.contains(1))
    }

    @Test func aButtonCanRevealTheFirstFieldsWithoutScrolling() async {
        let s = Fake([Row(id: 31, kind: .button, label: "Show fields")])
        s.onPress = { page, _ in
            page.rows = [Row(id: 1, kind: .field, label: "Name"),
                         Row(id: 2, kind: .field, label: "City")]
        }
        let reveal = #"{"do":"click","id":31,"on":"Show fields"}"# + "\n" + #"{"do":"look"}"#
        let proof = #"{"do":"done","expect":[{"id":2,"value":"Ada"}]}"#
        let (p, _) = pilot(Desk(s), [reveal, edits[0], edits[1], proof])
        let result = await p.run("Fill the two fields with Ada.", direct: true)
        #expect(result?.status == .done)
        #expect(s.did == ["press Show fields", "set Name=Ada", "set City=Ada"])
    }

    @Test func losingAllFieldsDoesNotResetTheForm() throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill the two fields with Ada."))
        let s = Fake([Row(id: 31, kind: .button, label: "Show fields")])
        var progress = PlanProgress()
        #expect(progress.missingField(fill, on: s) != nil)
        s.rows = form(2).rows
        progress.observeFill(fill, on: s)
        s.rows = []
        progress.observeFill(fill, on: s)
        s.rows = [Row(id: 4, kind: .field, label: "Name", value: "Ada"),
                  Row(id: 5, kind: .field, label: "City", value: "Ada")]
        #expect(progress.missingField(fill, on: s) != nil)
        #expect(progress.verified == 0 && s.did.isEmpty)
    }

    @Test func aFieldCanBecomeEnabledAfterTheFirstEdit() throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill the two fields with Unknown"))
        let s = Fake([Row(id: 1, kind: .field, label: "Field 1"),
                      Row(id: 2, kind: .field, label: "Field 2", enabled: false)])
        var progress = PlanProgress()
        progress.observeFill(fill, on: s)
        try s.set(s.rows[0], "Unknown", add: false)
        s.rows[1].enabled = true
        progress.observeFill(fill, on: s)
        #expect(progress.missingField(fill, on: s) != nil)
        try s.set(s.rows[1], "Unknown", add: false)
        #expect(progress.missingField(fill, on: s) == nil)
    }

    @Test(arguments: [true, false])
    func aPartialViewNeedsFreshProofForEveryRow(_ scrollAway: Bool) throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill all 3 rows with Ada."))
        let s = form(3)
        s.scrollAnchor = 7
        for i in s.rows.indices { s.rows[i].value = "Ada" }
        let all = s.rows
        var progress = PlanProgress()
        #expect(progress.missingField(fill, on: s) == nil)
        if scrollAway {
            progress.observeFill(fill, on: s, beforeScroll: true)
            s.rows.removeFirst()
        }
        s.partial = true
        #expect(progress.missingField(fill, on: s) != nil)
        s.partial = false
        if scrollAway {
            #expect(progress.missingField(fill, on: s) != nil)
            s.rows = all
        }
        #expect(progress.missingField(fill, on: s) == nil)
        #expect(progress.verified == 0 && s.did.isEmpty)
    }

    @Test(arguments: ["scrolled", "changed pane", "partial", "no second scroll", "missing first", "no anchor"])
    func aSectionOfInstructionsIsNotAField(_ mode: String) throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill the two fields with Ada."))
        let s = Fake([Row(id: 1, kind: .field, label: "Field 1", value: mode == "missing first" ? "" : "Ada")])
        if mode != "no anchor" { s.scrollAnchor = 42 }
        var progress = PlanProgress()
        progress.observeFill(fill, on: s)
        progress.observeFill(fill, on: s, beforeScroll: true)
        s.rows = [Row(id: 21, kind: .text, label: "Continue below")]
        s.partial = mode == "partial"
        if mode == "changed pane" { s.scrollAnchor = 43 }
        progress.observeFill(fill, on: s)
        s.partial = false
        if mode != "no second scroll" { progress.observeFill(fill, on: s, beforeScroll: true) }
        s.rows = [Row(id: 2, kind: .field, label: "Field 2", value: "Ada")]
        #expect((progress.missingField(fill, on: s) == nil) == (mode == "scrolled"))
        #expect(progress.verified == 0 && s.did.isEmpty)
    }

    @Test(arguments: [true, false])
    func checkingTheLastRowDoesNotProveTheMiddle(_ allRows: Bool) async {
        let s = form()
        let request = allRows ? goal : "Fill only row 1 and row 16 with Ada."
        // Even repeated fresh evidence for row 16 says nothing about rows 2–15.
        let (p, _) = pilot(Desk(s), [edits[0], edits[15]] + Array(repeating: done, count: 4))
        let result = await p.run(request, direct: true)
        #expect(s.did == ["set Row 1=Ada", "set Row 16=Ada"])
        #expect(s.rows[0].value == "Ada" && s.rows[15].value == "Ada")
        #expect(s.rows[1...14].allSatisfy { $0.value.isEmpty })
        if allRows {
            #expect(result?.status == .ask || result?.status == .unproven)
        } else {
            #expect(result?.status == .done)
        }
    }

    @Test(arguments: ["complete", "picture", "guest", "stop", "changed window"])
    func freshSetAndScroll(_ mode: String) async {
        let s = form(4)
        let look = #"{"do":"look"}"#
        let scroll = #"{"do":"scroll","way":"down"}"# + "\n" + (mode == "picture" ? #"{"do":"see"}"# : look)
        let requests = edits.enumerated().map { index, edit in
            index < 12 ? edit.replacingOccurrences(of: look, with: scroll) : edit
        }
        let (p, b) = pilot(Desk(s), requests + [done])
        s.onScroll = { page in
            let next = page.rows.last!.id + 1
            page.rows.removeFirst()
            page.rows.append(Row(id: next, kind: .field, label: "Row \(next)"))
            if mode == "changed window" { page.title = "Other \(next)" }
            if mode == "stop" && next == 12 { p.halt() }
        }
        let result = await p.run(goal, guest: mode == "guest")
        let writes = s.did.filter { $0.hasPrefix("set ") }
        switch mode {
        case "complete", "picture":
            #expect(result?.status == .done && b.asked.count == 17)
            #expect(writes == (1...16).map { "set Row \($0)=Ada" })
            #expect(s.did.count == 28 && b.asked.dropFirst(7).first?.contains("7 edits were checked") == true)
        case "stop":
            #expect(result?.status == .stopped && b.asked.count == 8 && writes.count == 8)
        default:
            #expect(result?.status == .unproven && b.asked.count == 7 && writes.count == 7)
        }
    }

    @Test func aPrefilledFirstRowCanScrollAwayWithoutAnotherWrite() async {
        let s = form(4)
        s.rows[0].value = "Ada"
        let look = #"{"do":"look"}"#
        let scroll = #"{"do":"scroll","way":"down"}"# + "\n" + look
        let requests = edits.dropFirst().enumerated().map { index, edit in
            index < 12 ? edit.replacingOccurrences(of: look, with: scroll) : edit
        }
        s.onScroll = { page in
            let next = page.rows.last!.id + 1
            page.rows.removeFirst()
            page.rows.append(Row(id: next, kind: .field, label: "Row \(next)"))
        }
        let (p, _) = pilot(Desk(s), requests + [done])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .done)
        #expect(s.rows.map(\.id) == [13, 14, 15, 16] && s.rows.allSatisfy { $0.value == "Ada" })
        #expect(s.did.filter { $0.hasPrefix("set ") } == (2...16).map { "set Row \($0)=Ada" })
    }

    @Test(arguments: ["same", "contradiction", "window", "page", "pane"])
    func prefilledValuesBelongToOneObservedForm(_ mode: String) throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill all 3 rows with Ada."))
        let s = form(3)
        s.scrollAnchor = 7
        for i in s.rows.indices { s.rows[i].value = "Ada" }
        var progress = PlanProgress()
        progress.observeFill(fill, on: s, beforeScroll: true)
        if mode == "contradiction" {
            s.liveText[1] = "Not Ada"
            #expect(progress.missingField(fill, on: s) != nil)
        }
        s.rows.removeFirst()
        if mode == "window" { s.key += 1 }
        if mode == "page" { s.url = "another form" }
        if mode == "pane" { s.scrollAnchor = 8 }
        #expect((progress.missingField(fill, on: s) == nil) == (mode == "same"))
        #expect(progress.verified == 0 && s.did.isEmpty)
    }

    @Test(arguments: ["scroll", "no scroll", "no pane", "reused control"])
    func disjointFieldsNeedOurOwnScrollInTheSamePane(_ mode: String) throws {
        let fill = try #require(PlanProgress.NumberedFill("Fill all 3 rows with Ada."))
        let s = form(2)
        if mode != "no pane" { s.scrollAnchor = 7 }
        for i in s.rows.indices { s.rows[i].value = "Ada" }
        var progress = PlanProgress()
        if mode == "no scroll" {
            #expect(progress.missingField(fill, on: s)?.contains("row 3") == true)
        } else {
            progress.observeFill(fill, on: s, beforeScroll: true)
        }
        s.rows = [Row(id: mode == "reused control" ? 1 : 3, kind: .field, label: "Row 3", value: "Ada")]
        #expect((progress.missingField(fill, on: s) == nil) == (mode == "scroll"))
    }

    @Test(arguments: ["focus", "partial", "page", "unrelated", "other edit", "reused id", "different pane"])
    func scrollMustStillShowTheSameForm(_ reason: String) throws {
        let s = form(4), set = Step(["do": "set", "id": 1, "value": "Ada"])
        let edit = try #require(PlanProgress.Edit(set, on: s))
        try s.set(s.rows[0], "Ada", add: false)
        let scroll = try #require(PlanProgress.Scroll(edit, on: s))
        s.rows.removeFirst()
        switch reason {
        case "focus": s.at = 2
        case "partial": s.partial = true
        case "page": s.url = "other"
        case "unrelated": s.rows = [Row(id: 5, kind: .field, label: "New")]
        case "other edit": s.rows[0].value = "Changed"
        case "reused id": s.rows.append(Row(id: 1, kind: .field, label: "Other"))
        default: s.scrollAnchor = 17
        }
        var progress = PlanProgress()
        progress.observe([edit], on: s, turn: 2, resumable: true, scroll: scroll)
        #expect(progress.verified == 0 && progress.last == 0)
    }

    @Test func scrollCarriesOnlyOneVerifiedEditAndRemembersTheHiddenRow() throws {
        let s = form(4), set = Step(["do": "set", "id": 1, "value": "Ada"])
        let edit = try #require(PlanProgress.Edit(set, on: s))
        #expect(PlanProgress.Scroll(edit, on: s) == nil)
        try s.set(s.rows[0], "Ada", add: false)
        let scroll = try #require(PlanProgress.Scroll(edit, on: s))
        s.rows.removeFirst()
        var progress = PlanProgress()
        progress.observe([edit], on: s, turn: 1, resumable: true, scroll: scroll)
        progress.observe([edit], on: s, turn: 2, resumable: true, scroll: scroll)
        #expect(progress.verified == 1 && progress.last == 1)
        let ran = [set, Step(["do": "scroll", "way": "down"])]
        let pause = try #require(progress.pause(goal, ran, on: s, prior: nil))
        var live = PlanProgress.LiveForm(pause)
        s.at = nil
        s.rows.append(Row(id: 1, kind: .field, label: "Row 1", value: "Different"))
        let accepted = live.scrolled(s)
        #expect(!accepted)
    }

    @Test(arguments: ["Ada", "", "Someone else"])
    func returningToANeighborEditedAfterScrolling(_ returning: String) throws {
        let s = form(4), scroll = Step(["do": "scroll", "way": "down"])
        var progress = PlanProgress()
        var ran: [Step] = []
        func set(_ id: Int, thenScroll: Bool = false) throws {
            let step = Step(["do": "set", "id": id, "value": "Ada"])
            let edit = try #require(PlanProgress.Edit(step, on: s))
            try s.set(s.rows[0], "Ada", add: false)
            ran.append(step)
            var proof: PlanProgress.Scroll?
            if thenScroll {
                proof = try #require(PlanProgress.Scroll(edit, on: s))
                s.rows.removeFirst()
                ran.append(scroll)
            }
            progress.observe([edit], on: s, turn: id, resumable: true, scroll: proof)
        }
        try set(1, thenScroll: true)   // Row 2 is still blank in this snapshot.
        try set(2)
        var neighbor = s.rows.removeFirst()
        ran.append(scroll)
        try set(3)
        let pause = try #require(progress.pause(goal, ran, on: s, prior: nil))
        var live = PlanProgress.LiveForm(pause)
        neighbor.value = returning
        s.rows.insert(neighbor, at: 0)
        let accepted = live.scrolled(s)
        #expect(accepted == (returning == "Ada"))
    }

    @Test(arguments: ["immediate", "later", "stale name", "different record", "wrong source",
                      "wrong value", "selection", "other cell", "changed field"])
    func returningToARowNamedByTheEditedCell(_ test: String) throws {
        let s = form(4), scroll = Step(["do": "scroll", "way": "down"])
        func parent(_ value: String) -> Row {
            let edited = !value.isEmpty
            let order = edited && test == "different record" ? "Order B" : "Order A"
            let source = edited && test == "wrong source" ? 3 : 2
            let name = edited && test == "wrong value" ? "Other" : value
            let status = edited && test == "other cell" ? "Paid" : "Open"
            var row = Row(id: 5, kind: .row, label: [order, name, status].filter { !$0.isEmpty }.joined(separator: ", "),
                          selected: edited && test == "selection")
            row.nameParts = [.init(field: nil, text: order.hashValue), .init(field: nil, text: "".hashValue),
                             .init(field: source, text: name.hashValue), .init(field: 4, text: status.hashValue)]
            return row
        }
        s.rows.append(parent(""))
        var progress = PlanProgress()
        var ran: [Step] = []
        func set(_ id: Int) throws -> PlanProgress.Edit {
            let step = Step(["do": "set", "id": id, "value": "Ada"])
            let edit = try #require(PlanProgress.Edit(step, on: s))
            try s.set(s.rows[0], "Ada", add: false)
            ran.append(step)
            return edit
        }
        let first = try set(1)
        let initial = try #require(PlanProgress.Scroll(first, on: s))
        s.rows.removeFirst()
        ran.append(scroll)
        progress.observe([first], on: s, turn: 1, resumable: true, scroll: initial)

        let second = try set(2)
        s.rows[3] = parent("Ada")
        let proof = try #require(PlanProgress.Scroll(second, on: s))
        if test == "later" { progress.observe([second], on: s, turn: 2, resumable: true) }
        var field = s.rows.removeFirst()
        let row = s.rows.removeLast()
        s.at = nil
        ran.append(scroll)
        if test == "later" {
            let third = try set(3)
            progress.observe([third], on: s, turn: 4, resumable: true)
        } else { progress.observe([second], on: s, turn: 2, resumable: true, scroll: proof) }
        let pause = try #require(progress.pause(goal, ran, on: s, prior: nil))
        var live = PlanProgress.LiveForm(pause)
        if test == "changed field" { field.value = "Other" }
        s.rows.insert(field, at: 0)
        s.rows.append(test == "stale name" ? parent("") : row)
        let accepted = live.scrolled(s)
        #expect(accepted == (test == "immediate" || test == "later"))
    }

    private let wrongID = #"{"do":"set","id":999,"value":"Ada"}"#

    @Test func verifiedFieldsSeparateRecoverableMistakes() async {
        var requests = edits
        for index in [12, 7, 2] { requests.insert(wrongID, at: index) }
        let s = form(), (p, b) = pilot(Desk(s), requests + [done])
        let result = await p.run(goal)
        #expect(result?.status == .done && b.asked.count == 20)
        #expect(s.did.count == 16 && s.rows.allSatisfy { $0.value == "Ada" })
    }

    @Test(arguments: ["no change", "missing proof", "no proof", "guest"])
    func repairsStayBounded(_ reason: String) async {
        let first = reason == "missing proof" ? done : reason == "no proof" ? #"{"do":"done"}"# : wrongID
        let next = reason == "no change" ? edits[0] : edits[2]
        let s = form(), (p, b) = pilot(Desk(s), [edits[0], edits[1], first, wrongID, next, wrongID, edits[3]])
        let result = await p.run(goal, guest: reason == "guest")
        #expect(result?.status == .unproven && b.asked.count == 6)
        #expect(s.rows[3].value.isEmpty)
    }

    @Test func aPrematureFormReportCanBeRepairedButNeverResetsTheLimit() async {
        let end = #"{"do":"done","expect":[{"id":3,"value":"Ada"}]}"#
        for mistakes in [0, 2] {
            let s = form(3)
            var attempts = [edits[0], edits[2], end]
            if mistakes > 0 { attempts.append(wrongID) }
            attempts.append(edits[1])
            if mistakes > 0 { attempts.append(wrongID) }
            let (p, b) = pilot(Desk(s), attempts + [end])
            let o = await p.run("Fill all 3 rows with Ada.")
            #expect(s.rows.allSatisfy { $0.value == "Ada" })
            if mistakes == 0 {
                #expect(o?.status == .done && b.asked.count == 5)
            } else {
                #expect(o?.status == .unproven && b.asked.count == 6)
            }
        }
    }

    @Test func aRepairedPlanStillCannotPause() async {
        let s = form(), (p, b) = pilot(Desk(s), [wrongID] + stalled)
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .unproven && b.asked.count == 10)
        #expect(!p.continuesPlan("continue") && result?.say.contains("keep going") == false)
    }

    @Test(arguments: ["complete", "guest", "stop"])
    func distinctPopupChoices(_ mode: String) async {
        let s = Fake((1...16).map { Row(id: $0, kind: .popup, label: "Size \($0)", value: "Small") })
        let requests = (1...16).map { #"{"do":"set","id":\#($0),"value":"Large"}"# + "\n" + #"{"do":"look"}"# }
        let end = #"{"do":"done","say":"Changed the sizes.","expect":[{"id":16,"value":"Large"}]}"#
        let (p, b) = pilot(Desk(s), requests + [end])
        if mode == "stop" { s.onRead = { page in if page.did.count == 8 { p.halt() } } }
        let result = await p.run("Set all sixteen size menus to Large, one row at a time.", guest: mode == "guest")
        if mode == "guest" {
            #expect(result?.status == .unproven && b.asked.count == 7 && s.did.count == 7)
            #expect(s.rows[7].value == "Small")
        } else if mode == "stop" {
            #expect(result?.status == .stopped && s.did.count == 8 && s.rows[8].value == "Small")
        } else {
            #expect(result?.status == .done && b.asked.count == 17)
            #expect(s.did.count == 16 && s.rows.allSatisfy { $0.value == "Large" })
            #expect(b.asked.filter { $0.contains("edits were checked") }.count == 2)
        }
    }

    private func instanceForm() -> Fake {
        let s = Fake([Row(id: 1, kind: .field, label: "Name", web: true),
                      Row(id: 2, kind: .radio, label: "Ubuntu", selected: false, web: true),
                      Row(id: 3, kind: .radio, label: "Debian", selected: false, web: true),
                      Row(id: 4, kind: .field, label: "Disk size", web: true),
                      Row(id: 5, kind: .field, label: "Project", web: true)])
        s.isBrowser = true; s.app = "Safari"; s.bundle = "com.apple.Safari"
        s.title = "New instance"; s.url = "https://example.org/instances/new"
        s.onPress = { page, row in
            if row.id == 2 { page.rows[1].selected = true }
        }
        return s
    }

    @Test(arguments: ["resume", "replay", "dialog"])
    func chromeCanPauseImmediatelyAfterChoosingTheImage(_ mode: String) async {
        let s = instanceForm()
        s.app = "Google Chrome"; s.bundle = "com.google.Chrome"
        s.rows[1].radioGroup = 20
        s.rows[2].radioGroup = 20; s.rows[2].selected = true
        s.rows.append(Row(id: 6, kind: .button, label: "Continue", web: true))
        s.rows.append(Row(id: 7, kind: .button, label: "Submit", web: true))
        s.onPress = { page, row in
            if row.id == 2 { page.rows[1].selected = true; page.rows[2].selected = false }
        }
        let goal = "Prepare a draft instance with Ubuntu and disk size 32. Do not submit."
        let look = #"{"do":"look"}"#
        let image = #"{"do":"click","id":2,"on":"Ubuntu"}"# + "\n" + look
        let disk = #"{"do":"set","id":4,"value":"32"}"# + "\n" + look
        let done = #"{"do":"done","say":"Draft prepared.","expect":[{"id":4,"value":"32"}]}"#
        // The image is the only verified edit. No field was filled before the pause.
        let pause = [image] + Array(repeating: look, count: 7)
        let (p, b) = pilot(Desk(s), pause + (mode == "replay" ? [image] : [disk, done]))
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .unproven && first?.say.contains("keep going") == true && p.continuesPlan("Continue"))
        #expect(b.asked.count == pause.count && s.did == ["press Ubuntu"] && s.rows[3].value.isEmpty)
        #expect(s.rows[1].selected == true && s.rows[2].selected == false)

        if mode == "dialog" { s.dialog = ["Confirm changes?"] }
        let next = await p.run("Continue", direct: true)
        #expect(s.pressed == [2])
        if mode == "resume" {
            let prompt = b.asked.dropFirst(pause.count).first ?? ""
            #expect(prompt.contains(goal) && prompt.contains("1 edit"))
            #expect(next?.status == .done && s.did == ["press Ubuntu", "set Disk size=32"])
            #expect(s.rows[3].value == "32" && !p.continuesPlan("Continue"))
        } else {
            #expect(next?.status == .ask && s.did == ["press Ubuntu"] && s.rows[3].value.isEmpty)
            #expect(b.asked.count == pause.count + (mode == "dialog" ? 0 : 1))
        }
    }

    @Test(arguments: ["continue", "replay", "one answer", "voice turn", "app change", "hang up", "stop"])
    func aVerifiedImageChoiceKeepsTheFormGoingAndIsNotReplayed(_ mode: String) async {
        let s = instanceForm()
        if !["continue", "replay", "one answer"].contains(mode) {
            s.app = "Google Chrome"; s.bundle = "com.google.Chrome"
            s.rows.append(Row(id: 6, kind: .button, label: "Continue", web: true))
        }
        let replay = mode == "replay"
        let request = "Prepare a draft instance with name demo, Ubuntu, disk size 32 and project test. Do not submit."
        let look = #"{"do":"look"}"#
        let name = #"{"do":"set","id":1,"value":"demo"}"# + "\n" + look
        let choose = #"{"do":"click","id":2,"on":"Ubuntu"}"#
        let image = choose + "\n" + look
        let disk = #"{"do":"set","id":4,"value":"32"}"# + "\n" + look
        let project = #"{"do":"set","id":5,"value":"test"}"# + "\n" + look
        let finish = #"{"do":"done","say":"Draft prepared.","expect":[{"id":5,"value":"test"}]}"#
        let work: [String]
        if mode == "one answer" {
            // The next edit in the same reply must not invalidate the image readback.
            work = [name, choose + "\n" + disk]
        } else {
            // Without the image readback the allowance expires just before the disk edit.
            work = [name] + Array(repeating: look, count: 5) + [image, look, disk]
        }
        let pause = work + Array(repeating: look, count: 7)
        let (p, b) = pilot(Desk(s), pause + (replay ? [image] : [project, finish]))
        let first = await p.run(request, direct: true)
        let checked = ["set Name=demo", "press Ubuntu", "set Disk size=32"]
        #expect(first?.status == .unproven && p.continuesPlan("Continue"))
        #expect(b.asked.count == pause.count && s.did == checked && s.rows[1].selected == true)
        switch mode {
        case "voice turn": p.forgetOpenedApp(keepPlan: true)
        case "app change": p.forgetPlan()
        case "hang up": p.forgetOpenedApp()
        case "stop": p.halt()
        default: break
        }
        let probe = await p.run("Continue", quick: true, direct: true)
        #expect(probe == nil && b.asked.count == pause.count && s.did == checked)
        let next = await p.run("Continue", direct: true)
        if ["app change", "hang up", "stop"].contains(mode) {
            #expect(next?.status == .ask && b.asked.count == pause.count && s.did == checked)
            #expect(!p.continuesPlan("Click Continue"))
            let again = await p.run("Continue", direct: true)
            #expect(again?.status == .ask && s.pressed == [2] && b.asked.count == pause.count)
            _ = await p.run("Click Continue", direct: true)
            #expect(s.pressed == [2, 6] && !p.continuesPlan("Continue"))
            return
        }
        let prompt = b.asked.dropFirst(pause.count).first ?? ""
        #expect(prompt.contains(request) && prompt.contains("3 edits were verified"))
        if replay {
            #expect(next?.status == .ask && s.did == checked)
        } else {
            #expect(next?.status == .done && s.did == checked + ["set Project=test"])
        }
        #expect(!p.continuesPlan("Continue"))
    }

    @Test(arguments: [false, true])
    func aDelayedSelectionIsCheckedOnceEvenAcrossContinue(_ afterPause: Bool) async {
        let s = instanceForm()
        var reads = 0
        s.onPress = { page, row in page.at = row.id }
        s.onRead = { page in
            guard page.pressed == [2] else { return }
            reads += 1
            if reads == 2 { page.rows[1].selected = true }
        }
        let look = #"{"do":"look"}"#
        let name = #"{"do":"set","id":1,"value":"demo"}"# + "\n" + look
        let choose = #"{"do":"click","id":2,"on":"Ubuntu"}"# + "\n"
        let imageAndDisk = choose + #"{"do":"set","id":4,"value":"32"}"# + "\n" + look
        let project = #"{"do":"set","id":5,"value":"test"}"# + "\n" + look
        let finish = #"{"do":"done","say":"Draft prepared.","expect":[{"id":5,"value":"test"}]}"#
        let pause = (afterPause ? [name] : [name, imageAndDisk]) + Array(repeating: look, count: 7)
        let rest = afterPause ? [imageAndDisk, project, finish] : [project, finish]
        let (p, b) = pilot(Desk(s), pause + rest)
        let request = "Prepare a draft instance with name demo, Ubuntu, disk size 32 and project test. Do not submit."
        let first = await p.run(request, direct: true)
        #expect(first?.status == .unproven && p.continuesPlan("Continue"))
        #expect(b.asked.count == pause.count && s.did.count == (afterPause ? 1 : 3))
        let next = await p.run("Continue", direct: true)
        #expect(next?.status == .done && s.pressed == [2] && s.rows[1].selected == true)
        #expect(s.did == ["set Name=demo", "press Ubuntu", "set Disk size=32", "set Project=test"])
    }

    @Test(arguments: ["button", "disabled", "tab", "form", "timeout", "stop"])
    func anUnverifiedImageNeverRunsTheQueuedEditOrRetriesThePress(_ mode: String) async {
        let s = instanceForm()
        s.rows.append(Row(id: 6, kind: .button, label: "Continue", enabled: false, web: true))
        s.rows.append(Row(id: 7, kind: .tab, label: "New instance", selected: true))
        s.rows.append(Row(id: 8, kind: .tab, label: "New instance", selected: false))
        let image = #"{"do":"click","id":2,"on":"Ubuntu"}"#
        let disk = #"{"do":"set","id":4,"value":"32"}"#
        let (p, b) = pilot(Desk(s), [image + "\n" + disk, image])
        var reads = 0
        s.onPress = { _, _ in }
        s.onRead = { page in
            guard !page.pressed.isEmpty else { return }
            reads += 1
            // A later good-looking snapshot cannot repair a contradictory first read.
            let first = reads == 1
            page.rows[1].selected = mode == "button" || (!first && mode != "timeout")
            switch mode {
            case "button": page.rows[5].enabled = true
            case "disabled": page.rows[1].enabled = !first
            case "tab": page.rows[6].selected = !first; page.rows[7].selected = first
            case "form": page.rows[0].value = first ? "another draft" : ""
            case "stop": p.halt()
            default: break
            }
        }
        let result = await p.run("Prepare a draft instance with Ubuntu and disk size 32. Do not submit.", direct: true)
        #expect(s.did == ["press Ubuntu"] && s.pressed == [2] && s.rows[3].value.isEmpty)
        #expect(!p.continuesPlan("Continue"))
        switch mode {
        case "timeout": #expect(result?.status == .unproven && b.asked.count == 1 && reads == 4)
        case "stop": #expect(result?.status == .stopped && b.asked.count == 1)
        default: #expect(result?.status == .ask && b.asked.count == 2)
        }
    }

    @Test func aPriorWarningDoesNotSpendThePendingImageChoice() async {
        let s = instanceForm()
        s.rows.append(Row(id: 6, kind: .button, label: "Preview", web: true))
        s.onPress = { page, row in
            if row.id == 6 { page.rows.append(Row(id: 7, kind: .text, label: "An image is required.", web: true)) }
            if row.id == 2 {
                page.rows[1].selected = true
                page.rows.removeAll { $0.id == 7 }
            }
        }
        let preview = #"{"do":"click","id":6,"on":"Preview"}"#
        let image = #"{"do":"click","id":2,"on":"Ubuntu"}"# + "\n" + #"{"do":"look"}"#
        let done = #"{"do":"done","expect":[{"id":2,"selected":true}]}"#
        let (p, b) = pilot(Desk(s), [preview + "\n" + image, image, done])
        let result = await p.run("Preview the draft instance and select Ubuntu. Do not submit.", direct: true)
        #expect(b.asked.dropFirst().first?.contains("The steps after it did not run") == true)
        #expect(result?.status == .done && s.pressed == [6, 2] && s.rows[1].selected == true)
    }

    @Test func aStaleApprovalRequiresANewQuestionBeforeTheRadioPress() async {
        let s = instanceForm()
        s.rows[1].label = "Public"
        let choose = #"{"do":"click","id":2,"on":"Public"}"#
        let (p, _) = pilot(Desk(s), [choose, choose])
        var questions = 0
        p.approve = { _ in
            questions += 1
            if questions == 1 { s.rows[0].value = "another draft"; return true }
            return false
        }
        let result = await p.run("Prepare the draft instance with Public visibility. Do not submit.", direct: true)
        #expect(result?.status == .declined && questions == 2 && s.pressed.isEmpty)
    }

    @Test func anAttemptedRadioPressIsSpentEvenIfAccessibilityThrows() async {
        let s = instanceForm()
        s.failing = Trouble("No acknowledgement")
        let image = #"{"do":"click","id":2,"on":"Ubuntu"}"#
        let (p, b) = pilot(Desk(s), [image, image])
        var failures = 0
        p.emit = { event in
            if case .step(_, false, _) = event { failures += 1; s.failing = nil }
        }
        let result = await p.run("Prepare the draft instance with Ubuntu. Do not submit.", direct: true)
        #expect(result?.status == .ask && b.asked.count == 2 && failures == 1)
        #expect(s.pressed.isEmpty && s.rows[1].selected == false)
    }

    @Test(arguments: ["restore", "resume", "cycle", "stall", "unverified", "replaced", "disabled", "unknown group",
                      "default", "default cycle", "default other group", "default unverified"])
    func aVerifiedShippingChoiceCanBeRestoredOnceWithoutRenewingTheBudget(_ mode: String) async {
        let s = instanceForm()
        s.rows[1].label = "Standard"
        s.rows[2].label = "Express"
        s.rows[1].selected = mode.hasPrefix("default")
        if mode != "unknown group" {
            s.rows[1].radioGroup = 20
            s.rows[2].radioGroup = mode == "default other group" ? 21 : 20
        }
        s.onPress = { page, row in
            page.rows[1].selected = row.id == 2
            page.rows[2].selected = row.id == 3
            if mode == "default unverified", page.pressed == [2] {
                // The first read lost the selection. A later view showing
                // Standard again must not retroactively verify that press.
                page.onRead = { first in
                    first.rows[1].selected = nil
                    first.onRead = { next in next.rows[1].selected = true; next.onRead = { _ in } }
                }
            }
            if mode == "default", page.pressed == [2, 3, 2] {
                page.rows.append(Row(id: 6, kind: .text, label: "Standard quote updated", web: true))
            }
            guard row.id == 3 else { return }
            if mode == "unverified" { page.rows[0].value = "another draft" }
            // A later look may contradict the verified transition to Express.
            page.onRead = { first in
                first.onRead = { next in
                    next.onRead = { _ in }
                    if mode == "replaced" { next.rows[1].value = "another rate" }
                    if mode == "disabled" { next.rows[1].enabled = false }
                }
            }
        }
        let look = #"{"do":"look"}"#
        let standard = #"{"do":"click","id":2,"on":"Standard"}"# + "\n" + look
        let express = #"{"do":"click","id":3,"on":"Express"}"# + "\n" + look
        // An unchanged starting selection alone cannot prove completion.
        let done = mode == "default"
            ? #"{"do":"done","say":"Standard selected.","expect":[{"id":2,"selected":true},{"id":3,"selected":false},{"shows":"Standard quote updated"}]}"#
            : #"{"do":"done","say":"Standard selected.","expect":[{"id":2,"selected":true},{"id":3,"selected":false}]}"#
        let idle = Array(repeating: look, count: 7)
        var answers = [standard, express]
        if mode == "resume" { answers += idle }
        answers.append(standard)
        if mode.hasSuffix("cycle") { answers.append(express) }
        if mode == "stall" { answers += idle }
        answers.append(done)
        let (p, b) = pilot(Desk(s), answers)
        var result = await p.run("Check Standard shipping, compare Express, then leave Standard selected. Do not submit.", direct: true)
        if mode == "resume" {
            #expect(result?.status == .unproven && p.continuesPlan("Continue") && s.pressed == [2, 3])
            result = await p.run("Continue", direct: true)
        }
        switch mode {
        case "restore", "resume", "default":
            #expect(result?.status == .done && s.pressed == [2, 3, 2] && s.rows[1].selected == true)
        case "cycle", "default cycle":
            #expect(result?.status == .ask && s.pressed == [2, 3, 2] && s.rows[1].selected == true)
        case "stall":
            // Seven turns after Express, including the restore. All three presses were checked.
            #expect(result?.status == .unproven && p.continuesPlan("Continue"))
            #expect(result?.say.contains("3 edits") == true && b.asked.count == 9 && s.pressed == [2, 3, 2])
        default:
            #expect(result?.status == .ask && s.pressed == [2, 3] && s.rows[2].selected == true)
        }
    }

    @Test func sameLabelInTwoVisibleGroupsIsNotARemount() throws {
        let s = instanceForm()
        s.rows[1].label = "Standard"; s.rows[1].radioGroup = 20
        s.rows[2].label = "Standard"; s.rows[2].radioGroup = 21
        var progress = PlanProgress()
        let first = try #require(PlanProgress.Edit(Step(["do": "click", "id": 2]), on: s))
        progress.pressingRadio(2, on: s)
        s.rows[1].selected = true
        try #require(first.matches(s))
        progress.observe([first], on: s, turn: 1)
        var next = PlanProgress.Edit(Step(["do": "click", "id": 3]), on: s)
        try #require(next != nil)
        let distinct = progress.prepareRadio(&next, id: 3, on: s)
        #expect(distinct)
        s.rows[1].id = 12; s.rows[1].selected = false
        var rebuilt = PlanProgress.Edit(Step(["do": "click", "id": 12]), on: s)
        let retry = progress.prepareRadio(&rebuilt, id: 12, on: s)
        #expect(!retry)
    }

    @Test func aRebuiltRadioCannotRepeatAnUnverifiedPress() throws {
        let s = instanceForm()
        var progress = PlanProgress()
        progress.pressingRadio(2, on: s)
        s.rows[1].id = 12
        var edit = PlanProgress.Edit(Step(["do": "click", "id": 12]), on: s)
        try #require(edit != nil)
        let allowed = progress.prepareRadio(&edit, id: 12, on: s)
        #expect(!allowed)
    }

    @Test func radioIDsCanBeReusedOnlyAfterReadbackOnADifferentPage() throws {
        let s = instanceForm()
        let original = s.url
        let step = Step(["do": "click", "id": 2])
        var progress = PlanProgress()
        let first = try #require(PlanProgress.Edit(step, on: s))
        progress.pressingRadio(2, on: s)
        s.url = "https://example.org/instances/storage"
        s.rows[1].label = "SSD"
        var candidate = PlanProgress.Edit(step, on: s)
        let beforeReadback = progress.prepareRadio(&candidate, id: 2, on: s)
        #expect(!beforeReadback)
        s.url = original
        s.rows[1].label = "Ubuntu"
        s.rows[1].selected = true
        try #require(first.matches(s))
        progress.observe([first], on: s, turn: 1)
        s.rows[1].selected = false
        s.url = "https://example.org/instances/storage"
        candidate = PlanProgress.Edit(step, on: s)
        let sameLabel = progress.prepareRadio(&candidate, id: 2, on: s)
        #expect(!sameLabel)
        s.rows[1].label = "SSD"
        candidate = PlanProgress.Edit(step, on: s)
        try #require(candidate != nil)
        let newField = progress.prepareRadio(&candidate, id: 2, on: s)
        #expect(newField)
        s.url = original
        candidate = PlanProgress.Edit(step, on: s)
        let samePage = progress.prepareRadio(&candidate, id: 2, on: s)
        #expect(!samePage)
    }

    @Test(arguments: ["stable", "rebuilt", "reset", "different"])
    func backDoesNotReleaseAnImageChoice(_ mode: String) async {
        let s = instanceForm(), original = s.url
        s.rows[1].radioGroup = 20; s.rows[2].radioGroup = 20
        s.rows.append(Row(id: 6, kind: .button, label: "Preview", web: true))
        let image = s.rows
        s.onPress = { page, row in
            switch row.id {
            case 6:
                page.url = "https://example.org/instances/preview"
                page.rows = [Row(id: 7, kind: .button, label: "Back", web: true)]
            case 7:
                page.url = original; page.rows = image
                if mode != "stable" { page.rows[1].id = 12 }
                page.rows[1].selected = mode != "reset"
                page.rows[2].selected = mode == "reset"
            default:
                page.rows[1].selected = row.label == "Ubuntu"
                page.rows[2].selected = row.label == "Debian"
            }
        }
        func press(_ id: Int, _ name: String) -> String {
            #"{"do":"click","id":\#(id),"on":"\#(name)"}"# + "\n" + #"{"do":"look"}"#
        }
        let last = mode == "different" ? press(3, "Debian") : press(mode == "stable" ? 2 : 12, "Ubuntu")
        let (p, _) = pilot(Desk(s), [press(2, "Ubuntu"), press(6, "Preview"), press(7, "Back"), last, #"{"do":"ask","say":"Review the draft?"}"#])
        let result = await p.run("Preview Ubuntu once, go back, then compare Debian without submitting.", direct: true)
        #expect(result?.status == .ask)
        #expect(s.pressed == (mode == "different" ? [2, 6, 7, 3] : [2, 6, 7]))
    }

    @Test func onlyTheNewComparisonEarnsTimeWhenRestoringADefault() throws {
        let s = instanceForm()
        s.rows[1].selected = true
        s.rows[1].radioGroup = 20
        s.rows[2].radioGroup = 20
        var progress = PlanProgress()
        var ran: [Step] = []
        for (turn, id) in [2, 3, 2].enumerated() {
            let step = Step(["do": "click", "id": id])
            var proposed = PlanProgress.Edit(step, on: s, trackingDefault: true)
            let allowed = progress.prepareRadio(&proposed, id: id, on: s)
            try #require(allowed)
            let edit = try #require(proposed)
            progress.pressingRadio(id, on: s)
            s.rows[1].selected = id == 2
            s.rows[2].selected = id == 3
            #expect(edit.matches(s))
            ran.append(step)
            progress.observe([edit], on: s, turn: turn + 1, resumable: true, clickIndex: turn)
            #expect(progress.onlyCheckedEdits(ran))
            if turn == 0 {
                #expect(progress.pause(goal, ran, on: s, prior: nil) == nil)
                #expect(!progress.onlyCheckedEdits([Step(["do": "click", "id": 3])]))
            }
            #expect(progress.verified == (turn == 0 ? 0 : 1))
            #expect(progress.last == (turn == 0 ? 0 : 2))
        }
        #expect(progress.pause(goal, ran, on: s, prior: nil)?.checked == 2)
        #expect(!progress.onlyCheckedEdits(ran + [Step(["do": "click", "id": 2])]))
    }

    @Test func aVerifiedCheckboxToggleBackIsCheckedWithoutRenewingTheBudget() throws {
        let s = Fake([Row(id: 1, kind: .checkbox, label: "Accept", selected: false)])
        var progress = PlanProgress()
        let step = Step(["do": "click", "id": 1])
        let check = try #require(PlanProgress.Edit(step, on: s))
        s.rows[0].selected = true
        progress.observe([check], on: s, turn: 1, resumable: true)
        let uncheck = try #require(PlanProgress.Edit(step, on: s))
        s.rows[0].selected = false
        progress.observe([uncheck], on: s, turn: 2, resumable: true)
        #expect(progress.verified == 1 && progress.last == 1)
        let paused = try #require(progress.pause(goal, [step, step], on: s, prior: nil))
        #expect(paused.checked == 2)
    }

    @Test(arguments: ["resume", "page", "control", "button", "replay", "unverified", "no change"])
    func aConfirmedDefaultCoversOnlyItsOwnPressWhenPausing(_ mode: String) async {
        let s = instanceForm()
        s.rows[1].selected = true
        s.rows[1].radioGroup = 20
        s.rows[2].radioGroup = 20
        s.rows.append(Row(id: 6, kind: .button, label: "Continue", enabled: false, web: true))
        s.onPress = { page, row in
            page.rows[1].selected = row.id == 2
            page.rows[2].selected = row.id == 3
            if mode == "unverified", page.pressed == [2] {
                page.onRead = { first in
                    first.rows[1].selected = nil
                    first.onRead = { next in next.rows[1].selected = true; next.onRead = { _ in } }
                }
            }
        }
        let look = #"{"do":"look"}"#
        let ubuntu = #"{"do":"click","id":2,"on":"Ubuntu"}"# + "\n" + look
        let debian = #"{"do":"click","id":3,"on":"Debian"}"# + "\n" + look
        let project = #"{"do":"set","id":5,"value":"test"}"# + "\n" + look
        let disk = #"{"do":"set","id":4,"value":"32"}"# + "\n" + look
        let done = #"{"do":"done","expect":[{"id":4,"value":"32"},{"id":5,"value":"test"}]}"#
        let goal = "Compare Ubuntu and Debian, restore Ubuntu, then prepare project test with disk size 32. Do not submit."
        if mode == "no change" {
            let stale = #"{"do":"done","expect":[{"id":2,"selected":true}]}"#
            let (p, _) = pilot(Desk(s), [ubuntu, stale, stale])
            let result = await p.run("Prepare a draft instance with Ubuntu.", direct: true)
            #expect(result?.status == .unproven && !p.continuesPlan("Continue") && s.pressed == [2])
            return
        }
        if mode == "unverified" {
            let (p, _) = pilot(Desk(s), [ubuntu, debian, project] + Array(repeating: look, count: 7))
            let first = await p.run(goal, direct: true)
            #expect(first?.status == .unproven && !p.continuesPlan("Continue"))
            #expect(s.pressed == [2, 3] && s.rows[4].value == "test")
            return
        }
        let pause = [ubuntu, debian, ubuntu] + Array(repeating: look, count: 6)
        let (p, b) = pilot(Desk(s), pause + (mode == "replay" ? [ubuntu] : [project, disk, done]))
        let first = await p.run(goal, direct: true)
        #expect(first?.status == .unproven && first?.say.contains("2 edits") == true)
        #expect(p.continuesPlan("Continue") && b.asked.count == pause.count && s.pressed == [2, 3, 2])
        switch mode {
        case "page": s.url += "/other"
        case "control": s.rows[1].radioGroup = 21
        case "button": s.rows[5].enabled = true
        default: break
        }
        let next = await p.run("Continue", direct: true)
        #expect(s.pressed == [2, 3, 2])
        if mode == "resume" {
            #expect(next?.status == .done && s.rows[4].value == "test" && s.rows[3].value == "32")
            #expect(!p.continuesPlan("Continue"))
            #expect(b.asked.dropFirst(pause.count).first?.contains("2 edits were verified") == true)
        } else {
            #expect(next?.status == .ask && s.rows[4].value.isEmpty && s.rows[3].value.isEmpty)
            #expect(b.asked.count == pause.count + (mode == "replay" ? 1 : 0))
            if mode == "button" {
                let again = await p.run("Continue", direct: true)
                #expect(again?.status == .ask && s.pressed == [2, 3, 2] && b.asked.count == pause.count)
                _ = await p.run("Click Continue", direct: true)
                #expect(s.pressed == [2, 3, 2, 6] && !p.continuesPlan("Continue"))
            }
        }
    }

    @Test(arguments: ["sibling", "unknown group", "different group", "two peers",
                      "other field", "replaced peer", "replaced group", "still selected", "peer value", "unnamed"])
    func onlyOneKnownSiblingMayClearWhenAnImageIsChosen(_ mode: String) throws {
        let s = instanceForm()
        s.rows[2].selected = true
        if mode != "unknown group" {
            s.rows[1].radioGroup = 20
            s.rows[2].radioGroup = mode == "different group" ? 21 : 20
        }
        if mode == "unnamed" { s.rows[2].label = "" }
        if mode == "two peers" {
            var extra = Row(id: 6, kind: .radio, label: "Fedora", selected: true, web: true)
            extra.radioGroup = 20
            s.rows.append(extra)
        }

        // Exercise the same transition both before and after an explicit Continue.
        let name = Step(["do": "set", "id": 1, "value": "demo"])
        let edit = try #require(PlanProgress.Edit(name, on: s))
        var progress = PlanProgress()
        s.rows[0].value = "demo"
        progress.observe([edit], on: s, turn: 1, resumable: true)
        let request = "Name the instance demo and choose Ubuntu."
        let pause = try #require(progress.pause(request, [name], on: s, prior: nil))
        var live = PlanProgress.LiveForm(pause)
        let click = Step(["do": "click", "id": 2, "on": "Ubuntu"])
        let choice = PlanProgress.Edit(click, on: s)
        s.rows[1].selected = true
        s.rows[2].selected = false
        switch mode {
        case "two peers": s.rows[5].selected = false
        case "still selected": s.rows[2].selected = true
        case "peer value": s.rows[2].value = "a different record"
        case "other field": s.rows[3].value = "64"
        case "replaced peer": s.rows[2].id = 7
        case "replaced group": s.rows[1].radioGroup = 22; s.rows[2].radioGroup = 22
        default: break
        }
        let valid = mode == "sibling"
        let accepted = choice.map { live.accept($0, on: s) } ?? false
        #expect(accepted == valid)
        if let choice { progress.observe([choice], on: s, turn: 2, resumable: true) }
        #expect(progress.verified == (valid ? 2 : 1))
        let saved = progress.pause(request, [name, click], on: s, prior: nil)
        #expect((saved != nil) == valid)
    }

    @Test func aRadioNeedsAnUnambiguousChangeOnTheSameForm() throws {
        let s = instanceForm(), step = Step(["do": "click", "id": 2, "on": "Ubuntu"])
        s.rows[1].enabled = false
        #expect(PlanProgress.Edit(step, on: s) == nil)
        s.rows[1].enabled = true
        s.isBrowser = false
        #expect(PlanProgress.Edit(step, on: s) == nil)
        s.isBrowser = true
        s.rows[1].web = false
        #expect(PlanProgress.Edit(step, on: s) == nil)
        s.rows[1].web = true
        s.rows[1].selected = nil
        #expect(PlanProgress.Edit(step, on: s) == nil)
        s.rows[1].selected = false
        let edit = try #require(PlanProgress.Edit(step, on: s))
        var progress = PlanProgress()
        progress.observe([edit], on: s, turn: 1)     // the press had no effect
        s.rows[1].selected = true
        s.rows.append(s.rows[1])
        progress.observe([edit], on: s, turn: 2)
        s.rows.removeLast()
        let page = s.url
        s.url += "/other"
        progress.observe([edit], on: s, turn: 3)
        s.url = page
        s.title = "Another form"
        progress.observe([edit], on: s, turn: 4)
        s.title = "New instance"
        s.rows[0].value = "another draft"
        progress.observe([edit], on: s, turn: 4)
        #expect(progress.verified == 0)
        s.rows[0].value = ""
        progress.observe([edit], on: s, turn: 5)
        // Neither a fresh visit to an already selected radio nor cycling it earns time.
        var fresh = PlanProgress()
        if let selected = PlanProgress.Edit(step, on: s) {
            fresh.observe([selected], on: s, turn: 1)
        }
        #expect(fresh.verified == 0)
        s.rows[1].selected = false
        let again = try #require(PlanProgress.Edit(step, on: s))
        s.rows[1].selected = true
        progress.observe([again], on: s, turn: 6)
        #expect(progress.verified == 1 && progress.last == 5)
    }

    @Test func aRequestedRestoreIsNotAReplayAndDoesNotBuyMoreTime() async throws {
        let manual = #"{"do":"set","id":1,"value":"Manual"}"# + "\n" + #"{"do":"look"}"#
        let restore = #"{"do":"set","id":1,"value":"Default"}"# + "\n" + #"{"do":"look"}"#
        let s = form()
        s.rows[0] = Row(id: 1, kind: .popup, label: "Mode", value: "Default")
        let (p, _) = pilot(Desk(s), [manual] + Array(stalled.dropFirst(2)) + [restore, manual])
        let first = await p.run("Choose Manual, then restore Default.", direct: true)
        #expect(first?.say.contains("keep going") == true && s.rows[0].value == "Manual")
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && s.rows[0].value == "Default")
        #expect(s.did == ["set Mode=Manual", "set Mode=Default"])

        let step = Step(["do": "set", "id": 1, "value": "Manual"])
        let edit = try #require(PlanProgress.Edit(step, on: s))
        s.rows[0].value = "Manual"
        var progress = PlanProgress()
        progress.observe([edit], on: s, turn: 1, resumable: true)
        let pause = try #require(progress.pause(goal, [step], on: s, prior: nil))
        let back = try #require(PlanProgress.Edit(Step(["do": "set", "id": 1, "value": "Default"]), on: s))
        var resumed = PlanProgress(resuming: pause)
        s.rows[0].value = "Default"
        resumed.observe([back], on: s, turn: 1)
        #expect(resumed.verified == 0)
    }

    @Test func restoringThenEditingAnotherFieldCanPauseAgain() async {
        let manual = #"{"do":"set","id":1,"value":"Manual"}"# + "\n" + #"{"do":"look"}"#
        let restore = #"{"do":"set","id":1,"value":"Default"}"# + "\n" + #"{"do":"look"}"#
        let idle = Array(stalled.dropFirst(2))
        let s = form()
        s.rows[0] = Row(id: 1, kind: .popup, label: "Mode", value: "Default")
        let plan = [manual] + idle + [restore, edits[1]] + idle + [manual]
        let (p, _) = pilot(Desk(s), plan)
        let first = await p.run("Choose Manual, restore Default, then fill the other rows with Ada.", direct: true)
        #expect(first?.say.contains("keep going") == true)
        let second = await p.run("keep going", direct: true)
        #expect(second?.say.contains("3 edits") == true && second?.say.contains("keep going") == true)
        #expect(s.rows[0].value == "Default" && s.rows[1].value == "Ada")
        let third = await p.run("keep going", direct: true)
        #expect(third?.status == .ask && s.did.count == 3 && s.rows[0].value == "Default")
    }

    @Test func popupReadbackMustBeExactAndCyclingDoesNotEarnTime() throws {
        let s = Fake([Row(id: 1, kind: .popup, label: "Size", value: "Small")])
        var progress = PlanProgress()
        func set(_ v: String) -> Step { Step(["do": "set", "id": 1, "value": v]) }
        for value in ["", " ", "small", "Small"] {
            #expect(PlanProgress.Edit(set(value), on: s) == nil)
        }
        let edit = try #require(PlanProgress.Edit(set("Large"), on: s))
        for bad in ["Small", "Extra Large", "LARGE"] {
            s.rows[0].value = bad
            progress.observe([edit], on: s, turn: 1)
        }
        s.rows[0].value = "Large"
        s.rows[0].web = true
        #expect(PlanProgress.Edit(set("Small"), on: s) == nil)
        progress.observe([edit], on: s, turn: 2)
        s.rows[0].web = false
        s.partial = true
        progress.observe([edit], on: s, turn: 3)
        s.partial = false
        #expect(progress.verified == 0)
        progress.observe([edit], on: s, turn: 4)
        for value in ["Small", "Medium", "Large"] {
            let next = try #require(PlanProgress.Edit(set(value), on: s))
            s.rows[0].value = value
            progress.observe([next], on: s, turn: 5)
        }
        #expect(progress.verified == 1 && progress.last == 4)
    }

    @Test func earlierActionsAndResultsSurviveLongRuns() {
        var checked = PlanProgress()
        var steps = [Step(["do": "click", "id": 9, "on": "Submit order"])]
        checked.remember(steps, replies: ["Reference 123"])
        for i in 1...16 {
            steps.append(Step(["do": "set", "id": i, "value": "large draft"]))
            checked.remember(steps, replies: [])
        }
        #expect(checked.recap.contains("Submit order") && checked.recap.contains("Reference 123"))
        #expect(!checked.recap.contains("large draft"))
        for i in 1...12 {
            steps.append(Step(["do": "click", "id": i]))
            checked.remember(steps, replies: [String(repeating: "a", count: 3000)])
        }
        #expect(checked.recap.contains("omitted") && checked.recap.count < 3000)
    }

    private var stalled: [String] { Array(edits.prefix(2)) + Array(repeating: #"{"do":"look"}"#, count: 7) }
    private var checklist: String {
        goal + " " + (1...64).map { "Check item \($0)." }.joined(separator: " ") + " Do not submit or send the form."
    }

    @Test(arguments: ["Please continue with the task", "Finish the checklist", "Carry on where you left off", "Pick up from where we left off", "ok go on", "okay go on", "do the rest"])
    func aDirectRequestToFinishPicksUpOnlyTheSavedWork(_ words: String) async {
        let s = form(), (p, b) = pilot(Desk(s), stalled + Array(edits.dropFirst(2)) + [done])
        #expect(!p.continuesPlan(words))
        let paused = await p.run(checklist, direct: true)
        #expect(paused?.status == .unproven && s.did.count == 2)
        for other in ["resume", "resume video", "go ahead", "yes", "continue to the next page", "finish the checklist and send it", "Don't finish the task",
                      "ok go on and finish", "okay go on now", "ok do the rest", "do the rest now", "do the rest and send it"] {
            #expect(!p.continuesPlan(other))
        }
        #expect(p.continuesPlan(words))
        let probe = await p.run(words, quick: true, direct: true)
        #expect(probe == nil && s.did.count == 2 && b.asked.count == 9)
        let result = await p.run(words, direct: true)
        #expect(result?.status == .done && s.did.count == 16)
        #expect(b.asked.dropFirst(9).first?.contains(checklist) == true)
        #expect(!p.continuesPlan(words))
    }

    @Test(arguments: ["Continue?", "“do the rest”", "keep going…", "ok go on❓"])
    func askingAboutAResumeDoesNotSpendTheOffer(_ question: String) async throws {
        let s = form(), (p, b) = pilot(Desk(s), stalled + Array(edits.dropFirst(2)) + [done])
        let paused = await p.run(checklist, direct: true)
        try #require(paused?.status == .unproven && s.did.count == 2 && b.asked.count == 9)
        let probe = await p.run(question, quick: true, direct: true)
        #expect(probe == nil)
        let answer = await p.run(question, direct: true)
        #expect(answer?.status == .ask)
        #expect(s.did.count == 2)
        #expect(b.asked.count == 9)
        try #require(p.continuesPlan("Continue"))
        let next = await p.run("Continue!", direct: true)
        #expect(next?.status == .done && s.did.count == 16)
        #expect(b.asked.dropFirst(9).first?.contains(checklist) == true)
    }

    @Test func explicitContinuationKeepsTheEndAndInspectsCurrentWork() async {
        let s = form(), (p, b) = pilot(Desk(s), stalled + Array(edits.dropFirst(2)) + [done])
        let first = await p.run(checklist, direct: true)
        #expect(first?.status == .unproven && first?.say.contains("keep going") == true)
        #expect(s.did.count == 2 && b.asked.count == 9)
        let probe = await p.run("keep going", quick: true, direct: true)
        #expect(probe == nil && b.asked.count == 9)
        let next = await p.run("Keep going!", talk: ["user: a different task"], direct: true)
        let prompt = b.asked.dropFirst(9).first ?? ""
        #expect(prompt.contains(checklist) && prompt.contains("2 edits were verified"))
        #expect(!prompt.contains("a different task") && prompt.contains("Row 3"))
        #expect(next?.status == .done && s.did.count == 16)
        #expect(s.rows.allSatisfy { $0.value == "Ada" })
        let count = b.asked.count
        let repeated = await p.run("keep going", direct: true)
        #expect(repeated?.status == .ask && b.asked.count == count)
    }

    @Test(arguments: [false, true])
    func aFinishedDirectShortcutRetiresOnlyTheEarlierOffer(_ discarded: Bool) async {
        let s = form(), (p, b) = pilot(Desk(s), stalled)
        let first = await p.run(goal, direct: true)
        #expect(first?.say.contains("keep going") == true)
        if discarded { p.forgetOpenedApp() }
        let count = b.asked.count
        #expect(p.continuesPlan("Continue"))
        let probe = await p.run("play a song", quick: true, direct: true)
        #expect(probe == nil && p.continuesPlan("Continue"))
        _ = await p.run("scroll down", quick: true, guest: true)
        #expect(p.continuesPlan("Continue"))
        let shortcut = await p.run("scroll down", quick: true, direct: true)
        #expect(shortcut?.status == .done && !p.continuesPlan("Continue"))
        #expect(b.asked.count == count)
    }

    @Test(arguments: ["stop", "hang up", "privacy", "window", "url", "edit", "focus", "dialog", "title", "partial", "bundle"])
    func aPauseBelongsToOneConversationAndForm(_ change: String) async {
        let s = form(), (p, b) = pilot(Desk(s), stalled + [edits[2]])
        let first = await p.run(goal, direct: true)
        #expect(first?.say.contains("keep going") == true)
        switch change {
        case "stop": p.halt()
        case "hang up": p.forgetOpenedApp()
        case "privacy": p.forgetPlan()
        case "window": s.key += 1
        case "url": s.url = "https://example.org/other"
        case "edit": s.rows[0].value = "Grace"
        case "focus": s.at = 5
        case "dialog": s.dialog = ["Save changes?"]
        case "title": s.title = "Other draft"
        case "partial": s.partial = true
        case "bundle": s.bundle = "elsewhere"
        default: Issue.record("Missing test setup")
        }
        let count = b.asked.count
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && b.asked.count == count && s.did.count == 2)
    }

    @Test func recheckingDoesNotAppendAnEarlierEditAgain() async {
        let append = #"{"do":"set","id":1,"value":"Ada","add":true}"# + "\n" + #"{"do":"look"}"#
        let s = form(), (p, b) = pilot(Desk(s), [append] + Array(stalled.dropFirst(2)) + [append])
        let first = await p.run(goal, direct: true)
        #expect(first?.say.contains("keep going") == true)
        p.forgetOpenedApp(keepPlan: true)     // automatic end of a voice turn
        let before = b.asked.count
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && b.asked.count == before + 1)
        #expect(s.did.count == 1 && s.rows[0].value == "Ada")
    }

    @Test func recheckingDoesNotToggleACheckboxAgain() async {
        let check = #"{"do":"click","id":1,"on":"Include summary"}"# + "\n" + #"{"do":"look"}"#
        let s = form(), (p, _) = pilot(Desk(s), [check] + Array(stalled.dropFirst(2)) + [check])
        s.rows[0] = Row(id: 1, kind: .checkbox, label: "Include summary", selected: false)
        s.onPress = { page, _ in page.rows[0].selected = !(page.rows[0].selected ?? false) }
        let first = await p.run(goal, direct: true)
        #expect(first?.say.contains("keep going") == true)
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && s.pressed == [1] && s.rows[0].selected == true)
    }

    @Test(arguments: ["page", "field", "privacy"])
    func aScrollDoesNotLiftTheFormCheck(_ change: String) async {
        let scroll = #"{"do":"scroll","way":"down"}"# + "\n" + #"{"do":"look"}"#
        let s = form(), (p, b) = pilot(Desk(s), stalled + [scroll, edits[2]])
        _ = await p.run(goal, direct: true)
        s.onScroll = { page in
            if change == "page" { page.url = "https://example.org/elsewhere" }
            else if change == "field" { page.rows[2].value = "Grace" }
            else { p.forgetPlan() }
        }
        let before = b.asked.count
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && b.asked.count == before + 1)
        #expect(s.did.last == "scroll down" && s.rows[2].value != "Ada")
    }

    @Test func anIntentionalScrollRevealsTheNextField() async {
        let scroll = #"{"do":"scroll","way":"down"}"# + "\n" + #"{"do":"set","id":3,"value":"stale"}"#
        let end = #"{"do":"done","say":"Filled the rows.","expect":[{"id":3,"value":"Ada"}]}"#
        let s = form(2), (p, b) = pilot(Desk(s), stalled + [scroll, edits[2], end])
        _ = await p.run("Fill each of the three rows with Ada.", direct: true)
        s.onScroll = { page in
            page.rows.removeFirst()
            page.rows.append(Row(id: 3, kind: .field, label: "Row 3"))
        }
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .done && s.rows.last?.value == "Ada")
        #expect(b.asked.dropFirst(10).first?.contains("Row 3") == true)
        #expect(!s.did.contains(where: { $0.contains("stale") }))
    }

    @Test func checkingThenScrollingKeepsTheCreditButDoesNotRenewItTwice() async {
        let checkAndScroll = #"{"do":"click","id":3,"on":"Include summary"}"# + "\n" + #"{"do":"scroll","way":"down"}"#
        let s = form(4), (p, b) = pilot(Desk(s), stalled + [checkAndScroll] + Array(stalled.dropFirst(2)))
        s.rows[2] = Row(id: 3, kind: .checkbox, label: "Include summary", selected: false)
        s.onPress = { page, _ in page.rows[2].selected = true }
        s.onScroll = { page in page.rows.remove(at: 2) }
        _ = await p.run(goal, direct: true)
        let before = b.asked.count
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .unproven && next?.say.contains("3 edits") == true)
        #expect(next?.say.contains("keep going") == true && b.asked.count == before + 8)
    }

    @Test(arguments: ["from cell", "own name", "other cell", "selection", "different order", "clipped", "swapped controls", "extra name"])
    func onlyTheRowNamedFromThisCellMayChangeItsLabel(_ test: String) throws {
        let s = form(2)
        let prefix = test == "clipped" ? String(repeating: "x", count: 300) : ""
        var row = Row(id: 3, kind: .row, label: (prefix + "Order A, Old").cut(300), selected: false)
        let source = test == "other cell" ? 1 : 2
        func parts(_ order: String, _ field: Int, _ value: String) -> [Row.NamePart] {
            [.init(field: nil, text: (prefix + order).hashValue), .init(field: field, text: value.hashValue)]
        }
        if test != "own name" { row.nameParts = parts("Order A", source, "Old") }
        s.rows.append(row)
        let first = Step(["do": "set", "id": 1, "value": "Ada"])
        let verified = try #require(PlanProgress.Edit(first, on: s))
        var checked = PlanProgress()
        s.rows[0].value = "Ada"
        checked.observe([verified], on: s, turn: 1, resumable: true)
        let pause = try #require(checked.pause(goal, [first], on: s, prior: nil))
        var live = PlanProgress.LiveForm(pause)
        let edit = try #require(PlanProgress.Edit(Step(["do": "set", "id": 2, "value": "New"]), on: s))
        let order = ["different order", "clipped"].contains(test) ? "Order B" : "Order A"
        s.rows[1].value = "New"; s.rows[2].label = (prefix + order + ", New").cut(300)
        if test != "own name" { s.rows[2].nameParts = parts(order, test == "swapped controls" ? 1 : source, "New") }
        if test == "extra name" { s.rows[2].nameParts.append(.init(field: nil, text: "More".hashValue)) }
        if test == "selection" { s.rows[2].selected = true }
        let accepted = live.accept(edit, on: s)
        #expect(accepted == (test == "from cell"))
    }

    @Test func aReturningRowMustStillMatch() throws {
        let s = form(2), step = Step(["do": "set", "id": 1, "value": "Ada"])
        s.scrollAnchor = 17
        let edit = try #require(PlanProgress.Edit(step, on: s))
        var checked = PlanProgress()
        s.rows[0].value = "Ada"
        checked.observe([edit], on: s, turn: 1, resumable: true)
        let pause = try #require(checked.pause(goal, [step], on: s, prior: nil))
        var live = PlanProgress.LiveForm(pause)
        let old = s.rows
        s.rows = [Row(id: 3, kind: .field, label: "Row 3")]
        let revealed = live.scrolled(s)
        #expect(revealed)
        s.rows = old
        s.rows[0].value = "Surprise"
        let changed = live.scrolled(s)
        #expect(!changed)
        s.rows = old
        s.scrollAnchor = 18
        let otherArea = live.scrolled(s)
        #expect(!otherArea)
    }

    @Test func appendUsesTheUTF16EndOfTheSameField() throws {
        let s = form(2), value = "Ada 😀", step = Step(["do": "set", "id": 1, "value": value])
        let edit = try #require(PlanProgress.Edit(step, on: s))
        var checked = PlanProgress()
        s.rows[0].value = value; s.at = 1; s.textRange = NSRange(location: value.utf16.count, length: 0)
        checked.observe([edit], on: s, turn: 1, resumable: true)
        let pause = try #require(checked.pause(goal, [step], on: s, prior: nil))
        let live = PlanProgress.LiveForm(pause)
        #expect(live.canAppend(s))
        s.textRange = NSRange(location: value.count, length: 0)
        #expect(!live.canAppend(s))
    }

    @Test(arguments: ["moved", "unknown", "in the middle", "selection"])
    func noTestWritesToDiscoverTheCursor(_ change: String) async {
        let s = form(), (p, _) = pilot(Desk(s), stalled + [#"{"do":"type","text":"!"}"#])
        if change != "unknown" { s.textRange = NSRange(location: change == "moved" ? 3 : 1, length: change == "selection" ? 1 : 0) }
        _ = await p.run(goal, direct: true)
        if change == "moved" { s.textRange = NSRange(location: 1, length: 0) }
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && s.did.count == 2)
    }

    @Test(arguments: [Kind.popup, .radio, .slider, .tab, .row])
    func aChangedChoiceInvalidatesTheOffer(_ kind: Kind) async {
        let s = form(), (p, b) = pilot(Desk(s), stalled + [edits[2]])
        s.rows.append(Row(id: 17, kind: kind, label: "Shipping", value: "Normal", selected: false))
        _ = await p.run(goal, direct: true)
        let before = b.asked.count
        if kind == .popup || kind == .slider { s.rows[16].value = "Express" }
        else { s.rows[16].selected = true }
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && b.asked.count == before && s.did.count == 2)
    }

    @Test func continuationDoesNotGrantAnApproval() async {
        let s = form()
        s.rows.append(Row(id: 17, kind: .button, label: "Send"))
        let (p, _) = pilot(Desk(s), stalled + [#"{"do":"click","id":17,"on":"Send"}"#])
        var questions: [String] = []
        p.approve = { questions.append($0); return false }
        let first = await p.run(goal, direct: true)
        #expect(first?.say.contains("keep going") == true && questions.isEmpty)
        let next = await p.run("continue the task", direct: true)
        #expect(next?.status == .declined && questions.count == 1 && s.did.count == 2)
        #expect(!p.continuesPlan("continue"))
    }

    @Test(arguments: ["sheet", "privacy", "stop", "read denied"])
    func aLateChangeCannotReviveAnOfferedChecklist(_ change: String) async {
        let s = form(), (p, b) = pilot(Desk(s), stalled + [edits[2], edits[3]])
        s.rows.append(Row(id: 17, kind: .button, label: "Continue"))
        let first = await p.run(goal, direct: true)
        #expect(first?.say.contains("keep going") == true && s.did.count == 2)
        let count = b.asked.count
        var changed = false
        s.onRead = { page in
            guard !changed, b.asked.count > count else { return }
            changed = true
            switch change {
            case "sheet": page.dialog = ["Replace existing file?"]
            case "privacy": p.forgetPlan()
            default: p.halt()
            }
        }
        if change == "read denied" { s.readFailure = Closed.no }
        let next = await p.run("Okay, go on!", direct: true)
        let denied = change == "read denied"
        #expect(changed != denied && b.asked.count == count + (denied ? 0 : 1))
        if change == "stop" { #expect(next?.status == .stopped) }
        else { #expect(next?.status == .ask) }
        s.dialog = nil; s.readFailure = nil
        #expect(p.continuesPlan("Continue"))
        let retry = await p.run("Continue", direct: true)
        #expect(retry?.status == .ask && b.asked.count == count + (denied ? 0 : 1))
        #expect(s.did.count == 2 && s.rows[2].value.isEmpty && s.pressed.isEmpty)
    }

    @Test func aChangeWhileFetchingTheNextStepStopsTheEdit() async {
        let s = form(), (p, b) = pilot(Desk(s), stalled + [edits[2]])
        _ = await p.run(goal, direct: true)
        let before = b.asked.count
        s.onRead = { page in
            if b.asked.count > before { page.rows[0].value = "new owner" }
        }
        let next = await p.run("keep going", direct: true)
        #expect(next?.status == .ask && b.asked.count == before + 1 && s.did.count == 2)
        #expect(s.rows[0].value == "new owner" && s.rows[2].value.isEmpty)
    }

    @Test func noCarryOverToAProgramOrAStandingTask() async {
        for guest in [true, false] {
            let s = form(), (p, b) = pilot(Desk(s), stalled + [#"{"do":"ask","say":"Which task?"}"#])
            _ = await p.run(checklist, direct: true)
            let count = b.asked.count
            _ = await p.run("keep going", guest: guest)
            #expect(b.asked.dropFirst(count).allSatisfy { !$0.contains(checklist) && !$0.contains("edits were verified") })
            #expect(!p.continuesPlan("continue") && s.did.count == 2)
        }
    }

    @Test func expiredOrUnverifiedWorkNeverBecomesAContinuation() throws {
        let s = form(), step = Step(["do": "set", "id": 1, "value": "Ada"])
        let edit = try #require(PlanProgress.Edit(step, on: s))
        var checked = PlanProgress()
        s.rows[0].value = "Ada"
        checked.observe([edit], on: s, turn: 1, resumable: true)
        let now = Date()
        let pause = try #require(checked.pause(goal, [step], on: s, prior: nil, now: now))
        #expect(pause.stillApplies(s, now: now))
        #expect(!pause.stillApplies(s, now: now.addingTimeInterval(300)))
        #expect(checked.pause(goal, [step, Step(["do": "click", "id": 4])], on: s, prior: nil) == nil)
        #expect(checked.pause(goal, [step, Step(["do": "run", "command": "echo hi"])], on: s, prior: nil) == nil)
        var fresh = PlanProgress(resuming: pause)
        fresh.observe([edit], on: s, turn: 1, resumable: true)
        #expect(fresh.verified == 0)
    }

    @Test func aGuestCannotRenew() async {
        let s = form(), (p, b) = pilot(Desk(s), edits + [done])
        let o = await p.run(goal, guest: true)
        #expect(o?.status == .unproven && b.asked.count == 7 && s.did.count == 7)
        #expect(s.rows[7].value.isEmpty)
    }

    @Test func stopAfterTheOldLimit() async {
        let s = form(), (p, _) = pilot(Desk(s), edits + [done])
        s.onRead = { page in if page.did.count == 8 { p.halt() } }
        let o = await p.run(goal)
        #expect(o?.status == .stopped && s.did.count == 8 && s.rows[8].value.isEmpty)
    }

    @Test func noChangeDoesNotEarnMoreAttempts() async {
        let s = form(), (p, b) = pilot(Desk(s), Array(repeating: edits[0], count: 16))
        // The requested text is already there. Noise elsewhere is no progress.
        s.rows[0].value = "Ada"
        s.onRead = { page in page.rows[1].value = UUID().uuidString }
        let o = await p.run(goal)
        #expect(o?.status == .unproven && b.asked.count == 7)
    }

    @Test func aRejectedEditGetsNoSecondAttempt() async {
        let s = form(), (p, b) = pilot(Desk(s), Array(repeating: edits[0], count: 16))
        s.onRead = { page in page.rows[0].value = ""; page.rows[1].value = UUID().uuidString }
        let o = await p.run(goal)
        #expect(o?.status == .unproven && b.asked.count == 1 && s.did == ["set Row 1=Ada"])
    }

    @Test func singleTargetAndDistinctResults() throws {
        let s = form(2)
        var progress = PlanProgress()
        func edit(_ v: String, _ turn: Int) throws {
            let e = try #require(PlanProgress.Edit(Step(["do": "set", "id": 1, "value": v]), on: s))
            s.rows[0].value = v
            progress.observe([e], on: s, turn: turn)
        }
        try edit("one", 1); try edit("two", 2); try edit("one", 3); try edit("two", 4)
        #expect(progress.last == 2 && progress.verified == 2)
        s.at = 1
        let typing = try #require(PlanProgress.Edit(Step(["do": "type", "text": "!"]), on: s))
        s.rows[0].value = "two!"; s.at = 2
        progress.observe([typing], on: s, turn: 5)
        s.at = 1; s.url = "https://example.org/other"
        progress.observe([typing], on: s, turn: 6)
        s.url = ""; s.key = 912
        progress.observe([typing], on: s, turn: 7)
        s.key = 1; s.rows[0].label = "Another row"
        progress.observe([typing], on: s, turn: 8)
        #expect(progress.last == 2 && progress.verified == 2)
        s.rows[0].label = "Row 1"
        progress.observe([typing], on: s, turn: 9)
        #expect(progress.last == 9 && progress.verified == 3)
    }

    @Test func togglingOneBoxOnlyCountsOnce() throws {
        let s = Fake([Row(id: 1, kind: .checkbox, label: "Ready", selected: false)])
        var progress = PlanProgress()
        for turn in 1...12 {
            let e = try #require(PlanProgress.Edit(Step(["do": "click", "id": 1]), on: s))
            s.rows[0].selected = !s.rows[0].selected!
            progress.observe([e], on: s, turn: turn)
        }
        #expect(progress.last == 1 && progress.verified == 1)
    }

    @Test func appendedTextMustMatchWhatTheMacWrites() throws {
        for (old, extra, expected) in [("", "Ada", "Ada"), ("Ada", "Bob", "Ada Bob"),
                                       ("Ada ", "Bob", "Ada Bob"), ("Ada\n", "Bob", "Ada\nBob"),
                                       ("Ada", "\nBob", "Ada\nBob")] {
            let s = Fake([Row(id: 1, kind: .area, label: "Draft", value: old)])
            let e = try #require(PlanProgress.Edit(Step(["do": "set", "id": 1, "add": true, "value": extra]), on: s))
            var progress = PlanProgress()
            s.rows[0].value = old + (expected == old + extra ? " " : "") + extra
            progress.observe([e], on: s, turn: 1)
            #expect(progress.verified == 0)
            s.rows[0].value = expected
            progress.observe([e], on: s, turn: 2)
            #expect(progress.last == 2 && progress.verified == 1)
        }
        let s = Fake([Row(id: 1, kind: .field, label: "Name", value: "Ada", web: true)])
        let e = try #require(PlanProgress.Edit(Step(["do": "set", "id": 1, "add": true, "value": "Bob\nRay"]), on: s))
        s.rows[0].value = "Ada Bob Ray"
        var progress = PlanProgress()
        progress.observe([e], on: s, turn: 1)
        #expect(progress.verified == 1)
    }

    @Test func appendChecksThePartBeyondTheRowPreview() throws {
        let s = LongField()
        let old = s.text, preview = s.rows[0].value
        #expect(old != preview)
        let append = Step(["do": "set", "id": 1, "add": true, "value": "Bob"])
        let e = try #require(PlanProgress.Edit(append, on: s))
        #expect(PlanProgress.Edit(Step(["do": "set", "id": 1, "value": old]), on: s) == nil)
        var progress = PlanProgress()
        for wrong in [preview + "Bob", preview + " Bob", old + "Bob", old] {
            s.text = wrong
            progress.observe([e], on: s, turn: 1)
        }
        #expect(progress.verified == 0)
        s.text = old + " Bob"
        progress.observe([e], on: s, turn: 2)
        #expect(progress.last == 2 && progress.verified == 1)
        let typed = try #require(PlanProgress.Edit(Step(["do": "type", "text": "!"]), on: s))
        for wrong in [old + " Bob !", old + "! Bob", preview + "!"] {
            s.text = wrong
            progress.observe([typed], on: s, turn: 3)
        }
        #expect(progress.verified == 1)
        s.text = old + " Bob!"
        progress.observe([typed], on: s, turn: 4)
        #expect(progress.last == 4 && progress.verified == 2)
    }

    private final class ChromeForm: Screen {
        let app = "Google Chrome", bundle = "com.google.Chrome", title = "Contact", url = "https://example.test/form"
        let key = 1, isBrowser = true, frame = CGRect.zero
        var rows = [Row(id: 1, kind: .field, label: "Address and search bar", value: "https://example.test/form"),
                    Row(id: 2, kind: .field, label: "Name", web: true),
                    Row(id: 3, kind: .field, label: "Company", web: true),
                    Row(id: 4, kind: .field, label: "City", web: true)]
        var reads: [Int] = []
        func whole(_ row: Row) -> String {
            reads.append(row.id)
            return row.web ? "Unknown" : row.value
        }
        func focused() -> Row? { nil }
        func read() throws {}
        func menuCommands() -> [[String]] { [] }
        func press(_ row: Row) throws { throw Trouble("read only") }
        func set(_ row: Row, _ value: String, add: Bool) throws { throw Trouble("read only") }
        func type(_ text: String) throws { throw Trouble("read only") }
        func key(_ combo: String) throws { throw Trouble("read only") }
        func scroll(_ way: String) throws { throw Trouble("read only") }
        func menu(_ path: [String]) throws { throw Trouble("read only") }
        func window(_ act: String) throws { throw Trouble("read only") }
    }

    /// AX keeps only a prefix in rows. The full text is a separate read.
    private final class LongField: Screen {
        let app = "Notes", bundle = "test.notes", title = "Draft", url = "", key = 1, isBrowser = false, frame = CGRect.zero
        var text = String(repeating: "x", count: AXScreen.most) + "Ada"
        var rows: [Row] { [Row(id: 1, kind: .area, label: "Body", value: String(text.prefix(AXScreen.most)))] }
        func whole(_ row: Row) -> String { text }
        func focused() -> Row? { rows.first }
        func read() throws {}
        func menuCommands() -> [[String]] { [] }
        func press(_ row: Row) throws { throw Trouble("read only") }
        func set(_ row: Row, _ value: String, add: Bool) throws { throw Trouble("read only") }
        func type(_ text: String) throws { throw Trouble("read only") }
        func key(_ combo: String) throws { throw Trouble("read only") }
        func scroll(_ way: String) throws { throw Trouble("read only") }
        func menu(_ path: [String]) throws { throw Trouble("read only") }
        func window(_ act: String) throws { throw Trouble("read only") }
    }
}

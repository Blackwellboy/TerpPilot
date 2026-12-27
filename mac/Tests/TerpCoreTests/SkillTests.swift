import Foundation
import Testing
@testable import TerpCore

private final class SkillApprovals: @unchecked Sendable {
    private let lock = NSLock()
    private var list: [String] = []
    func add(_ q: String) { lock.withLock { list.append(q) } }
    var all: [String] { lock.withLock { list } }
}

private final class SkillMCPProbe: MCPHost, Sendable {
    // The same running server keeps its tool identity between catalog reads.
    private let tool = MCPToolInfo(server: "notes", name: "search", description: "Find notes.", signature: "query*", readOnly: true)
    func catalog() -> [MCPToolInfo] { [tool] }
    func call(_ tool: MCPToolInfo, args: Data) async throws -> String {
        Issue.record("A skill approval was used to dispatch an MCP call")
        throw Trouble("Unexpected dispatch")
    }
}

@Suite struct SkillTests {
    private func makeSkillDir(_ skills: [String: String]) throws -> URL {
        let root = try guideTestParent().appendingPathComponent("terp-skills-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        for (name, content) in skills {
            let dir = root.appendingPathComponent(name, isDirectory: true)
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            try Data(content.utf8).write(to: dir.appendingPathComponent("SKILL.md"))
        }
        return root
    }

    @Test func parsesFrontmatterVariants() {
        let single = SkillIndex.parseFrontmatter("""
        ---
        name: "calendar"
        description: 'Manage events safely.'
        ---
        Body line 1
        """)
        #expect(single.name == "calendar")
        #expect(single.description == "Manage events safely.")
        #expect(single.body.trimmingCharacters(in: .whitespacesAndNewlines) == "Body line 1")

        let folded = SkillIndex.parseFrontmatter("""
        ---
        name: web-search
        description: >
          Search public pages
          without a browser.
        ---
        Use tool X.
        """)
        #expect(folded.name == "web-search")
        #expect(folded.description == "Search public pages without a browser.")

        let literal = SkillIndex.parseFrontmatter("""
        ---
        name: deploy
        description: |
          Line one
          Line two
        ---
        Run ./deploy.sh
        """)
        #expect(literal.name == "deploy")
        #expect(literal.description == "Line one\nLine two")
        #expect(literal.body.trimmingCharacters(in: .whitespacesAndNewlines) == "Run ./deploy.sh")
    }

    @Test func multiRootDiscoveryDedupAndSafetyGuards() throws {
        let root1 = try makeSkillDir([
            "calendar": """
            ---
            name: calendar
            description: Primary calendar helper.
            ---
            Primary calendar body.
            """,
            "huge": String(repeating: "a", count: SkillIndex.maxFileBytes + 1024),
        ])
        let root2 = try makeSkillDir([
            "calendar": """
            ---
            name: Calendar
            description: Ambiguous even with a different case.
            ---
            Secondary calendar body.
            """,
            "notes": """
            ---
            name: notes
            description: Search and save markdown notes.
            ---
            Notes guide body.
            """,
        ])
        let escapedTarget = try guideTestParent().appendingPathComponent("escaped-\(UUID().uuidString).md")
        try Data("SECRET".utf8).write(to: escapedTarget)
        let escapedDir = root2.appendingPathComponent("escaped-skill", isDirectory: true)
        try FileManager.default.createDirectory(at: escapedDir, withIntermediateDirectories: true)
        try FileManager.default.createSymbolicLink(at: escapedDir.appendingPathComponent("SKILL.md"), withDestinationURL: escapedTarget)

        defer {
            try? FileManager.default.removeItem(at: root1)
            try? FileManager.default.removeItem(at: root2)
            try? FileManager.default.removeItem(at: escapedTarget)
        }

        let index = SkillIndex(directories: [root1, root2])
        #expect(index.count == 1)
        #expect(index.search("calendar", limit: 8).isEmpty)
        #expect(throws: Trouble.self) { _ = try index.read(name: "calendar") }
        let single = SkillIndex(directory: root1)
        #expect(single.relevant(for: "Welche Termine stehen im Kalender?", limit: 6).first?.description == "Primary calendar helper.")
        #expect(index.search("notes", limit: 8).map(\.name) == ["notes"])
        #expect(index.relevant(for: "bananenbrot backrezept", limit: 6).isEmpty)

        #expect(throws: Trouble.self) { _ = try index.read(name: "../etc/passwd") }
        #expect(throws: Trouble.self) { _ = try index.read(name: "escaped-skill") }
        #expect(throws: Trouble.self) { _ = try index.read(name: "huge") }
    }

    @Test func aSnapshotNeverReadsAReplacementOrTruncatesTheGuide() throws {
        let dir = try makeSkillDir([
            "calendar": "First version.",
            "long": String(repeating: "é", count: SkillIndex.maxBodyBytes / 2 + 1),
        ])
        defer { try? FileManager.default.removeItem(at: dir) }
        let index = SkillIndex(directory: dir)
        let original = try index.read(name: "calendar")
        #expect(original.body == "First version.")
        #expect(throws: Trouble.self) { _ = try index.read(name: "long") }
        try Data("Second version.".utf8).write(to: dir.appendingPathComponent("calendar/SKILL.md"))
        #expect(throws: Trouble.self) { _ = try index.read(name: "calendar") }
        let updated = try SkillIndex(directory: dir).read(name: "calendar")
        #expect(updated.body == "Second version." && updated.hash != original.hash)
    }

    private let destination = "https model.example (test)"
    private let read = #"{"do":"skill","name":"calendar"}"#
    private let search = #"{"do":"skill","search":"forecast"}"#
    private let fail = #"{"do":"fail","say":"Unavailable."}"#
    private let readGoal = "Read the calendar skill"
    private let searchGoal = "Search local skills for forecast"

    private func guides() throws -> URL {
        try makeSkillDir([
            "calendar": "---\nname: calendar\ndescription: Private calendar metadata.\n---\nPRIVATE_CALENDAR_BODY",
            "SkyLens": "---\nname: SkyLens\ndescription: Private forecast metadata.\n---\nPRIVATE_FORECAST_BODY",
            "WindCard": "---\nname: WindCard\ndescription: Private forecast metadata.\n---\nPRIVATE_WIND_BODY",
        ])
    }

    @Test func onlyDirectSkillRequestsCanAskToShare() async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let index = SkillIndex(directory: dir)
        for step in [search, read] {
            let goal = step == search ? searchGoal : readGoal
            for (request, guest, direct) in [("Check calendar", false, true), (goal, true, true),
                                             (goal, false, false), ("Tell me when the calendar skill is available", false, true)] {
                let (p, b) = pilot(Desk(Fake(form)), [step, fail])
                p.configureSkills(index, destination: destination)
                let approvals = SkillApprovals()
                p.approve = { approvals.add($0); return true }
                let out = await p.run(request, guest: guest, direct: direct)
                #expect(approvals.all.isEmpty)
                #expect(out?.steps.contains("Read a local skill") != true && out?.steps.contains("Searched local skills") != true)
                let text = b.asked.joined(separator: "\n")
                #expect(!text.contains("SkyLens") && !text.contains("WindCard") && !text.contains("PRIVATE_"))
                #expect(!text.contains("Private calendar metadata") && !text.contains("Private forecast metadata"))
            }
        }
    }

    @Test func explicitSiteSearchDoesNotOfferTheLocalIndex() async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let index = SkillIndex(directory: dir)
        for enabled in [false, true] {
            for (goal, site) in [("Search skills on YouTube", "youtube"), ("Please search skills on GitHub", "github")] {
                let desk = Desk(Fake(form)), approvals = SkillApprovals()
                let (p, b) = pilot(desk, [search, fail])
                if enabled { p.configureSkills(index, destination: destination) }
                p.approve = { approvals.add($0); return false }
                let out = await p.run(goal, direct: true)
                let address = try #require(Reflexes.engines[site])
                #expect(out?.status == .done && desk.did == ["go " + address + "skills"])
                #expect(approvals.all.isEmpty && b.asked.isEmpty)
            }
        }
        // A planner completing the second clause has no authority to search guides.
        let desk = Desk(Fake(form)), approvals = SkillApprovals()
        let (p, b) = pilot(desk, [search, fail])
        p.configureSkills(index, destination: destination)
        p.approve = { approvals.add($0); return false }
        _ = await p.run("Search skills on YouTube and tell me what you see", direct: true)
        #expect(desk.did == ["go https://www.youtube.com/results?search_query=skills"])
        #expect(!b.asked.isEmpty && approvals.all.isEmpty)
    }

    @Test(arguments: [false, true]) func completedSiteSearchCanBeFollowedByOneApprovedRead(_ allow: Bool) async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let desk = Desk(Fake(form)), approvals = SkillApprovals()
        let (p, b) = pilot(desk, [read, #"{"do":"answer","say":"Ready."}"#])
        p.configureSkills(SkillIndex(directory: dir), destination: destination)
        p.approve = { question in
            #expect(GermanText.approvalIsSkill && GermanText.approvalRequiresClick)
            approvals.add(question)
            return allow
        }
        let goal = "Search YouTube for skills and read the calendar skill"
        let partial = await p.run(goal, quick: true, direct: true)
        #expect(partial == nil && desk.did.isEmpty && approvals.all.isEmpty && b.asked.isEmpty)
        let out = await p.run(goal, direct: true)
        #expect(desk.did == ["go https://www.youtube.com/results?search_query=skills"])
        let question = try #require(Gate.skillQuestion(names: ["calendar"], destination: destination, contents: true))
        #expect(approvals.all == [question])
        #expect(out?.status == (allow ? .answer : .declined))
        let expected = allow ? [false, true] : [false]
        #expect(b.asked.map { $0.contains("PRIVATE_CALENDAR_BODY") } == expected)
    }

    @Test func quotedGuideNamesStayBoundToTheDirectRead() async throws {
        let dir = try makeSkillDir(["calendar": "PRIVATE_CALENDAR_BODY", "Calendar Skill": "PRIVATE_LOCAL_BODY",
                                    "Travel and Read More": "PRIVATE_TRAVEL_BODY"])
        defer { try? FileManager.default.removeItem(at: dir) }
        for (goal, name, content) in [
            ("Read my local guide ‘Calendar Skill’.", "Calendar Skill", "PRIVATE_LOCAL_BODY"),
            (#"Read the "calendar" skill"#, "calendar", "PRIVATE_CALENDAR_BODY"),
            ("Search YouTube for skills and read the ‘calendar’ skill", "calendar", "PRIVATE_CALENDAR_BODY"),
            ("Search YouTube for travel and read the ‘Travel and Read More’ skill.", "Travel and Read More", "PRIVATE_TRAVEL_BODY"),
            ("Search YouTube for travel and read the 'Travel and Read More' skill.", "Travel and Read More", "PRIVATE_TRAVEL_BODY")
        ] {
            let approvals = SkillApprovals()
            let desk = Desk(Fake(form))
            let step = #"{"do":"skill","name":"\#(name)"}"#
            let (p, b) = pilot(desk, [step, #"{"do":"answer","say":"Ready."}"#])
            p.configureSkills(SkillIndex(directory: dir), destination: destination)
            p.approve = { approvals.add($0); return true }
            let result = await p.run(goal, direct: true)
            let question = try #require(Gate.skillQuestion(names: [name], destination: destination, contents: true))
            #expect(result?.status == .answer)
            #expect(approvals.all == [question])
            #expect(b.asked.map { $0.contains(content) } == [false, true])
            #expect(desk.did.count == (goal.hasPrefix("Search") ? 1 : 0))
            if name == "Travel and Read More" {
                #expect(desk.did == ["go https://www.youtube.com/results?search_query=travel"])
            }
        }
    }

    @Test func quotedNamesKeepInternalVerbsAndLeaveFollowingCommandsAlone() {
        for (left, right) in [("'", "'"), ("‘", "’"), ("\"", "\""), ("“", "”"), ("„", "“"), ("«", "»")] {
            let read = "read the \(left)Travel and Read More\(right) skill"
            let first = "Search YouTube for travel"
            #expect(Reflexes.parts("\(first) and \(read) then open Mail") == [first, read, "open Mail"])
        }
        for query in ["O'Neil's books", "O’Neil’s books", "writers' stories", "don't stop",
                      "'O'Neil's Travel and Read More'", "‘Don’t Stop and Read More’",
                      "'James' travels and read the calendar skill and tell me more'",
                      "‘James’ travels and read the calendar skill and tell me more’"] {
            let first = "Search YouTube for \(query)"
            let read = "read the 'Travel and Read More' skill"
            #expect(Reflexes.parts("\(first) and \(read)") == [first, read])
        }
        #expect(Reflexes.parts("Search for 'Books' and read authors' stories") == ["Search for 'Books'", "read authors' stories"])
        #expect(Reflexes.parts("Read the ‘Books’ skill then open James’ notes") == ["Read the ‘Books’ skill", "open James’ notes"])
    }

    @Test func inchMarksCannotBorrowAnAuthorsOpeningQuote() {
        for query in [#"'Unbox and play on a 27" monitor' by "Dell""#,
                      #"‘Unbox and play on a 27" monitor’ by "Dell""#,
                      #"'Unbox and play on a 27.5" monitor' by "Dell""#,
                      #""Unbox and play in 2026" by 'Dell'"#] {
            let search = "Search YouTube for \(query)"
            #expect(Reflexes.parts(search) == [search])
            #expect(Reflexes.parts(search + " then open Mail") == [search, "open Mail"])
        }
    }

    @Test func paddingInsideQuotesDoesNotTurnTitlesIntoCommands() {
        for title in ["' Come and Play'", "'Come and Play '", "'  Come and Play  '", "‘ Come and Play ’",
                      "'\tO'Neil's Come and Play\t'", "' James' travels and read the calendar skill and tell me more '"] {
            let query = "Search YouTube for \(title)"
            #expect(Reflexes.parts(query) == [query])
            #expect(Reflexes.parts("\(query), then open Mail") == [query, "open Mail"])
            let read = "read the 'Travel and Read More' skill"
            #expect(Reflexes.parts("\(query) and \(read)") == [query, read])
        }
        let second = "read the article ' Travel and Read More '"
        for first in ["Search for 'Books' hardcover", "Search for ' James' travels and read the calendar skill and tell me more '"] {
            #expect(Reflexes.parts("\(first) and \(second), then open Mail") == [first, second, "open Mail"])
        }
    }

    @Test func laterPossessivesCannotStretchAQuotedSearch() async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        for (left, right) in [("‘", "’"), ("'", "'")] {
            let query = "Search YouTube for \(left)Books\(right) by Alice"
            let last = "open James\(right) Notes"
            let goal = "\(query) and read the calendar skill then \(last)"
            #expect(Reflexes.parts(goal) == [query, "read the calendar skill", last])
            let edition = "Search YouTube for \(left)Books\(right) hardcover"
            #expect(Reflexes.parts("\(edition) and read Chris\(right) book then \(last)") == [edition, "read Chris\(right) book", last])
            let title = "Search YouTube for \(left)James\(right) books and read the calendar skill and tell me more\(right)"
            #expect(Reflexes.parts("\(title) then \(last)") == [title, last])
            let attributed = "Search YouTube for \(left)James\(right) travels and read the calendar skill and take notes\(right) by Alice"
            #expect(Reflexes.parts("\(attributed) then \(last)") == [attributed, last])
            let quoted = "Search YouTube for \(left)travel and read the calendar skill and tell me more!\(right)"
            #expect(Reflexes.parts("\(quoted), then \(last)") == [quoted, last])

            let desk = Desk(Fake(form)), approvals = SkillApprovals()
            let (p, b) = pilot(desk, [read, fail])
            p.configureSkills(SkillIndex(directory: dir), destination: destination)
            p.approve = { approvals.add($0); return false }
            let result = await p.run(goal, direct: true)
            let question = try #require(Gate.skillQuestion(names: ["calendar"], destination: destination, contents: true))
            #expect(result?.status == .declined && approvals.all == [question])
            try #require(desk.did.count == 1)
            #expect(desk.did[0].hasPrefix("go https://www.youtube.com/results?search_query="))
            #expect(!desk.did[0].lowercased().contains("calendar"))
            #expect(!b.asked.contains { $0.contains("PRIVATE_") })
        }
    }

    @Test func queriesTitlesAndOtherGuidesCannotAuthorizeASkillStep() async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let index = SkillIndex(directory: dir)
        let mixed = "Search YouTube for skills and read the calendar skill"
        for (goal, step) in [
            ("Search YouTube for how to read the calendar skill", read),
            ("Search YouTube for “skills and read the calendar skill” and summarize it", read),
            ("Search YouTube for ‘travel and read the calendar skill and tell me more’ and summarize it", read),
            ("Search YouTube for 'travel and read the calendar skill and tell me more' and summarize it", read),
            ("Search YouTube for ' travel and read the calendar skill and tell me more ', then summarize it", read),
            ("Search YouTube for ‘James’ travels and read the calendar skill and tell me more’ and summarize it", read),
            ("Search YouTube for travel and read the ‘Travel and Read More’ skill.", read),
            ("Search skills on YouTube and read the article “The calendar skill”", read),
            ("Read the article “How to use the calendar skill”", read),
            ("Read my local guide ‘SkyLens’.", read),
            ("Read my local guide ‘calendar’.", search),
            ("Read the article ‘Calendar Skill’.", read),
            (mixed, search),
            (mixed, #"{"do":"skill","name":"SkyLens"}"#)
        ] {
            let approvals = SkillApprovals()
            let (p, b) = pilot(Desk(Fake(form)), [step, fail])
            p.configureSkills(index, destination: destination)
            p.approve = { approvals.add($0); return true }
            _ = await p.run(goal, direct: true)
            #expect(approvals.all.isEmpty, "\(goal)")
            #expect(!b.asked.contains { $0.contains("PRIVATE_") || $0.contains("WindCard") })
        }
    }

    @Test func localSkillSearchCannotBecomeABrowserSearch() async throws {
        let screen = Fake(form), desk = Desk(screen)
        let (p, b) = pilot(desk, [#"{"do":"go","url":"https://example.com"}"#, fail])
        let partial = await p.run(searchGoal, quick: true, direct: true)
        #expect(partial == nil && b.asked.isEmpty && screen.did.isEmpty)
        let off = await p.run(searchGoal, direct: true)
        #expect(off?.status == .ask && b.asked.isEmpty && screen.did.isEmpty)
        for local in ["Search local skills for calendar", "Search local skills for calendar on YouTube", "Search skills on my Mac"] {
            let result = await p.run(local, direct: true)
            #expect(result?.status == .ask && b.asked.isEmpty && desk.did.isEmpty)
        }
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        p.configureSkills(SkillIndex(directory: dir), destination: destination)
        let out = await p.run(searchGoal, direct: true)
        #expect(out?.status == .fail && screen.did.isEmpty && desk.did.isEmpty)
        #expect(b.asked.count == 2 && !b.asked.contains { $0.contains("PRIVATE_") })
    }

    @Test(arguments: [false, true]) func nearbyPlannerSeesTheWholeWindowAfterOneDisclosure(_ changed: Bool) async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let look = #"{"do":"look"}"#
        let b = Close([changed ? search : read, look, look, #"{"do":"answer","say":"Ready."}"#])
        let screen = Fake(form + (10...90).map { Row(id: $0, kind: .button, label: "Additional control \($0)") })
        screen.onRead = { s in
            if changed && b.b.asked.count == 2 && s.row(91) == nil {
                s.rows.append(Row(id: 91, kind: .button, label: "Just appeared"))
            }
        }
        let p = Pilot(desktop: Desk(screen), services: nil, planner: { b }, thinker: { _ in b })
        p.configureSkills(SkillIndex(directory: dir), destination: destination)
        p.approve = { _ in true }
        let out = await p.run(changed ? searchGoal : readGoal, direct: true)
        #expect(out?.status == .answer)
        try #require(b.b.asked.count == 4)
        let privateText = changed ? "SkyLens" : "PRIVATE_CALENDAR_BODY"
        #expect(b.b.asked.map { $0.contains(privateText) } == [false, true, false, false])
        let after = b.b.asked[2]
        #expect(after.contains("Controls:") && after.contains("Save draft") && after.contains("Additional control 90"))
        #expect(after.contains("Just appeared") == changed)
        #expect(b.b.asked[3].contains("(exactly as before)"))
    }

    @Test func everyDisclosureNeedsAClickAndAFreshTurn() async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let index = SkillIndex(directory: dir)
        for (goal, step, names, summary) in [
            (searchGoal, search, ["SkyLens", "WindCard"], "Searched local skills"),
            (readGoal, read, ["calendar"], "Read a local skill"),
        ] {
            let contents = step == read
            let question = try #require(Gate.skillQuestion(names: names, destination: destination, contents: contents))
            let screen = Fake(form), approvals = SkillApprovals()
            let stale = [step, #"{"do":"click","id":3}"#, #"{"do":"answer","say":"Stale."}"#].joined(separator: "\n")
            let (p, b) = pilot(Desk(screen), [stale, #"{"do":"answer","say":"Fresh."}"#, step, fail])
            p.configureSkills(index, destination: destination)
            p.approve = { q in
                #expect(GermanText.approvalIsSkill && GermanText.approvalRequiresClick)
                approvals.add(q)
                return approvals.all.count == 1
            }
            let out = await p.run(goal, direct: true)
            #expect(approvals.all == [question])
            #expect(out?.status == .answer && out?.say == "Fresh.")
            #expect(out?.steps == [summary] && screen.did.isEmpty)
            #expect(out?.kept == summary + ".")
            #expect(b.asked.count == 2)
            let first = try #require(b.asked.first)
            let next = try #require(b.asked.last)
            #expect(!first.contains("SkyLens") && !first.contains("WindCard") && !first.contains("PRIVATE_"))
            for prompt in [first, next] {
                #expect(!prompt.contains("Private calendar metadata") && !prompt.contains("Private forecast metadata"))
                #expect(!prompt.contains("PRIVATE_FORECAST_BODY") && !prompt.contains("PRIVATE_WIND_BODY"))
                #expect(!prompt.contains(dir.path))
            }
            #expect(next.contains("PRIVATE_CALENDAR_BODY") == contents)
            #expect(next.contains("SkyLens") == !contents && next.contains("WindCard") == !contents)

            // Same pilot, same files, same destination. The previous Yes bought just one disclosure.
            let denied = await p.run(goal, direct: true)
            #expect(denied?.status == .declined && approvals.all == [question, question])
            #expect(b.asked.count == 3)
            let again = try #require(b.asked.last)
            #expect(!again.contains("PRIVATE_") && !again.contains("SkyLens") && !again.contains("WindCard"))
            #expect(!GermanText.approvalIsSkill && !GermanText.approvalRequiresClick)
        }
    }

    @Test(arguments: ["stop", "disabled", "destination", "file"])
    func changesWhileTheQuestionIsOpenBlockDelivery(_ change: String) async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let index = SkillIndex(directory: dir), approvals = SkillApprovals()
        let (p, b) = pilot(Desk(Fake(form)), [read, fail])
        p.configureSkills(index, destination: destination)
        p.approve = { [weak p] question in
            approvals.add(question)
            switch change {
            case "stop": p?.halt()
            case "disabled": p?.configureSkills(nil, destination: "")
            case "destination": p?.configureSkills(index, destination: "Another model")
            default:
                do { try Data("PRIVATE_REPLACEMENT".utf8).write(to: dir.appendingPathComponent("calendar/SKILL.md")) }
                catch { Issue.record("Could not change the test guide: \(error)") }
            }
            return true
        }
        let out = await p.run(readGoal, direct: true)
        #expect(approvals.all.count == 1)
        if change == "stop" { #expect(out?.status == .stopped) }
        #expect(!b.asked.contains { $0.contains("PRIVATE_") })
        #expect(out?.say.contains("PRIVATE_") != true && out?.steps.contains("Read a local skill") != true)
    }

    @Test(arguments: ["revoke", "stop", "replace"])
    func changesAfterTheClickBeforeDispatch(_ change: String) async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let (p, b) = pilot(Desk(Fake(form)), [read, fail])
        p.configureSkills(SkillIndex(directory: dir), destination: destination)
        let events = SkillApprovals()
        p.approve = { _ in events.add("click"); return true }
        p.emit = { [weak p] event in
            switch event {
            case .step("Read a local skill", true, _):
                events.add("step")
                if change == "revoke" { p?.configureSkills(nil, destination: "") }
            case .thinking where events.all.last == "step":
                events.add("dispatch")
                if change == "stop" { p?.halt() }
                if change == "replace" {
                    do { try Data("PRIVATE_REPLACEMENT".utf8).write(to: dir.appendingPathComponent("calendar/SKILL.md"), options: .atomic) }
                    catch { Issue.record("Could not replace the test guide: \(error)") }
                }
            default: break
            }
        }
        let out = await p.run(readGoal, direct: true)
        #expect(events.all == (change == "revoke" ? ["click", "step"] : ["click", "step", "dispatch"]))
        #expect(out?.status == (change == "replace" ? .error : .stopped))
        #expect(b.asked.count == 1 && b.lines.count == 1)
        #expect(!b.asked.contains { $0.contains("PRIVATE_") })
        #expect(out?.say.contains("PRIVATE_") == false && out?.kept?.contains("PRIVATE_") != true)
    }

    @Test func oneGuideCannotApproveAnotherGuideOrATool() async throws {
        let dir = try guides()
        defer { try? FileManager.default.removeItem(at: dir) }
        let index = SkillIndex(directory: dir)
        let tool = #"{"do":"mcp","server":"notes","tool":"search","args":{"query":"guide"}}"#
        let other = #"{"do":"skill","name":"SkyLens"}"#
        for second in [other, tool] {
            let (p, b) = pilot(Desk(Fake(form)), [read + "\n" + tool, #"{"do":"look"}"#, second + "\n" + tool, fail])
            p.mcp = SkillMCPProbe()
            p.configureSkills(index, destination: destination)
            let approvals = SkillApprovals()
            p.approve = { question in
                approvals.add(question)
                #expect(GermanText.approvalRequiresClick)
                #expect(GermanText.approvalIsSkill == (approvals.all.count == 1 || second == other))
                return approvals.all.count == 1
            }
            let out = await p.run("Read the calendar skill and the SkyLens skill", direct: true)
            #expect(out?.status == .declined && approvals.all.count == 2)
            #expect(approvals.all.last?.contains(second == other ? "SkyLens" : "notes.search") == true)
            #expect(b.asked.map { $0.contains("PRIVATE_CALENDAR_BODY") } == [false, true, false])
            #expect(!b.asked.contains { $0.contains("PRIVATE_FORECAST_BODY") })
            #expect(out?.kept == "Read a local skill." && out?.say.contains("PRIVATE_") == false)
        }
    }

    @Test func questionsNameOnlyTheReviewedScopeAndDestination() throws {
        #expect(Step(["do": "skill", "name": "calendar"]).told(nil) == "Read a local skill")
        #expect(Step(["do": "skill", "search": "mail"]).told(nil) == "Searched local skills")
        for contents in [false, true] {
            let names = contents ? ["calendar"] : ["calendar", "weather"]
            let question = try #require(Gate.skillQuestion(names: names, destination: destination, contents: contents))
            #expect(question.contains(destination) && question.contains(contents ? "full instructions" : "only these local skill names"))
            #expect(question.contains(contents ? "“calendar”" : "“calendar”, “weather”"))
            let german = try #require(GermanText.caption(question, source: .skill, repeated: false, language: .de))
            #expect(german.contains(destination) && german.contains(contents ? "vollständigen Anweisungen" : "Skill-Namen"))
            #expect(german.contains(contents ? "„calendar“" : "„calendar“, „weather“"))
        }
        for names in [[], ["calendar", "Calendar"], ["a", "b", "c", "d"], ["bad\nname"], [String(repeating: "é", count: 41)]] {
            #expect(Gate.skillQuestion(names: names, destination: destination, contents: false) == nil)
        }
        #expect(Gate.skillQuestion(names: ["calendar", "weather"], destination: destination, contents: true) == nil)
        for invalid in ["", "https://example.com/path?secret=1", "test\nanother", "sk-private"] {
            #expect(Gate.skillQuestion(names: ["calendar"], destination: invalid, contents: true) == nil)
        }
    }
}

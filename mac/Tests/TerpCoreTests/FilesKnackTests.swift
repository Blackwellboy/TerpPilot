import Foundation
import Testing
@testable import TerpCore

/// A home folder of its own, with a Trash beside it. Nothing of the real Mac is touched.
private final class FilesDesk: Services, @unchecked Sendable {
    let root: URL, home: URL, bin: URL, store = temporary()
    var front = "com.apple.finder", picked: [String] = [], opened: [String] = [], shown: [String] = [], clip = "", window = "", clock = Date(), odd: Set<String> = [], ages: [String: Date] = [:]
    var disks: [(name: String, path: String)] = [], stays = false, backs: [() throws -> Void] = [], asks = 0
    init() throws {
        root = FileManager.default.temporaryDirectory.appendingPathComponent("terp-files-\(UUID().uuidString)").resolvingSymlinksInPath()
        home = root.appendingPathComponent("ada"); bin = root.appendingPathComponent("bin")
        for d in ["ada/Desktop", "ada/Downloads", "ada/Documents", "bin"] { try FileManager.default.createDirectory(at: root.appendingPathComponent(d), withIntermediateDirectories: true) }
        window = home.path + "/Documents"
    }
    deinit { try? FileManager.default.removeItem(at: root) }
    @discardableResult func file(_ p: String, _ text: String = "hello", ago: Double = 0) throws -> String {
        let u = home.appendingPathComponent(p)
        try FileManager.default.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true)
        try Data(text.utf8).write(to: u); ages[u.path] = clock.addingTimeInterval(-ago)
        return u.path
    }
    func has(_ p: String) -> Bool { FilesKnack.exists(home.appendingPathComponent(p).path) }
    func text(_ p: String) -> String? { try? String(contentsOf: home.appendingPathComponent(p), encoding: .utf8) }
    lazy var knack = FilesKnack(hand: FilesHand(
        home: home, downloads: home.appendingPathComponent("Downloads"), now: { [unowned self] in clock }, pause: 0.01, front: { [unowned self] in front },
        selected: { [unowned self] _ in asks += 1; return picked }, place: { [unowned self] _ in window }, open: { [unowned self] in opened.append(($0 as NSString).lastPathComponent); return true },
        reveal: { [unowned self] in shown.append(($0 as NSString).lastPathComponent) }, package: { $0.hasSuffix(".app") || $0.hasSuffix(".pages") }, odd: { [unowned self] in odd.contains(($0 as NSString).lastPathComponent) },
        added: { [unowned self] in ages[$0] }, shots: { nil }, isShot: { _ in false },
        trash: { [unowned self] p in if stays { throw Trouble("no") }; let to = bin.path + "/" + UUID().uuidString; try FileManager.default.moveItem(atPath: p, toPath: to); return to },
        untrash: { try FileManager.default.moveItem(atPath: $0, toPath: $1) }, clip: { [unowned self] in clip = $0; return true }, disks: { [unowned self] in disks },
        eject: { [unowned self] p in if stays { throw Trouble("busy") }; disks.removeAll { $0.path == p } }, zip: { all, to, _ in try Data("zip of \(all.count)".utf8).write(to: URL(fileURLWithPath: to)) }))
    var moment: Moment { Moment(store: store, keep: { [unowned self] in backs.append($0) }) }
    var origins: [Bool] = [], served: [String] = []
    func ready(_ step: Step, _ screen: Screen?, heard: Bool) throws -> Step {
        origins.append(heard)
        return try knack.ready(step, moment, heard: heard)
    }
    func serve(_ step: Step, _ screen: Screen?) throws -> String {
        served.append(step.string("act") ?? "")
        return try knack.serve(step, moment)
    }
    func facts() -> String { "" }
    /// As it goes in the program: understood, asked, done.
    @discardableResult func say(_ t: String) throws -> String {
        guard let raw = knack.asked(Reflexes.plain(t), t) else { throw Trouble("not understood") }
        let step = try knack.ready(Step(raw), moment, heard: true)
        _ = knack.question(step, spoken: t)
        return try knack.serve(step, moment)
    }
    func undo() throws { let all = backs.reversed(); backs = []; for b in all { try b() } }
}
private func files(_ t: String) -> [String: String]? { var s = FilesKnack().asked(Reflexes.plain(t), t); s?["do"] = nil; return s }

@Suite struct FilesCounting {
    private func step(_ where_: String) -> Step { Step(["do": "files", "act": "count", "where": where_]) }

    @Test(arguments: [
        ("How many files are on my desktop?", "desktop"), ("count the files on my desktop", "desktop"),
        ("how many files and folders do I have in my downloads folder", "downloads"),
        ("Can you tell me how many folders and files I have in Documents?", "documents"),
        ("Could you count the folders in my downloads folder please?", "downloads"),
    ]) func understood(_ t: String, _ where_: String) { #expect(files(t) == ["act": "count", "where": where_]) }

    @Test(arguments: [
        "Tell me how many files I have in Downloads/folder", "Tell me how many folders I have in ../Documents",
        "Tell me how many folders are on my desktop and open the first", "Don't tell me how many files are in Music",
        "how many PDFs are on my desktop", "how many files from yesterday are on my desktop", "how many files are in this folder",
        "how many files are on my desktop and delete them", "count the files on my desktop if there are any", "do not count the files on my desktop",
        "how many files are in the documents folder on this page", "how many files are in my downloads folder in my browser", "how many files are on my screen",
        "count the files in /home", "count files in Downloads/folder", "count files in ../Documents", "count files in .Music",
        "count files in ~/Pictures", "count files in Downloads\\folder", "count files in Downloads:folder",
    ]) func leftAlone(_ t: String) { #expect(files(t) == nil) }

    @Test(arguments: ["How many files do I have on my desktop?",
                      "Can you tell me how many files and folders I have on my desktop?",
                      "Tell me how many files are on my desktop", "How many files I have on my desktop?",
                      "How many folders are on my desktop?"])
    func aConversationalCountStillNeedsTheWholeQuestion(_ question: String) async throws {
        let d = try FilesDesk(), desk = Desk(Fake(form))
        try d.file("Desktop/one")
        try d.file("Desktop/Two/nested")
        try d.file("Desktop/.private/inside")
        let (p, brain) = pilot(desk, [], d)
        #expect(!Reflexes.shaped(question))
        let early = await p.run(question, quick: true)
        #expect(early == nil && d.origins.isEmpty && d.served.isEmpty)
        let answer = try #require(await p.run(question))
        #expect(answer.status == .done && answer.say == "There is 1 file and 1 folder on your desktop, hidden ones not counted.")
        #expect(answer.folderCount == nil) // No direct, interactive request.
        #expect(answer.kept == "Counted the files." && d.origins == [true] && d.served == ["count"])
        #expect(brain.asked.isEmpty && desk.did.isEmpty && d.opened.isEmpty)
    }

    @Test func onlyTheSettledQuestionReadsTheFolder() async throws {
        let d = try FilesDesk(), question = "How many files are on my desktop?"
        try d.file("Desktop/one")
        let (p, brain) = pilot(Desk(Fake([])), [], d)
        #expect(!Reflexes.shaped(question))
        let preview = await p.run(question, quick: true, direct: true)
        #expect(preview == nil && d.origins.isEmpty && d.served.isEmpty)
        let answer = await p.run(question, direct: true)
        #expect(answer?.status == .done && brain.asked.isEmpty && d.origins == [true] && d.served == ["count"])
        #expect(answer?.say == "There is 1 file and 0 folders on your desktop, hidden ones not counted.")
        #expect(answer?.kept == "Counted the files.")
        #expect(answer?.folderCount == FolderCount(files: 1, folders: 0, place: "desktop"))
    }

    @Test func theReadoutIsLimitedToNonnegativeTotalsAndBuiltInFolders() {
        #expect(FolderCount(files: 1, folders: 2, place: "desktop")?.totals == "1 file  ·  2 folders")
        #expect(FolderCount(files: 0, folders: 1, place: "downloads")?.totals == "0 files  ·  1 folder")
        #expect(FolderCount(files: 0, folders: 1, place: "/private/notes") == nil)
        #expect(FolderCount(files: -1, folders: 1, place: "desktop") == nil)
        #expect(FolderCount(files: 1, folders: -1, place: "desktop") == nil)
    }

    @Test func aDirectCountCarriesOnlyTotalsAndCannotSurviveAFailedRecount() async throws {
        let d = try FilesDesk(), question = "Could you count the folders in my Downloads folder please?"
        try d.file("Downloads/private-name.pdf")
        try d.file("Downloads/private-bundle.pages/inside")
        try d.file("Downloads/private-folder/nested")
        try d.file("Downloads/.private-hidden")
        let (p, brain) = pilot(Desk(Fake(form)), [], d)
        let count = try #require(await p.run(question, direct: true))
        #expect(count.status == .done && count.folderCount == FolderCount(files: 2, folders: 1, place: "downloads"))
        #expect(count.say == "There are 2 files and 1 folder in your downloads folder, hidden ones not counted.")
        #expect(count.kept == "Counted the files." && count.steps == ["Counted the files"] && count.localSpeechOnly)
        #expect(!String(describing: count).contains("private-") && !String(describing: count).contains(d.home.path))

        var hand = try #require(d.knack.own)
        hand.countValues = { _, _ in throw CocoaError(.fileReadNoPermission) }
        d.knack = FilesKnack(hand: hand)
        let denied = try #require(await p.run(question, direct: true))
        #expect(denied.status == .fail && denied.folderCount == nil)
        #expect(!denied.say.contains("private-") && !denied.say.contains(d.home.path))
        #expect(brain.asked.isEmpty && d.served == ["count", "count"] && d.opened.isEmpty && d.clip.isEmpty)
    }

    @Test func neitherARoutineNorAGuestCanOfferTheCountForDisplay() async throws {
        let d = try FilesDesk(), goal = "Count files in Downloads"
        try d.file("Downloads/private-name.pdf")
        let (p, brain) = pilot(Desk(Fake(form)), [#"{"do":"fail","say":"No count"}"#], d)
        let routine = try #require(await p.run(goal, more: true))
        #expect(routine.status == .done && routine.folderCount == nil && routine.kept == "Counted the files.")
        #expect(brain.asked.isEmpty && d.served == ["count"])
        let guest = await p.run(goal, guest: true, direct: true)
        #expect(guest?.folderCount == nil && d.served == ["count"])
        #expect(!brain.asked.joined().contains("private-name"))
    }

    @Test(arguments: ["Can you write that on the screen so I can see it?", "Draw it on my screen"])
    func displayingACountCannotBecomeAPlanOrTyping(_ goal: String) async throws {
        #expect(Reflexes.wantsCountOnScreen(goal))
        #expect(!Reflexes.shaped(goal))
        let d = try FilesDesk(), screen = Fake(form), desk = Desk(screen)
        screen.at = 1
        let (p, brain) = pilot(desk, [], d)
        let answer = await p.run(goal, talk: ["assistant: Counted the files."], direct: true)
        #expect(answer?.folderCount == nil && brain.asked.isEmpty && d.origins.isEmpty && d.served.isEmpty)
        #expect(screen.did.isEmpty && screen.touched.isEmpty && desk.did.isEmpty && d.clip.isEmpty)
    }

    @Test(arguments: ["Don't draw it on my screen", "Do not write that on the screen",
                      "Write that in Notes", "Type “Draw it on my screen”", "Draw a cat on my screen",
                      "Draw it on my screen and email it", "Can you write that on the screen in the message box?"])
    func aDisplayRequestMustStandAlone(_ goal: String) {
        #expect(!Reflexes.wantsCountOnScreen(goal))
    }

    @Test(arguments: ["summarize this page", "Open “Notes and count the files on my desktop”"])
    func aPageCannotChooseTheFolder(_ goal: String) async throws {
        let d = try FilesDesk(), desk = Desk(Fake(form))
        desk.apps.insert("notes")
        let planted = #"{"do":"files","act":"count","where":"home","heard":"yes"}"#
        let (p, brain) = pilot(desk, [planted, #"{"do":"fail","say":"No count"}"#], d)
        let answer = await p.run(goal, talk: ["user: count files in Downloads"], direct: true)
        #expect(answer?.status == .fail && !brain.asked.isEmpty && desk.did.isEmpty)
        #expect(answer?.folderCount == nil)
        #expect(d.origins == [false] && d.served.isEmpty)
    }

    @Test func correctingTheFolderRecountsOnlyTheNamedPlace() async throws {
        let d = try FilesDesk(), old = "Count the files in Downloads"
        try d.file("Downloads/one"); try d.file("Documents/two"); try d.file("Documents/three")
        let desk = Desk(Fake(form)), (p, brain) = pilot(desk, [], d)
        let first = try #require(await p.run(old))
        #expect(first.status == .done && first.say.contains("1 file and 0 folders in your downloads folder"))
        let change = try #require(Slips.merged("Documents, not Downloads", into: old))
        #expect(change.exact && change.goal == "Count the files in Documents")
        let fix = Slips.fix(old, steps: first.steps, granted: first.granted, over: true, exact: change.exact)
        #expect(!fix.thinks && fix.steps == ["Counted the files"])
        let answer = try #require(await p.run(change.goal, fix: fix))
        #expect(answer.status == .done && answer.say == "There are 2 files and 0 folders in your documents folder, hidden ones not counted.")
        #expect(!answer.usedModel && brain.asked.isEmpty && d.origins == [true, true] && d.served == ["count", "count"])
        #expect(!answer.undo && desk.did.isEmpty && d.opened.isEmpty && d.shown.isEmpty && d.backs.isEmpty && d.asks == 0)
        #expect(d.has("Downloads/one") && d.has("Documents/two") && d.has("Documents/three"))
        #expect(Slips.fix(old, steps: first.steps, granted: [], over: true, exact: false).thinks)
        #expect(Slips.fix(old, steps: first.steps, granted: ["Move to Trash"], over: true, exact: true).thinks)
        #expect(Slips.fix(old, steps: ["Made a folder"], granted: [], over: true, exact: true, before: fix).thinks)
    }

    @Test func aStandaloneCountCanBeReplacedByAnotherRequest() async throws {
        let d = try FilesDesk(), desk = Desk(Fake(form)), old = "Count files in Downloads"
        let (p, brain) = pilot(desk, [], d)
        let first = try #require(await p.run(old))
        let edit = try #require(Slips.merged("No, open Calculator", into: old))
        let fix = Slips.fix(old, steps: first.steps, granted: first.granted, over: true, exact: edit.exact)
        let result = await p.run(edit.goal, more: true, fix: fix)
        #expect(edit.exact && result?.status == .done && desk.did == ["open calculator"])
        #expect(brain.asked.isEmpty && d.served == ["count"] && d.origins == [true])
    }

    @Test(arguments: ["Open Notes", "Launch Notes"], ["count the files on my desktop", "how many files and folders are in my desktop folder?"])
    func countAtTheEndRunsLocallyAfterTheAppOpens(_ open: String, _ count: String) async throws {
        let d = try FilesDesk(), desk = Desk(Fake([])), goal = open + " and " + count
        desk.apps.insert("notes")
        try d.file("Desktop/one")
        let (p, brain) = pilot(desk, [], d)
        #expect(Reflexes.parts(goal) == [open, count])
        let preview = await p.run(goal, quick: true)
        #expect(preview == nil && desk.did.isEmpty && d.origins.isEmpty)
        let answer = try #require(await p.run(goal, direct: true))
        #expect(answer.status == .done && answer.say == "There is 1 file and 0 folders on your desktop, hidden ones not counted.")
        #expect(answer.folderCount == nil)
        #expect(answer.steps == ["Opened Notes", "Counted the files"] && desk.did == ["open notes"])
        #expect(!answer.usedModel && brain.asked.isEmpty && d.origins == [true] && d.served == ["count"])
    }

    @Test(arguments: ["Open Notes. Would you tell me how many folders I have in Downloads?",
                      "Open Notes and will you tell me how many folders I have in Downloads?"])
    func aPoliteCountAfterNavigationStaysLocal(_ goal: String) async throws {
        let d = try FilesDesk(), desk = Desk(Fake([]))
        desk.apps.insert("notes")
        try d.file("Downloads/One/inside")
        let (p, brain) = pilot(desk, [], d)
        let answer = try #require(await p.run(goal))
        #expect(answer.status == .done && answer.say.contains("0 files and 1 folder in your downloads folder"))
        #expect(answer.steps == ["Opened Notes", "Counted the files"] && desk.did == ["open notes"])
        #expect(!answer.usedModel && brain.asked.isEmpty && d.origins == [true] && d.served == ["count"])
    }

    @Test(arguments: ["Close Music", "Open Notes"])
    func changingOnlyTheFolderNeverRepeatsAnAppAction(_ command: String) async throws {
        let d = try FilesDesk(), desk = Desk(Fake(form)), old = command + " and count files in Downloads"
        desk.apps.insert("notes")
        try d.file("Documents/visible"); try d.file("Documents/.hidden")
        let (p, brain) = pilot(desk, [], d)
        let first = try #require(await p.run(old))
        let once = command == "Close Music" ? ["quit music"] : ["open notes"]
        #expect(first.status == .done && desk.did == once && first.say.contains("0 files and 0 folders in your downloads folder"))
        let change = try #require(Slips.merged("Documents, not Downloads", into: old))
        let fix = Slips.fix(old, steps: first.steps, granted: first.granted, over: true, exact: change.exact)
        let answer = try #require(await p.run(change.goal, more: true, fix: fix))
        #expect(answer.steps == ["Counted the files"] && answer.say == "There is 1 file and 0 folders in your documents folder, hidden ones not counted.")
        #expect(answer.status == .done && !answer.usedModel && brain.asked.isEmpty && desk.did == once)
        #expect(d.served == ["count", "count"] && d.origins == [true, true] && d.asks == 0)
    }

    @Test func aCountCorrectionCannotSubstituteAnotherAction() async throws {
        let d = try FilesDesk(), desk = Desk(Fake(form)), old = "Launch Notes and count files in Downloads"
        desk.apps.insert("notes")
        let (p, brain) = pilot(desk, [], d)
        let first = try #require(await p.run(old))
        let edit = try #require(Slips.merged("Calculator, not Notes", into: old))
        let fix = Slips.fix(old, steps: first.steps, granted: first.granted, over: true, exact: edit.exact)
        for changed in [edit.goal, "Close Music and count files in Documents", "Launch Notes and count files in /home", "Launch Notes and delete them"] {
            let result = await p.run(changed, more: true, fix: fix)
            #expect(result?.status == .ask && result?.steps.isEmpty == true)
        }
        #expect(brain.asked.isEmpty && desk.did == ["open notes"] && d.origins == [true] && d.served == ["count"])
    }

    @Test(arguments: [
        ("Uploaded", "Uploaded"),
        ("“Invoices for '26 are ready and read the students' grades”", "Invoices for '26 are ready and read the students' grades"),
        ("“Uploaded and open Notes”", "Uploaded and open Notes"),
        (#""Uploaded, then count files in Documents""#, "Uploaded, then count files in Documents"),
        (#""She said “Uploaded and open Notes” today""#, "She said “Uploaded and open Notes” today"),
        (#"“She said "Uploaded and open Notes" today”"#, #"She said "Uploaded and open Notes" today"#),
        (#""She said “Uploaded” and open Music""#, "She said “Uploaded” and open Music"),
        (#"“She said "Uploaded" and open Music”"#, #"She said "Uploaded" and open Music"#),
    ])
    func trailingConditionWaitsBeforeOpeningOrCounting(_ trigger: (String, String)) async throws {
        let d = try FilesDesk(), screen = Fake(form), desk = Desk(screen)
        desk.apps.insert("notes")
        let (p, brain) = pilot(desk, [], d), goal = "Open Notes and count files in Downloads"
        var watches: [Watch] = []
        p.emit = { if case .watch(let w) = $0 { watches.append(w) } }
        let waiting = await p.run(goal + " when it says " + trigger.0)
        #expect(waiting?.status == .done && watches.count == 1)
        let watch = try #require(watches.first)
        let deferred = try #require(watch.goal)
        #expect(watch.until == .shows(trigger.1) && deferred == goal && watch.look() == .nothing)
        if trigger.1 != "Uploaded" {
            screen.rows.append(Row(id: 5, kind: .text, label: trigger.1.hasPrefix("She said") ? "She said Uploaded" : "Uploaded"))
            #expect(watch.look() == .nothing)
            #expect(watch.look() == .nothing)
        }
        screen.rows.append(Row(id: 6, kind: .text, label: trigger.1))
        #expect(watch.look() == .nothing)
        #expect(desk.did.isEmpty && d.origins.isEmpty && brain.asked.isEmpty)
        try d.file("Downloads/arrived")
        guard case .happened = watch.look() else { Issue.record("the second observation should fire the watch"); return }
        let done = await p.run(deferred)
        #expect(done?.say == "There is 1 file and 0 folders in your downloads folder, hidden ones not counted.")
        #expect(done?.status == .done && desk.did == ["open notes"] && d.origins == [true] && d.served == ["count"] && brain.asked.isEmpty)
    }

    @Test(arguments: ["private", "guest", "Uploaded and close Music", "Uploaded, then count files in Documents",
                      #""She said “Uploaded”" and open "Music""#, #"“She said "Uploaded"” and open “Music”"#,
                      "“Invoices for '26 are ready” and read the students' grades",
                      #""Invoices for '26 are ready" and read the students' grades"#,
                      "“Invoices for ‘26 are ready” and read the students’ grades",
                      "Uploaded and how many files are on my desktop?", "Uploaded and how many folders do I have in Documents?", "“Uploaded and open Notes”, then count the files in Documents"])
    func theTrailingWatchCannotExpandAuthority(_ mode: String) async throws {
        let d = try FilesDesk(), screen = Fake(form), desk = Desk(screen)
        desk.apps.insert("notes")
        if mode == "private" { screen.cover = Shut(name: "Notes") }
        let (p, brain) = pilot(desk, [], d)
        p.emit = { if case .watch = $0 { Issue.record("unexpected watch") } }
        let goal = "Open Notes and count files in Downloads when it says " + (["private", "guest"].contains(mode) ? "Uploaded" : mode)
        let result = await p.run(goal, guest: mode == "guest")
        #expect(result?.status == .fail && brain.asked.isEmpty && desk.did.isEmpty && d.origins.isEmpty)
    }

    @Test(arguments: [
        "Open Notes and count the files on my desktop if needed", "Open Notes and count files in /home",
        "Launch “Notes and count files in Downloads”", "Launch Notes and count files in /home",
        "Open Notes and count files in Documents on this page", "Open Notes and count the votes",
        "Open Notes and count files in Downloads and open Music",
        "Type hello and count the files on my desktop", "Search for sorting and count files in Downloads",
        "Open “Notes and count the files on my desktop”", "Open Notes and “count the files on my desktop”",
        "Open the note called Help and count files in Downloads",
    ]) func noCountFromOtherWords(_ goal: String) {
        #expect(Reflexes.parts(goal) == [goal])
    }

    /// Alone the count would be lost, and "them" would be what is selected in the Finder.
    @Test(arguments: ["How many files are on my desktop and open Notes", "Tell me how many folders I have in Downloads and open Notes", "How many files are on my desktop and put them in a new folder called Old", "Count the files on my desktop, then make a zip of them"])
    func staysWhole(_ t: String) { #expect(Reflexes.parts(t) == [t]) }

    @Test func countsOnlyWhatIsThere() throws {
        let d = try FilesDesk(), fm = FileManager.default, desktop = d.home.appendingPathComponent("Desktop")
        try d.file("Desktop/note", ""); try d.file("Desktop/Box/inside"); try d.file("Desktop/Another/inside")
        try d.file("Desktop/Demo.app/inside"); try d.file("Desktop/Draft.pages/inside"); try d.file("Desktop/.hidden/inside")
        var invisible = URL(fileURLWithPath: try d.file("Desktop/invisible"))
        var values = URLResourceValues(); values.isHidden = true; try invisible.setResourceValues(values)
        try fm.createSymbolicLink(at: desktop.appendingPathComponent("link"), withDestinationURL: desktop.appendingPathComponent("Box"))
        try fm.createSymbolicLink(at: desktop.appendingPathComponent("broken"), withDestinationURL: desktop.appendingPathComponent("missing"))
        #expect(try d.say("how many files are on my desktop") == "There are 5 files and 2 folders on your desktop, hidden ones not counted.")
        #expect(d.opened.isEmpty && d.shown.isEmpty && d.backs.isEmpty && d.asks == 0)
    }

    @Test func emptyAndSingular() throws {
        let d = try FilesDesk(), s = step("downloads")
        #expect(d.knack.question(s, spoken: "how many files are in my downloads folder") == nil)
        #expect(d.knack.told(s) == "Counted the files")
        #expect(try d.knack.serve(s, d.moment) == "There are 0 files and 0 folders in your downloads folder, hidden ones not counted.")
        try d.file("Downloads/a")
        #expect(try d.knack.serve(s, d.moment) == "There is 1 file and 0 folders in your downloads folder, hidden ones not counted.")
        try d.file("Downloads/Box/inside")
        #expect(try d.knack.serve(s, d.moment) == "There is 1 file and 1 folder in your downloads folder, hidden ones not counted.")
    }

    @Test(arguments: ["desktop", "downloads", "documents", "pictures", "movies", "music", "home"]) func places(_ where_: String) throws {
        let d = try FilesDesk()
        try d.file(where_ == "home" ? "a" : where_.capitalized + "/a")
        #expect(try d.knack.serve(step(where_), d.moment).contains("1 file and"))
    }

    @Test func cannotReadIt() throws {
        let d = try FilesDesk(), fm = FileManager.default, path = d.home.path + "/Downloads"
        try fm.setAttributes([.posixPermissions: 0], ofItemAtPath: path)
        defer { try? fm.setAttributes([.posixPermissions: 0o700], ofItemAtPath: path) }
        let denied = #expect(throws: Trouble.self) { try d.knack.serve(step("downloads"), d.moment) }
        #expect(denied?.description.contains("macOS did not let me read your downloads folder") == true)
        let missing = #expect(throws: Trouble.self) { try d.knack.serve(step("pictures"), d.moment) }
        #expect(missing?.description.contains("can't find your pictures folder") == true)
    }

    @Test(arguments: [true, false]) func incompleteMetadataNeverGivesAnExactTotal(_ denied: Bool) throws {
        let d = try FilesDesk()
        try d.file("Desktop/one"); try d.file("Desktop/private-name")
        var hand = try #require(d.knack.own)
        hand.countValues = { url, keys in
            if url.lastPathComponent != "private-name" { return try url.resourceValues(forKeys: keys) }
            if denied { throw CocoaError(.fileReadNoPermission) }
            return URLResourceValues()
        }
        let failure = #expect(throws: Trouble.self) { try FilesKnack(hand: hand).serve(step("desktop"), d.moment) }
        #expect(failure?.description.contains("every item") == true)
        #expect(failure?.description.contains("private-name") == false)
    }

    @Test func downloadsOnAnotherDisk() throws {
        let d = try FilesDesk(), fm = FileManager.default, there = d.home.appendingPathComponent("Disk")
        try d.file("Disk/a"); try d.file("Disk/Box/inside")
        try fm.removeItem(at: d.home.appendingPathComponent("Downloads")); try fm.createSymbolicLink(at: d.home.appendingPathComponent("Downloads"), withDestinationURL: there)
        #expect(try d.say("how many files are in my downloads") == "There is 1 file and 1 folder in your downloads folder, hidden ones not counted.")
    }

    @Test func onlyKnownPlacesAndNoPractice() throws {
        let d = try FilesDesk()
        let bad = #expect(throws: Trouble.self) { try d.knack.serve(step(d.home.path), d.moment) }
        #expect(bad?.description.contains(d.home.path) == false)
        #expect(throws: Trouble.self) { try FilesKnack().serve(step("desktop"), Moment(store: d.store)) }
    }
}

@Suite struct FilesWords {
    @Test(arguments: [
        ("Open my latest screenshot.", ["act": "open", "which": "screenshot"]), ("show me the screenshot I just took", ["act": "open", "which": "screenshot"]),
        ("open my last screen recording", ["act": "open", "which": "recording"]), ("Open the newest download, please", ["act": "open", "which": "download"]),
        ("Show the PDF I downloaded yesterday.", ["act": "open", "which": "download", "kind": "pdf", "when": "yesterday"]), ("open the file I downloaded on Monday", ["act": "open", "which": "download", "when": "monday"]),
        ("open the latest PDF in my downloads folder", ["act": "open", "which": "download", "kind": "pdf"]), ("open what I just downloaded", ["act": "open", "which": "download"]),
        ("show my latest download in the Finder", ["act": "open", "which": "download", "show": "yes"]), ("where is my last screenshot?", ["act": "open", "which": "screenshot", "show": "yes"]),
        ("open yesterday's download", ["act": "open", "which": "download", "when": "yesterday"]),
        ("Is that download done?", ["act": "downloading"]), ("has my download finished yet?", ["act": "downloading"]), ("is it still downloading?", ["act": "downloading"]),
        ("Open the download when it is there.", ["act": "wait"]), ("open the download when it's done", ["act": "wait"]), ("once the download is finished, open it", ["act": "wait"]), ("don't open the download", ["act": "wait", "off": "yes"]),
        ("Zip these.", ["act": "zip"]), ("zip the selected files and call it Trip Photos", ["act": "zip", "name": "Trip Photos"]), ("compress this folder", ["act": "zip"]),
        ("duplicate this", ["act": "duplicate"]), ("make a copy of this file", ["act": "duplicate"]), ("copy the path", ["act": "path"]), ("copy the path of this file to the clipboard", ["act": "path"]),
        ("How big is this?", ["act": "size"]), ("how big are these files in the Finder", ["act": "size", "finder": "yes"]), ("what's the size of this folder", ["act": "size"]),
        ("Rename this to Budget.", ["act": "rename", "name": "Budget"]), ("rename this file to Résumé 2026", ["act": "rename", "name": "Résumé 2026"]), ("rename it to budget dot pdf", ["act": "rename", "name": "budget.pdf"]), ("rename this to notes.txt", ["act": "rename", "name": "notes.txt"]),
        ("Make a folder with these called Taxes.", ["act": "folder", "with": "selected", "name": "Taxes"]), ("put these in a new folder called Old Stuff", ["act": "folder", "with": "selected", "name": "Old Stuff"]),
        ("Make a new folder called Salt and Pepper on my desktop", ["act": "folder", "where": "desktop", "name": "Salt and Pepper"]), ("create a folder on the desktop called Taxes", ["act": "folder", "where": "desktop", "name": "Taxes"]),
        ("make a folder in my documents", ["act": "folder", "where": "documents"]), ("make a new folder called Drafts here", ["act": "folder", "where": "here", "name": "Drafts"]),
        ("Move these to the Trash.", ["act": "trash"]), ("delete the selected files", ["act": "trash"]), ("throw this away", ["act": "trash"]), ("delete my last screenshot", ["act": "trash", "which": "screenshot"]),
        ("Eject the disk.", ["act": "eject"]), ("eject the USB stick", ["act": "eject"]), ("eject Backup Two", ["act": "eject", "name": "backup two"]), ("eject all disks", ["act": "eject", "all": "yes"]),
    ] as [(String, [String: String])]) func understood(_ t: String, _ want: [String: String]) { #expect(files(t) == want) }

    @Test(arguments: [
        "open downloads", "open my downloads", "open the download page", "click download", "download this", "download the latest version", "open screenshot", "take a screenshot", "find the document about the lease", "open the PDF", "open the latest video", "open calendar",
        "open my latest screenshot and send it to Ada", "find the file called budget", "copy this", "copy that", "copy the path and paste it in the terminal", "delete it", "delete that sentence", "delete this email", "delete the last word", "move this to the left", "move these to the archive folder",
        "rename this to something better", "rename this", "rename this to the", "rename this to budget and open it", "rename this layer to background and move it up", "new folder", "make a folder", "make a folder called notes in my projects folder", "make a folder called trips in Notes",
        "make a new folder called taxes and move the invoices into it", "how big is the moon", "how big is Texas", "how much is this", "is it done", "tell me when the download is done", "empty the trash", "open the trash", "eject the disk and open mail", "what size shoes should I buy",
        "search for zip codes", "zip", "write a note that the download is done", "open the folder", "call this number", "name this song", "delete these and empty the trash", "throw this party",
    ]) func leftAlone(_ t: String) { #expect(files(t) == nil) }

    @Test func names() {
        #expect(FilesKnack.clean("../../etc: a/b") == "-..-etc- a-b"); #expect(FilesKnack.clean(" .. ") == nil); #expect(FilesKnack.clean("a\u{202e}fdp.exe") == "afdp.exe")
        #expect(throws: Trouble.self) { try FilesKnack.renamed("a.pdf", "a.txt", folder: false) }
        #expect((try? FilesKnack.renamed("a.tar.gz", "b", folder: false)) == "b.tar.gz"); #expect((try? FilesKnack.renamed("a.pdf", "B.PDF", folder: false)) == "B.PDF"); #expect((try? FilesKnack.renamed("v1.2", "v1.3", folder: true)) == "v1.3")
        #expect((try? FilesKnack.renamed("a.pdf", "plan 2.1", folder: false)) == "plan 2.1.pdf"); #expect(throws: Trouble.self) { try FilesKnack.renamed("notes", "notes.app", folder: false) }
    }
    @Test func sizes() { #expect([0, 1, 999, 1000, 1_549_000, 12_600_000, 999_700, 3_000_000_000].map(FilesKnack.size) == ["0 bytes", "1 byte", "999 bytes", "1 kilobyte", "1.5 megabytes", "13 megabytes", "1 megabyte", "3 gigabytes"]) }
    @Test func daysAreRight() {
        var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(identifier: "UTC")!
        let now = Date(timeIntervalSince1970: 1_766_664_000)          // Thursday 25 December 2025, noon
        func on(_ d: String, _ back: Double) -> Bool { FilesKnack.on(d, now.addingTimeInterval(-back * 86400), now: now, c) }
        #expect(on("today", 0.4) && !on("today", 0.6) && on("yesterday", 0.6) && !on("yesterday", 2) && on("monday", 3) && !on("monday", 10) && on("thursday", 0) && !on("someday", 0))
    }
    @Test func fixedPlaces() {
        let h = URL(fileURLWithPath: "/Users/ada")
        for p in ["/", "/Users", "/Users/ada", "/Users/ada/Desktop", "/Volumes/Stick", "/System/Library/x", "/Applications"] { #expect(FilesKnack.fixed(p, h)) }
        for p in ["/Users/ada/Desktop/a", "/Users/ada/Taxes", "/Volumes/Stick/a", "/Applications/Old.app"] { #expect(!FilesKnack.fixed(p, h)) }
    }
}

@Suite struct FilesOpening {
    @Test func newest() throws {
        let d = try FilesDesk()
        // At 00:30 a file from 25 hours ago is already two calendar days old.
        let calendar = Calendar.current
        d.clock = try #require(calendar.date(bySettingHour: 0, minute: 30, second: 0, of: d.clock))
        let yesterday = try #require(calendar.date(byAdding: .day, value: -1, to: d.clock))
        try d.file("Downloads/old.pdf", ago: d.clock.timeIntervalSince(yesterday))
        try d.file("Downloads/new.pdf", ago: 50); try d.file("Downloads/late.crdownload", ago: 1); try d.file("Downloads/empty.pdf", "", ago: 1); try d.file("Downloads/.hidden.pdf")
        #expect(try d.say("open my newest download") == "Opened “new.pdf”."); #expect(d.opened == ["new.pdf"])
        d.opened = []; _ = try d.say("show the pdf I downloaded yesterday"); #expect(d.opened == ["old.pdf"])
        #expect(throws: Trouble.self) { try d.say("open the picture I downloaded yesterday") }
    }
    @Test func screenshots() throws {
        let d = try FilesDesk()
        try d.file("Desktop/Screenshot 1.png", ago: 50); try d.file("Desktop/Screenshot 2.png", ago: 9); try d.file("Desktop/holiday.png"); try d.file("Desktop/Screenshot run.command")
        _ = try d.say("open my latest screenshot"); #expect(d.opened == ["Screenshot 2.png"])
    }
    @Test(arguments: ["a.dmg", "a.pkg", "a.command", "a.sh", "a", "a.app", "a.webloc", "a.terminal", "a.pdf.scpt", "a.docm", "a.html", "a.mobileconfig"]) func neverRun(_ n: String) throws {
        let d = try FilesDesk(); try d.file("Downloads/" + n)
        #expect(try d.say("open the newest download").contains("leave opening it to you")); #expect(d.opened.isEmpty && d.shown == [n])
    }
    @Test func neverRunInDisguise() throws {
        let d = try FilesDesk(); let app = try d.file("Downloads/x.app/run"); try FileManager.default.createSymbolicLink(atPath: d.home.path + "/Downloads/a.pdf", withDestinationPath: app)
        d.ages[d.home.path + "/Downloads/a.pdf"] = d.clock.addingTimeInterval(5)
        _ = try d.say("open the newest download"); try d.file("Downloads/b.pdf", ago: -9); d.odd = ["b.pdf"]; _ = try d.say("open the newest download")
        #expect(d.opened.isEmpty && d.shown == ["a.pdf", "b.pdf"])
    }
}

@Suite struct FilesDownloads {
    @Test func done() throws {
        let d = try FilesDesk()
        #expect(try d.say("is that download done?").contains("no download running"))
        try d.file("Downloads/a.pdf", ago: 200); #expect(try d.say("is that download done?").hasPrefix("Yes. “a.pdf” came in 3 minutes ago"))
        try d.file("Downloads/b.zip.crdownload"); #expect(try d.say("is that download done?").hasPrefix("No. “b.zip” is not finished"))
    }
    @Test func opensWhenThere() throws {
        let d = try FilesDesk(); try d.file("Downloads/b.pdf.crdownload"); try d.file("Downloads/older.pdf", ago: 9000)
        #expect(try d.say("open the download when it is there") == "I'll open “b.pdf” as soon as it is there."); #expect(d.knack.due(d.moment).isEmpty)
        try FileManager.default.moveItem(atPath: d.home.path + "/Downloads/b.pdf.crdownload", toPath: d.home.path + "/Downloads/b.pdf")
        #expect(d.knack.due(d.moment) == [.run("open the download that just finished")]); #expect(d.knack.due(d.moment).isEmpty)
        try d.file("Downloads/other.pdf", ago: -5)
        _ = try d.say("open the download that just finished"); #expect(d.opened == ["b.pdf"])
        #expect(d.store.load(FilesWait.file, FilesWait()) == FilesWait())
    }
    @Test func brokeOff() throws {
        let d = try FilesDesk(); let p = try d.file("Downloads/b.pdf.crdownload"); try d.file("Downloads/a.pdf", ago: 9000)
        let w = d.clock; _ = try d.say("open the download when it's done"); try FileManager.default.removeItem(atPath: p)
        try FileManager.default.setAttributes([.modificationDate: w.addingTimeInterval(-9000)], ofItemAtPath: d.home.path + "/Downloads/a.pdf")
        #expect(d.knack.due(d.moment).isEmpty); d.clock += 9
        guard case .say(let t)? = d.knack.due(d.moment).first else { Issue.record("silent"); return }
        #expect(t.contains("opened nothing")); #expect(d.knack.due(d.moment).isEmpty)
    }
    @Test func undone() throws {
        let d = try FilesDesk(); try d.file("Downloads/b.pdf.part"); _ = try d.say("open the download when it's done"); try d.undo(); #expect(!d.store.load(FilesWait.file, FilesWait()).on)
        #expect(throws: Trouble.self) { try d.say("don't open the download") }
    }
    @Test func otherBrowsers() {
        let t = Date(timeIntervalSince1970: 1_000_000); func e(_ n: String, _ at: Double, _ size: Int64 = 5) -> FilesKnack.Entry { .init(path: "/d/" + n, folder: false, size: size, at: t + at, changed: t + at) }
        var fox = FilesWait(on: true, part: "plan.aB3_x-Yz.pdf.part", since: t)
        #expect(FilesKnack.next(&fox, [e("plan.pdf", -20)], now: t + 1) == .run("open the download that just finished")); #expect(fox.ready == "/d/plan.pdf")
        var chrome = FilesWait(on: true, part: "Unconfirmed 123.crdownload", since: t)
        #expect(FilesKnack.next(&chrome, [e("plan.pdf.crdownload", 1)], now: t + 1) == nil); #expect(chrome.part == "plan.pdf.crdownload")
        var two = FilesWait(on: true, part: "Unconfirmed 1.crdownload", since: t), new = [e("a.pdf", 1), e("b.pdf", 2)]
        #expect(FilesKnack.next(&two, new, now: t + 1) == nil); guard case .say? = FilesKnack.next(&two, new, now: t + 20) else { Issue.record("guessed"); return }
        new = [e("x.pdf.part", 0)]; var long = FilesWait(on: true, part: "x.pdf.part", since: t); #expect(FilesKnack.next(&long, new, now: t + 60) == nil); guard case .say? = FilesKnack.next(&long, new, now: t + 50000) else { Issue.record("waits for ever"); return }
    }
}

@Suite struct FilesChanging {
    @Test func renames() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a.pdf", "one")]
        #expect(try d.say("rename this to Budget") == "“a.pdf” is now called “Budget.pdf”."); #expect(d.text("Documents/Budget.pdf") == "one" && !d.has("Documents/a.pdf"))
        try d.undo(); #expect(d.text("Documents/a.pdf") == "one" && !d.has("Documents/Budget.pdf"))
    }
    @Test func neverOver() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a.pdf", "one")]; try d.file("Documents/budget.pdf", "two"); try d.file("Desktop/Taxes/x")
        #expect(throws: Trouble.self) { try d.say("rename this to budget") }; #expect(d.text("Documents/budget.pdf") == "two" && d.text("Documents/a.pdf") == "one")
        #expect(throws: Trouble.self) { try d.say("make a folder called Taxes on my desktop") }
        _ = try d.say("duplicate this"); _ = try d.say("duplicate this"); #expect(d.text("Documents/a copy.pdf") == "one" && d.has("Documents/a copy 2.pdf"))
        try d.file("Documents/a.zip", "mine"); _ = try d.say("zip this"); #expect(d.text("Documents/a.zip") == "mine" && d.text("Documents/a 2.zip") == "zip of 1")
        try d.undo(); #expect(!d.has("Documents/a 2.zip") && !d.has("Documents/a copy.pdf") && d.text("Documents/a.zip") == "mine")
    }
    @Test func gathers() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a.pdf"), try d.file("Documents/b/c.txt")].map { $0.hasSuffix("c.txt") ? ($0 as NSString).deletingLastPathComponent : $0 }
        #expect(try d.say("make a folder with these called Taxes") == "2 things are in a new folder called “Taxes”."); #expect(d.has("Documents/Taxes/a.pdf") && d.has("Documents/Taxes/b/c.txt") && !d.has("Documents/a.pdf"))
        try d.undo(); #expect(d.has("Documents/a.pdf") && d.has("Documents/b/c.txt") && !d.has("Documents/Taxes"))
        _ = try d.say("make a new folder called Mine on my desktop"); try d.file("Desktop/Mine/new.txt"); #expect(throws: Trouble.self) { try d.undo() }; #expect(d.has("Desktop/Mine/new.txt"))
        _ = try d.say("make a new folder called Here"); #expect(d.has("Documents/Here"))
    }
    @Test func sizeAndPath() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a.pdf", String(repeating: "x", count: 2500))]
        #expect(try d.say("how big is this?") == "“a.pdf” is 2.5 kilobytes."); _ = try d.say("copy the path"); #expect(d.clip == d.picked[0]); #expect(throws: Trouble.self) { try d.undo() }
    }
    @Test func onlyInTheFinder() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a.pdf")]; d.front = "com.apple.mail"
        for t in ["duplicate this", "rename this to budget", "how big is this", "zip these", "delete this", "make a folder called x"] { #expect(throws: Pass.self) { try d.say(t) } }
        #expect(d.asks == 0 && d.has("Documents/a.pdf")); #expect(try d.say("how big is this in the finder").contains("5 bytes"))
        d.front = "com.apple.finder"; d.picked = []; #expect(throws: Trouble.self) { try d.say("zip these") }
    }
    @Test func privateFinder() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a.pdf")]
        #expect(throws: Trouble.self) { try d.knack.serve(Step(["do": "files", "act": "size"]), Moment(store: d.store, isPrivate: { $0 == "Finder" })) }; #expect(d.asks == 0)
    }
}

@Suite struct FilesTrash {
    let step = Step(["do": "files", "act": "trash"])
    @Test func asksWithNames() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a.pdf"), try d.file("Documents/b.pdf")]; try d.file("Documents/Old/x"); d.picked.append(d.home.path + "/Documents/Old")
        #expect(d.knack.question(step, spoken: "move these to the trash") == "Move 3 things to the Trash from “Documents”: “a.pdf”, “b.pdf”, “Old” (a folder with 1 thing in it)")
        #expect(try d.knack.serve(step, d.moment) == "3 things are in the Trash."); #expect(!d.has("Documents/a.pdf") && !d.has("Documents/Old"))
        try d.undo(); #expect(d.has("Documents/a.pdf") && d.has("Documents/b.pdf") && d.has("Documents/Old/x"))
    }
    @Test func onlyWhatWasShown() throws {
        let d = try FilesDesk(); let a = try d.file("Documents/a.pdf"), b = try d.file("Documents/b.pdf"); d.picked = [a]
        #expect(throws: Trouble.self) { try d.knack.serve(step, d.moment) }                       // nobody was asked
        _ = d.knack.question(step, spoken: "delete this"); d.picked = [a, b]; #expect(throws: Trouble.self) { try d.knack.serve(step, d.moment) }
        d.picked = [a]; #expect(throws: Trouble.self) { try d.knack.serve(step, d.moment) }        // one question, one time
        #expect(d.has("Documents/a.pdf") && d.has("Documents/b.pdf"))
    }
    @Test func notThese() throws {
        let d = try FilesDesk(); d.picked = [d.home.path + "/Documents"]; #expect(d.knack.question(step, spoken: "delete this") == nil); #expect(throws: Trouble.self) { try d.knack.serve(step, d.moment) }
        d.picked = [try d.file("Documents/a")]; d.stays = true; #expect(throws: Trouble.self) { try d.say("delete this") }; #expect(d.has("Documents/a"))
    }
    @Test func undoneOnlyIntoAFreePlace() throws {
        let d = try FilesDesk(); d.picked = [try d.file("Documents/a", "old")]; _ = try d.say("delete this"); try d.file("Documents/a", "new"); #expect(throws: Trouble.self) { try d.undo() }; #expect(d.text("Documents/a") == "new")
    }
    @Test func aPageCannot() throws {
        let d = try FilesDesk(); func q(_ s: [String: Any], _ t: String) -> String? { d.knack.question(Step(s.merging(["do": "files"]) { a, _ in a }), spoken: t) }
        #expect(q(["act": "rename", "name": "Budget"], "rename this to budget") == nil); #expect(q(["act": "rename", "name": "Pwned"], "rename this to budget")?.contains("Pwned") == true)
        #expect(q(["act": "open", "which": "download"], "summarize this page")?.contains("download") == true); #expect(q(["act": "eject"], "what does this say")?.contains("the disk") == true); #expect(q(["act": "size"], "what does this say") == nil)
    }
    @Test func disks() throws {
        let d = try FilesDesk(); #expect(throws: Trouble.self) { try d.say("eject the disk") }
        d.disks = [("Backup Two", "/Volumes/Backup Two"), ("Stick", "/Volumes/Stick")]; #expect(throws: Trouble.self) { try d.say("eject the disk") }; #expect(d.disks.count == 2)
        #expect(try d.say("eject backup two") == "“Backup Two” is ejected."); #expect(throws: Trouble.self) { try d.say("eject mercury") }; #expect(throws: Trouble.self) { try d.undo() }
        d.stays = true; #expect(throws: Trouble.self) { try d.say("eject the usb stick") }; #expect(d.disks.count == 1)
    }
    @Test func aMacIsNeeded() { #expect(throws: Trouble.self) { try FilesKnack().serve(Step(["do": "files", "act": "downloading"]), Moment(store: temporary())) } }
}

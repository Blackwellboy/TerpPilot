import Foundation
import Testing
@testable import TerpCore

/// A home folder of its own, with files that are days old.
private final class SpaceHome {
    let home: URL, store = temporary(), trash: URL
    var backs: [() throws -> Void] = [], stopAfter = Int.max, asked = 0
    var down: String { home.path + "/Downloads" }
    init() {
        home = FileManager.default.temporaryDirectory.appendingPathComponent("terp-space-\(UUID().uuidString)").resolvingSymlinksInPath()
        trash = home.appendingPathComponent(".bin")
        for d in ["Downloads", ".bin", "Applications"] { try! FileManager.default.createDirectory(at: home.appendingPathComponent(d), withIntermediateDirectories: true) }
    }
    deinit { try? FileManager.default.removeItem(at: home); try? FileManager.default.removeItem(at: store.folder) }
    @discardableResult func file(_ rel: String, days: Double = 5, bytes: Int = 10, text: String? = nil) -> String {
        let u = home.appendingPathComponent(rel)
        try! FileManager.default.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true)
        try! (text.map { Data($0.utf8) } ?? Data(repeating: 7, count: bytes)).write(to: u)
        try! FileManager.default.setAttributes([.modificationDate: Date().addingTimeInterval(-days * 86400)], ofItemAtPath: u.path)
        return u.path
    }
    func has(_ rel: String) -> Bool { FileManager.default.fileExists(atPath: home.appendingPathComponent(rel).path) }
    func text(_ rel: String) -> String? { try? String(contentsOf: home.appendingPathComponent(rel), encoding: .utf8) }
    func knack(busy: Set<String> = [], full: Bool = false, seconds: Double = 20) -> SpaceKnack {
        let bin = trash
        return SpaceKnack(home: home, apps: [home.appendingPathComponent("Applications")], full: full, seconds: seconds, busy: { Set($0).intersection(busy) }, bin: { u in
            let to = bin.appendingPathComponent(u.lastPathComponent); try FileManager.default.moveItem(at: u, to: to); return to
        })
    }
    func moment(_ store: Store? = nil) -> Moment {
        Moment(store: store ?? self.store, stopped: { [unowned self] in asked += 1; return asked > stopAfter }, keep: { [unowned self] in backs.append($0) })
    }
    /// The question, then the yes.
    func yes(_ raw: [String: Any], _ k: SpaceKnack? = nil) throws -> (question: String?, said: String) {
        let k = k ?? knack(), q = k.question(Step(raw), spoken: "")
        return (q, try k.serve(Step(raw), moment()))
    }
}

@Suite struct SpaceWords {
    private func act(_ t: String) -> [String: String]? { Knacks.asked(t).flatMap { ["space", "tidy", "untidy", "installers"].contains($0["do"] ?? "") ? $0 : nil } }

    @Test(arguments: ["what's eating my space?", "What is eating my space", "what is taking up all the space on my Mac?", "what's using up my disk space", "show me what's taking up the most space", "why is my disk full", "why is my mac storage almost full?", "what are my biggest files?", "show me the biggest files on my mac", "what's filling up my hard drive"])
    func looks(_ t: String) { #expect(act(t) == ["do": "space"]) }
    @Test func looksInOne() {
        #expect(act("what's taking up space in my downloads folder") == ["do": "space", "in": "downloads"])
        #expect(act("show me my biggest files in the videos folder") == ["do": "space", "in": "movies"])
    }
    @Test func cleans() {
        #expect(act("Clean up my downloads, please.") == ["do": "tidy"])
        #expect(act("tidy up the downloads folder for me") == ["do": "tidy"])
        #expect(act("clean my downloads up") == ["do": "tidy"])
        #expect(act("sort my downloads into folders by type") == ["do": "tidy"])
        #expect(act("organize my downloads older than a month") == ["do": "tidy", "older": "30"])
        #expect(act("clean up my downloads that are older than 2 weeks") == ["do": "tidy", "older": "14"])
        #expect(act("clean up my downloads older than twenty five days") == ["do": "tidy", "older": "25"])
        #expect(act("clean up my downloads older than half a year") == ["do": "tidy", "older": "182"])
        #expect(act("tidy up the photos in my downloads") == ["do": "tidy", "kind": "pictures"])
    }
    @Test func backsAndInstallers() {
        for t in ["put my downloads back", "put my downloads back the way they were", "undo the cleanup of my downloads"] { #expect(act(t) == ["do": "untidy"], "\(t)") }
        for t in ["empty my old installers", "delete my old installers", "move the old dmg files to the trash", "throw my old installers away", "get rid of the unused installers in my downloads"] { #expect(act(t) == ["do": "installers"], "\(t)") }
    }
    /// Somebody else's business, or only half understood.
    @Test(arguments: ["open downloads", "open my downloads folder", "show my downloads", "search for disk space", "what is space", "what's using my memory", "press space", "type space", "clean up my desktop", "empty my downloads", "delete my downloads", "delete everything in my downloads", "clean up my downloads and email the list to Bob", "sort my downloads by date", "sort my downloads by type",
        "clean up my downloads older than the last trip", "clean up my downloads older than max days", "put it back", "put my downloads on the desktop", "download the installer", "delete the installer", "delete the installers", "run the installer", "full screen", "what's my favorite space movie", "what's taking so long", "show me the biggest files", "the biggest files", "clean up this document", "empty the trash", "how do I clean up my downloads", "don't clean up my downloads", "what's using my google drive", "click downloads"])
    func isNotForIt(_ t: String) { #expect(act(t) == nil) }
    @Test func hasItsPlace() {
        #expect(Knacks.acts.isSuperset(of: ["space", "tidy", "untidy", "installers"]))
        #expect(reflex("clean up my downloads") == .step(["do": "tidy"]))
        #expect(reflex("put it back") == .step(["do": "undo"]))
        #expect(Reflexes.parts("what are my biggest files and folders") == ["what are my biggest files and folders"])
    }
}

@Suite struct SpaceSorting {
    @Test func sortsWhatWasShown() throws {
        let h = SpaceHome()
        for f in ["a.png", "b.JPG", "Report.pdf", "old.zip", "App.dmg", "strange.xyz", "README"] { h.file("Downloads/" + f) }
        h.file("Downloads/Trip/inside.png"); h.file("Downloads/Tool.app/Contents/Info.plist"); h.file("Downloads/film.mp4.crdownload"); h.file("Downloads/film.mp4", bytes: 0); h.file("Downloads/fresh.png", days: 0)
        h.file("Downloads/x.part"); h.file("Downloads/Big.zip.download/Big.zip"); h.file("Downloads/.hidden")
        try FileManager.default.createSymbolicLink(atPath: h.down + "/link.png", withDestinationPath: h.down + "/Trip/inside.png")
        let k = h.knack(), q = try #require(k.question(Step(["do": "tidy"]), spoken: "clean up my downloads"))
        #expect(q.hasPrefix("Sort 7 files in Downloads into folders: Other 2, Pictures 2, Archives 1, Documents 1, Installers 1."))
        for n in ["a.png", "b.JPG", "Report.pdf", "old.zip", "App.dmg", "strange.xyz", "README"] { #expect(q.contains("“\(n)”")) }
        for n in ["link", "Tool", "inside", "hidden", "“fresh"] { #expect(!q.contains(n)) }
        #expect(h.has("Downloads/a.png"))                       // only asked so far
        h.file("Downloads/late.png")                            // came after the question
        let said = try k.serve(Step(["do": "tidy"]), h.moment())
        #expect(said.contains("I sorted 7 files into"))
        for n in ["Pictures/a.png", "Pictures/b.JPG", "Documents/Report.pdf", "Archives/old.zip", "Installers/App.dmg", "Other/strange.xyz", "Other/README", "late.png", "link.png", "fresh.png", "film.mp4", "film.mp4.crdownload", "x.part", "Trip/inside.png", "Tool.app/Contents/Info.plist"] { #expect(h.has("Downloads/" + n), "\(n)") }
        #expect(h.backs.count == 1)
        try h.backs[0]()
        #expect(h.has("Downloads/a.png") && h.has("Downloads/README") && !h.has("Downloads/Pictures") && !h.has("Downloads/Other"))
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "untidy"]), h.moment()) }
    }
    @Test func neverOverwrites() throws {
        let h = SpaceHome()
        h.file("Downloads/a.png", text: "new"); h.file("Downloads/pictures/a.png", text: "old"); h.file("Downloads/Documents", text: "a file with the name of the folder"); h.file("Downloads/r.pdf")
        try FileManager.default.createSymbolicLink(atPath: h.down + "/Archives", withDestinationPath: h.home.path + "/Applications"); h.file("Downloads/z.zip")
        let (q, _) = try h.yes(["do": "tidy"])
        #expect(q?.contains("“a.png” as “a (2).png”") == true)
        #expect(h.text("Downloads/pictures/a.png") == "old" && h.text("Downloads/pictures/a (2).png") == "new")
        #expect(h.has("Downloads/Documents 2/r.pdf") && h.has("Downloads/Archives 2/z.zip") && !h.has("Applications/z.zip"))
        // Meanwhile a new a.png came. It stays, and the old one gets another name.
        h.file("Downloads/a.png", text: "third")
        #expect(try h.knack().serve(Step(["do": "untidy"]), h.moment()).hasPrefix("4 files are back"))
        #expect(h.text("Downloads/a.png") == "third" && h.text("Downloads/a (2).png") == "new" && h.text("Downloads/pictures/a.png") == "old")
    }
    @Test func comesBackAfterARestart() throws {
        let h = SpaceHome(); h.file("Downloads/a.png", text: "1"); h.file("Downloads/b.pdf", text: "2"); h.file("Downloads/c.zip")
        _ = try h.yes(["do": "tidy"])
        h.file("Downloads/Documents/b.pdf", text: "edited since"); try FileManager.default.removeItem(atPath: h.down + "/Archives/c.zip")
        h.backs = []
        let said = try h.knack().serve(Step(["do": "untidy"]), h.moment(Store(folder: h.store.folder)))
        #expect(said.hasPrefix("2 files are back where they were.") && said.contains("1 is not where"))
        #expect(h.text("Downloads/a.png") == "1" && h.text("Downloads/b.pdf") == "edited since")
        try #require(h.backs.count == 1); try h.backs[0]()              // undoing that sorts them again, and they can still go back
        #expect(h.has("Downloads/Pictures/a.png") && h.has("Downloads/Documents/b.pdf"))
        _ = try h.knack().serve(Step(["do": "untidy"]), h.moment())
        #expect(h.has("Downloads/a.png") && h.has("Downloads/b.pdf"))
    }
    /// The Mac went down in the middle: the list is written, but only one file has moved.
    @Test func halfAMove() throws {
        let h = SpaceHome(), a = h.file("Downloads/Pictures/a.png", text: "a"), b = h.file("Downloads/b.png", text: "b")
        let log = SpaceLog(folder: h.down, moves: [SpaceMove(from: h.down + "/a.png", to: a, id: SpaceFile(a)!.id), SpaceMove(from: b, to: h.down + "/Pictures/b.png", id: SpaceFile(b)!.id)], made: [], whole: false)
        #expect(SpaceKnack.write(log, h.store))
        #expect(try h.knack().serve(Step(["do": "untidy"]), h.moment()) == "One file is back where it was.")
        #expect(h.text("Downloads/a.png") == "a" && h.text("Downloads/b.png") == "b")
    }
    @Test func onlyWithAYes() throws {
        let h = SpaceHome(); h.file("Downloads/a.png"); h.file("Downloads/x.dmg", days: 60)
        for act in ["tidy", "installers"] { #expect(throws: Trouble.self) { try h.knack().serve(Step(["do": act]), h.moment()) } }
        _ = try h.yes(["do": "tidy"]); h.file("Downloads/b.png")
        #expect(throws: Trouble.self) { try h.knack().serve(Step(["do": "tidy"]), h.moment()) }         // one yes is good for one time
        #expect(h.has("Downloads/b.png"))
        #expect(h.knack().question(Step(["do": "untidy"]), spoken: "put my downloads back") == nil)
        #expect(h.knack().question(Step(["do": "untidy"]), spoken: "read this page") != nil)
    }
    @Test func leavesOpenAndChanged() throws {
        let h = SpaceHome(), a = h.file("Downloads/a.png"); h.file("Downloads/b.png"); let c = h.file("Downloads/c.png")
        let k = h.knack(busy: [a]), step = Step(["do": "tidy"])
        #expect(k.question(step, spoken: "") != nil)
        try FileManager.default.removeItem(atPath: c); h.file("Downloads/keep"); h.file("Downloads/c.png", text: "another file")
        let said = try k.serve(step, h.moment())
        #expect(h.has("Downloads/a.png") && h.has("Downloads/Pictures/b.png"))
        #expect(said.contains("stayed"))
    }
    @Test func stopsAndCanGoBack() throws {
        let h = SpaceHome(); for i in 0..<5 { h.file("Downloads/\(i).png") }
        #expect(h.knack().question(Step(["do": "tidy"]), spoken: "") != nil)
        h.stopAfter = 4
        #expect(try h.knack().serve(Step(["do": "tidy"]), h.moment()).hasPrefix("I stopped after 2 files."))
        let moved = (0..<5).filter { h.has("Downloads/Pictures/\($0).png") }.count
        #expect(moved == 2 && h.backs.count == 1)
        h.stopAfter = .max; try h.backs[0]()
        #expect((0..<5).allSatisfy { h.has("Downloads/\($0).png") })
    }
    @Test func onlySome() throws {
        let h = SpaceHome(); h.file("Downloads/new.png", days: 3); h.file("Downloads/old.png", days: 40); h.file("Downloads/old.pdf", days: 40)
        let (q, _) = try h.yes(["do": "tidy", "older": 30, "kind": "pictures"])
        #expect(q?.hasPrefix("Sort one file older than 30 days") == true)
        #expect(h.has("Downloads/new.png") && h.has("Downloads/Pictures/old.png") && h.has("Downloads/old.pdf"))
        for raw in [["do": "tidy", "older": "soon"], ["do": "tidy", "older": "0"], ["do": "tidy", "kind": "secrets"]] {        // never more than was asked for
            #expect(h.knack().question(Step(raw), spoken: "") == nil)
            #expect(throws: Trouble.self) { try h.knack().serve(Step(raw), h.moment()) }
        }
        #expect(try h.knack().serve(Step(["do": "tidy", "kind": "music"]), h.moment()).contains("no loose music in Downloads"))
    }
    @Test func namesCannotPretend() {
        #expect(SpacePlan.shown("/x/a\nPictures: “b”.png") == "a Pictures: 'b'.png")
        #expect(SpacePlan.shown("/x/a\u{202E}gnp.exe") == "a gnp.exe")
    }
    @Test func aProjectStays() { let h = SpaceHome(); h.file("Downloads/.git/config"); h.file("Downloads/a.png"); #expect(throws: Trouble.self) { try SpacePlan.make(URL(fileURLWithPath: h.down)) } }
    @Test func practiceTouchesNothing() { #expect(throws: Trouble.self) { try SpaceKnack().serve(Step(["do": "space"]), Moment(store: temporary())) } }
}

@Suite struct SpaceInstallers {
    @Test func theOldAndTheInstalled() throws {
        let h = SpaceHome()
        try FileManager.default.createDirectory(at: h.home.appendingPathComponent("Applications/Slack.app"), withIntermediateDirectories: true)
        h.file("Downloads/Slack-4.38.125-macOS.dmg", days: 5); h.file("Downloads/Slack-5.0.0-macOS.dmg", days: 0.5); h.file("Downloads/Newthing.dmg", days: 5); h.file("Downloads/Installers/driver.pkg", days: 90); h.file("Downloads/photo.png", days: 90)
        h.file("Downloads/Bundle.pkg/Contents/x", days: 90); h.file("Downloads/Half.dmg", days: 90); h.file("Downloads/Half.dmg.part", days: 90); let open = h.file("Downloads/open.dmg", days: 90)
        let (q, said) = try h.yes(["do": "installers"], h.knack(busy: [open]))
        #expect(q?.hasPrefix("Move 3 installers to the Trash") == true && q!.contains("“Slack-4.38.125-macOS.dmg” (Slack is installed)") && q!.contains("“driver.pkg” (90 days old)"))
        #expect(said.hasPrefix("2 installers are in the Trash now") && said.contains("1 stayed"))
        for n in ["Slack-5.0.0-macOS.dmg", "Newthing.dmg", "photo.png", "Bundle.pkg/Contents/x", "Half.dmg", "open.dmg"] { #expect(h.has("Downloads/" + n), "\(n)") }
        #expect(h.has(".bin/driver.pkg") && !h.has("Downloads/Installers/driver.pkg"))
        try #require(h.backs.count == 1); try h.backs[0]()
        #expect(h.has("Downloads/Installers/driver.pkg") && h.has("Downloads/Slack-4.38.125-macOS.dmg"))
    }
    @Test func undoSaysWhenTheTrashIsEmpty() throws {
        let h = SpaceHome(); h.file("Downloads/a.dmg", days: 60)
        _ = try h.yes(["do": "installers"]); try FileManager.default.removeItem(at: h.trash)
        #expect(throws: Trouble.self) { try h.backs[0]() }
        #expect(try h.knack().serve(Step(["do": "installers"]), h.moment()) == "There are no old installers in Downloads.")
    }
    @Test func bareNames() {
        for (a, b) in [("Google Chrome", "googlechrome"), ("googlechrome", "Google Chrome"), ("Firefox 128.0.3", "Firefox"), ("Docker-arm64", "Docker"), ("ArcInstaller", "Arc"), ("1Password 8", "1Password"), ("Figma (2)", "Figma")] { #expect(SpaceOld.bare(a) == SpaceOld.bare(b), "\(a)") }
        #expect(SpaceOld.bare("Slack Notes") != SpaceOld.bare("Slack"))
    }
    @Test func whatIsOpen() throws {
        let h = SpaceHome(), a = h.file("Downloads/a.dmg"), b = h.file("Downloads/b.dmg")
        #expect(SpaceBusy.open("p12\nf3\ni\(SpaceFile(a)!.id)\n", [a, b]) == [a])
        #expect(SpaceBusy.open("", [a, b]).isEmpty)
        let plist = try PropertyListSerialization.data(fromPropertyList: ["images": [["image-path": b]]], format: .xml, options: 0)
        #expect(SpaceBusy.mounted(plist, [a, b]) == [b] && SpaceBusy.mounted(Data(), [a, b]).isEmpty)
    }
}

@Suite struct SpaceLooking {
    @Test func theBiggest() throws {
        let h = SpaceHome()
        h.file("Movies/holiday.mov", bytes: 60_000_000); h.file("Library/Caches/x/y", bytes: 20_000_000); h.file("Library/Developer/Xcode/DerivedData/App/z", bytes: 15_000_000)
        h.file("Games/Quest.app/Contents/data", bytes: 55_000_000); h.file("Documents/secret.bin", bytes: 30_000_000); h.file("Library/Containers/a/b", bytes: 9_000_000); h.file("Pictures/Photos Library.photoslibrary/o", bytes: 9_000_000)
        try FileManager.default.createSymbolicLink(atPath: h.home.path + "/Loop", withDestinationPath: h.home.path)
        let said = try h.knack().serve(Step(["do": "space"]), h.moment())
        for t in ["Movies: 60 MB", "Games: 55 MB", "caches, which apps build again by themselves: 20 MB", "leftovers of Xcode's builds", "holiday.mov in Movies with 60 MB", "Quest.app in Games with 55 MB", "did not look into", "Documents", "the Photos library", "the data of other apps", "Full Disk Access"] { #expect(said.contains(t), "\(t): \(said)") }
        #expect(!said.contains("30 MB") && !said.contains("secret") && !said.contains("more than three months"))
        let all = try h.knack(full: true).serve(Step(["do": "space"]), h.moment())
        #expect(all.contains("Documents: 30 MB") && !all.contains("did not look"))
    }
    @Test func oneFolderAndOldDownloads() throws {
        let h = SpaceHome(); h.file("Downloads/a.bin", days: 200, bytes: 5_000_000); h.file("Downloads/b.bin", days: 2, bytes: 5_000_000); h.file("Movies/m.mov", bytes: 60_000_000)
        #expect(!(try h.knack().serve(Step(["do": "space"]), h.moment()).contains("Old downloads")))
        let said = try h.knack().serve(Step(["do": "space", "in": "downloads"]), h.moment())
        #expect(said.contains("10 MB in Downloads") && said.contains("Old downloads, from more than three months ago, take 5 MB") && !said.contains("m.mov"))
        #expect(try h.knack().serve(Step(["do": "space"]), h.moment()).contains("Old downloads"))       // read once with leave, so macOS does not ask again
        #expect(throws: Trouble.self) { try h.knack().serve(Step(["do": "space", "in": "/etc"]), h.moment()) }
    }
    @Test func stopsInTime() throws {
        let h = SpaceHome(); for i in 0..<30 { h.file("Work/\(i)/f") }
        #expect(try h.knack(seconds: 0).serve(Step(["do": "space"]), h.moment()).contains("I stopped after a few seconds"))
        h.asked = 0; h.stopAfter = 5
        #expect(throws: Halt.self) { try h.knack().serve(Step(["do": "space"]), h.moment()) }
    }
    @Test func privateNames() throws {
        let h = SpaceHome(); h.file("Library/Application Support/Discord/x", bytes: 60_000_000)
        #expect(try h.knack().serve(Step(["do": "space"]), h.moment()).contains("the data of Discord"))
        let m = Moment(store: h.store, isPrivate: { $0.lowercased() == "discord" })
        #expect(!(try h.knack().serve(Step(["do": "space"]), m).contains("Discord")))
    }
    @Test func sizes() {
        #expect(SpaceScan.size(1_250_000_000) == "1.3 GB" && SpaceScan.size(60_000_000) == "60 MB" && SpaceScan.size(2_000_000_000_000) == "2 TB" && SpaceScan.size(999_900_000) == "1 GB")
        #expect(SpaceScan.called("Library/Application Support/Slack") == "the data of Slack" && SpaceScan.called("Movies/Captures") == "Captures in Movies")
    }
}

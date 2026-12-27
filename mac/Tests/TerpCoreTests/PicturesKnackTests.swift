import Foundation
import Testing
@testable import TerpCore

/// Files in a folder of its own, and tools that only make bytes.
private final class PictureDesk {
    let folder = FileManager.default.temporaryDirectory.appendingPathComponent("terp-pictures-\(UUID().uuidString)")
    var chosen: [String] = [], shown: [String] = [], trashed: [String] = [], makes: [PicturesKnack.Make] = [], bound: [String] = [], undo: [() throws -> Void] = []
    var words = "", clip = "old", broken: Set<String> = [], placed: Set<String> = [], opens = true, stopAfter = Int.max
    init(_ files: [(String, Int)]) {
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        for (n, s) in files { let p = path(n); try? Data(count: s).write(to: URL(fileURLWithPath: p)); chosen.append(p) }
    }
    deinit { try? FileManager.default.removeItem(at: folder) }
    func path(_ n: String) -> String { folder.appendingPathComponent(n).path }
    var names: Set<String> { Set((try? FileManager.default.contentsOfDirectory(atPath: folder.path)) ?? []) }
    var tools: PicturesKnack.Tools {
        PicturesKnack.Tools(
            chosen: { self.chosen },
            picture: { p, h in
                if self.broken.contains(PicturesKnack.name(p)) { throw Trouble("the picture could not be opened") }
                self.makes.append(h); let e = h.edge ?? 1000; return Data(count: max(1, e * e / 8))
            },
            bare: { self.placed.contains(PicturesKnack.name($0)) ? (Data(count: 9), PicturesKnack.ending($0)) : nil },
            pdf: { self.bound = $0.map(PicturesKnack.name); return Data(count: 50) },
            lighter: { Data(count: PicturesKnack.size($0) / 2) }, turned: { _, by in Data(count: by) }, pages: { _ in 3 }, text: { _ in self.words },
            copy: { t in let old = self.clip; self.clip = t; return { self.clip = old } },
            opens: { _ in self.opens }, show: { self.shown = $0 },
            trash: { self.trashed.append(PicturesKnack.name($0)); try FileManager.default.removeItem(atPath: $0) }
        )
    }
    func run(_ s: [String: Any]) throws -> String {
        let m = Moment(store: temporary(), practice: false, stopped: { self.makes.count >= self.stopAfter }, keep: { self.undo.append($0) })
        return try PicturesKnack.work(Step(s), tools, m)
    }
}

@Suite struct PicturesKnackTests {
    static func act(_ t: String) -> String? {
        guard let s = PicturesKnack().asked(Reflexes.plain(t), t) else { return nil }
        return ([s["act"] ?? ""] + ["size", "pixels", "way"].compactMap { s[$0] }).joined(separator: "|")
    }
    @Test(arguments: [
        ("Make these small enough to send.", "small"), ("make these pictures small enough to email", "small"), ("can you make these photos smaller", "small"), ("shrink these pictures", "small"), ("compress this PDF", "small"),
        ("make these photos smaller so I can send them", "small"), ("make this PDF small enough to send by email please", "small"), ("make these files smaller", "small"),
        ("make these pictures smaller than 2 MB", "small|2 mb"), ("get this PDF under five megabytes", "small|five megabytes"), ("shrink these to 1.5 MB each", "small|1 5 mb"), ("compress these photos to 500kb", "small|500kb"), ("make these under half a megabyte", "small|half a megabyte"),
        ("resize these pictures to 1200 pixels", "small|1200"),
        ("Turn these into JPEGs", "jpeg"), ("convert these pictures to jpg", "jpeg"), ("convert the selected photos to JPEG files", "jpeg"), ("save this picture as a PNG", "png"), ("turn this screenshot into a jpeg", "jpeg"),
        ("make a PDF out of these pictures", "pdf"), ("Make one PDF from these", "pdf"), ("turn these photos into a PDF", "pdf"), ("put these PDFs together", "pdf"), ("merge these PDFs", "pdf"), ("combine these PDFs into one", "pdf"), ("combine these into one pdf", "pdf"), ("combine these PDFs into a single file", "pdf"),
        ("rotate this left", "turn|left"), ("rotate these pictures to the right", "turn|right"), ("rotate this photo clockwise", "turn|right"), ("rotate it 90 degrees counterclockwise", "turn|left"), ("turn this picture upside down", "turn|around"), ("rotate this PDF by 180 degrees", "turn|around"), ("rotate this 90 degrees to the left", "turn|left"),
        ("take the location out of these photos", "place"), ("remove the GPS data from this picture", "place"), ("strip the location from these", "place"), ("remove the location info from the photos I selected", "place"),
        ("how many pages does this have?", "pages"), ("How many pages does this PDF have?", "pages"), ("how many pages are in these PDFs", "pages"), ("how long is this pdf", "pages"),
        ("read the text in this picture", "read"), ("what does this picture say?", "read"), ("read me the words on this screenshot", "read"), ("copy the text from this image", "copy"), ("extract the text from this photo to my clipboard", "copy"),
    ]) func understood(_ t: String, _ want: String) { #expect(Self.act(t) == want) }

    @Test(arguments: [
        "make this smaller", "make it smaller", "make the window smaller", "make the text smaller", "shrink this", "compress these", "compress these files", "open pictures", "open the pictures folder", "click rotate", "rotate", "rotate this", "rotate left",
        "turn left", "turn this left", "turn it right", "turn this up", "turn it into a poem", "turn these notes into a poem", "turn this into a list", "convert 5 miles to kilometers", "convert this to english", "put this together", "put these files together", "merge these cells", "merge this", "combine these ideas",
        "remove the location from this event", "remove this photo", "delete these pictures", "take these out", "how many pages does the bible have", "how many pages are in moby dick", "how long is this video", "how many pages", "read this", "read the text", "read it out loud", "read this page",
        "what does this say", "what does this mean", "copy this", "copy the text", "search for small pictures", "make a pdf", "make these pictures smaller and send them to Ada", "make a pdf out of these pictures and mail it to Ben", "save this as a pdf", "send these pictures", "take a picture", "make these pictures smaller than 0 MB", "resize these pictures to 12 pixels",
        "turn these pictures into a movie", "how many pictures are these", "write that these photos are too large",
    ]) func leftAlone(_ t: String) { #expect(Self.act(t) == nil) }

    @Test func sizesAreHeard() {
        #expect(PicturesKnack.bytes("2 mb") == 2_000_000); #expect(PicturesKnack.bytes("1 5 mb") == 1_500_000); #expect(PicturesKnack.bytes("1.5 MB") == 1_500_000); #expect(PicturesKnack.bytes("two point five megabytes") == 2_500_000)
        #expect(PicturesKnack.bytes("five hundred kilobytes") == 500_000); #expect(PicturesKnack.bytes("a megabyte") == 1_000_000); #expect(PicturesKnack.bytes("twenty five megs") == 25_000_000)
        #expect(PicturesKnack.bytes("1 kb") == nil); #expect(PicturesKnack.bytes("lots") == nil); #expect(PicturesKnack.bytes("purple mb") == nil)
        #expect(PicturesKnack.weight(840_000) == "840 KB"); #expect(PicturesKnack.weight(1_240_000) == "1.2 MB"); #expect(PicturesKnack.weight(2_000_000) == "2 MB"); #expect(PicturesKnack.weight(14_600_000) == "15 MB"); #expect(PicturesKnack.weight(10) == "1 KB")
    }
    @Test func namesAreFree() {
        let there: Set<String> = ["/a/b small.jpg", "/a/b small 2.jpg"]
        #expect(PicturesKnack.free(beside: "/a/b.heic", tag: " small", ending: "jpg") { there.contains($0) } == "/a/b small 3.jpg")
        #expect(PicturesKnack.free(beside: "/a/b.c.heic", ending: "jpg") { _ in false } == "/a/b.c.jpg")
        #expect(PicturesKnack.free(beside: "/a/" + String(repeating: "ü", count: 126) + ".png", tag: " small", ending: "jpg") { _ in false }.utf8.count < 230)
    }
    @Test func pagesInOrder() { #expect(PicturesKnack.ordered(["/z/page 10.jpg", "/z/Page 2.jpg", "/a/page 1.jpg"]) == ["/a/page 1.jpg", "/z/Page 2.jpg", "/z/page 10.jpg"]) }
    @Test func printedPaths() throws {
        #expect(try PicturesKnack.paths("/a/b.jpg\n/a/c d.jpg\n\n") == ["/a/b.jpg", "/a/c d.jpg"]); #expect(try PicturesKnack.paths("\n") == []); #expect(try PicturesKnack.paths("/a/folder/\n") == ["/a/folder"])
        #expect(throws: Trouble.self) { try PicturesKnack.paths("/a/b\nc.jpg\n") }
    }
    @Test func theBestThatFits() throws {
        var tried: [Int] = []
        let d = try PicturesKnack.fit(500_000) { tried.append($0.edge); return Data(count: $0.edge * $0.edge / 8) }
        #expect(d.count <= 500_000); #expect(tried == [2560, 2048, 1600] || tried == [2048, 1600] || tried.last == 1600)
        #expect(try PicturesKnack.fit(10) { Data(count: $0.edge) }.count == 640)
        #expect(PicturesKnack.budget(paper: false, among: 2) == 2_000_000); #expect(PicturesKnack.budget(paper: false, among: 36) == 500_000)
    }

    @Test func smallerCopies() throws {
        let d = PictureDesk([("b.png", 5_000_000), ("a.heic", 9_000_000), ("tiny.jpg", 100), ("notes.txt", 5)])
        let said = try d.run(["act": "small"])
        #expect(d.names == ["b.png", "a.heic", "tiny.jpg", "notes.txt", "a small.jpg", "b small.jpg"])
        #expect(said.contains("2 copies")); #expect(said.contains("instead of 14 MB")); #expect(said.contains("One picture was small enough")); #expect(said.contains("left out one file"))
        #expect(d.shown.map(PicturesKnack.name) == ["a small.jpg", "b small.jpg"]); #expect(d.makes.allSatisfy { !$0.facts })
        #expect(PicturesKnack.size(d.path("b.png")) == 5_000_000)
        try #require(d.undo.count == 1); try d.undo[0]()
        #expect(d.trashed == ["a small.jpg", "b small.jpg"]); #expect(d.names.count == 4)
        #expect(throws: Trouble.self) { try d.undo[0]() }
    }
    @Test func smallAlready() throws {
        let d = PictureDesk([("a.jpg", 300_000)])
        #expect(try d.run(["act": "small"]) == "It is small enough already: 300 KB."); #expect(d.names == ["a.jpg"]); #expect(d.undo.isEmpty)
    }
    @Test func saysWhenItStaysLarge() throws { let d = PictureDesk([("a.pdf", 30_000_000)]); #expect(try d.run(["act": "small", "size": "2 MB"]).contains("as small as I get it")) }
    @Test func jpegs() throws {
        let d = PictureDesk([("a.heic", 10), ("a.png", 10), ("c.JPG", 10), ("x.webp", 10)]); d.broken = ["x.webp"]
        let said = try d.run(["act": "jpeg"])
        #expect(d.names.isSuperset(of: ["a.jpg", "a 2.jpg", "a.heic", "a.png"])); #expect(d.makes.allSatisfy { $0.facts }); #expect(said.contains("were") || said.contains("was a JPEG already")); #expect(said.contains("“x.webp”"))
    }
    @Test func onePDF() throws {
        let d = PictureDesk([("page 10.jpg", 9), ("page 2.jpg", 9), ("page 1.pdf", 9)])
        let said = try d.run(["act": "pdf"])
        #expect(d.bound == ["page 1.pdf", "page 2.jpg", "page 10.jpg"]); #expect(d.names.contains("Pictures.pdf")); #expect(said.contains("3 pages"))
        let one = PictureDesk([("a.pdf", 9)]); #expect(throws: Trouble.self) { try one.run(["act": "pdf"]) }; #expect(one.names == ["a.pdf"])
    }
    @Test func turned() throws {
        let d = PictureDesk([("a.png", 9), ("b.pdf", 9)])
        _ = try d.run(["act": "turn", "way": "left"])
        #expect(d.names.isSuperset(of: ["a turned.png", "b turned.pdf"])); #expect(d.makes == [.init(turn: 270, ending: "png")])
        #expect(throws: Trouble.self) { try d.run(["act": "turn", "way": "sideways"]) }
    }
    @Test func placeGoes() throws {
        let d = PictureDesk([("a.jpg", 9), ("b.jpg", 9)]); d.placed = ["a.jpg"]
        let said = try d.run(["act": "place"])
        #expect(d.names == ["a.jpg", "b.jpg", "a without location.jpg"]); #expect(said.contains("I made a copy without the location")); #expect(said.contains("One picture had none"))
        let none = PictureDesk([("a.jpg", 9)]); #expect(try none.run(["act": "place"]) == "There is no location in it.")
    }
    @Test func counted() throws {
        let d = PictureDesk([("a.pdf", 9)]); #expect(try d.run(["act": "pages"]) == "It has 3 pages.")
        #expect(try PictureDesk([("a.pdf", 9), ("b.pdf", 9)]).run(["act": "pages"]) == "6 pages in 2 PDFs. “a.pdf” has 3 and “b.pdf” has 3.")
        #expect(throws: Trouble.self) { try PictureDesk([("a.docx", 9)]).run(["act": "pages"]) }
    }
    @Test func readAndCopied() throws {
        let d = PictureDesk([("a.jpg", 9)]); d.words = "Open\nSunday"
        #expect(try d.run(["act": "read"]) == "It says: “Open Sunday”"); #expect(d.clip == "old")
        #expect(try d.run(["act": "copy"]).contains("2 words")); #expect(d.clip == "Open\nSunday"); try d.undo[0](); #expect(d.clip == "old")
        d.words = ""; #expect(try d.run(["act": "read"]) == "I see no words in it.")
        #expect(PicturesKnack.aloud(String(repeating: "word ", count: 400), one: true).count < 620)
    }
    @Test func nothingChosen() { let d = PictureDesk([]); #expect(throws: Trouble.self) { try d.run(["act": "small"]) }; #expect(throws: Trouble.self) { try d.run(["act": "explode"]) } }
    @Test func brokenResultGoesToTheTrash() { let d = PictureDesk([("a.png", 9)]); d.opens = false; #expect(throws: Trouble.self) { try d.run(["act": "jpeg"]) }; #expect(d.trashed == ["a.jpg"]); #expect(d.names == ["a.png"]) }
    @Test func stoppedHalfWayCanBeTakenBack() throws {
        let d = PictureDesk([("a.png", 9), ("b.png", 9), ("c.png", 9)]); d.stopAfter = 2
        #expect(throws: Halt.self) { try d.run(["act": "jpeg"]) }
        #expect(d.names.contains("a.jpg")); #expect(!d.names.contains("c.jpg")); try #require(d.undo.count == 1); try d.undo[0](); #expect(d.names == ["a.png", "b.png", "c.png"])
    }
    @Test func asksBeforeAModelReads() {
        let k = PicturesKnack()
        #expect(k.question(Step(["do": "pictures", "act": "read"]), spoken: "summarize this page") != nil); #expect(k.question(Step(["do": "pictures", "act": "copy"]), spoken: "open mail") != nil)
        #expect(k.question(Step(["do": "pictures", "act": "read"]), spoken: "what does this picture say") == nil); #expect(k.question(Step(["do": "pictures", "act": "small"]), spoken: "x") == nil)
    }
    @Test func practiceAndOtherApps() {
        let s = Step(["do": "pictures", "act": "turn", "way": "left", "from": "words"])
        #expect(throws: Trouble.self) { try PicturesKnack().serve(s, Moment(store: temporary())) }
        #expect(throws: Pass.self) { try PicturesKnack().serve(s, Moment(screen: Fake(form), store: temporary(), practice: false)) }
        #expect(throws: Trouble.self) { try PicturesKnack().serve(Step(["do": "pictures", "act": "small"]), Moment(store: temporary(), practice: false, isPrivate: { $0 == "Finder" })) }
    }
}

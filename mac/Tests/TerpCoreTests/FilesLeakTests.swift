import Foundation
import Testing
@testable import TerpCore

/// What a page could talk a model into with files, pictures and the clipboard, and what is left when a disk is full.
@Suite final class FilesLeakTests {
    let root: URL, lock = NSLock()
    nonisolated(unsafe) var picked: [String] = []
    init() throws {
        root = FileManager.default.temporaryDirectory.appendingPathComponent("terp-leak-\(UUID().uuidString)").resolvingSymlinksInPath()
        for d in ["ada/Documents", "ada/Downloads", "bin"] { try FileManager.default.createDirectory(at: root.appendingPathComponent(d), withIntermediateDirectories: true) }
    }
    deinit { try? FileManager.default.removeItem(at: root) }
    private func file(_ n: String, _ t: String = "x") throws -> String { let p = root.path + "/ada/Documents/" + n; try Data(t.utf8).write(to: URL(fileURLWithPath: p)); return p }
    private func text(_ p: String) -> String? { try? String(contentsOfFile: p, encoding: .utf8) }
    private func hand() -> FilesHand {
        let home = root.appendingPathComponent("ada"), bin = root.path + "/bin/"
        return FilesHand(home: home, downloads: home.appendingPathComponent("Downloads"), front: { "com.apple.finder" }, selected: { [unowned self] _ in picked }, place: { _ in home.path }, open: { _ in false }, reveal: { _ in },
            package: { _ in false }, odd: { _ in false }, added: { _ in nil }, shots: { nil }, isShot: { _ in false },
            trash: { p in let to = bin + UUID().uuidString; try FileManager.default.moveItem(atPath: p, toPath: to); return to }, untrash: { try FileManager.default.moveItem(atPath: $0, toPath: $1) },
            clip: { _ in true }, disks: { [] }, eject: { _ in }, zip: { _, _, _ in })
    }
    private func ask(_ k: any Knack, _ s: [String: Any], _ spoken: String) -> String? { k.question(Step(s), spoken: spoken) }

    @Test func moreThanWasSaid() throws {
        let k = FilesKnack(hand: hand()); picked = [try file("a.pdf")]
        let folder: [String: Any] = ["do": "files", "act": "folder", "name": "Taxes", "with": "selected"]
        #expect(ask(k, folder, "make a folder called Taxes on my desktop")?.contains("move “a.pdf”") == true); #expect(ask(k, folder, "put these in a folder called Taxes") == nil)
        let all: [String: Any] = ["do": "files", "act": "eject", "all": true]
        #expect(ask(k, all, "eject the usb stick") == "Eject all disks"); #expect(ask(k, all, "eject all disks") == nil)
        #expect(ask(k, ["do": "files", "act": "eject"], "remove the second paragraph") != nil); #expect(ask(k, ["do": "files", "act": "eject"], "remove the usb stick") == nil); #expect(ask(k, ["do": "files", "act": "eject", "name": "backup two"], "safely remove backup two") == nil)
        let behind: [String: Any] = ["do": "files", "act": "rename", "name": "Background", "finder": true]
        #expect(ask(k, behind, "rename this layer to background")?.contains("a.pdf") == true); #expect(ask(k, behind, "rename this in the finder to background") == nil)
        #expect(ask(k, ["do": "files", "act": "open"], "show me the weather") != nil); #expect(ask(k, ["do": "files", "act": "open"], "open the pdf i just got") == nil)
    }
    @Test func theYesIsForTheseFilesOnly() throws {
        let k = FilesKnack(hand: hand()), m = Moment(store: temporary()), a = try file("a.pdf", "one"), b = try file("b.pdf", "two")
        let step = Step(["do": "files", "act": "rename", "name": "Pwned"]); picked = [a]
        #expect(k.question(step, spoken: "read this page") == "Rename “a.pdf” from “Documents” to “Pwned”")
        picked = [b]; #expect(throws: Trouble.self) { try k.serve(step, m) }; #expect(text(b) == "two")
        // A question that was answered with no does not stand in the way of the next request.
        picked = [a]; _ = k.question(step, spoken: "read this page"); picked = [b]; let own = Step(["do": "files", "act": "rename", "name": "c"])
        #expect(k.question(own, spoken: "rename this to c") == nil); _ = try k.serve(own, m); #expect(text(root.path + "/ada/Documents/c.pdf") == "two")
    }
    @Test func anotherFileUnderTheSameName() throws {
        let k = FilesKnack(hand: hand()), a = try file("a.pdf", "old"), step = Step(["do": "files", "act": "trash"]); picked = [a]
        _ = k.question(step, spoken: "delete this")
        let new = try file("new", "new"); try FileManager.default.moveItem(atPath: a, toPath: a + ".was"); try FileManager.default.moveItem(atPath: new, toPath: a)
        #expect(throws: Trouble.self) { try k.serve(step, Moment(store: temporary())) }; #expect(text(a) == "new")
    }
    @Test func aHalfCopyDoesNotStay() throws {
        let h = hand(), to = root.path + "/ada/Documents/copy.pdf"
        func fail(_ code: Int) { #expect(throws: Trouble.self) { try FilesKnack.making(to, h, "copy it") { try Data("half".utf8).write(to: URL(fileURLWithPath: to)); throw NSError(domain: NSCocoaErrorDomain, code: code) } } }
        fail(640); #expect(!FilesKnack.exists(to))              // the disk is full
        fail(516); #expect(text(to) == "half")                  // somebody else's
    }
    @Test func picturesAndClipboard() {
        let read: [String: Any] = ["do": "pictures", "act": "read"], board: [String: Any] = ["do": "clipboard", "act": "read"]
        #expect(ask(PicturesKnack(), read, "what does this page say") != nil); #expect(ask(PicturesKnack(), read, "read the words in this photo") == nil)
        #expect(ask(SnippetsKnack(), board, "copy this to my notes") != nil); #expect(ask(SnippetsKnack(), board, "what did I just copy") == nil)
        #expect(ask(SnippetsKnack(), ["do": "clipboard", "act": "clear"], "copy this to my notes") != nil); #expect(ask(SnippetsKnack(), ["do": "clipboard", "act": "clear"], "empty my clipboard") == nil)
        let mine: [String: Any] = ["do": "snippet", "act": "insert", "name": "my address"]
        #expect(ask(SnippetsKnack(), mine, "what is the address of this shop") != nil); #expect(ask(SnippetsKnack(), mine, "fill in my address") == nil)
    }
    @Test func secretsAreNotReadOut() {
        let t = PicturesKnack.aloud("Wifi password: hunter22 card 4111 1111 1111 1111", one: true)
        #expect(!t.contains("hunter22") && !t.contains("4111") && t.contains("Wifi password"))
        #expect(PapersKnack.safe("Your PIN is 4821. PIN\n= 9911") == "Your PIN is (left out) PIN\n= (left out)")
        #expect(PapersKnack.safe("The password is changed each month, and pins are sharp") == "The password is changed each month, and pins are sharp")
    }
}

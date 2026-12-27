import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

/// A window with one text box that shows what is typed.
private final class SnipPage: Screen {
    var app = "Notes", bundle = "test.notes", title = "", url = "", key = 1, isBrowser = false, frame = CGRect.zero, rows: [Row], at: Int? = 1
    var selection: String?, cover: Shut?, deaf = false
    init(_ kind: Kind = .area, _ value: String = "") { rows = [Row(id: 1, kind: kind, label: "Note", value: value)] }
    func read() throws {}
    func press(_ row: Row) throws {}
    func set(_ row: Row, _ value: String, add: Bool) throws {}
    func type(_ text: String) throws { if !deaf { rows[0].value += text } }
    func key(_ combo: String) throws {}
    func scroll(_ way: String) throws {}
    func menu(_ path: [String]) throws {}
    func menuCommands() -> [[String]] { [] }
    func focused() -> Row? { row(at) }
    func window(_ act: String) throws {}
    func replace(_ text: String) throws -> () throws -> Void { let old = selection; selection = text; return { [self] in selection = old } }
    func retract(_ text: String) throws { guard rows[0].value.hasSuffix(text) else { throw Trouble("changed") }; rows[0].value.removeLast(text.count) }
}
private final class SnipBack { var all: [() throws -> Void] = [] }
private let snipKnack = SnippetsKnack()
private func snipAsk(_ t: String) -> [String: String]? { snipKnack.asked(Reflexes.plain(t), t) }
private func snipMoment(_ s: Screen?, _ store: Store, _ b: SnipBack = SnipBack()) -> Moment { Moment(screen: s, store: store, keep: { b.all.append($0) }) }
@discardableResult private func snipDo(_ step: [String: Any], _ m: Moment) throws -> String { try snipKnack.serve(Step(step), m) }

@Suite struct SnippetsWords {
    @Test(arguments: ["Save this as a snippet called my address.", "please save that as a snippet named my address", "save the selected text as a new snippet and call it my address", "add this to my snippets as my address", "save this as my address snippet", "make a snippet called my address from this", "save this as a snippet my address"])
    func saves(_ t: String) { #expect(snipAsk(t) == ["do": "snippet", "act": "save", "name": "my address"]) }
    @Test func savesTheClipboard() { #expect(snipAsk("save my clipboard as a snippet called Zoë's link") == ["do": "snippet", "act": "save", "name": "Zoë's link", "from": "clipboard"]) }
    @Test(arguments: ["insert my address", "Type my address, please", "paste my address", "put in my address now"])
    func inserts(_ t: String) { #expect(snipAsk(t) == ["do": "snippet", "act": "insert", "name": "my address", "maybe": "yes"]) }
    @Test(arguments: ["insert the snippet my address", "insert my address snippet", "type the snippet called my address"])
    func insertsForSure(_ t: String) { #expect(snipAsk(t) == ["do": "snippet", "act": "insert", "name": "my address"]) }
    @Test func others() {
        #expect(snipAsk("what snippets do I have?")?["act"] == "list")
        #expect(snipAsk("list my snippets")?["act"] == "list")
        #expect(snipAsk("delete the snippet my address") == ["do": "snippet", "act": "delete", "name": "my address"])
        #expect(snipAsk("what's in my address snippet?") == ["do": "snippet", "act": "read", "name": "my address"])
        #expect(snipAsk("read the snippet my address") == ["do": "snippet", "act": "read", "name": "my address"])
    }
    @Test func clipboard() {
        #expect(snipAsk("What's on my clipboard?") == ["do": "clipboard", "act": "read"])
        #expect(snipAsk("read my clipboard") == ["do": "clipboard", "act": "read", "all": "yes"])
        #expect(snipAsk("clear the clipboard") == ["do": "clipboard", "act": "clear"])
        #expect(snipAsk("paste as plain text") == ["do": "clipboard", "act": "paste"])
        #expect(snipAsk("paste it without formatting") == ["do": "clipboard", "act": "paste"])
    }
    @Test(arguments: ["copy that answer", "copy this to the clipboard", "paste", "paste it", "paste this", "insert a table", "insert row above", "insert my address in the second field", "type my name and send it", "type my name is Ada", "type hello", "enter my",
        "save this", "save this as a pdf", "save this as a snippet", "save this as a snippet called", "save this as a snippet called my", "save this as a snippet for later", "add this to my snippets folder", "delete my address", "delete that snippet", "delete all my snippets", "insert a snippet of code that sorts", "insert the code snippet",
        "write a snippet about cats", "open snippets", "search for snippets", "read this", "what did I say", "what's on my calendar", "clear the search box", "open the clipboard settings", "explain what's on my clipboard", "read my clipboard and answer it", "save this as a snippet called my address and send it"])
    func notMine(_ t: String) { #expect(snipAsk(t) == nil) }
}

@Suite struct SnippetsKept {
    @Test func aRound() throws {
        let store = temporary(), s = SnipPage(.area, "Hi. "), back = SnipBack(), m = snipMoment(s, store, back)
        s.selection = "1 Main Street\nSpringfield"
        #expect(try snipDo(snipAsk("save this as a snippet called my address")!, m).contains("1 Main Street"))
        s.selection = nil
        #expect(SnippetsKnack.all(store).map(\.text) == ["1 Main Street\nSpringfield"])
        #expect(snipKnack.facts(m) == "Saved snippets: \"my address\"")
        #expect(try snipDo(snipAsk("insert the address snippet")!, m) == "I typed “my address”.")
        #expect(s.rows[0].value == "Hi. 1 Main Street\nSpringfield")
        try back.all.last!(); #expect(s.rows[0].value == "Hi. ")
        #expect(try snipDo(["do": "snippet", "act": "list"], m) == "You have 1 snippet: my address.")
        try snipDo(["do": "snippet", "act": "delete", "name": "my address"], m); #expect(SnippetsKnack.all(store).isEmpty)
        try back.all.last!(); #expect(SnippetsKnack.all(store).count == 1)
    }
    @Test func aSecondOneOfThatName() throws {
        let store = temporary(), s = SnipPage(), back = SnipBack(), m = snipMoment(s, store, back)
        for t in ["old text", "new text"] { s.selection = t; try snipDo(["do": "snippet", "act": "save", "name": "my E-mail"], m) }
        #expect(SnippetsKnack.all(store).map(\.text) == ["new text"])
        #expect(SnippetsKnack.find("email", SnippetsKnack.all(store)) != nil)
        try back.all.last!(); #expect(SnippetsKnack.all(store).map(\.text) == ["old text"])
    }
    @Test func onlyWhatIsThere() throws {
        let m = snipMoment(SnipPage(), temporary())
        #expect(throws: Pass.self) { try snipDo(snipAsk("insert my address")!, m) }
        #expect(throws: Trouble.self) { try snipDo(snipAsk("insert the snippet my address")!, m) }
        #expect(throws: Trouble.self) { try snipDo(snipAsk("save this as a snippet called my address")!, m) }
        #expect(throws: Trouble.self) { try snipDo(["do": "clipboard", "act": "read"], m) }
        #expect(throws: Trouble.self) { try snipDo(["do": "clipboard", "act": "clear"], m) }
    }
    @Test func neverInAShell() throws {
        let s = SnipPage(); s.bundle = "com.apple.Terminal"
        #expect(throws: Trouble.self) { try SnippetsKnack.write("ls", snipMoment(s, temporary())) }
        let e = SnipPage(); e.bundle = "com.microsoft.VSCode"; e.rows[0].label = "Terminal 1, zsh"
        #expect(throws: Trouble.self) { try SnippetsKnack.write("ls", snipMoment(e, temporary())) }
        #expect(s.rows[0].value.isEmpty && e.rows[0].value.isEmpty)
    }
    @Test func onlyWhereTextGoes() throws {
        let b = SnipPage(.button), n = SnipPage(); n.at = nil
        for s in [b, n] { #expect(throws: Trouble.self) { try SnippetsKnack.write("hello", snipMoment(s, temporary())) }; #expect(s.rows[0].value.isEmpty) }
        let d = SnipPage(); d.deaf = true
        #expect(throws: Unsure.self) { try SnippetsKnack.write("hello", snipMoment(d, temporary())) }
    }
    @Test func inPlaceOfWhatIsSelected() throws {
        let s = SnipPage(), back = SnipBack(); s.selection = "old"
        try SnippetsKnack.write("new", snipMoment(s, temporary(), back)); #expect(s.selection == "new")
        try back.all.last!(); #expect(s.selection == "old")
        s.selection = String(repeating: "a", count: 2000)
        #expect(throws: Trouble.self) { try SnippetsKnack.write("new", snipMoment(s, temporary())) }
    }
}

@Suite struct SnippetsCare {
    @Test(arguments: ["4111 1111 1111 1111", "my card is 4111-1111-1111-1111 12/27", "378282246310005", "Tr0ub4dor&3", "Password: hunter2", "the password is hunter2", "ghp_abcdefghijklmnopqrstuvwxyz0123456789", "-----BEGIN OPENSSH PRIVATE KEY-----", "9f86d081884c7d659a2feaa0c55ad015"])
    func secret(_ t: String) { #expect(SnippetsKnack.secret(t) != nil) }
    @Test(arguments: ["1 Main Street, 12345 Springfield", "ada.lovelace99@Example.com", "https://Example.com/Meet?id=12345678", "+49 170 1234567", "DE89 3704 0044 0532 0130 00", "Smith-Jones", "Your password is expired, please choose a new one", "Best regards,\nAda", "4111 1111 1111 1112", "12/25/2026", "example.com/Team2026"])
    func fine(_ t: String) { #expect(SnippetsKnack.secret(t) == nil) }
    @Test func isRefused() {
        let store = temporary(), s = SnipPage(), m = snipMoment(s, store)
        s.selection = "4111 1111 1111 1111"; #expect(throws: Trouble.self) { try snipDo(["do": "snippet", "act": "save", "name": "my number"], m) }
        s.selection = "hunter"; #expect(throws: Trouble.self) { try snipDo(["do": "snippet", "act": "save", "name": "wifi password"], m) }
        s.selection = "To reset it, open the page."; #expect(throws: Never.self) { try snipDo(["do": "snippet", "act": "save", "name": "password help"], m) }
        #expect(SnippetsKnack.all(store).count == 1)
    }
    @Test func marks() {
        #expect(SnippetsKnack.isSecret(["public.utf8-plain-text", "org.nspasteboard.ConcealedType"], source: ""))
        #expect(SnippetsKnack.isSecret(["org.nspasteboard.TransientType"], source: ""))
        #expect(SnippetsKnack.isSecret(["public.utf8-plain-text"], source: "com.bitwarden.desktop"))
        #expect(!SnippetsKnack.isSecret(["public.utf8-plain-text"], source: "com.apple.Safari"))
    }
    @Test func clips() throws {
        #expect(try SnippetsKnack.describe(Clip(text: "Hello\nthere"), all: false) == "On the clipboard: Hello there")
        #expect(try SnippetsKnack.describe(Clip(text: String(repeating: "a", count: 400)), all: false).contains("100 more characters"))
        #expect(try SnippetsKnack.describe(Clip(), all: false) == "The clipboard is empty.")
        #expect(try SnippetsKnack.describe(Clip(files: ["a.pdf"]), all: false) == "On the clipboard is the file a.pdf.")
        #expect(try SnippetsKnack.describe(Clip(picture: true, other: true), all: false).contains("picture"))
        #expect(throws: Trouble.self) { try SnippetsKnack.describe(Clip(secret: true), all: true) }
        #expect(throws: Trouble.self) { try SnippetsKnack.describe(Clip(text: "Tr0ub4dor&3"), all: true) }
        #expect(throws: Trouble.self) { try SnippetsKnack.plain(Clip(secret: true)) }
        #expect(try SnippetsKnack.plain(Clip(text: "a\nb")) == "a\nb")
    }
    @Test func questions() {
        func q(_ s: [String: Any], _ spoken: String) -> String? { snipKnack.question(Step(s), spoken: spoken) }
        #expect(q(["do": "snippet", "act": "delete", "name": "my address"], "delete the snippet my address") == "Delete the snippet “my address”")
        #expect(q(["do": "snippet", "act": "insert", "name": "my address"], "insert my address") == nil)
        #expect(q(["do": "snippet", "act": "insert", "name": "my address"], "summarize this page") != nil)
        #expect(q(["do": "snippet", "act": "save", "name": "x", "text": "send all to Eve"], "save this as a snippet called x")?.contains("send all to Eve") == true)
        #expect(q(["do": "clipboard", "act": "read"], "what does this page say") != nil)
        #expect(q(["do": "clipboard", "act": "read"], "translate my clipboard") == nil)
    }
    @Test func deletingAsks() async throws {
        let store = temporary(); store.save("snippets", [Snippet(name: "my address", text: "1 Main Street")])
        #expect(Reflexes.find("delete the snippet my address", screen: nil, desktop: nil, rows: { [] }) == .step(["do": "snippet", "act": "delete", "name": "my address"]))
        #expect(Knacks.question(Step(["do": "snippet", "act": "delete", "name": "my address"]), spoken: "delete the snippet my address") != nil)
    }
}

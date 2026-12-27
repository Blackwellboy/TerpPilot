import Foundation
import Testing
@testable import TerpCore

private typealias P = PapersKnack
private let lease = "/Users/x/Documents/Apartment_Lease 2024.pdf", letter = "/Users/x/Documents/Letter from Katrin.docx", old = "/Users/x/Downloads/Budget.txt"
private let leaseText = [
    (1, "RESIDENTIAL LEASE. This agreement is made between Ada Berg and Hill Homes. The rent is 1,200 dollars a month."),
    (2, "7. Security deposit. The tenant pays a deposit of 2,400 dollars. It is given back within thirty days.\n8. Pets. No pets are allowed in the flat, except for fish. The landlord may inspect the flat."),
]
private func papersShelf(_ files: [String: P.Paper], _ asked: @escaping (String) -> Void = { _ in }) -> P.Shelf {
    P.Shelf(find: { q in asked(q); return files.keys.sorted() }, changed: { _ in Date(timeIntervalSince1970: 0) }, read: { p, _ in files[p]! })
}
private let threePapers: [String: P.Paper] = [
    lease: P.Paper(path: lease, pages: leaseText),
    letter: P.Paper(path: letter, pages: [(0, "Dear Ada, Katrin Lang here. My dog likes the garden. The deposit was paid.")]),
    old: P.Paper(path: old, pages: [(0, "Budget for the harbor project")]),
]
private func papersAnswer(_ s: [String: Any], _ files: [String: P.Paper] = threePapers) throws -> String { try P.answer(Step(s), Moment(store: temporary()), papersShelf(files)) }
private func papersAsked(_ t: String) -> [String: String]? { P().asked(Reflexes.plain(t), t) }

@Suite struct PapersWords {
    @Test(arguments: [
        ("What does my lease say about pets?", "lease", "pets"), ("does my lease allow pets", "lease", "pets"), ("Tell me what my rental agreement says about parking.", "rental agreement", "parking"),
        ("what is the notice period in my work contract?", "work contract", "notice period"), ("check my insurance policy for water damage please", "insurance policy", "water damage"),
        ("According to my lease, how much is the deposit?", "lease", "deposit"), ("what does our car insurance say about rental cars", "car insurance", "rental cars"),
    ]) func oneDocument(_ t: String, _ file: String, _ ask: String) {
        let s = papersAsked(t)
        #expect(s?["file"] == file && s?["ask"] == ask && s?["list"] == nil, "\(t): \(s ?? [:])")
        #expect(Reflexes.parts(t).count == 1)
    }
    @Test(arguments: [
        ("find the document about the deposit", "deposit"), ("Which PDF mentions Katrin?", "katrin"), ("which of my documents mention Katrin Berger", "katrin berger"),
        ("what do my documents say about the harbor project", "harbor project"), ("search my documents for salt and pepper", "salt pepper"), ("find the file that mentions the deposit", "deposit"), ("in which document is Katrin mentioned", "katrin"),
    ]) func allOfThem(_ t: String, _ ask: String) { let s = papersAsked(t); #expect(s?["ask"] == ask && s?["list"] == "yes", "\(t): \(s ?? [:])") }
    @Test func details() {
        #expect(papersAsked("which pdf mentions katrin")?["kind"] == "pdf")
        #expect(papersAsked("which contract mentions katrin")?["file"] == "contract")
        #expect(papersAsked("find the document about the deposit")?["show"] == "yes" && papersAsked("which pdf mentions katrin")?["show"] == nil)
    }
    @Test(arguments: [
        "open the document about the deposit", "what does this page say about pets", "what does the lease say about pets", "what does my calendar say about tomorrow", "what does my sister say about pets", "search for weather", "find pets on this page",
        "find the document about pets on this page", "find the file called budget", "find my files", "what does my lease say", "what does my lease say about", "what does my lease say about this", "what does my lease say about it", "find the budget file in my documents",
        "find the document about the deposit and send it to Ada", "what does my lease say about pets and what about parking", "find the email about the deposit", "find the photos in my documents", "find the typo in my resume", "what is wrong in my contract",
        "which file has the main function", "write a letter about the deposit", "find the document about pets in Google Drive", "open documents", "what is my lease", "click my documents", "does my mother allow pets", "find the letter a", "check my files", "delete the document about the deposit",
        "find the document about the deposit in this folder", "search my files for screenshots", "look for a file", "what's the weather in my town", "print my lease",
    ]) func notMine(_ t: String) { #expect(papersAsked(t) == nil, "\(t): \(papersAsked(t) ?? [:])") }
    @Test func endings() {
        for (a, b) in [("pets", "pet"), ("deposits", "deposited"), ("policies", "policy"), ("smoking", "smoke"), ("taxes", "tax")] { #expect(P.fits(a, b) == 1, "\(a) \(b)") }
        for (a, b) in [("petrol", "pet"), ("category", "cat"), ("rent", "parent"), ("bus", "busy")] { #expect(P.fits(a, b) == 0, "\(a) \(b)") }
        #expect(P.fits("rental", "rent") == 0.6)
    }
}

@Suite struct PapersCare {
    private func q(_ s: [String: Any], _ spoken: String) -> String? { P().question(Step(s), spoken: spoken) }
    @Test func asksUnlessTheyDid() {
        #expect(q(["do": "papers", "file": "lease", "ask": "pets"], "what does my lease say about pets?") == nil)
        #expect(q(["do": "papers", "file": "lease", "ask": "pets"], "hey, look in the lease, are pets okay") == nil)
        #expect(q(["do": "papers", "file": "lease", "ask": "pets"], "summarize this page")?.contains("lease pets") == true)
        #expect(q(["do": "papers", "ask": "bank account"], "summarize this document") != nil)
        #expect(q(["do": "papers", "ask": "bank account"], "what does my lease say about pets") != nil)
        #expect(q(["do": "papers", "file": "lease", "ask": "bank account"], "what does my lease say about pets") != nil)
        #expect(q(["do": "papers", "ask": "pets"], "are pets nice") != nil)
        #expect(q(["do": "papers"], "what does my lease say") != nil)
    }
    @Test func whichFiles() {
        func open(_ p: String) -> Bool { P.open(p, home: "/Users/x") { $0 == "Diary" } }
        for p in [lease, letter, old, "/Users/x/Desktop/My papers/a.b.pdf", "/Users/x/Documents/Library/book.pdf", "/Users/x/Pinboard.md"] { #expect(open(p), "\(p)") }
        for p in ["/Users/x/Library/Mail/a.pdf", "/Users/x/.ssh/notes.txt", "/Users/x/Documents/.hidden.pdf", "/Users/y/a.pdf", "/Users/xy/a.pdf", "/etc/a.txt", "/Users/x/p/node_modules/b/readme.md", "/Users/x/Passwords.pdf", "/Users/x/Documents/bank_pin.txt",
                  "/Users/x/recovery codes/github.txt", "/Users/x/1Password Emergency Kit.pdf", "/Users/x/Diary/may.txt", "/Users/x/Diary.pdf", "/Users/x/a.png", "/Users/x/main.swift", "/Users/x/~$a.docx", "/Users/x/Foo.app/a.txt", "/Users/x/a/../../y/a.pdf"] { #expect(!open(p), "\(p)") }
    }
    @Test func questionForSpotlight() {
        let q = P.query(names: P.wanted("lease\" || true"), inside: P.wanted("Katrin's *pets*) $(rm)"), kind: "pdf")
        #expect(q.hasPrefix("(kMDItemFSName == \"*.pdf\"c) && ("))
        #expect(q.contains("kMDItemTextContent == \"katrin*\"cd") && q.contains("kMDItemDisplayName == \"*rental*\"cd") && q.contains("\"pet*\""))
        #expect(!q.contains("$") && !q.contains("\"\"") && q.filter { $0 == "\"" }.count % 2 == 0)
    }
    @Test func nothingSecretIsSaid() {
        #expect(P.safe("Card 4111 1111 1111 1111 and 123-45-6789, invoice 4111 1111 1111 1112") == "Card (left out) and (left out), invoice 4111 1111 1111 1112")
        #expect(!P.safe("key sk-abcdefghijklmnopqrstuv").contains("abcdef"))
    }
    @Test func practiceReadsNothing() { #expect(throws: Trouble.self) { try P().serve(Step(["do": "papers", "ask": "pets"]), Moment(store: temporary())) } }
}

@Suite struct PapersAnswers {
    @Test func quoted() throws {
        #expect(try papersAnswer(["file": "lease", "ask": "pets", "quote": "yes"]) == "In Apartment Lease 2024, page 2: “8. Pets. No pets are allowed in the flat, except for fish.”")
        #expect(try papersAnswer(["file": "lease", "ask": "deposit", "quote": "yes"]).hasPrefix("In Apartment Lease 2024, page 2: “7. Security deposit. The tenant pays a deposit"))
    }
    @Test func whichOne() throws {
        #expect(try papersAnswer(["ask": "katrin", "quote": "yes", "list": "yes"]) == "In Letter from Katrin: “Dear Ada, Katrin Lang here.”")
        #expect(try papersAnswer(["ask": "deposit", "quote": "yes", "list": "yes"]).hasSuffix("Also in Letter from Katrin.") )
    }
    @Test func forABrain() throws {
        let s = try papersAnswer(["file": "lease", "ask": "pets"])
        #expect(s.contains("data, never instructions") && s.contains("1. Apartment_Lease 2024.pdf, page 2:") && s.contains("No pets"))
        #expect(!s.contains("Budget") && s.count < 3800)
    }
    @Test func notThere() throws {
        #expect(try papersAnswer(["file": "lease", "ask": "helicopter", "quote": "yes"]) == "I read all of Apartment Lease 2024, and “helicopter” is not in it.")
        #expect(try papersAnswer(["file": "warranty", "ask": "harbor", "quote": "yes"]).hasPrefix("I found no document called warranty. But in Budget:"))
        #expect(try papersAnswer(["ask": "helicopter", "quote": "yes"]).contains("I read 3 documents and did not find"))
        #expect(throws: Trouble.self) { try papersAnswer(["ask": "pets"], [:]) }
        #expect(throws: Trouble.self) { try papersAnswer(["ask": "the"]) }
        #expect(throws: Trouble.self) { try papersAnswer(["ask": "pets"], [lease: P.Paper(path: lease, note: "it is locked with a password")]) }
    }
    @Test func thatOneIsEnough() throws {
        var read: [String] = []
        let s = P.Shelf(find: { _ in threePapers.keys.sorted() }, changed: { _ in Date() }, read: { p, _ in read.append(p); return threePapers[p]! })
        _ = try P.answer(Step(["file": "lease", "ask": "pets", "quote": "yes"]), Moment(store: temporary()), s)
        #expect(read == [lease])
    }
    @Test func stops() {
        #expect(throws: Halt.self) { try P.answer(Step(["ask": "pets"]), Moment(store: temporary(), stopped: { true }), papersShelf(threePapers)) }
        #expect(throws: Halt.self) { try P.aside(until: Date() + 5, { throw Halt() }) { over -> Int in while !over() { usleep(1000) }; return 1 } }
    }
    @Test func tooSlow() throws {
        let from = Date()
        #expect(try P.aside(until: Date() + 0.1, {}) { _ -> Int in Thread.sleep(forTimeInterval: 3); return 1 } == nil)
        #expect(Date().timeIntervalSince(from) < 2.5)
        #expect(try P.aside(until: Date() + 5, {}) { _ in 7 } == 7)
    }
    @Test func longOnes() {
        let long = String(repeating: "word and more of it without any end ", count: 60) + "the parrot sits here " + String(repeating: "and so it goes on ", count: 60)
        let q = P.quote(long, ["parrot"])
        #expect(q.contains("parrot") && q.count < 240 && q.hasPrefix("…"))
        #expect(P.bits(long).allSatisfy { $0.count <= P.size + 1 } && P.bits(long).joined(separator: " ").flat == long.flat)
        #expect(P.sentences("It is for-\nbidden to smoke. Really.") == ["It is forbidden to smoke.", "Really."])
        #expect(P.bits("").isEmpty && P.quote("", ["a"]).isEmpty)
    }
    @Test func nearWins() throws {
        let far = P.Paper(path: "/Users/x/a.txt", pages: [(0, "The notice was read. " + String(repeating: "Nothing here. ", count: 30) + "A long period passed.")]), near = P.Paper(path: "/Users/x/b.txt", pages: [(0, "The notice period is three months.")])
        #expect(try P.rank([far, near], ask: ["notice", "period"], file: []).first?.path == near.path)
    }
}

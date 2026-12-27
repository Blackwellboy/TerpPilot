import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

private let redPenToday = RedPenDay(2026, 12, 23)!
private func redPenFound(_ m: RedPenMails.Mail) -> [RedPenSlip] { RedPen.checks(RedPenLetter(m.body, to: m.to, cc: m.cc, subject: m.subject, files: m.files), redPenToday) }
private func redPenSays(_ body: String) -> [String] { redPenFound(RedPenMails.Mail(body)).map(\.say) }
private func redPenAct(_ t: String) -> String? { RedPenKnack().asked(Reflexes.plain(t), t)?["act"] }
private func redPenServe(_ s: Fake?, _ act: String = "check", hidden: String = "") throws -> String {
    try RedPenKnack(today: { redPenToday }).serve(Step(["do": "redpen", "act": act]), Moment(screen: s, store: temporary(), isPrivate: { $0 == hidden }))
}
private func redPenMail(_ body: String, to: String = "Tim Baker", more: [Row] = []) -> Fake {
    let s = Fake([Row(id: 1, kind: .text, label: "To:"), Row(id: 2, kind: .field, label: "To", value: to), Row(id: 3, kind: .field, label: "Subject", value: "Desk"),
                  Row(id: 4, kind: .area, label: "Message Body", value: body, frame: CGRect(x: 0, y: 100, width: 600, height: 400))] + more)
    s.at = 4; return s
}

@Suite struct RedPenProof {
    @Test func planted() {
        for (name, mail, quote, right) in RedPenMails.bad {
            let f = redPenFound(mail)
            // "I see none in this window" stands for "nothing is attached"
            let fine = f.count == 1 && f[0].quote == quote && (f[0].say.lowercased().contains(right.lowercased()) || f[0].say.contains("does not exist"))
            #expect(fine, "\(name): \(f)")
        }
        #expect(RedPenMails.bad.count == 20 && RedPenMails.good.count == 20)
    }
    @Test func nothingWrong() {
        for (name, mail) in RedPenMails.good + RedPenMails.tricky { let f = redPenFound(mail); #expect(f.isEmpty, "\(name): \(f)") }
    }
    @Test func days() {
        #expect(redPenToday.weekday == 2 && RedPenDay(1970, 1, 1)?.number == 0 && RedPenDay(2000, 3, 1)?.number == 11_017)
        #expect(RedPenDay(2027, 2, 29) == nil && RedPenDay(2028, 2, 29) != nil && RedPenDay(2027, 4, 31) == nil)
        for n in stride(from: -800, to: 40_000, by: 37) { let d = redPenToday.later(n); #expect(d.number == redPenToday.number + n && RedPenDay(d.year, d.month, d.day) == d) }
    }
    @Test func numbers() {
        #expect(RedPen.value("1,200.50") == 1200.5 && RedPen.value("1.200,50") == 1200.5 && RedPen.value("1 200") == 1200 && RedPen.value("$1.200") == 1200)
        #expect(RedPen.written(1639, "1.649,00 €") == "1.639,00 €" && RedPen.written(1234.5, "$1,200") == "$1,234.50" && RedPen.written(240, "$330") == "$240")
    }
    @Test func eachOnceAndTheWorstFirst() {
        #expect(redPenFound(RedPenMails.Mail("the the keys\n\nthe the desk")).map(\.at) == [0])
        #expect(redPenFound(RedPenMails.Mail("Hi Tom,\n\nI put the the keys on Friday the 12th. The plan is attached.")).map(\.kind) == ["name", "file", "day", "twice"])
    }
    @Test func longOnesEnd() {
        for some in ["We talked about the desk, 40 of them, for Monday. Please see the list of 12 May 2027 again.\n", "123 ", "1 + ", "twenty ", "Hi Tom Tom ", "3 x lamp 12.50\nsubtotal 5\n", "(a \"b ", "the meeting is on "] {
            let began = Date(); _ = redPenFound(RedPenMails.Mail(String(repeating: some, count: 30_000 / some.count)))
            #expect(Date().timeIntervalSince(began) < 8, "\(some)")
        }
    }
}

@Suite struct RedPenMore {
    @Test func leftToFillIn() {
        for t in ["Dear Tim, call [your phone number].", "Hi Tim, TODO: the price", "Hi {{first_name}}, welcome", "Lorem ipsum dolor", "Hi <name>, welcome", "The price is [TODO]."] { #expect(redPenSays(t).contains { $0.contains("filled in") || $0.contains("still a") }, "\(t)") }
        for t in ["My TODO list is long.", "the app TODOIST is fine", "press [Enter] to go on", "a <b>bold</b> word", "I still have to do it", "See TODO.md", "see [Your apps](https://apps.example)"] { #expect(redPenSays(t) == [], "\(t)") }
    }
    @Test func breaksOff() {
        #expect(redPenSays("Hi Tim,\n\nplease bring the keys and the\n\nBest,\nSam") == ["A sentence breaks off after “keys and the”."] || redPenSays("Hi Tim,\n\nplease bring the keys and the\n\nBest,\nSam").first?.contains("breaks off after “the keys and the”") == true)
        #expect(redPenSays("Hi Tim, I could not come because").count == 1)
        for t in ["Hi Tim,\n\nplease bring the passport and\n\n- the visa", "What is it for", "Thanks a lot and see you", "the photos were made by Ana and\n\nTim Reed", "we meet at the\ncorner of the street", "Ich rufe dich morgen wieder an", "Let me know what you are up to"] { #expect(redPenSays(t) == [], "\(t)") }
    }
    @Test func neverClosed() {
        #expect(redPenSays("The desk (the big one is here.\n\nSam") == ["The bracket before “the big one” is never closed."])
        #expect(redPenSays("She said \"come at nine and left.") == ["The quotation mark before “come at nine” is never closed."])
        #expect(redPenSays("He said \"yes\" and then \"maybe not and left.") == ["The quotation mark before “maybe not and” is never closed."])
        #expect(redPenSays("She said “come at nine and left.") == ["The quotation mark before “come at nine” is never closed."])
        for t in ["a) one\nb) two", "Nice :) see you :(", "The desk (the big one) is \"fine\".", "A 27\" screen and a 5\" pipe, 24\" too", "(see [1])", "smile (it works :)", "\"First part.\n\n\"Second part.\"", "„Guten Tag“, sagte er", "the range [0, 5)", "if (a) { b(c; }", "'tis the season", "He said \"room 12\" twice, and a 5\" pipe",
                  "“One.\n\n“Two.”"] { #expect(redPenSays(t) == [], "\(t)") }
    }
    @Test func twoWays() {
        #expect(redPenSays("Hi Tim,\n\nthe demo is on Monday at 3 pm in room 4.\n\nSee you there! The demo on Monday at 4 pm will be good.") == ["The demo is Monday at 3 pm in one place and Monday at 4 pm in another."])
        #expect(redPenSays("The deadline is Friday. Please hurry, the deadline is Thursday.").count == 1)
        #expect(redPenSays("The rent is $900. As I said, the rent is $950.") == ["The rent is $900 in one place and $950 in another."])
        for t in ["The meeting is on Monday, not on Tuesday.", "The meeting was on Monday. The meeting is on Tuesday.", "The meeting is on Monday. The new meeting is on Tuesday.", "The call is on Monday for Ana. The call is on Tuesday for Tim.", "The demo is on Monday at 3 pm. The party is on Monday at 4 pm.",
                  "The demo is on Monday at 3 pm. The demo is on Monday at 15:00.", "Lamp:\nthe deposit is $40.\nDesk:\nthe deposit is $50.", "The rent is $900. The deposit is $1800.", "The deadline is Friday or maybe the deadline is Thursday."] { #expect(redPenSays(t) == [], "\(t)") }
    }
    @Test func doubled() {
        #expect(redPenSays("I hope we we can meet.").count == 1)
        for t in ["He had had enough, and that that is so.", "What it is is good.", "The The were a band.", "bye bye, very very good", "je peux nous nous voir"] { #expect(redPenSays(t) == [], "\(t)") }
    }
}

@Suite struct RedPenWordsAsked {
    @Test(arguments: ["Check this before I send it", "Is this ready to send?", "Look over my reply before I send it", "Can I send this like this?", "Did I forget the attachment?", "Check this email for mistakes", "can you please check my e-mail before I send it", "Double check this before it goes out", "is there anything wrong with my email", "Proofread this before I post it"])
    func check(_ t: String) { #expect(redPenAct(t) == "check") }
    @Test(arguments: ["How long is this text?", "how long is my email", "how many words did I write", "How many words are in this message", "how many words have I written so far"]) func length(_ t: String) { #expect(redPenAct(t) == "length") }
    @Test(arguments: ["Read it back to me", "read that back", "read what I wrote", "read my reply back to me", "Read back my message"]) func read(_ t: String) { #expect(redPenAct(t) == "read") }
    @Test(arguments: ["Check this", "Check this out", "Check my email", "Check this and then send it", "Is this ready", "Check the price before I buy it", "Check my answer before I submit it", "Fix the mistakes", "Is this real", "Read this email", "Any typos in this?", "Check the spelling of this", "Send it", "Send this",
                      "How long is this video", "How long is this", "how long is the flight", "how many words does Shakespeare have", "read this", "read it", "read the news", "go back", "put it back", "play it back to me", "check battery", "check mail", "write a note that says check this before I send it", "Check this before I send it and then send it", "is this good", "did I miss the call"])
    func left(_ t: String) { #expect(redPenAct(t) == nil) }
    @Test func throughTheReflexes() {
        #expect(reflex("Check this before I send it") == .step(["do": "redpen", "act": "check"]))
        #expect(Reflexes.parts("check this before I send it").count == 1)
        #expect(reflex("open notifications") == .click(form[3]))
    }
}

@Suite struct RedPenWindow {
    private let body = "Hi Tom,\n\nplease join us on Friday the 12th. The plan is attached.\n\nLamp 40\nArm 120\nTotal 330\n\nBest,\nSam"
    @Test func says() throws {
        let s = redPenMail(body), t = try redPenServe(s)
        #expect(t == "It starts with Hi Tom, but it goes to Tim Baker. Also: you mention an attachment, but I see none in this window; the total says 330, but it adds up to 160; you wrote Friday the 12th, but that day is a Tuesday.")
        #expect(s.did.isEmpty && s.rows[3].value == body)
    }
    @Test func attached() throws {
        let t = "Hi Tim,\n\nplease find attached the report.\n\nSam"
        #expect(try redPenServe(redPenMail(t)).contains("I see none"))
        #expect(try !redPenServe(redPenMail(t, more: [Row(id: 9, kind: .button, label: "report.pdf, 24 KB")])).contains("attachment"))
        #expect(try !redPenServe(redPenMail(t + "\n\u{fffc}")).contains("attachment"))
        #expect(try !redPenServe(redPenMail(t, more: [Row(id: 9, kind: .image, label: "plan", frame: CGRect(x: 10, y: 200, width: 50, height: 50))])).contains("attachment"))
        // Its name in the text itself is no file.
        #expect(try redPenServe(redPenMail(t, more: [Row(id: 9, kind: .text, label: "report.pdf", frame: CGRect(x: 10, y: 200, width: 50, height: 10))])).contains("I see none"))
        let short = redPenMail(t); short.partial = true
        #expect(try !redPenServe(short).contains("attachment"))
        // A chat is no mail, and its files are somewhere else.
        #expect(try !redPenServe(Fake([Row(id: 1, kind: .area, label: "Message", value: t)])).contains("attachment"))
    }
    @Test func toWhom() throws {
        let area = Row(id: 9, kind: .area, label: "Body", value: "Hi Tom,\n\nthe desk arrives next week."), box = Row(id: 3, kind: .field, label: "To recipients")
        #expect(try redPenServe(Fake([Row(id: 1, kind: .text, label: "To"), Row(id: 2, kind: .text, label: "Tim Baker"), box, area])).contains("Tim Baker"))
        #expect(try redPenServe(Fake([Row(id: 1, kind: .text, label: "To"), Row(id: 2, kind: .text, label: "Tom Reed"), box, area])).hasPrefix("I found no"))
        // Names in the list beside it are nobody it goes to.
        #expect(try redPenServe(Fake([Row(id: 2, kind: .text, label: "Julia Weiss"), box, area])).hasPrefix("I found no"))
    }
    @Test func which() throws {
        let long = Row(id: 1, kind: .area, label: "Post", value: "I put the the keys on your desk, in the box."), other = Row(id: 2, kind: .area, label: "Notes", value: "We talked about the the lamp and more of it.")
        #expect(try redPenServe(Fake([long])).contains("“the” stands there twice"))
        #expect(try redPenServe(Fake([long, other])).hasPrefix("Click into"))
        let s = Fake([long, other]); s.at = 2
        #expect(try redPenServe(s).contains("twice"))
        #expect(try redPenServe(Fake([Row(id: 1, kind: .field, label: "Search", value: "the the long words I look for")])).hasPrefix("Click into"))
        #expect(throws: Trouble.self) { try redPenServe(nil) }
        #expect(throws: Trouble.self) { try redPenServe(Fake([long]), hidden: "Notes") }
        #expect(throws: Pass.self) { try redPenServe(Fake([]), "length") }
        #expect(throws: Pass.self) { try redPenServe(Fake([]), "read") }
    }
    @Test func mailApp() throws {
        let s = Fake([Row(id: 1, kind: .field, label: "To:", value: "Tim Baker"), Row(id: 2, kind: .field, label: "Subject:", value: "Desk"), Row(id: 3, kind: .text, label: "Hi Tom,", web: true), Row(id: 4, kind: .text, label: "I like the", web: true), Row(id: 5, kind: .text, label: "desk", web: true)])
        s.bundle = "com.apple.mail"
        #expect(try redPenServe(s) == "It starts with Hi Tom, but it goes to Tim Baker.")
    }
    @Test func lengthAndReading() throws {
        let s = redPenMail("Hi Tim,\n\nall is well - really.")
        #expect(try redPenServe(s, "length") == "That is 6 words and 30 characters, less than a minute to read.")
        #expect(try redPenServe(s, "read") == "Hi Tim,\nall is well - really.")
        #expect(RedPenKnack.length(String(repeating: "word ", count: 700)).contains("about 3 minutes"))
        let t = RedPenKnack.reading(String(repeating: "One two three. ", count: 300))
        #expect(t.count < 1600 && t.hasSuffix("of 900 words.") && t.contains("three.\nThat was the beginning"))
    }
}

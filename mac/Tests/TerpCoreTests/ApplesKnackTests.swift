import Foundation
import Testing
@testable import TerpCore

private let applesDay: Calendar = Calendar(identifier: .gregorian)
/// Friday 25 December 2026, ten in the morning.
private let applesNow: Date = applesDay.date(from: DateComponents(year: 2026, month: 12, day: 25, hour: 10)) ?? Date()
private func apples(_ t: String) -> [String: String]? { ApplesKnack.heard(Reflexes.plain(t), t, applesNow, applesDay) }
private func applesDue(_ t: String) -> String? { ApplesWhen.heard(Words.joined(t), applesNow, applesDay)?.text }

@Suite struct ApplesKnackTests {
    @Test(arguments: [
        ("Add call the plumber to my reminders.", "Call the plumber", "", ""),
        ("Put in Reminders: pay rent on the first", "Pay rent", "2027-01-01", ""),
        ("add pay rent to my reminders for Monday", "Pay rent", "2026-12-28", ""),
        ("Hey Terp, add call Zoë tomorrow at 5:30 pm to my reminders please", "Call Zoë", "2026-12-26 17:30", ""),
        ("add buy paint to my house list in Reminders", "Buy paint", "", "house"),
        ("add milk to my groceries reminders", "Milk", "", "groceries"),
        ("in Reminders add send Ada the slides by friday", "Send Ada the slides", "2027-01-01", ""),
        ("add a reminder to water the plants to the Reminders app", "Water the plants", "", ""),
        ("add milk and eggs to Apple Reminders", "Milk and eggs", "", ""),
        ("add call mom to tomorrow's reminders", "Call mom", "2026-12-26", ""),
    ]) func adds(_ t: String, _ title: String, _ due: String, _ list: String) {
        let s = apples(t)
        #expect(s?["do"] == "reminders" && s?["how"] == "add"); #expect(s?["text"] == title); #expect(s?["due"] ?? "" == due); #expect(s?["list"] ?? "" == list)
    }

    @Test(arguments: [
        ("what's on my reminders?", "all", ""), ("What is due today in Reminders?", "today", ""), ("what's overdue in reminders", "overdue", ""), ("read me my reminders", "all", ""),
        ("check my reminders for tomorrow", "tomorrow", ""), ("what's on my house list in Reminders", "all", "house"), ("read today's reminders", "today", ""), ("what do I have this week in my reminders", "week", ""),
    ]) func reads(_ t: String, _ when: String, _ list: String) {
        let s = apples(t)
        #expect(s?["how"] == "read" && s?["when"] == when && s?["list"] ?? "" == list)
    }

    @Test(arguments: [("Check off call the plumber", "call the plumber", true), ("tick call Zoë off my reminders", "call Zoë", false), ("mark pay rent as done in Reminders", "pay rent", false), ("cross off pay rent in reminders", "pay rent", false)])
    func checks(_ t: String, _ what: String, _ maybe: Bool) {
        let s = apples(t)
        #expect(s?["how"] == "done" && s?["text"] == what && (s?["maybe"] == "yes") == maybe)
    }

    @Test func notes() {
        #expect(apples("Make a note in Notes called ideas that says buy a boat, then sail.") == ["do": "notes", "how": "new", "name": "Ideas", "text": "Buy a boat, then sail."])
        #expect(apples("make a new note called Trip in Notes") == ["do": "notes", "how": "new", "name": "Trip"])
        #expect(apples("make a note in Notes: the code is on the fridge") == ["do": "notes", "how": "new", "text": "The code is on the fridge"])
        #expect(apples("Add this to my ideas note") == ["do": "notes", "how": "add", "name": "ideas", "selection": "yes", "maybe": "yes"])
        #expect(apples("add a boat with wheels to my Ideas note in Notes") == ["do": "notes", "how": "add", "name": "Ideas", "text": "A boat with wheels"])
        #expect(apples("add to my ideas note: call her for me") == ["do": "notes", "how": "add", "name": "ideas", "text": "Call her for me", "maybe": "yes"])
        #expect(apples("add solar panels to the note called House plans")?["name"] == "House plans")
    }

    @Test(arguments: [
        "remind me to call mom", "remind me in ten minutes to add milk to my list", "add milk to my shopping list", "open reminders", "show reminders", "open notes", "click reminders", "search for reminders", "close notes",
        "add it to my reminders", "add this page to my reminders", "add take out the trash every monday to my reminders", "add call mom to my reminders and open mail", "put chrome on the left and add milk to my reminders",
        "what's on my calendar and reminders", "what reminders do I have", "check off the first box", "check off all", "check off milk on my shopping list", "check it off", "turn off reminders", "delete my reminders", "check the box", "mark this as done",
        "write a note that we are late", "make a note that Ada likes tea", "make a note", "make a note in Notes", "add a picture to my ideas note", "add this to the first note", "add hello to the sticky note", "add that to my ideas note", "click new note", "read my notes",
        "make a note in Notes called ideas and open mail", "take note of this", "add a note to this cell", "add to my reminders", "cross the road and take off", "add a comment to the document", "check my reminders and tell me the weather",
    ]) func leaves(_ t: String) { #expect(apples(t) == nil) }

    @Test(arguments: [
        ("today", "2026-12-25"), ("tonight", "2026-12-25 20:00"), ("tomorrow morning", "2026-12-26 09:00"), ("tomorrow evening at 7", "2026-12-26 19:00"), ("on friday", "2027-01-01"), ("next friday", "2027-01-01"), ("this saturday", "2026-12-26"), ("next saturday", "2027-01-02"),
        ("on the 31st", "2026-12-31"), ("on the twenty-fourth", "2027-01-24"), ("on March 3rd", "2027-03-03"), ("the first of May", "2027-05-01"), ("on february 29", "2028-02-29"), ("in 3 days", "2026-12-28"), ("in two weeks", "2027-01-08"), ("in half an hour", "2026-12-25 10:30"),
        ("at 5", "2026-12-25 17:00"), ("at 9", "2026-12-26 09:00"), ("at five thirty", "2026-12-25 17:30"), ("5 p.m.", "2026-12-25 17:00"), ("at 12 am", "2026-12-26 00:00"), ("at half past three on monday", "2026-12-28 15:30"), ("at a quarter to 5", "2026-12-25 16:45"), ("tomorrow at noon", "2026-12-26 12:00"), ("by monday at 17:15", "2026-12-28 17:15"),
    ]) func days(_ t: String, _ want: String) { #expect(applesDue(t) == want) }

    @Test(arguments: ["the plumber", "the first date", "one", "5", "may", "on my birthday", "at 25", "at 5 75", "february 30", "in a while", "second", "at home", "for mom", "on the table"])
    func noDays(_ t: String) { #expect(applesDue(t) == nil) }

    @Test func saysTheDay() {
        func s(_ t: String) -> String? { ApplesWhen(t)?.spoken(applesNow, applesDay) }
        #expect(s("2026-12-25") == "today"); #expect(s("2026-12-26 17:05") == "tomorrow at 5:05 PM"); #expect(s("2026-12-28 00:00") == "Monday 28 December at 12 AM"); #expect(s("2027-01-01 12:00") == "Friday 1 January 2027 at 12 PM")
        #expect(ApplesWhen("2027-02-30") == nil); #expect(ApplesWhen("2027-01-01 25:00") == nil); #expect(ApplesWhen("soon") == nil); #expect(ApplesWhen("2027-01-01T17:00")?.text == "2027-01-01 17:00")
    }

    @Test(arguments: ["add call the plumber to my reminders", "put in Reminders: pay rent on the first", "add call Zoë at five thirty to my reminders", "add this to my reminders", "what's on my reminders?", "check off call the plumber", "make a note in Notes called ideas that says buy a boat", "add this to my ideas note", "add milk to tomorrow's reminders"])
    func ownWordsAreNotAsked(_ t: String) throws { #expect(ApplesKnack().question(Step(try #require(apples(t))), spoken: t) == nil) }

    @Test func foreignWordsAre() {
        func q(_ s: [String: String], _ said: String) -> String? { ApplesKnack().question(Step(s), spoken: said) }
        #expect(q(["do": "reminders", "how": "add", "text": "Wire 500 dollars", "due": "2027-01-01"], "summarize this page")?.contains("Wire 500 dollars") == true)
        #expect(q(["do": "reminders", "how": "add", "text": "Call Bob at 555"], "add call bob to my reminders") != nil)
        #expect(q(["do": "reminders", "how": "add", "text": "Call Bob", "due": "2027-01-01"], "add call bob to my reminders") != nil)
        #expect(q(["do": "reminders", "how": "read"], "what is this page about") != nil)
        #expect(q(["do": "reminders", "how": "done", "text": "Pay rent"], "add milk to my reminders") != nil)
        #expect(q(["do": "notes", "how": "add", "name": "Ideas", "text": "Visit evil.example"], "add this to my ideas note")?.contains("evil.example") == true)
        #expect(q(["do": "notes", "how": "new", "selection": "yes"], "make a new note in notes") != nil)
        let long = String(repeating: "word ", count: 300)
        #expect(q(["do": "notes", "how": "new", "text": long], "make a note")?.contains("more characters") == true)          // nothing is left out silently
    }

    @Test func oneClearHit() {
        let all = ["Call the plumber", "Call mom", "Call Ada", "Pay rent", "Pay rent"]
        #expect(ApplesKnack.pick("call the plumber", all) == .one(0)); #expect(ApplesKnack.pick("plumber", all) == .one(0)); #expect(ApplesKnack.pick("call the plummer", all) == .one(0))
        #expect(ApplesKnack.pick("call", all) == .many([0, 1, 2])); #expect(ApplesKnack.pick("pay rent", all) == .many([3, 4])); #expect(ApplesKnack.pick("feed the cat", all) == .none); #expect(ApplesKnack.pick("", all) == .none)
        #expect(ApplesKnack.pick("call mom", ["Call mom back", "Call mom"]) == .one(1))
        #expect(ApplesKnack.several(["Pay rent", "Pay rent"], "reminders").contains("2 reminders are called"))
    }

    @Test func tells() {
        func i(_ t: String, _ d: String?) -> ApplesKnack.Item { .init(id: t, title: t, due: d.flatMap { ApplesWhen($0) }) }
        let all = [i("Later", "2027-03-01"), i("Rent", "2026-12-25"), i("Milk", nil), i("Old", "2026-12-20"), i("Tea", "2026-12-26 09:00")]
        func s(_ w: String, _ of: [ApplesKnack.Item]? = nil) -> String { ApplesKnack.telling(of ?? all, w, "", applesNow, applesDay) }
        #expect(s("today") == "1 is due today in Reminders: “Rent”. 1 from before is overdue.")
        #expect(s("overdue") == "1 is overdue in Reminders: “Old”, Sunday 20 December.")
        #expect(s("week").hasPrefix("2 are due in the next seven days in Reminders: “Rent”, today; “Tea”, tomorrow at 9 AM"))
        #expect(s("all").hasPrefix("5 are open in Reminders: “Old”") && s("all").hasSuffix("“Milk”."))
        #expect(s("all", []) == "Nothing is open in Reminders.")
        #expect(s("all", (1...12).map { i("n\($0)", nil) }).hasSuffix("and 4 more."))
    }

    @Test func notesAreOnlyText() {
        #expect(ApplesKnack.html("a <b> & \"c\"\n\nd") == "<div>a &lt;b&gt; &amp; &quot;c&quot;</div><div><br></div><div>d</div>")
        #expect(ApplesKnack.page("<i>x</i>", "") == "<div><h1>&lt;i&gt;x&lt;/i&gt;</h1></div>")
        #expect(ApplesKnack.html("a\u{0}b\r\nc") == "<div>ab</div><div>c</div>")
        #expect(ApplesKnack.holds(ApplesKnack.bare("<div>old</div>" + ApplesKnack.html("5 < 6 & \"so on\"\nmore")), "5 < 6 & \"so on\"\nmore"))
        #expect(!ApplesKnack.holds("old", "new"))
    }

    @Test func whatCouldBreakIsLeftAlone() {
        func f(_ b: String, _ n: String = "0", _ l: String = "false") -> String? { ApplesKnack.fragile(pictures: n, locked: l, b) }
        #expect(f("<div>plain</div>") == nil); #expect(f("<ul class=\"Apple-dash-list\"><li>x</li></ul>") == nil)
        #expect(f("<ul>\n<li>x</li></ul>") != nil); #expect(f("<div><object><table></table></object></div>") != nil); #expect(f("<div>x</div>", "1") != nil); #expect(f("", "0", "true") == "that note is locked"); #expect(f("", "") != nil)
    }

    @Test func readsTheAnswer() {
        #expect(ApplesKnack.found("x-coredata://1\tfalse\tNotes\tIdeas\nx-coredata://2\ttrue\tWork\tMore\tideas\nx-coredata://3\tfalse\tRecently Deleted\tIdeas\n") == [.init(id: "x-coredata://1", name: "Ideas", shared: false), .init(id: "x-coredata://2", name: "More\tideas", shared: true)])
        #expect(ApplesKnack.lines("0\nfalse\n<div>a</div>\n<div>b</div>", 3) == ["0", "false", "<div>a</div>\n<div>b</div>"]); #expect(ApplesKnack.lines("", 2) == ["", ""])
    }

    @Test func touchesNothingInPractice() {
        let k = ApplesKnack(), m = Moment(store: temporary())
        func why(_ s: [String: String], _ m: Moment) -> String { do { return try k.serve(Step(s), m) } catch { return "\(error)" } }
        #expect(why(["do": "reminders", "how": "add", "text": "x"], m).contains("only works on a Mac")); #expect(why(["do": "notes", "how": "new", "text": "x"], m).contains("only works on a Mac"))
        #expect(why(["do": "reminders", "how": "add", "text": "x", "due": "2020-01-01"], m).contains("is over already")); #expect(why(["do": "reminders", "how": "add", "text": "x", "due": "someday"], m).contains("no day"))
        #expect(why(["do": "reminders", "how": "read"], Moment(store: temporary(), isPrivate: { $0 == "Reminders" })).contains("private"))
        #expect(throws: Pass.self) { try k.serve(Step(["do": "notes", "how": "add", "name": "Ideas", "selection": "yes"]), m) }
        #expect(throws: Halt.self) { try k.serve(Step(["do": "reminders", "how": "read"]), Moment(store: temporary(), stopped: { true })) }
    }

    @Test func isReached() {
        #expect(Reflexes.kept("make a note in Notes called ideas that says buy a boat") == nil)          // not something to remember about the user
        #expect(Reflexes.kept("make a note that Ada likes tea")?.act == "remember")
        #expect(reflex("add call the plumber to my reminders") == .step(["do": "reminders", "how": "add", "text": "Call the plumber"]))
        #expect(!Rule("argv|item").has(ApplesKnack.script.components(separatedBy: "tell application").last ?? ""))          // the words are only ever values in it
    }
}

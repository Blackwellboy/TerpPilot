import Foundation
import Testing
@testable import TerpCore

// It is Wednesday, December 23, 2026, two in the afternoon, in New York, unless a test says otherwise.

private final class AgendaClock: @unchecked Sendable {
    var now: Date, cal: Calendar
    init(_ y: Int = 2026, _ mo: Int = 12, _ d: Int = 23, _ h: Int = 14, _ mi: Int = 0, zone: String = "America/New_York") {
        var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(identifier: zone)!; cal = c
        now = c.date(from: DateComponents(year: y, month: mo, day: d, hour: h, minute: mi))!
    }
    var knack: AgendaKnack { AgendaKnack(now: { self.now }, calendar: { self.cal }) }
    func go(_ y: Int, _ mo: Int, _ d: Int, _ h: Int, _ mi: Int, _ s: Int = 1) { now = cal.date(from: DateComponents(year: y, month: mo, day: d, hour: h, minute: mi, second: s))! }
    func asked(_ t: String) -> [String: String]? { knack.asked(Reflexes.plain(t), t) }
    /// "12-24 06:30 alarm laundry, weekdays"
    func plan(_ t: String) -> String? {
        guard let a = asked(t), a["kind"] != nil, a["cancel"] == nil, let p = try? AgendaKnack.plan(Step(a), now: now, cal) else { return nil }
        let c = cal.dateComponents([.year, .month, .day, .hour, .minute], from: p.at)
        return (c.year == 2026 ? "" : "\(c.year!)-") + String(format: "%02d-%02d %02d:%02d", c.month!, c.day!, c.hour!, c.minute!) + " \(p.kind.rawValue)" + (p.what.isEmpty ? "" : " \(p.what)") + (p.days.map { ", " + AgendaTime.written($0) } ?? "")
    }
}
private final class AgendaBack { var all: [() throws -> Void] = [] }

@Suite struct AgendaWords {
    @Test(arguments: [
        ("Wake me at half past six.", "12-24 06:30 alarm"), ("wake me up at six thirty", "12-24 06:30 alarm"), ("wake me at seven", "12-24 07:00 alarm"), ("Wake me at 0700", "12-24 07:00 alarm"), ("Wake me at 6:45am", "12-24 06:45 alarm"),
        ("Wake me up tomorrow at half past six in the morning", "12-24 06:30 alarm"), ("can you wake me up at 6 please", "12-24 06:00 alarm"), ("wake me at noon", "12-24 12:00 alarm"), ("Set an alarm for 7 a.m.", "12-24 07:00 alarm"),
        ("set an alarm for quarter to seven tomorrow", "12-24 06:45 alarm"), ("set an alarm for tomorrow at 7", "12-24 07:00 alarm"), ("set an alarm for 5 pm called laundry", "12-23 17:00 alarm laundry"), ("set a 6 am alarm", "12-24 06:00 alarm"),
        ("set an alarm for every weekday at 6:45", "12-24 06:45 alarm, weekdays"), ("set a daily alarm for 8", "12-24 08:00 alarm, daily"), ("wake me every Saturday at ten", "12-26 10:00 alarm, sat"), ("set my alarm to 6:30", "12-23 18:30 alarm"),
        ("wake me at 7 from Monday to Friday", "12-24 07:00 alarm, weekdays"), ("wake me in twenty minutes", "12-23 14:20 alarm"), ("set an alarm for an hour and a half", "12-23 15:30 alarm"),
        ("Remind me at six to take the pizza out.", "12-23 18:00 reminder to take the pizza out"), ("Remind me tomorrow at 9 to call Sam", "12-24 09:00 reminder to call Sam"), ("Remind me to call Mom at five o'clock", "12-23 17:00 reminder to call Mom"),
        ("remind me at 17:30 to take out the trash", "12-23 17:30 reminder to take out the trash"), ("Remind me tomorrow to call at nine in the morning", "12-24 09:00 reminder to call"), ("remind me on Friday at 3 to pick up the kids", "12-25 15:00 reminder to pick up the kids"),
        ("remind me on Friday to pay the rent", "12-25 09:00 reminder to pay the rent"), ("remind me on Monday morning to call Sam", "12-28 09:00 reminder to call Sam"), ("remind me on December 31st at noon to order the cake", "12-31 12:00 reminder to order the cake"),
        ("remind me on the 31st to pay the rent", "12-31 09:00 reminder to pay the rent"), ("remind me on 24 December at 5 pm to wrap the presents", "12-24 17:00 reminder to wrap the presents"), ("remind me on March 3 at 10:15 to renew the domain", "2027-03-03 10:15 reminder to renew the domain"),
        ("remind me on February 29 at 9 to celebrate", "2028-02-29 09:00 reminder to celebrate"), ("Remind me every day at nine to take my pills", "12-24 09:00 reminder to take my pills, daily"), ("every day at nine remind me to take my pills", "12-24 09:00 reminder to take my pills, daily"),
        ("remind me every day to take my pills at nine", "12-24 09:00 reminder to take my pills, daily"), ("remind me every Monday and Thursday at 6 pm to go to the gym", "12-24 18:00 reminder to go to the gym, mon,thu"), ("remind me on Tuesdays at 8 pm to put the bins out", "12-29 20:00 reminder to put the bins out, tue"),
        ("remind me every hour to drink water", "12-23 15:00 reminder to drink water"), ("remind me every 45 minutes to stand up", "12-23 14:45 reminder to stand up"), ("remind me in three days to call the bank", "12-26 14:00 reminder to call the bank"),
        ("remind me in two weeks at 10 am to call the bank", "2027-01-06 10:00 reminder to call the bank"), ("remind me tonight at eight to watch the game", "12-23 20:00 reminder to watch the game"), ("remind me at eight tonight to watch the game", "12-23 20:00 reminder to watch the game"),
        ("remind me at midnight to post it", "12-24 00:00 reminder to post it"), ("remind me the day after tomorrow at 4 pm about the dentist", "12-25 16:00 reminder the dentist"), ("tomorrow at 10 remind me to call the plumber", "12-24 10:00 reminder to call the plumber"),
        ("set a reminder to feed the cat at 6 pm", "12-23 18:00 reminder to feed the cat"), ("remind me at twenty past four that the oven is on", "12-23 16:20 reminder the oven is on"), ("remind me at 1 in the morning to check the upload", "12-24 01:00 reminder to check the upload"),
        ("remind me tomorrow night at 12 to go to bed", "12-25 00:00 reminder to go to bed"), ("remind me at 5 to be home at 6", "12-23 17:00 reminder to be home at 6"), ("remind me to buy a ticket for Friday at five", "12-23 17:00 reminder to buy a ticket for Friday"),
        ("remind me on Wednesday at 1 pm to call", "12-30 13:00 reminder to call"), ("remind me at five to call mom and buy milk", "12-23 17:00 reminder to call mom and buy milk"),
        ("Every weekday at nine, open my calendar.", "12-24 09:00 run open my calendar, weekdays"), ("open my calendar every weekday at nine", "12-24 09:00 run open my calendar, weekdays"), ("Every morning, open Mail and read me the new ones", "12-24 09:00 run open Mail and read me the new ones, daily"),
        ("at six, open my calendar", "12-23 18:00 run open my calendar"), ("tomorrow at 8 am play some jazz", "12-24 08:00 run play some jazz"), ("every hour check my mail", "12-23 15:00 run check my mail"),
    ]) func understood(_ t: String, _ want: String) { #expect(AgendaClock().plan(t) == want); #expect(Reflexes.parts(t).count == 1) }

    @Test(arguments: ["remind me in ten minutes to call mom", "remind me to check the oven in 5 minutes", "set a timer for ten minutes", "Set a timer for 8 seconds for the pasta.", "cancel the timer", "remind me at nine to call Ana in the evening",
                      "remind me in the morning to check the page", "remind me tomorrow to call", "remind me to send the video to Sam in the morning", "remind me every day to take my pills", "set an alarm", "wake me up", "remind me next Friday at 3 to call",
                      "remind me every month on the 3rd to pay rent", "remind me about this at five", "remind me at 25:00 to call", "remind me on February 30 at 9 to call", "wake me at 7 and play music", "remind me at five to turn off the alarm",
                      "remind me tomorrow morning at 7 pm to call", "set the alarm on the page to seven", "play the alarm song at 7", "remind me when the download is done", "remind me at five", "remind me to buy four tickets", "remind me at five to call mom tomorrow",
                      "remind me on Friday at midnight to post", "remind me every other day at nine to run", "set the time to 7", "wake me when it is done", "what is a wake word", "remind me at five to call mom and play music",
                      "open calendar", "open my calendar", "search for flights every Monday at nine", "play the song at seven", "tomorrow at nine add a meeting with Sam", "on Friday at three show me flights", "every day at nine I go running", "every day, open my calendar",
                      "one open mail", "for six open mail", "tomorrow open my calendar", "every weekday at nine open this page", "write every day at nine in the note", "open the file from Monday at nine", "open mail and play music every day at nine", "tonight play some music",
                      "delete the paragraph about the alarm", "remove the reminder icon", "delete the alarm page", "stop", "stop the music", "stop playing music", "stop the alarm", "don't open it", "how long is the video", "how long does it take", "what is the time", "click alarm", "open the alarm app",
                      "snooze the email", "my alarm went off at seven", "at the top click home", "in the box type hello", "today was good", "do it", "the second one"])
    func leftAlone(_ t: String) { #expect(AgendaClock().asked(t) == nil) }

    @Test(arguments: [("what alarms do I have?", ["list": "alarm"]), ("Do I have any reminders?", ["list": "reminder"]), ("show me my alarms", ["list": "alarm"]), ("When does my alarm go off?", ["list": "alarm"]),
                      ("cancel the 6:45 alarm", ["cancel": "6 45", "kind": "alarm"]), ("Cancel my 7 am alarm.", ["cancel": "7 am", "kind": "alarm"]), ("delete the alarm", ["cancel": "it", "kind": "alarm"]), ("cancel all my alarms", ["cancel": "all", "kind": "alarm"]),
                      ("cancel the reminder to call Sam", ["cancel": "to call sam", "kind": "reminder"]), ("cancel my quarter to seven alarm", ["cancel": "quarter to seven", "kind": "alarm"]), ("stop reminding me to take my pills", ["cancel": "to take my pills", "kind": "reminder"]),
                      ("stop opening my calendar every weekday", ["cancel": "open my calendar every weekday", "kind": "run"]), ("don't play jazz every morning anymore", ["cancel": "play jazz every morning", "kind": "run"]), ("stop waking me up at seven", ["cancel": "at seven", "kind": "alarm"]),
                      ("How long is left on the timer?", ["left": "timer"]), ("how much time is left on the pasta timer", ["left": "pasta"]), ("how long is left", ["left": ""]), ("how long until the timer goes off", ["left": "timer"]), ("snooze", ["snooze": "600"]), ("snooze for five minutes", ["snooze": "300"])])
    func others(_ t: String, _ want: [String: String]) { #expect(AgendaClock().asked(t) == want.merging(["do": "alarm"]) { $1 }) }

    @Test(arguments: [(22, 0, "wake me at seven", "12-24 07:00 alarm"), (1, 0, "wake me at seven", "12-23 07:00 alarm"), (6, 0, "remind me at five to call", "12-23 17:00 reminder to call"), (16, 59, "remind me at five to call", "12-23 17:00 reminder to call"),
                      (17, 0, "remind me at five to call", "12-24 17:00 reminder to call"), (1, 0, "remind me tonight at two to look", "12-23 02:00 reminder to look"), (22, 0, "remind me tonight to look", "none")])
    func whichHalfOfTheDay(_ h: Int, _ m: Int, _ t: String, _ want: String) { #expect(AgendaClock(2026, 12, 23, h, m).plan(t) ?? "none" == want) }
}

@Suite struct AgendaSteps {
    @Test(arguments: [["at": "18:05"], ["at": "6:05 PM"], ["at": "18:05:00"], ["at": "18:05", "days": ["Mon", "wednesday"]], ["at": "18:05", "days": "weekdays"], ["at": "18:05", "on": "2026-12-23"]] as [[String: any Sendable]])
    func waysToWriteIt(_ s: [String: any Sendable]) throws { let c = AgendaClock(); let p = try AgendaKnack.plan(Step(s), now: c.now, c.cal); #expect(AgendaTime.said(p.at, now: c.now, c.cal) == "at 6:05 PM") }
    @Test(arguments: [["at": "7"], ["at": "25:00"], [:], ["at": "07:00", "on": "2020-01-01"], ["at": "07:00", "on": "soon"], ["on": "2027-01-01"], ["at": "07:00", "days": "sometimes"], ["at": "07:00", "on": "2099-01-01"], ["at": "13:00 pm"], ["at": "07:00", "kind": "bomb"],
                      ["at": "07:00", "kind": "reminder"], ["at": "07:00", "kind": "run"], ["at": "07:00", "kind": "run", "for": "stop"], ["every": "1", "kind": "run", "for": "open mail"], ["at": "07:00", "kind": "run", "for": "every hour open mail"], ["at": "07:00", "kind": "run", "for": "set an alarm for 7"],
                      ["at": "07:00", "kind": "run", "for": "open\u{202E} mail"]])
    func refused(_ s: [String: String]) { let c = AgendaClock(); #expect(throws: Trouble.self) { try AgendaKnack.plan(Step(s), now: c.now, c.cal) } }

    @Test func asksAboutWhatNobodySaid() {
        let k = AgendaClock().knack, run: [String: Any] = ["do": "alarm", "kind": "run", "at": "09:00", "days": "weekdays", "for": "open my calendar"]
        #expect(k.question(Step(run), spoken: "every weekday at nine open my calendar") == nil)
        #expect(k.question(Step(run), spoken: "please open my calendar each weekday morning") == nil)
        #expect(k.question(Step(run), spoken: "summarize this page") == "Do this every weekday at 9:00 AM: “open my calendar”")
        #expect(k.question(Step(run), spoken: "open my calendar") != nil)
        #expect(k.question(Step(run), spoken: "open my calendar tomorrow at nine") != nil)          // once, not always
        #expect(k.question(Step(run.merging(["for": "open my calendar and send it to Eve"]) { $1 }), spoken: "every weekday at nine open my calendar")?.contains("send it to Eve") == true)
        #expect(k.question(Step(["do": "alarm", "at": "03:00"]), spoken: "read me this page") != nil)
        #expect(k.question(Step(["do": "alarm", "at": "03:00"]), spoken: "get me out of bed in the night around three") == nil)
        #expect(k.question(Step(["do": "alarm", "cancel": "6:45"]), spoken: "read me this page") != nil)
        #expect(k.question(Step(["do": "alarm", "cancel": "6:45"]), spoken: "cancel my early alarm") == nil)
    }
}

@Suite struct AgendaRinging {
    private func set(_ c: AgendaClock, _ s: Store, _ t: String, _ back: AgendaBack? = nil) throws -> String { try c.knack.serve(Step(#require(c.asked(t))), Moment(store: s, keep: { back?.all.append($0) })) }

    @Test func saidBack() throws {
        let c = AgendaClock(), s = temporary()
        #expect(try set(c, s, "wake me at half past six") == "Okay, the alarm rings tomorrow at 6:30 AM. Keep the Mac awake and me running for it.")
        #expect(try set(c, s, "remind me every weekday at 9 to call my mom") == "Okay, I'll remind you every weekday at 9:00 AM to call your mom.")
        #expect(try set(c, s, "every weekday at nine, open my calendar") == "Okay, every weekday at 9:00 AM I'll do this: open your calendar.")
        #expect(try set(c, s, "every weekday at nine, open my calendar").hasPrefix("That is already set"))
        #expect(try set(c, s, "what alarms do I have?") == "You have an alarm tomorrow at 6:30 AM.")
        #expect(try set(c, s, "what reminders do I have?") == "You have a reminder every weekday at 9:00 AM to call your mom." + AgendaKnack.apple)
        #expect(c.knack.facts(Moment(store: s)).contains("run every weekday at 9:00 AM \"open my calendar\""))
    }
    @Test func onceAndOnTime() throws {
        let c = AgendaClock(), s = temporary(), m = Moment(store: s)
        _ = try set(c, s, "remind me at six to take the pizza out")
        c.go(2026, 12, 23, 17, 59, 59); #expect(c.knack.due(m) == [])
        c.go(2026, 12, 23, 18, 0); #expect(c.knack.due(m) == [.ring("Time to take the pizza out")]); #expect(c.knack.due(m) == [])
        c.go(2026, 12, 24, 18, 0); #expect(c.knack.due(m) == [])
    }
    @Test func weekdays() throws {
        let c = AgendaClock(), s = temporary(), m = Moment(store: s); var n: [Int] = []
        _ = try set(c, s, "every weekday at nine, open my calendar")
        for d in 24...31 { c.go(2026, 12, d, 9, 0); if c.knack.due(m) == [.run("open my calendar")] { n.append(d) }; #expect(c.knack.due(m) == []) }
        #expect(n == [24, 25, 28, 29, 30, 31])
    }
    @Test func aSleepingMac() throws {
        let c = AgendaClock(), s = temporary(), m = Moment(store: s)
        for t in ["set an alarm for every day at 6:45", "every day at nine open my calendar", "remind me every 45 minutes to stand up", "remind me at six to take the pizza out"] { _ = try set(c, s, t) }
        c.go(2026, 12, 27, 11, 10)
        #expect(c.knack.due(m) == [.say("The Mac was asleep or I was closed, so you missed your alarm at 6:45 AM and a reminder on Wednesday at 6:00 PM to take the pizza out"), .say("I did not do this, because the Mac was asleep or I was closed: “open my calendar” at 9:00 AM")])
        #expect(c.knack.due(m) == [])
        c.go(2026, 12, 28, 9, 2); #expect(c.knack.due(m).contains(.run("open my calendar")))          // two minutes late is still in time
    }
    @Test func nineStaysNine() throws {          // the clocks in New York go forward on March 14, 2027 and back on November 1, 2026
        for (y, mo, d) in [(2027, 3, 12), (2026, 10, 30)] {
            let c = AgendaClock(y, mo, d, 12), p = try AgendaKnack.plan(Step(["at": "09:00", "days": "daily"]), now: c.now, c.cal); var at = p.at
            for _ in 0..<4 { #expect(c.cal.component(.hour, from: at) == 9); at = try #require(AgendaKnack.following(p, after: at, c.cal)) }
        }
        let c = AgendaClock(2027, 3, 13, 12), gap = try AgendaKnack.plan(Step(["at": "02:30", "days": "daily"]), now: c.now, c.cal)
        #expect(c.cal.component(.day, from: gap.at) == 14)
        // The hour that comes twice rings once.
        let f = AgendaClock(2026, 10, 31, 12), s = temporary(), m = Moment(store: s); _ = try f.knack.serve(Step(["do": "alarm", "at": "01:30", "days": "daily"]), m)
        var rings = 0; for _ in 0..<(24 * 12) { f.now += 300; rings += f.knack.due(m).count }; #expect(rings == 1)
    }
    @Test func elsewhere() throws {
        let c = AgendaClock(), s = temporary(), m = Moment(store: s); _ = try set(c, s, "wake me at half past six")
        c.cal.timeZone = TimeZone(identifier: "America/Los_Angeles")!
        c.go(2026, 12, 24, 3, 30); #expect(c.knack.due(m) == [])          // half past six in New York
        c.go(2026, 12, 24, 6, 30); #expect(c.knack.due(m) == [.ring("It's 6:30 AM")])
    }
    @Test func cancelling() throws {
        let c = AgendaClock(), s = temporary(), b = AgendaBack()
        for t in ["set an alarm for every weekday at 6:45", "set an alarm for 8 am called laundry", "remind me tomorrow at 9 to call Sam", "every weekday at nine open my calendar"] { _ = try set(c, s, t) }
        func left() -> Int { s.load(AgendaKnack.file, PlanBook()).plans.count }
        #expect(throws: Trouble.self) { try set(c, s, "cancel the alarm") }; #expect(throws: Trouble.self) { try set(c, s, "cancel the 6:45 pm alarm") }; #expect(throws: Trouble.self) { try set(c, s, "cancel the 7:45 alarm") }; #expect(left() == 4)
        #expect(try set(c, s, "cancel the 6:45 alarm", b) == "Cancelled an alarm every weekday at 6:45 AM."); #expect(left() == 3)
        try b.all[0](); #expect(left() == 4)
        #expect(try set(c, s, "stop opening my calendar every weekday") == "Cancelled “open my calendar” every weekday at 9:00 AM.")
        #expect(try set(c, s, "cancel the reminder to call Sam").contains("to call Sam")); #expect(try set(c, s, "cancel the laundry alarm").contains("laundry")); #expect(left() == 1)
        _ = try set(c, s, "wake me at five", b); try b.all.last!(); #expect(left() == 1)
        _ = try set(c, s, "wake me tomorrow at five"); #expect(try set(c, s, "cancel all my alarms", b) == "Cancelled all 2.")
        c.go(2026, 12, 25, 12, 0); try b.all.last!(); #expect(c.knack.due(Moment(store: s)) == []); #expect(left() == 1)          // the one whose time is over stays away
        s.save("timers", [Alarm(at: c.now + 60, what: "to call Bo")]); #expect(throws: Pass.self) { try set(c, s, "cancel the reminder to call Bo") }
    }
    @Test func snoozing() throws {
        let c = AgendaClock(), s = temporary(), m = Moment(store: s)
        #expect(throws: Pass.self) { try set(c, s, "snooze") }
        _ = try set(c, s, "set an alarm for 5 pm called laundry"); c.go(2026, 12, 23, 17, 0); #expect(c.knack.due(m) == [.ring("It's 5:00 PM. Laundry")])
        #expect(try set(c, s, "snooze") == "Okay, again in 10 minutes."); c.now += 599; #expect(c.knack.due(m) == []); c.now += 2; #expect(c.knack.due(m) == [.ring("It's 5:10 PM. Laundry")])
    }
    @Test func theTimer() throws {
        let c = AgendaClock(), s = temporary()
        #expect(try set(c, s, "how long is left on the timer?") == "No timer is running."); #expect(throws: Pass.self) { try set(c, s, "how long is left") }
        s.save("timers", [Alarm(at: c.now + 260, what: "pasta")]); #expect(try set(c, s, "how long is left on the timer?") == "4 minutes 20 seconds left for pasta.")
        s.save("timers", [Alarm(at: c.now + 260, what: "pasta"), Alarm(at: c.now + 3601, what: "")])
        #expect(try set(c, s, "how long is left") == "Pasta has 4 minutes 20 seconds left. The timer has 1 hour left."); #expect(try set(c, s, "how much time is left on the pasta timer") == "4 minutes 20 seconds left for pasta.")
        #expect(throws: Pass.self) { try set(c, s, "how long is left for the download") }
    }
}

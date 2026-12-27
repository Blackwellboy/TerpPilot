import Foundation
import Testing
@testable import TerpCore

// What a second look at the alarms, the calendar, Apple's Reminders, the lists, the weather and the quick answers found.

private func daysCal(_ zone: String = "America/New_York") -> Calendar { var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(identifier: zone)!; return c }
private func daysAt(_ c: Calendar, _ y: Int, _ mo: Int, _ d: Int, _ h: Int = 0, _ mi: Int = 0) -> Date { c.date(from: DateComponents(year: y, month: mo, day: d, hour: h, minute: mi))! }
private final class DaysNow: @unchecked Sendable { var now: Date, cal: Calendar; init(_ n: Date, _ c: Calendar) { now = n; cal = c }
    var agenda: AgendaKnack { AgendaKnack(now: { self.now }, calendar: { self.cal }) } }

@Suite struct DaysReview {
    /// Friday 25 December 2026, ten in the morning.
    @Test(arguments: [("tomorrow morning at 5", "2026-12-26 05:00"), ("tomorrow morning at 6 30", "2026-12-26 06:30"), ("tomorrow evening at 6", "2026-12-26 18:00"), ("tomorrow at 5", "2026-12-26 17:00"), ("tonight at 12", "2026-12-26 00:00"),
                      ("tonight at 1", "2026-12-26 01:00"), ("tonight at 1 am", "2026-12-26 01:00"), ("tonight at 9", "2026-12-25 21:00"), ("tomorrow afternoon at 12", "2026-12-26 12:00"), ("tomorrow night at quarter to 12", "2026-12-26 23:45"),
                      ("tomorrow at 0 30", "2026-12-26 00:30"), ("today at 8", "2026-12-25 20:00"), ("today at 11", "2026-12-25 11:00"), ("tomorrow at quarter to one", "2026-12-26 12:45"), ("tomorrow morning at quarter to 12", "2026-12-26 11:45")])
    func applesHalfOfTheDay(_ said: String, _ due: String) {
        let c = daysCal(); #expect(ApplesWhen.heard(said, daysAt(c, 2026, 12, 25, 10), c)?.text == due)
    }
    /// In Santiago the clocks change at midnight, so Sunday, September 6, 2026 begins at one.
    @Test func aDayWithoutMidnight() {
        let c = daysCal("America/Santiago"), sunday = daysAt(c, 2026, 9, 6, 12), monday = daysAt(c, 2026, 9, 7, 9)
        #expect(AgendaTime.days(sunday, monday, c) == 1); #expect(AgendaTime.days(monday, sunday, c) == -1); #expect(AgendaTime.days(sunday, sunday, c) == 0)
        #expect(AgendaTime.said(monday, now: sunday, c) == "tomorrow at 9:00 AM")
        #expect(CalendarWhen.name(monday, sunday, c) == "tomorrow")
        #expect(ApplesWhen("2026-09-07 09:00")?.spoken(sunday, c) == "tomorrow at 9 AM")
    }
    @Test func oneSentenceGoesToOnePlace() {
        let c = daysCal(), k = DaysNow(daysAt(c, 2026, 12, 25, 10), c).agenda
        func a(_ t: String) -> [String: String]? { k.asked(Reflexes.plain(t), t) }
        for t in ["add a reminder to my calendar for Friday at 3", "remind me on Friday at 3 to put the dentist in my calendar", "add a reminder to my reminders for tomorrow at five"] { #expect(a(t) == nil, "\(t)") }
        for t in ["remind me tomorrow at 5 to call mom", "remind me tomorrow at 5 to buy a calendar"] { #expect(a(t)?["kind"] == "reminder", "\(t)") }
        #expect(Knacks.asked("add pay rent to my reminders for tomorrow at 5 pm")?["do"] == "reminders")
        #expect(Knacks.asked("remind me 5 minutes before every meeting")?["do"] == "calendar")
        #expect(Knacks.asked("what's in Reminders")?["do"] == "reminders")
    }
    @Test func tellsThatThereAreOtherReminders() throws {
        let c = daysCal(), k = DaysNow(daysAt(c, 2026, 12, 25, 10), c).agenda, m = Moment(store: temporary())
        #expect(try k.serve(Step(["do": "alarm", "list": "reminder"]), m) == "No reminder is set." + AgendaKnack.apple)
        #expect(try k.serve(Step(["do": "alarm", "list": "alarm"]), m) == "No alarm is set.")
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "alarm", "cancel": String(repeating: "at nine ", count: 5000)]), m) }
    }
    /// Every hour of two weeks around both changes of the clock and the end of the year: a daily alarm rings once a day, at its hour.
    @Test(arguments: [("America/New_York", 3, 1), ("America/New_York", 10, 25), ("Europe/London", 3, 22), ("America/Santiago", 8, 30), ("Australia/Lord_Howe", 9, 27), ("Asia/Kathmandu", 12, 26)], ["06:30", "00:15", "02:30", "01:30", "23:59"])
    func ringsOnceADay(_ place: (String, Int, Int), _ at: String) throws {
        let c = daysCal(place.0); var now = daysAt(c, 2026, place.1, place.2, 12)
        var book = PlanBook(plans: [try AgendaKnack.plan(Step(["do": "alarm", "at": at, "days": "daily"]), now: now, c)])
        let said = AgendaTime.clock(Int(at.prefix(2))!, Int(at.suffix(2))!), end = daysAt(c, 2026, place.1, place.2 + 14, 12)
        var rang: [String] = [], other = 0
        while now < end {
            let (next, hit) = AgendaKnack.turn(book, now: now, c); book = next
            for d in AgendaKnack.news(hit, now: now, c) { if case .ring(let t) = d { rang.append(AgendaTime.iso(now, c)); if t != "It's \(said)" { other += 1 } } else { Issue.record("\(d)") } }
            now += 150
        }
        #expect(rang.count == 14 && Set(rang).count == 14, "\(rang)"); #expect(other <= 1)          // the hour that is not there on one of the days
    }
    @Test func weatherWithImpossibleNumbers() {
        func sky(_ code: Double, _ now: Double) -> WeatherSky? {
            let a = WeatherSky.Answer(utc_offset_seconds: 0, current: .init(temperature_2m: now, apparent_temperature: nil, weather_code: 0, wind_speed_10m: nil),
                                      hourly: .init(time: ["2026-12-25T10:00"], temperature_2m: [3], apparent_temperature: [nil], precipitation_probability: [nil], weather_code: [code], wind_speed_10m: [nil]), daily: .init(time: [], sunrise: [], sunset: []))
            return WeatherSky(a, WeatherPlace(name: "Oslo", full: "Oslo, Norway", lat: 1, lon: 1, rare: false), WeatherUnits())
        }
        #expect(sky(1e300, 3) == nil); #expect(sky(0, 1e300) == nil); #expect(sky(3, 3) != nil)
        #expect(WeatherSky.time("999999999999-01-01") == nil)
    }
    /// "Stop telling me" is said while the calendar is being read for the next meeting.
    @Test func stopIsNotLost() throws {
        let store = temporary(), c = daysCal(), t = daysAt(c, 2026, 12, 25, 10), m = Moment(store: store)
        final class Late: @unchecked Sendable { var hook: () -> Void = {} }
        let late = Late(), meeting = CalendarEntry(id: "1", title: "Standup", start: t + 200, end: t + 900)
        let s = CalendarSource(ready: { true }, enter: { _ in }, read: { _, _ in late.hook(); return [meeting] }, add: { $0 }, remove: { _ in })
        let k = CalendarKnack(source: s, now: { t }, clock: c)
        _ = try k.serve(Step(["do": "calendar", "act": "warn", "minutes": "5"]), m)
        late.hook = { _ = try? k.serve(Step(["do": "calendar", "act": "quiet"]), m) }
        #expect(k.due(m) == []); late.hook = {}; #expect(k.due(m) == [])
        #expect(try k.serve(Step(["do": "calendar", "act": "quiet"]), m) == "I don't tell you before meetings.")
        _ = try k.serve(Step(["do": "calendar", "act": "warn", "minutes": "5"]), m)
        #expect(k.due(m).count == 1); #expect(k.due(m) == [])
    }
}

private struct DaysDice: RandomNumberGenerator { var s: UInt64; mutating func next() -> UInt64 { s = s &* 6364136223846793005 &+ 1442695040888963407; var x = s; x ^= x >> 33; x = x &* 0xff51afd7ed558ccd; return x ^ (x >> 33) } }

/// Nothing somebody says, or a noisy room is heard as, may crash these or keep them busy.
@Suite struct DaysFuzz {
    private static let words = """
    remind me to about at on in the a an of for every each day days week weeks weekday weekend monday tuesday friday sunday january february march may 29 29th 30 31 31st first twenty thirty third 0 00 1 5 7 12 13 24 45 59 60 99 100 2026 2030 9999 99999999999999999999 \
    half past quarter to till before after noon midnight am pm a m p o'clock oh morning afternoon evening night tonight tomorrow today this next last alarm reminder reminders wake up set cancel delete stop snooze open calendar my put add milk list shopping \
    eggs and or with not from between until minus plus times divided by percent point million billion square root squared cubed power half third miles feet kilometers celsius fahrenheit how many what is what's when day long since weather rain in oslo wind timer left \
    note called named saying diagram draw read check off mark done proofread this mail recap yesterday last hour ' ’ - . , : / % ½ ٣ é 👩‍👩‍👧 \u{202E} \u{0} "" spell pick number roll dice flip coin 6:30 17:00 3/4 -5 +
    """.split(separator: " ").map(String.init)
    private static func knacks() -> [any Knack] { Knacks.all.filter { [AgendaKnack().acts, ListsKnack().acts, WeatherKnack().acts, RecapKnack().acts, RedPenKnack().acts, QuickKnack().acts, DiagramKnack().acts, ApplesKnack().acts, CalendarKnack().acts].contains($0.acts) } }

    @Test func anyWords() {
        var dice = DaysDice(s: 7), slow = (0.0, "")
        let all = Self.knacks(), c = daysCal(), now = daysAt(c, 2028, 2, 29, 23, 59); #expect(all.count == 9)
        for i in 0..<1000 {
            let t = (0..<Int.random(in: 1...(i % 50 == 0 ? 60 : 12), using: &dice)).map { _ in Self.words.randomElement(using: &dice)! }.joined(separator: " "), said = Reflexes.plain(t), at = Date()
            for k in all { if let s = k.asked(said, t) { _ = k.question(Step(s), spoken: t); _ = k.told(Step(s)) } }
            let w = said.split(separator: " ").map(String.init)
            _ = AgendaTime.read(w).flatMap { AgendaTime.meant($0, alarm: i % 2 == 0, wake: false, now: now, c) }
            _ = CalendarWhen.find(said, now: now, c); _ = ApplesWhen.cut(said, now, c); _ = try? WeatherSky.span(t, now); _ = RecapKnack.span(t, now, c)
            let took = Date().timeIntervalSince(at); if took > slow.0 { slow = (took, t) }
        }
        #expect(slow.0 < 1.5, "\(slow)")
    }
    @Test(arguments: ["remind me to ", "every day at nine ", "add milk and eggs to my list ", "minus ", "half of ", "the square root of ", "what is on my calendar ", "how many days until ", "1 plus ", "weather in ", "note called ", "when i see ", "7 ", "aaaaaaaaa", " ", "to ", "\u{0}"])
    func longWords(_ bit: String) {
        for n in [150, 1400, 60_000] {
            let t = String(repeating: bit, count: n / bit.count + 1), said = Reflexes.plain(t), at = Date()
            for k in Self.knacks() { _ = k.asked(said, t) }
            #expect(Date().timeIntervalSince(at) < 3, "\(bit) \(n)")
        }
    }
    @Test func oddSteps() {
        var dice = DaysDice(s: 11)
        let odd: [Any] = ["", "all", "99:99", "7:00", "2026-02-30", "2028-02-29T25:00", "-1", "1e400", -1, 0, 5, 1e18, Double.nan, Double.infinity, ["mon", "xyz"], [], String(repeating: "at nine ", count: 40), "2026-12-28T15:00+99:99", "next friday", "read", "add", "new", "find", "clear", "run", "reminder", "in 99999999 weeks"]
        let keys = ["act", "at", "on", "days", "every", "seconds", "kind", "for", "cancel", "list", "left", "snooze", "when", "find", "title", "start", "minutes", "where", "how", "text", "due", "name", "items", "nth", "town", "day", "about", "ask", "of", "note", "off", "boxes", "arrows"]
        let m = Moment(store: temporary())
        for k in Self.knacks() where !k.acts.contains("weather") {
            for act in k.acts { for _ in 0..<50 {
                var raw: [String: Any] = ["do": act]
                for _ in 0..<Int.random(in: 1...5, using: &dice) { raw[keys.randomElement(using: &dice)!] = odd.randomElement(using: &dice)! }
                let s = Step(raw), at = Date()
                _ = k.question(s, spoken: "what is this"); _ = k.told(s); _ = try? k.serve(s, m); _ = k.due(m); _ = k.facts(m)
                #expect(Date().timeIntervalSince(at) < 3, "\(raw)")
            } }
        }
    }
}

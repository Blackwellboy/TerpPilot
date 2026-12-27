import Foundation
import Testing
@testable import TerpCore

/// Friday, 25 December 2026, 15:05 in New York, unless the test says otherwise. Chance always gives the highest, or `lowest`.
private func quick(_ text: String, at: String = "2026-12-25T20:05:00Z", _ place: String = "en_US", zone: String = "America/New_York", lowest: Bool = false) -> String? {
    let date = ISO8601DateFormatter().date(from: at)!
    let k = QuickKnack(now: { date }, locale: { Locale(identifier: place) }, zone: { TimeZone(identifier: zone)! }, chance: { lowest ? $0.lowerBound : $0.upperBound })
    guard let raw = k.asked(Reflexes.plain(text), text) else { return nil }
    return try? k.serve(Step(raw), Moment(store: temporary()))
}

@Suite struct QuickClock {
    @Test(arguments: ["what time is it?", "What's the time?", "hey terp, can you tell me the time please", "What time is it right now?", "do you know what time it is"]) func here(_ t: String) { #expect(quick(t) == "It's 3:05 PM.") }
    @Test func shapes() {
        #expect(quick("what time is it", "en_GB") == "It's 15:05.")
        #expect(quick("what time is it", "de_DE") == "It's 15:05.")
        #expect(quick("what time is it", at: "2026-12-25T05:00:00Z") == "It's 12 AM.")
        #expect(quick("what time is it", at: "2026-12-25T17:00:00Z") == "It's 12 PM.")
    }
    @Test func elsewhere() {
        #expect(quick("what time is it in Tokyo?") == "It's 5:05 AM in Tokyo, already Saturday.")
        #expect(quick("What time is it right now in London?") == "It's 8:05 PM in London.")
        #expect(quick("what's the time in São Paulo") == "It's 5:05 PM in Sao Paulo.")
        #expect(quick("what time is it in the UK") == "It's 8:05 PM in the UK.")
        #expect(quick("what time is it in India") == "It's 1:35 AM in India, already Saturday.")
        #expect(quick("what time is it in Los Angeles", at: "2026-12-31T22:00:00Z", "en_GB", zone: "Asia/Tokyo") == "It's 14:00 in Los Angeles, still Thursday.")
        #expect(quick("what day is it in Tokyo?") == "It's Saturday, December 26th in Tokyo.")
        for z in QuickPlaces.zones { #expect(TimeZone(identifier: z) != nil, "\(z)") }
    }
    @Test(arguments: ["what time is it in Australia", "what time is it in Birmingham", "what time is it in Tokyo and London", "what time is it there", "what time is my meeting", "what's the time on this page", "what time does it say",
                      "what time is it in the video", "what time will it be in Tokyo at five", "time", "what time is the game", "do you have time"]) func notTheClock(_ t: String) { #expect(quick(t) == nil) }
}

@Suite struct QuickDays {
    @Test func today() {
        #expect(quick("what's the date?") == "It's Friday, December 25th, 2026.")
        #expect(quick("what is today's date", "en_GB") == "It's Friday, the 25th of December 2026.")
        #expect(quick("what day is it today?") == "It's Friday, December 25th.")
        #expect(quick("what day of the week is it") == "It's Friday, December 25th.")
        #expect(quick("what's tomorrow's date") == "Tomorrow is Saturday, December 26th, 2026.")
        #expect(quick("what day was yesterday") == "Yesterday was Thursday, December 24th.")
        #expect(quick("what's the date on Friday") == "The next Friday is January 1st.")
        #expect(quick("what year is it") == "It's 2026.")
        #expect(quick("what month is it") == "It's December.")
        #expect(quick("what's the date", at: "2026-12-26T03:00:00Z") == "It's Friday, December 25th, 2026.")          // still the 25th in New York
    }
    @Test func weeks() {
        #expect(quick("what week is it?") == "It's week 52.")
        #expect(quick("what week number is it", at: "2027-01-01T17:00:00Z", "en_GB") == "It's week 53 of 2026.")
        #expect(quick("what week is it", at: "2027-01-01T17:00:00Z") == "It's week 1.")
        #expect(quick("what week is it", at: "2026-12-28T17:00:00Z") == "It's week 1 of 2027.")
    }
    @Test func weekdays() {
        #expect(quick("what day is the 14th of March?") == "March 14th, 2027 is a Sunday.")
        #expect(quick("What day is March 14th?", "en_GB") == "The 14th of March 2027 is a Sunday.")
        #expect(quick("what day is march the fourteenth") == "March 14th, 2027 is a Sunday.")
        #expect(quick("what day was march 14 2020") == "March 14th, 2020 was a Saturday.")
        #expect(quick("what day was the fourteenth of march") == "March 14th was a Saturday.")
        #expect(quick("what day of the week is May 21st twenty twenty seven") == "May 21st, 2027 is a Friday.")
        #expect(quick("tell me what day the 31st of december is") == "December 31st is a Thursday.")
        #expect(quick("what day is february 29th") == "February 29th, 2028 is a Tuesday.")
        #expect(quick("what day is the 14th?") == "January 14th, 2027 is a Thursday.")
        #expect(quick("what day was the 3rd") == "December 3rd was a Thursday.")
        #expect(quick("what day does christmas fall on next year") == nil)
        #expect(quick("when is halloween") == "Halloween is on Sunday, October 31st, 2027.")
        #expect(quick("what day is new year's eve") == "New Year's Eve is on Thursday, December 31st.")
        #expect(quick("what day is christmas next year") == "Christmas is on Saturday, December 25th, 2027.")
    }
    @Test func counting() {
        #expect(quick("how many days until Christmas?") == "Christmas is today. The next one is in 365 days.")
        #expect(quick("how many days until Christmas?", at: "2026-12-10T12:00:00Z") == "There are 15 days until Christmas.")
        #expect(quick("how long is it until christmas", at: "2026-12-24T12:00:00Z") == "Christmas is tomorrow.")
        #expect(quick("how many weeks until christmas", at: "2026-12-10T12:00:00Z") == "There are 2 weeks and 1 day until Christmas.")
        #expect(quick("how many weeks until christmas", at: "2026-12-18T12:00:00Z") == "There is 1 week until Christmas.")
        #expect(quick("how many days are left until the 1st of April", at: "2026-03-01T12:00:00Z") == "There are 31 days until April 1st.")          // the clocks change in between
        #expect(quick("how many days until new year's") == "There are 7 days until New Year's Day.")
        #expect(quick("how many days until Monday") == "There are 3 days until Monday.")
        #expect(quick("how many days until Friday") == "Today is Friday. The next one is in 7 days.")
        #expect(quick("how many days since halloween") == "It has been 55 days since Halloween.")
        #expect(quick("how many days until march 14 2020") == "March 14th, 2020 was 2,477 days ago.")
    }
    @Test(arguments: ["what's the date on the invoice", "what's the date on this page", "what's the date on this page?", "what was the date", "what day was it", "what day is", "what day is the meeting", "what day is the 30th of February", "what day is february 31st 2027",
                      "how many days until my birthday", "how many days until the deadline", "how long until London", "how long to Friday", "how many days until next Friday", "how many days until easter", "what's on today", "what's today's weather", "what week is the exam",
                      "when is the meeting", "when is the 14th of march", "what day is the 45th of may", "what year is this from", "what year was it made", "how many days are left in the trial", "what is the date of the battle of hastings"]) func notTheCalendar(_ t: String) { #expect(quick(t) == nil) }
}

@Suite struct QuickArithmetic {
    @Test(arguments: [
        ("what's 15 percent of 80?", "That's 12."), ("What's 15% of 80?", "That's 12."), ("what is 12 times 17 plus 3?", "That's 207."), ("What is 3 + 12 * 17?", "That's 207."), ("what's twelve times seventeen plus three", "That's 207."),
        ("12 x 17", "That's 204."), ("calculate 100 minus 20 minus 5", "That's 75."), ("what's 100 divided by 5 divided by 2", "That's 10."), ("what's 10 divided by 3", "That's about 3.33."), ("what's 1 divided by 3 times 3", "That's 1."),
        ("what's 0.1 plus 0.2", "That's 0.3."), ("what's 3.5 times 2", "That's 7."), ("what's three point one four times two", "That's 6.28."), ("what is 5 minus 8", "That's minus 3."), ("what's -5 plus 3", "That's minus 2."),
        ("what's 1,250 times 4", "That's 5,000."), ("what's 123456789 times 987654", "That's 121,932,591,483,006."), ("what's one hundred and five plus twenty-two", "That's 127."), ("what's fifteen hundred plus two thousand and one", "That's 3,501."),
        ("what's 2.5 million divided by a thousand", "That's 2,500."), ("what's the square root of 144", "That's 12."), ("what's the square root of 2", "That's about 1.41."), ("what's 5 squared plus 1", "That's 26."), ("what's 2 to the power of 10", "That's 1,024."),
        ("what's half of 90", "That's 45."), ("what's a third of 10", "That's about 3.33."), ("what's three quarters of 80", "That's 60."), ("what's 3/4 of 80", "That's 60."), ("what's 80 plus 15 percent", "That's 92."), ("what's 20 percent off 80", "That's 64."),
        ("what percent of 80 is 20", "That's 25 percent."), ("20 is what percentage of 80", "That's 25 percent."), ("what does 5 times 5 equal", "That's 25."), ("tell me what 5 plus 5 is", "That's 10."), ("how much is 7 times 8 please", "That's 56."),
        ("what's 5 divided by 0", "You can't divide by zero."), ("what's 5 divided by zero plus 3", "You can't divide by zero."), ("what's two and a half times four", "That's 10."), ("what's 1 divided by 8", "That's 0.125."),
    ]) func sums(_ t: String, _ want: String) { #expect(quick(t) == want) }

    @Test(arguments: ["what's the total?", "what's 5 stars", "what's five", "what's 15 percent", "what's 15 percent of the total", "what's 15 percent of $80", "what's $5 plus $3", "what's 5 dollars plus 3 dollars", "what's 12 times", "what's 12 times 17 plus",
                      "what's 9-11", "what's 24/7", "what's 120 over 80", "what's 12:30 plus 2", "what's 5 six times 2", "what's 1.2.3 plus 4", "what's C++", "what's 3,14 times 2", "what's 200 plus 10 percent times 3", "what's minus 2 squared", "what's half of 10 squared",
                      "what's 5 and 5", "what's times new roman", "what's half of this", "what's 9 to the power of 900", "what's the square root of minus 4", "type 5 plus 5", "what's 5 plus 5 on this page", "how much is 5 times the price", "search for 5 plus 5",
                      "add 5 plus 5 to the note", "what's 5 euros in dollars", "555-1234", "5", "number five", "what's one plus", "what's the 5 percent plus"]) func notSums(_ t: String) { #expect(quick(t) == nil) }
}

@Suite struct QuickMeasures {
    @Test(arguments: [
        ("how many ounces are in a kilo?", "1 kilo is about 35.27 ounces."), ("72 Fahrenheit in Celsius", "72 degrees Fahrenheit is about 22.2 degrees Celsius."), ("what's 72°F in °C", "72 degrees Fahrenheit is about 22.2 degrees Celsius."),
        ("what's seventy two degrees in celsius", "72 degrees Fahrenheit is about 22.2 degrees Celsius."), ("minus 40 celsius in fahrenheit", "Minus 40 degrees Celsius is minus 40 degrees Fahrenheit."), ("convert 100 celsius to fahrenheit", "100 degrees Celsius is 212 degrees Fahrenheit."),
        ("how many centimeters are in an inch", "1 inch is 2.54 centimeters."), ("what's 5 miles in kilometers", "5 miles is about 8.05 kilometers."), ("10km in miles", "10 kilometers is about 6.21 miles."), ("how many feet are there in half a mile", "0.5 miles is 2,640 feet."),
        ("what's 5 foot 10 in centimeters", "5 feet 10 inches is 177.8 centimeters."), ("180 cm in feet", "180 centimeters is about 5.91 feet, or 5 feet 11."), ("how many seconds are in a day", "1 day is 86,400 seconds."), ("100 km/h in mph", "100 kilometers per hour is about 62.14 miles per hour."),
        ("how many pounds is 5 kilos", "5 kilos is about 11.02 pounds."), ("how many cups in a gallon", "1 gallon is 16 cups."), ("how many ounces are in a cup", "1 cup is 8 fluid ounces."),
    ]) func measures(_ t: String, _ want: String) { #expect(quick(t) == want) }
    @Test func pints() {
        #expect(quick("how many milliliters are in a pint", "en_GB") == "1 pint is about 568.26 milliliters.")
        #expect(quick("how many milliliters are in a pint") == "1 pint is about 473.18 milliliters.")
        #expect(quick("how many milliliters are in a pint", "de_DE") == nil)
        #expect(quick("how many milliliters are in a cup", "en_GB") == nil)
    }
    @Test(arguments: ["how many pounds in 5 dollars", "5 pounds in euros", "how many grams in a cup", "how many ounces are in the box", "how many ounces are in a pint of beer", "how many megabytes in a gigabyte", "how many tons in a kilo", "how many minutes are in this video",
                      "how many people are in Tokyo", "how many inches are in a kilo", "how many items are in the cart", "minus 500 celsius in fahrenheit", "minus 5 miles in kilometers", "what's 5 in celsius", "what's 5 miles", "how many days are in a month", "5 to 10 minutes",
                      "click in five", "go to 5 miles", "how many kilos in a kilo", "how many unread are in the inbox"]) func notMeasures(_ t: String) { #expect(quick(t) == nil) }
}

@Suite struct QuickChance {
    @Test func coin() {
        #expect(quick("flip a coin") == "Tails."); #expect(quick("Flip a coin for me, please", lowest: true) == "Heads."); #expect(quick("heads or tails?") == "Tails.")
    }
    @Test func dice() {
        #expect(quick("roll two dice") == "You rolled a 6 and a 6, 12 in all.")
        #expect(quick("roll 3 dice", lowest: true) == "You rolled a 1, a 1 and a 1, 3 in all.")
        #expect(quick("roll a die") == "You rolled a 6."); #expect(quick("roll a dice") == "You rolled a 6.")
        #expect(quick("roll a d20") == "You rolled a 20."); #expect(quick("roll a 20-sided die") == "You rolled a 20."); #expect(quick("roll an eight sided die") == "You rolled an 8.")
    }
    @Test func between() {
        #expect(quick("pick a number between 1 and 10") == "10."); #expect(quick("pick a number between one and ten", lowest: true) == "1.")
        #expect(quick("give me a random number from 10 to 5") == "10."); #expect(quick("pick a number between a hundred and one and two hundred", lowest: true) == "101.")
        let k = QuickKnack()
        for _ in 0..<200 { let n = Int(k.reply("pick a number between 1 and 3")?().dropLast() ?? "") ?? 0; #expect((1...3).contains(n)) }
    }
    @Test func onlyDrawnWhenTold() {
        let k = QuickKnack(chance: { Issue.record("drawn too early"); return $0.lowerBound })
        #expect(k.asked("flip a coin", "flip a coin") == ["do": "quick", "ask": "flip a coin"])
    }
    @Test(arguments: ["flip the coin", "roll the dice", "roll", "flip it", "roll down", "flip the image", "roll zero dice", "pick a number", "pick a number between 5 and 5", "pick a number between one and lunch", "pick number 5", "pick a song", "pick the second one", "flip a coin and open mail"]) func notChance(_ t: String) { #expect(quick(t) == nil) }
}

@Suite struct QuickSpelling {
    @Test func letters() {
        #expect(quick("spell necessary") == "Necessary is spelled N, E, C, E, S, S, A, R, Y.")
        #expect(quick("How do you spell the word rhythm?") == "Rhythm is spelled R, H, Y, T, H, M.")
        #expect(quick("how is Zoë spelled") == "Zoë is spelled Z, O, Ë.")
    }
    @Test(arguments: ["spell it", "spell check", "spell check this page", "spell that out", "how do you spell their", "how do you spell his name", "spell", "how is Ada", "how do you spell", "spell 5"]) func notSpelling(_ t: String) { #expect(quick(t) == nil) }
}

@Suite struct QuickEverywhere {
    @Test func reached() {
        #expect(reflex("flip a coin") == .step(["do": "quick", "ask": "flip a coin"]))
        #expect(reflex("What time is it?", nil) == .step(["do": "quick", "ask": "What time is it?"]))
        #expect(Reflexes.parts("what's one hundred and five plus two").count == 1)
        #expect(Reflexes.parts("what time is it and what's the date").count == 2)
    }
    @Test(arguments: ["open calendar", "what's in this window", "what's the total?", "what is this", "how do I export this", "tell me the top story", "click 5", "volume to 30", "set a timer for ten minutes", "", "what", "how many are there", "do it", "say hello", "give me the numbers", "a", "the"]) func leavesAlone(_ t: String) { #expect(quick(t) == nil) }
    @Test func notUnderstood() { #expect(throws: Pass.self) { try QuickKnack().serve(Step(["do": "quick", "ask": "who are you"]), Moment(store: temporary())) } }
    @Test func said() async {
        let store = temporary(), s = MacServices(store: store, practice: true), (p, b) = pilot(Desk(Fake(form)), [], s)
        let o = await p.run("what's 6 times 7", quick: true)
        #expect(withExtendedLifetime(s) { o?.say } == "That's 42."); #expect(b.asked.isEmpty)
    }
}

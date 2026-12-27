import Foundation
import Testing
@testable import TerpCore

// Open-Meteo's answers, in the shape its documentation gives. The clock says Friday, 25 December 2026, 10:20 in Oslo.

private let friday = Date(timeIntervalSince1970: 1_798_156_800 + 9 * 3600 + 20 * 60)

private func forecast(rainAt: Set<Int> = [], code: Int = 3, now: Int = 3, warm: Double = 4, drop: String = "") -> Data {
    let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.timeZone = TimeZone(secondsFromGMT: 0)
    let zero = Date(timeIntervalSince1970: 1_798_156_800)
    var time: [String] = [], temp: [Any] = [], feels: [Any] = [], chance: [Any] = [], codes: [Any] = [], wind: [Any] = [], days: [String] = [], rise: [String] = [], down: [String] = []
    for h in 0..<336 {
        f.dateFormat = "yyyy-MM-dd'T'HH:mm"; time.append(f.string(from: zero.addingTimeInterval(Double(h) * 3600)))
        temp.append(h == 335 ? NSNull() : warm + Double(h % 24) / 6); feels.append(warm - 3); wind.append(10.8)
        chance.append(h > 300 ? NSNull() : rainAt.contains(h) ? 80 : 5); codes.append(rainAt.contains(h) ? 61 : code)
    }
    for d in 0..<14 { f.dateFormat = "yyyy-MM-dd"; let s = f.string(from: zero.addingTimeInterval(Double(d) * 86_400)); days.append(s); rise.append(s + "T09:18"); down.append(s + "T15:14") }
    var o: [String: Any] = ["latitude": 59.91, "longitude": 10.75, "generationtime_ms": 0.2, "utc_offset_seconds": 3600, "timezone": "Europe/Oslo", "timezone_abbreviation": "GMT+1", "elevation": 14.0,
        "current_units": ["time": "iso8601", "temperature_2m": "°C"], "current": ["time": "2026-12-25T10:15", "interval": 900, "temperature_2m": warm + 1, "apparent_temperature": warm - 1, "weather_code": now, "wind_speed_10m": 11.2] as [String: Any],
        "hourly_units": ["time": "iso8601"], "hourly": ["time": time, "temperature_2m": temp, "apparent_temperature": feels, "precipitation_probability": chance, "weather_code": codes, "wind_speed_10m": wind] as [String: Any],
        "daily_units": ["time": "iso8601"], "daily": ["time": days, "sunrise": rise, "sunset": down]]
    if !drop.isEmpty { o[drop] = nil }
    return try! JSONSerialization.data(withJSONObject: o)
}
private let towns: [String: String] = [
    "oslo": #"{"results":[{"id":3143244,"name":"Oslo","latitude":59.91273,"longitude":10.74609,"elevation":26.0,"feature_code":"PPLC","country_code":"NO","admin1_id":3143242,"timezone":"Europe/Oslo","population":1082575,"country_id":3144096,"country":"Norway","admin1":"Oslo County"},{"id":5040135,"name":"Oslo","latitude":48.19526,"longitude":-97.13230,"feature_code":"PPL","country_code":"US","population":347,"country":"United States","admin1":"Minnesota"}],"generationtime_ms":0.6}"#,
    "portland": #"{"results":[{"name":"Portland","latitude":45.52,"longitude":-122.67,"feature_code":"PPLA2","country_code":"US","population":652503,"country":"United States","admin1":"Oregon"},{"name":"Portland","latitude":43.65,"longitude":-70.25,"feature_code":"PPLA2","country_code":"US","population":66881,"country":"United States","admin1":"Maine"}]}"#,
    "norway": #"{"results":[{"name":"Norway","latitude":62,"longitude":10,"feature_code":"PCLI","country_code":"NO","population":5314336,"country":"Norway"},{"name":"Norway","latitude":44.2,"longitude":-70.5,"feature_code":"PPL","country_code":"US","population":2748,"country":"United States","admin1":"Maine"}]}"#,
    "singapore": #"{"results":[{"name":"Singapore","latitude":1.36,"longitude":103.8,"feature_code":"PCLI","country_code":"SG","population":5638676,"country":"Singapore"},{"name":"Singapore","latitude":1.29,"longitude":103.85,"feature_code":"PPLC","country_code":"SG","population":5638700,"country":"Singapore"}]}"#,
    "bath": #"{"results":[{"name":"Bathinda","latitude":30.2,"longitude":74.9,"feature_code":"PPL","country_code":"IN","population":285788,"country":"India"},{"name":"Bath","latitude":51.38,"longitude":-2.36,"feature_code":"PPLA2","country_code":"GB","population":94782,"country":"United Kingdom","admin1":"England"}]}"#,
]
private final class Sent: @unchecked Sendable { var urls: [URL] = []; var keep: [() throws -> Void] = [] }

private func weather(_ d: Data = forecast(), _ sent: Sent = Sent(), at: Date = friday, units: WeatherUnits = WeatherUnits()) -> WeatherKnack {
    WeatherKnack(fetch: { url, m in
        try m.check(); sent.urls.append(url)
        guard url.host == "geocoding-api.open-meteo.com" else { return d }
        let name = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first { $0.name == "name" }?.value ?? ""
        return Data((towns[name.lowercased()] ?? #"{"generationtime_ms":0.5}"#).utf8)
    }, clock: { at }, units: { units })
}
private func meant(_ t: String) -> [String: String]? { WeatherKnack().asked(Reflexes.plain(t), t) }
private func say(_ t: String, _ k: WeatherKnack, _ s: Store, _ sent: Sent = Sent(), stopped: Bool = false) throws -> String {
    let step = try #require(meant(t)); return try k.serve(Step(step), Moment(store: s, stopped: { stopped }, keep: { sent.keep.append($0) }))
}
private func living(_ home: String = "Oslo") -> Store { let s = temporary(); s.save("weather", WeatherKnack.Kept(home: home)); return s }

@Suite struct TheWeather {
    // MARK: what is heard

    @Test(arguments: [
        ("What's the weather?", "", "", ""), ("Hey Terp, what's the weather like today please", "", "today", ""), ("How's the weather tomorrow?", "", "tomorrow", ""),
        ("Do I need an umbrella tomorrow?", "", "tomorrow", "umbrella"), ("Will it rain in Oslo on Friday?", "Oslo", "on friday", "rain"), ("Is it going to rain this afternoon?", "", "this afternoon", "rain"),
        ("When is sunset?", "", "", "sunset"), ("What time does the sun rise tomorrow in São Paulo?", "São Paulo", "tomorrow", "sunrise"), ("When will it get dark?", "", "", "sunset"),
        ("What's the weather in New York City this weekend", "New York City", "this weekend", ""), ("Is it raining?", "", "now", "rain"), ("How cold is it outside?", "", "", "warm"),
        ("Should I take a jacket tonight", "", "tonight", "coat"), ("What's the temperature in Paris", "Paris", "", "warm"), ("Will it rain in the morning?", "", "in the morning", "rain"),
        ("Tell me the weather forecast for the next 3 days", "", "for the next 3 days", ""), ("Today's weather", "", "today", ""), ("When will it rain?", "", "week", "rain"),
        ("What’s the weather in St. Louis?", "St Louis", "", ""), ("How windy is it in Key West", "Key West", "", "wind"), ("What's the weather in Oslo, Norway", "Oslo Norway", "", ""),
        ("what's the weather in long beach tomorrow", "long beach", "tomorrow", ""), ("What's the weather here", "", "", "")])
    func heard(_ t: String, _ town: String, _ day: String, _ about: String) {
        let s = meant(t); #expect(s?["do"] == "weather"); #expect(s?["town"] ?? "" == town); #expect(s?["day"] ?? "" == day); #expect(s?["about"] ?? "" == about)
    }
    @Test func degreesAsked() { #expect(meant("What's the temperature in Oslo in Fahrenheit") == ["do": "weather", "town": "Oslo", "about": "warm", "unit": "fahrenheit"]) }

    @Test(arguments: [
        "weather", "the weather", "open weather", "open the weather app", "search for weather", "search for the weather in Oslo", "go to the weather in Brave", "click weather", "what's the weather in Brave", "what's the weather on this page",
        "how hot is it", "is it cold", "what is it like", "will it be nice", "what's the temperature of my CPU", "what's the forecast for Tesla", "what's the forecast for our sales", "write a note that it will rain tomorrow",
        "what's the weather and open Safari", "Is it raining in Oslo? Open Notes", "I live in Oslo. What's on my calendar?", "will it rain in Oslo and Bergen", "what's the weather like there", "what's the weather in San", "is it raining in the video",
        "do I need a coat for the wedding", "remind me to take an umbrella tomorrow", "will it rain today or tomorrow", "tell Ada the weather is nice", "play umbrella", "close the city tab", "what's the weather in general",
        "I live in a small flat", "I live in the moment", "I live in fear", "my town is great", "my city is very loud", "I live in Oslo with my wife", "my town", "remember that I live in Oslo", "open my city", "I live in", "I live in New"])
    func notHeard(_ t: String) { #expect(meant(t) == nil) }

    @Test(arguments: [("I live in Oslo", "Oslo"), ("My town is Oslo.", "Oslo"), ("Set my town to New York", "New York"), ("Actually, I live in The Hague now", "The Hague"), ("Use Bergen for the weather", "Bergen"), ("I live in 90210", "90210"), ("I live in Zürich", "Zürich")])
    func home(_ t: String, _ town: String) { #expect(meant(t) == ["do": "weather", "home": town]) }

    @Test func wired() {
        #expect(reflex("Do I need an umbrella tomorrow?") == .step(["do": "weather", "day": "tomorrow", "about": "umbrella"])); #expect(Knacks.guide.contains(#""do":"weather""#))
        #expect(Reflexes.parts("Will it rain in Oslo on Friday?").count == 1)
    }

    // MARK: the town

    @Test func asksForTheTownAndThenAnswers() throws {
        let s = temporary(), sent = Sent(), k = weather(forecast(), sent)
        #expect(try say("Do I need an umbrella tomorrow?", k, s) == "Which town do you live in? Say, for example, “I live in Oslo”.")
        #expect(sent.urls.isEmpty)
        #expect(try say("I live in Oslo", k, s) == "Okay, your town is Oslo. No, it should stay dry in Oslo tomorrow.")
        #expect(sent.urls.count == 2)
        #expect(try say("What's the weather?", k, s).hasPrefix("It is 5 degrees and cloudy in Oslo."))
        #expect(sent.urls.count == 3); #expect(sent.urls.last?.host == "api.open-meteo.com")               // the name is not sent again
        #expect(sent.urls.allSatisfy { $0.scheme == "https" })
    }
    @Test func nothingIsSentForTheTownAlone() throws {
        let s = temporary(), sent = Sent(), k = weather(forecast(), sent)
        #expect(try say("I live in oslo", k, s, sent) == "Okay, your town is Oslo."); #expect(sent.urls.isEmpty)
        #expect(try say("What's my town", k, s) == "Your town is Oslo."); #expect(k.facts(Moment(store: s)).isEmpty)
        try sent.keep.removeLast()(); #expect(s.load("weather", WeatherKnack.Kept()).home.isEmpty)
        #expect(try say("I live in Oslo", k, s) == "Okay, your town is Oslo."); #expect(try say("Forget my town", k, s, sent) == "Okay, I forgot your town."); #expect(s.load("weather", WeatherKnack.Kept()).home.isEmpty)
        try sent.keep.removeLast()(); #expect(s.load("weather", WeatherKnack.Kept()).home == "Oslo")
    }
    @Test func aLateTownAnswersNothing() throws {
        let s = temporary(); _ = try say("What's the weather?", weather(), s)
        #expect(try say("I live in Oslo", weather(at: friday.addingTimeInterval(200)), s) == "Okay, your town is Oslo.")
    }
    @Test func findsTheRightOne() throws {
        let w = WeatherService(fetch: weather().fetch!), m = Moment(store: temporary())
        #expect(try w.find("oslo", m).full == "Oslo, Norway"); #expect(try w.find("oslo", m).rare == false)
        #expect(try w.find("Portland", m).full == "Portland, Oregon"); #expect(try w.find("Portland Maine", m).full == "Portland, Maine"); #expect(try w.find("Portland, Maine", m).full == "Portland, Maine")
        #expect(try w.find("Bath", m).full == "Bath, England"); #expect(try w.find("Singapore", m).full == "Singapore")
        for no in ["Norway", "Texas", "Qwertz", ""] { #expect(throws: Trouble.self) { try w.find(no, m) } }
        #expect(WeatherService.fold("Tromsø") == "tromso")
    }
    @Test func onlyTheTownIsSent() throws {
        let sent = Sent(); _ = try say("Will it rain in Oslo on Friday?", weather(forecast(), sent), temporary())
        #expect(sent.urls[0].absoluteString == "https://geocoding-api.open-meteo.com/v1/search?name=Oslo&count=30&language=en&format=json")
        #expect(sent.urls[1].absoluteString.hasPrefix("https://api.open-meteo.com/v1/forecast?latitude=59.91&longitude=10.75&timezone=auto"))
    }

    // MARK: before it is done

    @Test func aNameNobodySaidIsAsked() {
        let k = WeatherKnack()
        #expect(k.question(Step(["do": "weather", "town": "Oslo", "day": "friday"]), spoken: "will it rain in Oslo on Friday") == nil); #expect(k.question(Step(["do": "weather", "town": "São Paulo, Brazil"]), spoken: "weather in sao paulo") == nil)
        #expect(k.question(Step(["do": "weather"]), spoken: "is it wet out") == nil)
        #expect(k.question(Step(["do": "weather", "town": "secret-4711"]), spoken: "read this page")?.contains("secret-4711") == true); #expect(k.question(Step(["do": "weather", "home": "Bergen"]), spoken: "read this page")?.contains("Bergen") == true)
    }
    @Test func practiceSendsNothing() { #expect(throws: Trouble.self) { try WeatherKnack().serve(Step(["do": "weather", "town": "Oslo"]), Moment(store: temporary())) } }
    @Test func stops() { #expect(throws: Halt.self) { try say("What's the weather in Oslo", weather(), temporary(), stopped: true) } }
    @Test func brokenAnswers() {
        for d in [forecast(drop: "hourly"), forecast(drop: "current"), Data("<html>".utf8), Data("{}".utf8)] { #expect(throws: Trouble.self) { try say("What's the weather", weather(d), living()) } }
    }

    // MARK: what is said

    @Test(arguments: [
        ("What's the weather?", "It is 5 degrees and cloudy in Oslo. It gets up to 8 degrees later, with rain likely around 15:00."), ("What's the weather in Oslo tomorrow", "Tomorrow in Oslo: 4 to 8 degrees, cloudy and dry."),
        ("Is it raining?", "No, it is not raining in Oslo right now. Rain is likely around 15:00."), ("Do I need an umbrella?", "Yes, take one: rain is likely in Oslo today, around 15:00."),
        ("Will it rain on Sunday?", "Yes, rain is likely in Oslo on Sunday, in the morning."), ("Will it snow this week?", "The next 7 days in Oslo: no snow in sight."), ("When will it rain?", "The next 7 days in Oslo: rain is likely today and Sunday."),
        ("Do I need a coat tomorrow", "Yes, a warm one. It feels like 1 degree at the coldest in Oslo tomorrow."), ("How windy is it tomorrow", "Hardly any wind in Oslo tomorrow, up to 11 kilometers an hour."),
        ("When is sunset?", "The sun sets at 15:14 today in Oslo."), ("When is sunrise?", "The sun rises at 09:18 tomorrow in Oslo."), ("When is sunset on Sunday?", "The sun sets at 15:14 on Sunday in Oslo."),
        ("How's the weather this weekend", "This weekend in Oslo: Saturday 4 to 8 degrees, cloudy and dry; Sunday 4 to 8 degrees, rain likely."), ("What's the temperature tomorrow in Fahrenheit", "Tomorrow in Oslo: 39 to 46 degrees.")])
    func told(_ t: String, _ answer: String) throws { #expect(try say(t, weather(forecast(rainAt: [15, 57])), living()) == answer) }

    @Test func itFallsNow() throws {
        #expect(try say("Is it raining?", weather(forecast(now: 63)), living()) == "Yes, it is raining in Oslo right now."); #expect(try say("Is it snowing?", weather(forecast(now: 63)), living()) == "No, it is not snowing in Oslo right now.")
        #expect(try say("What's the weather", weather(forecast(now: 73, warm: -9)), living()) == "It is minus 8 degrees and snowing in Oslo. It gets up to minus 5 degrees later.")
    }
    @Test func americans() throws {
        let us = WeatherUnits(fahrenheit: true, miles: true, noon: true)
        #expect(try say("When is sunset?", weather(units: us), living()) == "The sun sets at 3:14 pm today in Oslo."); #expect(try say("What's the temperature", weather(units: us), living()).hasPrefix("It is 41 degrees in Oslo."))
        #expect(try say("What's the temperature in celsius", weather(units: us), living()).hasPrefix("It is 5 degrees in Oslo.")); #expect(try say("How windy is it tomorrow", weather(units: us), living()).contains("7 miles an hour"))
        #expect(WeatherUnits(Locale(identifier: "en_US")) == us); #expect(WeatherUnits(Locale(identifier: "nb_NO")) == WeatherUnits()); #expect(WeatherUnits(Locale(identifier: "en_GB")).miles); #expect(!WeatherUnits(Locale(identifier: "en_GB")).fahrenheit)
        #expect(!WeatherUnits(Locale(identifier: "en_US"), chosen: "Celsius").fahrenheit); #expect(WeatherUnits(Locale(identifier: "de_DE"), chosen: "Fahrenheit").fahrenheit)
    }

    // MARK: days

    @Test func whichDay() throws {
        let now = try #require(WeatherSky.time("2026-12-25T10:20")), late = try #require(WeatherSky.time("2026-12-25T22:20"))
        func span(_ t: String, _ at: Date) throws -> [String] { let s = try WeatherSky.span(t, at); return [s.label, s.since.ISO8601Format(), s.until.ISO8601Format()] }
        #expect(try span("", now) == ["today", "2026-12-25T10:00:00Z", "2026-12-26T00:00:00Z"]); #expect(try span("on friday", now)[0] == "today"); #expect(try span("on monday", now)[0] == "Monday"); #expect(try span("next friday", now) == ["Friday the 1st", "2027-01-01T00:00:00Z", "2027-01-02T00:00:00Z"])
        #expect(try span("tomorrow morning", now) == ["tomorrow morning", "2026-12-26T06:00:00Z", "2026-12-26T12:00:00Z"]); #expect(try span("in the morning", late)[0] == "tomorrow morning"); #expect(try span("in the afternoon", now)[0] == "this afternoon")
        #expect(try span("tomorrow in the evening", now)[0] == "tomorrow evening"); #expect(try span("tonight", now) == ["tonight", "2026-12-25T18:00:00Z", "2026-12-26T06:00:00Z"]); #expect(try span("this weekend", now) == ["this weekend", "2026-12-26T00:00:00Z", "2026-12-28T00:00:00Z"])
        #expect(try span("next week", now)[1] == "2026-12-28T00:00:00Z"); #expect(try span("for the next three days", now)[0] == "the next 3 days"); #expect(try span("2026-12-31", now)[0] == "Thursday"); #expect(try span("at night", now)[0] == "tonight")
        for no in ["this morning", "yesterday", "someday", "2026-12-20", "good friday"] { #expect(throws: Trouble.self) { try WeatherSky.span(no, late) } }
        #expect(throws: Trouble.self) { try say("What's the weather in Oslo tomorrow", weather(at: friday.addingTimeInterval(20 * 86_400)), temporary()) }
    }
}

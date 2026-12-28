import Foundation
import Testing
@testable import TerpCore

@Suite struct GermanReflexAndKnackTests {
    // MARK: - Reflex translations & safety boundaries

    @Test func layoutDarkModeMediaSpeedSeekChrome() {
        #expect(Tongue.de.command("Mach das Fenster nach links") == "put this window on the left half")
        #expect(Tongue.de.command("Schieb Safari nach rechts") == "put Safari on the right half")
        #expect(Tongue.de.command("Leg Safari links und Notes rechts") == "put Safari on the left and Notes on the right")
        #expect(Tongue.de.command("Safari und Notes nebeneinander") == "put Safari and Notes side by side")

        #expect(Tongue.de.command("Dunkelmodus an") == "dark mode")
        #expect(Tongue.de.command("Hellmodus an") == "light mode")
        #expect(Tongue.de.command("Dunkelmodus aus") == "light mode")

        #expect(Tongue.de.command("Überspring die Werbung") == "skip the ad")
        #expect(Tongue.de.command("Spul 30 Sekunden vor") == "skip ahead 30 seconds")
        #expect(Tongue.de.command("10 Sekunden zurückspulen") == "rewind 10 seconds")
        #expect(Tongue.de.command("Spiel das Video von vorne ab") == "start it over" || Tongue.de.command("Spiel das Video von vorne an") == "start it over")
        #expect(Tongue.de.command("Spiel das Video von vorne an") == "start it over")

        #expect(Tongue.de.command("Lies mir die Auswahl vor") == "read this aloud")
        #expect(Words.voiceSpeed(Tongue.de.command("Sprich schneller"), current: 1.0) == 1.15)
        #expect(Words.voiceSpeed(Tongue.de.command("Sprich langsamer"), current: 1.0) == 0.85)
        #expect(Words.voiceSpeed(Tongue.de.command("Sprich wieder normal"), current: 1.3) == 1.0)

        #expect(Reflexes.wantsChromeTab(Tongue.de.command("Öffne einen neuen Chrome Tab")))
        #expect(Tongue.de.command("Nächster Treffer") == "next match")
        #expect(Tongue.de.command("Suche auf dieser Seite nach Preis") == "find Preis on this page")
        #expect(Tongue.de.command("Zeig mir wo Senden ist") == "where is Senden")
    }

    @Test func negativeCasesAndFragmentsStayUntouched() {
        for phrase in [
            "Wie spät",
            "Wie spät ist",
            "Was ist",
            "Was ist der",
            "Mach das nicht auf",
            "Such nach warum der Himmel blau ist",
            "Ja",
            "Nein",
            "Stopp",
            "Vergiss es",
        ] {
            #expect(Tongue.de.command(phrase) == phrase, "Expected nil translation for \(phrase)")
        }
        // English remains strictly untouched
        #expect(Tongue.en.command("Wie spät ist es") == "Wie spät ist es")
        #expect(Tongue.en.command("Mach das Fenster nach links") == "Mach das Fenster nach links")
    }

    @Test func youtubeGermanSkipButton() {
        let rows = [
            Row(id: 1, kind: .slider, label: "Seek slider", frame: CGRect(x: 100, y: 400, width: 600, height: 10)),
            Row(id: 2, kind: .button, label: "Werbung überspringen", frame: CGRect(x: 620, y: 360, width: 90, height: 30)),
        ]
        #expect(Film.skipButton(rows)?.id == 2)
    }

    @Test func pilotRunsMemoryPrivacyLayoutAndListsInGermanWithoutModel() async {
        let desk = Desk(Fake(form))
        let svc = MacServices(store: temporary(), practice: true)
        svc.tongue = .de
        let (p, b) = pilot(desk, [], svc)
        p.tongue = .de

        let mem = await p.run("Merk dir, dass mein Code 4711 ist")
        #expect(mem?.status == .done && b.asked.isEmpty && svc.notes == ["Mein Code 4711 ist"])

        let priv = await p.run("Schau nie in Safari rein")
        #expect(priv?.status == .done && b.asked.isEmpty && svc.isPrivate("Safari", nil))

        let timerOut = await p.run("Stell einen Timer auf 2 Minuten")
        #expect(timerOut?.status == .done && timerOut?.say == "Okay, 2 Minuten" && b.asked.isEmpty)

        var asked = [String]()
        p.approve = { asked.append($0); return true }
        let addOut = await p.run("Setz Milch, Eier und Brot auf meine Einkaufsliste")
        #expect(addOut?.status == .done && asked.isEmpty && b.asked.isEmpty)
        #expect(addOut?.say.contains("Einkaufsliste") == true && addOut?.say.contains("Milch") == true)

        let readOut = await p.run("Was steht auf meiner Einkaufsliste?")
        #expect(readOut?.status == .done && b.asked.isEmpty)
        #expect(readOut?.say.contains("3 Einträge") == true && readOut?.say.contains("Brot") == true)

        let remOut = await p.run("Streich Eier von meiner Einkaufsliste")
        #expect(remOut?.status == .done && asked.isEmpty && b.asked.isEmpty)
        #expect(remOut?.say.contains("gestrichen") == true)
    }

    // MARK: - QuickKnack (clock, dates, countdowns, random, arithmetic, units, spelling)

    private func quickDE(_ text: String, at: String = "2026-12-25T20:05:00Z", lowest: Bool = false) -> String? {
        let translated = Tongue.de.command(text)
        let date = ISO8601DateFormatter().date(from: at)!
        let k = QuickKnack(
            now: { date },
            locale: { Locale(identifier: "de_DE") },
            zone: { TimeZone(identifier: "Europe/Berlin")! },
            chance: { lowest ? $0.lowerBound : $0.upperBound }
        )
        guard let raw = k.asked(Reflexes.plain(translated), translated) else { return nil }
        return try? k.serve(Step(raw), Moment(store: temporary(), tongue: .de))
    }

    @Test func howManyUsesTheSpokenQuantity() {
        #expect(quickDE("Wie viele Meter sind 5 Kilometer?") == "5 Kilometer sind 5000 Meter.")
        #expect(quickDE("Wie viele Meter sind 0,5 Kilometer?") == "0,5 Kilometer sind 500 Meter.")
        #expect(quickDE("Wie viele Meter sind fünf Kilometer?") == "5 Kilometer sind 5000 Meter.")
        #expect(quickDE("Wie viele Meter sind 0 Kilometer?") == "0 Kilometer sind 0 Meter.")
        #expect(quickDE("Wie viele Minuten hat eine Stunde?") == "1 Stunde sind 60 Minuten.")
        #expect(Tongue.de.command("Nenn mir eine Zufallszahl zwischen einem und zehn") == "pick a random number between 1 and 10")
        #expect(quickDE("Wie viele Minuten sind in einer Stunde?") == "1 Stunde sind 60 Minuten.")
        #expect(quickDE("Wie viele Meter sind in 5 Kilometer?") == "5 Kilometer sind 5000 Meter.")
        let unknown = "Wie viele Meter sind einige Kilometer?"
        #expect(Tongue.de.command(unknown) == unknown)
    }

    @Test func quickClockDateWeekCountdownRandomMathUnitsSpellInGerman() {
        #expect(quickDE("Wie spät ist es?") == "Es ist 21:05 Uhr.")
        #expect(quickDE("Was ist die Uhrzeit") == "Es ist 21:05 Uhr.")
        #expect(quickDE("Wie spät ist es in Tokio?", at: "2026-12-25T20:05:00Z") == "In Tokio ist es 5:05 Uhr, schon Samstag.")
        #expect(quickDE("Wie spät ist es in Wien?", at: "2026-12-25T20:05:00Z") == "In Wien ist es 21:05 Uhr.")

        #expect(quickDE("Welches Datum ist heute?") == "Heute ist Freitag, der 25. Dezember 2026.")
        #expect(quickDE("Welcher Tag ist heute?") == "Heute ist Freitag, der 25. Dezember.")
        #expect(quickDE("Welche Kalenderwoche haben wir?") == "Wir haben Kalenderwoche 52.")
        #expect(quickDE("Welches Jahr haben wir?") == "Wir haben 2026.")
        #expect(quickDE("Welcher Monat ist?") == "Wir haben Dezember.")

        #expect(quickDE("Wie viele Tage noch bis Weihnachten?", at: "2026-12-10T12:00:00Z") == "Noch 15 Tage bis Weihnachten.")
        #expect(quickDE("Wie viele Tage noch bis Weihnachten?", at: "2026-12-24T12:00:00Z") == "Weihnachten ist morgen.")

        #expect(quickDE("Wirf eine Münze", lowest: true) == "Kopf.")
        #expect(quickDE("Kopf oder Zahl", lowest: false) == "Zahl.")
        #expect(quickDE("Würfle", lowest: true) == "Du hast eine 1 gewürfelt.")
        #expect(quickDE("Würfle 2 Würfel", lowest: false) == "Du hast 6 und 6 gewürfelt, zusammen 12.")

        #expect(quickDE("Was ist 12 mal 17 plus 3?") == "Das ist 207.")
        #expect(quickDE("Was sind 15 Prozent von 80?") == "Das ist 12.")
        #expect(quickDE("Was ist die Quadratwurzel aus 144?") == "Das ist 12.")
        #expect(quickDE("Was ist 10 geteilt durch 3?") == "Das ist ungefähr 3,33.")
        #expect(quickDE("Was ist 5 geteilt durch 0?") == "Man kann nicht durch null teilen.")

        #expect(quickDE("Was sind 5 Meilen in Kilometern?") == "5 Meilen sind ungefähr 8,05 Kilometer.")
        #expect(quickDE("100 Grad Celsius in Fahrenheit") == "100 Grad Celsius sind 212 Grad Fahrenheit.")
        #expect(quickDE("Wie schreibt man Übernehmen?") == "Übernehmen buchstabiert man Ü, B, E, R, N, E, H, M, E, N.")
    }

    @Test func quickMathHandlesHalfOfInGerman() {
        #expect(Tongue.de.command("Was ist die Hälfte von 20?") == "what is half of 20")
        #expect(quickDE("Was ist die Hälfte von 20?") == "Das ist 10.")
        #expect(GermanCommands.command("Was ist die Hälfte von") == nil)
    }

    // MARK: - WeatherKnack

    private func mockWeatherData(rainAt: Set<Int> = []) -> Data {
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.timeZone = TimeZone(secondsFromGMT: 0)
        let zero = Date(timeIntervalSince1970: 1_798_156_800)
        var time: [String] = [], temp: [Any] = [], feels: [Any] = [], chance: [Any] = [], codes: [Any] = [], wind: [Any] = [], days: [String] = [], rise: [String] = [], down: [String] = []
        for h in 0..<336 {
            f.dateFormat = "yyyy-MM-dd'T'HH:mm"; time.append(f.string(from: zero.addingTimeInterval(Double(h) * 3600)))
            temp.append(4.0 + Double(h % 24) / 6.0); feels.append(1.0); wind.append(11.0)
            chance.append(rainAt.contains(h) ? 80 : 5); codes.append(rainAt.contains(h) ? 61 : 2)
        }
        for d in 0..<14 {
            f.dateFormat = "yyyy-MM-dd"; let s = f.string(from: zero.addingTimeInterval(Double(d) * 86_400))
            days.append(s); rise.append(s + "T08:15"); down.append(s + "T16:02")
        }
        let o: [String: Any] = [
            "latitude": 52.52, "longitude": 13.40, "generationtime_ms": 0.2, "utc_offset_seconds": 3600, "timezone": "Europe/Berlin",
            "current": ["time": "2026-12-25T10:15", "interval": 900, "temperature_2m": 5.0, "apparent_temperature": 2.0, "weather_code": 2, "wind_speed_10m": 11.0] as [String: Any],
            "hourly": ["time": time, "temperature_2m": temp, "apparent_temperature": feels, "precipitation_probability": chance, "weather_code": codes, "wind_speed_10m": wind] as [String: Any],
            "daily": ["time": days, "sunrise": rise, "sunset": down],
        ]
        return try! JSONSerialization.data(withJSONObject: o)
    }

    @Test func weatherForecastHomeAndNoSpuriousApprovalInGerman() throws {
        let store = temporary()
        let geo = #"{"results":[{"id":2950159,"name":"Berlin","latitude":52.52,"longitude":13.4,"feature_code":"PPLC","country_code":"DE","timezone":"Europe/Berlin","population":3645000,"country":"Germany"}]}"#
        let friday = Date(timeIntervalSince1970: 1_798_156_800 + 9 * 3600 + 20 * 60)
        let k = WeatherKnack(fetch: { url, m in
            try m.check()
            return url.host == "geocoding-api.open-meteo.com" ? Data(geo.utf8) : mockWeatherData(rainAt: [34])
        }, clock: { friday }, units: { WeatherUnits() })

        let homeReq = Tongue.de.command("Ich wohne in Berlin")
        let homeStep = try #require(Knacks.asked(homeReq))
        #expect(k.question(Step(homeStep), spoken: "Ich wohne in Berlin") == nil)
        let setRes = try k.serve(Step(homeStep), Moment(store: store, tongue: .de))
        #expect(setRes == "Okay, dein Wohnort ist Berlin.")

        let todayReq = Tongue.de.command("Wie wird das Wetter heute in Berlin?")
        let todayStep = try #require(Knacks.asked(todayReq))
        #expect(k.question(Step(todayStep), spoken: "Wie wird das Wetter heute in Berlin?") == nil)
        let todayOut = try k.serve(Step(todayStep), Moment(store: store, tongue: .de))
        #expect(todayOut.contains("In Berlin sind es 5 Grad") && todayOut.contains("es bleibt trocken"))

        let rainReq = Tongue.de.command("Regnet es morgen?")
        let rainStep = try #require(Knacks.asked(rainReq))
        let rainOut = try k.serve(Step(rainStep), Moment(store: store, tongue: .de))
        #expect(rainOut.contains("Regen") && rainOut.contains("morgen"))

        let sunReq = Tongue.de.command("Wann geht die Sonne unter?")
        let sunStep = try #require(Knacks.asked(sunReq))
        let sunOut = try k.serve(Step(sunStep), Moment(store: store, tongue: .de))
        #expect(sunOut.contains("Die Sonne geht heute in Berlin um 16:02 Uhr unter"))
    }

    // MARK: - SpeakersKnack, HealthKnack, CalendarKnack, AgendaKnack, MusicKnack

    @Test func calendarQuestionsWithoutTheWordCalendar() throws {
        let today = try #require(Knacks.asked(Tongue.de.command("Was steht heute an?")))
        #expect(today["do"] == "calendar" && today["act"] == "read" && today["when"] == "today")
        let next = try #require(Knacks.asked(Tongue.de.command("Wann ist meine nächste Verabredung?")))
        #expect(next["do"] == "calendar" && next["act"] == "next")
        let unrelated = "Was steht heute an der Tafel?"
        #expect(Tongue.de.command(unrelated) == unrelated)
    }

    @Test func speakersCalendarAgendaMusicAndHealthInGerman() throws {
        // Speakers: direct German command skips spurious prompt, switches device, replies in German
        final class FakeRigState: @unchecked Sendable {
            var out = [SoundDevice(uid: "m", name: "MacBook Pro Lautsprecher", way: .builtIn, isOn: true),
                       SoundDevice(uid: "h", name: "Sony Headphones", way: .bluetooth)]
            var mics = [SoundDevice(uid: "mm", name: "MacBook Mikrofon", way: .builtIn, isOn: true),
                        SoundDevice(uid: "y", name: "Yeti Mic", way: .usb)]
            var level = 50
        }
        let state = FakeRigState()
        let rig = SoundRig(
            list: { $0 ? state.mics : state.out },
            use: { uid, mic in
                if mic { state.mics = state.mics.map { var d = $0; d.isOn = d.uid == uid; return d } }
                else { state.out = state.out.map { var d = $0; d.isOn = d.uid == uid; return d } }
            },
            level: { _ in state.level },
            setLevel: { _, to in state.level = to; return true }
        )
        let speakers = SpeakersKnack(rig: rig)
        let swOutCmd = Tongue.de.command("Schalt den Ton über die Kopfhörer")
        let swOutStep = try #require(Knacks.asked(swOutCmd))
        #expect(speakers.question(Step(swOutStep), spoken: "Schalt den Ton über die Kopfhörer") == nil)
        // Page injection protection remains intact when spoken lacks audio words
        #expect(speakers.question(Step(swOutStep), spoken: "Öffne die Seite") != nil)
        let swRes = try speakers.serve(Step(swOutStep), Moment(store: temporary(), tongue: .de))
        #expect(swRes == "Der Ton läuft jetzt über Sony Headphones.")

        let micLevelCmd = Tongue.de.command("Stell das Mikrofon auf 70 Prozent")
        let micLevelStep = try #require(Knacks.asked(micLevelCmd))
        #expect(speakers.question(Step(micLevelStep), spoken: "Stell das Mikrofon auf 70 Prozent") == nil)
        let lvlRes = try speakers.serve(Step(micLevelStep), Moment(store: temporary(), tongue: .de))
        #expect(lvlRes == "MacBook Mikrofon steht jetzt auf 70 Prozent.")

        // Health: battery & disk in German
        final class FakeHealth: HealthTools, @unchecked Sendable {
            let real = false, me = 1
            func run(_ path: String, _ args: [String], seconds: Double, stopped: () -> Bool) throws -> (code: Int, text: String) {
                if path.contains("pmset") { return (0, "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t82%; discharging; 3:20 remaining") }
                if path.contains("sw_vers") { return (0, "ProductName:\t\tmacOS\nProductVersion:\t\t15.4\nBuildVersion:\t\t24E1") }
                return (0, "")
            }
            func apps() -> [HealthApp] { [] }
            func quit(_ app: HealthApp, stopped: () -> Bool) throws -> Bool { false }
            func room() -> Double? { nil }
            func hot() -> Bool { false }
            func sounding() -> [Int]? { [] }
        }
        let health = HealthKnack(tools: FakeHealth())
        let battCmd = Tongue.de.command("Wie voll ist mein Akku?")
        let battStep = try #require(Knacks.asked(battCmd))
        let battRes = try health.serve(Step(battStep), Moment(store: temporary(), practice: false, tongue: .de))
        #expect(battRes.contains("Der Akku ist bei 82 Prozent") && battRes.contains("3 Stunden und 20 Minuten"))

        // Calendar: German inquiry requires no spurious question
        let calCmd = Tongue.de.command("Was steht heute im Kalender?")
        let calStep = try #require(Knacks.asked(calCmd))
        #expect(CalendarKnack().question(Step(calStep), spoken: "Was steht heute im Kalender?") == nil)

        // Agenda & Music translations reach knacks
        #expect(Knacks.asked(Tongue.de.command("Welche Wecker habe ich?"))?["do"] == "alarm")
        #expect(Knacks.asked(Tongue.de.command("Wie lange läuft mein Timer noch?"))?["do"] == "alarm")
        #expect(Knacks.asked(Tongue.de.command("Welches Lied läuft gerade?"))?["act"] == "now")
        let musicStep = Knacks.asked(Tongue.de.command("Spiel Musik von Daft Punk"))
        #expect(musicStep?["what"] == "Daft Punk" && musicStep?["kind"] == "artist")
    }
}

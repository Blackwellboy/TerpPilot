package terp.core

import java.time.LocalDate
import java.time.ZonedDateTime
import org.junit.Assert.*
import org.junit.Test

class ReflexQuickTest {
    private val requests = """
        Tokyo|What time is it in Tokyo?
        Tokyo|tell me the time in Tokyo
        Tokyo|tell me what time it is in Tokyo
        Paris|what's the local time in Paris
        UTC|give me the time in UTC
        Sydney|current time in Sydney
        London|time now in London
        Brisbane|time in Brisbane please
        New York|Hey, what's the time in New York?
        Los Angeles|what time is it in Los Angeles right now
        Dubai|Dubai time
        Singapore|time in Singapore now
        Berlin|what time is it in Berlin?
        India|what time is it in India
        Japan|what's the time in Japan
        Germany|time in Germany
        Seoul|Could you tell me the time in Seoul?
        Bangkok|time in Bangkok
        Mumbai|time in Mumbai
        Auckland|what time is it in Auckland
        city|time in Australia
        city|what time is it in Canada?
        city|do you know what time it is in Spain?
        city|what's the time in the US
        city|time in Georgia
        city|what time is it in Springfield
        local|what time is it
        local|current time please
        local|Okay, tell me the time.
        local|what's the local time

        March|what day is the 24th of March
        March|what day is March twenty fourth
        March|what day of the week is 24 March 2027
        May|what day is May third
        July|what day does July 4th fall on
        January|what day is January 1st 2028?
        February|what day of the week is 29 February 2028
        December|what weekday is December 25
        June|what day is the first of June
        August|what day is August twenty-first
        Easter|how many days until Easter
        Easter|days to Easter Sunday
        Easter|how many days till Easter 2028
        May|how many days until 3 May
        May|days until May 3rd
        May|how many days to the third of May
        December|days till Christmas
        January|how many days until New Year's Day
        June|days until 30 June
        October|how many days until October 31st?
        week|what week is it
        week|what week number is it
        week|what's the week number
        week|what week are we in
        date|what's the date today
        date|what day is it today
        date|what's today's date
        date|what day is tomorrow
        date|what is the date
        date|what's the date tomorrow

        12|15 % of 80
        12|what's fifteen percent of eighty?
        25|ten per cent of two hundred and fifty
        9|calculate 30% of 30
        391|17 × 23
        About 112.65 km|70 miles in kilometres
        About 1.61 km|one mile in km
        About 6.21 mi|10 km to miles
        5 mi|convert 8.04672 kilometres to miles
        100 cm|a metre in centimetres
        30.48 cm|1 foot in cm
        2.54 cm|one inch in centimetres
        12 in|one foot in inches
        About 1.83 m|six feet in meters
        356 °F|180 °C in Fahrenheit
        32 °F|zero degrees Celsius in Fahrenheit
        0 °C|what is 32 Fahrenheit in Celsius
        100 °C|212 F to C
        -40 °F|minus forty celsius to fahrenheit
        500 g|half a kilo in grams
        About 2.2 lb|one kilogram in pounds
        About 4.54 kg|ten pounds in kg
        500 ml|half a litre in ml
        1.5 l|1500 ml to litres
        1.5 l|1500 mL to L
        0.5 cm|5 MM to CM
        0.00125 m|1.25 mm to metres
        93.75 ml for a metric cup. About 88.72 ml for a US cup.|half of 3/4 cup in ml
        250 ml for a metric cup. About 236.59 ml for a US cup.|one cup in millilitres
        30.8 each|split 84 by 3 with 10 % tip
        25 each|split a hundred between four
        11 each|split thirty by three with ten percent tip
        About 33.33 each|split 100 three ways

        2700|wake me in 45 minutes
        2700|wake me up in forty five minutes
        1800|wake me up in half an hour
        5400|wake me in an hour and a half
        1200|please wake me up in twenty minutes
        900|wake me in a quarter of an hour
        5400|timer for an hour and a half
        5400|start a ninety minute timer
        90|timer for a minute and a half
        90|timer 1m30s
        1800|set a timer for half an hour
        300|start a five minute timer
        600|set a timer for ten minutes
        120|two minute timer please
        2700|timer for three quarters of an hour
        900|timer for a quarter hour
        07:00|wake me at seven am
        07:30|wake me at half past seven in the morning
        18:00|alarm for 6 pm
        07:15|set an alarm for 07:15
        day|set an alarm for next weekend
        day|wake me up next weekend
        day|alarm for next weekend
        remind|remind me tomorrow at 9
        remind|remind me tomorrow at nine am
        cancel|cancel my 7 o'clock alarm
        cancel|cancel my seven am alarm
        cancel|delete my 07:30 alarm
        left|how long is left
        left|how much time is left on my timer

        off|turn that off again
        off|switch that off
        louder|a bit louder
        louder|a little louder please
        quieter|a bit quieter
        quieter|a little bit softer
        louder|volume up
        quieter|turn it down a bit
        louder|make it a little louder
        mute|mute the music
        unmute|unmute
        timed|mute for an hour
        timed|mute for thirty minutes
        torch|torch
        flashlight on|turn on the torch
        flashlight off|torch off
        flashlight off|turn the flashlight off again
        flashlight on|switch the torch on again
        battery|battery?
        battery|what's my battery at
        battery|how much charge do I have left
        battery|check my battery level please
        battery|battery percent
        battery|how much battery is left?
        next|what's my next alarm
        next|when is my next alarm?
        next|what time is my next alarm
        bluetooth|is Bluetooth on?
        bluetooth|is my bluetooth off
        bluetooth|is bluetooth enabled
    """.trimIndent().lines().filter(String::isNotEmpty)

    @Test fun `phone state stays local and needs an unlocked phone`() = kotlinx.coroutines.runBlocking {
        val phone = FakePhone().apply { onServe = { it.string("kind")!! } }
        val pilot = Pilot(phone, phone, { error("No planner") }, { null }, { error("No action") })
        for ((goal, kind) in listOf("when is my next alarm" to "NEXT_ALARM", "is Bluetooth on" to "BLUETOOTH", "how long is left on the timer" to "TIMER_LEFT")) {
            val result = pilot.run(goal)
            assertEquals(Status.ANSWER, result.status)
            assertEquals(kind, result.say)
            assertFalse(result.usedModel)
        }
        phone.locked = true
        assertEquals(Status.FAIL, pilot.run("when is my next alarm").status)
        assertEquals(3, phone.served.size)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun weightUnitAliases() {
        for ((phrase, expected) in listOf(
            "2.5 kgs to lbs" to "About 5.51 lb",
            "0.25 kilogrammes in grammes" to "250 g",
            "1000 grammes to kgs" to "1 kg",
            "one kilogramme to grams" to "1000 g"
        )) {
            val move = Reflexes.read(phrase, null, emptyList())
            assertEquals(phrase, expected, (move as? Move.Tell)?.words)
        }
        assertNull(ReflexMeasures.read("2 kgs to litres"))
    }

    @Test fun requests() {
        assertEquals(153, requests.distinct().size)
        for (row in requests) {
            val phrase = row.substringAfter('|')
            val expected = row.substringBefore('|')
            assertNull(phrase, Reflexes.clarificationLine(phrase))
            val move = Reflexes.read(phrase, null, emptyList())
            val answer = (move as? Move.Tell)?.words.orEmpty()
            val refusal = (move as? Move.Refuse)?.words.orEmpty()
            val step = (move as? Move.Do)?.steps?.singleOrNull()
            when (expected) {
                "next" -> assertEquals(phrase, Move.State.NEXT_ALARM, move)
                "bluetooth" -> assertEquals(phrase, Move.State.BLUETOOTH, move)
                "left" -> assertEquals(phrase, Move.State.TIMER_LEFT.takeIf { "timer" in phrase }, move)
                "city" -> assertTrue(phrase, answer.startsWith("Which city"))
                "day" -> assertTrue(phrase, answer.startsWith("Saturday or Sunday?"))
                "off" -> assertTrue(phrase, answer.contains("switch off?"))
                "torch" -> assertTrue(phrase, answer.contains("on or off?"))
                "timed" -> assertTrue(phrase, refusal.contains("cannot unmute"))
                "cancel" -> assertTrue(phrase, refusal.contains("cancel that alarm in Clock"))
                "remind" -> assertTrue(phrase, refusal.contains("cannot schedule a reminder"))
                "local" -> assertTrue(phrase, answer.matches(Regex("""It is \d\d:\d\d\.""")))
                "week" -> assertTrue(phrase, answer.startsWith("ISO week "))
                "date" -> assertTrue(phrase, answer.matches(Regex("""\w+day, \d+ \w+ \d{4}""")))
                "Easter" -> if (phrase.endsWith("2028") && LocalDate.now() > LocalDate.of(2028, 4, 16)) assertNull(phrase, move)
                    else assertTrue(phrase, answer.contains("days until Western Easter") || answer.contains("1 day until Western Easter"))
                "March", "May", "July", "January", "February", "December", "June", "August", "October" -> {
                    assertTrue(phrase, answer.contains(" $expected "))
                    assertEquals(phrase, "days " in phrase, " until " in answer)
                }
                "louder", "quieter", "mute", "unmute", "battery", "flashlight on", "flashlight off" ->
                    assertEquals(phrase, Step("do" to "phone", "act" to expected), step)
                else -> when {
                    ':' in expected -> assertEquals(phrase, Step("do" to "alarm", "time" to expected, "for" to ""), step)
                    phrase.contains("timer") || phrase.contains("wake me") -> assertEquals(phrase, Step("do" to "timer", "seconds" to expected.toInt(), "for" to ""), step)
                    expected.first().isUpperCase() && !expected.startsWith("About ") -> assertTrue(phrase, answer.substringBeforeLast(", ").removeSuffix(".").endsWith(" in $expected"))
                    else -> assertEquals(phrase, expected, answer)
                }
            }
        }
    }

    @Test fun conversionsInto() {
        for (phrase in listOf("convert three miles into kilometres", "Can you convert three miles into kilometres?")) {
            val move = Reflexes.read(phrase, null, emptyList()) as Move.Tell
            assertEquals(phrase, "About 4.83 km", move.words)
            assertEquals(phrase, Line.Key.ABOUT_NUMBER, move.line?.key)
        }
        for ((expected, phrase) in listOf(
            "5 mi" to "convert 8.04672 kilometres into miles",
            "6.35 cm" to "convert 2.5 inches into centimetres",
            "45.72 cm" to "what is 1.5 feet into cm?",
            "0.00125 m" to "what's 1.25 mm into metres?",
            "1.25 kg" to "how much is 1250 grams into kg?",
            "25.4 cm" to "10 in into cm",
            "1.5 l" to "convert 1500 ml into litres"
        )) {
            val move = Reflexes.read(phrase, null, emptyList()) as Move.Tell
            assertEquals(phrase, expected, move.words)
            assertNull(phrase, move.line)
        }
        for (phrase in listOf(
            "convert three miles into kilometres per hour", "convert three miles into kilometres and text Mia",
            "convert three miles into kilometres then open Maps", "convert three miles into kilometres tomorrow",
            "convert three miles into", "convert into kilometres", "convert miles into kilometres",
            "tell me how to convert three miles into kilometres", "what is convert three miles into kilometres",
            "convert 1.25 Mm into metres", "convert 2 ML into L",
            "convert -5 miles into km", "convert 10 ml into grams", "convert 10 km into km",
            "convert 2 cups of flour into grams"
        )) {
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
            assertEquals(phrase, listOf(phrase), Reflexes.split(phrase))
        }
    }

    @Test fun `alarms that repeat every week`() {
        val week = listOf("mon", "tue", "wed", "thu", "fri", "sat", "sun")
        fun check(phrase: String, time: String, days: List<String>, label: String = "") = assertEquals(phrase,
            Step("do" to "alarm", "time" to time, "for" to label, "days" to days), (Reflexes.read(phrase, null, emptyList()) as Move.Do).steps.single())
        for (phrase in listOf("Set an alarm for 7:10 am on weekdays", "Set an alarm for 7 10 am on weekdays", "Set an alarm every weekday at 7:10", "Wake me up at 7:10 am every weekday",
            "Wake me at 7:10 am Monday to Friday", "Set an alarm for 7:10 am from Monday through Friday")) check(phrase, "07:10", week.take(5))
        for (phrase in listOf("Set an alarm for 8 am every day", "Set an alarm for 8 am daily", "Wake me every day at 8 am")) check(phrase, "08:00", week)
        check("Set an alarm for 9 am on weekends", "09:00", week.drop(5))
        check("Set an alarm for 7 am named rowing weekdays", "07:00", week.take(5), "rowing")
        check("Set an alarm for 7 am called tablets Mondays", "07:00", listOf("mon"), "tablets")
        check("Set an alarm for 7 am named three times on weekends", "07:00", week.drop(5), "three times")
        check("Set an alarm for 9 am for rowing on weekends", "09:00", week.drop(5), "rowing")
        check("Set an alarm for 9 am weekends for rowing", "09:00", week.drop(5), "rowing")
        check("Set an alarm for 8 am for tablets daily", "08:00", week, "tablets")
        check("Set an alarm for 6:30 am on Mondays and Thursdays", "06:30", listOf("mon", "thu"))
        check("Set an alarm for 6:30 am every Monday, Wednesday and Friday for school", "06:30", listOf("mon", "wed", "fri"), "school")
        // One day of its own is nothing that an alarm can have. That is not "every week".
        for (phrase in listOf("Set an alarm for 7 am on Monday", "Set an alarm for 7 am next Monday", "Set an alarm for 7 am every other day", "Set an alarm for 7 am every day except Sunday",
            "Set an alarm for 7 am on Mondays and Tuesday", "Set a timer for ten minutes every day", "Set an alarm for 7 am every first Monday",
            "Set an alarm for 7 am weekdays for three times", "Set an alarm for 7 am for twice daily", "Wake me at 7 am for only once on Fridays",
            "Wake me at 7 am for three times on weekdays", "Wake me at 7 am weekdays for three repetitions",
            "Wake me up by 5:23 am for just three weekdays", "Wake me at 6:42 am for two consecutive weekdays", "Set an alarm for 14:36 for alternating Fridays",
            "Set an alarm for 06:18 for alternate Tuesdays and Thursdays", "Set an alarm for 7 am for several weekends"))
            assertFalse(phrase, Reflexes.read(phrase, null, emptyList()) is Move.Do)
    }

    @Test fun calendarBoundaries() {
        val today = LocalDate.of(2026, 12, 27)
        assertEquals("Wednesday, 24 March 2027", ReflexDates.read("what day is the 24th of march", today))
        assertEquals("127 days until Monday, 3 May 2027.", ReflexDates.read("days until may third", today))
        assertEquals("91 days until Western Easter, Sunday, 28 March 2027.", ReflexDates.read("days until easter", today))
        assertEquals("1 day until Western Easter, Sunday, 16 April 2028.", ReflexDates.read("days until easter", LocalDate.of(2028, 4, 15)))
        assertEquals("ISO week 53 of 2020.", ReflexDates.read("what week is it", LocalDate.of(2021, 1, 1)))
        for ((date, expected) in listOf(
            LocalDate.of(2021, 1, 3) to "ISO week 53 of 2020.", LocalDate.of(2021, 1, 4) to "ISO week 1 of 2021.",
            LocalDate.of(2022, 1, 1) to "ISO week 52 of 2021.", LocalDate.of(2022, 1, 3) to "ISO week 1 of 2022.",
            LocalDate.of(2024, 12, 29) to "ISO week 52 of 2024.", LocalDate.of(2024, 12, 30) to "ISO week 1 of 2025.",
            LocalDate.of(2025, 12, 29) to "ISO week 1 of 2026.", LocalDate.of(2026, 12, 31) to "ISO week 53 of 2026.",
            LocalDate.of(2027, 1, 3) to "ISO week 53 of 2026.", LocalDate.of(2027, 1, 4) to "ISO week 1 of 2027."
        )) assertEquals(date.toString(), expected, ReflexDates.read("what week number is it today", date))
        for (phrase in listOf("what week is it today", "what week number is it now", "what week number is it right now",
            "what week is this", "what week number is this week", "what week number is today", "what week number are we in",
            "which week number is it", "which week are we in", "what iso week is it", "what's the current week",
            "what's the current week number", "what's the iso week", "what's the iso week number",
            "what's the week number today", "what's today's week number", "what week of the year is it", "what's the week of the year")) {
            assertEquals(phrase, "ISO week 1 of 2025.", ReflexDates.read(phrase, LocalDate.of(2024, 12, 30)))
            assertTrue(phrase, ((Reflexes.read("$phrase?", null, emptyList()) as? Move.Tell)?.words.orEmpty()).matches(Regex("""ISO week \d{1,2} of \d{4}\.""")))
        }
        for (phrase in listOf("what's the week", "what week", "what week is it tomorrow", "what week number is tomorrow",
            "what week is next week", "what week is that", "what week of the month is it", "what's this week's number",
            "what's the current week at work", "what week number is it in tokyo", "what week number is it and text mia")) {
            assertNull(phrase, ReflexDates.read(phrase, LocalDate.of(2024, 12, 30)))
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
            assertEquals(phrase, listOf(phrase), Reflexes.split(phrase))
        }
        assertEquals("Tuesday, 29 February 2028", ReflexDates.read("what day is february 29", today))
        assertEquals("Tuesday, 29 February 2028", ReflexDates.read("what day is february 29 in 2028", today))
        assertEquals("Tuesday, 29 February 2028", ReflexDates.read("what day is the 29th of february of 2028", today))
        assertEquals("429 days until Tuesday, 29 February 2028.", ReflexDates.read("days until february 29,2028", today))
        assertEquals("Western Easter, Sunday, 16 April 2028", ReflexDates.read("what day is easter in 2028", today))
        assertEquals("Saturday, 1 January 2028", ReflexDates.read("what day is new year's day in 2028", today))
        assertNull(ReflexDates.read("what day is february 29 in 2100", today))
        assertNull(ReflexDates.read("days until christmas in 2025", today))
        assertNull(ReflexDates.read("what day is february 29 2027", today))
        assertNull(ReflexDates.read("days until 3 may 2025", today))
        assertNull(ReflexDates.read("what day is may the very first", today))
    }

    @Test fun `minutes before a month are not the day of that month`() {
        for (text in listOf("Remind me at 23:59 December 31, 2026", "Meet at 09:00 February 29, 2028",
                "Call at 08:35:59 April 30", "Meet at 12:00 on 29 February 2028")) {
            assertNull(text, Reflexes.clarificationLine(text))
        }
        for (text in listOf("Meet at 08:15 February 29, 2027", "Remind me at 09:12 April 31",
                "Meet at 08:15 on 29 February 2100")) {
            assertEquals(text, Line.Key.CLARIFY_BAD_DATE, Reflexes.clarificationLine(text)?.key)
        }
    }

    @Test fun datesBesideToday() {
        for (s in listOf("what was yesterday's date", "what day was yesterday", "what date was it yesterday", "what was the date yesterday")) {
            assertEquals(s, "Thursday, 29 February 2024", ReflexDates.read(s, LocalDate.of(2024, 3, 1)))
            assertEquals(s, "Wednesday, 31 December 2025", ReflexDates.read(s, LocalDate.of(2026, 1, 1)))
        }
        val last = LocalDate.of(2025, 12, 31)
        for (s in listOf("what is tomorrow's date", "what's the date tomorrow", "what day is tomorrow", "what date will it be tomorrow")) {
            assertEquals(s, "Thursday, 1 January 2026", ReflexDates.read(s, last))
        }
        assertEquals("Wednesday, 31 December 2025", ReflexDates.read("what date is it", last))
        assertNull(ReflexDates.read("what's tomorrow's date in tokyo", last))
        assertNull(ReflexDates.read("what day was yesterday and call sam", last))
    }

    @Test fun holidaysBeforeTheCalendarCutoff() {
        val today = LocalDate.of(2026, 12, 31)
        for (s in listOf("what day is new year's day 1582", "what day is easter 1500", "days until christmas 0000")) {
            assertNull(s, ReflexDates.read(s, today))
        }
        assertEquals("Saturday, 1 January 1583", ReflexDates.read("what day is new year's day 1583", today))
    }

    @Test fun isoCalendarQuestions() {
        val today = LocalDate.of(2025, 12, 31)
        for (s in listOf("what day is 2028-02-29", "what weekday is 2028-02-29", "what day does 2028-02-29 fall on")) {
            assertEquals(s, "Tuesday, 29 February 2028", ReflexDates.read(s, today))
        }
        assertEquals("1 day until Thursday, 1 January 2026.", ReflexDates.read("days until 2026-01-01", today))
        assertEquals("0 days until Wednesday, 31 December 2025.", ReflexDates.read("days till 2025-12-31", today))
        for (s in listOf("what day is 2026-02-29", "what day is 2025-00-01", "what day is 2026-04-31",
            "what day is 1582-12-31", "days until 2025-12-30", "what day is 02/03/2026",
            "what day is 2026-01-01 at noon", "what day is 2026-01-01 and open maps")) {
            assertNull(s, ReflexDates.read(s, today))
        }
    }

    @Test fun sameInstant() {
        fun time(place: String, now: String) = ReflexWorldTime.read("time in $place", ZonedDateTime.parse(now))?.words
        assertEquals("It is 16:00 in the United Arab Emirates.", time("the united arab emirates", "2026-07-01T12:00Z"))
        assertEquals("It is 00:00 in the United Arab Emirates, Friday.", time("the united arab emirates", "2026-12-31T20:00Z"))
        assertEquals("It is 16:00 in the UAE.", time("the uae", "2026-07-01T12:00Z"))
        assertEquals("Which city or region do you mean?", time("australia", "2026-07-01T12:00Z"))
        assertTrue(Reflexes.read("What time is it in the United Arab Emirates?", null, emptyList()) is Move.Tell)
        assertNull(Reflexes.read("What time is it in the United Arab Emirates tomorrow?", null, emptyList()))
        assertEquals("It is 04:00 in Tokyo, Friday.", time("tokyo", "2026-12-31T19:00Z"))
        assertEquals("It is 20:00 in New York, Wednesday.", time("new york", "2026-07-02T00:00Z"))
        assertEquals("It is 09:00 in São Paulo.", time("sa\u0303o paulo", "2026-07-01T12:00Z"))
        assertEquals("It is 09:00 in São Paulo.", time("são paulo", "2026-07-01T12:00Z"))
        assertEquals("It is 22:00 in Rio de Janeiro, Tuesday.", time("rio de janeiro", "2026-07-01T01:00Z"))
        assertNull(time("rio de janeiro tomorrow", "2026-07-01T12:00Z"))
        assertEquals("It is 17:45 in Nepal.", time("nepal", "2026-07-02T12:00Z"))
        assertEquals("It is 07:00 in New York.", time("new york", "2026-01-02T12:00Z"))
        val july = "2026-07-02T12:00Z"
        val jan = "2026-01-02T12:00Z"
        for ((place, inJuly, inJan) in listOf(
            Triple("gold coast", "It is 22:00 in Gold Coast.", "It is 22:00 in Gold Coast."),
            Triple("cairns", "It is 22:00 in Cairns.", "It is 22:00 in Cairns."),
            Triple("wollongong", "It is 22:00 in Wollongong.", "It is 23:00 in Wollongong."),
            Triple("geelong", "It is 22:00 in Geelong.", "It is 23:00 in Geelong."),
            Triple("broken hill", "It is 21:30 in Broken Hill.", "It is 22:30 in Broken Hill."),
            Triple("alice springs", "It is 21:30 in Alice Springs.", "It is 21:30 in Alice Springs."),
            Triple("fremantle", "It is 20:00 in Fremantle.", "It is 20:00 in Fremantle."),
            Triple("brisbane", "It is 22:00 in Brisbane.", "It is 22:00 in Brisbane."),
            Triple("hobart", "It is 22:00 in Hobart.", "It is 23:00 in Hobart."),
            Triple("darwin", "It is 21:30 in Darwin.", "It is 21:30 in Darwin.")
        )) {
            assertEquals(place, inJuly, time(place, july))
            assertEquals(place, inJan, time(place, jan))
        }
        assertEquals("It is 22:00 in Gold Coast.", ReflexWorldTime.read("gold coast time", ZonedDateTime.parse(jan))?.words)
        assertEquals("It is 23:30 in Gold Coast.", time("gold coast", "2026-01-02T13:30Z"))
        assertEquals("It is 00:30 in Wollongong, Saturday.", time("wollongong", "2026-01-02T13:30Z"))
        assertEquals("It is 00:00 in Broken Hill, Saturday.", time("broken hill", "2026-01-02T13:30Z"))
        assertEquals("Which city or region do you mean?", time("australia", july))
        assertEquals("Which city or region do you mean?", time("australia", jan))
        for (other in listOf("newcastle", "n.s.w.", "w.a.", "gold coast tomorrow")) assertNull(other, time(other, jan))
        assertNull(time("unknown", "2026-01-02T12:00Z"))
    }

    @Test fun dottedPlaceNames() {
        fun time(place: String, now: String = "2026-07-01T12:00Z") =
            ReflexWorldTime.read("time in $place", ZonedDateTime.parse(now))
        assertEquals("It is 08:00 in Washington DC.", time("washington, d.c.")?.words)
        assertEquals("It is 07:00 in Washington DC.", time("washington d.c", "2026-01-01T12:00Z")?.words)
        assertEquals("It is 08:00 in NYC.", time("n.y.c.")?.words)
        assertEquals("It is 13:00 in the UK.", time("the u.k.")?.words)
        for (place in listOf("washington", "the u.s.")) assertEquals(Line.Key.WHICH_CITY, time(place)?.line?.key)
        assertNull(time("n.y.c. and london"))
        val reply = Reflexes.read("What time is it in Washington, D.C.?", null, emptyList()) as? Move.Tell
        assertTrue(reply?.words?.contains("Washington DC") == true)
    }

    @Test fun newZealandClocks() {
        fun time(place: String, now: String) = ReflexWorldTime.read("time in $place", ZonedDateTime.parse(now))?.words
        val summer = "2026-01-02T10:30Z"
        val winter = "2026-07-01T11:30Z"
        assertEquals("It is 23:30 in Christchurch.", time("christchurch", summer))
        assertEquals("It is 23:30 in Dunedin.", time("dunedin", winter))
        assertEquals("It is 00:15 in the Chatham Islands, Saturday.", time("the chatham islands", summer))
        assertEquals("It is 00:15 in Chatham Islands, Thursday.", time("chatham islands", winter))
        assertEquals(Move.Tell(Line(Line.Key.WHICH_CITY)), ReflexWorldTime.read("time in new zealand"))
        assertNull(time("chatham", summer))
    }

    @Test fun existingTimeQuestions() {
        for (s in listOf("Wie spät ist es in Rom?", "¿Qué hora es en París?", "Quelle heure est-il à Rome ?", "Que horas são em Lisboa?", "Che ore sono a Roma?",
            "Wie spät ist es in Tokio?", "¿Qué hora es en Tokio?", "Quelle heure est-il à Tokyo?", "Que horas são em Tóquio?", "Che ore sono a Tokyo?")) {
            val move = Reflexes.read(s, null, emptyList()) as Move.Tell
            assertTrue(s, move.line?.key in setOf(Line.Key.TIME_IN, Line.Key.TIME_IN_DAY))
        }
        assertNull(Reflexes.read("Wie spät ist es in Tokio und in Berlin?", null, emptyList()))
        for ((s, city) in listOf(
            "Wie spät ist es in Wien?" to "Wien", "Wie viel Uhr ist es in München?" to "München",
            "Sag mir die Uhrzeit in Zürich" to "Zürich", "Wie spät ist es in Brüssel, bitte?" to "Brüssel",
            "Wie spät ist es in Lissabon?" to "Lissabon", "Wie spät ist es in Athen?" to "Athen",
            "Wie spät ist es in Moskau?" to "Moskau", "Wie spät ist es in Singapur?" to "Singapur",
            "Wie spät ist es in Mu\u0308nchen?" to "München"
        )) {
            val move = Reflexes.read(s, null, emptyList()) as Move.Tell
            assertTrue(s, move.line?.key in setOf(Line.Key.TIME_IN, Line.Key.TIME_IN_DAY))
            assertEquals(s, city, move.line?.args?.get(1))
        }
        for (s in listOf("Wie spät ist es in Wien morgen?", "Wie spät ist es in München und in Zürich?",
            "Wie spät ist es in Australien?", "Wie spät ist es in den USA?", "Wie spät ist es in Österreich?", "What time is it in Wien?")) {
            assertNull(s, Reflexes.read(s, null, emptyList()))
        }
        assertNull(Reflexes.read("¿Qué hora es en Tokio mañana?", null, emptyList()))
        assertEquals(Move.Tell("0.00001 km"), Reflexes.read("1 cm to km", null, emptyList()))
        assertEquals(Move.Tell("About 0.0022 lb"), Reflexes.read("1 g to lb", null, emptyList()))
    }

    @Test fun `an ordinary word is not a quantity followed by a unit`() {
        for (text in listOf("am to km", "ac to f", "aft to cm", "onefoot in inches")) {
            assertNull(text, Reflexes.read(text, null, emptyList()))
        }
        assertEquals(Move.Tell("2500 m"), Reflexes.read("2.5km to m", null, emptyList()))
        assertEquals(Move.Tell("0.001 km"), Reflexes.read("a metre to km", null, emptyList()))
        assertEquals(Move.Tell("32 °F"), Reflexes.read("zero°C in fahrenheit", null, emptyList()))
    }

    @Test fun pluralUnitAbbreviations() {
        for ((phrase, expected) in listOf(
            "2.5 kms to miles" to "About 1.55 mi", "10 miles to kms" to "About 16.09 km",
            "1.5 kms in m" to "1500 m", "15.5 cms to inches" to "About 6.1 in",
            "1.5 feet in cms" to "45.72 cm", "250 mls to l" to "0.25 l", "0.5 l to mls" to "500 ml",
            "1.5 cups in mls" to "375 ml for a metric cup. About 354.88 ml for a US cup."
        )) assertEquals(phrase, expected, (Reflexes.read(phrase, null, emptyList()) as? Move.Tell)?.words)
        for (phrase in listOf("1 MLs in l", "2 Mls to litres", "3 ML in litres", "1 Mm to cms", "2 cms to mls", "1 mls to g")) {
            assertNull(phrase, ReflexMeasures.read(phrase))
        }
    }

    @Test fun yardConversions() {
        for ((phrase, expected) in listOf(
            "how much is a yard in feet?" to "3 ft", "1/2 yard in inches" to "18 in",
            "100 yards to metres" to "91.44 m", "1 mile in yd" to "1760 yd",
            "convert 36 inches to yards" to "1 yd", "two yds to ft" to "6 ft",
            "1 yd in m" to "About 0.914 m"
        )) assertEquals(phrase, expected, (Reflexes.read(phrase, null, emptyList()) as? Move.Tell)?.words)
        for (phrase in listOf("one yard to oz", "3 gallons in yards", "one yard to yds", "4 yards to feet and open maps")) {
            assertNull(phrase, ReflexMeasures.read(phrase))
        }
    }

    @Test fun simpleFractionOperands() {
        for ((phrase, answer) in listOf(
            "what is 2/3 plus 1/3?" to "1", "1/7 * 7" to "1", "5/6 - 1/3" to "0.5",
            "3/4 × 2/3" to "0.5", "2/3 ÷ 4/9" to "1.5", "1/3 - 1/3" to "0",
            "1/2 - -1/4" to "0.75", "−1/2 + 1/2" to "0", "1/6 + 1/6" to "About 0.33333333",
            "99999/99999 times 99999/99999" to "1", "3/4" to "0.75"
        )) assertEquals(phrase, answer, (Reflexes.read(phrase, null, emptyList()) as? Move.Tell)?.words)
        for (phrase in listOf("1/0 + 1", "1 + 1/0", "3/4 ÷ 0/5", "1/2 + 1/3 + 1/4",
            "1/2/3", "12/07/2026", "1/3 + 1/3 then call", "3/4 cup in ml")) {
            assertNull(phrase, sumAnswer(phrase))
        }
    }

    @Test fun invalidOrIncomplete() {
        for (s in listOf("1.25 Mm to metres", "convert 7 km to Mm", "2 ML to L", "how much is 6 litres in Ml", "split 10 by zero", "split 100 by -2", "split 40 by two with -10% tip", "1/0 cup in ml", "10 ml in grams", "70 miles in km then text Mia",
            "wake me up in 0 minutes", "wake me in 25 hours", "wake me in five minutes and send it", "mute for 60 minutes and open maps", "calculate")) {
            assertNull(s, Reflexes.read(s, null, emptyList()))
            assertEquals(s, listOf(s), Reflexes.split(s))
        }
    }

    @Test fun temperatureConversions() {
        for ((phrase, expected) in listOf(
            "37.5 degrees Celsius to Fahrenheit" to "99.5 °F", "98.6 degrees Fahrenheit in Celsius" to "37 °C",
            "37.5°C to °F" to "99.5 °F", "98.6 °F in °C" to "37 °C", "32.5 °F to °C" to "About 0.278 °C",
            "minus 17.5 degrees Celsius to Fahrenheit" to "0.5 °F", "what is 37.5 degrees Celsius in Kelvin?" to "310.65 K",
            "0 °C to K" to "273.15 K", "convert 98.6 °F to Kelvin" to "310.15 K", "100 °F to K" to "About 310.93 K",
            "0 K to °C" to "-273.15 °C", "0 kelvin to fahrenheit" to "-459.67 °F", "273.15 K to °C" to "0 °C",
            "300 kelvins to °F" to "80.33 °F", "310.15 K to °F" to "98.6 °F", "-273.15 °C to K" to "0 K", "-459.67 °F to K" to "0 K"
        )) assertEquals(phrase, Move.Tell(expected), Reflexes.read(phrase, null, emptyList()))
        for (phrase in listOf(
            "-1 K to °C", "minus 10 kelvin to celsius", "-273.16 °C to K", "-500 °C to °F", "-459.68 °F to °C",
            "-5 miles to km", "minus 3.5 kg to lb", "10 degrees m to cm", "10 °cm to m", "5k to miles",
            "20 dollars to euros", "-20 dollars to euros", "split -10 by 2", "50k to pounds",
            "180 °C in Fahrenheit for 10 minutes", "10 minutes to seconds", "wake me in -5 minutes",
            "37.5 degrees to Celsius", "37.5° to °F", "300 K to K"
        )) {
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
            assertEquals(phrase, listOf(phrase), Reflexes.split(phrase))
        }
    }

    @Test fun lookalikes() {
        val phrases = """
            half of my friends are in Tokyo
            time in Tokyo flies
            what time is it in Tokyo tomorrow
            what time is it in Tokyo when it's noon here
            what time is it in Tokyo and text Mia
            time in London or Paris
            time in Paris Texas tomorrow
            time in India in the summer
            time in Georgia and tell Tom
            what time is sunset in Sydney
            I need more time in New York
            give me time in the meeting
            tell me what time it is in the movie
            is it time in Sydney yet
            what's the time difference between Tokyo and London
            time in the air
            time in Tokyo minus two hours
            what time is it in my photo
            Singapore time is fine
            time in Tokyo then set an alarm

            what day is my appointment
            what day is the 24th of March and text Mia
            what day is 3 May if I fly tomorrow
            what day is March third next year
            days until Easter in Greece
            how many days until Orthodox Easter
            days until Christmas and then New Year
            how many days until 3 May excluding weekends
            how many days until school starts
            how many days until May 3 or 4
            how many days until 5/6
            days until I get paid
            what week is it for recycling
            what week is it in the school year
            what week are we in at work
            what's the date on my milk
            tell me today's date and call Tom
            I know what day it is
            what day is tomorrow in Tokyo
            what day is the first of the month

            15 % of 80 and text Mia
            15 percent of my battery
            15 percent off 80
            what is 15% of 80 plus tax
            70 miles in three hours
            70 miles in kilometres per hour
            70 miles in kilometres and text Mia
            one mile in my shoes
            convert 2 cups of flour to grams
            how much is a cup in money
            half of 3/4 cup in ml for two people
            half a litre in grams
            180 °C in Fahrenheit for a fan oven
            180 degrees in a triangle
            1 pound in dollars
            20 dollars to euros
            split 84 by 3 with 10 % tip and send it
            split 84 between Tom and Mia
            split 84 by 3 with no tip tomorrow
            split 84 by 3 if Priya comes

            wake me in 45 minutes and text Mia
            wake me in twenty minutes unless I call
            wake me in one hour tomorrow
            don't wake me in 45 minutes
            wake me in 5 minutes or 10
            wake me in 10
            wake me in an hour and play music
            wake me in a hotel
            wake me up in the morning
            wake me up in 2 days
            timer for an hour and a half and text Mia
            timer for an hour and a half later
            set an alarm for next weekend and text Mia
            set an alarm for next weekend if it's sunny
            cancel my seven am alarm and call Tom
            cancel my alarm subscription
            how long is left in the game
            remind me tomorrow at 9 and text Mia
            remind me tomorrow at nine to buy milk
            my timer for ten minutes is broken

            turn that off again when I leave
            turn that off again and text Mia
            a bit louder than yesterday
            a little louder if you can hear me
            a bit quieter in here
            a little softer next time
            mute for an hour and text Mia
            mute for an hour every morning
            mute for Tom
            torch the paper
            torch on the table
            turn the torch off again and text Mia
            switch on the torch next time
            battery of tests
            battery percentage over time
            what's my next alarm called
            when is my next alarm after Monday
            is bluetooth on in the car
            is bluetooth on and text Mia
            is bluetooth enabled for this app
        """.trimIndent().lines().filter(String::isNotEmpty)
        assertEquals(100, phrases.distinct().size)
        for (phrase in phrases) {
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
            assertNull(phrase, Reflexes.clarificationLine(phrase))
            assertEquals(phrase, listOf(phrase), Reflexes.split(phrase))
        }
    }
}

package terp.core

import org.junit.Assert.*
import org.junit.Test

class ShortRequestBoundariesTest {
    @Test fun commasStayWithTheUnitInCompactTimers() {
        assertEquals(5400, step("timer for 1h, 30m").int("seconds"))
        assertEquals(5415, step("timer for 1hr, 30min, and 15sec").int("seconds"))
        assertEquals(5400, step("timer for 1h30m").int("seconds"))
        assertEquals(5400, step("timer for 1h 30m").int("seconds"))
        for (phrase in listOf("1m, 30m", "1m, 2h", "1h, 30m and open Maps")) {
            assertNull(phrase, read("timer for $phrase"))
        }
    }

    @Test fun timeOfDayRequiresAnExplicitLabel() {
        for (period in listOf("morning", "afternoon", "evening", "night")) {
            assertNull(read("set a timer for ten minutes for $period"))
            assertNull(read("set an alarm for 7 am for $period"))
            assertEquals(period, step("set a timer for ten minutes named $period").string("for"))
            assertEquals(period, step("set an alarm for 7 am called $period").string("for"))
        }
    }

    @Test fun aDurationCanStartWithTheDecimalPoint() {
        assertEquals(1800, step("timer for .5 hours").int("seconds"))
        assertEquals(15, step("timer for .25 minutes").int("seconds"))
        assertEquals(1800, step("timer for 0.5 hours").int("seconds"))
        for (phrase in listOf(".", "..5", ".5.0", ".0005", ".001")) {
            assertNull(phrase, read("timer for $phrase hours"))
        }
        assertNull(read("timer for .5 seconds"))
        assertNull(read("timer for .5 minutes then open Maps"))
    }

    @Test fun anUnquotedContractionFollowsNormalSpeechNormalization() {
        assertEquals("https://www.google.com/search?q=rock+%27n%27+roll",
            step("search for rock ’n’ roll").string("url"))
    }

    @Test fun anExplicitSearchKeepsTypographicApostrophes() {
        val expected = "https://www.google.com/search?q=rock+%E2%80%99n%E2%80%99+roll"
        for (text in listOf("search for “rock ’n’ roll”", "search for ‘rock ’n’ roll’", "search for 'rock ’n’ roll'")) {
            assertEquals(text, expected, step(text).string("url"))
        }
    }

    @Test fun aPairedContractionIsNotAnExtraSearch() {
        assertEquals("https://www.google.com/search?q=rock+%E2%80%98n%E2%80%99+roll",
            step("search for rock ‘n’ roll").string("url"))
        assertNull(read("search for 'rock' and 'roll'"))
        assertNull(read("search for 'rock 'n’ roll'"))
        assertNull(read("search for ‘rock ’n’ roll’ then call Mia"))
    }

    @Test fun quotingTheEntireRequestDoesNotStartNavigation() {
        assertNull(read("‘walk to Rome’"))
        assertNull(read("‘Show me directions to the museum in Paris on Google Maps’"))
        assertEquals("walk", step("walk to ‘Rome’").string("how"))
    }

    @Test fun mapSuffixSpacingLeavesTheDestinationIntact() {
        assertEquals("Rome", step("Show me directions to 'Rome'  on Google Maps").string("to"))
        assertEquals("King’s  Cross", step("walk to ‘King’s  Cross’   using  Google   Maps").string("to"))
        assertEquals("walk", step("walk to ‘King’s  Cross’   using  Google   Maps").string("how"))
        assertEquals("https://www.google.com/maps/search/?api=1&query=Central++Park",
            step("find 'Central  Park'   on  Maps").string("url"))
        assertNull(read("walk to ‘Rome’  using Waze"))
        assertNull(read("walk to ‘Rome’  on Maps then call Mia"))
    }

    @Test fun decimalTimersMustGiveAnExactWholeSecond() {
        assertEquals(1980, step("timer for 0.55 hours").int("seconds"))
        assertEquals(252, step("timer for 0.07 hours").int("seconds"))
        assertEquals(18, step("timer for 0.005 hours").int("seconds"))
        assertEquals(86400, step("timer for 24.0 hours").int("seconds"))
        assertNull(read("timer for 0.001 hours"))
        assertNull(read("timer for 24.005 hours"))
        assertNull(read("timer for 1.2 hours and a half"))
    }

    @Test fun timeOfDayIsNotAnInstructionToStartATimerNow() {
        for (q in listOf("set a timer for 4 hours for this evening", "start a 5 minute timer for the morning",
                         "10 minute timer for that afternoon", "set a timer for 10 minutes for tonight")) {
            assertNull(q, read(q))
        }
        assertEquals("morning run", step("start a timer for 5 minutes for morning run").string("for"))
        assertEquals("evening", step("set an evening timer for 10 minutes").string("for"))
        assertEquals(600, step("set an evening timer for 10 minutes").int("seconds"))
        assertNull(read("set an hour timer for ten minutes"))
        assertEquals(3600, step("set an hour timer").int("seconds"))
    }

    @Test fun explicitClockNamesAreStillLabels() {
        for (word in listOf("named", "called", "labelled", "labeled")) {
            assertEquals("morning", step("set an alarm for 7 am $word morning").string("for"))
            assertEquals("evening", step("set a timer for 4 hours $word evening").string("for"))
        }
        assertNull(read("set an alarm for 7 am for this evening"))
    }

    @Test fun mapCommandsNormalizeOnlyTheWordsBeforeTheQuote() {
        assertEquals("Paris", step("navigate  to 'Paris'").string("to"))
        assertEquals("King’s  Cross", step("walk    to   ‘King’s  Cross’").string("to"))
        assertEquals("walk", step("walk    to   ‘King’s  Cross’").string("how"))
        assertNull(read("navigate  to 'Paris' then call Mia"))
    }

    private fun read(text: String) = Reflexes.read(text, null, emptyList())
    private fun step(text: String) = (read(text) as Move.Do).steps.single()

    @Test fun translatedLaunchRetainsTheExactPackageForTheVaultCheck() {
        val apps = listOf(AppInfo("Notes", "org.sample.notes"), AppInfo("Safe", "com.x8bit.bitwarden"))
        for (verb in listOf("Öffne", "Abre", "Ouvre")) {
            val ordinary = Reflexes.read("$verb Notes", null, apps) as Move.Do
            val guarded = Reflexes.read("$verb Safe", null, apps) as Move.Do
            assertNull(Words.vault(ordinary.steps.single().string("app")!!, apps))
            assertNotNull(Words.vault(guarded.steps.single().string("app")!!, apps))
        }
    }

    @Test fun anAlarmLabelCannotContradictTheHour() {
        for (q in listOf("Set an alarm for 7 am for the afternoon", "alarm at 7 am for this evening",
                         "wake me at 7 pm for the morning", "alarm 2 pm for the night")) {
            assertNull(q, read(q))
        }
        assertEquals("work", step("alarm at 7 am for work").string("for"))
        assertEquals("12:00", step("alarm at 12 noon").string("time"))
        assertEquals("00:00", step("alarm at 12 midnight").string("time"))
    }

    @Test fun quotedMapDestinationsKeepTheirExactText() {
        assertEquals("Paris", step("navigate to 'Paris'").string("to"))
        assertEquals("King’s  Cross", step("navigate to ‘King’s  Cross’").string("to"))
        assertEquals("O'Brien Park", step("navigate to O'Brien Park").string("to"))
        assertEquals("https://www.google.com/maps/search/?api=1&query=Central+Station",
            step("find 'Central Station' in Maps").string("url"))
    }

    @Test fun quotedMapDestinationsCannotLeakIntoTheRestOfTheOrder() {
        for (q in listOf("navigate to 'Paris' tell me the route", "navigate to ‘Paris'",
                         "navigate to 'Paris’", "navigate to 'Paris' 'London'", "navigate to ‘Paris",
                         "navigate to 'Paris' then call Mia", "navigate to 'Home' using Waze")) {
            assertNull(q, read(q))
        }
    }

    @Test fun explicitMapSearchStaysASearch() {
        assertEquals("go", step("show me directions to the museum in Paris using Maps").act)
        assertEquals("go", step("show me the museum in Paris using Maps").act)
    }
}

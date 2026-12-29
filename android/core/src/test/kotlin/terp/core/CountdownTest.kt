package terp.core

import org.junit.Assert.*
import org.junit.Test

class CountdownTest {
    private fun rows(vararg texts: String) = texts.mapIndexed { i, text -> Row(i + 1, Kind.TEXT, text) }
    private fun runs(a: Array<String>, b: Array<String>, between: Long = 1000, length: Int = 600, since: Long = 3000) =
        Countdown.runs(Countdown.times(rows(*a)), Countdown.times(rows(*b)), between, length, since)

    @Test fun `a timer that goes down is running`() {
        assertTrue(runs(arrayOf("10m Timer", "9:57"), arrayOf("10m Timer", "9:56")))
        assertTrue(runs(arrayOf("+1:00, Add 1 minute", "9:57, 9 minutes 57 seconds remaining"), arrayOf("+1:00, Add 1 minute", "9:56, 9 minutes 56 seconds remaining")))
        assertTrue(runs(arrayOf("9 minutes 57 seconds"), arrayOf("9 minutes 56 seconds")))
        assertTrue(runs(arrayOf("٩:٥٧"), arrayOf("٩:٥٦")))
        assertTrue(runs(arrayOf("9 分 57 秒"), arrayOf("9 分 56 秒")))
        assertTrue(runs(arrayOf("0:29"), arrayOf("0:28"), length = 30))
        assertTrue(runs(arrayOf("1:59:58"), arrayOf("1:59:57"), length = 7200))
    }

    @Test fun `a colon between boxes works like the same colon on one dial`() {
        for (colon in listOf(":", "：", "∶")) {
            fun display(seconds: String) = arrayOf("00", colon, "09", colon, seconds)
            assertTrue(597 in Countdown.times(rows(*display("57"))))
            assertTrue(runs(display("57"), display("56")))
            assertFalse(runs(display("57"), display("57")))
        }
        assertFalse(runs(arrayOf("09", "Pause", "57"), arrayOf("09", "Pause", "56")))
    }

    @Test fun `hours, minutes and seconds may stand in boxes of their own`() {
        assertTrue(runs(arrayOf("Timer", "00", ":", "09", ":", "57", "Pause"), arrayOf("Timer", "00", ":", "09", ":", "56", "Pause")))
        assertTrue(runs(arrayOf("00", "09", "57"), arrayOf("00", "09", "55"), between = 1600))
    }

    @Test fun `a clock marker may touch a digit but is not the start of a name`() {
        for (suffix in listOf("am", "PM", "a.m.", "p. m.", " PM")) {
            assertTrue(Countdown.times(rows("9:57$suffix")).isEmpty())
            assertFalse(runs(arrayOf("9:57$suffix"), arrayOf("9:56$suffix")))
        }
        assertTrue(runs(arrayOf("Amaranth 9:57"), arrayOf("Amaranth 9:56")))
        assertTrue(runs(arrayOf("PMO meeting 9:57"), arrayOf("PMO meeting 9:56")))
    }

    @Test fun threeDigitMinuteDials() {
        assertTrue(runs(arrayOf("105:00"), arrayOf("104:59"), length = 6300))
        assertTrue(runs(arrayOf("100:00"), arrayOf("99:59"), length = 6000))
        assertFalse(runs(arrayOf("105:00"), arrayOf("105:00"), length = 6300))
        for (text in listOf("105:00", "105：00", "１０５∶００", "105:00, 105 minutes remaining")) {
            assertEquals(text, setOf(6300), Countdown.times(rows(text)))
        }
        for (text in listOf("105", "105.00", "105:60", "1105:00", "105:00 pm", "1:105:00")) {
            assertEquals(text, emptySet<Int>(), Countdown.times(rows(text)))
        }
    }

    @Test fun `what stands still is not running`() {
        assertFalse(runs(arrayOf("10:00", "Start"), arrayOf("10:00", "Start")))
        assertFalse(runs(arrayOf("9:57", "Resume"), arrayOf("9:57", "Resume")))
        assertFalse("a time of day never goes down", runs(arrayOf("9:57"), arrayOf("9:58")))
        assertFalse(runs(arrayOf("9:57 PM"), arrayOf("9:56 PM")))
    }

    @Test fun clockPeriodsAreNotTimerLabels() {
        for (text in listOf("8:45am", "8:45PM", "8:45a.m.", "8:45p.m.", "8:45 AM", "8:45 p. m.", "PM 8:45")) {
            assertEquals(text, emptySet<Int>(), Countdown.times(rows(text)))
        }
        assertFalse(runs(arrayOf("8:45am"), arrayOf("8:44am"), length = 530, since = 6000))
        assertTrue(runs(arrayOf("Amaranth 4:59"), arrayOf("Amaranth 4:58"), length = 300))
        assertTrue(runs(arrayOf("9:57, chamomile and amaretto"), arrayOf("9:56, chamomile and amaretto")))
        assertTrue(runs(arrayOf("PMO standup 9:57"), arrayOf("PMO standup 9:56")))
    }

    @Test fun hundredthsInTimerDials() {
        assertTrue(runs(arrayOf("0:44.75"), arrayOf("0:43.75"), length = 45, since = 2000))
        assertTrue(runs(arrayOf("4:58.35"), arrayOf("4:57.35"), length = 300))
        assertFalse(runs(arrayOf("4:58.35"), arrayOf("4:58.34"), length = 17920, since = 6000))
        assertTrue(runs(arrayOf("0:15.10"), arrayOf("0:13.95"), between = 1150, length = 16, since = 1500))
        assertEquals(setOf(298), Countdown.times(rows("Timer ４：５８.３５")))
        assertEquals(emptySet<Int>(), Countdown.times(rows("0:60.05")))
        assertEquals(setOf(17915), Countdown.times(rows("4:58:35")))
        assertEquals(setOf(17915), Countdown.times(rows("4.58.35")))
    }

    @Test fun `times that stand beside each other are none that goes down`() {
        val keys = arrayOf("0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "00:10")
        assertFalse(runs(keys, keys, length = 10, since = 1000))
        val wheel = arrayOf("Minutes", "4 minutes", "5 minutes", "6 minutes", "Seconds", "29 seconds", "30 seconds", "31 seconds")
        assertFalse(runs(wheel, wheel, length = 31, since = 1000))
        assertFalse(runs(arrayOf("10:00", "9:58"), arrayOf("10:00", "9:58"), between = 2000))
        assertTrue("one of two runs", runs(arrayOf("10:00", "9:58"), arrayOf("10:00", "9:57")))
    }

    @Test fun omittedCountdownUnits() {
        for ((text, expected) in listOf("2 minutes remaining" to 120, "1 min. remaining" to 60,
            "1 hour, 20 minutes" to 4800, "1 hour and 5 seconds" to 3605, "٢ minutes remaining" to 120)) {
            assertEquals(text, setOf(expected), Countdown.times(rows(text)))
        }
        assertTrue(runs(arrayOf("3 minutes left"), arrayOf("2 minutes 59 seconds left"), length = 180))
        assertTrue(runs(arrayOf("1 min. remaining"), arrayOf("59 sec. remaining"), length = 60))
        assertTrue(runs(arrayOf("2 hours remaining"), arrayOf("1 hour 59 minutes 59 seconds remaining"), length = 7200))
        assertTrue(runs(arrayOf("2m"), arrayOf("1m 59s"), length = 120))
        assertFalse(Countdown.near(Countdown.times(rows("5 minutes")), 5))
        assertTrue(Countdown.near(Countdown.times(rows("5 minutes")), 300))
    }

    @Test fun `a timer name beside a long countdown keeps its units`() {
        for ((text, expected) in listOf(
            "Amaranth, 2 minutes remaining" to 120,
            "Amaranth 2 minutes remaining" to 120,
            "Amaranth, 1 min. remaining" to 60,
            "PMO, 2 minutes remaining" to 120,
            "Amaranth, 2 hours 30 minutes" to 9000,
            "Amaranth, 1 hour, 20 minutes" to 4800,
            "2 minutes remaining, Amaranth" to 120,
            "Pasta, 2 minutes remaining" to 120
        )) assertEquals(text, setOf(expected), Countdown.times(rows(text)))
        assertEquals(setOf(597), Countdown.times(rows("Amaranth, 9 minutes 57 seconds remaining")))
        assertEquals(setOf(150), Countdown.times(rows("2 minutes 30")))
        assertEquals(setOf(2), Countdown.times(rows("2 m tall")))
        assertEquals(setOf(5), Countdown.times(rows("5 min read")))
    }

    @Test fun `another timer, or one that is too fast, is no proof`() {
        assertFalse("it started long before", runs(arrayOf("4:12"), arrayOf("4:11")))
        assertFalse("it is longer", runs(arrayOf("12:12"), arrayOf("12:11")))
        assertFalse(runs(arrayOf("9:57"), arrayOf("9:50")))
        assertFalse("too soon to tell", runs(arrayOf("9:57"), arrayOf("9:56"), between = 300))
    }

    @Test fun `a timer that ran before is not the new one`() {
        val first = Countdown.times(rows("10m Timer", "5:03", "Pause")); val second = Countdown.times(rows("10m Timer", "5:02", "Pause"))
        assertTrue(Countdown.near(first, 300))
        val old = Countdown.others(first, second, at = 1000, betweenMs = 1000)
        assertEquals(1, old.size)
        assertTrue("too close to tell", old.single().like(300, now = 3000))
        assertTrue(old.single().like(300, now = 6900))
        assertFalse("apart after a while", old.single().like(300, now = 7200))
        // Asked for at 7.2 s. The old one shows 4:56 then, the new one 5:00.
        fun after(a: Array<String>, b: Array<String>) = Countdown.runs(Countdown.times(rows(*a)), Countdown.times(rows(*b)), 1000, 300, 2800, 9000, old)
        assertFalse("only the old one is there", after(arrayOf("4:55"), arrayOf("4:54")))
        assertTrue("both are there", after(arrayOf("4:55", "4:58"), arrayOf("4:54", "4:57")))
    }

    @Test fun `a length to choose from and a timer that stands still are no timers that ran before`() {
        val page = Countdown.times(rows("Boil eggs", "10:00", "Tea", "5:00"))
        assertTrue(Countdown.near(page, 600))
        assertTrue(Countdown.others(page, page, 0, 1000).isEmpty())
        assertFalse("far from it", Countdown.near(Countdown.times(rows("4:12", "12:12")), 600))
        assertTrue(Countdown.others(Countdown.times(rows("9:57")), Countdown.times(rows("9:56")), 0, 300).isEmpty())
    }

    @Test fun countsBesideADial() {
        fun tick(a: String, b: String) = Countdown.same(Row(1, Kind.TEXT, a), Row(1, Kind.TEXT, b), 1000)
        assertFalse(tick("0:03, 3 euros", "0:02, 2 dollars"))
        assertFalse(tick("0:04, 4 people", "0:03, 3 people"))
        assertFalse(tick("1:02, 1 item 2 euros", "1:01, 1 item 1 euro"))
        assertFalse(tick("0:02, 2 secondments", "0:01, 1 secondment"))
        assertTrue(tick("0:03, 3 seconds", "0:02, 2 seconds"))
        assertTrue(tick("2:00, 2 Minuten 0 Sekunden", "1:59, 1 Minute 59 Sekunden"))
        assertTrue(tick("2:00, 2 minutes 0 secondes", "1:59, 1 minute 59 secondes"))
        assertTrue(tick("0:02, 2 segundos", "0:01, 1 segundo"))
        assertTrue(tick("0:02, 2 秒", "0:01, 1 秒"))
        assertTrue(tick("0:03, 3 items", "0:02, 3 items"))
    }

    @Test fun `a password, a long number and a wrong time are no times`() {
        assertEquals(emptySet<Int>(), Countdown.times(listOf(Row(1, Kind.FIELD, "Code", value = "9:57", secret = true))))
        assertEquals(emptySet<Int>(), Countdown.times(rows("2026", "9:75", "1 2 3 4", "")))
    }
}

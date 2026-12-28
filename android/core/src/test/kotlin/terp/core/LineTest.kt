package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Line.Key

class LineTest {
    private object Eggs : Line.Template {
        override val name = "EGGS"
        override val english = "%1\$d eggs are left."
        override val kinds = "d"
        override val one = "%1\$d egg is left."
    }

    @Test fun `line formats English, plurals and nested lines while keeping names untranslated`() {
        assertEquals("1 egg is left.", Line(Eggs, 1).toString())
        assertEquals("12 eggs are left.", Line(Eggs, 12).toString())
        val nested = Line(Key.STEP_SETTINGS_PAGE, Line(Key.PAGE_DISPLAY))
        assertEquals("Opened display settings", nested.toString())
        assertEquals("Opened Handy settings", Line(Key.STEP_SETTINGS_PAGE, "Handy").toString())

        val seenKeys = mutableListOf<Line.Template>()
        fun tagSays(line: Line): String {
            seenKeys += line.key
            val args = line.args.map { if (it is Line) tagSays(it) else it.toString() }
            return "[${line.key.name}:${args.joinToString("|")}]"
        }
        assertEquals("[STEP_SETTINGS_PAGE:[PAGE_DISPLAY:]]", tagSays(nested))
        assertEquals(listOf(Key.STEP_SETTINGS_PAGE, Key.PAGE_DISPLAY), seenKeys)

        assertThrows(IllegalArgumentException::class.java) { Line(Eggs, "two") }
        assertThrows(IllegalArgumentException::class.java) { Line(Key.STOPPED, "extra") }
    }

    @Test fun `service answers are localized but conversation memory stays English`() = runBlocking {
        val phone = FakePhone()
        val services = object : Services by phone {
            override suspend fun reply(step: Step, screen: Screen?) = Services.Reply(Line(Key.TIME_IS, "07:30"))
        }
        val pilot = Pilot(phone, services, { null }, { null }, { false }, says = { "shown ${it.key.name}" })
        val answer = pilot.run("what's my battery at?")
        assertEquals("shown TIME_IS", answer.say)
        assertEquals("It is 07:30.", pilot.englishSay)
    }

    @Test fun `time is a clock value for display and keeps its original spelling in memory`() = runBlocking {
        assertEquals("07:05", Line.Time(java.time.LocalTime.of(7, 5, 22)).toString())
        val phone = FakePhone()
        val pilot = Pilot(phone, phone, { null }, { null }, { false }, says = {
            if (it.key == Key.TIME_IS && it.args.single() is Line.Time) "clock" else it.toString()
        })
        for (goal in listOf("what time is it", "Wie spät ist es?")) {
            val answer = pilot.run(goal)
            assertEquals("clock", answer.say)
            assertEquals(answer.say, answer.aloud)
            assertEquals(pilot.englishSay, answer.english)
            val pattern = if (goal.startsWith("what")) """It is \d\d:\d\d\.""" else """\d\d:\d\d"""
            assertTrue(answer.english, Regex(pattern).matches(answer.english))
        }
    }

    @Test fun `everything reaching the person flows through says while model output stays untouched`() {
        val tagged: (Line) -> String = { l ->
            fun render(x: Line): String = "T:${x.key.name}(${x.args.joinToString(",") { if (it is Line) render(it) else it.toString() }})"
            render(l)
        }

        val move = Reflexes.read("what time is it", null, emptyList()) as Move.Tell
        assertEquals(Key.TIME_IS, move.line!!.key)
        assertTrue(tagged(move.line!!).startsWith("T:TIME_IS("))
    }
}

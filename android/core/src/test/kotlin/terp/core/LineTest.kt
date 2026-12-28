package terp.core

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.Event.Hold.Action
import terp.core.Line.Key

class LineTest {
    private class StubBrain(vararg val replies: String) : Brain {
        override val name = "Stub"
        override val room = 9000
        override val near = false
        val prompts = mutableListOf<String>()
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            prompts += text
            return replies.getOrElse(prompts.lastIndex) { "" }.also(onText)
        }
    }

    @Test fun `line formats English, plurals and nested lines while keeping names untranslated`() {
        assertEquals("Replace all 1 character of “Message” with “Hi” in WhatsApp?", Line(Key.GATE_REPLACE_CHARS, 1, "Message", "Hi", "WhatsApp").toString())
        assertEquals("Replace all 12 characters of “Message” with “Hi” in WhatsApp?", Line(Key.GATE_REPLACE_CHARS, 12, "Message", "Hi", "WhatsApp").toString())
        val nested = Line(Key.GATE_PRESS, Line(Key.CONTROL_UNNAMED), Line(Key.PLACE_THIS_APP))
        assertEquals("Press a control without a name in this app?", nested.toString())

        val seenKeys = mutableListOf<Line.Template>()
        fun tagSays(line: Line): String {
            seenKeys += line.key
            val args = line.args.map { if (it is Line) tagSays(it) else it.toString() }
            return "[${line.key.name}:${args.joinToString("|")}]"
        }
        val press = Line(Key.GATE_PRESS, Line(Key.QUOTED, "Send"), "WhatsApp")
        assertEquals("[GATE_PRESS:[QUOTED:Send]|WhatsApp]", tagSays(press))
        assertEquals(listOf(Key.GATE_PRESS, Key.QUOTED), seenKeys)

        assertThrows(IllegalArgumentException::class.java) { Line(Key.GATE_REPLACE_CHARS, "two", "Message", "Hi", "WhatsApp") }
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

    @Test fun `approval card action enum is explicit on Event Hold and View across languages`() {
        fun holdFor(rows: List<Row>, step: Step, app: String = "Shop", pack: String = "example.shop", dialog: List<String>? = null): Event.Hold {
            val phone = FakePhone(rows, app, pack).apply { this.dialog = dialog }
            val brain = StubBrain(step.toString())
            var captured: Event.Hold? = null
            runBlocking {
                withTimeout(4000) {
                    Pilot(phone, phone, { brain }, { null }, { captured = it; false }).run("do it")
                }
            }
            return requireNotNull(captured) { "Expected hold for $step" }
        }

        // A press has the name of its button, and only four of those are sure.
        val toPriya = Row(2, Kind.TEXT, "Priya", code = "toolbar_title")
        val body = Row(3, Kind.FIELD, "Message", "Hello")
        for ((label, action) in listOf("Send" to Action.SEND, "Delete" to Action.DELETE, "Place order" to Action.ORDER, "Allow" to Action.ALLOW, "Senden" to Action.PRESS, "Pay $9.99" to Action.PRESS))
            assertEquals(label, action, holdFor(listOf(Row(1, Kind.BUTTON, label), toPriya, body), Step("do" to "click", "id" to 1)).action)

        // Non-button prompts
        assertEquals(Action.DRAFT, holdFor(emptyList(), Step("do" to "message", "to" to "Priya", "text" to "Hi")).action)
        assertEquals(Action.OPEN, holdFor(emptyList(), Step("do" to "dial", "number" to "0412345678")).action)
        assertEquals(Action.OPEN, holdFor(emptyList(), Step("do" to "go", "url" to "https://example.org/?q=Priya")).action)
        assertEquals(Action.SHARE, holdFor(emptyList(), Step("do" to "navigate", "to" to "Central Station")).action)
        assertEquals(Action.SHOW_APP, holdFor(emptyList(), Step("do" to "private", "name" to "Bank", "off" to true)).action)
        assertEquals(Action.FORGET, holdFor(emptyList(), Step("do" to "forget", "note" to "gate code")).action)
        assertEquals(Action.REMEMBER, holdFor(emptyList(), Step("do" to "remember", "note" to "Tom likes tea")).action)
        assertEquals(Action.KEEP, holdFor(emptyList(), Step("do" to "routine", "name" to "morning", "goals" to listOf("open clock"))).action)
        assertEquals(Action.TURN_ON, holdFor(listOf(Row(1, Kind.CHECKBOX, "Share location", selected = false)), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.TURN_OFF, holdFor(listOf(Row(1, Kind.CHECKBOX, "Share location", selected = true)), Step("do" to "click", "id" to 1)).action)
    }
}

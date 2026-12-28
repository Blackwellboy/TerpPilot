package terp.core

import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

/** Where two sets of rules meet: names in a second language, repeating alarms and refusals beside the boundaries for short requests. */
class BothSidesTest {
    private val click = Step("do" to "click", "id" to 1)
    private fun only(move: Move?) = (move as Move.Do).steps.single()

    @Test fun `a name in the phone's other language is bound like any other`() {
        val here = AppInfo("Rechner", "org.alpha.calc", other = "Calculator")
        val there = AppInfo("Rechner", "org.beta.calc", other = "Calculator")
        val single = only(Reflexes.read("open Calculator", null, listOf(here))).string("app")!!
        assertEquals(here, Words.app(single, listOf(here)))
        val picked = only(Reflexes.read("open Alpha Calculator", null, listOf(here, there))).string("app")!!
        assertEquals(here.pack, picked)
        assertNull(Words.app(picked, listOf(there)))
        val choice = Reflexes.appChoice("open Calculator", listOf(here, there))!!
        assertEquals(here.pack, choice.answer("the Alpha one", listOf(there, here))?.steps?.single()?.string("app"))
        assertNull(choice.answer("Alpha", listOf(there)))
    }

    @Test fun `an app can be named after its site, but a lost package is never looked up as a name`() {
        val booking = AppInfo("Booking.com", "com.booking")
        assertEquals(booking, Words.app("booking.com", listOf(booking)))
        assertEquals("open", only(Reflexes.read("switch to Booking.com", null, listOf(booking))).act)
        for (name in listOf("com.booking", "com booking", "Com.Booking")) assertNull(name, Words.app("com.booking", listOf(AppInfo(name, "org.example.other"))))
    }

    @Test fun `a repeating alarm keeps its days and no time of day becomes its name`() {
        assertEquals(listOf("mon", "tue", "wed", "thu", "fri"), only(Reflexes.read("set an alarm for 7 am on weekdays", null, emptyList())).strings("days"))
        for (words in listOf("set an alarm for 7 am every day for the morning", "set an alarm for 7 am for this evening every day", "set an alarm for 7 am every day for nightly"))
            assertNull(words, Reflexes.read(words, null, emptyList()))
    }

    @Test fun `a choice is told by its name, and a recorder does not claim to record`() = runBlocking {
        suspend fun ask(first: String, then: String, apps: List<AppInfo>): String {
            val phone = FakePhone().apply { installed = apps }
            val pilot = Pilot(phone, phone, { null }, { null }, { false })
            assertEquals(Status.ASK, pilot.run(first).status)
            return pilot.run(then).also { assertEquals(Status.DONE, it.status) }.say
        }
        val calculators = listOf(AppInfo("Calculator", "com.google.android.calculator"), AppInfo("Calculator", "com.sec.android.app.popupcalculator"))
        assertEquals("Opened Calculator", ask("open Calculator", "Google", calculators))
        val recorders = listOf(AppInfo("Recorder", "com.google.recorder"), AppInfo("Recorder", "com.samsung.recorder"))
        assertTrue("did not start recording" in ask("record a voice memo", "the Samsung one", recorders))
    }

    @Test fun `a second text on a button is told, and a refusal counts for it too`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Details", hint = "Delete note", value = "Send note")))
        assertTrue(Gate.risk(click, phone)!!.endsWith("The control also says “Delete note” and “Send note”."))
        val keep = FakePhone(listOf(Row(1, Kind.BUTTON, "Don't delete", hint = "Delete note")))
        assertNotNull(Gate.ruledOut(click, keep, "don't delete it"))
        assertNull(Gate.ruledOut(click, FakePhone(listOf(Row(1, Kind.BUTTON, "Don't delete", hint = "Don't delete the note"))), "don't delete it"))
        val pressed = FakePhone(listOf(Row(1, Kind.BUTTON, "Don't send", code = "app:id/btnsend")))
        assertNotNull(Gate.ruledOut(click, pressed, "don't send it"))
    }

    @Test fun `the question about a field says what a yes would do`() {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Music volume"), Row(2, Kind.FIELD, "Voice volume")))
        val prompt = Gate.riskPrompt(Step("do" to "set", "id" to 2, "value" to "40"), phone, spoken = "Set Music volume to 40")!!
        assertEquals(Event.Hold.Action.SET, prompt.action)
        val text = prompt.render(Line::toString)
        assertTrue(text, text.startsWith("Set “Voice volume” to “40” in") && text.endsWith("Which field should I change? Please give its full name and value."))
    }

    @Test fun `not to change something has one answer for a switch, a field and the volume`() {
        val phone = FakePhone(listOf(Row(1, Kind.CHECKBOX, "Dark theme", selected = false), Row(2, Kind.SLIDER, "Voice volume", "20")))
        val line = Line(Line.Key.RULED_OUT_CHANGE)
        assertEquals(line, Gate.ruledOutLine(click, phone, "don't change the dark theme"))
        assertEquals(line, Gate.ruledOutLine(Step("do" to "set", "id" to 2, "value" to "40"), phone, "don't change Voice volume"))
        assertEquals(line, Gate.ruledOutLine(Step("do" to "phone", "act" to "volume", "to" to 40), phone, "don’t change the volume"))
    }

    private val levels = listOf(Row(1, Kind.FIELD, "Music volume", "7"), Row(2, Kind.FIELD, "Voice volume", "8"))
    private fun set(id: Int, value: Any) = """{"do":"set","id":$id,"value":"$value"}"""
    private fun done(id: Int, value: Any) = """{"do":"done","expect":[{"id":$id,"value":"$value"}],"say":"Changed."}"""

    private class Replies(vararg val replies: suspend () -> String) : Brain {
        override val name = "Replies"
        override val room = 9000
        var turn = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            val reply = replies.getOrNull(turn++)?.invoke() ?: """{"do":"fail","say":"No."}"""
            onText(reply)
            return reply
        }
        override fun fresh() {}
    }

    /** Runs [goal]. The user says [words] before the first step, and then the brain writes [plan]. */
    private suspend fun corrected(phone: FakePhone, goal: String, words: String, plan: String, holds: MutableList<Event.Hold> = mutableListOf()): Outcome {
        lateinit var pilot: Pilot
        val brain = Replies({ assertTrue(words, pilot.hear(words)); awaitCancellation() }, { plan })
        pilot = Pilot(phone, phone, { brain }, { null }, { holds += it; true })
        return withTimeout(5000) { pilot.run(goal) }
    }

    @Test fun `a number or a field that is corrected on the way counts, and nothing else does`() = runBlocking {
        val goal = "Please set Music volume to 40"
        for ((words, id, value, fine) in listOf(
            listOf("no, 30", 1, 30, true), listOf("no, make that thirty", 1, 30, true), listOf("sorry, the Voice volume.", 2, 40, true),
            listOf("and set the Voice volume to 25", 2, 25, true), listOf("no, 30", 2, 30, false), listOf("no, 30", 1, 35, false),
            listOf("quickly please", 1, 40, true), listOf("quickly please", 2, 40, false), listOf("no, a volume of 30", 2, 30, false))) {
            val phone = FakePhone(levels)
            val result = corrected(phone, goal, words as String, set(id as Int, value as Int) + done(id, value))
            assertEquals("$words $id $value", if (fine as Boolean) Status.DONE else Status.ASK, result.status)
            assertEquals("$words $id $value", if (fine) 1 else 0, phone.did.size)
        }
    }

    @Test fun `the answer to a question about a number is known in the session's own words`() = runBlocking {
        suspend fun ask(goal: String, question: String, id: Int): Status {
            val phone = FakePhone(levels)
            val brain = Replies({ set(id, 40) + done(id, 40) })
            return Pilot(phone, phone, { brain }, { null }, { true }).run(goal, listOf("user: Set volume to 40", "assistant: $question")).status
        }
        assertEquals(Status.DONE, ask("Voice volume", "Which volume?", 2))
        assertEquals(Status.ASK, ask("Voice volume", "Which volume?", 1))
        // The name and the value are what our own question asks for.
        val own = Line.Key.NEED_FIELD.english
        assertEquals(Status.DONE, ask("Voice volume 40", own, 2))
        assertEquals(Status.ASK, ask("Voice volume 40", own, 1))
        assertEquals(Status.ASK, ask("Voice volume 30", own, 2))
    }

    @Test fun `not to change something counts when it is said on the way as well`() = runBlocking {
        val phone = FakePhone(levels)
        assertEquals(Status.FAIL, corrected(phone, "Adjust the levels", "don't change Voice volume", set(2, 40) + done(2, 40)).status)
        assertTrue(phone.did.isEmpty())
        val line = Gate.ruledOutLine(Step("do" to "set", "id" to 1, "value" to "40"), phone, "Set Voice volume to 40, don't change Music volume . quickly please")
        assertEquals(Line(Line.Key.RULED_OUT_CHANGE), line)
    }

    @Test fun `a draft can be begun, and nothing about sending gets easier`() {
        fun press(goal: String, name: String, written: String = "", more: List<Row> = emptyList(), hint: String = ""): String {
            val page = FakePhone(listOf(Row(1, Kind.BUTTON, name, hint = hint), Row(2, Kind.AREA, "Message", written)) + more)
            return if (Gate.ruledOut(click, page, goal) != null) "refused" else if (Gate.risk(click, page) != null) "asks" else "goes"
        }
        val drafts = listOf("Draft a message to Mia", "Please write a draft to Mia", "Write to Mia but don't send it", "Draft a message to Mia, don't send it")
        for (goal in drafts) {
            for (name in listOf("New message", "Message", "Text")) {
                assertEquals("$goal $name", "goes", press(goal, name))
                // With words in the box the same button could be the one that sends them.
                assertEquals("$goal $name", "refused", press(goal, name, "Hello Mia"))
                assertEquals("$goal $name", "refused", press(goal, name, hint = "Send now"))
            }
            for (name in listOf("Send", "Post", "Share", "Reply", "Send message", "Message all")) assertEquals("$goal $name", "refused", press(goal, name))
        }
        for (goal in listOf("Draft a reply to Mia", "Please draft a reply")) {
            assertEquals("asks", press(goal, "Reply"))
            assertEquals("asks", press(goal, "Reply all"))
            assertEquals("refused", press(goal, "Reply", "Hello Mia"))
            assertEquals("refused", press("$goal but don't reply yet", "Reply"))
            assertEquals("refused", press("$goal but don't send it", "Reply"))
        }
        assertEquals("refused", press("Open Mia's contact but don't send a message", "Message"))
        assertEquals("refused", press("Draft a message to Mia but don't text her", "Text"))
    }

    @Test fun `a draft is only sent when the user says so, also on the way, and then it still asks`() = runBlocking {
        val send = """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Sent"}],"say":"Sent."}"""
        for ((words, asked) in listOf("send it" to 1, "okay, send it now" to 1, "a bit shorter" to 0, "don't send it" to 0)) {
            val phone = FakePhone(listOf(Row(1, Kind.AREA, "Message", "Hello"), Row(2, Kind.BUTTON, "Send"), Row(3, Kind.TEXT, "To: Mia")))
            phone.onPress = { rows += Row(5, Kind.TEXT, "Sent") }
            val holds = mutableListOf<Event.Hold>()
            corrected(phone, "Draft a greeting to Mia", words, send, holds)
            assertEquals(words, asked, holds.size)
            assertEquals(words, asked, phone.did.count { it == "press Send" })
        }
        val tab = FakePhone(listOf(Row(1, Kind.TAB, "Messages")))
        assertNull(Gate.ruledOut(click, tab, "Draft a greeting to Mia"))
    }

    @Test fun `a page that never stands still can be used, but only what was checked is touched`() = runBlocking {
        fun page(n: Int, name: String) = listOf(Row(1, Kind.BUTTON, name), Row(2, Kind.TEXT, "00:12.$n"))
        suspend fun press(goal: String, name: String, seconds: Boolean = false, later: FakePhone.() -> Unit = {}): FakePhone {
            var n = 10
            val phone = FakePhone(page(n, name) + if (seconds) listOf(Row(4, Kind.AREA, "Message", "Hello"), Row(5, Kind.TEXT, "To: Mia")) else emptyList())
            phone.onRead = { n++; rows = rows.map { if (it.id == 2) it.copy(label = if (seconds) "0:$n" else "00:12.$n") else it } }
            Pilot(phone, phone, { null }, { null }, { true }, { if (it is Event.Touch && !it.amber) phone.later() }).run(goal)
            return phone
        }
        assertEquals(listOf("press Lap"), press("press Lap", "Lap").did)
        assertEquals(emptyList<String>(), press("press Lap", "Lap") { replace(rows[0].copy(label = "Reset")) }.did)
        assertEquals(emptyList<String>(), press("press Lap", "Lap") { replace(rows[0].copy(code = "app:id/btn_delete")) }.did)
        assertEquals(emptyList<String>(), press("press Lap", "Lap") { dialog = listOf("Delete all laps?") }.did)
        // After a yes only a clock may have gone on.
        assertEquals(listOf("press Send"), press("press Send", "Send", seconds = true).did)
        assertEquals(emptyList<String>(), press("press Send", "Send", seconds = true) { replace(rows.last().copy(label = "To: Tom")) }.did)
    }

    @Test fun `a private name closes the app with or without its marks`() {
        val closed = Closed(MemoryStore())
        closed.add(Closed.Shut("елка"))
        assertNotNull(closed.cover("Ёлка", "org.example.tree", ""))
        assertNotNull(closed.cover("Browser", "org.example.browser", "Моя Ёлка", browser = true))
        assertNull(closed.cover("Полка", "org.example.shelf", ""))
    }
}

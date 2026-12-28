package terp.core

import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.Assert.*
import org.junit.Test
import terp.core.Event.Hold.Action
import terp.core.Line.Key
import terp.core.View.Mode
import terp.core.brains.AddressBrain

/** Core localization contract: Line formatting, says routing, untranslated comparison/identity, action enum, and model-prompt invariance. */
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

    private class PretendAudio : Ears, Voice {
        val listening = Channel<CompletableDeferred<String>>(Channel.UNLIMITED)
        val spoken = Channel<String>(Channel.UNLIMITED)
        var hearError: Exception? = null
        var speakError: Exception? = null
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
            hearError?.let { throw it }
            return CompletableDeferred<String>().also { listening.send(it) }.await()
        }
        override fun finish() {}
        override suspend fun speak(text: String) {
            speakError?.let { throw it }
            spoken.send(text)
        }
        override suspend fun ask(text: String) = speak(text)
        override fun hush() {}
    }

    private fun runSession(
        phone: FakePhone,
        brain: Brain? = null,
        speaks: Boolean = false,
        says: (Line) -> String = Line::toString,
        sound: PretendAudio = PretendAudio(),
        test: suspend Session.(PretendAudio) -> Unit,
    ) = runBlocking {
        val store = MemoryStore()
        val settings = Settings(store).apply { all = all.copy(speaks = speaks, language = "en") }
        withTimeout(6000) {
            val session = Session(this, sound, sound, History(store) { 500_000L }, settings, { 500_000L }, says) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit, says = says)
            }
            try { session.test(sound) } finally { session.stop() }
        }
    }

    @Test fun `line formats English, plurals and nested lines while keeping names untranslated`() {
        assertEquals("I already keep 1 note. Ask me to forget one first.", Line(Key.NOTES_LIMIT, 1).toString())
        assertEquals("I already keep 200 notes. Ask me to forget one first.", Line(Key.NOTES_LIMIT, 200).toString())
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

        assertThrows(IllegalArgumentException::class.java) { Line(Key.NOTES_LIMIT, "two") }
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

        // Reflex, Notes, Closed, Asks, AddressBrain, Asked.byHand
        val move = Reflexes.read("what time is it", null, emptyList()) as Move.Tell
        assertEquals(Key.TIME_IS, move.line!!.key)
        assertTrue(tagged(move.line!!).startsWith("T:TIME_IS("))

        val store = MemoryStore()
        val notes = Notes(store)
        val secretErr = assertThrows(Trouble::class.java) { notes.add("my password is 1234") }
        val secretLine = requireNotNull(secretErr.line)
        assertEquals(Key.NO_KEEP_SECRETS, secretLine.key)
        assertEquals("I cannot keep passwords or sign-in codes.", secretErr.message)
        assertEquals("T:NO_KEEP_SECRETS()", tagged(secretLine))

        val badStore = MemoryStore().apply { write("closed", "{") }
        val closed = Closed(badStore)
        val closedErr = assertThrows(Trouble::class.java) { closed.add(Closed.Shut("Bank", "com.bank")) }
        assertEquals(Key.PRIVATE_LIST_BROKEN, closedErr.line!!.key)
        assertEquals(Closed.BROKEN_LINE.toString(), closedErr.message)
        assertEquals(Key.PRIVATE_LIST_BROKEN, Closed.lineOf(Closed.BROKEN_LINE.toString())!!.key)

        val addrLine = AddressBrain.wrongLine("not-a-url")!!
        assertEquals(Key.BRAIN_BAD_ADDRESS, addrLine.key)
        assertEquals(AddressBrain.wrong("not-a-url"), addrLine.toString())

        val asked = Asked(Asked.Deed.SEND, "Send", Asked.App("WhatsApp", "com.whatsapp"), unknown = setOf(Asked.Part.WHO))
        assertEquals("I cannot see who this goes to. Please check in WhatsApp and press “Send” there yourself.", asked.byHand)
        assertEquals("T:ASKED_WHO_TO() T:ASKED_CHECK_APP_PRESS(WhatsApp,Send)", asked.byHand(tagged))

        // Session + Pilot: Event.Did, Event.Hold, spoken question, View.answer, Outcome.say/.aloud, Trouble/Down, and verbatim model output
        val phone = FakePhone(
            listOf(Row(1, Kind.TEXT, "Priya", code = "toolbar_title"), Row(2, Kind.FIELD, "Message", "On my way"), Row(3, Kind.BUTTON, "Send")),
            "WhatsApp", "com.whatsapp",
        )
        val brain = StubBrain("""{"do":"answer","say":"Priya said five o'clock."}""")
        val sound = PretendAudio()
        runSession(phone, brain, speaks = true, says = tagged, sound = sound) { audio ->
            // Model-generated answer comes through verbatim
            say("what time did Priya say")
            val ans = view.first { it.mode == Mode.DONE }.outcome!!
            assertEquals("Priya said five o'clock.", ans.say)
            assertEquals("Priya said five o'clock.", audio.spoken.receive())

            // Approval question, Event.Did, spoken lines, View.answer all go through says
            say("press send")
            val q = view.first { it.mode == Mode.ASKING }.question!!
            assertTrue(q, q.startsWith("T:GATE_PRESS("))
            assertTrue("WhatsApp" in q && "Priya" in q && "On my way" in q)
            assertEquals(q, audio.spoken.receive())
            delay(40)

            // SAY_YES_LAST_PAGE via View.answer
            pages(q, Shown(2))
            talk(q)
            audio.listening.receive().complete("yes")
            val notice = view.first { it.answer.isNotBlank() }.answer
            assertEquals("T:SAY_YES_LAST_PAGE()", notice)

            // Approve on last page
            pages(q, Shown(2).next())
            answer(q, true)
            val done = view.first { it.mode == Mode.DONE }.outcome!!
            assertEquals(Status.DONE, done.status)
            assertEquals("T:STEP_PRESSED(Send)", done.say)
            assertEquals(done.say, done.aloud)
            assertEquals(listOf("T:STEP_PRESSED(Send)"), done.steps)
            assertEquals(done.say, audio.spoken.receive())

            // Down error from ears flows through says
            audio.hearError = Down(Line(Key.BRAIN_TIMEOUT))
            talk(null)
            val err = view.first { it.mode == Mode.DONE && it.outcome?.status == Status.ERROR }.outcome!!
            assertEquals("T:BRAIN_TIMEOUT()", err.say)
            assertEquals(Key.BRAIN_TIMEOUT.english, err.english)
        }
    }

    @Test fun `before and after yes comparison and question identity never use shown text`() {
        val constantSays: (Line) -> String = { "SAME" }
        val to = Row(1, Kind.TEXT, "Priya", code = "toolbar_title", box = Box(40, 100, 880, 180))
        val msg = Row(2, Kind.FIELD, "Message", "Meet at 5", box = Box(40, 900, 880, 1000))
        val send = Row(3, Kind.BUTTON, "Send", box = Box(900, 900, 1060, 1000))
        val phone = FakePhone(listOf(to, msg, send), "Chats", "example.chats")
        val holds = mutableListOf<Event.Hold>()

        // Even when says collapses every Line to "SAME", changing Priya -> Mia after yes MUST re-ask
        val outcome = runBlocking {
            withTimeout(5000) {
                Pilot(phone, phone, { null }, { null }, { hold ->
                    holds += hold
                    if (holds.size == 1) {
                        phone.replace(to.copy(label = "Mia"))
                        true
                    } else false
                }, says = constantSays).run("press send")
            }
        }
        assertEquals(Status.DECLINED, outcome.status)
        assertTrue(phone.did.isEmpty())
        assertEquals(2, holds.size)
        assertEquals(listOf(false, true), holds.map { it.again })
        assertEquals(listOf(listOf(Asked.Who("Priya")), listOf(Asked.Who("Mia"))), holds.map { it.asked!!.to })

        // In Session, two cards with identical rendered text still have distinct identity
        val phone2 = FakePhone(listOf(to, msg, send), "Chats", "example.chats")
        runSession(phone2, says = constantSays) {
            say("press send")
            val first = view.first { it.mode == Mode.ASKING && !it.again }.question!!
            phone2.replace(to.copy(label = "Mia"))
            answer(first, true)
            val second = view.first { it.mode == Mode.ASKING && it.again }.question!!
            assertNotSame(first, second)
            // Answering the stale first card does nothing
            answer(first, true)
            assertSame(second, view.value.question)
            assertTrue(phone2.did.isEmpty())
            answer(second, false)
            assertEquals(Status.DECLINED, view.first { it.mode == Mode.DONE }.outcome!!.status)
        }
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

        // Button verbs work regardless of screen language (English, German, Arabic)
        val toPriya = Row(2, Kind.TEXT, "Priya", code = "toolbar_title")
        val body = Row(3, Kind.FIELD, "Message", "Hello")
        assertEquals(Action.SEND, holdFor(listOf(Row(1, Kind.BUTTON, "Send"), toPriya, body), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.SEND, holdFor(listOf(Row(1, Kind.BUTTON, "Senden"), toPriya, body), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.DELETE, holdFor(listOf(Row(1, Kind.BUTTON, "Löschen"), Row(2, Kind.TEXT, "Draft 1")), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.DELETE, holdFor(listOf(Row(1, Kind.BUTTON, "حذف"), Row(2, Kind.TEXT, "Draft 1")), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.ORDER, holdFor(listOf(Row(1, Kind.BUTTON, "Place order"), Row(2, Kind.TEXT, "Coffee $4.50")), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.BUY, holdFor(listOf(Row(1, Kind.BUTTON, "Buy now"), Row(2, Kind.TEXT, "Book $12.00")), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.PAY, holdFor(listOf(Row(1, Kind.BUTTON, "Pay $9.99"), Row(2, Kind.TEXT, "Invoice #4")), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.ALLOW, holdFor(listOf(Row(1, Kind.BUTTON, "Allow")), Step("do" to "click", "id" to 1), dialog = listOf("Allow Shop to access camera?")).action)
        assertEquals(Action.INSTALL, holdFor(listOf(Row(1, Kind.BUTTON, "Install"), Row(2, Kind.TEXT, "Calculator")), Step("do" to "click", "id" to 1)).action)
        assertEquals(Action.CALL, holdFor(listOf(Row(1, Kind.BUTTON, "Call Priya"), Row(2, Kind.TEXT, "+61 400 111 222")), Step("do" to "click", "id" to 1)).action)

        // Unknown recipient -> asked.yes == false -> Action.NONE
        val unknown = holdFor(listOf(Row(1, Kind.BUTTON, "Send"), body), Step("do" to "click", "id" to 1))
        assertFalse(unknown.asked!!.yes)
        assertEquals(Action.NONE, unknown.action)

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

        // View.action is set while ASKING and reset to NONE once released/done
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send"), toPriya, body), "WhatsApp", "com.whatsapp")
        runSession(phone) {
            assertEquals(Action.NONE, view.value.action)
            say("press send")
            val q = view.first { it.mode == Mode.ASKING }.question!!
            assertEquals(Action.SEND, view.value.action)
            answer(q, false)
            view.first { it.mode == Mode.DONE }
            assertEquals(Action.NONE, view.value.action)
        }
    }

    @Test fun `prompts sent to a model are identical letter for letter regardless of language`() {
        fun capture(says: (Line) -> String): Pair<List<String>, List<String>> {
            val field = Row(1, Kind.FIELD, "Message", "", box = Box(20, 400, 800, 500))
            val send = Row(2, Kind.BUTTON, "Send", box = Box(820, 400, 1000, 500))
            val to = Row(3, Kind.TEXT, "Tom", code = "toolbar_title", box = Box(20, 100, 800, 180))
            val phone = FakePhone(listOf(to, field, send), "Messages", "example.messages")
            phone.onPress = {
                if (it.id == 2) phone.rows = listOf(to, Row(4, Kind.TEXT, "Sent"))
            }
            val brain = StubBrain(
                // Turn 1 of request 1: invalid step triggers repair -> "Stopped at this problem"
                """{"do":"set","id":1,"value":"Hi Tom"}{"do":"click","id":999}""",
                // Turn 2 of request 1: clicks Send and finishes with empty say -> localized core result
                """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Sent"}]}""",
                // Request 2 (read-only question): gets Recent talk from request 1 + Asks rule
                """{"do":"answer","say":"It says Sent."}""",
            )
            val seenOutcomes = mutableListOf<String>()
            runSession(phone, brain, says = says) {
                say("tell Tom Hi Tom")
                val q = view.first { it.mode == Mode.ASKING }.question!!
                answer(q, true)
                seenOutcomes += view.first { it.mode == Mode.DONE }.outcome!!.say

                say("what does the screen say")
                seenOutcomes += view.first { it.mode == Mode.DONE && it.outcome!!.say == "It says Sent." }.outcome!!.say
            }
            return brain.prompts.toList() to seenOutcomes
        }

        val (enPrompts, enOut) = capture(Line::toString)
        val (otherPrompts, otherOut) = capture { l -> "JA[${l.key.name}:${l.args.joinToString(",")}]" }

        assertEquals(3, enPrompts.size)
        assertEquals(enPrompts, otherPrompts)
        assertTrue(enPrompts[1].contains("Already performed, do not repeat"))
        assertTrue(enPrompts[1].contains("Stopped at this problem"))
        assertTrue(enPrompts[2].contains("Recent talk"))
        assertTrue(enPrompts[2].contains("Wrote text") || enPrompts[2].contains("Pressed"))
        assertNotEquals(enOut[0], otherOut[0])
        assertEquals("It says Sent.", otherOut[1])
    }
}

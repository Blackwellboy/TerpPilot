package terp.core

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class SessionGapsTest {
    private val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send"), Row(2, Kind.TEXT, "To: Mia"), Row(3, Kind.TEXT, "Attached: List.pdf")))
    private val requests = mutableListOf<String>()
    private val brain = object : Brain {
        override val name = "Prepared"
        override val room = 9000
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            requests.add(text)
            return """{"do":"answer","say":"A clear day."}"""
        }
        override fun fresh() {}
    }
    private val silent = object : Ears, Voice {
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) = error("Unexpected listen")
        override fun finish() {}
        override suspend fun speak(text: String) = error("Unexpected speech")
        override fun hush() {}
    }
    private var now = 500_000L
    private var elapsed = 0L

    private fun session(model: String = "local", test: suspend Session.() -> Unit) = runBlocking {
        val store = MemoryStore()
        val settings = Settings(store)
        settings.all = Settings.All(speaks = false, model = model)
        withTimeout(6000) {
            val session = Session(this, silent, silent, History(store) { now }, settings, { now }, passed = { elapsed }) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit, { now })
            }
            try { session.test() } finally { session.stop() }
        }
    }

    @Test fun turnsCannotReviveAnExpiredQuestionOrExtendItPastTenMinutes() = session {
        say("press send")
        val card = view.first { it.mode == Mode.ASKING }.question!!
        repeat(5) {
            elapsed += 100_000
            assertNull(questionTime(String(card.toCharArray()), turned = true))
            assertEquals(minOf(180_000L, 600_000L - (it + 1) * 100_000L), questionTime(card, turned = true))
        }
        elapsed += 100_000
        assertEquals(0L, questionTime(card, turned = true))
        answer(card, true)
        assertEquals(Status.DECLINED, done().status)
        assertTrue(phone.did.isEmpty())
    }

    private suspend fun Session.done() = view.first { it.mode == Mode.DONE }.outcome!!

    @Test fun `the approval expires at exactly three minutes`() = session {
        suspend fun approve(age: Long): Status {
            say("press send")
            val card = view.first { it.mode == Mode.ASKING }.question!!
            elapsed += age
            answer(card, true)
            return done().status
        }
        assertEquals(Status.DECLINED, approve(180_000))
        assertTrue(phone.did.isEmpty())
        assertEquals(Status.DONE, approve(179_999))
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun clockCorrectionsDoNotChangeTheTimeToAnswer() = session {
        say("press send")
        val card = view.first { it.mode == Mode.ASKING }.question!!
        now += 240_000
        elapsed += 1_000
        assertEquals(179_000L, questionTime(card))
        now -= 480_000
        answer(card, true)
        assertEquals(Status.DONE, done().status)
    }

    @Test fun `a Stop that belongs to an older request does nothing to a later one`() = session {
        say("press send")
        val old = view.first { it.mode == Mode.ASKING }.run
        answer(view.value.question!!, false)
        assertEquals(Status.DECLINED, done().status)
        stop(old)
        assertEquals(Status.DECLINED, view.value.outcome!!.status)
        say("press send")
        val new = view.first { it.mode == Mode.ASKING }.run
        assertNotEquals(old, new)
        stop(old)
        assertEquals(Mode.ASKING, view.value.mode)
        stop(new)
        assertEquals(Status.STOPPED, done().status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `turning the clock back forgets earlier conversation`() = session {
        say("What is the forecast?")
        assertEquals(Status.ANSWER, done().status)
        now--
        say("What about tonight?")
        assertEquals(Status.ANSWER, done().status)
        assertFalse("Recent talk" in requests.last())
        say("And tomorrow?")
        assertEquals(Status.ANSWER, done().status)
        assertTrue("What about tonight?" in requests.last())
        assertFalse("What is the forecast?" in requests.last())
    }

    @Test fun `an earlier conversation is over after three minutes whatever the clock says`() = session {
        say("What is the forecast?")
        assertEquals(Status.ANSWER, done().status)
        elapsed += 180_000
        now += 60_000
        say("What about tonight?")
        assertEquals(Status.ANSWER, done().status)
        assertTrue("What is the forecast?" in requests.last())
        // Five minutes later, on a clock that was set back by four.
        elapsed += 300_000
        now += 60_000
        say("And tomorrow?")
        assertEquals(Status.ANSWER, done().status)
        assertFalse("Recent talk" in requests.last())
    }

    @Test fun `an unsafe model name excludes the whole turn from later prompts`() = session("My PIN") {
        say("What is the forecast?")
        assertEquals(Status.ANSWER, done().status)
        say("What about tonight?")
        assertEquals(Status.ANSWER, done().status)
        assertEquals(2, requests.size)
        assertFalse("Recent talk" in requests.last())
    }
}

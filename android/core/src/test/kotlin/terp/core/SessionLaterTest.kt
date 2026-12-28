package terp.core

import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

/** Words that are spoken or typed while a request runs, from the bubble to the pilot. */
class SessionLaterTest {
    private class Pretend : Ears, Voice {
        val listening = Channel<CompletableDeferred<String>>(Channel.UNLIMITED)
        val spoken = Channel<String>(Channel.UNLIMITED)
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) =
            CompletableDeferred<String>().also { listening.send(it) }.await()
        override fun finish() {}
        override suspend fun speak(text: String) = spoken.send(text)
        override suspend fun ask(text: String) = spoken.send(text)
        override fun hush() {}
    }

    private class Scripted : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = Channel<String>(Channel.UNLIMITED)
        val replies = Channel<String>(Channel.UNLIMITED)
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked.send(text)
            return replies.receive().also(onText)
        }
        override fun fresh() {}
    }

    private val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send"), Row(2, Kind.FIELD, "Seats"), Row(3, Kind.ROW, "Mia Wood"), Row(4, Kind.TEXT, "To: Mia"), Row(5, Kind.TEXT, "Attached: List.pdf")))
    private val sound = Pretend()
    private val brain = Scripted()
    private val store = MemoryStore()
    private val history = History(store) { 500_000L }
    private val send = """{"do":"click","id":1}{"do":"fail","say":"I could not."}"""
    private val mia = """{"do":"click","id":3}{"do":"fail","say":"I could not."}"""
    private val answer = """{"do":"answer","say":"Seven."}"""

    private fun session(speaks: Boolean = false, test: suspend Session.() -> Unit) = runBlocking {
        val settings = Settings(store).apply { all = all.copy(speaks = speaks, language = "en") }
        withTimeout(6000) {
            val session = Session(this, sound, sound, history, settings, { 500_000L }) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit)
            }
            try { session.test() } finally { session.stop() }
        }
    }

    private suspend fun Session.done() = view.first { it.mode == Mode.DONE }.outcome!!
    private suspend fun Session.card() = view.first { it.mode == Mode.ASKING }.question!!
    private suspend fun Session.speak(words: String, card: String? = view.value.question) {
        talk(card)
        sound.listening.receive().complete(words)
    }

    @Test fun `typed words reach the running request and later talk knows them`() = session {
        say("Book five seats")
        assertFalse("make it seven" in brain.asked.receive())
        say("make it seven")
        assertEquals("I heard “make it seven”.", view.value.answer)
        assertTrue("\"make it seven\"" in brain.asked.receive())
        brain.replies.send(answer)
        assertEquals("Seven.", done().say)
        assertEquals("Book five seats. make it seven", history.all.single().said)
        say("How many was that?")
        assertTrue("user: Book five seats. make it seven" in brain.asked.receive())
    }

    @Test fun `spoken words reach the running request too`() = session {
        say("Choose Tom")
        brain.asked.receive()
        speak("no, Mia")
        assertTrue("\"no, Mia\"" in brain.asked.receive())
        brain.replies.send(mia)
        done()
        assertEquals(listOf("press Mia Wood"), phone.did)
    }

    @Test fun `a change at a card takes the card away and nothing is pressed`() = session(true) {
        say("Tell them")
        brain.replies.send(send)
        assertEquals(card(), sound.spoken.receive())
        delay(50)
        speak("No, choose Mia")
        view.first { it.mode == Mode.WORKING && it.question == null }
        brain.asked.receive()
        assertTrue("No, choose Mia" in brain.asked.receive())
        brain.replies.send(mia)
        done()
        assertEquals(listOf("press Mia Wood"), phone.did)
    }

    @Test fun `typed agreement never answers a card and a plain no still does`() = session {
        say("press send")
        val card = card()
        for (words in listOf("yes", "ok", "go on", "do it")) {
            say(words)
            assertEquals("I still need your yes or no.", view.value.answer)
            assertSame(words, card, view.value.question)
        }
        say("wait")
        delay(50)
        assertSame(card, view.value.question)
        assertTrue(phone.did.isEmpty())
        say("no")
        assertEquals(Status.DECLINED, done().status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a spoken yes after wait still needs the card that was read`() = session(true) {
        say("press send")
        val card = card()
        assertEquals(card, sound.spoken.receive())
        delay(50)
        speak("wait", card)
        view.first { "wait" in it.answer }
        assertTrue(phone.did.isEmpty())
        speak("yes", card)
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `sign-in secrets typed during the work are refused and not kept`() = session {
        say("Book five seats")
        brain.asked.receive()
        say("my password is private")
        assertEquals("I cannot handle sign-in details.", view.value.answer)
        brain.replies.send(answer)
        done()
        assertTrue(brain.asked.tryReceive().isFailure)
        assertFalse("private" in history.all.toString() + view.value)
    }

    @Test fun `speech that the end cuts off is not lost in silence`() = session {
        say("Book five seats")
        brain.asked.receive()
        talk(null)
        sound.listening.receive()
        brain.replies.send(answer)
        assertEquals("Seven.\nI was done before you finished speaking. Please say it again.", done().say)
    }
}

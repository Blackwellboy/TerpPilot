package terp.core

import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

/** The facts on the card, and a yes to a text of several pages. */
class AskedSessionTest {
    private class Pretend : Ears, Voice {
        val listening = Channel<CompletableDeferred<String>>(Channel.UNLIMITED)
        val spoken = Channel<String>(Channel.UNLIMITED)
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) = CompletableDeferred<String>().also { listening.send(it) }.await()
        override fun finish() {}
        val questions = mutableListOf<String>()
        override suspend fun speak(text: String) = spoken.send(text)
        override suspend fun ask(text: String) { questions += text; spoken.send(text) }
        override fun hush() {}
    }

    private val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send"), Row(2, Kind.TEXT, "To: Mia"), Row(3, Kind.FIELD, "Message", "Hello")))
    private val sound = Pretend()

    private fun session(speaks: Boolean = false, test: suspend Session.() -> Unit) = runBlocking {
        val store = MemoryStore()
        val settings = Settings(store).apply { all = all.copy(speaks = speaks, language = "en") }
        withTimeout(6000) {
            val session = Session(this, sound, sound, History(store) { 500_000L }, settings, { 500_000L }) { ask, emit -> Pilot(phone, phone, { null }, { null }, ask, emit) }
            try { session.test() } finally { session.stop() }
        }
    }
    private suspend fun Session.done() = view.first { it.mode == Mode.DONE }.outcome!!
    private suspend fun Session.card(again: Boolean = false) = view.first { it.mode == Mode.ASKING && it.again == again }.question!!
    private suspend fun Session.speak(words: String) {
        talk(view.value.question)
        sound.listening.receive().complete(words)
    }
    /** The voice has read the whole question. */
    private suspend fun Session.heard() { sound.spoken.receive(); delay(50) }

    @Test fun `the card gets the facts and loses them with the question`() = session {
        say("press send")
        val card = card()
        assertEquals("Hello", view.value.asked!!.body)
        phone.replace(phone.row(3)!!.copy(value = "Hello you"))
        answer(card, true)
        val next = card(again = true)
        assertEquals("Hello you", view.value.asked!!.body)
        // The first card is gone, and so is its yes.
        answer(card, true)
        assertSame(next, view.value.question)
        assertTrue(phone.did.isEmpty())
        answer(next, false)
        assertEquals(Status.DECLINED, done().status)
        assertNull(view.value.asked)
        assertFalse(view.value.again)
    }

    @Test fun `only the question goes to the phone's own voice`() = session(speaks = true) {
        say("press send")
        val card = card()
        sound.spoken.receive()
        answer(card, true)
        done()
        val rest = withTimeoutOrNull<String>(500) { sound.spoken.receive() }
        assertEquals(listOf(card), sound.questions.toList())
        assertNotEquals(card, rest)
    }

    @Test fun `the button counts on the last page only, and no counts on every page`() = session {
        say("press send")
        val card = card()
        var shown = Shown(3)
        pages(card, shown)
        for (page in 1..2) {
            answer(card, true)
            assertSame(card, view.value.question)
            shown = shown.next()
            pages(card, shown)
        }
        // Another cut starts on its first page.
        pages(card, Shown(2))
        answer(card, true)
        assertSame(card, view.value.question)
        assertTrue(phone.did.isEmpty())
        pages(card, Shown(2).next())
        answer(card, true)
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send"), phone.did)
        say("press send")
        pages(card(), Shown(3))
        answer(card(), false)
        assertEquals(Status.DECLINED, done().status)
    }

    @Test fun `a spoken yes needs the last page too`() = session(true) {
        say("press send")
        val card = card()
        pages(card, Shown(2))
        heard()
        speak("yes")
        view.first { it.answer == "Please say yes when you are on the last page." }
        assertSame(card, view.value.question)
        // It is not read out again, and turning the page while talking is too late.
        assertTrue(sound.spoken.tryReceive().isFailure)
        talk(card)
        pages(card, Shown(2).next())
        sound.listening.receive().complete("yes")
        delay(50)
        assertTrue(phone.did.isEmpty())
        speak("yes")
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `going back while saying yes takes it away, and a spoken no needs no pages`() = session(true) {
        say("press send")
        val card = card()
        pages(card, Shown(2).next())
        heard()
        talk(card)
        pages(card, Shown(2).next().back())
        sound.listening.receive().complete("yes")
        delay(50)
        assertSame(card, view.value.question)
        speak("no")
        assertEquals(Status.DECLINED, done().status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `pages for another card change nothing`() = session {
        say("press send")
        val card = card()
        pages(String(card.toCharArray()), Shown(9))
        answer(card, true)
        assertEquals(Status.DONE, done().status)
        pages(card, Shown(2))
    }

    @Test fun `without a yes every answer leaves the button to the user`() = session {
        phone.rows = phone.rows.filter { it.id != 2 }
        say("press send")
        val card = card()
        assertFalse(view.value.asked!!.yes)
        pages(card, Shown(3))
        answer(card, true)
        val result = done()
        assertEquals(Status.FAIL, result.status)
        assertEquals("I cannot see who this goes to. Please check in Notes and press “Send” there yourself.", result.say)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun spokenYesCannotApproveAnAmbiguousFormAction() = session(true) {
        phone.rows = listOf(Row(1, Kind.BUTTON, "Accept"), Row(2, Kind.FIELD, "Name", "Mia"))
        say("press accept")
        card()
        assertFalse(view.value.asked!!.yes)
        heard()
        speak("yes")
        assertEquals(Status.FAIL, done().status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a secret in the facts is never shown`() = session {
        phone.rows += Row(4, Kind.TEXT, "My password.txt", code = "attachment_name")
        say("press send")
        assertEquals("I cannot handle sign-in details.", done().say)
        assertNull(view.value.asked)
        assertTrue(phone.did.isEmpty())
    }
}

package terp.core

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

/** A question about the screen, and something the user adds while it is being answered. */
class AsksLaterTest {
    private val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Lunch at one?"), Row(2, Kind.FIELD, "Message", "Yes"), Row(3, Kind.BUTTON, "Send"), Row(4, Kind.ROW, "Mia Wood"), Row(5, Kind.TEXT, "To: Priya")))
    private val holds = mutableListOf<String>()

    private class Scripted(vararg val turns: suspend ((String) -> Unit) -> Unit) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            turns.getOrElse(asked.lastIndex) { { out -> out("""{"do":"fail","say":"Nothing is left to say."}""") } }(onText)
            return ""
        }
        override fun fresh() {}
    }
    private fun says(text: String): suspend ((String) -> Unit) -> Unit = { it(text) }
    private lateinit var pilot: Pilot
    private fun run(goal: String, brain: Brain, yes: Boolean = true) = runBlocking {
        pilot = Pilot(phone, phone, { brain }, { brain }, { holds += it.question; yes })
        withTimeout(5000) { pilot.run(goal) }
    }
    private fun adds(words: String): suspend ((String) -> Unit) -> Unit = { assertTrue(pilot.hear(words)); awaitCancellation() }
    private val send = """{"do":"click","id":3}{"do":"fail","say":"I could not."}"""

    @Test fun `an order added to a question is carried out and still needs the yes`() {
        val brain = Scripted(adds("and send it"), says(send))
        run("What does this message say?", brain)
        assertTrue("only asks. Use nothing but" in brain.asked[0])
        assertFalse("only asks. Use nothing but" in brain.asked[1])
        assertEquals(1, holds.size)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `without the yes it is not`() {
        run("What does this message say?", Scripted(adds("and send it"), says(send)), yes = false)
        assertEquals(1, holds.size)
        assertEquals(emptyList<String>(), phone.did)
    }

    @Test fun `a second question leaves it a question`() {
        val brain = Scripted(adds("and what does this button do?"), says(send), says("""{"do":"answer","say":"It sends it."}"""))
        val result = run("What does this message say?", brain)
        assertEquals(Status.ANSWER, result.status)
        assertEquals(emptyList<String>(), phone.did + holds)
    }

    @Test fun `a question added to an order keeps the order and its yes`() {
        run("Send this message", Scripted(adds("what does it say?"), says(send)))
        assertEquals(1, holds.size)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `going on after a wait leaves it a question`() {
        val brain = Scripted({ out ->
            assertTrue(pilot.hear("wait"))
            assertTrue(pilot.hear("go on"))
            out(send)
        }, says("""{"do":"answer","say":"Lunch at one."}"""))
        assertEquals(Status.ANSWER, run("What does this message say?", brain).status)
        assertEquals(emptyList<String>(), phone.did + holds)
    }
}

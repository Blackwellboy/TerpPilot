package terp.core

import org.junit.Assert.*
import org.junit.Test

class PressQuestionsTest {
    private val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Yes"), Row(2, Kind.FIELD, "Name")))
    private fun read(request: String) = Reflexes.read(request, phone, emptyList())

    @Test fun `a questioned press is not a click`() {
        assertNull(read("press Yes?"))
    }

    @Test fun `punctuation lost during label matching cannot turn a question into a press`() {
        for (mark in "？؟﹖⁇⁈⁉‽") assertNull("press Yes$mark", read("press Yes$mark"))
        for (request in listOf("tap Yes？", "click on Yes?", "select the Yes button?", "press Yes？!"))
            assertNull(request, read(request))
    }

    @Test fun `splitting cannot extract a questioned press or key`() {
        for (request in listOf("press Yes? then go home", "go home then press Yes？",
                "press Enter? then go home", "go home then\npress Enter?", "press Enter and go home?")) {
            assertNull(request, read(request))
            assertEquals(request, listOf(request), Reflexes.split(request))
        }
        assertNull(read("press Enter?"))
        assertEquals(listOf("go home", "press Enter"), Reflexes.split("go home then press Enter"))
    }

    @Test fun `clear and polite presses keep their exact targets`() {
        val expected = Move.Do(listOf(Step("do" to "click", "id" to 1)))
        for (request in listOf("press Yes", "Please press Yes!", "Could you press Yes?",
                "Can you press Yes？", "Hey Terp, would you tap Yes?"))
            assertEquals(request, expected, read(request))
        assertNull(Gate.risk(expected.steps.single(), phone, spoken = "press Yes"))
        assertEquals(Move.Do(listOf(Step("do" to "key", "keys" to "enter"))), read("Could you press Enter?"))
    }

    @Test fun `questions inside literal searches and typed text stay literal`() {
        val text = "press Yes？ then press Enter?"
        val type = "type \"$text\" in the name box"
        val search = "search for \"$text\""
        for (request in listOf(type, search)) assertEquals(listOf(request), Reflexes.split(request))
        assertEquals(Step("do" to "set", "id" to 2, "value" to text), (read(type) as Move.Do).steps.single())
        assertEquals("https://www.google.com/search?q=press+Yes%EF%BC%9F+then+press+Enter%3F",
            (read(search) as Move.Do).steps.single().string("url"))
        assertEquals(Move.Stop, read("stop？"))
    }
}

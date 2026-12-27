package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ReflexTargetsTest {
    private val name = Row(1, Kind.FIELD, "Name")
    private val message = Row(2, Kind.AREA, "Message")
    private val send = Row(3, Kind.BUTTON, "Send")
    private val reminders = Row(4, Kind.CHECKBOX, "Weekly reminders", selected = false)

    @Test fun `a name requires one empty editable box on a complete native screen`() {
        fun read(vararg rows: Row, change: FakePhone.() -> Unit = {}) =
            Reflexes.read("Put Mia in the name box.", FakePhone(rows.toList()).apply(change), emptyList())
        assertEquals(Move.Do(listOf(Step("do" to "set", "id" to 1, "value" to "Mia"))), read(name.copy(label = "", hint = "Name")))
        assertNull(read(name, name.copy(id = 2)))
        assertNull(read(name.copy(kind = Kind.BUTTON)))
        assertNull(read(name.copy(label = "Username")))
        assertNull(read(name.copy(value = "Tom")))
        assertNull(read(name.copy(secret = true)))
        assertNull(read(name.copy(enabled = false)))
        assertNull(read(name.copy(web = true)))
        assertNull(read(name) { isBrowser = true })
        assertNull(read(name) { partial = true })
        assertNull(read(name) { closed = "Private" })
        assertNull(read(name) { dialog = listOf("Continue?") })
    }

    @Test fun `a draft in this chat needs a single empty composer and a send button`() {
        fun read(vararg rows: Row) = Reflexes.read("Draft “See you there” in this chat.", FakePhone(rows.toList()), emptyList())
        assertNotNull(read(message, send))
        assertNull(read(message))
        assertNull(read(message, name, send))
        assertNull(read(message.copy(value = "Earlier draft"), send))
        assertNull(read(message, send.copy(kind = Kind.TEXT)))
    }

    @Test fun `a switch needs its exact name and the opposite state`() = runBlocking {
        val goal = "Turn on weekly reminders"
        fun read(vararg rows: Row) = Reflexes.read(goal, FakePhone(rows.toList()), emptyList())
        assertNull(read(reminders.copy(kind = Kind.BUTTON)))
        assertNull(read(reminders.copy(selected = null)))
        assertNull(read(reminders.copy(selected = true)))
        assertNull(read(reminders.copy(label = "Weekly reminders for work")))
        assertNull(read(reminders, reminders.copy(id = 5)))
        assertNull(read(reminders.copy(enabled = false)))
        val phone = FakePhone(listOf(reminders))
        val result = Pilot(phone, phone, { null }, { null }, { false }).run(goal)
        assertEquals(Status.DONE, result.status)
        assertEquals(true, phone.row(4)?.selected)
        assertEquals(listOf("press Weekly reminders"), phone.did)
    }

    @Test fun `a change while waiting for approval cancels the switch`() = runBlocking {
        val location = reminders.copy(label = "Share location")
        val phone = FakePhone(listOf(location))
        val result = Pilot(phone, phone, { null }, { null }, {
            phone.replace(location.copy(selected = true))
            true
        }).run("Switch on Share location.")
        assertEquals(Status.FAIL, result.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a vague item in a named collection needs a choice rather than a guess`() {
        assertNotNull(Reflexes.clarification("Find the one I meant in Contacts."))
        assertNotNull(Reflexes.clarification("Show me the one I want in my photos"))
        assertNull(Reflexes.clarification("Find the one I meant in Contacts and text them"))
        assertNull(Reflexes.clarification("Find the one I meant in Contacts if you can"))
        assertNull(Reflexes.clarification("Find Tom in Contacts"))
    }
}

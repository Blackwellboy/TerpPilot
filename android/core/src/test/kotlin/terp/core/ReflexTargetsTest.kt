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

    @Test fun timeBesideDate() {
        for (goal in listOf("Set a reminder for 23:59 December 31, 2026", "Book a flight at 23:45 February 29, 2028",
            "Schedule a call at 9.30 February 15", "Compare 12/31 April 1", "Compare 2025-03-31 April 1",
            "Show me February 0.5", "Show me April 0:45")) {
            assertNull(goal, Reflexes.clarificationLine(goal))
        }
        for (goal in listOf("Book a flight at 08:15 February 29, 2025", "Meet at 10:20 June 31",
            "Show me 2025-03-15 April 31", "Show me 2024-02-28 February 30", "Date:31 April", "Find 2025-02-29")) {
            assertEquals(goal, Line.Key.CLARIFY_BAD_DATE, Reflexes.clarificationLine(goal)?.key)
        }
    }

    @Test fun `pointing without a target and impossible dates get a question`() {
        for (goal in listOf("Select this one", "Please pick that for me", "Open it", "Press that button",
                "Show me the event on April 31", "Book a table for the thirtieth of February",
                "Find February 29 of 2025", "Find February 29,2025",
                "Move to June thirty-first", "Go to 2026-02-29", "Find February twenty-ninth, 2025"))
            assertNotNull(goal, Reflexes.clarification(goal))
        for (goal in listOf("Tap Next", "Pick item 9", "Open the map", "Schedule February 29",
                "Find February 29 of 2024", "Find February 29,2028",
                "Choose February twenty-ninth, 2024", "Find 2028-02-29", "Show May 2026", "Book May 31"))
            assertNull(goal, Reflexes.clarification(goal))
    }

    @Test fun `a leap day in a year is checked against that year`() {
        for (date in listOf("February 29", "29 February", "the 29th of February")) {
            assertNotNull(date, Reflexes.clarification("Find $date in 2025"))
            assertNull(date, Reflexes.clarification("Find $date in 2024"))
        }
    }
}

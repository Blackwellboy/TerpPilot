package terp.core

import org.junit.Assert.*
import org.junit.Test

class GateGapsTest {
    private val click = Step("do" to "click", "id" to 1)

    @Test fun `maps cannot swap street and unit numbers or borrow an earlier request`() {
        val phone = FakePhone()
        val request = "navigate to 12 Main Street Unit 34"
        val action = (Reflexes.read(request, phone, emptyList()) as Move.Do).steps.single()
        assertEquals("navigate", action.act)
        assertNull(Gate.risk(action, phone, spoken = request))
        assertNotNull(Gate.risk(action, phone, spoken = "navigate to 34 Main Street Unit 12"))
        assertNotNull(Gate.risk(action, phone, spoken = "$request\nnavigate to Main Plaza"))
        assertTrue(Gate.grave(action)?.contains("12 Main Street Unit 34") == true)
    }

    @Test fun `ordinary map requests stay quick with spacing and apostrophe normalization`() {
        val phone = FakePhone()
        for (request in listOf("navigate to King’s   Cross", "navigate to ‘King’s  Cross’", "walk home")) {
            val action = (Reflexes.read(request, phone, emptyList()) as Move.Do).steps.single()
            assertEquals("navigate", action.act)
            assertNull(request, Gate.risk(action, phone, spoken = request))
        }
    }

    @Test fun `a long query the user did not give needs a yes`() {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Search")))
        val step = Step("do" to "set", "id" to 1, "value" to "show me where the old green bridge stood")
        assertNotNull(Gate.risk(step, phone, spoken = "search"))
        assertNotNull(Gate.risk(step, phone, spoken = "search show"))
        assertNull(Gate.risk(step, phone, spoken = "search where the old green bridge stood"))
    }

    @Test fun `only the requested subdomain may open without a question`() {
        val url = "https://mia.example.org"
        assertNotNull(Gate.address(url, "open example"))
        assertNull(Gate.address(url, "open mia"))
    }

    @Test fun `one serious line in a dialog is enough to ask`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Next")))
        phone.dialog = listOf("Account details", "Your changes will be lost")
        assertNotNull(Gate.risk(click, phone))
        phone.dialog = listOf("Account details", "Choose a color")
        assertNull(Gate.risk(click, phone))
    }

    @Test fun `a harmless label does not overrule the button hint`() {
        val button = Row(1, Kind.BUTTON, "Next")
        assertNotNull(Gate.risk(click, FakePhone(listOf(button.copy(hint = "Delete note")))))
        assertNull(Gate.risk(click, FakePhone(listOf(button.copy(hint = "More details")))))
    }

    @Test fun `replacing a draft just over the length limit needs confirmation`() {
        val step = Step("do" to "set", "id" to 1, "value" to "Short")
        fun replace(size: Int) = Gate.risk(step, FakePhone(listOf(Row(1, Kind.AREA, "Notes", "x".repeat(size)))))
        assertNull(replace(1500))
        assertNotNull(replace(1501))
    }

    @Test fun `a password field keeps the previous draft out of the question`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send")))
        val draft = Gate.Typed("Message", "Meet Mia")
        assertTrue(draft.text in Gate.risk(click, phone, draft)!!)
        phone.rows += Row(2, Kind.FIELD, "Password", secret = true)
        assertFalse(draft.text in Gate.risk(click, phone, draft)!!)
    }

    @Test fun `the user part of a web address always needs confirmation`() {
        assertNotNull(Gate.address("https://mia@example.org", "open example"))
        assertNull(Gate.address("https://example.org", "open example"))
    }
}

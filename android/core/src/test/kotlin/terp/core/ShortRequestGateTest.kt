package terp.core

import org.junit.Assert.*
import org.junit.Test

class ShortRequestGateTest {
    private val phone = FakePhone()

    private fun step(request: String): Step {
        val move = Reflexes.read(request, phone, emptyList()) as Move.Do
        return requireNotNull(Step.parse(move.steps.single().toString()))
    }

    private fun asks(request: String, vararg details: String) {
        val action = step(request)
        val question = Gate.risk(action, phone, spoken = request)
        assertNotNull(action.toString(), question)
        for (detail in details) assertTrue(detail, detail in question!!)
        assertEquals(question, Gate.grave(action))
        assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
    }

    @Test fun `the gate shows the exact email draft before handing it to another app`() {
        asks("Write an e-mail to Mia+news@example.org with subject \"Tea & coffee\" and text \"Tom,  see you at 5!\"",
            "Mia+news@example.org", "Tea & coffee", "Tom,  see you at 5!")
    }

    @Test fun `the gate shows contact details before handing them to another app`() {
        asks("add a new contact Mia with phone number +12025550111", "Mia", "+12025550111")
        asks("add a new contact Mia", "Mia")
    }

    @Test fun `a planner can supply a contact number without a name`() {
        val action = Step("do" to "app", "kind" to "contact", "number" to "+12025550111")
        assertTrue(Gate.grave(action)?.contains("+12025550111") == true)
        assertEquals(Gate.grave(action), Gate.risk(action, phone))
    }

    @Test fun `opening a blank form or viewing timers passes no details`() {
        for (request in listOf("add a contact", "show the timers")) {
            val action = step(request)
            assertEquals("app", action.act)
            assertNull(Gate.risk(action, phone, spoken = request))
            assertNull(Gate.grave(action))
        }
    }

    @Test fun `a list of what not to do counts whatever stands last in it`() {
        val send = Step("do" to "click", "id" to 1)
        fun refused(goal: String, name: String) = Gate.ruledOut(send, FakePhone(listOf(Row(1, Kind.BUTTON, name))), goal) != null
        for (goal in listOf("don't call, text or email her", "do not call, text, or ping Mia", "never open, delete or move my files", "read it but don't forward, send or print it")) {
            val name = if ("delete" in goal) "Delete" else "Send"
            assertTrue(goal, refused(goal, name))
        }
        // What stands behind the no and is wanted.
        for (goal in listOf("don't save it, text Mia or email her", "don't close it, send it or keep it", "don't call, just text Mia or email her")) assertFalse(goal, refused(goal, "Send"))
    }
}

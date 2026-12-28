package terp.core

import org.junit.Assert.*
import org.junit.Test

class ControlQuestionsTest {
    private val phone = FakePhone(listOf(Row(7, Kind.BUTTON, "Continue"), Row(8, Kind.BUTTON, "Yes")))
    private val apps = listOf(AppInfo("Calculator", "example.calculator"))
    private fun read(s: String) = Reflexes.read(s, phone, apps)

    @Test fun `a settings question needs a clear direction to show the page`() {
        val wifi = Move.Do(listOf(Step("do" to "settings", "page" to "wifi")))
        assertEquals(wifi, read("Where can I change Wi-Fi? Show me!"))
        assertEquals(wifi, read("Where do I change Wi-Fi? Take me there."))
        for (s in listOf("Open Wi-Fi settings?", "Where can I change Wi-Fi?", "Where can I change Wi-Fi? Tell me.",
                "Where can I change Wi-Fi? Show me?", "Where do I change Wi-Fi? Take me there？",
                "Where can I change Wi-Fi? Show me and turn it on"))
            assertNull(s, read(s))
    }

    @Test fun `questions about controls do not change the phone`() {
        for (s in listOf("‘do the rest’", "Continue?", "ok go on❓", "resume?", "‘resume’", "resume music?",
                "go home?", "undo?", "lock my phone?", "take a screenshot?", "turn on the flashlight?",
                "volume to 30 percent?", "set an alarm for 7 am?", "navigate to the park?"))
            assertNull(s, read(s))
    }

    @Test fun `emoji questions cannot select a row or application`() {
        for (s in listOf("press Continue❓", "tap Yes❔", "open Calculator❓", "open Calculator❔️"))
            assertNull(s, read(s))
    }

    @Test fun `an uncertain control keeps the whole request together`() {
        for (s in listOf("go home then resume?", "resume then go home?", "resume? then go home",
                "go home then press Continue❔", "open Calculator❓ then go home")) {
            assertNull(s, read(s))
            assertEquals(s, listOf(s), Reflexes.split(s, apps))
        }
        assertEquals(listOf("go home", "resume"), Reflexes.split("go home then resume", apps))
    }

    @Test fun `clear actions and informational questions keep their meaning`() {
        for (s in listOf("resume", "resume music", "Could you resume?"))
            assertEquals(s, "play", (read(s) as Move.Do).steps.single().string("act"))
        assertEquals(Move.Stop, read("stop？"))
        assertEquals(Move.Undo, read("undo"))
        assertEquals("battery", (read("battery?") as Move.Do).steps.single().string("act"))
        assertEquals("https://www.google.com/search?q=what%E2%9D%93",
            (read("search for \"what❓\"") as Move.Do).steps.single().string("url"))
    }

    @Test fun `a telephone number said with spaces is no amount`() {
        val name = Row(1, Kind.FIELD, "First name", "Mia")
        fun which(goal: String, vararg rows: Row, value: String = "0400111222", pack: String = "com.google.android.contacts", id: Int = 2): Boolean {
            val phone = FakePhone(listOf(name) + rows, "Contacts", pack)
            val step = Step("do" to "set", "id" to id, "value" to value)
            val asks = Gate.needsField(step, phone, goal, emptyList(), false)
            assertEquals("$goal ${rows.toList()}", asks, Gate.risk(step, phone, spoken = goal) != null)
            return asks
        }
        val box = Row(2, Kind.FIELD, "Phone", "0412 345 678")
        for (goal in listOf("change Mia's number to 0400 111 222", "Change Mia’s phone number to 0400111222.", "change Mias number to 0400 111 222"))
            for (label in listOf("Phone", "Phone (Mobile)", "Mobile phone number")) assertFalse("$goal: $label", which(goal, box.copy(label = label)))
        for (goal in listOf("update Mia's mobile number to 0400 111 222", "change Mia's cell to 0400 111 222")) {
            assertFalse(goal, which(goal, box.copy(label = "Phone (Mobile)")))
            assertFalse(goal, which(goal, box, Row(3, Kind.POPUP, "Mobile")))
            // The kind that was said has to stand there.
            assertTrue(goal, which(goal, box))
            assertTrue(goal, which(goal, box, Row(3, Kind.POPUP, "Label", "Work")))
        }
        // Nobody named: the open card can be anybody's.
        for (goal in listOf("please set the phone number to 0400 111 222", "update her number to 0400 111 222", "change my number to 0400 111 222")) assertTrue(goal, which(goal, box))
        val goal = "change Mia's number to 0400 111 222"
        // Another number, another box, two boxes, somebody else's card, another app: which one is meant has to be said.
        assertTrue(which(goal, box, value = "1900555000"))
        assertTrue(which(goal, box, value = "222"))
        assertTrue(which(goal, box, id = 1))
        assertTrue(which(goal, box, box.copy(id = 3)))
        assertTrue(which("change Tom's number to 0400 111 222", box))
        assertTrue(which("change Mia's work number to 0400 111 222", box.copy(label = "Phone (Mobile)")))
        assertTrue(which(goal, box, pack = "example.shop"))
        assertTrue(which("change Mia's birthday to 0400 111 222", box))
        // Mia in the notes or in an address is not the name on the card, and not every number is a telephone's.
        for (other in listOf(Row(1, Kind.FIELD, "Notes", "Mia's brother"), Row(1, Kind.FIELD, "Email", "mia@example.org"), Row(1, Kind.FIELD, "Mother's name", "Mia"), Row(1, Kind.FIELD, "Company", "Mia")))
            assertTrue("$other", Gate.needsField(Step("do" to "set", "id" to 2, "value" to "0400111222"), FakePhone(listOf(other, box), "Contacts", "com.google.android.contacts"), goal, emptyList(), false))
        for (label in listOf("Fax number", "Customer number", "House number", "Emergency phone")) assertTrue(label, which(goal, box.copy(label = label)))
        for (value in listOf("+0400111222", "0400 111 222 call Tom", "0400111222;1900")) assertTrue(value, which(goal, box, value = value))
        assertTrue(which("change Mia's number to +61 400 111 222", box, value = "61400111222"))
        assertFalse(which("change Mia's number to +61 400 111 222", box, value = "+61 400111222"))
        assertTrue(which("change Mia's brother's number to 0400 111 222", box))
    }
}

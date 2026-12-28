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
}

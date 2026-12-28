package terp.core

import org.junit.Assert.*
import org.junit.Test

class LaunchQuestionsTest {
    private val apps = listOf(AppInfo("Calculator", "example.calculator"))
    private fun read(request: String) = Reflexes.read(request, null, apps)

    @Test fun `a question is not a local launch instruction`() {
        for (request in listOf("Open calculator?", "Open calculator？", "Open calculator؟", "Open calculator﹖",
                "Launch Calculator⁉", "Launch Calculator‽", "Switch to Calculator⁇", "Open calculator⁈",
                "Launch Calculator??", "Switch to Calculator？", "打开Calculator？", "Abre Calculator?"))
            assertNull(request, read(request))
    }

    @Test fun `splitting cannot turn a launch question into a command`() {
        for (request in listOf("Open calculator？ then go home", "Open calculator? and go home",
                "go home then open Calculator？", "Open calculator and go home?",
                "go home then\nopen Calculator﹖", "Open calculator⁉\nthen go home")) {
            assertNull(request, read(request))
            assertEquals(request, listOf(request), Reflexes.split(request, apps))
        }
    }

    @Test fun `clear and polite launches still work`() {
        val expected = Move.Do(listOf(Step("do" to "open", "app" to "Calculator")))
        for (request in listOf("Open Calculator", "Please open Calculator!", "Launch Calculator",
                "Could you open Calculator?", "Can you open Calculator？", "打开Calculator", "Abre Calculator"))
            assertEquals(request, expected, read(request))
        assertEquals(listOf("Open Calculator", "go home"), Reflexes.split("Open Calculator then go home", apps))
        assertEquals(listOf("Open Calculator", "go home"), Reflexes.split("Open Calculator then\ngo home", apps))
    }

    @Test fun `questions in search text and stop keep their meaning`() {
        assertEquals(Move.Stop, read("stop？"))
        val search = read("search for \"why?\"") as Move.Do
        assertEquals("https://www.google.com/search?q=why%3F", search.steps.single().string("url"))
        val literal = "search for \"why? then open Calculator\""
        assertEquals(listOf(literal), Reflexes.split(literal, apps))
        assertEquals("go", (read(literal) as Move.Do).steps.single().act)
    }
}

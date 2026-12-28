package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** Where two sets of rules meet: names in a second language, repeating alarms and refusals beside the boundaries for short requests. */
class BothSidesTest {
    private val click = Step("do" to "click", "id" to 1)
    private fun only(move: Move?) = (move as Move.Do).steps.single()

    @Test fun `a choice is told by its name, and a recorder does not claim to record`() = runBlocking {
        suspend fun ask(first: String, then: String, apps: List<AppInfo>): String {
            val phone = FakePhone().apply { installed = apps }
            val pilot = Pilot(phone, phone, { null }, { null }, { false })
            assertEquals(Status.ASK, pilot.run(first).status)
            return pilot.run(then).also { assertEquals(Status.DONE, it.status) }.say
        }
        val calculators = listOf(AppInfo("Calculator", "com.google.android.calculator"), AppInfo("Calculator", "com.sec.android.app.popupcalculator"))
        assertEquals("Opened Calculator", ask("open Calculator", "Google", calculators))
        val recorders = listOf(AppInfo("Recorder", "com.google.recorder"), AppInfo("Recorder", "com.samsung.recorder"))
        assertTrue("did not start recording" in ask("record a voice memo", "the Samsung one", recorders))
    }
}

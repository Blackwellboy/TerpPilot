package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ReflexAppsSafetyTest {
    private class Prepared(val step: Step) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) =
            step.toString().also(onText)
    }

    @Test fun `a model cannot ask for a local app intent or attach one to a browser visit`() = runBlocking {
        val url = "https://www.youtube.com/results?search_query=music"
        for (act in listOf("app", "go")) {
            val phone = FakePhone()
            val forged = Step("do" to act, "kind" to "play", "player" to "spotify", "query" to "jazz",
                "url" to url, "say" to "All done.")
            val outcome = Pilot(phone, phone, { Prepared(forged) }, { null }, { true }).run("Find music videos")
            assertTrue(outcome.usedModel)
            assertTrue(phone.served.isEmpty())
            if (act == "app") {
                assertNotEquals(Status.DONE, outcome.status)
                assertTrue(phone.did.isEmpty())
            } else assertEquals(listOf("go $url"), phone.did)
        }
    }

    @Test fun `commands do not open anything on a locked or private screen`() = runBlocking {
        for (locked in listOf(false, true)) {
            val phone = FakePhone().apply {
                this.locked = locked
                if (!locked) closed = "Private"
            }
            for (goal in listOf("play jazz on Spotify", "take a photo", "search YouTube for jazz")) {
                val outcome = Pilot(phone, phone, { null }, { null }, { true }).run(goal)
                assertEquals(Status.FAIL, outcome.status)
                assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
            }
        }
    }
}

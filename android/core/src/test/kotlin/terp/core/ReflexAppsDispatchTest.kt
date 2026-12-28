package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ReflexAppsDispatchTest {
    @Test fun `only a local request may dispatch to an app with no browser or brain fallback`() = runBlocking {
        for (goal in listOf("play jazz on Spotify", "play jazz through Spotify", "take a photo", "show timers", "search YouTube for jazz",
                "search Play Store for weather", "show Paris on the map")) {
            val phone = FakePhone()
            phone.onServe = { throw Trouble("Missing") }
            val outcome = Pilot(phone, phone, { error("No planner") }, { null }, { true }).run(goal)
            assertEquals(goal, "Missing", outcome.say)
            assertFalse(outcome.usedModel)
            assertTrue(phone.did.isEmpty())
            assertEquals(1, phone.served.size)
        }
    }

    @Test fun `an explicit web address stays a web visit even on an app search path`() = runBlocking {
        val phone = FakePhone()
        val url = "open.spotify.com/search/jazz"
        Pilot(phone, phone, { error("No planner") }, { null }, { true }).run("open $url")
        assertEquals(listOf("go https://$url"), phone.did)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun `a draft only opens after one stable yes`() = runBlocking {
        val goal = "draft an email to mia@example.org subject Test text Hello"
        for (decision in listOf("no", "yes", "changed")) {
            var asked = 0
            val phone = FakePhone()
            val result = Pilot(phone, phone, { null }, { null }, {
                asked++
                if (decision == "changed") phone.key++
                decision != "no"
            }).run(goal)
            assertEquals(1, asked)
            assertEquals(decision == "yes", result.status == Status.DONE)
            assertEquals(if (decision == "yes") 1 else 0, phone.served.size)
        }
    }
}

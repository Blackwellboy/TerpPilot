package terp.core

import org.junit.Assert.*
import org.junit.Test

class AppReplyTest {
    @Test fun makerRepliesNeverBecomeWebSearches() {
        for (name in listOf("Messages", "Calculator", "Contacts", "Phone")) {
            val google = AppInfo(name, "com.google.android." + name.lowercase())
            val samsung = AppInfo(name, "com.samsung.android." + name.lowercase())
            val apps = listOf(google, samsung)
            val reply = "Google $name"
            assertTrue(Reflexes.clarifyApp("open $name", apps)!!.contains(reply))
            for (current in listOf(apps, listOf(samsung), emptyList())) {
                assertNull(reply, Reflexes.read(reply, null, current))
            }
            val selected = Reflexes.read("open $reply", null, apps) as Move.Do
            assertEquals(google.pack, Words.app(selected.steps.single().string("app")!!, apps)?.pack)
        }
    }

    @Test fun explicitSearchStillWorks() {
        for ((text, query) in listOf(
            "search Google for calculator" to "calculator",
            "search for Google Calculator" to "Google+Calculator",
            "google coffee prices" to "coffee+prices",
            "google phone repair near me" to "phone+repair+near+me"
        )) {
            val step = (Reflexes.read(text, null, emptyList()) as Move.Do).steps.single()
            assertEquals("go", step.act)
            assertEquals("https://www.google.com/search?q=$query", step.string("url"))
        }
    }
}

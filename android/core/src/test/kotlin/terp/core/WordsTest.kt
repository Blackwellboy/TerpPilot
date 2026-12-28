package terp.core

import org.junit.Assert.*
import org.junit.Test

class WordsTest {
    @Test fun `word boundaries survive accents punctuation and different alphabets`() {
        assertEquals(listOf("cafe", "deja", "vu", "2"), Words.clean(" CAFÉ, de\u0301jà-vu…２"))
        assertEquals("don't he's", Words.joined("‘Don’t’ (HE'S)"))
        assertEquals("नमस्ते 한국어 中文", Words.joined("नमस्ते! 한국어 中文"))
        assertTrue(Words.clean(" ' - \t🙂").isEmpty())
    }

    @Test fun `a polite request to act is different from asking for an answer`() {
        for (goal in listOf(
            "What’s here?", "Tell me what it says", "Open Notes and read the first line", "Summarise the page",
            "Could you count the boxes?", "Are we ready?", "Is there a message", "Please explain that"
        )) assertTrue(goal, Words.wantsWords(goal))
        for (goal in listOf(
            "Could you open Maps?", "Hey Terp, can you tap Send?", "Please would you turn it off?",
            "Send the message", "Open WhatsApp", "Press checkout", "Open the reader"
        )) assertFalse(goal, Words.wantsWords(goal))
    }

    @Test fun `matching does not invent a target from a piece of another word`() {
        val rows = listOf(
            Row(1, Kind.BUTTON, "Resend code"), Row(2, Kind.BUTTON, "Sending"), Row(3, Kind.BUTTON, "Don't send"),
            Row(4, Kind.BUTTON, "Send money"), Row(5, Kind.TEXT, "Send"), Row(6, Kind.BUTTON, "Send", enabled = false),
            Row(7, Kind.FIELD, "", value = "send"), Row(8, Kind.BUTTON, "", code = "send_button"),
            Row(9, Kind.BUTTON, "", hint = "Send", secret = true)
        )
        assertTrue(Words.find("send", rows).isEmpty())
        assertTrue(Words.find("…", rows).isEmpty())
        assertEquals(listOf(rows.first()), Words.find("RESEND CODE!", rows))
        val hint = Row(10, Kind.BUTTON, "", hint = "Send")
        assertEquals(listOf(hint), Words.find("send", rows + hint))
    }

    @Test fun `an exact name wins and ties stay in screen order`() {
        val exact = listOf(Row(5, Kind.LINK, "Café"), Row(2, Kind.BUTTON, "Cafe!"))
        val qualified = listOf(Row(8, Kind.TAB, "Cafe (3 unread)"), Row(1, Kind.ROW, "Cafe, offline"))
        assertEquals(exact, Words.find("cafe", qualified + exact))
        assertEquals(qualified, Words.find("café", qualified))
        assertTrue(Words.find("caf", exact + qualified).isEmpty())
        val likes = Row(10, Kind.BUTTON, "Like 12K")
        assertEquals(listOf(likes), Words.find("like", listOf(likes)))
    }

    @Test fun `only a known status or a count can be dropped from a name`() {
        for ((said, label) in listOf(
            "save" to "Save, then publish", "next" to "Next (subscribe)", "next" to "Next (online) and pay",
            "call" to "Call 911", "account" to "Account (2)", "delete" to "Delete, 3 items"
        )) assertTrue(label, Words.find(said, listOf(Row(1, Kind.BUTTON, label))).isEmpty())
        for ((said, label) in listOf(
            "priya" to "Priya, online", "inbox" to "Inbox (2)", "messages" to "Messages 5",
            "priya" to "Priya (2 unread)", "notifications" to "Notifications, 3 new"
        )) {
            val row = Row(1, Kind.ROW, label)
            assertEquals(label, listOf(row), Words.find(said, listOf(row)))
        }
    }

    @Test fun `spoken app names may differ in spaces or punctuation`() {
        val apps = listOf("YouTube", "WhatsApp", "Spotify", "YouTube Music", "Gmail", "Maps").mapIndexed { i, label ->
            AppInfo(label, "example.app$i")
        }
        for ((said, index) in listOf(
            "you tube" to 0, "what's app" to 1, "What’s App!" to 1, "spot if I" to 2,
            "Spotify" to 2, "you tube music" to 3, "g mail" to 4, "example.app5" to 5
        )) assertEquals(said, apps[index], Words.app(said, apps))
        for (said in listOf("", " ", "you", "tube", "M ap", "Maps then stop", "Spot", "Spotty", "Mail")) {
            assertNull(said, Words.app(said, apps))
        }
    }

    @Test fun `an app is known by its name on the phone and by the one in the language of TerpPilot`() {
        val clock = AppInfo("Uhr", "com.google.android.deskclock", other = "Clock")
        val notes = AppInfo("Notes", "example.notes")
        val memos = AppInfo("Notizen", "example.memos", other = "Notes")
        val safe = AppInfo("Schlüsselbund", "example.ring", other = "Passwords")
        val apps = listOf(clock, notes, memos, safe)
        for (said in listOf("Uhr", "clock", "Google Clock", "Google Uhr")) assertEquals(said, clock, Words.app(said, apps))
        assertEquals("what stands on the phone comes first", notes, Words.app("notes", apps))
        assertEquals(memos, Words.app("Notizen", apps))
        for (said in listOf("Schlüsselbund", "Passwords", "example.ring")) assertNotNull(said, Words.vaultLine(said, apps))
        assertNull(Words.vaultLine("Uhr", apps))
    }

    @Test fun `one package can be named but two matching apps cannot be distinguished by voice`() {
        val one = AppInfo("YouTube", "example.one")
        val two = AppInfo("You Tube", "example.two")
        assertNull(Words.app("you tube", listOf(one, two)))
        assertNull(Words.app("YouTube", listOf(one, one.copy(pack = "example.three"))))
        assertEquals(two, Words.app(two.pack, listOf(one, two)))
    }

    @Test fun `a field for a phone number may set its own dashes and blanks`() {
        for ((shown, wanted) in listOf("555-0138" to "5550138", "(202) 555-0138" to "2025550138", "\u202A+49 171 1234567\u202C" to "+491711234567", "5550138" to "555 0138", "Mia" to "Mia"))
            assertTrue("$shown / $wanted", Words.stands(shown, wanted))
        // Anything else has to be the same letter for letter, and a price is no telephone number.
        for ((shown, wanted) in listOf("5550139" to "5550138", "555-013" to "5550138", "+5550138" to "5550138", "12.50" to "1250", "1,250,000" to "1250000", "1 250" to "1250", "Mia " to "Mia", "" to "5550138", "Tel 5550138" to "5550138"))
            assertFalse("$shown / $wanted", Words.stands(shown, wanted))
    }

    @Test fun `a name that only says how long a timer is is no name`() {
        for (label in listOf("33 minute timer", "33-minute timer", "Timer", "10min", "1h 30m", "ten minutes", "half an hour", "7:30 am", "Alarm")) assertTrue(label, Words.onlyTiming(label))
        for (label in listOf("", "Pasta", "pasta 10 minutes", "Tea timer", "Mia", "33 minutes until the train", "Timer für Eier")) assertFalse(label, Words.onlyTiming(label))
    }

    @Test fun `a length is told in whole words`() {
        assertEquals(listOf("6 minutes", "1 minute, 30 seconds", "1 hour, 5 minutes", "1 second", "24 hours"), listOf(360, 90, 3900, 1, 86400).map { Line.Length(it).toString() })
    }
}

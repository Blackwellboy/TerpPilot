package terp.core

import org.junit.Assert.*
import org.junit.Test

class DraftAndPlayerTest {
    private fun read(request: String) = Reflexes.read(request, null, emptyList())
    private fun app(kind: String, vararg details: Pair<String, String>) =
        Move.Do(listOf(Step("do" to "app", "kind" to kind, *details)))

    private fun draft(fields: String, subject: String, text: String) {
        val actual = read("email to a@example.org subject $fields")
        assertEquals(fields, app("email", "to" to "a@example.org", "subject" to subject, "text" to text), actual)
        val question = Gate.grave((actual as Move.Do).steps.single())!!
        assertTrue(question, question.contains("a@example.org") && question.contains(subject) && question.contains(text))
    }

    @Test fun `an unmarked second boundary cannot silently move subject words into the body`() {
        for (fields in listOf("Report body language body Hello", "Update text editor message Hello",
                "Welcome message body Hello", "Review saying hello text Greetings"))
            assertNull(fields, read("email to a@example.org subject $fields"))
        assertNull(ReflexApps.read("email to a@example.org subject Review saying hello text Thanks"))
    }

    @Test fun `explicit boundaries and quoted fields keep the intended words`() {
        draft("Report and body Hello", "Report", "Hello")
        draft("Trip body See you soon", "Trip", "See you soon")
        draft("Report, body Your message arrived", "Report", "Your message arrived")
        draft("Report and body Your message arrived", "Report", "Your message arrived")
        draft("Report body Read the message", "Report", "Read the message")
        draft("\"Report body language\" and body \"Hello\"", "Report body language", "Hello")
        draft("“Report body language” text Your message arrived", "Report body language", "Your message arrived")
        draft("Report body \"Read  the text below\"", "Report", "Read  the text below")
        draft("\"Review saying hello\" text \"Thanks\"", "Review saying hello", "Thanks")
    }

    @Test fun `an unsupported player cannot silently become a generic track search`() {
        for (request in listOf("play jazz inside Tidal", "play jazz within Tidal", "play jazz within the Tidal app"))
            assertNull(request, read(request))
    }

    @Test fun `within a supported player keeps the query and player separate`() {
        for (via in listOf("inside", "on", "within")) {
            val request = "play jazz $via YouTube Music"
            assertEquals(request, app("play", "query" to "jazz", "player" to "youtube music"), read(request))
        }
    }

    @Test fun `title words and quoted constraints remain literal`() {
        for (title in listOf("Inside Out", "Within Temptation", "One More Time by Daft Punk"))
            assertEquals(title, app("play", "query" to title, "player" to ""), read("play $title"))
        assertEquals(app("play", "query" to "Jazz within Tidal", "player" to "spotify"),
            read("play \"Jazz within Tidal\" on Spotify"))
        assertTrue(read("play jazz on Tidal") is Move.Tell)
    }

    @Test fun singleQuotedMusicTitles() {
        for (phrase in listOf("play ‘Don’t Stop Me Now’ on Spotify", "play 'Don’t Stop Me Now' on Spotify", "play “Don’t Stop Me Now” on Spotify")) {
            assertEquals(phrase, app("play", "query" to "Don’t Stop Me Now", "player" to "spotify"), read(phrase))
        }
        assertEquals(app("play", "query" to "Here and Now", "player" to "youtube music"), read("play ‘Here and Now’ on YouTube Music"))
        assertEquals(app("play", "query" to "Don't Stop", "player" to ""), read("play 'Don't Stop'"))
        assertEquals(app("play", "query" to "Blue  Moon", "player" to "spotify"), read("play  ‘Blue  Moon’  on Spotify"))
        assertEquals(app("play", "query" to "Guns N' Roses", "player" to ""), read("play Guns N' Roses"))
        assertTrue(read("play 'Blue Moon' on Tidal") is Move.Tell)
        for (bad in listOf("play ‘Blue Moon", "play 'Blue Moon’", "play ‘Blue Moon' on Spotify",
            "play 'jazz' then call Sam", "play 'jazz' 'rock'", "play ‘   ’", "play 'Jazz\u202eRock'", "play Don't Stop Me Now")) {
            assertNull(bad, read(bad))
        }
    }

    @Test fun `the words of a message in a list of chats are no command`() {
        fun refused(goal: String, name: String, kind: Kind = Kind.ROW, pack: String = "com.google.android.apps.messaging", dialog: List<String>? = null, vararg more: Row): Boolean {
            val phone = FakePhone(listOf(Row(1, kind, name)) + more, "Messages", pack).also { it.dialog = dialog }
            return Gate.ruledOut(Step("do" to "click", "id" to 1), phone, goal) != null
        }
        val chats = listOf("Mia, Please text me later, 10:42", "Mia, Did you get my message?, 2 min", "Mia Park, , You: See my message, Mon", "Unread, , Mia, , Can you reply soon, 27 Dec")
        val goals = listOf("Draft a message to Mia", "Write to Mia but don't send it", "read Mia's message but don't reply", "open Mia's chat but don't send anything")
        for (goal in goals) for (name in chats) {
            assertFalse("$goal: $name", refused(goal, name))
            assertFalse("$goal: $name", refused(goal, name, more = arrayOf(Row(2, Kind.FIELD, "Search messages"))))
            // Beside a box for a message it could be an answer that goes out at once.
            assertTrue("$goal: $name", refused(goal, name, more = arrayOf(Row(2, Kind.AREA, "Text message"))))
            assertTrue("$goal: $name", refused(goal, name, kind = Kind.BUTTON))
            assertTrue("$goal: $name", refused(goal, name, pack = "example.notes"))
            assertTrue("$goal: $name", refused(goal, name, dialog = listOf("Send it to", name)))
        }
        for (goal in goals) for (name in listOf("Reply to all", "Send message", "Mia, You: I will send the photos, Mon")) assertTrue("$goal: $name", refused(goal, name))
        assertTrue(refused("don't read my messages", "Mia, Did you get my message?, 2 min"))
        // What is no message of the one the user wants: somebody else's row, a row that does something, and a list where the same people are chosen to send to.
        for (goal in goals) for (name in listOf("Tom, Reply when you can please, 9:10", "Tom, Mia, please text her, 10:42", "Tap here to post to everyone", "Tap here to reply to everyone in the group", "Automatically forward messages to my email, Off",
            "Quick answer: text her that I am on my way", "Also post this to the general channel", "Send to Mia, Please text me, 10:42", "Reply, Mia, Please text me, 10:42", "Mia, Tap to reply with your location")) assertTrue("$goal: $name", refused(goal, name))
        for (goal in listOf("don't reply to Mia, open Tom's chat", "look at my chats but don't text anyone")) assertTrue(goal, refused(goal, chats[0]))
        for (title in listOf("Forward message to", "Share with", "Weiterleiten an")) {
            val phone = FakePhone(listOf(Row(1, Kind.ROW, chats[0])), "Messages", "com.google.android.apps.messaging").also { it.title = title }
            assertNotNull(title, Gate.ruledOut(Step("do" to "click", "id" to 1), phone, goals[0]))
        }
        assertTrue(refused(goals[0], chats[0], more = arrayOf(Row(2, Kind.TEXT, "Forward to…"))))
    }
}

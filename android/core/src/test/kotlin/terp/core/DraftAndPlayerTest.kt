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
}

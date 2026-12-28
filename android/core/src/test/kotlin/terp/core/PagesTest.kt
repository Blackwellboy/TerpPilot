package terp.core

import org.junit.Assert.*
import org.junit.Test

class PagesTest {
    private fun cut(text: String, letters: Int) = Pages.cut(text) { it.length <= letters }!!
    private val family = "👨‍👩‍👧‍👦"
    private val texts = mapOf(
        "short" to "See you at the park.",
        "lines" to "Dear Mia,\r\n\r\n  thank you.\n\n\nTom\n",
        "spaces" to "  two   gaps \t and an end   ",
        "long word" to "https://example.org/" + "a".repeat(300) + " fine",
        "emoji" to "Party $family 👍🏽 🇦🇺🇩🇪 ❤️‍🔥 1️⃣ ".repeat(20),
        "only emoji" to (family + "👍🏽" + "🇦🇺").repeat(30),
        "marks" to "e\u0301a\u0308 n\u0303".repeat(60),
        "arabic" to "مرحبا يا مريم، سنلتقي غدًا في الحديقة الساعة 5. ".repeat(10),
        "hebrew and english" to "שלום Tom, נתראה at the park \u2067מחר\u2069. ".repeat(10),
        "hindi" to "नमस्ते प्रिया, कल मिलते हैं। ".repeat(10),
        "thai" to "สวัสดีครับพรุ่งนี้เจอกันที่สวนสาธารณะ".repeat(6),
        "japanese" to "明日の五時に公園で会いましょう。".repeat(10),
        "half a sign" to "a\uD83D b \uDE00 c",
    )

    @Test fun `the pages together are the text, sign for sign`() {
        for ((name, text) in texts) for (letters in listOf(16, 25, 40, 90, 10_000)) {
            val pages = cut(text, letters)
            assertEquals("$name $letters", text, pages.joinToString(""))
            assertTrue("$name $letters", pages.all { it.isNotEmpty() && it.length <= letters })
        }
    }

    @Test fun `a draft of 5,000 letters is whole and needs few measurements`() {
        val draft = "The bus leaves at 14:05 and Priya brings tea, bread and $family. ".repeat(100).take(5000)
        var measured = 0
        val pages = Pages.cut(draft) { measured++; it.length <= 380 }!!
        assertEquals(draft, pages.joinToString(""))
        assertTrue("${pages.size}", pages.size in 14..16)
        assertTrue("$measured", measured < pages.size * 16)
    }

    @Test fun `a page ends between words`() {
        assertEquals(listOf("See you ", "at the ", "park."), cut("See you at the park.", 9))
        assertEquals(listOf("one\n", "two\n", "three"), cut("one\ntwo\nthree", 5))
        assertTrue(cut(texts.getValue("arabic"), 30).dropLast(1).all { it.last() == ' ' })
    }

    @Test fun `a word that is too long is cut between signs and no sign is ever cut`() {
        assertEquals(listOf("abcdef", "gh ij"), cut("abcdefgh ij", 6))
        for (letters in listOf(11, 12, 13, 20)) for (page in cut(texts.getValue("only emoji"), letters)) {
            assertEquals("", page.replace(family, "").replace("👍🏽", "").replace("🇦🇺", ""))
        }
        for (page in cut(texts.getValue("marks"), 16)) assertFalse(Character.getType(page.first()) == Character.NON_SPACING_MARK.toInt())
    }

    @Test fun `if one sign has no room there are no pages at all`() {
        assertNull(Pages.cut("Hello") { false })
        assertNull(Pages.cut("Hello $family") { it.length < 8 })
        assertEquals(listOf(""), Pages.cut("") { true })
    }

    @Test fun `only somebody on the last page has seen all of them`() {
        var shown = Shown(3)
        assertFalse(shown.all)
        shown = shown.next()
        assertFalse(shown.all)
        assertFalse(shown.back().next().all)
        shown = shown.next()
        assertTrue(shown.all && shown.next().all && shown.page == 2)
        assertFalse(shown.back().all)
        assertEquals(0, Shown(3).back().page)
        assertTrue(Shown(1).all)
    }
}

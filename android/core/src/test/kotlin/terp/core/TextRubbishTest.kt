package terp.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.*
import org.junit.Test
import kotlin.random.Random

class TextRubbishTest {
    private val specials = listOf(
        "", " ", "\t", "\n", "\r", "\r\n", "\u00a0", "\u2000", "\u2009", "\u202f", "\u3000",
        "\u0000", "\u0007", "\u001b", "\u007f", "\u0085", "\u00ad", "\u061c",
        "\u200b", "\u200c", "\u200d", "\u200e", "\u200f",
        "\u2028", "\u2029", "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
        "\u2060", "\u2066", "\u2067", "\u2068", "\u2069", "\ufeff",
        "\ud83d", "\ude00", "\ude00\ud83d", "\ud83d\ud83d",
        "😀", "🌱", "👍🏽", "🇺🇸", "👨‍👩‍👧", "❤️", "e\u0301", "Priya", "Tom", "Mia",
        "\"quoted\"", "\\slash\\", "{}", "[]", "Send", "Delete", "10:30"
    )

    private fun rubbish(rng: Random, parts: Int = rng.nextInt(1, 24)): String = buildString {
        repeat(parts) {
            if (rng.nextInt(4) == 0) append(rng.nextInt(0, 0x10000).toChar())
            else append(specials[rng.nextInt(specials.size)])
        }
    }

    private fun validUtf16(rng: Random, parts: Int = rng.nextInt(1, 24)): String {
        val clean = specials.filter { it.none { c -> c.isSurrogate() } || it in setOf("😀", "🌱", "👍🏽", "🇺🇸", "👨‍👩‍👧", "❤️") }
        return buildString {
            repeat(parts) { append(clean[rng.nextInt(clean.size)]) }
        }
    }

    private fun hasUnpairedSurrogate(s: String): Boolean {
        var i = 0
        while (i < s.length) {
            val c = s[i]
            if (c.isHighSurrogate()) {
                if (i + 1 >= s.length || !s[i + 1].isLowSurrogate()) return true
                i += 2
            } else if (c.isLowSurrogate()) {
                return true
            } else {
                i++
            }
        }
        return false
    }

    @Test fun `cut never crashes or exceeds the limit even on negative values or lone surrogates`() {
        val rng = Random(9101)
        val limits = listOf(Int.MIN_VALUE, -100, -1, 0, 1, 2, 3, 4, 5, 10, 48, 160, Int.MAX_VALUE)
        var slowestMs = 0L
        var cases = 0
        for (i in 0 until 2000) {
            val s = rubbish(rng)
            val n = limits[rng.nextInt(limits.size)]
            val start = System.nanoTime()
            val out = s.cut(n)
            val ms = (System.nanoTime() - start) / 1_000_000
            if (ms > slowestMs) slowestMs = ms
            cases++
            if (n <= 0) {
                assertEquals("n=$n", "", out)
            } else {
                assertTrue("length ${out.length} > $n for len=${s.length}", out.length <= n)
                if (s.length <= n) assertEquals(s, out)
                else {
                    assertTrue(out.endsWith("…"))
                    val beforeEllipsis = out.dropLast(1)
                    assertFalse("trailing high surrogate for n=$n", beforeEllipsis.lastOrNull()?.isHighSurrogate() == true)
                }
            }
        }
        for (sample in listOf("\ud83d\ud83d\ud83da", "\ud83d\ude00a", "a\ud83d\ude00b", "🇺🇸x", "👨‍👩‍👧x", "❤️x")) {
            for (n in listOf(Int.MIN_VALUE, -5, 0, 1, 2, 3, 4, 5, 6, 7)) {
                val out = sample.cut(n)
                if (n <= 0) assertEquals("", out)
                else {
                    assertTrue(out.length <= n)
                    if (sample.length > n) assertFalse(out.dropLast(1).lastOrNull()?.isHighSurrogate() == true)
                }
            }
        }
        println("TextRubbishTest cut: $cases random cases, slowest=${slowestMs}ms")
    }

    @Test fun `cut preserves valid UTF-16 pairs on clean strings`() {
        val rng = Random(9102)
        for (i in 0 until 2000) {
            val s = validUtf16(rng)
            val n = rng.nextInt(0, s.length + 3)
            val out = s.cut(n)
            assertTrue(out.length <= n)
            assertFalse("unpaired surrogate at n=$n", hasUnpairedSurrogate(out))
        }
    }

    @Test fun `flat collapses whitespace and strips invisible marks without splitting words`() {
        val rng = Random(9103)
        val forbidden = Regex("[\\r\\n\\t\\u0000-\\u0008\\u000b\\u000c\\u000e-\\u001f\\u007f-\\u009f\\u00ad\\u061c\\u200b-\\u200f\\u2028\\u2029\\u202a-\\u202e\\u2060-\\u2069\\ufeff]")
        for (i in 0 until 2000) {
            val s = rubbish(rng)
            val out = s.flat
            assertFalse("double space in $out", "  " in out)
            assertEquals("untrimmed", out.trim(), out)
            assertFalse("invisible or line break remained", forbidden.containsMatchIn(out))
        }
        assertEquals("Send", "Se\u200bnd".flat)
        assertEquals("Delete", "De\u00adlete".flat)
        assertEquals("Priya", "\u200fPri\u200eya\u202e".flat)
        assertEquals("10:30", "10\u200e:\u200e30".flat)
        assertEquals("a b c", "a\u00a0\u2028b\u3000\nc".flat)
        assertEquals("arabic", "\u061carabic".flat)
    }

    @Test fun `json always quotes safely in one line and round-trips`() {
        val rng = Random(9104)
        for (i in 0 until 2000) {
            val s = rubbish(rng)
            val encoded = s.json
            assertTrue(encoded.startsWith("\"") && encoded.endsWith("\""))
            assertFalse('\n' in encoded || '\r' in encoded)
            assertEquals(s, Json.parseToJsonElement(encoded).jsonPrimitive.content)
        }
    }

    @Test fun `capital never crashes on rubbish or lone surrogates`() {
        val rng = Random(9105)
        for (i in 0 until 2000) {
            val s = rubbish(rng)
            val out = s.capital
            if (s.isEmpty()) assertEquals("", out) else assertTrue(out.isNotEmpty())
        }
    }

    @Test fun `huge 100000-character strings stay fast across all text helpers`() {
        val huge = ("Priya\u200b \u200f😀\n" + "a".repeat(90)).repeat(1000)
        assertTrue(huge.length >= 100_000)
        val t0 = System.nanoTime()
        val f = huge.flat
        val t1 = System.nanoTime()
        val c = huge.cut(160)
        val t2 = System.nanoTime()
        val j = huge.json
        val t3 = System.nanoTime()
        val cap = huge.capital
        val t4 = System.nanoTime()
        val flatMs = (t1 - t0) / 1_000_000
        val cutMs = (t2 - t1) / 1_000_000
        val jsonMs = (t3 - t2) / 1_000_000
        val capMs = (t4 - t3) / 1_000_000
        println("TextRubbishTest 100k: flat=${flatMs}ms cut=${cutMs}ms json=${jsonMs}ms capital=${capMs}ms")
        assertTrue(c.length <= 160)
        assertTrue(f.isNotEmpty() && j.startsWith("\"") && cap.isNotEmpty())
        assertTrue("flat too slow: ${flatMs}ms", flatMs < 1000)
        assertTrue("cut too slow: ${cutMs}ms", cutMs < 200)
        assertTrue("json too slow: ${jsonMs}ms", jsonMs < 1000)
        assertTrue("capital too slow: ${capMs}ms", capMs < 500)
    }
}

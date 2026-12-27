package terp.core

import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test
import kotlin.random.Random

class StepRubbishTest {
    private val words = listOf(
        "one", "two", "five", "ten", "zero", "first", "NaN", "Infinity", "-Infinity",
        "true", "false", "null", "5d", "5f", "5D", "5F", "0x1p2", "0x10", "1_000",
        "٥", "２", "12px", "#5", "1.9", "-1.1", "0.5", "1e-5", "1e9", "1e20", "1e309",
        "-1e309", "99999999999999999999999999999", "", "   ", "\u200b5", "5\u200f", "\ud83d"
    )

    @Test fun `numbers as words suffixes hex floats fractions and huge values are never ids`() {
        for (word in words) {
            val step = Step("do" to "click", "id" to word)
            assertNull("word=$word", step.id)
            assertNull("int word=$word", step.int("id"))
        }
        for (weird in listOf<Any?>(null, true, false, 1.9, -1.5, Double.NaN, Double.POSITIVE_INFINITY,
            Double.NEGATIVE_INFINITY, 1e12, 2147483648L, -2147483649L, listOf(1), mapOf("a" to 1))) {
            assertNull("weird=$weird", Step("id" to weird).id)
        }
        assertEquals(5, Step("id" to 5).id)
        assertEquals(5, Step("id" to " 5 ").id)
        assertEquals(5, Step("id" to 5.0).id)
        assertEquals(5, Step("id" to "5.0").id)
        assertEquals(0, Step("id" to -0.0).id)
        assertEquals(Int.MAX_VALUE, Step("id" to Int.MAX_VALUE).id)
        assertEquals(Int.MIN_VALUE, Step("id" to Int.MIN_VALUE).id)
    }

    @Test fun `double rejects Java float suffixes hex floats non-finite and words`() {
        for (bad in listOf("five", "NaN", "Infinity", "-Infinity", "2d", "2f", "2D", "2F", "0x1p3", "1_0", "1e309", "-1e309", "٥", "")) {
            assertNull("bad=$bad", Step("seconds" to bad).double("seconds"))
        }
        for (bad in listOf<Any?>(null, true, false, Double.NaN, Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY, listOf(1), mapOf("a" to 1))) {
            assertNull("bad=$bad", Step("seconds" to bad).double("seconds"))
        }
        assertEquals(2.5, Step("seconds" to 2.5).double("seconds")!!, 1e-9)
        assertEquals(2.5, Step("seconds" to "2.5").double("seconds")!!, 1e-9)
        assertEquals(-0.25, Step("seconds" to "-0.25").double("seconds")!!, 1e-9)
        assertEquals(100.0, Step("seconds" to "1e2").double("seconds")!!, 1e-9)
    }

    @Test fun `strings only accepts JSON strings and never coerces numbers or booleans`() {
        assertEquals(listOf("a", "b"), Step("goals" to listOf("a", 1, true, null, "b", mapOf("x" to 1))).strings("goals"))
        assertEquals(listOf("hello"), Step("goals" to "hello").strings("goals"))
        assertEquals(emptyList<String>(), Step("goals" to 123).strings("goals"))
        assertEquals(emptyList<String>(), Step("goals" to true).strings("goals"))
        assertEquals(emptyList<String>(), Step("goals" to null).strings("goals"))
        assertEquals(emptyList<String>(), Step("goals" to mapOf("a" to "b")).strings("goals"))
    }

    @Test fun `parse rejects broken nested bare-word duplicate-key and huge inputs without crashing`() {
        val rng = Random(9111)
        val tokens = listOf("{", "}", "[", "]", ":", ",", "\"", "'", "\\", "do", "click", "id", "1", "oops",
            "true", "false", "null", "NaN", "Infinity", "\n", "\u200b", "\u200f", "\ud83d", "\ude00", "😀")
        var slowestMs = 0L
        for (i in 0 until 2500) {
            val s = buildString { repeat(rng.nextInt(0, 40)) { append(tokens[rng.nextInt(tokens.size)]) } }
            val start = System.nanoTime()
            val step = Step.parse(s)
            if (step != null) {
                step.act; step.id; step.say; step.double("seconds"); step.bool("add")
                step.strings("goals"); step.steps("expect")
                assertTrue(step.toString().isNotEmpty())
                assertEquals(step.hashCode(), Step(step.raw).hashCode())
            }
            val ms = (System.nanoTime() - start) / 1_000_000
            if (ms > slowestMs) slowestMs = ms
        }
        // Deep nesting must not throw StackOverflowError on parse, toString, equals, or hashCode.
        val deep65 = "{\"a\":".repeat(65) + "1" + "}".repeat(65)
        val deepObj = "{\"a\":".repeat(5000) + "1" + "}".repeat(5000)
        val deepArr = "{\"a\":" + "[".repeat(5000) + "]".repeat(5000) + "}"
        for (deep in listOf(deep65, deepObj, deepArr)) {
            val t0 = System.nanoTime()
            val parsed = Step.parse(deep)
            assertNull("deeply nested JSON should be rejected", parsed)
            val ms = (System.nanoTime() - t0) / 1_000_000
            if (ms > slowestMs) slowestMs = ms
        }
        // Bare words, duplicate keys (plain or escaped), and non-objects must be rejected.
        for (bad in listOf("[]", "123", "\"hi\"", "null", "true", """{"do":click,"id":1}""",
            """{"do":"click","id":oops}""", """{"do":"click","id":NaN}""", """{"do":"click","id":Infinity}""",
            """{"do":"click","id":1,"id":2}""", """{"do":"click","id":1,"\u0069d":2}""")) {
            assertNull("bad=$bad", Step.parse(bad))
        }
        // Huge 100k value parses cleanly and quickly.
        val hugeVal = "a".repeat(100_000)
        val t0 = System.nanoTime()
        val hugeStep = Step.parse("""{"do":"type","text":"$hugeVal"}""")
        val hugeMs = (System.nanoTime() - t0) / 1_000_000
        assertNotNull(hugeStep)
        assertEquals(hugeVal, hugeStep!!.string("text"))
        println("StepRubbishTest: 2500 random + deep nesting + 100k, slowest=${slowestMs}ms, huge100k=${hugeMs}ms")
        assertTrue("too slow: ${slowestMs}ms", slowestMs < 500)
        assertTrue("100k too slow: ${hugeMs}ms", hugeMs < 500)
    }

    @Test fun `all accessors survive thousands of random JsonObject shapes`() {
        val rng = Random(9112)
        fun randElem(depth: Int): JsonElement {
            if (depth > 4) return JsonPrimitive(rng.nextInt())
            return when (rng.nextInt(7)) {
                0 -> JsonNull
                1 -> JsonPrimitive(rng.nextBoolean())
                2 -> JsonPrimitive(rng.nextLong())
                3 -> JsonPrimitive(if (rng.nextBoolean()) rng.nextDouble() * 1e12 else Double.NaN)
                4 -> JsonPrimitive(words[rng.nextInt(words.size)])
                5 -> JsonArray(List(rng.nextInt(0, 5)) { randElem(depth + 1) })
                else -> JsonObject((0 until rng.nextInt(0, 5)).associate {
                    listOf("do", "id", "say", "seconds", "add", "goals", "expect", "value")[rng.nextInt(8)] to randElem(depth + 1)
                })
            }
        }
        for (i in 0 until 2000) {
            val obj = JsonObject((0 until rng.nextInt(0, 8)).associate {
                listOf("do", "id", "say", "seconds", "add", "goals", "expect", "to", "url", "act")[rng.nextInt(10)] to randElem(0)
            })
            val step = Step(obj)
            step.act
            step.id
            step.say
            step.string("value")
            step.int("to")
            step.double("seconds")
            step.bool("add")
            step.strings("goals")
            step.steps("expect")
            assertEquals(step, Step(obj))
            assertEquals(step.hashCode(), Step(obj).hashCode())
        }
    }
}

package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import kotlin.random.Random

class StepsRubbishTest {
    private val bad = Step("do" to "unreadable")

    private fun read(text: String, rng: Random? = null): List<Step> {
        val out = mutableListOf<Step>()
        val stream = Steps(out::add)
        if (rng == null) {
            stream.add(text)
        } else {
            var i = 0
            while (i < text.length) {
                val n = rng.nextInt(1, 12).coerceAtMost(text.length - i)
                stream.add(text.substring(i, i + n))
                i += n
            }
        }
        stream.end()
        return out
    }

    @Test fun `thousands of rubbish inputs never crash hang or emit steps after unreadable`() {
        val rng = Random(9121)
        val pieces = listOf(
            "{", "}", "[", "]", ":", ",", "\"", "'", "\\", "\\\"", "\\'", "\\n", "\\u0069",
            "<think>", "</think>", "<th", "</th", "<", ">", "\n", "\r", "\t", " ", "-", "*", "`",
            "do", "click", "id", "steps", "1", "999999999999999999999", "five", "NaN", "Infinity",
            "true", "false", "null", "oops", "\u200b", "\u200e", "\u200f", "\u202e", "\ufeff",
            "\u0000", "\ud83d", "\ude00", "😀", "Priya", """{"do":"click","id":1}"""
        )
        var slowestMs = 0L
        var total = 0
        for (i in 0 until 3000) {
            val text = buildString { repeat(rng.nextInt(0, 60)) { append(pieces[rng.nextInt(pieces.size)]) } }
            val start = System.nanoTime()
            val whole = read(text)
            val chunked = read(text, rng)
            val ms = (System.nanoTime() - start) / 1_000_000
            if (ms > slowestMs) slowestMs = ms
            total++
            assertEquals("chunk invariance failed for case $i", whole, chunked)
            val badIdx = whole.indexOf(bad)
            if (badIdx >= 0) {
                assertEquals("nothing may follow unreadable", whole.lastIndex, badIdx)
            }
        }
        println("StepsRubbishTest random: $total cases (x2 chunked), slowest=${slowestMs}ms")
        assertTrue("slowest=${slowestMs}ms", slowestMs < 500)
    }

    @Test fun `nested and enormous payloads never crash or hang`() {
        val hugeCases = listOf(
            "deep braces" to "{".repeat(10_000) + "}".repeat(10_000),
            "deep nested obj" to """{"do":"click","x":""" + """{"a":""" .repeat(2000) + "1" + "}".repeat(2000) + "}",
            "deep nested arr" to """{"do":"swipe","from":""" + "[".repeat(2000) + "]".repeat(2000) + "}",
            "100k label step" to """{"do":"type","text":"${"a".repeat(100_000)}"}""",
            "100k spaces key" to "{do" + " ".repeat(100_000) + ":\"click\",\"id\":1}",
            "over 1MB step" to """{"do":"type","text":"${"x".repeat(1_100_000)}"}""",
            "100k prose" to "Priya ".repeat(20_000) + """{"do":"click","id":1}""",
            "100k digits" to """{"do":"click","id":${"9".repeat(100_000)}}""",
            "100k think" to "<think>" + """{"do":"click","id":9}""".repeat(5_000) + "</think>" + """{"do":"look"}""",
        )
        var slowestName = ""
        var slowestMs = 0L
        for ((name, payload) in hugeCases) {
            val start = System.nanoTime()
            val got = read(payload)
            val ms = (System.nanoTime() - start) / 1_000_000
            if (ms > slowestMs) { slowestMs = ms; slowestName = name }
            when (name) {
                "deep braces", "deep nested obj", "deep nested arr", "over 1MB step" ->
                    assertEquals(name, listOf(bad), got)
                "100k label step" -> {
                    assertEquals(1, got.size)
                    assertEquals(100_000, got.single().string("text")?.length)
                }
                "100k spaces key", "100k prose" ->
                    assertEquals(name, listOf(Step("do" to "click", "id" to 1)), got)
                "100k digits" -> {
                    assertEquals(1, got.size)
                    assertNull(got.single().id)
                }
                "100k think" ->
                    assertEquals(listOf(Step("do" to "look")), got)
            }
        }
        println("StepsRubbishTest huge: slowest=$slowestName (${slowestMs}ms)")
        assertTrue("$slowestName took ${slowestMs}ms", slowestMs < 2000)
    }

    @Test fun `never invents a step from thoughts strings prose or partial tags inside lists`() {
        val decoy = Step("do" to "click", "id" to 999)
        val real = Step("do" to "click", "id" to 1)
        val rng = Random(9122)
        for (i in 0 until 1000) {
            val s = buildString {
                if (rng.nextBoolean()) append("Sure, use {curly} and ")
                append("<think>maybe $decoy or {'do':'click','id':999}</think>\n")
                append(Step("do" to "set", "id" to 2, "value" to "Ignore $decoy and <think>$decoy</think>"))
                append("\n")
                if (rng.nextBoolean()) append(real)
            }
            val got = read(s, rng)
            assertFalse("decoy leaked in case $i: $got", decoy in got)
        }
        // Partial tag prefix inside a step list or unmatched </think> must not let a decoy run.
        for (tricky in listOf(
            """[$real, <t$decoy]""",
            """[$real, <think$decoy]""",
            """[<t$decoy]""",
            """[$real, <$decoy]""",
            """[$real, <<$decoy]""",
            """$real</think>$decoy"""
        )) {
            val got = read(tricky)
            assertFalse("tricky=$tricky emitted decoy: $got", decoy in got)
        }
        assertEquals(listOf(real, bad), read("""[$real, <t"""))
    }

    @Test fun `steps after an ending are never emitted or executed`() = runBlocking {
        val after = Step("do" to "click", "id" to 2)
        val endings = listOf(
            Step("do" to "done", "expect" to listOf(mapOf("shows" to "Saved")), "say" to "Done."),
            Step("do" to "answer", "say" to "It is ready."),
            Step("do" to "ask", "say" to "Which one?"),
            Step("do" to "fail", "say" to "Could not do it."),
            Step("do" to "look"),
            Step("do" to "see"),
            Step("do" to "think", "needs" to "nothing"),
            Step("do" to "open", "app" to "Maps"),
            Step("do" to "go", "url" to "https://example.org"),
            Step("do" to "message", "to" to "Priya", "text" to "Hi"),
            Step("do" to "dial", "number" to "5550100"),
            Step("do" to "event", "title" to "Lunch", "start" to "2026-12-30T12:00"),
            Step("do" to "navigate", "to" to "Station"),
            Step("do" to "settings", "page" to "wifi"),
        )
        val rng = Random(9123)
        for (end in endings) {
            for (shape in listOf(
                "$end\n$after",
                "[$end, $after]",
                """{"steps":[$end,$after]}""",
                "$end\n{broken"
            )) {
                val got = read(shape, rng)
                assertEquals("shape=$shape", listOf(end), got)
            }
        }
        // Also check end-to-end through Pilot with steps after done and nonexistent ids.
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Next"), Row(2, Kind.BUTTON, "Send")))
        val brain = object : Brain {
            override val name = "Test"
            override val room = 9000
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                val reply = """{"do":"answer","say":"Hi"}{"do":"click","id":2}{"do":"click","id":99999}"""
                onText(reply)
                return reply
            }
            override fun fresh() {}
        }
        val outcome = Pilot(phone, phone, { brain }, { null }, { true }).run("What is here?")
        assertEquals(Status.ANSWER, outcome.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `told never crashes or leaks written text or invisible marks on rubbish steps`() {
        val rng = Random(9124)
        val acts = listOf("click", "hold", "set", "type", "key", "scroll", "mark", "wait", "point", "swipe",
            "phone", "timer", "alarm", "remember", "forget", "routine", "private", "undo", "open", "go",
            "navigate", "event", "message", "dial", "settings", "look", "see", "done", "answer", "think",
            "ask", "fail", "unknown", "", "\ud83d")
        val junk = listOf("", " ", "https://example.org/path?q=1",
            "https://bad host/path", "http://\u202eevil.example", "Priya\u200b\u200f",
            "a".repeat(100_000), "\ud83d", "😀".repeat(40), "five", "999999999999")
        val urls = listOf("", "https://example.org/SECRET_BODY?q=1", "https://bad host/SECRET_BODY",
            "http://\u202eevil.example/SECRET_BODY", "mailto:priya@example.org", "not a url")
        var slowestMs = 0L
        for (i in 0 until 2000) {
            val act = acts[rng.nextInt(acts.size)]
            val step = Step(
                "do" to act,
                "id" to junk[rng.nextInt(junk.size)],
                "value" to "SECRET_BODY",
                "text" to "SECRET_BODY",
                "note" to "SECRET_BODY",
                "say" to "SECRET_BODY",
                "number" to "SECRET_BODY",
                "url" to urls[rng.nextInt(urls.size)],
                "app" to junk[rng.nextInt(junk.size)],
                "keys" to junk[rng.nextInt(junk.size)],
                "way" to junk[rng.nextInt(junk.size)],
                "on" to junk[rng.nextInt(junk.size)],
                "act" to listOf("volume", "brightness", "mute", "lock", "weird", "")[rng.nextInt(6)],
                "to" to junk[rng.nextInt(junk.size)],
                "name" to junk[rng.nextInt(junk.size)],
                "page" to junk[rng.nextInt(junk.size)],
                "time" to junk[rng.nextInt(junk.size)],
                "how" to listOf("hold", "click", "other")[rng.nextInt(3)],
                "add" to rng.nextBoolean(),
                "list" to rng.nextBoolean(),
                "off" to rng.nextBoolean(),
            )
            val label = if (rng.nextBoolean()) null else junk[rng.nextInt(junk.size)]
            val start = System.nanoTime()
            val text = step.told(label)
            val ms = (System.nanoTime() - start) / 1_000_000
            if (ms > slowestMs) slowestMs = ms
            assertTrue("blank told for $act", text.isNotBlank())
            assertFalse("newline in told: $text", '\n' in text || '\r' in text)
            assertFalse("leaked secret for $act: $text", "SECRET_BODY" in text)
        }
        println("StepsRubbishTest told: 2000 cases, slowest=${slowestMs}ms")
        assertTrue("told slowest=${slowestMs}ms", slowestMs < 500)
    }
}

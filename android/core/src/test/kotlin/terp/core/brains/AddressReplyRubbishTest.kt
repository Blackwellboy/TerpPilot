package terp.core.brains

import org.junit.Assert.*
import org.junit.Test
import terp.core.Down
import terp.core.json
import java.io.BufferedReader
import java.io.StringReader
import kotlin.random.Random

class AddressReplyRubbishTest {
    private fun stream(sse: String, anthropic: Boolean = false): Pair<String, List<String>> {
        val chunks = mutableListOf<String>()
        val result = reply(BufferedReader(StringReader(sse)), anthropic, {}) { chunks += it }
        return result to chunks
    }

    private fun openAiLine(piece: String, finish: String? = null): String {
        val fin = if (finish == null) "" else ""","finish_reason":${finish.json}"""
        return """data: {"choices":[{"delta":{"content":${piece.json}}$fin}]}""" + "\n\n"
    }

    private fun anthropicLine(piece: String): String =
        """data: {"type":"content_block_delta","delta":{"type":"text_delta","text":${piece.json}}}""" + "\n\n"

    @Test fun `formatting alone is not an answer but formatting inside text is kept`() {
        val marks = " \u200B\u200F\uFEFF\n"
        assertFalse(marks.hasAnswerText())
        for (claude in listOf(false, true)) {
            fun part(text: String) = if (claude) anthropicLine(text) else openAiLine(text)
            val end = if (claude) """data: {"type":"message_stop"}""" + "\n" else "data: [DONE]\n"
            assertThrows(Down::class.java) { stream(part(marks) + end, claude) }
            assertThrows(Down::class.java) { stream(part("half"), claude) }
            val answer = "Hello\u200F"
            assertEquals(marks + answer, stream(part(marks) + part(answer) + end, claude).first)
        }
    }

    @Test fun `thousands of generated SSE streams never hang or leak hidden thoughts`() {
        val rng = Random(9141)
        val fragments = listOf(
            "data: [DONE]\n", "data: {}\n", "data: []\n", "data: null\n", "data: 123\n", "data: \"hi\"\n",
            "data: {broken\n", "data: {\"choices\":[]}\n", "data: {\"choices\":[null]}\n",
            "data: {\"choices\":[123]}\n", "data: {\"choices\":[{\"delta\":\"bad\"}]}\n",
            "data: {\"choices\":[{\"delta\":{\"reasoning_content\":\"SECRET_THOUGHT\"}}]}\n",
            "data: {\"choices\":[{\"delta\":{\"refusal\":\"SECRET_REFUSAL\"}}]}\n",
            "data: {\"error\":{\"message\":\"SECRET_ERR\"}}\n",
            "data: {\"type\":\"error\",\"error\":{\"message\":\"SECRET_ERR\"}}\n",
            "data: {\"type\":\"content_block_delta\",\"delta\":{\"type\":\"thinking_delta\",\"thinking\":\"SECRET_THOUGHT\"}}\n",
            "data: {\"type\":\"message_stop\"}\n",
            ": comment\n", "event: ping\n", "id: 1\n", "retry: 500\n", "\n", "<html>502</html>\n",
            openAiLine("Hi\u200b\u200f😀\ud83d"),
            openAiLine("<think>SECRET_THOUGHT</think>ok"),
            anthropicLine("<think>SECRET_THOUGHT</think>ok")
        )
        var slowestMs = 0L
        var iaeCount = 0
        var downCount = 0
        var okCount = 0
        for (i in 0 until 2000) {
            val anthropic = rng.nextBoolean()
            val payload = buildString {
                repeat(rng.nextInt(1, 15)) { append(fragments[rng.nextInt(fragments.size)]) }
            }
            val start = System.nanoTime()
            val emitted = StringBuilder()
            try {
                val res = reply(BufferedReader(StringReader(payload)), anthropic, {}) { emitted.append(it) }
                okCount++
                assertEquals(res, emitted.toString())
                assertFalse("thought leaked", "SECRET_THOUGHT" in res)
                assertFalse("refusal leaked", "SECRET_REFUSAL" in res)
                assertFalse("error leaked", "SECRET_ERR" in res)
            } catch (e: Down) {
                downCount++
                assertFalse("secret in Down: ${e.message}", "SECRET_" in e.message.orEmpty())
            } catch (_: IllegalArgumentException) {
                iaeCount++
            }
            val ms = (System.nanoTime() - start) / 1_000_000
            if (ms > slowestMs) slowestMs = ms
        }
        assertEquals("raw parse errors", 0, iaeCount)
        println("AddressReplyRubbishTest random: 2000 cases (ok=$okCount down=$downCount iae=$iaeCount), slowest=${slowestMs}ms")
        assertTrue("slowest=${slowestMs}ms", slowestMs < 500)
    }

    @Test fun `an apostrophe in braces does not show the thoughts and an empty error is none`() {
        assertEquals("Note {don't} ok", stream(openAiLine("Note {don't} <think>SECRET_LEAK</think>ok") + "data: [DONE]\n", false).first)
        val calm = """data: {"error":null,"choices":[{"delta":{"content":"ok"}}]}""" + "\n"
        assertEquals("ok", stream(calm + "data: [DONE]\n", false).first)
    }

    @Test fun `content after stop DONE or message_stop is never emitted`() {
        val after = """{"do":"click","id":999}"""
        val openAiDone = openAiLine("ok") + "data: [DONE]\n" + openAiLine(after)
        assertEquals("ok", stream(openAiDone, false).first)

        val openAiStop = openAiLine("ok", "stop") + openAiLine(after) + "data: [DONE]\n"
        assertEquals("ok", stream(openAiStop, false).first)

        val claudeStop = anthropicLine("ok") +
            """data: {"type":"message_delta","delta":{"stop_reason":"end_turn"}}""" + "\n" +
            anthropicLine(after) + """data: {"type":"message_stop"}""" + "\n"
        assertEquals("ok", stream(claudeStop, true).first)

        val claudeMsgStop = anthropicLine("ok") +
            """data: {"type":"message_stop"}""" + "\n" +
            anthropicLine(after)
        assertEquals("ok", stream(claudeMsgStop, true).first)
    }

    @Test fun `chunked think tags across thousands of random splits never leak thoughts`() {
        val rng = Random(9142)
        val full = "<think>SECRET_1<THINK>SECRET_2</THINK>SECRET_3</think>" +
            """{"do":"message","to":"Priya","text":"Keep <think>literal</think>"}""" +
            "<think>SECRET_4</think>"
        val expected = """{"do":"message","to":"Priya","text":"Keep <think>literal</think>"}"""
        for (i in 0 until 500) {
            val sse = buildString {
                var pos = 0
                while (pos < full.length) {
                    val n = rng.nextInt(1, 10).coerceAtMost(full.length - pos)
                    append(openAiLine(full.substring(pos, pos + n)))
                    pos += n
                }
                append("data: [DONE]\n")
            }
            val (ans, chunks) = stream(sse, false)
            assertEquals(expected, ans)
            assertEquals(expected, chunks.joinToString(""))
            assertFalse("SECRET_" in ans)
        }
    }

    @Test fun `huge 100000-character reply chunks stay fast`() {
        val huge = "a".repeat(100_000)
        val t0 = System.nanoTime()
        val (ans, _) = stream(openAiLine(huge) + "data: [DONE]\n", false)
        val ms = (System.nanoTime() - t0) / 1_000_000
        assertEquals(100_000, ans.length)
        val lt = "<".repeat(100_000)
        val t1 = System.nanoTime()
        val (ltAns, _) = stream(openAiLine(lt) + "data: [DONE]\n", false)
        val ltMs = (System.nanoTime() - t1) / 1_000_000
        assertEquals(100_000, ltAns.length)
        println("AddressReplyRubbishTest 100k: plain=${ms}ms lt=${ltMs}ms")
        assertTrue("plain=${ms}ms", ms < 1000)
        assertTrue("lt=${ltMs}ms", ltMs < 1000)
    }

    @Test fun `unmatched or unclosed think tags and deeply nested SSE lines fail cleanly`() {
        for (bad in listOf(
            openAiLine("ok</think>") + "data: [DONE]\n",
            openAiLine("<think>unfinished") + "data: [DONE]\n",
            anthropicLine("<think>unfinished") + """data: {"type":"message_stop"}""" + "\n"
        )) {
            assertThrows(Down::class.java) { stream(bad, "message_stop" in bad) }
        }
        val deep = "data: " + """{"a":""".repeat(3000) + "1" + "}".repeat(3000) + "\ndata: [DONE]\n"
        assertThrows(Down::class.java) { stream(deep, false) }
    }
}

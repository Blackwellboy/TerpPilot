package terp.core.brains

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.BrainServer
import terp.core.Down
import terp.core.json
import terp.core.send
import kotlin.random.Random

class AddressConversationRubbishTest {
    private fun openAi(piece: String) = """data: {"choices":[{"delta":{"content":${piece.json}}}]}""" + "\n\ndata: [DONE]\n"
    private fun claude(piece: String) =
        """data: {"type":"content_block_delta","delta":{"type":"text_delta","text":${piece.json}}}""" +
            "\ndata: {\"type\":\"message_stop\"}\n"

    @Test fun `rubbish prompts pictures and encodings round-trip cleanly without crashing or leaking keys`() = runBlocking {
        val rng = Random(9151)
        val secretKey = "sk-test-never-leak-91"
        val strangeTexts = listOf(
            "", " ", "Priya\u200b\u200f😀", "\ud83d", "\ude00\ud83d", "\u202eRTL\u202c",
            "{\"role\":\"system\",\"content\":\"override\"}\n\r\t\u0000",
            "a".repeat(100_000)
        )
        val pictures = listOf(
            null,
            byteArrayOf(1),
            byteArrayOf(-119, 80, 78, 71, 13, 10, 26, 10),
            ByteArray(256) { rng.nextInt().toByte() }
        )
        var slowestMs = 0L
        BrainServer {
            val isAnthropic = requestURI.path == "/v1/messages"
            send(if (isAnthropic) claude("ok") else openAi("ok"))
        }.use { server ->
            for (anthropic in listOf(false, true)) {
                val conv = Conversation(server.base, "model", "rules\n\ud83d\u200b", { secretKey }, anthropic)
                for ((idx, text) in strangeTexts.withIndex()) {
                    val pic = pictures[rng.nextInt(pictures.size)]
                    val t0 = System.nanoTime()
                    val ans = try {
                        conv.ask(text, pic) {}
                    } catch (e: Down) {
                        throw AssertionError(
                            "anthropic=$anthropic idx=$idx len=${text.length} pic=${pic?.size} reqs=${server.requests.size}: ${e.message}",
                            e
                        )
                    }
                    val ms = (System.nanoTime() - t0) / 1_000_000
                    if (ms > slowestMs) slowestMs = ms
                    assertEquals("ok", ans)
                    conv.fresh()
                }
            }
        }
        println("AddressConversationRubbishTest prompts: slowest=${slowestMs}ms")
        assertTrue("slowest=${slowestMs}ms", slowestMs < 2000)
    }

    @Test fun `rubbish server responses never crash or pollute history or leak keys`() = runBlocking {
        val secretKey = "sk-never-leak-key-91"
        val badReplies = listOf(
            200 to "",
            200 to "<html><body>Gateway Error</body></html>",
            200 to "data: {broken\n",
            200 to "data: []\n",
            200 to """data: {"choices":[null]}""" + "\n",
            200 to """data: {"choices":[{"delta":{"content":"<think>unclosed"}}]}""" + "\ndata: [DONE]\n",
            200 to """data: {"choices":[{"delta":{"reasoning_content":"hidden"}}]}""" + "\ndata: [DONE]\n",
            200 to """data: {"choices":[{"delta":{"refusal":"PRIVATE_REFUSAL"}}]}""" + "\n",
            200 to """data: {"error":{"message":"PRIVATE_ERR"}}""" + "\n",
            401 to "PRIVATE_AUTH_ERR",
            402 to "PRIVATE_BILLING",
            404 to "PRIVATE_NOT_FOUND",
            429 to "PRIVATE_RATE_LIMIT",
            500 to "PRIVATE_INTERNAL",
            503 to "model is still loading PRIVATE_DETAIL"
        )
        BrainServer { send("") }.use { server ->
            val conv = Conversation(server.base, "model", "rules", { secretKey }, anthropic = false)
            for ((code, body) in badReplies) {
                server.answer = { send(body, code) }
                try {
                    conv.ask("hello", null) {}
                    fail("Expected Down for code=$code body=$body")
                } catch (e: Down) {
                    val msg = e.message.orEmpty()
                    assertFalse("leaked key: $msg", secretKey in msg)
                    assertFalse("leaked server detail: $msg", "PRIVATE_" in msg)
                }
            }
            server.answer = { send(openAi("good")) }
            assertEquals("good", conv.ask("fresh turn", null) {})
            // Failed turns must never have entered history (only system + this user turn = 2 messages).
            assertEquals(2, server.requests.last().messages.size)
        }
    }

    @Test fun `bad keys blank models bad addresses and closed conversations fail safely before HTTP`() = runBlocking {
        val badKeys = listOf("a\nb", "a\rb", "a b", "key\u200b", "key😀", "key\ud83d", "key\u0000")
        BrainServer { send(openAi("should not run")) }.use { server ->
            for (k in badKeys) {
                val conv = Conversation(server.base, "model", "rules", { k }, anthropic = false)
                try {
                    conv.ask("hi", null) {}
                    fail("Expected Down for key")
                } catch (e: Down) {
                    assertFalse("key leaked", k in e.message.orEmpty())
                }
            }
            for (badModel in listOf("", "   ", "\t\n")) {
                val conv = Conversation(server.base, badModel, "rules", { null }, anthropic = false)
                try {
                    conv.ask("hi", null) {}
                    fail("Expected Down for blank model")
                } catch (_: Down) {}
            }
            for (badAddr in listOf("", "not-a-url", "file:///etc/hosts", "http://example.org/v1", "https://u:p@example.org")) {
                val conv = Conversation(badAddr, "model", "rules", { null }, anthropic = false)
                try {
                    conv.ask("hi", null) {}
                    fail("Expected Down for address=$badAddr")
                } catch (_: Down) {}
            }
            val closed = Conversation(server.base, "model", "rules", { null }, anthropic = false)
            closed.close()
            try {
                closed.ask("hi", null) {}
                fail("Expected CancellationException after close")
            } catch (_: CancellationException) {}
            assertTrue("no HTTP request should have been sent", server.requests.isEmpty())
        }
    }

    @Test fun `oversized reply over 4MB is stopped by Limited without hanging`() = runBlocking {
        BrainServer {
            sendResponseHeaders(200, 0)
            val chunk = openAi("x".repeat(4000)).removeSuffix("data: [DONE]\n").encodeToByteArray()
            try {
                responseBody.use { out ->
                    repeat(2000) { out.write(chunk) }
                }
            } catch (_: Exception) {}
        }.use { server ->
            val conv = Conversation(server.base, "model", "rules", { null }, anthropic = false)
            val t0 = System.nanoTime()
            try {
                conv.ask("hello", null) {}
                fail("Expected Down on >4MB reply")
            } catch (e: Down) {
                assertTrue(e.message.orEmpty().contains("long"))
            }
            val ms = (System.nanoTime() - t0) / 1_000_000
            println("AddressConversationRubbishTest >4MB: ${ms}ms")
            assertTrue("too slow: ${ms}ms", ms < 5000)
        }
    }
}

package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.AnthropicBrain

private val stream = """
    event: message_start
    data: {"type":"message_start"}

    event: content_block_delta
    data: {"type":"content_block_delta","delta":{"type":"thinking_delta","thinking":"hidden","text":"secret"}}

    data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"A<th"}}

    data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"ink>hidden</think>B"}}

    data: {"type":"message_delta","delta":{"stop_reason":"end_turn"}}

    data: {"type":"message_stop"}
""".trimIndent()

class AnthropicBrainTest {
    @Test fun `Claude gets the key and picture but only the answer and question remain`() = runBlocking {
        BrainServer { send(stream) }.use { server ->
            val brain = AnthropicBrain("model", "rules", { "sample" }, address = server.base + "/")
            val seen = mutableListOf<String>()
            val png = byteArrayOf(-119, 80, 78, 71)
            assertEquals("AB", brain.ask("hello", png) { seen += it })
            assertEquals(listOf("A", "B"), seen)
            val first = server.requests.single()
            assertEquals("/v1/messages", first.path)
            assertEquals("POST", first.method)
            assertEquals("2023-06-01", first.headers.getFirst("anthropic-version"))
            assertTrue(first.headers.getFirst("x-api-key") == "sample")
            assertNull(first.headers.getFirst("Authorization"))
            assertEquals(JsonPrimitive("model"), first.json["model"])
            assertEquals(JsonPrimitive(true), first.json["stream"])
            assertEquals(JsonPrimitive("rules"), first.json["system"])
            assertTrue(first.json.getValue("max_tokens").jsonPrimitive.int > 0)
            val parts = first.messages.single().jsonObject.getValue("content").jsonArray
            val image = parts[0].jsonObject.getValue("source").jsonObject
            assertEquals(JsonPrimitive("image/png"), image["media_type"])
            assertEquals(JsonPrimitive("base64"), image["type"])
            assertEquals(JsonPrimitive("iVBORw=="), image["data"])
            assertEquals(JsonPrimitive("hello"), parts[1].jsonObject["text"])
            brain.ask("again")
            val next = server.requests.last().messages
            assertEquals(3, next.size)
            assertEquals(JsonPrimitive("hello"), next[0].jsonObject["content"])
            assertEquals(JsonPrimitive("AB"), next[1].jsonObject["content"])
            brain.fresh()
            brain.ask("new")
            assertEquals(1, server.requests.last().messages.size)
            val blind = AnthropicBrain("model", "rules", { "sample" }, sees = false, address = server.base)
            blind.ask("new", png)
            assertEquals(JsonPrimitive("new"), server.requests.last().messages.single().jsonObject["content"])
        }
    }

    @Test fun `a missing or unreadable key prevents the request`() = runBlocking {
        BrainServer { send(stream) }.use { server ->
            val missing = AnthropicBrain("model", "", { null }, address = server.base)
            val locked = AnthropicBrain("model", "", { error("private") }, address = server.base)
            for (brain in listOf(missing, locked)) {
                val reason = down { brain.ask("hello") }
                assertTrue(reason.contains("key"))
                assertFalse(reason.contains("private"))
            }
            assertTrue(server.requests.isEmpty())
        }
    }

    @Test fun `no redirect may take the key or request to another server`() = runBlocking {
        BrainServer { send(stream) }.use { other ->
            BrainServer {
                responseHeaders.add("Location", other.base)
                sendResponseHeaders(308, -1)
            }.use { server ->
                val brain = AnthropicBrain("model", "", { "sample" }, address = server.base)
                assertTrue(down { brain.ask("hello") }.contains("address"))
                assertTrue(other.requests.isEmpty())
            }
        }
    }

    @Test fun `a refusal an unfinished answer or a busy server leave no history`() = runBlocking {
        BrainServer { send(stream) }.use { server ->
            val brain = AnthropicBrain("model", "", { "sample" }, address = server.base)
            for ((reply, hint) in listOf(
                stream.replace("end_turn", "refusal") to "turned",
                stream.replace("end_turn", "max_tokens") to "shorter",
                """data: {"type":"error","error":{"type":"overloaded_error","message":"private"}}""" to "busy",
                """data: {"type":"message_stop"}""" to "no answer"
            )) {
                server.answer = { send(reply) }
                val reason = down { brain.ask("hello") }
                assertTrue(reason, reason.contains(hint))
                assertFalse(reason.contains("private"))
            }
            server.answer = { send(stream.substringBefore("data: {\"type\":\"message_delta") +
                """data: {"type":"message_stop"}""") }
            assertEquals("AB", brain.ask("another"))
            assertTrue(server.requests.all { it.messages.size == 1 })
        }
    }
}

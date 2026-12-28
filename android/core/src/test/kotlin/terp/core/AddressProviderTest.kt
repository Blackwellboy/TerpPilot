package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.*
import java.net.URI

private const val first = "data: {\"choices\":[{\"delta\":{\"content\":\"Hi\"}}]}\n\n"
private const val done = "data: [DONE]\n\n"

class AddressProviderTest {
    @Test fun `a preset remembers only its own address and key slot`() {
        val expected = mapOf(
            "OpenAI" to ("https://api.openai.com/v1" to "OPENAI_API_KEY"),
            "OpenRouter" to ("https://openrouter.ai/api/v1" to "OPENROUTER_API_KEY"),
            "Google Gemini" to ("https://generativelanguage.googleapis.com/v1beta/openai" to "GEMINI_API_KEY")
        )
        assertEquals(expected, AddressProvider.entries.associate { it.title to (it.address to it.keyName) })
        val slots = mutableSetOf("anthropic")
        for (provider in AddressProvider.entries) {
            val address = provider.address
            val saved = Settings.All(address = address)
            assertTrue(slots.add(saved.addressKey()))
            assertEquals(provider, AddressProvider.at(" $address/ "))
            assertEquals(saved.addressKey(), saved.copy(address = " $address/ ").addressKey())
            assertNull(AddressBrain.wrong(address))
            assertFalse(AddressBrain(address, "model", "").near)
            for (other in listOf("$address/other", address.replace("https:", "http:"),
                address.replace(URI(address).host, "other.example"))) {
                assertNull(AddressProvider.at(other))
                assertNotEquals(saved.addressKey(), saved.copy(address = other).addressKey())
            }
        }
    }

    @Test fun `each preset path lists models and chats but cannot pass its key on`() = runBlocking {
        BrainServer { send("") }.use { server ->
            for (provider in AddressProvider.entries) {
                val base = provider.address
                val path = URI(base).path
                // Check the real destination, then substitute loopback before opening any socket.
                suspend fun request(suffix: String, key: String?): String {
                    val body = if (suffix == "/models") null else "{}".encodeToByteArray()
                    return call(base, suffix, key, body, open = { url, keyed ->
                        assertEquals(URI(base + suffix), url)
                        assertTrue(keyed)
                        URI(server.base + url.rawPath).open(keyed)
                    }) { input, _ -> input.readText() }
                }
                server.requests.clear()
                server.answer = { send("ok") }
                for (suffix in listOf("/models", "/chat/completions")) {
                    assertTrue(down { request(suffix, null) }.contains("key"))
                    assertEquals("ok", request(suffix, "sample"))
                }
                assertEquals(listOf("$path/models", "$path/chat/completions"), server.requests.map { it.path })
                assertTrue(server.requests.all { it.headers.getFirst("Authorization") == "Bearer sample" })
                for (location in listOf("/other", "https://other.example$path", base.replace("https:", "http:"))) {
                    server.answer = {
                        responseHeaders.add("Location", location)
                        sendResponseHeaders(307, -1)
                    }
                    assertTrue(down { request("/models", "sample") }.contains("redirected"))
                    assertTrue(down { request("/chat/completions", "sample") }.contains("redirected"))
                }
                assertEquals(8, server.requests.size)
                val remote = URI("http://192.168.2.1$path")
                assertTrue(down { remote.open(hasKey = true) }.contains("https"))
            }
        }
    }

    @Test fun `key credit model and overload errors give different advice without quoting the server`() = runBlocking {
        BrainServer { send("") }.use { server ->
            val brain = AddressBrain(server.base, "chat", "")
            // The client can finish on the status alone (401, 402). Never reuse that socket for the next case.
            fun answer(body: String, status: Int = 200) {
                server.answer = {
                    responseHeaders.set("Connection", "close")
                    send(body, status)
                }
            }
            for ((code, detail, advice) in listOf(
                Triple(400, "API_KEY_INVALID", "key"), Triple(401, "invalid_api_key", "key"),
                Triple(402, "payment required", "credit"), Triple(429, "insufficient_quota", "credit"),
                Triple(400, "not a valid model ID", "model"), Triple(404, "model_not_found", "model"),
                Triple(429, "rate_limit_exceeded", "busy"), Triple(503, "model is loading", "loading")
            )) {
                answer("""{"error":{"message":"private $detail"}}""", code)
                val why = down { brain.ask("hello") }
                assertTrue("$code expected $advice, got $why", why.contains(advice))
                assertFalse(why.contains("private"))
            }
            answer("""{"error":{"code":"API_KEY_INVALID"}}""")
            assertTrue(down { AddressBrain.models(server.base) }.contains("key"))
            answer("""data: {"error":{"code":"insufficient_quota"}}""")
            assertTrue(down { brain.ask("hello") }.contains("credit"))
        }
    }

    @Test fun `a sign in page with or without a content type is never an answer or model list`() = runBlocking {
        BrainServer { send("") }.use { server ->
            for (typed in listOf(true, false)) {
                server.answer = {
                    if (typed) responseHeaders.add("Content-Type", "text/html; charset=utf-8")
                    send(if (typed) "private" else "  <!DOCTYPE html>\n<html>private</html>")
                }
                val chat = down { AddressBrain(server.base, "chat", "").ask("hello") }
                assertTrue(chat.contains("web page"))
                assertFalse(chat.contains("private"))
                assertEquals(chat, down { AddressBrain.models(server.base) })
            }
        }
    }

    @Test fun `a stopped server and a broken answer have different advice`() = runBlocking {
        val server = BrainServer { send(first) }
        val brain = AddressBrain(server.base, "chat", "")
        server.use {
            assertTrue(down { brain.ask("hello") }.contains("cut off"))
            server.answer = { send(first + """data: {"choices":[""") }
            assertTrue(down { brain.ask("hello") }.contains("cut off"))
            server.answer = { send(first + done) }
            assertEquals("Hi", brain.ask("again"))
            assertTrue(server.requests.all { it.messages.size == 2 })
        }
        assertTrue(down { brain.ask("hello") }.contains("network"))
    }

    @Test fun `only visible text stops the wait for the first word`() = runBlocking {
        for (visible in listOf(false, true)) {
            BrainServer {
                sendResponseHeaders(200, 0)
                responseBody.use { output ->
                    val hidden = ": ping\n\n" + first.replace("content", "reasoning_content")
                    output.write((if (visible) first else hidden).encodeToByteArray())
                    output.flush()
                    Thread.sleep(1_000)
                    output.write(done.encodeToByteArray())
                }
            }.use { server ->
                val conversation = Conversation(server.base, "chat", "", { null }, false, firstWordMs = 500)
                withTimeout(4_000) {
                    if (visible) assertEquals("Hi", conversation.ask("hello", null) {})
                    else assertTrue(down { conversation.ask("hello", null) {} }.contains("too long to start"))
                }
            }
        }
    }
}

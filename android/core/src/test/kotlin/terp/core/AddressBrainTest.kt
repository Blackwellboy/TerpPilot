package terp.core

import com.sun.net.httpserver.Headers
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.*
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.AddressBrain
import java.io.IOException
import java.net.InetSocketAddress
import java.util.concurrent.CopyOnWriteArrayList

internal class BrainServer(@Volatile var answer: HttpExchange.() -> Unit) : AutoCloseable {
    data class Request(val path: String, val method: String, val headers: Headers, val body: String) {
        val json get() = Json.parseToJsonElement(body).jsonObject
        val messages get() = json.getValue("messages").jsonArray
    }

    val requests = CopyOnWriteArrayList<Request>()
    private val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
    val base = "http://127.0.0.1:${server.address.port}"

    init {
        server.createContext("/") { exchange ->
            exchange.use {
                requests += Request(it.requestURI.path, it.requestMethod, it.requestHeaders,
                    it.requestBody.bufferedReader().readText())
                it.answer()
            }
        }
        server.start()
    }

    override fun close() = server.stop(0)
}

internal fun HttpExchange.send(text: String, code: Int = 200) {
    val bytes = text.encodeToByteArray()
    sendResponseHeaders(code, bytes.size.toLong())
    responseBody.use { it.write(bytes) }
}

internal suspend fun down(action: suspend () -> Unit): String {
    try {
        action()
    } catch (e: Down) {
        return e.message!!
    }
    throw AssertionError("Expected a message for the user.")
}

private fun content(piece: String) = """data: {"choices":[{"delta":{"content":${piece.json}}}]}""" + "\r\n\r\n"
private const val end = "data: [DONE]\n\n"

class AddressBrainTest {
    @Test fun `a server isn't told which phone this is`() = runBlocking {
        BrainServer { send(content("Hello") + end) }.use { server ->
            AddressBrain(server.base + "/v1", "model", "").ask("Hi", null) {}
            assertEquals(listOf("TerpPilot"), server.requests.map { it.headers.getFirst("User-Agent") }.distinct())
        }
    }

    @Test fun `plain addresses stay inside the network`() {
        for (host in listOf("127.0.0.1", "127.55.1.2", "10.22.0.1", "172.16.0.1", "172.31.255.255",
            "192.168.3.1", "169.254.1.2", "100.64.0.1", "100.127.255.255", "localhost", "pc.LOCAL",
            "pc.net.ts.net", "[::1]", "[0:0:0:0:0:0:0:1]", "[fc00::4]", "[fdff::1]", "[fe80::1]", "[febf::2]")) {
            val address = "http://$host:8000/v1"
            assertNull(host, AddressBrain.wrong(address))
            assertTrue(host, AddressBrain(address, "model", "").near)
        }
        for (host in listOf("localhost.test", "ts.net", "local", "host", "pc.local.example", "pc.ts.net.example",
            "172.15.255.255", "172.32.0.0", "100.63.255.255", "100.128.0.0", "169.255.0.0", "192.169.0.0",
            "11.0.0.1", "10.0.0.256", "127.0.1", "0177.0.0.1", "127.0.0.1.example", "[::]", "[2001:db8::1]",
            "[::ffff:192.0.2.3]", "[feb::1]", "[fec0::1]", "[ff02::1]", "127.0.0.1@example.test")) {
            val address = "http://$host/v1"
            assertNotNull(host, AddressBrain.wrong(address))
            assertFalse(host, AddressBrain(address, "model", "").near)
        }
        assertNull(AddressBrain.wrong("https://server.example/v1"))
        assertFalse(AddressBrain("https://server.example/v1", "model", "").near)
        assertFalse(AddressBrain("http://127.0.0.1/v1", "model", "", { "sample" }).near)
    }

    @Test fun `bad addresses and plain keys fail before sending`() = runBlocking {
        for (address in listOf("", "127.0.0.1", "file:///tmp", "ftp://localhost", "http://", "https://user:word@pc.local",
            "http://localhost:65536", "https://example.test:0", "https://example.test:", "http://pc.local?key=1",
            "http://localhost#home", "https://example.test/\nheader")) {
            assertNotNull(address, AddressBrain.wrong(address))
        }
        assertTrue(down { AddressBrain.models("http://192.168.2.1", "sample") }.contains("https"))
        assertTrue(down { AddressBrain("http://pc.local", "model", "", { "sample" }).ask("hello") }.contains("https"))
        BrainServer { send("unused") }.use { server ->
            assertTrue(down { AddressBrain.models(server.base, "a\nb") }.contains("key"))
            assertTrue(server.requests.isEmpty())
        }
    }

    @Test fun `the list uses the same key and base path and drops duplicate names`() = runBlocking {
        BrainServer { send("""{"data":[{"id":"one"},{"id":null},{"id":"one"},{"id":"two"}]}""") }.use { server ->
            assertEquals(listOf("one","two"), AddressBrain.models(server.base + "/other/v1/", "sample"))
            val sent = server.requests.single()
            assertEquals("/other/v1/models", sent.path)
            assertEquals("GET", sent.method)
            assertTrue(sent.headers.getFirst("Authorization") == "Bearer sample")
            server.answer = { send("""{"data":[]}""") }
            assertTrue(down { AddressBrain.models(server.base) }.contains("Load"))
            assertEquals("/v1/models", server.requests.last().path)
            assertNull(server.requests.last().headers.getFirst("Authorization"))
        }
    }

    @Test fun `a redirect may only change the path on this same server`() = runBlocking {
        BrainServer {
            if (requestURI.path.startsWith("/v1")) {
                responseHeaders.add("Location", "/new")
                sendResponseHeaders(307, -1)
            } else send(content("ok") + end)
        }.use { server ->
            val brain = AddressBrain(server.base, "model", "", { "sample" })
            assertEquals("ok", brain.ask("hello"))
            assertEquals(listOf("/v1/chat/completions", "/new"), server.requests.map { it.path })
            assertTrue(server.requests.all { it.method == "POST" && it.headers.getFirst("Authorization") == "Bearer sample" })
            assertEquals(server.requests.first().body, server.requests.last().body)
            BrainServer { send("unexpected") }.use { other ->
                for (location in listOf(other.base, "//localhost:${other.base.substringAfterLast(':')}/elsewhere",
                    "http://server.example/v1", "https://server.example/v1", "file:///other")) {
                    server.answer = {
                        responseHeaders.add("Location", location)
                        sendResponseHeaders(302, -1)
                    }
                    down { AddressBrain.models(server.base, "sample") }
                    down { brain.ask("hello") }
                }
                assertTrue(other.requests.isEmpty())
            }
            assertEquals(12, server.requests.size)
        }
    }

    @Test fun `the voice client can use the same local connection policy`() {
        BrainServer { send("ok") }.use { server ->
            val connection = AddressBrain.connection(server.base.replace("127.0.0.1", "localhost") + "/v1/audio/speech")
            try {
                assertFalse(connection.instanceFollowRedirects)
                assertFalse(connection.useCaches)
                assertEquals("127.0.0.1", connection.url.host)
                assertEquals(200, connection.responseCode)
            } finally {
                connection.disconnect()
            }
        }
    }

    @Test fun `only the answer reaches the listener or next question and pictures go once`() = runBlocking {
        val answer = "Hi\u2028Mia 😀 <t"
        val pieces = listOf("<th", "ink>hidden", "<THINK>nested</think>", "</thi", "nk>Hi\u2028",
            "Mia 😀 ", "<think>hidden</think><t")
        BrainServer {
            send(": ping\n\n" + """data: {"choices":[{"delta":{"reasoning_content":"secret"}}]}""" +
                "\n" + pieces.joinToString("") { content(it) } + end)
        }.use { server ->
            val brain = AddressBrain(server.base + "/v1/", "model", "rules", sees = true)
            val seen = mutableListOf<String>()
            val question = "say \"Hi\"\nagain"
            assertEquals(answer, brain.ask(question, byteArrayOf(1, 2, 3)) { seen += it })
            assertEquals(listOf("Hi\u2028", "Mia 😀 ", "<t"), seen)
            val first = server.requests.first()
            assertEquals(JsonPrimitive(true), first.json["stream"])
            assertEquals(JsonPrimitive("model"), first.json["model"])
            assertEquals(2, first.messages.size)
            assertEquals(JsonPrimitive("rules"), first.messages[0].jsonObject["content"])
            val parts = first.messages.last().jsonObject.getValue("content").jsonArray
            assertEquals(JsonPrimitive("data:image/jpeg;base64,AQID"), parts[0].jsonObject.getValue("image_url").jsonObject["url"])
            assertEquals(JsonPrimitive(question), parts[1].jsonObject["text"])
            brain.ask("next")
            val prior = server.requests.last().messages
            assertEquals(4, prior.size)
            assertEquals(JsonPrimitive(question), prior[1].jsonObject["content"])
            assertEquals(JsonPrimitive(answer), prior[2].jsonObject["content"])
            brain.fresh()
            brain.ask("new")
            assertEquals(2, server.requests.last().messages.size)
            AddressBrain(server.base, "model", "rules").ask("new", byteArrayOf(1))
            assertEquals(JsonPrimitive("new"), server.requests.last().messages.last().jsonObject["content"])
        }
    }

    @Test fun `an action inside reasoning never reaches the step reader even when the answer is empty`() = runBlocking {
        val hidden = """{"do":"click","id":7}""" + "\n"
        val thinking = """data: {"choices":[{"delta":{"reasoning_content":${hidden.json},"content":null}}]}""" + "\n\n"
        val visible = """{"do":"look"}"""
        BrainServer { send(thinking + end) }.use { server ->
            val brain = AddressBrain(server.base, "model", "rules")
            val actions = mutableListOf<String>()
            val reader = Steps { actions += it.act }
            assertTrue(down { brain.ask("first", onText = reader::add) }.contains("no answer"))
            assertTrue(actions.isEmpty())
            server.answer = { send(thinking + content(visible) + end) }
            assertEquals(visible, brain.ask("second", onText = reader::add))
            reader.end()
            assertEquals(listOf("look"), actions)
            assertEquals(2, server.requests.last().messages.size)
        }
    }

    @Test fun `thinking marks inside a quoted draft survive even across pieces`() = runBlocking {
        val draft = """{"do":"message","to":"Mia","text":"Say \"<think>hello</think>\" and {ok}"}"""
        val reply = "<think>hidden</think>$draft<think>hidden again</think>"
        BrainServer { send(reply.map { content(it.toString()) }.joinToString("") + end) }.use { server ->
            val received = StringBuilder()
            val answer = AddressBrain(server.base, "model", "").ask("hello") { received.append(it) }
            assertEquals(draft, answer)
            assertEquals(draft, received.toString())
        }
    }

    @Test fun `the listener gets a piece before the server finishes and a reset still wins`() = runBlocking {
        val first = CompletableDeferred<Unit>()
        val next = CompletableDeferred<Unit>()
        BrainServer {
            sendResponseHeaders(200, 0)
            responseBody.use {
                it.write(content("a").encodeToByteArray())
                it.flush()
                runBlocking { withTimeout(4_000) { next.await() } }
                it.write((content("b") + end).encodeToByteArray())
            }
        }.use { server ->
            val brain = AddressBrain(server.base, "model", "")
            val request = async { brain.ask("hello") { if (it == "a") first.complete(Unit) } }
            withTimeout(3_000) { first.await() }
            brain.fresh()
            next.complete(Unit)
            assertEquals("ab", request.await())
            brain.ask("again")
            assertEquals(2, server.requests.last().messages.size)
        }
    }

    @Test fun `stop and close both cut off a streaming server`() = runBlocking {
        for (close in listOf(false, true)) {
            val writing = CompletableDeferred<Unit>()
            val stopped = CompletableDeferred<Unit>()
            BrainServer {
                sendResponseHeaders(200, 0)
                try {
                    repeat(500) {
                        responseBody.write(content("a").encodeToByteArray())
                        responseBody.flush()
                        Thread.sleep(10)
                    }
                } catch (_: IOException) { stopped.complete(Unit) }
            }.use { server ->
                val brain = AddressBrain(server.base, "model", "")
                val request = async { brain.ask("hello") { writing.complete(Unit) } }
                withTimeout(3_000) { writing.await() }
                if (close) brain.close() else request.cancel()
                withTimeout(2_000) {
                    request.join()
                    stopped.await()
                }
                assertTrue(request.isCancelled)
            }
        }
    }

    @Test fun `failed and incomplete answers are never remembered or repeated`() = runBlocking {
        BrainServer { send("") }.use { server ->
            val brain = AddressBrain(server.base, "model", "")
            val failures = listOf(content("half"), content("<think>hidden") + end, "data: broken\n", end,
                """data: {"choices":[{"delta":{"refusal":"private"}}]}""",
                """data: {"choices":[{"finish_reason":"content_filter"}]}""",
                """data: {"error":{"message":"private"}}""",
                content("half") + """data: {"choices":[{"finish_reason":"length"}]}""")
            for (response in failures) {
                server.answer = { send(response) }
                assertFalse(down { brain.ask("hello") }.contains("private"))
            }
            server.answer = { send(content("good") + """data: {"choices":[{"finish_reason":"stop"}]}""") }
            assertEquals("good", brain.ask("new"))
            assertTrue(server.requests.all { it.messages.size == 2 })
            assertEquals(failures.size + 1, server.requests.size)
        }
    }

    @Test fun `busy and loading have different advice and no server words escape`() = runBlocking {
        BrainServer { send("") }.use { server ->
            for ((code, detail, hint) in listOf(
                Triple(401, "", "key"), Triple(404, "model not found", "model"),
                Triple(404, "endpoint not found", "address"), Triple(429, "insufficient_quota", "credit"),
                Triple(503, "model is still loading", "loading"), Triple(503, "no model loaded", "Load"),
                Triple(529, "", "busy"), Triple(400, "context_length_exceeded", "shorter"),
                Triple(500, "out of memory", "smaller"), Triple(500, "", "try again")
            )) {
                server.answer = { send("private $detail", code) }
                val reason = down { AddressBrain(server.base, "model", "").ask("hello") }
                assertTrue(reason, reason.contains(hint))
                assertFalse(reason.contains("private"))
            }
        }
    }
}

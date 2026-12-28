package terp.core.brains

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.job
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.*
import terp.core.Down
import terp.core.Line
import java.util.Base64

internal class Conversation(
    private val address: String,
    private val model: String,
    private val rules: String,
    private val key: () -> String?,
    private val anthropic: Boolean,
    private val firstWordMs: Long = 60_000,
) {
    private val turns = Mutex()
    private val history = mutableListOf<JsonObject>()
    private var generation = 0
    private var current: Job? = null
    private var closed = false

    fun fresh() = synchronized(history) {
        history.clear()
        generation += 1
    }

    fun close() {
        val request = synchronized(history) {
            closed = true
            fresh()
            current
        }
        request?.cancel()
    }

    suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String = turns.withLock {
        withContext(Dispatchers.IO) {
            val (age, prior) = synchronized(history) {
                if (closed) throw CancellationException()
                current = coroutineContext.job
                generation to history.toList()
            }
            try {
                if (model.isBlank()) throw Down(Line(Line.Key.BRAIN_CHOOSE_MODEL))
                val secret = try { key() } catch (e: CancellationException) {
                    throw e
                } catch (_: Exception) {
                    throw Down(Line(Line.Key.BRAIN_CHECK_KEY))
                }
                val body = buildJsonObject {
                    put("model", model)
                    put("stream", true)
                    if (anthropic) {
                        put("system", rules)
                        put("max_tokens", 16_000)
                    }
                    putJsonArray("messages") {
                        if (!anthropic) add(message("system", JsonPrimitive(rules)))
                        addAll(prior)
                        add(message("user", content(text, picture)))
                    }
                }
                val path = if (anthropic) "/v1/messages" else "/chat/completions"
                val answer = coroutineScope {
                    // Heartbeats and private reasoning can keep a socket alive without answering.
                    val timer = launch {
                        delay(firstWordMs)
                        throw Down(Line(Line.Key.BRAIN_SLOW_START))
                    }
                    try {
                        call(address, path, secret, body.toString().encodeToByteArray(), anthropic) { input, check ->
                            reply(input, anthropic, check) { piece ->
                                if (piece.hasAnswerText()) timer.cancel()
                                onText(piece)
                            }
                        }
                    } finally {
                        timer.cancel()
                    }
                }
                ensureActive()
                synchronized(history) {
                    // A reset during a request must not bring the old conversation back.
                    if (age == generation) {
                        history += message("user", JsonPrimitive(text))
                        history += message("assistant", JsonPrimitive(answer))
                    }
                }
                answer
            } finally {
                synchronized(history) { current = null }
            }
        }
    }

    private fun message(role: String, content: JsonElement) = buildJsonObject {
        put("role", role)
        put("content", content)
    }

    private fun content(text: String, picture: ByteArray?): JsonElement {
        if (picture == null || picture.isEmpty()) return JsonPrimitive(text)
        val type = if (picture.take(4) == listOf<Byte>(-119, 80, 78, 71)) "image/png" else "image/jpeg"
        val data = Base64.getEncoder().encodeToString(picture)
        return buildJsonArray {
            addJsonObject {
                if (anthropic) {
                    put("type", "image")
                    putJsonObject("source") {
                        put("type", "base64")
                        put("media_type", type)
                        put("data", data)
                    }
                } else {
                    put("type", "image_url")
                    putJsonObject("image_url") { put("url", "data:$type;base64,$data") }
                }
            }
            addJsonObject {
                put("type", "text")
                put("text", text)
            }
        }
    }
}

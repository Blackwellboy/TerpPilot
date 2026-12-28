package terp.core.brains

import kotlinx.serialization.json.*
import terp.core.Down
import terp.core.Line
import java.io.BufferedReader
import java.io.IOException

private val interrupted = Line(Line.Key.BRAIN_INTERRUPTED)

// Formatting can belong to real text. A stream containing only formatting has not answered yet.
internal fun CharSequence.hasAnswerText(): Boolean = any {
    !it.isWhitespace() && !it.isISOControl() && it.category != CharCategory.FORMAT
}

internal fun reply(
    input: BufferedReader,
    anthropic: Boolean,
    check: () -> Unit,
    onText: (String) -> Unit,
): String {
    val answer = StringBuilder()
    val visible = Visible()
    fun give(text: String) {
        if (text.isEmpty()) return
        check()
        onText(text)
        answer.append(text)
    }

    while (true) {
        check()
        val line = try {
            input.readLine() ?: throw Down(interrupted)
        } catch (_: IOException) {
            throw Down(interrupted)
        }
        if (line.isBlank() || line.startsWith(':') || line.startsWith("event:") ||
            line.startsWith("id:") || line.startsWith("retry:")) continue
        val data = line.removePrefix("data:").trim()
        if (data.isEmpty()) continue
        if (!anthropic && data == "[DONE]") break
        if (data.startsWith('<')) throw Down(webPage)
        val item = try {
            Json.parseToJsonElement(data).jsonObject
        } catch (_: IllegalArgumentException) {
            if (answer.isNotEmpty() || data.startsWith('{')) throw Down(interrupted)
            throw Down(Line(Line.Key.BRAIN_STREAMING))
        }
        if (item["error"].let { it != null && it !is JsonNull } || item.string("type") == "error") throw problem(0, data)

        val stop: String?
        if (anthropic) {
            if (item.string("type") == "message_stop") break
            val delta = item["delta"] as? JsonObject
            if (delta?.string("type") == "text_delta") give(visible.add(delta.string("text").orEmpty()))
            stop = delta?.string("stop_reason")
        } else {
            val choice = (item["choices"] as? JsonArray)?.firstOrNull() as? JsonObject ?: continue
            val delta = choice["delta"] as? JsonObject ?: choice["message"] as? JsonObject
            if (!delta?.string("refusal").isNullOrBlank()) throw refused()
            give(visible.add(delta?.string("content").orEmpty()))
            stop = choice.string("finish_reason")
        }
        when (stop) {
            "refusal", "content_filter" -> throw refused()
            "length", "max_tokens", "model_context_window_exceeded" ->
                throw Down(Line(Line.Key.BRAIN_OUT_OF_ROOM))
            "stop", "end_turn", "stop_sequence" -> break
            null -> Unit
            else -> throw Down(Line(Line.Key.BRAIN_STOPPED_EARLY))
        }
    }
    give(visible.end())
    if (!answer.hasAnswerText()) throw Down(Line(Line.Key.BRAIN_NO_ANSWER))
    return answer.toString()
}

private fun refused() = Down(Line(Line.Key.BRAIN_REFUSED))

private fun JsonObject.string(field: String): String? =
    (get(field) as? JsonPrimitive)?.takeIf { it.isString }?.content

// A mark can cross any number of pieces. Keep just its unfinished prefix.
private class Visible {
    private var depth = 0
    private var held = ""
    private var braces = 0
    private var quote: Char? = null
    private var escaped = false

    // A tag inside a JSON draft belongs to the person who wrote the draft.
    private fun literal(c: Char) {
        when {
            escaped -> escaped = false
            quote != null -> when (c) {
                '\\' -> escaped = true
                quote -> quote = null
            }
            c == '{' -> braces++
            c == '}' && braces > 0 -> braces--
            braces > 0 && c == '"' -> quote = c
        }
    }

    fun add(text: String): String = buildString {
        val joined = held + text
        held = ""
        var i = 0
        while (i < joined.length) {
            when {
                joined[i] != '<' || quote != null -> {
                    if (depth == 0) {
                        literal(joined[i])
                        append(joined[i])
                    }
                    i++
                }
                joined.startsWith("<think>", i, true) -> {
                    depth++
                    i += 7
                }
                joined.startsWith("</think>", i, true) -> {
                    if (depth == 0) throw Down(Line(Line.Key.BRAIN_THOUGHTS_SEPARATE))
                    depth--
                    i += 8
                }
                joined.length - i < 8 && listOf("<think>", "</think>").any { it.startsWith(joined.substring(i), true) } -> {
                    held = joined.substring(i)
                    break
                }
                else -> {
                    if (depth == 0) append('<')
                    i++
                }
            }
        }
    }

    fun end(): String {
        if (depth != 0) throw Down(Line(Line.Key.BRAIN_UNFINISHED))
        return held
    }
}

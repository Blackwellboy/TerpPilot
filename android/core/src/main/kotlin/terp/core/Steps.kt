package terp.core

import java.net.URI
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.json.*

/** A step is ready at its closing brace, even in the middle of a line or list. */
class Steps(private val onStep: (Step) -> Unit) {
    private val body = StringBuilder()
    // Objects track keys so a duplicate cannot silently change the target. Arrays have no keys.
    private val open = mutableListOf<MutableSet<String>?>()
    private var quote: Char? = null
    private var quotedAt = 0
    private var escaped = false
    private var tag = ""
    private var thoughts = 0
    private var fresh = true
    private enum class ListContent { NONE, EMPTY, STEPS, OTHER }
    private var list = ListContent.NONE
    private var over = false

    @Synchronized
    fun add(text: String) {
        for (c in text) {
            if (over) return
            if (body.isNotEmpty()) {
                if (body.length >= 1_048_576 || open.size > 64) return bad()
                read(c)
            } else if (!thinking(c)) {
                when (c) {
                    '[' -> if (list == ListContent.NONE) list = ListContent.EMPTY else return bad()
                    ']' -> list = ListContent.NONE
                    '{' -> {
                        if (list == ListContent.OTHER) return bad()
                        if (list != ListContent.NONE) list = ListContent.STEPS
                        read(c)
                    }
                    '\n', '\r' -> fresh = true
                    else -> if (!c.isWhitespace() && c != ',') {
                        if (list == ListContent.STEPS) return bad()
                        if (list == ListContent.EMPTY) list = ListContent.OTHER
                        if (c !in "-*}`") fresh = false
                    }
                }
            }
        }
    }

    /** Never complete a broken action. A cut-off 12 can look like a perfectly good 1. */
    @Synchronized
    fun end() {
        if (over) return
        if (body.isNotEmpty() || tag.isNotEmpty() && thoughts == 0 && list == ListContent.STEPS) bad()
        over = true
    }

    // Non-tag text like "<t" still counts as prose or junk in a step list.
    private fun prose(): Boolean {
        if (list == ListContent.STEPS) { bad(); return true }
        if (list == ListContent.EMPTY) list = ListContent.OTHER
        fresh = false
        return false
    }

    private fun thinking(c: Char): Boolean {
        if (c == '<') {
            if (tag.isNotEmpty() && thoughts == 0 && prose()) return true
            tag = "<"
            return true
        }
        if (tag.isNotEmpty()) {
            tag += c.lowercaseChar()
            when {
                tag == "<think>" -> thoughts++
                tag == "</think>" -> if (thoughts > 0) thoughts-- else { bad(); return true }
                "<think>".startsWith(tag) || "</think>".startsWith(tag) -> return true
                else -> {
                    tag = ""
                    return if (thoughts > 0) true else prose()
                }
            }
            tag = ""
            return true
        }
        return thoughts > 0
    }

    private fun read(c: Char) {
        if (quote != null) {
            when {
                escaped -> {
                    if (quote == '\'' && c == '\'') body.append(c)
                    else body.append('\\').append(c)
                    escaped = false
                }
                c == '\\' -> escaped = true
                c == quote -> { quote = null; body.append('"') }
                c == '"' -> body.append("\\\"")
                c == '\n' -> body.append("\\n")
                c == '\r' -> body.append("\\r")
                c == '\t' -> body.append("\\t")
                else -> body.append(c)
            }
            return
        }
        when (c) {
            '\'', '"' -> {
                quote = c
                quotedAt = body.length
                body.append('"')
                return
            }
            '{' -> open.add(mutableSetOf())
            '[' -> open.add(null)
            ':' -> if (!key()) return bad()
            '}', ']' -> {
                val keys = open.removeAt(open.lastIndex)
                if ((c == ']') != (keys == null)) return bad()
                if (open.isEmpty()) {
                    val text = body.append(c).toString()
                    body.clear()
                    quotedAt = 0
                    // A literal brace in prose like "Use {curly} ones" is not a step.
                    if (!fresh && list == ListContent.NONE && ':' !in text && '"' !in text) return
                    fresh = true
                    give(text)
                    return
                }
            }
        }
        body.append(c)
    }

    private fun key(): Boolean {
        val keys = open.last() ?: return false
        var end = body.length
        while (end > 0 && body[end - 1].isWhitespace()) end--
        if (end == 0) return false
        if (body[end - 1] == '"') {
            val key = try { Json.parseToJsonElement(body.substring(quotedAt, end)).jsonPrimitive.content }
            catch (_: IllegalArgumentException) { return false }
            return keys.add(key)
        }
        // Some local models leave the quotes off a key.
        var start = end
        while (start > 0 && (body[start - 1].isLetterOrDigit() || body[start - 1] == '_')) start--
        if (start == end || !keys.add(body.substring(start, end))) return false
        body.insert(end, '"').insert(start, '"')
        return true
    }

    private fun give(text: String) {
        val item = try { json.parseToJsonElement(text) as? JsonObject }
        catch (_: IllegalArgumentException) { null } ?: return bad()
        if (!Step.validJson(item)) return bad()
        if (action(item)) return emit(Step(item))
        val steps = item["steps"] as? JsonArray ?: return bad()
        if (item.size != 1 || steps.isEmpty() || steps.any { it !is JsonObject || !action(it) }) return bad()
        for (step in steps) {
            if (over) return
            emit(Step(step.jsonObject))
        }
    }

    private fun emit(step: Step) {
        if (step.act in endings) over = true
        onStep(step)
    }

    private fun action(item: JsonObject) =
        (item["do"] as? JsonPrimitive)?.let { it.isString && it.content.isNotBlank() } == true

    // Skipping "select the row" would let "delete it" act on the wrong row.
    private fun bad() {
        over = true
        body.clear()
        open.clear()
        onStep(Step("do" to "unreadable"))
    }

    private companion object {
        val endings = setOf(
            "look", "see", "done", "answer", "think", "ask", "fail",
            "open", "go", "message", "dial", "event", "navigate", "settings"
        )
        @OptIn(ExperimentalSerializationApi::class)
        val json = Json { allowTrailingComma = true }
    }
}

/** What happened, for the bubble and history. Leave message bodies and written text out. */
fun Step.told(name: String? = null): String {
    fun field(key: String, fallback: String = "") = string(key).orEmpty().flat.cut(48).ifEmpty { fallback }
    val label = name.orEmpty().flat.cut(48)
    val control = label.ifEmpty { "a control" }
    return when (act) {
        "click" -> "Pressed $control"
        "hold" -> "Held $control"
        "set" -> {
            val wrote = if (bool("add")) "Added text" else "Wrote text"
            if (label.isEmpty()) wrote else "$wrote in $label"
        }
        "type" -> "Typed text"
        "key" -> "Pressed ${field("keys", "a key")}"
        "scroll" -> when (val way = field("way", "down")) {
            "top", "bottom" -> "Scrolled to the $way"
            else -> "Scrolled $way"
        }
        "mark" -> "Marked $control"
        "wait" -> "Waited"
        "point" -> (if (string("how") == "hold") "Held " else "Tapped ") + field("on", "a spot")
        "swipe" -> "Swiped on ${field("on", "the screen")}"
        "phone" -> when (val action = field("act")) {
            "volume", "brightness" -> int("to")?.let { "Set the $action to $it%" } ?: "Changed the $action"
            "louder" -> "Turned the volume up"
            "quieter" -> "Turned the volume down"
            "mute" -> "Muted the phone"
            "unmute" -> "Unmuted the phone"
            "vibrate" -> "Set the phone to vibrate"
            "silent" -> "Set the phone to silent"
            "ring" -> "Turned the ringer on"
            "play" -> "Pressed play"
            "pause" -> "Pressed pause"
            "next", "previous" -> "Pressed $action"
            "flashlight on", "flashlight off", "do not disturb on", "do not disturb off" -> "Turned $action"
            "brighter" -> "Made the screen brighter"
            "darker" -> "Made the screen darker"
            "screenshot" -> "Took a screenshot"
            "lock" -> "Locked the phone"
            "battery" -> "Checked the battery"
            else -> "Used the phone"
        }
        "timer" -> if (string("cancel") != null) "Cancelled the timer" else "Set a timer"
        "alarm" -> "Set an alarm for ${field("time", "later")}"
        "remember" -> "Remembered that"
        "forget" -> "Forgot that"
        "routine" -> "Saved the routine ${field("name")}".trimEnd()
        "private" -> when {
            bool("list") -> "Checked what is private"
            bool("off") -> "Stopped keeping ${field("name", "it")} private"
            else -> "Made ${field("name", "it")} private"
        }
        "undo" -> "Took it back"
        "open" -> "Opened ${field("app", label.ifEmpty { "an app" })}"
        "go" -> {
            val host = try { URI(string("url").orEmpty()).host } catch (_: java.net.URISyntaxException) { null }
            "Went to ${host?.flat?.cut(48)?.ifEmpty { null } ?: "a page"}"
        }
        "navigate" -> "Opened Maps. Check the route there."
        "event" -> "Opened Calendar"
        "message" -> "Opened Messages"
        "dial" -> "Opened the dialler"
        "settings" -> field("page").let { if (it.isEmpty()) "Opened Settings" else "Opened $it settings" }
        "look" -> "Read the screen"
        "see" -> "Looked at a picture of the screen"
        "done" -> "Finished"
        "answer" -> "Answered"
        "think" -> "Thought it over"
        "ask" -> "Asked a question"
        "fail" -> "Could not finish"
        else -> "Could not read a step"
    }
}

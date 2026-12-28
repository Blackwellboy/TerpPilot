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

internal fun keyLine(word: String): Line? = when (word) {
    "back" -> Line(Line.Key.KEY_BACK)
    "home" -> Line(Line.Key.KEY_HOME)
    "recents" -> Line(Line.Key.KEY_RECENTS)
    "notifications" -> Line(Line.Key.KEY_NOTIFICATIONS)
    "quick settings" -> Line(Line.Key.KEY_QUICK_SETTINGS)
    "enter" -> Line(Line.Key.KEY_ENTER)
    "close keyboard" -> Line(Line.Key.KEY_CLOSE_KEYBOARD)
    else -> null
}

internal fun pageLine(page: String): Line? = when (page) {
    "wifi" -> Line(Line.Key.PAGE_WIFI)
    "bluetooth" -> Line(Line.Key.PAGE_BLUETOOTH)
    "battery" -> Line(Line.Key.PAGE_BATTERY)
    "display" -> Line(Line.Key.PAGE_DISPLAY)
    "sound" -> Line(Line.Key.PAGE_SOUND)
    "apps" -> Line(Line.Key.PAGE_APPS)
    "location" -> Line(Line.Key.PAGE_LOCATION)
    "accessibility" -> Line(Line.Key.PAGE_ACCESSIBILITY)
    "notifications" -> Line(Line.Key.PAGE_NOTIFICATIONS)
    "storage" -> Line(Line.Key.PAGE_STORAGE)
    "security" -> Line(Line.Key.PAGE_SECURITY)
    "default apps" -> Line(Line.Key.PAGE_DEFAULT_APPS)
    "about phone" -> Line(Line.Key.PAGE_ABOUT)
    "date and time" -> Line(Line.Key.PAGE_DATE)
    "language" -> Line(Line.Key.PAGE_LANGUAGE)
    "keyboard" -> Line(Line.Key.PAGE_KEYBOARD)
    "privacy" -> Line(Line.Key.PAGE_PRIVACY)
    "network" -> Line(Line.Key.PAGE_NETWORK)
    "data usage" -> Line(Line.Key.PAGE_DATA)
    "accounts" -> Line(Line.Key.PAGE_ACCOUNTS)
    else -> null
}

/** What happened, as a translatable [Line]. Leave message bodies and written text out. */
fun Step.toldLine(name: String? = null): Line {
    fun field(key: String) = string(key).orEmpty().flat.cut(48)
    val label = name.orEmpty().flat.cut(48)
    return when (act) {
        "click" -> if (label.isEmpty()) Line(Line.Key.STEP_PRESSED_CONTROL) else Line(Line.Key.STEP_PRESSED, label)
        "hold" -> if (label.isEmpty()) Line(Line.Key.STEP_HELD_CONTROL) else Line(Line.Key.STEP_HELD, label)
        "set" -> when {
            bool("add") && label.isEmpty() -> Line(Line.Key.STEP_ADDED_TEXT)
            bool("add") -> Line(Line.Key.STEP_ADDED_TEXT_IN, label)
            label.isEmpty() -> Line(Line.Key.STEP_WROTE_TEXT)
            else -> Line(Line.Key.STEP_WROTE_TEXT_IN, label)
        }
        "type" -> Line(Line.Key.STEP_TYPED_TEXT)
        "key" -> field("keys").let { k -> if (k.isEmpty()) Line(Line.Key.STEP_PRESSED_KEY_ANY) else Line(Line.Key.STEP_PRESSED, keyLine(k) ?: k) }
        "scroll" -> when (val way = field("way").ifEmpty { "down" }) {
            "top" -> Line(Line.Key.STEP_SCROLLED_TOP)
            "bottom" -> Line(Line.Key.STEP_SCROLLED_BOTTOM)
            "down" -> Line(Line.Key.STEP_SCROLLED_DOWN)
            "up" -> Line(Line.Key.STEP_SCROLLED_UP)
            "left" -> Line(Line.Key.STEP_SCROLLED_LEFT)
            "right" -> Line(Line.Key.STEP_SCROLLED_RIGHT)
            else -> Line(Line.Key.STEP_SCROLLED_WAY, way)
        }
        "mark" -> if (label.isEmpty()) Line(Line.Key.STEP_MARKED_CONTROL) else Line(Line.Key.STEP_MARKED, label)
        "wait" -> Line(Line.Key.STEP_WAITED)
        "point" -> field("on").let { spot ->
            if (string("how") == "hold") {
                if (spot.isEmpty()) Line(Line.Key.STEP_HELD_SPOT) else Line(Line.Key.STEP_HELD, spot)
            } else {
                if (spot.isEmpty()) Line(Line.Key.STEP_TAPPED_SPOT) else Line(Line.Key.STEP_TAPPED, spot)
            }
        }
        "swipe" -> field("on").let { if (it.isEmpty()) Line(Line.Key.STEP_SWIPED_SCREEN) else Line(Line.Key.STEP_SWIPED, it) }
        "phone" -> when (field("act")) {
            "volume" -> int("to")?.let { Line(Line.Key.STEP_VOLUME_SET, it) } ?: Line(Line.Key.STEP_VOLUME_CHANGED)
            "brightness" -> int("to")?.let { Line(Line.Key.STEP_BRIGHTNESS_SET, it) } ?: Line(Line.Key.STEP_BRIGHTNESS_CHANGED)
            "louder" -> Line(Line.Key.STEP_VOLUME_UP)
            "quieter" -> Line(Line.Key.STEP_VOLUME_DOWN)
            "mute" -> Line(Line.Key.STEP_MUTED)
            "unmute" -> Line(Line.Key.STEP_UNMUTED)
            "vibrate" -> Line(Line.Key.STEP_VIBRATE)
            "silent" -> Line(Line.Key.STEP_SILENT)
            "ring" -> Line(Line.Key.STEP_RINGER_ON)
            "play" -> Line(Line.Key.STEP_PLAY)
            "pause" -> Line(Line.Key.STEP_PAUSE)
            "next" -> Line(Line.Key.STEP_NEXT)
            "previous" -> Line(Line.Key.STEP_PREVIOUS)
            "flashlight on" -> Line(Line.Key.STEP_FLASHLIGHT_ON)
            "flashlight off" -> Line(Line.Key.STEP_FLASHLIGHT_OFF)
            "do not disturb on" -> Line(Line.Key.STEP_DND_ON)
            "do not disturb off" -> Line(Line.Key.STEP_DND_OFF)
            "brighter" -> Line(Line.Key.STEP_BRIGHTER)
            "darker" -> Line(Line.Key.STEP_DARKER)
            "screenshot" -> Line(Line.Key.STEP_SCREENSHOT)
            "lock" -> Line(Line.Key.STEP_LOCKED)
            "battery" -> Line(Line.Key.STEP_BATTERY)
            else -> Line(Line.Key.STEP_USED_PHONE)
        }
        "timer" -> if (string("cancel") != null) Line(Line.Key.STEP_TIMER_CANCELLED) else Line(Line.Key.STEP_TIMER_SET)
        "alarm" -> field("time").let {
            val time = try { java.time.LocalTime.parse(it) } catch (_: java.time.format.DateTimeParseException) { null }
            if (it.isEmpty()) Line(Line.Key.STEP_ALARM_LATER)
            else Line(Line.Key.STEP_ALARM_SET, days.orEmpty().takeIf { days -> days.isNotEmpty() && time != null }?.let { days -> Line.Weekly(time!!, days) } ?: it)
        }
        "remember" -> Line(Line.Key.STEP_REMEMBERED)
        "forget" -> Line(Line.Key.STEP_FORGOT)
        "routine" -> field("name").let { if (it.isEmpty()) Line(Line.Key.STEP_ROUTINE_SAVED_UNNAMED) else Line(Line.Key.STEP_ROUTINE_SAVED, it) }
        "private" -> when {
            bool("list") -> Line(Line.Key.STEP_PRIVATE_CHECKED)
            bool("off") -> field("name").let { if (it.isEmpty()) Line(Line.Key.STEP_PRIVATE_REMOVED_IT) else Line(Line.Key.STEP_PRIVATE_REMOVED, it) }
            else -> field("name").let { if (it.isEmpty()) Line(Line.Key.STEP_PRIVATE_ADDED_IT) else Line(Line.Key.STEP_PRIVATE_ADDED, it) }
        }
        "undo" -> Line(Line.Key.STEP_UNDO)
        "open" -> label.ifEmpty { field("app") }.let { if (it.isEmpty()) Line(Line.Key.STEP_OPENED_APP) else Line(Line.Key.STEP_OPENED, it) }
        "go" -> {
            val host = try { URI(string("url").orEmpty()).host } catch (_: java.net.URISyntaxException) { null }
            val place = host?.flat?.cut(48).orEmpty()
            if (place.isEmpty()) Line(Line.Key.STEP_WENT_TO_PAGE) else Line(Line.Key.STEP_WENT_TO, place)
        }
        "navigate" -> Line(Line.Key.STEP_NAVIGATE)
        "event" -> Line(Line.Key.STEP_CALENDAR)
        "message" -> Line(Line.Key.STEP_MESSAGES)
        "dial" -> Line(Line.Key.STEP_DIALLER)
        "settings" -> field("page").let { p -> if (p.isEmpty()) Line(Line.Key.STEP_SETTINGS) else Line(Line.Key.STEP_SETTINGS_PAGE, pageLine(p) ?: p) }
        "look" -> Line(Line.Key.STEP_READ_SCREEN)
        "see" -> Line(Line.Key.STEP_LOOKED_PICTURE)
        "done" -> Line(Line.Key.STEP_FINISHED)
        "answer" -> Line(Line.Key.STEP_ANSWERED)
        "think" -> Line(Line.Key.STEP_THOUGHT)
        "ask" -> Line(Line.Key.STEP_ASKED)
        "fail" -> Line(Line.Key.STEP_FAILED)
        else -> Line(Line.Key.STEP_UNREADABLE)
    }
}

/** What happened, for the bubble and history. Leave message bodies and written text out. */
fun Step.told(name: String? = null): String = toldLine(name).toString()

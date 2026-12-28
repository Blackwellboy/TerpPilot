package terp.core

import kotlinx.serialization.json.*

/** One JSON line from a brain, or one step made here. */
class Step(val raw: JsonObject) {
    constructor(vararg pairs: Pair<String, Any?>) : this(JsonObject(pairs.associate { (k, v) -> k to json(v) }))

    val act: String get() = string("do") ?: ""
    val id: Int? get() = int("id")
    val say: String get() = string("say") ?: ""

    fun string(k: String): String? = (raw[k] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content
    /** 1.9 is no control, and neither is true. */
    fun int(k: String): Int? = (raw[k] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content?.trim()
        ?.takeIf(decimal::matches)?.let { s ->
            s.toIntOrNull() ?: s.toDoubleOrNull()
                ?.takeIf { it % 1.0 == 0.0 && kotlin.math.abs(it) < 1e9 }?.toInt()
        }
    fun double(k: String): Double? = string(k)?.trim()?.takeIf(decimal::matches)?.toDoubleOrNull()?.takeIf { it.isFinite() }
    fun bool(k: String): Boolean = string(k)?.trim()?.lowercase() == "true"
    fun strings(k: String): List<String> = when (val v = raw[k]) {
        is JsonArray -> v.mapNotNull { (it as? JsonPrimitive)?.takeIf { p -> p !is JsonNull && p.isString }?.content }
        is JsonPrimitive -> listOfNotNull(v.takeIf { it !is JsonNull && it.isString }?.content)
        else -> emptyList()
    }
    fun steps(k: String): List<Step> = when (val v = raw[k]) {
        is JsonArray -> v.mapNotNull { (it as? JsonObject)?.let(::Step) }
        is JsonObject -> listOf(Step(v))
        else -> emptyList()
    }

    /** On which days it repeats: none if it says nothing about them, null if something there is no day. */
    val days: Set<java.time.DayOfWeek>? get() {
        val all = raw["days"] ?: return emptySet()
        val found = strings("days").mapNotNull { name -> java.time.DayOfWeek.entries.find { name.trim().length > 2 && it.name.startsWith(name.trim().uppercase().take(3)) } }
        return found.toSet().takeIf { found.size == (all as? JsonArray)?.size }
    }

    override fun toString() = raw.toString()
    override fun equals(other: Any?) = other is Step && other.raw == raw
    override fun hashCode() = raw.hashCode()

    companion object {
        private val decimal = Regex("""[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?""")
        internal val jsonNumber = Regex("""-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?""")

        // JsonElement also accepts bare words as primitives. They aren't JSON values.
        internal fun validJson(value: JsonElement): Boolean = when (value) {
            is JsonObject -> value.values.all(::validJson)
            is JsonArray -> value.all(::validJson)
            is JsonPrimitive -> value.isString || value is JsonNull || value.booleanOrNull != null || jsonNumber.matches(value.content)
        }

        fun parse(line: String): Step? {
            if (line.length > 1_048_576 || !safeObject(line)) return null
            val item = try { Json.parseToJsonElement(line) as? JsonObject } catch (_: Exception) { null } ?: return null
            return if (validJson(item)) Step(item) else null
        }

        // Bound depth before parsing so deep nesting cannot overflow the stack, and reject duplicate keys.
        private fun safeObject(line: String): Boolean {
            val open = mutableListOf<MutableSet<String>?>()
            var inString = false
            var escaped = false
            var stringStart = -1
            var keyStart = -1
            var keyEnd = -1
            for (i in line.indices) {
                val c = line[i]
                if (inString) {
                    when {
                        escaped -> escaped = false
                        c == '\\' -> escaped = true
                        c == '"' -> { inString = false; keyStart = stringStart; keyEnd = i + 1 }
                    }
                    continue
                }
                when (c) {
                    '"' -> { inString = true; stringStart = i; keyStart = -1 }
                    '{' -> {
                        open.add(mutableSetOf())
                        if (open.size > 64) return false
                        keyStart = -1
                    }
                    '[' -> {
                        open.add(null)
                        if (open.size > 64) return false
                        keyStart = -1
                    }
                    '}', ']' -> {
                        if (open.isEmpty()) return false
                        val keys = open.removeAt(open.lastIndex)
                        if ((c == ']') != (keys == null)) return false
                        keyStart = -1
                    }
                    ':' -> {
                        val keys = open.lastOrNull() ?: return false
                        if (keyStart < 0) return false
                        val key = try { Json.parseToJsonElement(line.substring(keyStart, keyEnd)).jsonPrimitive.content }
                        catch (_: IllegalArgumentException) { return false }
                        if (!keys.add(key)) return false
                        keyStart = -1
                    }
                    else -> if (!c.isWhitespace()) keyStart = -1
                }
            }
            return !inString && open.isEmpty()
        }
        private fun json(v: Any?): JsonElement = when (v) {
            null -> JsonNull
            is JsonElement -> v
            is Step -> v.raw
            is Boolean -> JsonPrimitive(v)
            is Number -> JsonPrimitive(v)
            is List<*> -> JsonArray(v.map(::json))
            is Map<*, *> -> JsonObject(v.entries.associate { (k, x) -> k.toString() to json(x) })
            else -> JsonPrimitive(v.toString())
        }
    }
}

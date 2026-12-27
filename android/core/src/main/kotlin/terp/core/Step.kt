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
    fun int(k: String): Int? = (raw[k] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content?.trim()?.let { s -> s.toIntOrNull() ?: s.toDoubleOrNull()?.takeIf { it % 1.0 == 0.0 && kotlin.math.abs(it) < 1e9 }?.toInt() }
    fun double(k: String): Double? = string(k)?.trim()?.toDoubleOrNull()?.takeIf { it.isFinite() }
    fun bool(k: String): Boolean = string(k)?.trim()?.lowercase() == "true"
    fun strings(k: String): List<String> = when (val v = raw[k]) {
        is JsonArray -> v.mapNotNull { (it as? JsonPrimitive)?.takeIf { p -> p !is JsonNull && p.isString }?.content }
        else -> listOfNotNull(string(k))
    }
    fun steps(k: String): List<Step> = when (val v = raw[k]) {
        is JsonArray -> v.mapNotNull { (it as? JsonObject)?.let(::Step) }
        is JsonObject -> listOf(Step(v))
        else -> emptyList()
    }

    override fun toString() = raw.toString()
    override fun equals(other: Any?) = other is Step && other.raw == raw
    override fun hashCode() = raw.hashCode()

    companion object {
        fun parse(line: String): Step? = try { (Json.parseToJsonElement(line) as? JsonObject)?.let(::Step) } catch (_: Exception) { null }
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

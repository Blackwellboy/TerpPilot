package terp.core

import kotlinx.serialization.json.JsonPrimitive

private val hidden = Regex("""[\p{Cf}\u0000-\u0008\u000e-\u001f\u007f-\u0084\u0086-\u009f]+""")
private val spaces = Regex("""[\s\p{Z}\u0085]+""")

/** In one line, without signs that nobody sees. */
val String.flat: String get() = spaces.replace(hidden.replace(this, ""), " ").trim()

/** At most [n] characters, with a sign that something is missing. Never in the middle of an emoji. */
fun String.cut(n: Int): String = when {
    n <= 0 -> ""
    length <= n -> this
    else -> {
        var end = n - 1
        while (end > 0 && (this[end - 1].isHighSurrogate() || this[end - 1] == '\u200d')) end--
        substring(0, end) + "…"
    }
}

/** As a JSON string with its quotes. So a control's name can never end the line it stands in. */
val String.json: String get() = JsonPrimitive(this).toString()

val String.capital: String get() = replaceFirstChar { if (it.isLowerCase()) it.titlecase() else it.toString() }

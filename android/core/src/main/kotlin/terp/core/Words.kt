package terp.core

import java.text.Normalizer
import java.text.Normalizer.Form.*

/** Comparing what was said with what stands on the screen. No model. */
object Words {
    private val accents = Regex("""[\u0300-\u036f]+""")
    private val word = Regex("""[\p{L}\p{N}][\p{L}\p{N}\p{M}]*(?:'[\p{L}\p{N}\p{M}]+)*""")

    /** Keep apostrophes in words like "don't", and vowel signs in scripts like Hindi. */
    fun clean(s: String): List<String> {
        val letters = Normalizer.normalize(s, NFKD).lowercase().replace('’', '\'')
        val plain = Normalizer.normalize(accents.replace(letters, ""), NFC)
        return word.findAll(plain).map { it.value }.toList()
    }

    fun joined(s: String): String = clean(s).joinToString(" ")

    private val polite = Regex("""^(?:(?:hey|terp|terppilot|ok|okay|and|so|please) )*(?:can|could|would|will) you\b""")
    private val asks = Regex(
        """\b(?:tell (?:me|us)|what|what's|which|who|who's|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count)\b"""
    )

    /** "Could you press Back?" is a polite command. */
    fun wantsWords(goal: String): Boolean {
        val said = joined(goal)
        return asks.containsMatchIn(said) || ('?' in goal || '？' in goal) && !polite.containsMatchIn(said)
    }

    private val counted = setOf("like", "likes", "inbox", "messages", "notifications", "comments", "alerts", "updates")
    private val count = Regex("""\d+[kmb]?(?: (?:unread|new|items?|messages?|notifications?))?""")
    private val status = Regex("""online|offline|away|busy|unread|\d+ (?:unread|new)""")

    private fun hasBadgeOrStatus(label: String, full: String, want: String): Boolean {
        if (!full.startsWith("$want ")) return false
        val tail = full.substring(want.length + 1)
        if (want in counted && count.matches(tail)) return true
        if (!status.matches(tail)) return false
        val split = if (label.trimEnd().endsWith(')')) '(' else ','
        return joined(label.substringBeforeLast(split)) == want
    }

    /** An exact name wins. A count or a status after a name may change. */
    fun find(name: String, rows: List<Row>): List<Row> {
        val want = joined(name)
        if (want.isEmpty()) return emptyList()
        val exact = mutableListOf<Row>()
        val qualified = mutableListOf<Row>()
        for (row in rows) {
            if (!row.enabled || !row.kind.pressable || row.secret) continue
            val label = row.label.ifBlank { row.hint }
            val full = joined(label)
            if (full == want) exact += row
            else if (hasBadgeOrStatus(label, full, want)) qualified += row
        }
        return exact.ifEmpty { qualified }
    }

    /** Speech recognition often changes where the spaces in an app name go. */
    fun app(name: String, apps: List<AppInfo>): AppInfo? {
        val want = joined(name)
        if (want.isEmpty()) return null
        val pack = name.trim()
        val compact = if (want == "spot if i") "spotify" else want.replace(" ", "").replace("'", "")
        val matches = apps.filter {
            val label = joined(it.name)
            it.pack == pack || label.replace(" ", "").replace("'", "") == compact
        }
        return matches.singleOrNull()
    }
}

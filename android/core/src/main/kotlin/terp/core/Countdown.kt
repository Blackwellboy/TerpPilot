package terp.core

import kotlin.math.abs

/** Whether a timer really counts down, seen on the page of any clock app in any language. */
object Countdown {
    private val number = Regex("""\p{Nd}+""")
    private val hundredths = Regex("""\p{Nd}{1,2}[:：∶]\p{Nd}{2}\.\p{Nd}{2}""")
    private val longMinutes = Regex("""\p{Nd}{3}[:：∶]\p{Nd}{2}""")
    private val dial = Regex("""(?<!\p{Nd})(?:(?<![:：∶])${longMinutes.pattern}(?![:：∶])|\p{Nd}{1,2}(?:[:.：∶]\p{Nd}{2}){1,2})(?!\p{Nd})""")
    private val clock = Regex("""(?<!\p{L})(?:[ap]m|[ap]\.\s?m\.)(?!\p{L})""", RegexOption.IGNORE_CASE)

    // Some clocks omit zero units: "2 minutes", "1 hour and 5 seconds".
    private val duration = Regex(
        """(?:(\p{Nd}{1,2})\s*(?:hours?|hrs?\.?|h)(?:,? (?:and )?|(?=\p{Nd})))?""" +
            """(\p{Nd}{1,2})\s*(hours?|hrs?\.?|h|minutes?|mins?\.?|m|seconds?|secs?\.?|s)(?: remaining| left)?""",
        RegexOption.IGNORE_CASE
    )

    private fun labelled(text: String): Int? {
        val cut = text.dropWhile { !it.isDigit() }
        val match = duration.matchEntire(cut) ?: duration.find(cut)?.takeIf {
            it.range.first == 0 && (it.value.endsWith("remaining", true) || it.value.endsWith("left", true)) &&
                cut.substring(it.range.last + 1).none { c -> c.isDigit() }
        }
        val (hours, value, unit) = match?.destructured ?: return null
        val count = value.toIntOrNull() ?: return null
        val scale = when (unit.first().lowercaseChar()) {
            'h' -> 3600
            'm' -> 60
            else -> 1
        }
        if (hours.isEmpty()) return count * scale
        if (count >= 60 || scale == 3600) return null
        return (hours.toIntOrNull() ?: return null) * 3600 + count * scale
    }

    /** Every time that is written there, in seconds: "9:57", "9 minutes 57 seconds", or 09 and 57 in boxes of their own. */
    fun times(rows: List<Row>): Set<Int> {
        val found = mutableSetOf<Int>()
        var alone = mutableListOf<Int>()
        fun close() { if (alone.size in 2..3) seconds(alone)?.let(found::add); alone = mutableListOf() }
        for (row in rows) {
            if (row.secret) { close(); continue }
            val texts = listOf(row.label, row.value).map(String::trim).filter { it.isNotEmpty() }.distinct()
            if (texts.isEmpty() || texts.all { it == ":" || it == "：" || it == "∶" }) continue
            for (text in texts) if (text.length <= 90 && !clock.containsMatchIn(text)) {
                // Clock's own row reads "9:57, 9 minutes 57 seconds remaining".
                val dials = dial.findAll(text).map {
                    if (hundredths.matches(it.value)) it.value.substringBefore('.') else it.value
                }.toList().ifEmpty { listOf(text) }
                for (one in dials) (labelled(one) ?: numbers(one)?.let(::seconds))?.let(found::add)
            }
            val single = texts.singleOrNull()?.takeIf { it.length <= 2 && it.all(Char::isDigit) }?.let(::numbers)?.single()
            if (single == null) close() else alone += single
        }
        close()
        return found
    }

    /** One of the times went down as fast as real time does. A time of day, a paused timer or a finished one never does,
     * and two times that both stand there the whole while, such as the keys or the wheel to set one, are none that went from one to the other. */
    fun runs(before: Set<Int>, after: Set<Int>, betweenMs: Long, length: Int, sinceMs: Long, at: Long = 0, others: List<Other> = emptyList()): Boolean {
        val oldest = length - sinceMs / 1000 - 2
        return falling(before, after, betweenMs).any { a -> a <= length && a >= oldest && others.none { it.shows(a, at) } }
    }

    private val running = Regex("""(?<!\p{Nd})\p{Nd}{1,3}(?:[:：∶]\p{Nd}{2}){1,2}(?!\p{Nd})""")

    /** The same page a little later, where nothing changed but a clock or a timer, and that by no more than the time that went by. */
    internal fun goesOn(old: Seen?, new: Seen?, ms: Long): Boolean = old != null && new != null && old.rows.size == new.rows.size &&
        old.copy(rows = emptyList()) == new.copy(rows = emptyList()) && old.rows.zip(new.rows).all { (a, b) -> same(a, b, ms) }

    /** The same control or line, at most with a time in it that went on. The bar beside it goes on too. */
    fun same(old: Row, new: Row, ms: Long): Boolean = old == new || !old.kind.holdsText && !old.secret &&
        old.copy(label = new.label, value = new.value, box = new.box) == new && ticks(old.label, new.label, ms) && (old.kind == Kind.PROGRESS || ticks(old.value, new.value, ms))

    private fun ticks(old: String, new: String, ms: Long): Boolean {
        if (old == new) return true
        val before = parts(old) ?: return false
        val after = parts(new) ?: return false
        return before.first == after.first && before.second.zip(after.second).all { (a, b) -> abs(a - b) <= ms / 1000 + 2 }
    }

    // An amount or an item count may happen to equal the seconds on the dial.
    // Leave unfamiliar words in the comparison rather than hiding a screen change.
    private val unit = Regex(
        """\p{Nd}+\s?(?:hours?|hrs?|h|minutes?|mins?|minuten|seconds?|secs?|s|""" +
            """heures?|secondes?|stunden?|sekunden?|horas?|minutos?|segundos?|ore|ora|minut[io]|second[io]|""" +
            """時間|小时|小時|分鐘|分钟|分|秒)(?![\p{L}\p{M}])\s*""",
        RegexOption.IGNORE_CASE
    )

    /** The words around the times, and the times in seconds. A time that stands there in words too must say the same: "2 minutes 0 seconds" becomes "1 minute 59 seconds". */
    private fun parts(text: String): Pair<String, List<Int>>? {
        val found = running.findAll(text).toList()
        val times = found.mapNotNull { seconds(it.value.split(':', '：', '∶').map { n -> n.fold(0) { sum, c -> sum * 10 + Character.digit(c, 10) } }) }
        if (times.isEmpty() || times.size < found.size) return null
        val rest = running.replace(text, "0:00")
        val detail = running.replace(text, "")
        val spoken = unit.replace(detail, "")
        if (number.containsMatchIn(spoken)) return rest to times
        val told = numbers(detail)?.let(::seconds)
        return if (told != null && told == times.singleOrNull()) spoken to times else rest to times
    }

    /** Those of the first times that went down as fast as real time does. */
    private fun falling(before: Set<Int>, after: Set<Int>, betweenMs: Long): List<Int> = if (betweenMs < 900) emptyList() else
        before.filter { a -> a !in after && after.any { b -> b < a && b !in before && abs((a - b) * 1000L - betweenMs) <= 1100 } }

    /** A timer that ran before a new one was asked for: [left] seconds at the moment [at]. */
    class Other(private val left: Int, private val at: Long) {
        private fun left(now: Long) = left * 1000L - (now - at)
        internal fun shows(seconds: Int, now: Long) = abs(left(now) - seconds * 1000L) <= 1500
        /** A new one of this length, asked for now, could not be told from it. */
        fun like(length: Int, now: Long) = abs(left(now) - length * 1000L) <= 3000
    }

    /** Could one of these be taken for a new timer of this length? */
    fun near(times: Set<Int>, length: Int): Boolean = times.any { it in length - 3..length + 8 }

    /** The timers that ran already, from two looks at the page. What stands still, such as a length to choose from, is none. */
    fun others(before: Set<Int>, after: Set<Int>, at: Long, betweenMs: Long): List<Other> = falling(before, after, betweenMs).map { Other(it, at) }

    private fun numbers(text: String): List<Int>? = number.findAll(text).map { it.value }.toList()
        .takeIf { all -> all.size in 1..3 && (all.all { it.length <= 2 } || longMinutes.matches(text)) }
        ?.map { digits -> digits.fold(0) { sum, c -> sum * 10 + Character.digit(c, 10) } }

    private fun seconds(parts: List<Int>): Int? =
        if (parts.drop(1).any { it > 59 }) null else parts.fold(0) { sum, part -> sum * 60 + part }
}

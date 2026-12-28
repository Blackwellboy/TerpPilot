package terp.core

import kotlin.math.abs

/** What goes on by itself on a page: a clock, a timer and the bar beside it, in any app and any language. */
object Countdown {
    private val number = Regex("""\p{Nd}+""")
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

    private val unit = Regex("""\p{Nd}+\s?\p{L}+\s*""")

    /** The words around the times, and the times in seconds. A time that stands there in words too must say the same: "2 minutes 0 seconds" becomes "1 minute 59 seconds". */
    private fun parts(text: String): Pair<String, List<Int>>? {
        val found = running.findAll(text).toList()
        val times = found.mapNotNull { seconds(it.value.split(':', '：', '∶').map { n -> n.fold(0) { sum, c -> sum * 10 + Character.digit(c, 10) } }) }
        if (times.isEmpty() || times.size < found.size) return null
        val rest = running.replace(text, "0:00")
        val spoken = unit.replace(running.replace(text, ""), "")
        val told = numbers(running.replace(text, ""))?.let(::seconds)
        return if (told != null && told == times.singleOrNull()) spoken to times else rest to times
    }

    private fun numbers(text: String): List<Int>? = number.findAll(text).map { it.value }.toList()
        .takeIf { all -> all.size in 1..3 && all.all { it.length <= 2 } }
        ?.map { digits -> digits.fold(0) { sum, c -> sum * 10 + Character.digit(c, 10) } }

    private fun seconds(parts: List<Int>): Int? =
        if (parts.drop(1).any { it > 59 }) null else parts.fold(0) { sum, part -> sum * 60 + part }
}

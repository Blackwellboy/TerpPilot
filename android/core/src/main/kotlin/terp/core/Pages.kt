package terp.core

import java.text.BreakIterator

/** A long text on a small card. Core cuts it, the card measures. */
object Pages {
    /**
     * Pages that together are exactly [text]. [fits] says whether so much of it has room on one page; what fits, fits shorter too.
     * A page ends between words, and inside a word only if the word alone is too long. Never inside a sign that people see as one.
     * Nothing if not even one sign fits: then the question cannot be shown here.
     */
    fun cut(text: String, fits: (String) -> Boolean): List<String>? {
        if (text.isEmpty()) return listOf("").takeIf { fits("") }
        val signs = signs(text)
        val words = borders(BreakIterator.getLineInstance(), text).filter { signs.binarySearch(it) >= 0 }
        val pages = mutableListOf<String>()
        var start = 0
        while (start < text.length) {
            val end = last(words, text, start, fits) ?: last(signs, text, start, fits) ?: return null
            pages += text.substring(start, end)
            start = end
        }
        return pages
    }

    /** The furthest of [ends] after [start] that still fits. It looks near first: the rest can be thousands of letters. */
    private fun last(ends: List<Int>, text: String, start: Int, fits: (String) -> Boolean): Int? {
        fun good(i: Int) = fits(text.substring(start, ends[i]))
        val first = ends.binarySearch(start + 1).let { if (it < 0) -it - 1 else it }
        if (first > ends.lastIndex || !good(first)) return null
        var low = first
        var high = ends.size
        var step = 1
        while (low + step < high) {
            if (good(low + step)) { low += step; step *= 2 } else high = low + step
        }
        while (high - low > 1) {
            val middle = (low + high) / 2
            if (good(middle)) low = middle else high = middle
        }
        return ends[low]
    }

    private fun borders(iterator: BreakIterator, text: String): List<Int> {
        iterator.setText(text)
        iterator.first()
        return generateSequence { iterator.next().takeIf { it != BreakIterator.DONE } }.toList()
    }

    // Older versions of the iterator cut families, flags and skin tones apart.
    private fun signs(text: String): List<Int> {
        var flags = 0
        val joined = BooleanArray(text.length + 1)
        var i = 0
        while (i < text.length) {
            val here = text.codePointAt(i)
            val before = if (i == 0) 0 else text.codePointBefore(i)
            joined[i] = before == 0x200D || here == 0x200D || here == 0x200C || here in 0xFE00..0xFE0F || here in 0x1F3FB..0x1F3FF || here in 0xE0020..0xE007F ||
                Character.getType(here).toByte() in marks || before == '\r'.code && here == '\n'.code || here in FLAGS && flags % 2 == 1
            flags = if (here in FLAGS) flags + 1 else 0
            i += Character.charCount(here)
        }
        return borders(BreakIterator.getCharacterInstance(), text).filter { it == text.length || !joined[it] }
    }
    private val marks = setOf(Character.NON_SPACING_MARK, Character.ENCLOSING_MARK, Character.COMBINING_SPACING_MARK)
    private val FLAGS = 0x1F1E6..0x1F1FF
}

/**
 * How far the user has come in a question of several pages. It starts on the first one and goes on or back one page at a time,
 * so whoever is on the last page has had all of them. After another cut (the phone was turned, the letters got bigger) it starts again.
 */
class Shown private constructor(val pages: Int, val page: Int) {
    constructor(pages: Int) : this(pages, 0)
    init { require(pages > 0) }

    /** Yes is there only now. */
    val all: Boolean get() = page == pages - 1
    fun next() = Shown(pages, minOf(page + 1, pages - 1))
    fun back() = Shown(pages, maxOf(page - 1, 0))
}

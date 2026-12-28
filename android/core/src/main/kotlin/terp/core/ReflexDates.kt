package terp.core

import java.time.Month
import java.time.Year

/** Leave leap day alone without a year. Do not silently roll a bad date into the next month. */
internal object ReflexDates {
    private val months = Month.values().associateBy { it.name.lowercase() }
    private val month = months.keys.joinToString("|")
    private val day = """\d{1,2}(?:st|nd|rd|th)?|(?:twenty|thirty)(?:[- ](?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|one|two|three|four|five|six|seven|eight|nine))?|thirtieth"""
    private val date = Regex("""\b(?:($day) (?:of )?($month)|($month) (?:the )?($day))(?:(?:, ?| (?:of |in )?)(\d{4}))?\b""")
    private val iso = Regex("""\b(\d{4})-(\d\d)-(\d\d)\b""")
    private val suffix = Regex("""(?<=\d)(?:st|nd|rd|th)$""")
    private val units = "first second third fourth fifth sixth seventh eighth ninth".split(" ")

    private fun number(text: String): Int {
        if (text == "thirtieth") return 30
        val words = text.replace('-', ' ')
        val last = words.substringAfterLast(' ')
        val unit = units.indexOf(last) + 1
        if (unit > 0) return (if (words.startsWith("twenty")) 20 else 30) + unit
        return spokenInt(words.replace(suffix, "")) ?: 0
    }

    fun impossible(text: String): Boolean {
        fun invalid(day: Int, month: Month, year: String) =
            day !in 1..month.length(year.isEmpty() || Year.isLeap(year.toLong()))
        for (match in date.findAll(text)) {
            val (d, m, otherMonth, otherDay, year) = match.destructured
            if (invalid(number(d + otherDay), months.getValue(m + otherMonth), year)) return true
        }
        for (match in iso.findAll(text)) {
            val (year, month, day) = match.destructured
            if (month.toInt() !in 1..12 || invalid(day.toInt(), Month.of(month.toInt()), year)) return true
        }
        return false
    }
}

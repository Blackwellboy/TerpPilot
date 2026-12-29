package terp.core

import java.time.LocalDate
import java.time.Month
import java.time.MonthDay
import java.time.Year
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.time.temporal.IsoFields
import java.util.Locale

/** Leave leap day alone without a year. Do not silently roll a bad date into the next month. */
internal object ReflexDates {
    private val months = Month.values().associateBy { it.name.lowercase() }
    private val month = months.keys.joinToString("|")
    private val day = """\d{1,2}(?:st|nd|rd|th)?|(?:twenty|thirty)(?:[- ](?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|one|two|three|four|five|six|seven|eight|nine))?|thirtieth"""
    private val yearPart = """(?:, ?| (?:of |in )?)(\d{4})"""
    private val date = Regex("""\b(?:(?<!\d[:./-])($day) (?:of )?($month)|($month) (?:the )?($day)(?![:./-]\d))(?:$yearPart)?\b""")
    private val iso = Regex("""\b(\d{4})-(\d\d)-(\d\d)\b""")
    private val suffix = Regex("""(?<=\d)(?:st|nd|rd|th)$""")
    private val numericDay = Regex("""\d{1,2}(?:st|nd|rd|th)?""")
    private val units = "first second third fourth fifth sixth seventh eighth ninth".split(" ")

    private fun number(text: String): Int {
        if (text == "thirtieth") return 30
        val words = text.replace('-', ' ')
        val last = words.substringAfterLast(' ')
        val unit = units.indexOf(last) + 1
        if (unit > 0) return when (words.substringBeforeLast(' ', "")) {
            "twenty" -> 20 + unit
            "thirty" -> 30 + unit
            else -> 0
        }
        return spokenInt(words.replace(suffix, "")) ?: 0
    }

    private val ordinal = ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth " +
        "sixteenth seventeenth eighteenth nineteenth twentieth").split(' ')
    private val named = Regex("""(?:the )?(?:(.+?) (?:of )?($month)|($month) (?:the )?(.+?))(?:$yearPart)?""")
    private val holiday = Regex("""(easter(?: sunday)?|christmas(?: day)?|new year's day)(?:$yearPart)?""")
    private val weekday = Regex("what (?:day(?: of the week)?|weekday) (?:is (.+)|does (.+) fall on)")
    private val countdown = Regex("(?:how many )?days (?:until|till|to) (.+)")
    private val week = Regex(
        "(?:what|which) (?:iso )?week(?: number)?(?: of the year)? (?:(?:is it|are we in)(?: today| (?:right )?now)?|is (?:this(?: week)?|today))" +
            "|what(?:'s| is) the (?:current week|(?:current )?(?:iso week(?: number)?|week(?: number)? of the year|week number))(?: today| (?:right )?now)?" +
            "|what(?:'s| is) today's (?:iso week(?: number)?|week number)"
    )
    private val current = Regex("what(?:'s| is) (?:the date(?: today)?|today's date)|what (?:date|day) is (?:it(?: today)?|today)")
    private val tomorrow = Regex("what(?:'s| is) (?:the date tomorrow|tomorrow's date)|what (?:date|day) (?:is (?:it )?tomorrow|will it be tomorrow)")
    private val yesterday = Regex("what was (?:the date yesterday|yesterday's date)|what (?:date|day) was (?:it )?yesterday")
    private val format = DateTimeFormatter.ofPattern("EEEE, d MMMM uuuu", Locale.ENGLISH)

    fun read(s: String, today: LocalDate = LocalDate.now()): String? {
        if (week.matches(s)) return "ISO week ${today[IsoFields.WEEK_OF_WEEK_BASED_YEAR]} of ${today[IsoFields.WEEK_BASED_YEAR]}."
        if (current.matches(s)) return format.format(today)
        if (tomorrow.matches(s)) return format.format(today.plusDays(1))
        if (yesterday.matches(s)) return format.format(today.minusDays(1))
        val count = countdown.matchEntire(s)
        val target = count?.groupValues?.get(1) ?: weekday.matchEntire(s)?.let { it.groupValues[1] + it.groupValues[2] } ?: return null
        val special = holiday.matchEntire(target)
        val date: LocalDate? = if (special != null) {
            val (name, year) = special.destructured
            occurrence(today, year) { y ->
                when {
                    name.startsWith("easter") -> easter(y)
                    name.startsWith("christmas") -> LocalDate.of(y, 12, 25)
                    else -> LocalDate.of(y, 1, 1)
                }
            }
        } else if (iso.matches(target)) {
            if (impossible(target)) return null
            LocalDate.parse(target).takeIf { it.year >= 1583 }
        } else {
            val (d, m, otherMonth, otherDay, year) = named.matchEntire(target)?.destructured ?: return null
            val month = months.getValue(m + otherMonth)
            val word = d + otherDay
            if (word.first().isDigit() && !numericDay.matches(word)) return null
            val n = ordinal.indexOf(word).takeIf { it >= 0 }?.plus(1) ?: number(word)
            if (n !in 1..month.maxLength()) return null
            val md = MonthDay.of(month, n)
            occurrence(today, year) { y -> if (md.isValidYear(y)) md.atYear(y) else null }
        }
        if (date == null) return null
        val name = (if (target.startsWith("easter")) "Western Easter, " else "") + format.format(date)
        if (count == null) return name
        val days = ChronoUnit.DAYS.between(today, date)
        if (days < 0) return null
        return "$days " + (if (days == 1L) "day" else "days") + " until $name."
    }

    private fun occurrence(today: LocalDate, year: String, date: (Int) -> LocalDate?): LocalDate? {
        if (year.isNotEmpty()) return year.toInt().takeIf { it >= 1583 }?.let(date)
        for (y in today.year..today.year + 8) date(y)?.takeUnless { it.isBefore(today) }?.let { return it }
        return null
    }

    // Gregorian Easter (Meeus/Jones/Butcher).
    private fun easter(y: Int): LocalDate {
        val a = y % 19
        val b = y / 100
        val c = y % 100
        val h = (19 * a + b - b / 4 - (b - (b + 8) / 25 + 1) / 3 + 15) % 30
        val l = (32 + 2 * (b % 4) + 2 * (c / 4) - h - c % 4) % 7
        val n = h + l - 7 * ((a + 11 * h + 22 * l) / 451) + 114
        return LocalDate.of(y, n / 31, n % 31 + 1)
    }

    private val clock = Regex("""\b\d{1,2}:\d{2}(?::\d{2})?\b""")

    fun impossible(text: String): Boolean {
        fun invalid(day: Int, month: Month, year: String) =
            day !in 1..month.length(year.isEmpty() || Year.isLeap(year.toLong()))
        for (match in date.findAll(clock.replace(text, "#"))) {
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

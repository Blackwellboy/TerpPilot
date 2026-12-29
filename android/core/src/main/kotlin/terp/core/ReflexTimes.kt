package terp.core

import java.math.BigDecimal
import java.time.DayOfWeek
import java.util.Locale

internal object ReflexTimes {
    private const val BEGIN = "(?:(?:set|start|make|create|add|give me|put on) )?(?:me )?(?:(?:an? (?!minute |hour |second )|the |my ))?"
    private const val LABEL = "(?: (?:for|called|named|labelled|labeled) (?:the |my )?([a-z]+(?: [a-z]+)?))?"
    private val timer = Regex(BEGIN + "timer (?:for |of |to )?(.+?)" + LABEL)
    private val lasting = Regex(BEGIN + "(.+?) timer" + LABEL)
    private val named = Regex("(?:set|start|create) (?:an? (?!minute |hour |second )|the |my )?([a-z]+(?: [a-z]+)?) timer for (.+)")
    private val cancel = Regex("(?:cancel|stop) (?:the |my )?([a-z]+(?: [a-z]+)?) timer")
    private val alarm = Regex("(?:${BEGIN}alarm(?: clock)? (?:for |at )?|wake me (?:up )?(?:at |by )?)(.+?)$LABEL")
    private val unclear = Regex("""\b(?:an?|the|my|all|timers?|alarms?|seconds?|minutes?|hours?|secs?|mins?|hrs?|at|in|for|to|from|on|then|or|and|but|not|don't|never|if|when|after|before|every|tomorrow|today|tonight|later|instead|please|now)\b""")

    private val relative = Regex("wake me (?:up )?in (.+)")
    private val weekend = Regex("(?:${BEGIN}alarm for|wake me(?: up)?) next weekend")
    private val reminder = Regex("remind me tomorrow at (.+)")
    private val removeAlarm = Regex("(?:cancel|delete|turn off) (?:the |my )?(.+) alarm")
    private val timedMute = Regex("mute(?: it)? for (.+)")

    fun guidance(text: String): Move? {
        if (weekend.matches(text)) return Move.Tell(Line(Line.Key.WEEKEND_ALARM))
        if (text == "turn that off again" || text == "switch that off") return Move.Tell(Line(Line.Key.SWITCH_OFF_WHAT))
        if (text == "torch") return Move.Tell(Line(Line.Key.TORCH_WHICH))
        timedMute.matchEntire(text)?.let {
            if (seconds(it.groupValues[1]) != null) return Move.Refuse(Line(Line.Key.NO_TIMED_MUTE))
        }
        reminder.matchEntire(text)?.let {
            if (validTime(it.groupValues[1])) return Move.Refuse(Line(Line.Key.NO_REMINDER_TOMORROW))
        }
        removeAlarm.matchEntire(text)?.let {
            if (validTime(it.groupValues[1])) return Move.Refuse(Line(Line.Key.CANCEL_ALARM_YOURSELF))
        }
        return null
    }

    internal fun timeOrDuration(text: String) = clock(text) != null || seconds(text) != null

    private fun validTime(s: String) = clock(s) != null || spokenInt(s.removeSuffix(" o'clock")) in 1..12

    // Only for whole requests. A duration must keep running across midnight and clock changes.
    fun wakeTimer(text: String): Step? {
        val duration = relative.matchEntire(text)?.groupValues?.get(1) ?: return null
        return Step("do" to "timer", "seconds" to (seconds(duration) ?: return null), "for" to "")
    }

    // An alarm step only carries a time and a label. A weekday cannot be
    // represented by putting it in the label and ringing at the next 7:00.
    // The same goes for a date, a number of days, and for a timer.
    private val schedule = Regex(
        """\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekday|weekend|workday|holiday|day|week|month|year)s?\b|""" +
            """\b(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun|mornings|afternoons|evenings|nights|noon|midday|midnight)\b|""" +
            """\b(?:january|february|march|april|may|june|july|august|september|october|november|december|christmas|easter)\b|""" +
            """\b(?:next|each|daily|weekly|monthly|yearly|first|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|""" +
            """(?:thir|four|fif|six|seven|eigh|nine)teenth|twentieth|thirtieth)\b"""
    )

    private val forTimeOfDayLabel = Regex(""" for (?:the |my )?(?:(?:this|that) )?(?:morning|afternoon|evening|night)$""")

    private val forRecurrence = Regex(""" for (?:the |my )?(?:hourly|nightly|biweekly|fortnightly|quarterly|annually|biannually|recurring|repeating|everyday)$""")

    private val frequency = Regex("""(?:just |only )?(?:once|twice|thrice)""")
    private val repetitions = Regex("""([a-z]+) (?:times?|repeats?|repetitions?|occurrences?)""")

    private const val DAY = "(?:mon|tues|wednes|thurs|fri|satur|sun)day"
    // "On Monday" is one day, which no alarm can have. "On Mondays" and "every Monday" repeat.
    private val weekly = Regex(" (?:(?:every|each) (day|weekday|workday|weekend|$DAY(?:(?:, | and |, and )$DAY)*)" +
        "|(?:on )?(daily|weekdays|workdays|weekends|${DAY}s(?:(?:, | and |, and )${DAY}s)*)" +
        "|(?:from )?(monday (?:to|through|till|until) friday))(?= |$)")

    private fun days(words: String): Set<DayOfWeek> = when {
        words == "day" || words == "daily" -> DayOfWeek.entries.toSet()
        words.startsWith("week") && "end" in words -> setOf(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY)
        words.startsWith("week") || words.startsWith("work") || " friday" in words && "and" !in words && ',' !in words -> DayOfWeek.entries.take(5).toSet()
        else -> DayOfWeek.entries.filter { it.name.lowercase() in words }.toSet()
    }

    fun read(said: String): Step? {
        val alarmed = "alarm" in said || said.startsWith("wake me ")
        val repeat = if (alarmed) weekly.findAll(said).singleOrNull() else null
        val text = if (repeat == null) said else said.removeRange(repeat.range)
        // “For this evening” can be a schedule. “Named evening” is a label.
        if (forTimeOfDayLabel.containsMatchIn(text) || forRecurrence.containsMatchIn(text)) return null
        if (alarmed) {
            val m = alarm.matchEntire(text) ?: return null
            val label = m.groupValues[2]
            if (unclear.containsMatchIn(label) || schedule.containsMatchIn(label)) return null
            val time = clock(m.groupValues[1]) ?: return null
            if (repeat == null) return Step("do" to "alarm", "time" to time, "for" to label)
            // "For" may qualify the schedule on either side of the days. "Named" explicitly introduces a label.
            if (label.isNotEmpty() && listOf("for", "for the", "for my").any { text.endsWith(" $it $label") }) {
                if (repeat.value.endsWith("s") && !repeat.value.startsWith(" on ") && said.take(repeat.range.first).endsWith(label)) return null
                if (frequency.matches(label)) return null
                repetitions.matchEntire(label)?.let {
                    val count = it.groupValues[1]
                    if (spokenInt(count) != null || count in setOf("a", "few", "several", "multiple")) return null
                }
            }
            return Step("do" to "alarm", "time" to time, "for" to label, "days" to days(repeat.groupValues.drop(1).first(String::isNotEmpty)).map { it.name.take(3).lowercase() })
        }
        if ("timer" !in text) return null
        cancel.matchEntire(text)?.let {
            val label = it.groupValues[1]
            if (unclear.containsMatchIn(label)) return null
            return Step("do" to "timer", "cancel" to label)
        }
        // "A ten minute timer for pasta" and "a pasta timer for ten minutes" overlap.
        for (pattern in listOf(timer, lasting, named)) {
            val m = pattern.matchEntire(text) ?: continue
            val (duration, label) = if (pattern == named) m.groupValues[2] to m.groupValues[1]
                else m.groupValues[1] to m.groupValues[2]
            val value = seconds(duration) ?: continue
            if (unclear.containsMatchIn(label) || schedule.containsMatchIn(label)) return null
            return Step("do" to "timer", "seconds" to value, "for" to label)
        }
        return null
    }

    private val dash = Regex("""(?<=[\da-z])-(?=(?:hour|minute|min|second|sec)s?\b)""")
    private val compact = Regex("""(?<=\d|\d )(?:h(?:rs?)?|m(?:ins?)?|s(?:ecs?)?)(?=$| |,|\d)""")
    private val unit = Regex(""" (hours?|hrs?|minutes?|mins?|seconds?|secs?)( and a half(?! (?:minutes?|mins?)\b))?(?=$|,? )""")
    private val decimal = Regex("""(?:\d{1,5}(?:\.\d{1,3})?|\.\d{1,3})""")
    private val join = Regex("^,? (?:and )?")

    /** Each unit can occur once, largest first. Nothing may follow the last unit. */
    private fun seconds(duration: String): Int? {
        var rest = compact.replace(duration) {
            val word = when (it.value.first()) {
                'h' -> " hour"
                'm' -> " minute"
                else -> " second"
            }
            if (duration.getOrNull(it.range.last + 1)?.isDigit() == true) "$word " else word
        }.flat.replace(dash, " ").replace("half an hour", "half hour")
            .replace("half a minute", "half minute").replace("a half hour", "half hour")
            .replace("a quarter of an hour", "quarter hour").replace("a quarter hour", "quarter hour")
            .replace("three quarters of an hour", "45 minutes")
        when (rest) {
            "quarter of an hour", "one quarter of an hour", "one-quarter of an hour", "one quarter hour", "one-quarter hour" -> return 900
            "three-quarters of an hour", "three-quarter hour" -> return 2700
        }
        var total = BigDecimal.ZERO
        var previous = Int.MAX_VALUE
        while (rest.isNotEmpty()) {
            val m = unit.find(rest) ?: return null
            val scale = when (m.groupValues[1].first()) {
                'h' -> 3600
                'm' -> 60
                else -> 1
            }
            if (scale >= previous) return null
            previous = scale
            val value = rest.take(m.range.first)
            val whole = value.removeSuffix(" and a half")
            val half = whole != value || m.groupValues[2].isNotEmpty()
            if (whole != value && m.groupValues[2].isNotEmpty()) return null
            val count = when {
                whole == "a" || whole == "an" -> BigDecimal.ONE
                (whole == "half" || whole == "a half") && !half -> "0.5".toBigDecimal()
                whole == "quarter" && !half -> "0.25".toBigDecimal()
                decimal.matches(whole) -> whole.toBigDecimal()
                else -> spokenInt(whole)?.toBigDecimal() ?: return null
            }
            if (half && count.stripTrailingZeros().scale() > 0) return null
            total += (if (half) count + "0.5".toBigDecimal() else count) * scale.toBigDecimal()
            rest = rest.drop(m.range.last + 1)
            if (rest.isEmpty()) break
            rest = rest.replaceFirst(join, "")
            if (rest.isEmpty()) return null
        }
        if (total < BigDecimal.ONE || total > 86400.toBigDecimal() || total.stripTrailingZeros().scale() > 0) return null
        return total.toInt()
    }

    private val suffix = Regex(""" ?(a\.? ?m\.?|p\.? ?m\.?|in the morning|in the afternoon|in the evening)$""")
    private val digital = Regex("""(\d{1,2}):(\d{2})""")
    private val lateHour = Regex("""twenty (?:one|two|three)(?= )""")
    private val past = Regex("(?:a )?(quarter|half|ten|twenty|five) (past|to) (.+)")

    private val fromNoonOrMidnight = Regex("([a-z0-9 -]+?) (minutes?) (past|to) (noon|midday|midnight)")

    private fun clock(text: String): String? {
        when (text) {
            "noon", "midday", "12 noon", "12 midday", "twelve noon", "twelve midday", "12:00 noon", "12:00 midday" -> return "12:00"
            "midnight", "12 midnight", "twelve midnight", "12:00 midnight" -> return "00:00"
        }
        val counted = fromNoonOrMidnight.matchEntire(text)
        val period = suffix.find(text)?.groupValues?.get(1)
        val time = text.replace(suffix, "").removeSuffix(" o'clock")
        val digits = digital.matchEntire(time)
        val offset = past.matchEntire(time)
        var hour: Int
        val minute: Int
        var named = false
        if (digits != null) {
            hour = digits.groupValues[1].toInt()
            minute = digits.groupValues[2].toInt()
        } else if (counted != null) {
            val (quantity, unitName, direction, anchor) = counted.destructured
            val count = spokenInt(quantity) ?: return null
            if (count !in 1..59 || (unitName == "minute") != (count == 1)) return null
            named = true
            hour = if (anchor == "midnight") 0 else 12
            minute = if (direction == "past") count else -count
        } else if (offset != null) {
            val hourName = offset.groupValues[3]
            val namedHour = when (hourName) {
                "noon", "midday" -> 12
                "midnight" -> 0
                else -> null
            }
            if (namedHour != null && period != null) return null
            named = namedHour != null
            hour = namedHour ?: spokenInt(hourName) ?: return null
            val amount = when (val value = offset.groupValues[1]) {
                "quarter" -> 15
                "half" -> 30
                else -> spokenInt(value) ?: return null
            }
            minute = if (offset.groupValues[2] == "past") amount else -amount
        } else {
            val full = spokenInt(time)
            if (full != null) {
                hour = full
                minute = 0
            } else {
                val prefix = lateHour.matchAt(time, 0)?.value ?: time.substringBefore(' ')
                hour = spokenInt(prefix) ?: return null
                val rest = time.drop(prefix.length + 1)
                minute = spokenInt(rest.removePrefix("oh ")) ?: return null
                if (rest.startsWith("oh ") && minute >= 10) return null
            }
        }
        if (minute > 59) return null
        if (period != null) {
            if (hour !in 1..12) return null
            if (hour == 12 && period == "in the evening") return null  // never silently choose noon
            val morning = period.startsWith('a') || period == "in the morning"
            hour = hour % 12 + if (morning) 0 else 12
        } else if (hour !in 0..23 || (!named && digits == null && hour in 1..12)) {
            // "At seven" without a period is ambiguous. A digital clock can give a 24-hour time.
            return null
        }
        val minutes = (hour * 60 + minute + 1440) % 1440
        return String.format(Locale.ROOT, "%02d:%02d", minutes / 60, minutes % 60)
    }
}

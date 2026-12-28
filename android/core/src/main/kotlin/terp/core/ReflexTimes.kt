package terp.core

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

    fun read(text: String): Step? {
        // “For this evening” can be a schedule. “Named evening” is a label.
        if (forTimeOfDayLabel.containsMatchIn(text) || forRecurrence.containsMatchIn(text)) return null
        if ("alarm" in text || text.startsWith("wake me ")) {
            val m = alarm.matchEntire(text) ?: return null
            val label = m.groupValues[2]
            if (unclear.containsMatchIn(label) || schedule.containsMatchIn(label)) return null
            return Step("do" to "alarm", "time" to (clock(m.groupValues[1]) ?: return null), "for" to label)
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
    private val compact = Regex("""(?<=\d)(?:h(?:rs?)?|m(?:ins?)?|s(?:ecs?)?)(?=$| |,|\d)""")
    private val unit = Regex(""" (hours?|hrs?|minutes?|mins?|seconds?|secs?)( and a half)?(?=$|,? )""")
    private val decimal = Regex("""\d{1,5}(?:\.\d{1,3})?""")
    private val join = Regex("^,? (?:and )?")

    /** Each unit can occur once, largest first. Nothing may follow the last unit. */
    private fun seconds(duration: String): Int? {
        var rest = compact.replace(duration) {
            when (it.value.first()) {
                'h' -> " hour "
                'm' -> " minute "
                else -> " second "
            }
        }.flat.replace(dash, " ").replace("half an hour", "half hour")
            .replace("half a minute", "half minute").replace("a half hour", "half hour")
            .replace("a quarter of an hour", "quarter hour").replace("a quarter hour", "quarter hour")
        var total = 0.0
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
                whole == "a" || whole == "an" -> 1.0
                whole == "half" && !half -> 0.5
                whole == "quarter" && !half -> 0.25
                decimal.matches(whole) -> whole.toDouble()
                else -> spokenInt(whole)?.toDouble() ?: return null
            }
            if (half && count % 1 != 0.0) return null
            total += (count + if (half) 0.5 else 0.0) * scale
            rest = rest.drop(m.range.last + 1)
            if (rest.isEmpty()) break
            rest = rest.replaceFirst(join, "")
            if (rest.isEmpty()) return null
        }
        return total.toInt().takeIf { total in 1.0..86400.0 && total == it.toDouble() }
    }

    private val suffix = Regex(""" ?(a\.? ?m\.?|p\.? ?m\.?|in the morning|in the afternoon|in the evening)$""")
    private val digital = Regex("""(\d{1,2}):(\d{2})""")
    private val past = Regex("(?:a )?(quarter|half|ten|twenty|five) (past|to) (.+)")

    private fun clock(text: String): String? {
        when (text) {
            "noon", "midday", "12 noon", "12 midday", "twelve noon", "twelve midday", "12:00 noon", "12:00 midday" -> return "12:00"
            "midnight", "12 midnight", "twelve midnight", "12:00 midnight" -> return "00:00"
        }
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
                hour = spokenInt(time.substringBefore(' ')) ?: return null
                val rest = time.substringAfter(' ', "")
                minute = spokenInt(rest.removePrefix("oh ")) ?: return null
                if (rest.startsWith("oh ") && minute >= 10) return null
            }
        }
        if (minute > 59) return null
        if (period != null) {
            if (hour !in 1..12) return null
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

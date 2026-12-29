package terp.core

// Short conjunctions may be part of a single word in an installed name.
internal fun unclearAppName(target: String, unclear: Regex, apps: List<AppInfo>): Boolean =
    unclear.findAll(target).any { match ->
        val i = match.range.first
        val j = match.range.last + 1
        val joined = when (match.value) {
            "o" -> target.getOrNull(j) == '\'' && target.getOrNull(j + 1)?.isLetter() == true
            "or", "i", "ve" -> target.getOrNull(i - 1) == '\'' && target.getOrNull(i - 2)?.isLetter() == true
            else -> false
        }
        !joined || apps.none { it.name.replace('’', '\'').equals(target, ignoreCase = true) }
    }

/** A small, whole-sentence subset of the Windows language tables. Each pattern has at most one
 * number, clock time or app name. Only app names may include arbitrary words. */
internal class ReflexWords(
    val language: String, numbers: String, more: String, please: String,
    stop: String, time: String, back: String, home: String,
    down: String, up: String, left: String, right: String, top: String, bottom: String,
    labels: String, louder: String, quieter: String, mute: String, unmute: String,
    volume: String, timer: String, seconds: String, minutes: String, hours: String, half: String,
    alarm: String, morning: String, afternoon: String, open: String
) {
    private val counts = buildMap<String, Int> {
        numbers.split('|').forEachIndexed { n, word -> put(word, n) }
        more.split('|').forEach { put(it.substringBefore('='), it.substringAfter('=').toInt()) }
    }

    private fun step(act: String, field: String, value: String) =
        Move.Do(listOf(Step("do" to act, field to value)))

    val fixed = buildMap<String, Move> {
        fun add(phrases: String, move: Move) {
            for (phrase in phrases.split('|')) {
                val previous = put(phrase, move)
                require(previous == null || previous == move)
            }
        }
        add(stop, Move.Stop)
        add(back, step("key", "keys", "back"))
        add(home, step("key", "keys", "home"))
        add(down, step("scroll", "way", "down"))
        add(up, step("scroll", "way", "up"))
        add(left, step("scroll", "way", "left"))
        add(right, step("scroll", "way", "right"))
        add(top, step("scroll", "way", "top"))
        add(bottom, step("scroll", "way", "bottom"))
        add(labels, Move.Numbers)
        add(louder, step("phone", "act", "louder"))
        add(quieter, step("phone", "act", "quieter"))
        add(mute, step("phone", "act", "mute"))
        add(unmute, step("phone", "act", "unmute"))
    }

    private val times = time.split('|')
    private val polite = if (language == "zh" || language == "ja") {
        Regex("^(?:$please)[、，]? *| *[、，]?(?:$please)$")
    } else Regex("^(?:$please)[,،]? |[,،]? (?:$please)$")
    private val level = Regex(volume.replace("{n}", "(.{1,35}?)"))
    private val duration = Regex(timer.replace("{n}", "(.{1,35}?)").replace("{unit}", "($seconds|$minutes|$hours)"))
    private val second = Regex(seconds)
    private val minute = Regex(minutes)
    private val halfHour = Regex(half)
    private val wake = Regex(alarm.replace("{time}", "(.{1,35}?)"))
    private val am = Regex(morning)
    private val pm = Regex(afternoon)
    private val launch = Regex(open.replace("{x}", """([\p{L}\p{N}][\p{L}\p{N}\p{M} .'-]{0,69}?)"""))

    fun number(value: String): Int? =
        counts[value.replace('\u02bc', '\'').replace('\u2019', '\'')]
            ?: value.takeIf { it.length <= 5 && it.all(Char::isDigit) }?.toIntOrNull()

    private fun clock(value: String): String? {
        // At the start of Dutch 's ochtends a keyboard may choose an opening quote.
        val period = value.replace('‘', '\'')
        val early = am.find(period)
        val late = pm.find(period)
        if (early != null && late != null) return null
        val raw = when {
            early != null -> value.removeRange(early.range)
            late != null -> value.removeRange(late.range)
            else -> value
        }.trim()
        val digits = if (digital.matches(raw)) {
            buildString { for (c in raw) if (c == ':') append(c) else append(c.digitToInt()) }
        } else number(raw)?.toString() ?: return null
        if (early == null && late == null) return digits
        if (digits.substringBefore(':').toIntOrNull() == 12) return null
        return digits + if (early != null) " am" else " pm"
    }

    fun read(text: String, apps: List<AppInfo>, now: () -> Move.Tell): Move? {
        val local = if (language == "tr") text.replace("i\u0307", "i") else text
        val s = local.replace(polite, "")
        fixed[s]?.let { return it }
        if (s in times) return now()
        level.matchEntire(s)?.let {
            val n = number(it.groupValues[1])?.takeIf { n -> n in 0..100 } ?: return null
            return Move.Do(listOf(Step("do" to "phone", "act" to "volume", "to" to n)))
        }
        if (halfHour.matches(s)) return timed("timer for 30 minutes")
        duration.matchEntire(s)?.let {
            val n = number(it.groupValues[1]) ?: return null
            val name = it.groupValues[2]
            val unit = when {
                second.matches(name) -> "seconds"
                minute.matches(name) -> "minutes"
                else -> "hours"
            }
            return timed("timer for $n $unit")
        }
        wake.matchEntire(s)?.let {
            return timed("alarm at ${clock(it.groupValues[1]) ?: return null}")
        }
        arithmetic.matchEntire(s)?.let {
            val a = number(it.groupValues[1]) ?: return null
            val b = number(it.groupValues[3]) ?: return null
            return sumAnswer("$a ${it.groupValues[2]} $b")?.let { answer -> Move.Tell(answer.replace("About ", "≈ ")) }
        }
        if (apps.isEmpty()) return null
        val match = launch.matchEntire(s) ?: return null
        val target = match.groupValues.drop(1).firstOrNull { it.isNotEmpty() } ?: return null
        if (unclearAppName(target, unclear, apps) || target.last() in " .'-") return null
        val app = Words.app(target, apps) ?: return null
        return step("open", "app", Reflexes.openTarget(target, app, apps))
    }

    private fun timed(command: String) = ReflexTimes.read(command)?.let { Move.Do(listOf(it)) }

    companion object {
        private val digital = Regex("""\p{Nd}{1,2}:\p{Nd}{2}""")
        private val arithmetic = Regex("""(.{1,35}?) ?([+*/×÷−-]) ?(.{1,35})""")
        // Even a matching app label must not turn a refusal or two commands into a launch.
        private val unclear = Regex(
            """(?<![\p{L}\p{M}\p{N}])(?:and|then|or|don't|not|never|no|if|en|dan|of|niet|geen|nooit|i|ani|nie|albo|og|eller|ikke|inte|och|""" +
                """ve|veya|değil|hayır|и|или|не|ни|никогда|і|та|або|ні|ніколи|و|لا|ليس|ثم|أو|मत|नहीं|और|या|""" +
                """atau|jangan|tidak|lalu|không|đừng|và|rồi|hay)(?![\p{L}\p{M}\p{N}])|不要|别|別|然后|然後|和|と|ない|말고|않고|그리고"""
        )
    }
}

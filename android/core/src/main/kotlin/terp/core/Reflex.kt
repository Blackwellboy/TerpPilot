package terp.core

import java.time.LocalTime

/** Short commands that need no model. */
sealed interface Move {
    /** Steps like a brain would write them. They go through the same gate. [said]: what to tell afterwards, or "" for what the steps tell themselves. */
    data class Do(val steps: List<Step>, val said: String = "") : Move {
        internal var line: Line? = null
            private set
        internal constructor(steps: List<Step>, line: Line) : this(steps, line.toString()) { this.line = line }
    }
    /** An answer that is known right away: the time, the battery, a sum. */
    data class Tell(val words: String) : Move {
        internal var line: Line? = null
            private set
        internal constructor(line: Line, english: String = line.toString()) : this(english) { this.line = line }
    }
    /** Something that stays with the user, or cannot be matched safely. */
    data class Refuse(val words: String) : Move {
        internal var line: Line? = null
            private set
        internal constructor(line: Line) : this(line.toString()) { this.line = line }
    }
    /** Several have that name: show numbers. */
    data class Which(val rows: List<Row>) : Move
    enum class State : Move { NEXT_ALARM, BLUETOOTH, TIMER_LEFT }
    data object Numbers : Move
    data object Undo : Move
    data object Stop : Move
}

object Reflexes {
    private val start = Regex("^(?:(?:hey|ok|okay|terp ?pilot|terp|please|just|can you|could you|would you|will you|i want you to|i need you to),? )+", RegexOption.IGNORE_CASE)
    private val end = Regex("(?:,? (?:please|for me|thanks|thank you))+$", RegexOption.IGNORE_CASE)

    // Keep the original case of a path or query, and never discard a negative.
    private fun plain(text: String) = unwrapped(text.flat.replace('’', '\''))
    private fun unwrapped(text: String) = text.removeSuffix(".").removeSuffix("!")
        .removeSuffix("?").replace(start, "").replace(end, "")

    private fun move(act: String, vararg fields: Pair<String, Any?>) = Move.Do(listOf(Step("do" to act, *fields)))
    private fun phone(act: String) = move("phone", "act" to act)
    private fun key(keys: String) = move("key", "keys" to keys)
    private fun scroll(way: String) = move("scroll", "way" to way)

    private const val BIT = "(?: (?:a little(?: bit)?|a bit|a little more|some more|more|again|further))?"
    private const val VOLUME = "(?:(?:the |my )?(?:(?:media |phone |system |audio )?(?:volume|sound|music)|audio|media))"
    private const val LIGHT = "(?:(?:the |my )?(?:screen |display )?brightness)"
    private const val DISPLAY = "(?:the |my )?(?:screen|display)"
    private const val LITTLE = "(?:a little(?: bit)? |a bit )?"
    private const val CHANGE = "(?: (?:a notch|one notch|a touch)|$BIT)"
    private const val MUSIC = "(?: (?:it|(?:my |the |this )?(?:music|song|track|video|podcast|playback)))?"
    private const val TORCH = "(?:the |my )?(?:(?:phone(?:'s)? )?(?:flash ?light|torch)|phone(?:'s)? light)"
    private const val SHOW = "(?:go to|take me to|show(?: me)?|open(?: up)?|bring up|pull up|see|let me see)"
    private const val PRESS = "(?:press|hit|push) (?:the )?"
    private const val NOTICES = "(?:the |my )?notifications?(?: (?:panel|shade|drawer|bar|tray|cent(?:er|re)))?"
    private const val QUICK = "(?:the |my )?quick (?:settings(?: panel)?|panel)"
    private const val BATTERY = "(?:the |my )?(?:phone(?:'s)? )?battery"
    private const val QUIET = "(?:do not disturb|do-not-disturb|dnd)(?: mode)?"
    private const val RINGER_TARGET = "(?:(?:the |my |this )?(?:phone|device|ringer|ringtone|sound)|it)"

    private val fixed = listOf(
        "stop|cancel|never ?mind|stop (?:that|now|listening)|that's enough" to Move.Stop,
        "undo(?: (?:it|that|this|the last (?:action|step)))?|take (?:it|that) back" to Move.Undo,
        "(?:show|give|put)(?: me)?(?: the)? (?:numbers|hints|labels)(?: (?:on|for|over) (?:everything|the screen|the buttons))?|number (?:everything|the buttons)|what can i (?:tap|press|click)|numbers" to Move.Numbers,
        "(?:(?:go|take me|navigate) )?back(?: (?:once|one|(?:a|one) (?:page|step|screen)))?|(?:go )?one (?:screen|step|page) back" to key("back"),
        "(?:(?:go |take me )?back|return|go|take me) to (?:the |my )?(?:previous|last) (?:screen|page)|${PRESS}back(?: button| key)?" to key("back"),
        "(?:go (?:back )?|return |back to )?home|${PRESS}home(?: button| key)?" to key("home"),
        "(?:(?:$SHOW|return to|(?:go |take me |get me )?back to|get me to) )?(?:the |my )?(?:phone's )?home ?screen" to key("home"),
        "(?:(?:$SHOW|switch to) )?(?:the |my )?(?:(?:recents|(?:recent|open) app(?:s|lications))(?: screen| list)?|(?:app|task) switcher|(?:app )?overview(?: screen)?|multitasking screen)" to key("recents"),
        "$PRESS(?:recents|recent apps|overview) (?:key|button)" to key("recents"),
        "(?:(?:$SHOW|expand|(?:pull|bring|swipe|drag|drop) down) )?$NOTICES|(?:pull|swipe|drag) $NOTICES down" to key("notifications"),
        "(?:(?:$SHOW|expand|(?:pull|bring|swipe|drag|drop) down) )?$QUICK|(?:pull|swipe|drag) $QUICK down" to key("quick settings"),
        "(?:hide|close|dismiss|put away) (?:the |my )?keyboard" to key("close keyboard"),
        "(?:press|hit) enter" to key("enter"),
        "(?:take |grab |capture )?(?:a |the )?screen ?shot|capture (?:the )?screen" to phone("screenshot"),
        "lock (?:my|the|this) (?:phone|screen|device)" to phone("lock"),
        "(?:(?:turn|switch) (?:on $QUIET|$QUIET on)|enable $QUIET)(?: right now)?" to phone("do not disturb on"),
        "(?:(?:turn|switch) (?:off $QUIET|$QUIET off)|disable $QUIET)(?: right now)?" to phone("do not disturb off"),
        "(?:(?:check|show(?: me)?|tell me) )?(?:$BATTERY(?: (?:level|percent|percentage|status|left|remaining|charge))?|(?:my |the )?remaining battery)" to phone("battery"),
        "what(?:'s| is) $BATTERY(?: (?:level|percentage|status|charge))?(?: at)?|what percent(?:age)? is $BATTERY(?: at)?" to phone("battery"),
        "how much (?:battery|charge) (?:is (?:there )?(?:left|remaining)|(?:do i have|have i got|does my phone have)(?: left| remaining)?)|how much battery" to phone("battery"),
        "tell me how much (?:battery|charge) i have(?: left| remaining)?" to phone("battery"),
        "(?:when|what(?: time)?)(?:'s| is) (?:my |the )?next alarm" to Move.State.NEXT_ALARM,
        "is (?:my )?bluetooth (?:on|off|enabled|disabled)" to Move.State.BLUETOOTH,
        "how (?:long|much time) (?:is )?(?:left|remaining) on (?:my|the|this) timer" to Move.State.TIMER_LEFT,
        "(?:scroll |go )?(?:all the way |back )?(?:up )?to (?:the )?(?:very )?top(?: of (?:the|this) (?:page|list|screen))?|(?:scroll|go) all the way up" to scroll("top"),
        "(?:scroll |go )?(?:all the way )?(?:down )?to (?:the )?(?:very )?bottom(?: of (?:the|this) (?:page|list|screen))?|(?:scroll|go) all the way down" to scroll("bottom"),
        "scroll$BIT|(?:scroll|page|go)(?: back)? down$BIT|scroll$BIT down" to scroll("down"),
        "(?:scroll|page|go)(?: back)? up$BIT|scroll$BIT up" to scroll("up"),
        "scroll left$BIT" to scroll("left"),
        "scroll right$BIT" to scroll("right"),
        "(?:(?:turn|put|bump) (?:$VOLUME|it) up|(?:turn|pump|bump) up $VOLUME|(?:raise|increase) $VOLUME|volume up|(?:make (?:it|$VOLUME) $LITTLE)?louder)$CHANGE" to phone("louder"),
        "(?:(?:turn|put|bring) (?:$VOLUME|it) down|(?:turn|bring) down $VOLUME|(?:lower|reduce|decrease) $VOLUME|volume down|(?:make (?:it|$VOLUME) $LITTLE)?(?:quieter|softer))$CHANGE" to phone("quieter"),
        "a (?:bit|little(?: bit)?) louder" to phone("louder"),
        "a (?:bit|little(?: bit)?) (?:quieter|softer)" to phone("quieter"),
        "mute(?: (?:it|$VOLUME|the phone))?" to phone("mute"),
        "unmute(?: (?:it|$VOLUME|the phone))?" to phone("unmute"),
        "(?:put|set|switch) $RINGER_TARGET (?:on|to) vibrate(?: mode)?|switch to vibrate(?: mode)?|(?:(?:turn|switch) on |enable )?vibrate mode" to phone("vibrate"),
        "(?:put|set|switch) $RINGER_TARGET (?:on|to) silent(?: mode)?|switch to silent(?: mode)?|(?:(?:turn|switch) on |enable )?silent mode|silence (?:the |my |this )?phone" to phone("silent"),
        "(?:put|set|switch) $RINGER_TARGET (?:on|to) ring(?: mode)?|switch to ring(?: mode)?|(?:turn|switch) (?:off (?:silent|vibrate) mode|(?:silent|vibrate) mode off)|disable (?:silent|vibrate) mode|(?:turn|switch) (?:on (?:the |my )?ringer|(?:the |my )?ringer on)|unmute (?:the |my )?ringer" to phone("ring"),
        "(?:turn $LIGHT up|(?:turn|bring) up $LIGHT|(?:raise|increase) $LIGHT|brightness up|(?:make (?:it|$DISPLAY) $LITTLE)?brighter|brighten (?:up )?$DISPLAY)$CHANGE" to phone("brighter"),
        "(?:turn $LIGHT down|(?:turn|bring) down $LIGHT|(?:lower|decrease|reduce) $LIGHT|brightness down|(?:make (?:it|$DISPLAY) $LITTLE)?(?:darker|dimmer)|(?:darken|dim) $DISPLAY)$CHANGE" to phone("darker"),
        "(?:(?:turn|switch|put) )?$TORCH on|(?:turn|switch|put) on $TORCH|enable $TORCH" to phone("flashlight on"),
        "(?:(?:turn|switch|shut) )?$TORCH off|(?:turn|switch|shut) off $TORCH|disable $TORCH" to phone("flashlight off"),
        "(?:turn|switch) (?:$TORCH on|on $TORCH) again" to phone("flashlight on"),
        "(?:turn|switch) (?:$TORCH off|off $TORCH) again" to phone("flashlight off"),
        "(?:play|resume|unpause)$MUSIC|start (?:the )?music" to phone("play"),
        "pause$MUSIC|stop (?:the |my )?(?:music|song|track|playback)" to phone("pause"),
        "(?:next|skip)(?: (?:to the |this |the )?(?:next )?(?:song|track))|skip(?: this| this one)?" to phone("next"),
        "(?:previous|last) (?:song|track)|go back a (?:song|track)|go to (?:the )?previous (?:song|track)" to phone("previous"),
        "navigate (?:to )?home|(?:get |give me )?directions (?:to )?home|drive (?:me )?home" to move("navigate", "to" to "home", "how" to "drive"),
        "walk (?:me )?home|walking directions home" to move("navigate", "to" to "home", "how" to "walk"),
        "bike home|cycle home|cycling directions home" to move("navigate", "to" to "home", "how" to "bike"),
    ).map { (pattern, action) -> Regex(pattern) to action }

    private val time = Regex(
        "(?:(?:(?:tell me |give me |show me |read me |do you have |have you got |what(?:'s| is) )?the )?(?:current |local )?time|" +
            "(?:tell me )?what time is it|(?:tell me|do you know) what time it is|what time do you have)(?: now| right now| here| locally| at the moment)?"
    )
    private val level = Regex("(?:(?:set|turn|put|change) )?($VOLUME|$LIGHT) (?:(?:(?:up|down|back) )?(?:to|at) )?([a-z0-9 -]+?)(?: ?%| per ?cent)?")
    private val settings = Regex("$SHOW (?:the |my )?(.+?)(?: settings| in settings)")
    private val directPage = Regex("$SHOW (?:the |my )?(battery saver|power saving(?: mode)?|sounds? (?:and|&) vibration|default apps|about (?:(?:this |my )?phone|(?:this |my )?device))")
    private val where = Regex("where (?:do|can) i change (?:the |my )?(.+?)\\? (?:take me there|show me)")
    private fun settingsTopic(s: String) = (settings.matchEntire(s) ?: directPage.matchEntire(s) ?: where.matchEntire(s))?.groupValues?.get(1)
    private fun settingsPage(raw: String): String? {
        val s = raw.removeSuffix(" right now")
        return when (val topic = settingsTopic(s)) {
            "android", "system" -> if (s.endsWith(" settings")) "" else null
            "wi-fi", "wi fi", "wifi" -> "wifi"
            "battery saver", "power saving", "power saving mode" -> "battery"
            "sound", "sound and vibration", "sound & vibration", "sounds and vibration", "sounds & vibration" -> "sound"
            "security", "security and privacy" -> "security"
            "default apps" -> "default apps"
            "about phone", "about this phone", "about my phone", "about device", "about this device", "about my device" -> "about phone"
            "date", "time", "date and time", "date & time" -> "date and time"
            "language", "languages" -> "language"
            "network", "network and internet", "network & internet", "internet" -> "network"
            "account", "accounts" -> "accounts"
            "notification", "notifications" -> "notifications"
            "battery", "bluetooth", "display", "apps", "location", "accessibility", "storage", "keyboard", "privacy", "data usage" -> topic
            else -> null
        }
    }

    /** Does the app in front, rather than Android's Settings, show a control for the settings that were asked for? */
    internal fun settingHere(said: String, page: Seen): Boolean {
        if (page.pack == "com.android.settings") return false
        val topic = settingsTopic(plain(said).lowercase().removeSuffix(" right now")) ?: return false
        if (topic == "android" || topic == "system") return false
        return page.rows.any { !it.secret && it.kind.pressable && it.name.flat.lowercase() in setOf(topic, "$topic settings") }
    }

    private val press = Regex("(?:click|press|tap|hit|push|select|choose)(?: on)? (?:the )?(.+)")
    private val kind = Regex(" (button|link|tab|option|icon|checkbox|menu)$")
    private val launch = Regex("(?:open(?: up)?|launch|start|switch(?: back| over)? to|go(?: back)? to|bring up|pull up|take me to) ((?:the |my )?)(.+)")
    private val packageId = Regex("""(?:net|io|dev|me|app)(?:\.[a-z][a-z0-9_]*){2,}""", RegexOption.IGNORE_CASE)
    private val showVault = Regex("(?:show(?: me)?|view|see|let me see) ((?:the |my )?)(.+)")
    private val recordVoice = Regex("(?:start|make|begin|record|take) (?:a |new )?(?:voice|audio) (?:recording|memo|note)|record (?:a )?(?:voice|audio)")
    private val unclear = Regex("""\b(?:and|then|but|or|not|never|don't|dont|if|unless|instead|except|without|before|after|when|until)\b|[,;!?]""")

    private fun candidates(raw: String, apps: List<AppInfo>): Pair<String, List<AppInfo>> {
        val exact = Words.apps(raw, apps)
        if (exact.isNotEmpty()) return raw to exact
        if (raw.endsWith(" app", ignoreCase = true)) {
            val trimmed = raw.dropLast(4)
            val hits = Words.apps(trimmed, apps)
            if (hits.isNotEmpty()) return trimmed to hits
        }
        return raw to emptyList()
    }

    private fun launchMatches(text: String, s: String, apps: List<AppInfo>): Pair<String, List<AppInfo>>? {
        val match = launch.matchEntire(s) ?: return null
        val prefix = match.groupValues[1]
        val bare = match.groupValues[2]
        val full = prefix + bare
        if (full.length > 70) return null
        val fullRaw = text.takeLast(full.length)
        val bareRaw = text.takeLast(bare.length)
        val first = candidates(fullRaw, apps)
        if (first.second.isNotEmpty()) return first
        if (prefix.isNotEmpty()) {
            val second = candidates(bareRaw, apps)
            if (second.second.isNotEmpty()) return second
        }
        return bareRaw to emptyList()
    }

    internal fun openTarget(spoken: String, app: AppInfo, apps: List<AppInfo>): String =
        Words.launchName(spoken, app, apps)

    // App and button matching discard punctuation. Check the original request before dispatch or splitting.
    private val questionMark = Regex("[?？؟﹖⁇⁈⁉‽❓❔]")
    private fun actionQuestion(said: String) =
        questionMark.containsMatchIn(said) && Words.wantsWords(questionMark.replace(said, "?"))

    // "Where can I change Bluetooth? Show me." ends in a direction. "Show me?" does not.
    private fun settingsFollowUp(said: String) =
        where.matches(plain(said).lowercase().removeSuffix(" right now")) && questionMark.findAll(said).count() == 1

    /** The move for this request, or nothing: then a brain gets it. Never guesses. [apps]: what is installed. */
    fun read(said: String, screen: Screen?, apps: List<AppInfo>): Move? {
        val move = shortcut(said, screen, apps) ?: return null
        // A question can ask about an action. Keep questions inside drafts, typed text and searches literal.
        if (actionQuestion(said) && (move == Move.Undo || move is Move.Do && move.steps.any {
            when (it.act) {
                "phone" -> it.string("act") != "battery"
                "settings" -> !settingsFollowUp(said)
                "open", "click", "key", "scroll", "alarm", "timer", "dial", "navigate" -> true
                else -> false
            }
        })) return null
        return move
    }

    private fun shortcut(said: String, screen: Screen?, apps: List<AppInfo>): Move? {
        if (said.length > 320 || ".." in said || '…' in said) return null
        val text = plain(said)
        val s = text.lowercase()
        if (s.isEmpty()) return null
        if (press.matches(s) && actionQuestion(said)) return null
        fixed.firstOrNull { it.first.matches(s) }?.let { return it.second }
        settingsPage(s)?.let { return move("settings", "page" to it) }
        // Quoted words are data. Keep their spacing, punctuation and case.
        val literal = if ('"' in said || '“' in said) unwrapped(said.trim()) else text
        ReflexForms.read(literal, screen)?.let { return Move.Do(listOf(it)) }
        val search = if ('‘' in said || " '" in said) unwrapped(said.trim()) else literal
        // Normalize the command before an opening quote, never the quoted search itself.
        val quote = search.indexOfAny(charArrayOf('"', '“', '‘', '\''))
        val request = if (quote > 0) search.take(quote).replace(Regex(" {2,}"), " ") + search.drop(quote) else search
        ReflexApps.read(literal, request)?.let { return Move.Do(listOf(it)) }
        if (ReflexApps.unknownPlayer(literal)) return Move.Tell(Line(Line.Key.UNKNOWN_MUSIC_APP))
        if (time.matches(s)) return Move.Tell(Line(Line.Key.TIME_IS, Line.Time(LocalTime.now())))
        ReflexWorldTime.read(s)?.let { return it }
        ReflexDates.read(s)?.let { return Move.Tell(it) }
        ReflexTimes.guidance(s)?.let { return it }
        ReflexMeasures.read(text)?.let { return it }
        level.matchEntire(s)?.let {
            val name = if (it.groupValues[1].endsWith("brightness")) "brightness" else "volume"
            val n = when (val value = it.groupValues[2]) {
                "max", "maximum", "full" -> 100
                "half", "halfway", "half way" -> 50
                else -> spokenInt(value)?.takeIf { it in 0..100 }
            }
            if (n != null && name == "volume" && Gate.volumeChoice(screen, it.groupValues[1].removePrefix("the ").removePrefix("my ")))
                return Move.Tell(Line(Line.Key.CLARIFY_VOLUME))
            if (n != null) return move("phone", "act" to name, "to" to n)
        }
        (ReflexTimes.wakeTimer(s) ?: ReflexTimes.read(s))?.let { return Move.Do(listOf(it)) }
        sumAnswer(s)?.let {
            return if (it.startsWith("About ")) Move.Tell(Line(Line.Key.ABOUT_NUMBER, it.removePrefix("About "))) else Move.Tell(it)
        }
        ReflexLanguages.read(s, apps)?.let { return it }
        ReflexPlaces.search(request)?.let { return move("go", "url" to it) }
        press.matchEntire(s)?.let {
            if (unclear.containsMatchIn(s) || screen == null || screen.closed != null || screen.partial) return null
            val want = it.groupValues[1]
            val rows = screen.rows
            val hits = Words.find(want, rows).ifEmpty {
                val suffix = kind.find(want) ?: return null
                val type = suffix.groupValues[1]
                val candidates = if (type == "option" || type == "icon") rows else rows.filter { row -> row.kind.word == type }
                Words.find(want.take(suffix.range.first), candidates)
            }
            return when (hits.size) {
                0 -> null
                1 -> move("click", "id" to hits.single().id)
                else -> Move.Which(hits.sortedWith(compareBy({ row -> row.box.top }, { row -> row.box.left })))
            }
        }
        if (recordVoice.matches(s)) {
            if (apps.isEmpty()) return null
            val recorders = Words.recorder(apps)
            if (recorders.isEmpty()) return Move.Refuse(Line(Line.Key.NO_VOICE_RECORDER))
            val app = recorders.singleOrNull() ?: return null
            return Move.Do(listOf(Step("do" to "open", "app" to openTarget(app.name, app, apps))),
                Line(Line.Key.APP_OPEN_NOT_RECORDING, app.name))
        }
        showVault.matchEntire(s)?.let {
            val bare = it.groupValues[2]
            if (bare.length <= 70 && !unclear.containsMatchIn(bare)) {
                val bareRaw = text.takeLast(bare.length).let { raw -> if (bare.endsWith(" app")) raw.dropLast(4) else raw }
                Words.vaultLine(bareRaw, apps)?.let { why -> return Move.Refuse(why) }
            }
        }
        val match = launch.matchEntire(s) ?: return null
        val bare = match.groupValues[2]
        val raw = text.takeLast(bare.length)
        // An absent package in "launch net.example.notes" must not become a web request.
        // Keep explicit web addresses and ordinary "open" or "go to" requests intact.
        val byPackage = s.startsWith("launch ") && packageId.matches(raw)
        if (!byPackage && !s.startsWith("switch") && !s.startsWith("start") && apps.none { it.pack == raw }) {
            ReflexPlaces.site(raw)?.let {
                if (ReflexApps.searchApp(it) != null) return move("go", "url" to it, "address" to true)
                return move("go", "url" to it)
            }
        }
        val (spoken, hits) = launchMatches(text, s, apps) ?: return null
        if (hits.isNotEmpty()) {
            val app = hits.singleOrNull()
            if (app != null) {
                Words.vaultLine(app.pack, apps)?.let { return Move.Refuse(it) }
                return move("open", "app" to openTarget(spoken, app, apps))
            }
            if (hits.any { Words.vaultLine(it.pack, apps) != null }) {
                return Move.Refuse(Words.vaultLine(spoken, apps) ?: Line(Line.Key.OPEN_THAT_APP_YOURSELF))
            }
            return null
        }
        val bareLower = bare.removeSuffix(" app")
        if (!unclear.containsMatchIn(bareLower)) {
            val rawName = text.takeLast(bare.length).let { raw -> if (bare.endsWith(" app")) raw.dropLast(4) else raw }
            Words.vaultLine(rawName, apps)?.let { return Move.Refuse(it) }
        }
        return null
    }

    private val separator = Regex("""(?:,? (?:and then|and|then),? |[,.;] )""", RegexOption.IGNORE_CASE)
    private val simpleApp = Regex("(?:open|launch|switch to|go to) (?:the )?(?:maps|settings|camera|calendar|clock|messages|contacts|chrome|gmail|you ?tube|spotify|photos|calculator|notes|gallery|my files|files|phone|voice recorder)(?: app)?")

    // Do not let a planner hunt around the launcher for a missing or ambiguous app.
    fun launchOnly(said: String): Boolean {
        val s = plain(said).lowercase()
        val name = launch.matchEntire(s)?.groupValues?.get(2) ?: return false
        return simpleApp.matches(s) || name.endsWith(" app") || s.startsWith("launch ")
    }

    private val theOne = Regex("^(?:the )?(.+?)(?: (?:one|app))?$", RegexOption.IGNORE_CASE)

    /** Save this question until the user replies. Discard it on Stop, cancellation or a new task. */
    class AppChoice internal constructor(internal val line: Line, offered: List<AppInfo>, private val recorder: Boolean) {
        val question: String get() = line.toString()
        private val options = offered.toList()

        /** The returned step still goes through the normal gate. */
        fun answer(reply: String, current: List<AppInfo>): Move.Do? {
            val app = named(reply, options, current) ?: return null
            val steps = listOf(Step("do" to "open", "app" to app.pack))
            return if (recorder) Move.Do(steps, Line(Line.Key.APP_OPEN_NOT_RECORDING, app.name)) else Move.Do(steps)
        }
    }

    /** Resolve only this answer: one of the names in the question, or only its maker. Anything else is a request of its own. */
    private fun named(reply: String, options: List<AppInfo>, current: List<AppInfo>): AppInfo? {
        if (reply.length > 320 || questionMark.containsMatchIn(reply) || ".." in reply || '…' in reply) return null
        if (reply.trim().firstOrNull() in listOf('"', '“', '‘', '\'')) return null
        val text = plain(reply)
        val s = text.lowercase()
        if (s.isEmpty() || unclear.containsMatchIn(s) || s in setOf("stop", "cancel", "no", "neither")) return null
        val said = launchMatches(text, s, options)?.first ?: text
        val short = theOne.matchEntire(said)?.groupValues?.get(1) ?: said
        val name = listOf(said, short).firstOrNull { Words.app(it, options) != null }
        val app = (if (name != null) Words.app(name, options) else options.filter { Words.maker(it).equals(short, true) }.singleOrNull()) ?: return null
        // By now another app can have that name, or be the only one left with it.
        val live = Words.app(name ?: app.pack, current) ?: return null
        if (app.pack.isBlank() || app.pack != live.pack || app.name != live.name) return null
        return live.takeIf { Words.app(app.pack, current) == live && Words.vaultLine(app.pack, current) == null }
    }

    /** The installed apps that tie on [said] without a default. */
    fun tied(said: String, apps: List<AppInfo>): List<AppInfo> {
        if (apps.isEmpty() || said.length > 320 || ".." in said || '…' in said) return emptyList()
        val text = plain(said)
        val s = text.lowercase()
        val hits = if (recordVoice.matches(s)) Words.recorder(apps) else launchMatches(text, s, apps)?.second.orEmpty()
        return hits.takeIf { it.size > 1 }.orEmpty()
    }

    /** Question when two or more installed apps tie on [said] without a default. */
    fun appChoice(said: String, apps: List<AppInfo>): AppChoice? {
        val tied = tied(said, apps)
        return AppChoice(Words.clarifyLine(tied, apps) ?: return null, tied, recordVoice.matches(plain(said).lowercase()))
    }

    fun clarifyAppLine(said: String, apps: List<AppInfo>): Line? = appChoice(said, apps)?.line

    fun clarifyApp(said: String, apps: List<AppInfo>): String? = appChoice(said, apps)?.question

    /** The answer to a question about the apps in [tied]. */
    fun chosen(said: String, tied: List<AppInfo>, apps: List<AppInfo>): Move? = named(said, tied, apps)?.let { move("open", "app" to it.pack) }

    fun hasJoin(said: String): Boolean =
        said.length <= 320 && ".." !in said && '…' !in said && separator.containsMatchIn(said.flat)

    private val pointing = Regex(
        "(?:pick|open|tap|press|hit|click|choose|select|use|show|find)(?: on| me)? " +
            "(?:it|(?:this|that)(?: one| item| option| button| link)?|" +
            "the one(?: i (?:meant|want))?(?: in (?:my )?(?:contacts|messages|photos|files|calendar))?)"
    )

    fun clarificationLine(said: String): Line? {
        val text = plain(said).lowercase()
        if (pointing.matches(text)) return Line(Line.Key.CLARIFY_WHICH_ONE)
        if (ReflexDates.impossible(text)) return Line(Line.Key.CLARIFY_BAD_DATE)
        return null
    }

    fun clarification(said: String): String? = clarificationLine(said)?.toString()

    private fun standalone(part: String, apps: List<AppInfo>): Boolean {
        val text = plain(part)
        val s = text.lowercase()
        if (s.isBlank() || actionQuestion(part)) return false
        if (simpleApp.matches(s)) return true
        if (fixed.any { (rule, move) -> move is Move.Do && rule.matches(s) }) return true
        if (time.matches(s) || sumAnswer(s) != null) return true
        if (ReflexTimes.read(s)?.string("for") == "") return true
        if (level.matches(s) && read(s, null, emptyList()) != null) return true
        if (apps.isNotEmpty() && launch.matches(s)) {
            val (_, hits) = launchMatches(text, s, apps) ?: return false
            val app = hits.singleOrNull() ?: return false
            return Words.vault(app.pack, apps) == null
        }
        return false
    }

    /** Only split complete commands. A search, label or dictated message may itself contain "and open". */
    fun split(said: String, apps: List<AppInfo> = emptyList()): List<String> {
        if (said.length > 320 || ".." in said || '…' in said) return listOf(said)
        val text = said.flat
        val joins = separator.findAll(text).toList()
        if (joins.size !in 1..8) return listOf(said)
        if (actionQuestion(said)) return listOf(said)
        // Keep the "and" in a duration or sum if it belongs to the same command.
        val parts = mutableListOf<String>()
        var end = text.length
        for (join in joins.asReversed()) {
            val tail = text.substring(join.range.last + 1, end)
            if (standalone(tail, apps)) {
                parts.add(tail)
                end = join.range.first
            }
        }
        val first = text.take(end)
        if (parts.size !in 1..4 || !standalone(first, apps)) return listOf(said)
        return listOf(first) + parts.asReversed()
    }

    private val chosen = Regex("^(?:(?:click|press|tap|hit|open|choose|take|select|pick|use|it's|it is|i mean|i want)(?: on)? )?(?:the )?(?:number |option |# ?)?")
    private val ordinals = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split(" ")
    private val numbered = "1st 2nd 3rd 4th 5th 6th 7th 8th 9th 10th 11th 12th".split(" ")

    /** While numbers are shown: which one was said, from 1. */
    fun pick(said: String, of: Int): Int? {
        if (of < 1 || said.length > 100) return null
        val s = plain(said).lowercase().replaceFirst(chosen, "")
        val n = spokenInt(s) ?: when (val name = s.removeSuffix(" one")) {
            "last", "bottom", "lowest" -> of
            "top", "upper" -> 1
            else -> maxOf(ordinals.indexOf(name), numbered.indexOf(name)) + 1
        }
        return n.takeIf { it in 1..of } ?: Answers.number(said, of)
    }
}

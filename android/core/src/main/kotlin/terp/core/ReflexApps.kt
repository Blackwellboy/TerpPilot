package terp.core

/** Only literal requests. Never fill in an app, address or search from the screen. */
object ReflexApps {
    private fun pattern(rule: String) = Regex(rule, RegexOption.IGNORE_CASE)
    private val camera = pattern("(?:take|snap|capture) (?:a |one )?(?:photo|picture|photograph)")
    private val video = pattern("(?:take|record|shoot|capture) (?:a )?video|open (?:the )?video camera")
    private val clock = pattern("(?:(?:open|show(?: me)?|view|list) (?:the |my )?)?(alarms|timers|stop ?watch)")
    private const val PLAYER = "(?:on|using|in|through|via|with|from)"
    private const val INSIDE = "(?:inside|within)"
    private val play = pattern("play (.+?)(?: +(?:$PLAYER|$INSIDE) +(spotify|you ?tube music|apple music|the music app))?")
    private val unknownPlayer = pattern("play (.+?) $PLAYER ([\\p{L}0-9'-]+(?: [\\p{L}0-9'-]+){0,3})")
    private val notMusic = pattern("""\b(?:$PLAYER|games?|chess|cards|videos?|voicemail|messages?|recordings?|next|previous|again|later|tomorrow|tonight|some|for|at|to|store|queue|louder|quieter|volume|pause|stop|back|button|alarm|timer)\b""")
    private val qualifier = pattern("""\b(?:using|with|on|by|from|tomorrow|later|next|via|at|in)\b""")
    // "Inside Out" and "Within Temptation" are titles. "Jazz within Tidal" names a player.
    private val insidePlayer = pattern("""\S $INSIDE \S""")
    // A step for directions only carries a place and one way to travel.
    private val takingTransit = pattern("""\S taking (?:(?:a|the) )?(?:public transport(?:ation)?|bus|train|subway|metro|tram|ferry)\b""")
    private val routeLimit = pattern("""\S (?:inside|within|avoid|avoiding|through|past|leaving|departing|arriving|every|fastest|quickest|shortest|scenic)\b|\b(?:walking|cycling|biking|driving|transit|now|today|tonight)$""")
    // Consume extra spaces in the command suffix without flattening a quoted place.
    private const val MAP_SUFFIX = " +(?:with|using|in|on) +(?:(?:a|the) +map|(?:google +)?maps)"
    private val place = pattern("(?:show(?: me)?|find|locate) (.+?)$MAP_SUFFIX")
    private val walkHome = pattern("(?:(?:get(?: me)?|give me|show(?: me)?) )?walking directions home(?:$MAP_SUFFIX)?")
    private val route = pattern("(?:(?:get |give me |show me )?(?:(walking|driving|cycling|transit) )?directions|navigate|drive|walk|bike|cycle) to (.+?)(?:$MAP_SUFFIX)?")
    // "Cycle to" can mean switching controls. Keep quoted names and explicit Maps requests literal.
    private val cycleControl = pattern(
        """(?:.+ )?(?:settings?|timers?|alarms?|alarm ?clocks?|stop ?watch|modes?|themes?|tabs?|apps?|brightness|volume|""" +
            """flash ?light|torch|ringers?|hotspot|wallpaper|notifications?|keyboard|auto[- ]?rotate|(?:home|back|power) button)|""" +
            """(?:the |my )?(?:silent|vibrate|mute|unmute|louder|quieter|ring|lock|unlock|rotation|location|gps|languages?|airplane|""" +
            """display|privacy|security|accessibility|accounts?|data usage|date|power saving|screen timeout|sleep|vibration|haptics?|spell check|zoom|cast|sync|sound|storage|network|internet|mobile data|battery (?:saver|percentage)|fonts?|(?:font|text|display) size|ringtones?|camera|nfc|dnd|""" +
            """notification shade|control cent(?:er|re)|(?:volume|brightness) level)|about (?:this |my |the )?phone|""" +
            """(?:turn )?(?:volume|brightness) (?:up|down|(?:to )?\d+(?: ?%| per ?cent)?)|(?:\d+ ?%|.+ per ?cent)|""" +
            """(?:the )?(?:(?:home|settings|lock) screen|(?:last|previous|next) (?:track|song|window|option)|wi[ -]?fi|bluetooth)"""
    )
    private val inside = pattern("^search inside ")
    private val browser = pattern("(?:search|look up)(?: (?:in|on))? (?:the |my )?browser for (.+)")
    private val inBrowser = pattern("(?:search(?: for)?|look up) (.+?) (?:in|on|using) (?:the |my )?browser")
    private val unclear = pattern("""\b(?:and|or|then|but|never|not|no|don't|dont|if|unless|until|except|when|after|before|instead|also|without|it|this|that|my|there|them|here|via|send|call|delete|buy|open|save|click|tap|share|please)\b|[,;!?]|\.\s""")
    private val hidden = Regex("""[\p{Cf}\p{Cc}\p{Zl}\p{Zp}]""")
    private const val QUOTE = """(?:"[^"“”]+"|“[^"“”]+”)"""
    private const val ADDRESS = """[a-z0-9][a-z0-9._+-]{0,63}@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,24}"""
    private const val BODY = "(?:body|text|message|saying)"
    private val anotherBody = pattern("""(?:^| )$BODY \S""")
    private val email = pattern(
        "(?:(?:draft|compose|write) (?:an? )?)?e-?mail (?:to )?($ADDRESS),? (?:with )?(?:the )?subject ($QUOTE|.+?)(,? (?:and )?)$BODY ($QUOTE|.+)"
    )
    private val contact = pattern("(?:(?:add|create) (?:a )?(?:new )?|new )contact(?: (?:called |named )?([\\p{L}'-]+(?: [\\p{L}'-]+){0,2}?)(?: (?:with (?:phone )?number )?(\\+?[0-9]{7,15}))?)?")
    private val quoted = pattern(QUOTE)

    private fun words(value: String): String? {
        if (quoted.matches(value)) return value.drop(1).dropLast(1).takeIf(String::isNotBlank)
        return value.takeIf { it.any(Char::isLetterOrDigit) && !unclear.containsMatchIn(it) && it.none { c -> c in "\"“”" } }
    }

    private fun app(kind: String, vararg fields: Pair<String, String>) =
        Step("do" to "app", "kind" to kind, *fields)

    internal fun unknownPlayer(text: String): Boolean {
        // A rejected title on a supported player is not an unknown music app.
        if (play.matchEntire(text)?.groupValues?.get(2)?.isNotEmpty() == true) return false
        val (title, name) = unknownPlayer.matchEntire(text)?.destructured ?: return false
        return words(title) != null && words(name) != null && !notMusic.containsMatchIn(title)
    }

    // A single apostrophe inside a place name is data. Unpaired quotes
    // or words beyond the closing quote do not define one destination.
    private val strayQuote = Regex("""‘|(?<!\p{L})['’]|['’](?!\p{L})""")

    private fun destination(raw: String): String? {
        val single = raw.startsWith('\'') && raw.endsWith('\'') || raw.startsWith('‘') && raw.endsWith('’')
        if (single && raw.length > 2) {
            return raw.drop(1).dropLast(1).takeIf { it.isNotBlank() && !strayQuote.containsMatchIn(it) && it.none { c -> c in "\"“”" } }
        }
        if (!quoted.matches(raw) && strayQuote.containsMatchIn(raw)) return null
        return words(raw)
    }

    internal fun read(text: String, mapText: String = text): Step? {
        if (hidden.containsMatchIn(text)) return null
        if (camera.matches(text)) return app("photo")
        if (video.matches(text)) return app("video")
        clock.matchEntire(text)?.let { return app(it.groupValues[1].lowercase().replace(" ", "")) }
        play.matchEntire(mapText)?.let {
            if (hidden.containsMatchIn(mapText)) return null
            val (raw, player) = it.destructured
            val single = raw.startsWith('\'') || raw.startsWith('‘')
            val query = (if (single) destination(raw) else words(raw)) ?: return null
            if (query == raw && (notMusic.containsMatchIn(raw) || insidePlayer.containsMatchIn(raw))) return null
            if (query.length > 120) return null
            return app("play", "query" to query, "player" to player.lowercase().replace("you tube", "youtube"))
        }
        if (hidden.containsMatchIn(mapText)) return null
        if (walkHome.matches(mapText)) return Step("do" to "navigate", "to" to "home", "how" to "walk")
        route.matchEntire(mapText)?.let {
            val (mode, raw) = it.destructured
            val name = destination(raw) ?: return null
            if (name == raw) {
                if (mapText.equals("cycle to $raw", ignoreCase = true) &&
                    (cycleControl.matches(raw) || ReflexTimes.timeOrDuration(raw.lowercase()))) return null
                if (routeLimit.containsMatchIn(raw) || takingTransit.containsMatchIn(raw)) return null
                // Keep explicit map searches for destinations like "the museum in Paris".
                // A qualifier cannot be safely interpreted as a navigation option.
                if (qualifier.containsMatchIn(raw)) {
                    if (place.matches(text)) return@let
                    return null
                }
            }
            val how = when (mode.ifBlank { text.substringBefore(' ') }.lowercase()) {
                "walking", "walk" -> "walk"
                "cycling", "bike", "cycle" -> "bike"
                "transit" -> "transit"
                else -> "drive"
            }
            return Step("do" to "navigate", "to" to name, "how" to how)
        }
        place.matchEntire(mapText)?.let {
            val query = destination(it.groupValues[1]) ?: return null
            return Step("do" to "go", "url" to (ReflexPlaces.search("search Maps for \"$query\"") ?: return null))
        }
        // mapText keeps quoted spacing and punctuation, but extra spaces around wake words
        // can leave its command prefix unnormalised. Take the prefix from text and the quoted part from mapText.
        val quotedAt = mapText.indexOfAny(charArrayOf('"', '“', '‘', '\''))
        val flatAt = text.indexOfAny(charArrayOf('"', '“', '‘', '\''))
        val search = when {
            !inside.containsMatchIn(text) -> text
            inside.containsMatchIn(mapText) -> mapText.replaceFirst(inside, "search in ")
            quotedAt >= 0 && flatAt >= 0 ->
                text.take(flatAt).replaceFirst(inside, "search in ") + mapText.drop(quotedAt)
            else -> text.replaceFirst(inside, "search in ")
        }
        (browser.matchEntire(search) ?: inBrowser.matchEntire(search))?.let {
            val url = ReflexPlaces.search("search for " + it.groupValues[1]) ?: return null
            if (!url.startsWith("https://www.google.com/search?q=")) return null
            return Step("do" to "go", "url" to url)
        }
        if (text != search) return Step("do" to "go", "url" to (ReflexPlaces.search(search) ?: return null))
        email.matchEntire(text)?.let {
            val (address, subject, separator, body) = it.destructured
            if (".@" in address) return null
            // "Report body language body Hello" has two possible splits. A comma, "and" or quotes fixes the boundary.
            if (separator == " " && !quoted.matches(subject) && !quoted.matches(body) && anotherBody.containsMatchIn(body)) return null
            return app("email", "to" to address, "subject" to (words(subject) ?: return null), "text" to (words(body) ?: return null))
        }
        contact.matchEntire(text)?.let {
            val (name, number) = it.destructured
            if (name.isEmpty()) return app("contact")
            if (qualifier.containsMatchIn(name)) return null
            return app("contact", "name" to (words(name) ?: return null), "number" to number)
        }
        return null
    }

    // Match only the search routes generated by ReflexPlaces. Keep the original URL through Gate.address.
    fun searchApp(url: String): String? = when {
        url.startsWith("https://www.youtube.com/results?search_query=") -> "YouTube"
        url.startsWith("https://play.google.com/store/search?c=apps&q=") -> "Play Store"
        url.startsWith("https://www.google.com/maps/search/?api=1&query=") -> "Maps"
        url.startsWith("https://open.spotify.com/search/") -> "Spotify"
        else -> null
    }

    internal fun questionPrompt(step: Step): Gate.Prompt? {
        if (step.act != "app") return null
        return when (step.string("kind")) {
            "email" -> Gate.Prompt(Line(Line.Key.GATE_EMAIL, step.string("to").orEmpty(), step.string("subject").orEmpty(), step.string("text").orEmpty()), Event.Hold.Action.DRAFT)
            "contact" -> listOfNotNull(step.string("name"), step.string("number")).filter(String::isNotBlank).takeIf { it.isNotEmpty() }
                ?.let { Gate.Prompt(Line(Line.Key.GATE_CONTACT, it.joinToString(" "))) }
            else -> null
        }
    }

    internal fun question(step: Step): String? = questionPrompt(step)?.render(Line::toString)
}

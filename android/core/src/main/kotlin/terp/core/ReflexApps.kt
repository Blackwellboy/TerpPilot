package terp.core

/** Only literal requests. Never fill in an app, address or search from the screen. */
object ReflexApps {
    private fun pattern(rule: String) = Regex(rule, RegexOption.IGNORE_CASE)
    private val camera = pattern("(?:take|snap|capture) (?:a |one )?(?:photo|picture|photograph)")
    private val video = pattern("(?:take|record|shoot|capture) (?:a )?video|open (?:the )?video camera")
    private val clock = pattern("(?:(?:open|show(?: me)?|view|list) (?:the |my )?)?(alarms|timers|stop ?watch)")
    private const val PLAYER = "(?:on|using|in|through|via|with|from)"
    private val play = pattern("play (.+?)(?: (?:$PLAYER|inside) (spotify|you ?tube music|apple music|the music app))?")
    private val unknownPlayer = pattern("play (.+?) $PLAYER ([\\p{L}0-9'-]+(?: [\\p{L}0-9'-]+){0,3})")
    private val notMusic = pattern("""\b(?:$PLAYER|games?|chess|cards|videos?|voicemail|messages?|recordings?|next|previous|again|later|tomorrow|tonight|some|for|at|to|store|queue|louder|quieter|volume|pause|stop|back|button|alarm|timer)\b""")
    private val qualifier = pattern("""\b(?:using|with|on|by|from|tomorrow|later|next|via|at|in)\b""")
    // "Inside Out" is a title. "Jazz inside Tidal" names a player.
    private val insidePlayer = pattern("""\S inside \S""")
    // A step for directions only carries a place and one way to travel.
    private val takingTransit = pattern("""\S taking (?:(?:a|the) )?(?:public transport(?:ation)?|bus|train|subway|metro|tram|ferry)\b""")
    private val routeLimit = pattern("""\S (?:inside|within|avoid|avoiding|through|past|leaving|departing|arriving|every|fastest|quickest|shortest|scenic)\b|\b(?:walking|cycling|biking|driving|transit|now|today|tonight)$""")
    private val place = pattern("(?:show(?: me)?|find|locate) (.+?) (?:on|in) (?:(?:a|the) map|(?:google )?maps)")
    private val route = pattern("(?:(?:get |give me |show me )?(?:(walking|driving|cycling|transit) )?directions|navigate|drive|walk|bike) to (.+?)(?: (?:with|using|in|on) (?:google )?maps)?")
    private val inside = pattern("^search inside ")
    private val browser = pattern("(?:search|look up)(?: (?:in|on))? (?:the |my )?browser for (.+)")
    private val inBrowser = pattern("(?:search(?: for)?|look up) (.+?) (?:in|on|using) (?:the |my )?browser")
    private val unclear = pattern("""\b(?:and|or|then|but|never|not|no|don't|dont|if|unless|until|except|when|after|before|instead|also|without|it|this|that|my|there|them|here|via|send|call|delete|buy|open|save|click|tap|share|please)\b|[,;!?]|\.\s""")
    private val hidden = Regex("""[\p{Cf}\p{Cc}\p{Zl}\p{Zp}]""")
    private const val QUOTE = """(?:"[^"“”]+"|“[^"“”]+”)"""
    private const val ADDRESS = """[a-z0-9][a-z0-9._+-]{0,63}@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,24}"""
    private val email = pattern(
        "(?:(?:draft|compose|write) (?:an? )?)?e-?mail (?:to )?($ADDRESS),? (?:with )?(?:the )?subject ($QUOTE|.+?),? (?:and )?(?:body|text|message|saying) ($QUOTE|.+)"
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
        val (title, name) = unknownPlayer.matchEntire(text)?.destructured ?: return false
        return words(title) != null && words(name) != null && !notMusic.containsMatchIn(title)
    }

    internal fun read(text: String): Step? {
        if (hidden.containsMatchIn(text)) return null
        if (camera.matches(text)) return app("photo")
        if (video.matches(text)) return app("video")
        clock.matchEntire(text)?.let { return app(it.groupValues[1].lowercase().replace(" ", "")) }
        play.matchEntire(text)?.let {
            val (raw, player) = it.destructured
            if ((notMusic.containsMatchIn(raw) || insidePlayer.containsMatchIn(raw)) && !quoted.matches(raw)) return null
            val query = words(raw) ?: return null
            if (query.length > 120) return null
            return app("play", "query" to query, "player" to player.lowercase().replace("you tube", "youtube"))
        }
        place.matchEntire(text)?.let {
            val query = words(it.groupValues[1]) ?: return null
            return Step("do" to "go", "url" to (ReflexPlaces.search("search Maps for \"$query\"") ?: return null))
        }
        route.matchEntire(text)?.let {
            val (mode, raw) = it.destructured
            if (!quoted.matches(raw) && (qualifier.containsMatchIn(raw) || routeLimit.containsMatchIn(raw) ||
                    takingTransit.containsMatchIn(raw))) return null
            val how = when (mode.ifBlank { text.substringBefore(' ') }.lowercase()) {
                "walking", "walk" -> "walk"
                "cycling", "bike" -> "bike"
                "transit" -> "transit"
                else -> "drive"
            }
            return Step("do" to "navigate", "to" to (words(raw) ?: return null), "how" to how)
        }
        val search = text.replaceFirst(inside, "search in ")
        (browser.matchEntire(search) ?: inBrowser.matchEntire(search))?.let {
            val url = ReflexPlaces.search("search for " + it.groupValues[1]) ?: return null
            if (!url.startsWith("https://www.google.com/search?q=")) return null
            return Step("do" to "go", "url" to url)
        }
        if (text != search) return Step("do" to "go", "url" to (ReflexPlaces.search(search) ?: return null))
        email.matchEntire(text)?.let {
            val (address, subject, body) = it.destructured
            if (".@" in address) return null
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

    internal fun question(step: Step): String? {
        if (step.act != "app") return null
        return when (step.string("kind")) {
            "email" -> "Open an email draft to “" + step.string("to") + "”?\nSubject: " +
                step.string("subject") + "\n" + step.string("text")
            "contact" -> step.string("name")?.let { "Give Contacts these details?\n$it " + step.string("number").orEmpty() }
            else -> null
        }
    }
}

package terp.core

import java.net.URI
import java.net.URLEncoder

internal object ReflexPlaces {
    private val dot = Regex(" dot ", RegexOption.IGNORE_CASE)
    private val address = Regex("""(?:https://)?((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24})(/[a-z0-9_./~%+-]*)?""", RegexOption.IGNORE_CASE)

    // "com.whatsapp" is the name of an app that isn't installed, not a site.
    private val packName = Regex("(?:com|org)\\.[a-z0-9_.]+", RegexOption.IGNORE_CASE)

    /** Only the address given by the user. Never add words from the screen. */
    fun site(name: String): String? {
        if (packName.matches(name)) return null
        val match = address.matchEntire(name.replace(dot, ".")) ?: return null
        val (host, path) = match.destructured
        val url = "https://" + host.lowercase() + path.ifEmpty { "/" }
        return url.takeIf { runCatching { URI(it).host != null }.getOrDefault(false) }
    }

    private val engines = mapOf(
        "google" to "https://www.google.com/search?q=",
        "youtube" to "https://www.youtube.com/results?search_query=",
        "reddit" to "https://www.reddit.com/search/?q=",
        "github" to "https://github.com/search?q=",
        "wikipedia" to "https://en.wikipedia.org/w/index.php?search=",
        "amazon" to "https://www.amazon.com/s?k=",
        "maps" to "https://www.google.com/maps/search/?api=1&query=",
        "spotify" to "https://open.spotify.com/search/",
        "play store" to "https://play.google.com/store/search?c=apps&q=",
    )
    private const val WHERE = "(?:the web|web|the internet|google|you ?tube|reddit|git ?hub|wikipedia|amazon|(?:google )?maps|spotify|(?:the |google )?play store)"
    private val first = Regex("(?:search|look)(?: up)? (?:on |in )?($WHERE) for (.+)", RegexOption.IGNORE_CASE)
    private val last = Regex("(?:search(?: for)?|look up|look for) (.+?) (?:on|in|using) ($WHERE)", RegexOption.IGNORE_CASE)
    private val web = Regex("(?:search for|google|web search for) (.+)", RegexOption.IGNORE_CASE)
    private val googleApp = Regex("google (?:maps|play(?: store)?|docs|photos|drive|sheets|slides|calendar|home|mail|translate|assistant|chrome|meet)", RegexOption.IGNORE_CASE)
    // "Within a mile" is part of the query. "Within a folder" changes where we may search.
    private const val AMOUNT = """(?:\d+(?:\.\d+)?[ -]?|(?:one|two|three|four|five|six|seven|eight|nine|ten)[ -])"""
    private const val UNIT = """(?:km|mi|m|miles?|(?:kilo)?met(?:er|re)s?|feet|yards?)"""
    private const val DISTANCE = """(?:(?:walking|driving) distance|(?:a |(?:a )?$AMOUNT)$UNIT(?: radius)?)(?=$| of )"""
    private val unclear = Regex("""\b(?:then|but|and|or|instead|also|if|when|before|after|unless|except|without|don't|never|not|in|inside|within(?! $DISTANCE\b)|on|via|through|using|from|with|my|this|that|here|there|it|these|those|tell me|send me|show me|give me)\b|[,;!?]|\.\s""", RegexOption.IGNORE_CASE)
    private val question = Regex("^(?:what|how|why|where|who|which|can|could|is|do|does|tell|read|find|open|show|send|for|the web for)\\b|\\b(?:for|the|a|to|of|like|some|an)$", RegexOption.IGNORE_CASE)

    fun search(text: String): String? {
        val before = first.matchEntire(text)
        val after = if (before == null) last.matchEntire(text) else null
        val site = before?.groupValues?.get(1) ?: after?.groupValues?.get(2) ?: "google"
        val name = when (val s = site.lowercase()) {
            "you tube" -> "youtube"
            "git hub" -> "github"
            "the web", "web", "the internet" -> "google"
            "the play store", "google play store" -> "play store"
            "google maps" -> "maps"
            else -> s
        }
        val engine = engines[name] ?: return null
        val words = before?.groupValues?.get(2) ?: after?.groupValues?.get(1)
            ?: web.matchEntire(text)?.groupValues?.get(1) ?: return null
        val query = if (words.startsWith('"') && words.endsWith('"') && words.length > 2) {
            words.drop(1).dropLast(1)
        } else {
            if (unclear.containsMatchIn(words) || question.containsMatchIn(words)) return null
            words
        }
        if (query.length > 120 || '"' in query || query.none { it.isLetterOrDigit() }) return null
        if (googleApp.matches(text)) return null
        val encoded = URLEncoder.encode(query, "UTF-8")
        return engine + if (name == "spotify") encoded.replace("+", "%20") else encoded
    }
}

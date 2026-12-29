package terp.core

import java.text.Normalizer
import java.text.Normalizer.Form.*

/** Comparing what was said with what stands on the screen. No model. */
object Words {
    // Latin accents are optional in speech. In other scripts a mark can distinguish two app names.
    private val accents = Regex("""(?<=\p{IsLatin})[\u0300-\u036f]+""")
    private val word = Regex("""[\p{L}\p{N}][\p{L}\p{N}\p{M}]*(?:'[\p{L}\p{N}\p{M}]+)*""")

    /** Keep apostrophes in words like "don't", and vowel signs in scripts like Hindi. */
    fun clean(s: String): List<String> {
        val letters = Normalizer.normalize(s, NFKD).lowercase().replace('’', '\'')
        val plain = Normalizer.normalize(accents.replace(letters, ""), NFC)
        return word.findAll(plain).map { it.value }.toList()
    }

    fun joined(s: String): String = clean(s).joinToString(" ")

    private val anyMark = Regex("""[\u0300-\u036f]+""")
    /** Without marks in any script, for what has to stay closed: a private “Ёлка” is meant by “елка” too. */
    internal fun loosely(s: String): String = Normalizer.normalize(anyMark.replace(Normalizer.normalize(joined(s), NFD), ""), NFC)

    private val polite = Regex("""^(?:(?:hey|terp|terppilot|ok|okay|and|so|please) )*(?:can|could|would|will) you\b""")
    private val asks = Regex(
        """\b(?:tell (?:me|us)|what|what's|which|who|who's|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count)\b"""
    )

    /** "Could you press Back?" is a polite command. */
    fun wantsWords(goal: String): Boolean {
        val said = joined(goal)
        return asks.containsMatchIn(said) || ('?' in goal || '？' in goal) && !polite.containsMatchIn(said)
    }

    private val signs = Regex("[\u200E\u200F\u202A-\u202E\u2060\u2066-\u2069]")
    private val telephone = Regex("[+]?[(]?[0-9][0-9 ()\u00A0\u202F\u2011-]*")

    /** Does the field hold what was to be written? A field for a phone number sets blanks and dashes of its own. */
    fun stands(shown: String, wanted: String): Boolean {
        if (shown == wanted) return true
        val a = signs.replace(shown, "").trim()
        val b = signs.replace(wanted, "").trim()
        fun String.digits() = filter { it in '0'..'9' || it == '+' }
        return telephone.matches(a) && telephone.matches(b) && b.count(Char::isDigit) >= 5 && a.digits() == b.digits()
    }

    private val timing = Regex("""(?:[0-9]+(?:[:.,][0-9]+)?|a|an|and|half|quarter|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|""" +
        """h|hrs?|hours?|m|mins?|minutes?|s|secs?|seconds?|am|pm|timer|alarm|countdown)""")

    /** "33 minute timer" is no name for a timer, it only says how long it is. */
    fun onlyTiming(label: String): Boolean = Regex("""[\p{L}\p{N}:.,]+""").findAll(label.lowercase()).map { it.value.trim('.', ',', ':') }.filter { it.isNotEmpty() }
        .flatMap { Regex("""([0-9]+)([a-z]+)""").matchEntire(it)?.groupValues?.drop(1) ?: listOf(it) }.toList().let { all -> all.isNotEmpty() && all.all(timing::matches) }

    private val counted = setOf("like", "likes", "inbox", "messages", "notifications", "comments", "alerts", "updates")
    private val count = Regex("""\d+[kmb]?(?: (?:unread|new|items?|messages?|notifications?))?""")
    private val status = Regex("""online|offline|away|busy|unread|\d+ (?:unread|new)""")

    private fun hasBadgeOrStatus(label: String, full: String, want: String): Boolean {
        if (!full.startsWith("$want ")) return false
        val tail = full.substring(want.length + 1)
        if (want in counted && count.matches(tail)) return true
        if (!status.matches(tail)) return false
        val split = if (label.trimEnd().endsWith(')')) '(' else ','
        return joined(label.substringBeforeLast(split)) == want
    }

    /** An exact name wins. A count or a status after a name may change. */
    fun find(name: String, rows: List<Row>): List<Row> {
        val want = joined(name)
        if (want.isEmpty()) return emptyList()
        val exact = mutableListOf<Row>()
        val qualified = mutableListOf<Row>()
        for (row in rows) {
            if (!row.enabled || !row.kind.pressable || row.secret) continue
            val label = row.label.ifBlank { row.hint }
            val full = joined(label)
            if (full == want) exact += row
            else if (hasBadgeOrStatus(label, full, want)) qualified += row
        }
        return exact.ifEmpty { qualified }
    }

    private val genericSegments = setOf(
        "com", "org", "net", "io", "co", "app", "apps", "android", "mobile",
        "free", "pro", "lite", "go", "hd", "my", "the", "new", "old", "open"
    )
    private val lockedSpace = Regex("""\b(?:locked folder|private space|secure folder)\b""")

    // Voice can split a name ("You Tube"). Keep number boundaries so 2.2 cannot mean 22.
    private val nameSpace = Regex("""(?<!\p{Nd}) | (?!\p{Nd})""")
    private fun compact(words: List<String>) = compactJoined(words.joinToString(" "))
    private fun compactJoined(text: String) = text.replace("'", "").replace(nameSpace, "")

    private fun compact(name: String): String {
        val want = joined(name)
        return if (want == "spot if i") "spotify" else compactJoined(want)
    }

    private val samsung = Regex("^com\\.sec\\.")
    /** The words in a package, its maker first. Samsung writes itself in two ways. */
    private fun packSegments(pack: String) =
        pack.lowercase().replace(samsung, "com.samsung.").split('.').filter { it.length >= 3 && it !in genericSegments }

    /** Who made it, as far as its package says so. */
    fun maker(app: AppInfo) = packSegments(app.pack).firstOrNull()?.takeIf { it.length >= 4 }

    private fun resolve(matches: List<AppInfo>): List<AppInfo> {
        if (matches.size <= 1) return matches
        return matches.filter { it.preferred }.singleOrNull()?.let(::listOf) ?: matches
    }

    // Keep every match here. Only the initial request may use the current default to break a tie.
    private fun labels(key: String, apps: List<AppInfo>, label: (AppInfo) -> String): List<AppInfo> {
        val exact = apps.filter { compact(label(it)) == key }
        if (exact.isNotEmpty()) return exact
        // A unique one-word prefix ("Samsung Notes" -> "Notes", "My Files" -> "Files").
        return apps.filter {
            val words = clean(label(it))
            words.size >= 2 && compact(words.drop(1)) == key
        }
    }

    /** A maker, package, or default selected from a tie must survive a later change of default. */
    internal fun launchName(spoken: String, selected: AppInfo, apps: List<AppInfo>): String {
        if (selected.pack.isBlank()) return selected.name
        val key = compact(spoken)
        val named = labels(key, apps) { it.name }.ifEmpty { labels(key, apps.filter { it.other.isNotEmpty() }) { it.other } }
        if (spoken.trim() == selected.pack || named.singleOrNull() != selected) return selected.pack
        return if (app(selected.name, apps) == selected) selected.name else selected.pack
    }

    private val packageName = Regex("""[a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z][a-zA-Z0-9_]*)+""")
    // "Booking.com" is what an app calls itself. A package starts with the short part: "com.booking".
    private fun siteName(name: String, apps: List<AppInfo>) = name.indexOf('.').let { it > 3 && it == name.lastIndexOf('.') } && apps.any { it.name.equals(name, true) }

    /** All installed apps matching [name], preferring the phone's default when names tie. */
    fun apps(name: String, apps: List<AppInfo>): List<AppInfo> {
        val want = joined(name)
        if (want.isEmpty()) return emptyList()
        val pack = name.trim()
        val byPack = apps.filter { it.pack == pack }
        // A package bound to a previous choice may have disappeared. Never retry it as speech.
        if (byPack.isNotEmpty() || packageName.matches(pack) && !siteName(pack, apps)) return byPack
        // What stands on the phone counts first.
        return named(name, apps) { it.name }.ifEmpty { named(name, apps.filter { it.other.isNotEmpty() }) { it.other } }
    }

    private fun named(name: String, apps: List<AppInfo>, label: (AppInfo) -> String): List<AppInfo> {
        val labels = labels(compact(name), apps, label)
        if (labels.isNotEmpty()) return resolve(labels)
        // A spoken maker prefix ("Google Calculator", "Samsung Messages") matched against package segments.
        val parts = clean(name)
        if (parts.size >= 2) {
            val maker = parts.first()
            if (maker.length >= 3 && maker !in genericSegments) {
                val tail = compact(parts.drop(1))
                val byMaker = apps.filter { compact(label(it)) == tail && maker in packSegments(it.pack) }
                // The maker stands first in a package. "org.boreal.chat.samsung" is Boreal's, whatever else its name says.
                if (byMaker.isNotEmpty()) return resolve(byMaker.filter { packSegments(it.pack).first() == maker }.ifEmpty { byMaker })
            }
        }
        return emptyList()
    }

    /** Speech recognition often changes where the spaces in an app name go. */
    fun app(name: String, apps: List<AppInfo>): AppInfo? = apps(name, apps).singleOrNull()

    /** Password managers and locked spaces stay with the user to open. */
    fun vaultLine(name: String, apps: List<AppInfo> = emptyList()): Line? {
        val raw = name.trim()
        if (raw.isEmpty()) return null
        val hits = apps(raw, apps)
        val hit = hits.singleOrNull()
        val label = hit?.name ?: raw
        val pack = hit?.pack ?: if ('.' in raw && ' ' !in raw) raw else ""
        val covered = hits.any { app -> listOf(app.name, app.other).any { Vaults.app(app.pack, it) || lockedSpace.containsMatchIn(joined(it)) } } ||
            Vaults.app(pack, label) || lockedSpace.containsMatchIn(joined(label))
        if (!covered) return null
        return if (hit == null && '.' in raw && ' ' !in raw) Line(Line.Key.OPEN_THAT_APP_YOURSELF)
        else Line(Line.Key.OPEN_VAULT_YOURSELF, label)
    }

    /** Password managers and locked spaces stay with the user to open. */
    fun vault(name: String, apps: List<AppInfo> = emptyList()): String? = vaultLine(name, apps)?.toString()

    /** The icon of such an app on the home screen, perhaps with "2 notifications" behind the name. "Forgot password?" is only a button. */
    fun vaultIconLine(label: String, apps: List<AppInfo>): Line? = apps.firstOrNull { app ->
        (joined(label) == joined(app.name) || label.startsWith(app.name + ",")) && vaultLine(app.pack, apps) != null
    }?.let { vaultLine(it.pack, apps) }

    fun vaultIcon(label: String, apps: List<AppInfo>): String? = vaultIconLine(label, apps)?.toString()

    /** Installed voice or audio recorder apps, excluding screen, call or video recorders. */
    fun recorder(apps: List<AppInfo>): List<AppInfo> {
        for (name in listOf("voice recorder", "sound recorder", "audio recorder", "recorder")) {
            val hits = apps(name, apps).filterNot {
                val w = clean(it.name)
                "screen" in w || "call" in w || "video" in w
            }
            if (hits.isNotEmpty()) return hits
        }
        return emptyList()
    }

    /** Plain question when two or more apps match and no phone default breaks the tie. It only offers names that lead to exactly that one of all [apps]. */
    fun clarifyLine(matches: List<AppInfo>, apps: List<AppInfo> = matches): Line? {
        if (matches.size < 2) return null
        val named = matches.mapNotNull { app ->
            listOfNotNull(app.name, maker(app)?.let { "${it.capital} ${app.name}" }).firstOrNull { apps(it, apps) == listOf(app) }
        }
        if (named.size < matches.size) return Line(Line.Key.CLARIFY_MULTIPLE_APPS, matches.first().name)
        val options = Line(Line.Key.OR_PAIR, named.dropLast(1).joinToString(", "), named.last())
        return if (named == matches.map { it.name }) Line(Line.Key.CLARIFY_APP, options) else Line(Line.Key.CLARIFY_SAME_APP, matches.first().name, options)
    }

    /** Plain question when two or more apps match and no phone default breaks the tie. */
    fun clarify(matches: List<AppInfo>): String? = clarifyLine(matches)?.toString()
}

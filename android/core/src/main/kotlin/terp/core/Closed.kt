package terp.core

import kotlinx.serialization.json.*

/** Password managers and the user's choices stay off limits, even for a picture. */
class Closed(private val store: Store) {
    data class Shut(val name: String, val pack: String? = null)

    val all: List<Shut> get() = read().orEmpty()
    fun read(): List<Shut>? = synchronized(store) { load() }
    val damaged: Boolean get() = synchronized(store) { load() == null }

    private fun privateName(text: String): String {
        val input = text.flat
        // A pasted site may contain a login, a private path or a token. Only its host matters.
        return if (input.contains("://") || input.startsWith("//") ||
            ('.' in input && ' ' !in input && input.any { it in "/@?#" })) {
            Vaults.host(input).removePrefix("www.")
        } else input
    }

    private fun checked(shut: Shut): Shut {
        val item = Shut(privateName(shut.name), shut.pack?.trim()?.ifBlank { null })
        if (item.name.isBlank()) throw Trouble(Line(Line.Key.NEED_APP_OR_SITE))
        return item
    }

    fun add(shut: Shut) = synchronized(store) {
        val item = checked(shut)
        val before = load() ?: throw Trouble(BROKEN_LINE)
        if (before.none { it.name.equals(item.name, true) && it.pack == item.pack }) save(before + item)
    }

    /** Only after a yes: see Gate.grave. */
    fun remove(name: String): Boolean = synchronized(store) {
        val before = load() ?: throw Trouble(BROKEN_LINE)
        val target = privateName(name)
        val item = before.singleOrNull { it.name.equals(target, true) } ?: return false
        save(before - item)
        true
    }

    /** The page asked about this one package, even if another has the same label. */
    fun remove(item: Shut): Boolean = synchronized(store) {
        val before = load() ?: throw Trouble(BROKEN_LINE)
        if (item !in before) return false
        save(before - item)
        true
    }

    /** Only for a list that cannot be read, and only after the user confirmed it on the page. */
    fun startAgain() = synchronized(store) { if (load() == null) store.delete("closed") }

    /** Verify a separate file first. The only change to the live file is one atomic write. */
    fun replaceDamaged(items: List<Shut>): Boolean = synchronized(store) {
        if (items.isEmpty() || load() != null) return false
        val next = items.map(::checked).distinct()
        val saved = try {
            save(next, DRAFT)
            val bytes = store.read(DRAFT) ?: return false
            val copy = MemoryStore().also { it.write("closed", bytes) }
            if (Closed(copy).load() != next) return false
            bytes
        } finally { store.delete(DRAFT) }
        if (load() != null) return false
        store.write("closed", saved)
        true
    }

    fun coverLine(app: String, pack: String, title: String, url: String = "", browser: Boolean = false): Line? {
        if (Vaults.credentials(url) || Vaults.app(pack, app) || Vaults.holds(url, title)) return PASSWORDS_LINE
        val list = synchronized(store) { load() } ?: return BROKEN_LINE
        if (list.isEmpty()) return null
        val label = Words.loosely(app)
        val heading = " " + Words.loosely(title) + " "
        val host = Vaults.host(url).removePrefix("www.")
        val web = browser || url.isNotBlank()
        for (item in list) {
            if (item.pack == pack || item.name.equals(pack, true) || item.name.equals(app, true)) return PRIVATE_LINE
            val site = Vaults.host(item.name).removePrefix("www.")
            if ('.' in site && !site.contains(' ')) {
                if (host == site || host.endsWith(".$site")) return PRIVATE_LINE
                if (host.isEmpty() && web) {
                    val parts = site.split('.').dropLast(1)
                    val core = parts.lastOrNull { it !in suffixes } ?: parts.first()
                    if (" " + Words.loosely(core) + " " in heading) return PRIVATE_LINE
                }
                continue
            }
            val want = Words.loosely(item.name)
            if (want.isEmpty()) continue
            val compact = want.replace(" ", "").replace("'", "")
            if (label.replace(" ", "").replace("'", "") == compact) return PRIVATE_LINE
            if (web && host.split('.').dropLast(1).any { it.replace("-", "") == compact }) return PRIVATE_LINE
            if ((web || item.pack == null) && " $want " in heading) return PRIVATE_LINE
        }
        return null
    }

    fun cover(app: String, pack: String, title: String, url: String = "", browser: Boolean = false): String? =
        coverLine(app, pack, title, url, browser)?.toString()

    private fun load(): List<Shut>? = store.load("closed", emptyList(), null, checked = true) { saved ->
        saved.jsonArray.map {
            val row = it.jsonObject
            val name = row.getValue("name").keptText()
            val pack = row["pack"]?.keptText()
            require(name.isNotBlank() && (pack == null || pack.isNotBlank()))
            Shut(name, pack)
        }
    }

    private fun save(items: List<Shut>, file: String = "closed") {
        val body = buildJsonArray {
            items.forEach {
                addJsonObject {
                    put("name", it.name)
                    it.pack?.let { pack -> put("pack", pack) }
                }
            }
        }.toString()
        store.writeChecked(file, body)
    }

    companion object {
        const val TITLE = "(private)"
        /** Only there while [replaceDamaged] runs, or after the phone went off in the middle of it. */
        const val DRAFT = "closed-next"
        internal val PASSWORDS_LINE = Line(Line.Key.STAY_OUT_PASSWORDS)
        internal val PRIVATE_LINE = Line(Line.Key.PRIVATE_STAY_OUT)
        val BROKEN_LINE = Line(Line.Key.PRIVATE_LIST_BROKEN)
        internal fun lineOf(reason: String): Line? = when (reason) {
            PASSWORDS_LINE.toString() -> PASSWORDS_LINE
            PRIVATE_LINE.toString() -> PRIVATE_LINE
            BROKEN_LINE.toString() -> BROKEN_LINE
            else -> null
        }
        private val suffixes = setOf("co", "com", "org", "net", "ac", "gov", "edu")
    }
}

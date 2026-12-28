package terp.core

import kotlinx.serialization.json.JsonPrimitive

/** Values, never live nodes. Kept for the lifetime of the request and compared again after a yes. */
internal data class Seen(
    val key: Int, val pack: String, val app: String, val title: String, val url: String,
    val rows: List<Row>, val focus: Int?, val selection: String?, val dialog: List<String>?,
    val partial: Boolean, val width: Int, val height: Int,
    /** Notifications of private apps, taken out before anything else sees them. */
    val hidden: Int = 0,
) {
    fun row(id: Int?) = rows.firstOrNull { it.id == id }
    fun samePage(other: Seen?) = other != null && key == other.key && pack == other.pack &&
        app == other.app && title == other.title && url == other.url && dialog == other.dialog

    val text get() = rows.filterNot { it.secret }.joinToString("\n") { it.label + "\n" + it.value }
    fun known() = buildString {
        appendLine(app)
        appendLine(title)
        appendLine(url)
        appendLine(text)
        for (row in rows) if (!row.secret) {
            appendLine(row.hint)
            appendLine(row.url)
        }
        appendLine(selection.orEmpty())
        dialog?.forEach { appendLine(it) }
    }

    companion object {
        fun read(s: Screen, width: Int, height: Int): Seen {
            val rows = s.rows.map { r ->
                when {
                    r.secret -> Row(r.id, r.kind, "", secret = true, box = r.box)
                    r.kind.holdsText -> r.copy(value = s.whole(r))
                    else -> r
                }
            }
            return Seen(s.key, s.pack, s.app, s.title, s.url, rows, s.focused()?.id,
                if (rows.any { it.secret }) null else s.selection, s.dialog?.toList(), s.partial, width, height)
        }
    }
}

internal object Describe {
    private val codeWords = Regex(
        """(?i)\b(?:(?:verification|security|sign[\s-]?in|log[\s-]?in|one[\s-]?time|confirmation|authenti\w+|access|activation|recovery|backup|2fa) (?:code|pin|password)s?|""" +
            """(?:pass|verification)codes?|otp|code is|is your [\w ]{0,30}code|your [\w ]{0,30}code\b|\w*(?:bestätigungs|sicherheits|einmal|anmelde)code|""" +
            """codes? de (?:vérification|sécurité|confirmation)|c[oó]digo de (?:verifica\w+|seguran\w+|seguridad|confirma\w+)|codice di (?:verifica|sicurezza|conferma))|""" +
            """验证码|驗證碼|認証コード|確認コード|인증 ?번호|код подтверждения|رمز التحقق"""
    )
    private val otherCodes = Regex("""(?i)\b(?:post(?:al)?|zip|area|country|promo\w*|discount|coupon|voucher|dress|source|bar|qr|error|booking|gift) ?codes?\b""")
    private val digits = Regex("""(?<![A-Za-z\d.,:/$€£+-])(?:\d{3}[ \u00a0-]\d{3}|\d{4,10}|[A-Z]-\d{4,8})(?![A-Za-z\d:/%]|[.,]\d)""")

    private val strictly = Regex("""(?i)verification|security|one[\s-]?time|\botp\b|2fa|authenti|recovery|sign[\s-]?in|log[\s-]?in""")
    private fun aboutCode(text: String) = codeWords.containsMatchIn(text) && (!otherCodes.containsMatchIn(text) || strictly.containsMatchIn(text))

    /** A text message can show a sign-in code. The model gets the words around it, never the code. */
    fun hideCodes(text: String): String = unmarked(text).let { if (aboutCode(it)) digits.replace(it, HIDDEN) else text }
    // Marks that nobody sees can stand between the digits.
    private val unseen = Regex("""\p{Cf}+""")
    private fun unmarked(text: String) = unseen.replace(text, "")
    private const val HIDDEN = "(hidden code)"

    // A code can also stand alone, under or above the line that says what it is.
    private val alone = Regex("""\W*(?:(?:\d[ \u00a0-]?){3,9}\d|[A-Z]-\d{4,8})\W*""")
    private fun hideCodes(lines: List<String>) = lines.mapIndexed { i, line ->
        val near = alone.matches(unmarked(line)) && around(lines, i).any { it != i && aboutCode(lines[it]) }
        if (near) HIDDEN else hideCodes(line)
    }
    private fun around(lines: List<*>, i: Int) = maxOf(0, i - 2)..minOf(lines.lastIndex, i + 2)

    // A box that is called no more than "Code" or "Enter the 6-digit code". "Product code" says what else it is.
    private val codeBox = Regex("""(?i)(?=.*(?:\b(?:code|pin|otp|kode|kod|koodi|codice)\b|\bc[oó]digo\b|код|コード|验证码|驗證碼|코드))""" +
        """(?:\W*(?:enter|type|insert|the|your|this|digits?|sms|text|code|pin|otp|kode|kod|koodi|here|we|sent|you|to|from|message|""" +
        """geben|sie|den|ein|eingeben|introduce|introduzca|ingresa|ingrese|el|saisissez|entrez|le|digite|insira|o|inserisci|il|""" +
        """codice|c[oó]digo|введите|код|コード|を?入力|验证码|驗證碼|코드|\d+)(?!\p{L}))+\W*""")

    /** Somebody typed the code into a box, or Android filled it in. What stands beside the box says what it is. */
    private fun hideTyped(s: Seen): List<String> {
        val names = s.rows.map { it.label + "\n" + it.hint }
        val page = listOf(s.title) + s.dialog.orEmpty()
        val whole = page.any(::aboutCode) || names.any(::aboutCode) || page.any(codeBox::matches)
        val one = s.rows.map { it.kind.holdsText && it.value.trim().length <= 1 && it.value.trim().all(Char::isDigit) }
        return s.rows.mapIndexed { i, r ->
            val typed = r.kind.holdsText && alone.matches(unmarked(r.value)) && (page.any(::aboutCode) || around(names, i).any { aboutCode(names[it]) } ||
                codeBox.matches(r.label.trim()) || r.label.isBlank() && codeBox.matches(r.hint.trim()) || page.any(codeBox::matches))
            // Some pages have a box for each digit.
            val boxes = whole && one[i] && r.value.isNotBlank() && run {
                var first = i
                var last = i
                while (first > 0 && one[first - 1]) first--
                while (last < one.lastIndex && one[last + 1]) last++
                last - first >= 3
            }
            if (typed || boxes) HIDDEN else hideCodes(r.value)
        }
    }

    /** The digits of the codes that these lines gave away. */
    private fun codes(lines: List<String>, shown: List<String>) = lines.zip(shown).filter { (line, now) -> line != now }
        .flatMap { (line, _) -> digits.findAll(unmarked(line)).map { it.value.filter(Char::isDigit) } + line.filter(Char::isDigit) }.filter { it.length >= 4 }

    private fun veiled(s: Seen): Seen {
        val names = s.rows.map { it.label }
        val labels = hideCodes(names)
        val typed = s.rows.map { it.value }
        val values = hideTyped(s)
        val dialog = s.dialog.orEmpty()
        val known = (codes(names, labels) + codes(typed, values) + codes(dialog, hideCodes(dialog)) + codes(listOf(s.title), listOf(hideCodes(s.title)))).toSet()
        // The same code can stand again where nothing says what it is, as on the button “Copy 482913” of a notification.
        fun hide(text: String) = digits.replace(hideCodes(text)) { if (it.value.filter(Char::isDigit) in known) HIDDEN else it.value }
        // Somebody can mark a part of it.
        fun marked(text: String) = if (alone.matches(text) && known.any { text.filter(Char::isDigit) in it }) HIDDEN else hide(text)
        return s.copy(title = hide(s.title), selection = s.selection?.let(::marked), dialog = s.dialog?.let { hideCodes(it).map(::hide) },
            rows = s.rows.mapIndexed { i, r -> r.copy(label = hide(labels[i]), value = hide(values[i]), hint = hide(r.hint)) })
    }

    data class Listing(val text: String, val ids: Set<Int> = emptySet(), val masked: Boolean = false)

    /** Fit whole JSON strings. Prefer a matching name or the focused box, then preserve screen order. */
    fun list(page: Seen, goal: String, room: Int): Listing {
        val s = veiled(page)
        val want = Words.clean(goal).filter { it.length > 2 }.toSet()
        fun weight(r: Row): Int {
            val match = Words.clean(r.label.cut(300) + " " + r.hint.cut(300) + " " + r.value.cut(300)).any { it in want }
            return (if (match) 8 else 0) + (if (s.focus == r.id) 4 else 0) +
                (if (r.kind.holdsText) 3 else if (r.kind.pressable) 2 else 0) + (if (r.selected == true) 1 else 0)
        }
        val header = buildString {
            append("Screen ").append(s.title.cut(180).json).append(" in ").append(s.app.cut(90).json)
            if (s.url.isNotEmpty()) append("\nAddress ").append(s.url.cut(300).json)
            s.dialog?.let { append("\nDialog ").append(it.joinToString(" ").cut(600).json) }
            s.selection?.let { append("\nSelected text ").append(it.cut((room / 6).coerceAtLeast(1)).json) }
            if (s.partial) append("\nOnly part of the screen could be read.")
            if (s.hidden > 0) append("\nNotifications left out because they belong to private apps or don't say which app they are from: ${s.hidden}. Say so. Never guess what is in them.")
        }
        val omitted = "\n(Some controls are not listed.)"
        if (header.length + omitted.length > room) return Listing("(Screen omitted)".take(room.coerceAtLeast(0)), masked = true)
        val lines = s.rows.associate { r ->
            r.id to ("\n" + r.line(if (room > 20000) 1500 else 300) + if (s.focus == r.id) " (focused)" else "")
        }
        val keep = mutableSetOf<Int>()
        var left = room - header.length
        if (lines.values.sumOf { it.length } > left) left -= omitted.length
        for ((row, _) in s.rows.map { it to weight(it) }.sortedByDescending { it.second }) {
            val size = lines.getValue(row.id).length
            if (row.id !in keep && size <= left) { keep.add(row.id); left -= size }
        }
        return Listing(buildString {
            append(header)
            for (id in lines.keys) if (id in keep) append(lines.getValue(id))
            if (keep.size < lines.size) append(omitted)
        }, keep, masked = s != page)
    }

    /** A short update is unambiguous only when the header, order and ids stay the same. */
    fun changes(old: String, new: String): String? {
        if (new == old) return "(exactly as before)"
        val before = old.lines()
        val after = new.lines()
        if (before.size != after.size) return null
        val diff = StringBuilder("Same screen, except for these controls")
        for (i in before.indices) if (before[i] != after[i]) {
            if (!after[i].startsWith("[") || after[i].substringBefore(']') != before[i].substringBefore(']')) return null
            diff.append('\n').append(after[i])
        }
        return diff.toString().takeIf { it.length < new.length / 2 }
    }

    /** Every check must hold, and at least one must have become true. */
    fun proved(checks: List<Step>, before: Seen, after: Seen): Boolean {
        if (checks.size !in 1..3 || before.partial || after.partial) return false
        var fresh = false
        for (c in checks) {
            if (c.raw.keys == setOf("changed")) {
                val id = c.int("changed") ?: return false
                if (id == 0) {
                    if (before.rows.map { it.looks } == after.rows.map { it.looks }) return false
                } else {
                    val old = before.row(id)?.takeUnless { it.secret } ?: return false
                    if (old.looks == after.row(id)?.looks) return false
                }
                fresh = true
            } else {
                if (!holds(c, after)) return false
                if (!holds(c, before)) fresh = true
            }
        }
        return fresh
    }

    private val countdown = Regex("""\d{1,3}:\d{2}""")
    private val amount = Regex("""\d+(?:[.,:]\d+)*""")
    /** The page [now] is the one the brain [saw], except that a countdown or its bar has gone on since. What it said about it was true then. */
    fun ticked(saw: Seen, now: Seen): Boolean {
        fun same(a: String, b: String) = a == b || amount.replace(a, "0") == amount.replace(b, "0")
        return saw.samePage(now) && saw.rows.size == now.rows.size && saw.rows.zip(now.rows).all { (a, b) ->
            a.looks == b.looks || a.copy(label = "", value = "").looks == b.copy(label = "", value = "").looks && same(a.label, b.label) && same(a.value, b.value) &&
                (a.kind == Kind.PROGRESS || listOf(a.label, a.value).any { countdown.containsMatchIn(it) })
        }
    }

    /** Keep substring matching for prose, but never accept part of a number or price. */
    private fun contains(line: String, needle: String): Boolean {
        fun continues(at: Int, direction: Int): Boolean {
            val c = line.getOrNull(at) ?: return false
            return c.isDigit() || c in ".,'’ ٫٬" && line.getOrNull(at + direction)?.isDigit() == true
        }
        var start = line.indexOf(needle, ignoreCase = true)
        while (start >= 0) {
            if ((!needle.first().isDigit() || !continues(start - 1, -1)) &&
                (!needle.last().isDigit() || !continues(start + needle.length, 1))) return true
            start = line.indexOf(needle, start + 1, ignoreCase = true)
        }
        return false
    }

    private fun holds(c: Step, s: Seen): Boolean {
        fun text(key: String) = (c.raw[key] as? JsonPrimitive)?.takeIf { it.isString }?.content
        val row = s.row(c.id)?.takeUnless { it.secret }
        return when (c.raw.keys) {
            setOf("shows"), setOf("gone") -> {
                val key = c.raw.keys.single()
                val needle = text(key)?.flat?.takeIf { it.isNotBlank() } ?: return false
                val found = s.text.lineSequence().any { contains(it.flat, needle) }
                found == (key == "shows")
            }
            setOf("address") -> text("address")?.let { it.isNotBlank() && s.url.contains(it, true) } == true
            setOf("id", "selected") -> row?.selected != null && c.raw["selected"] == JsonPrimitive(row.selected)
            setOf("id", "value") -> row != null && text("value") == row.value
            else -> false
        }
    }

    private val wrong = Regex("""(?i)\b(errors?|invalid|incorrect|wrong|fail(ed|ure)?|denied|expired|rejected|declined|unavailable|unable to|required|mandatory|missing|cannot|could not|couldn't|not (yet )?(sent|found|valid|saved)|try again|already (taken|exists|used)|please (enter|select|choose|fill|check|provide|correct|add|pick|complete)|fehler|ungültig|erforderlich|fehlgeschlagen|obligatori[oa]s?|inválid[oa]s?|erreurs?|invalides?|obligatoires?|échoué|errore|verplicht|ongeldig|obrigatóri[oa])\b""")
    private val fine = Regex("""(?i)\b(no|0|zero|without any) (errors?|problems?|failures?|issues?)\b""")

    private fun complains(line: String) = wrong.containsMatchIn(fine.replace(line, " "))

    fun complaint(before: Seen, now: Seen): String? {
        if (now.dialog != null && before.dialog != null && before.key == now.key) {
            // The same dialog, still open: choosing a day in a calendar changes it too. Only a new line that says what is wrong counts.
            val said = now.dialog.indices.filter { now.dialog[it] !in before.dialog && complains(now.dialog[it]) }
            return veiled(now).dialog?.let { lines -> said.mapNotNull(lines::getOrNull).joinToString(" ").ifBlank { null } }
        }
        if (now.dialog != null) return veiled(now).let { it.dialog.orEmpty().joinToString(" ").ifBlank { it.title.ifBlank { "A dialog opened." } } }
        if (!before.samePage(now)) return null
        val at = now.rows.indexOfFirst { r ->
            r.kind == Kind.TEXT && !r.secret && r.label.isNotBlank() && r.label.length <= 240 &&
                complains(r.label) && before.rows.none { it.label == r.label || it.value == r.label }
        }
        return if (at < 0) null else veiled(now).rows[at].label
    }
}

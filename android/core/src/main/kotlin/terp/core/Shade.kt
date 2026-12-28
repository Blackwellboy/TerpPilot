package terp.core

import java.text.Normalizer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.coroutines.withContext

/** One explicit request. No notification access, history, planner or network voice. */
object Shade {
    private const val SYSTEM = "com.android.systemui"
    private val general = Regex(
        """(?:(?:read|check|read out|read aloud)(?: me)?(?: all)?(?: my| the)?|(?:do i have |are there )?any)(?: new| unread| latest)? (notifications|messages|texts)(?: out loud| aloud)?"""
    )
    private val sender = Regex("""what did ([\p{L}\p{M}'’-]+(?: [\p{L}\p{M}'’-]+){0,3}) (?:write|say|text|send)(?: me)?""")
    private val polite = Regex("""^(?:(?:can you|could you|would you|please|bitte|por favor|s'il te plaît|per favore),? ){1,2}|,? (?:please|bitte|por favor|s'il te plaît|per favore)$""")
    private val notifications = Regex(
        """what (?:did i miss|have i missed)|what are my (?:new |latest )?notifications|""" +
            """lies (?:mir )?(?:meine |die )?benachrichtigungen(?: vor)?|lee (?:mis |las )?notificaciones|lis (?:mes |les )?notifications|""" +
            """leia (?:as )?(?:minhas )?notificações|leggi (?:le )?(?:mie )?notifiche|lees (?:mijn |de )?meldingen(?: voor)?|""" +
            """läs (?:upp )?(?:mina )?aviseringar|læs (?:mine )?notifikationer(?: op)?|les (?:opp )?(?:mine )?varsler|""" +
            """przeczytaj (?:moje )?powiadomienia|bildirimler(?:imi|i) oku|прочитай (?:мои )?уведомления|прочитай (?:мої )?сповіщення|""" +
            """đọc thông báo(?: của tôi)?|通知を読んで|알림(?:을)? 읽어 ?줘|(?:读|朗读)(?:我的)?通知|اقرأ (?:الإشعارات|إشعاراتي)|""" +
            """(?:मेरी )?सूचनाएं पढ़ो|baca notifikasi(?: saya)?"""
    )
    private val missed = setOf(
        "was habe ich verpasst", "qué me perdí", "qu'est-ce que j'ai raté", "o que eu perdi", "cosa mi sono perso",
        "wat heb ik gemist", "vad har jag missat", "hvad er jeg gået glip af", "hva har jeg gått glipp av", "co mnie ominęło",
        "ne kaçırdım", "что я пропустил", "що я пропустив", "tôi đã bỏ lỡ gì", "何を見逃した", "내가 뭘 놓쳤어", "我错过了什么",
        "ماذا فاتني", "मैंने क्या मिस किया", "apa yang saya lewatkan"
    )
    private val messages = Regex(
        """(?:habe ich )?neue nachrichten|(?:hay )?mensajes nuevos|(?:de )?nouveaux messages|(?:tenho )?novas mensagens|(?:ho )?nuovi messaggi|""" +
            """nieuwe berichten|nya meddelanden|nye beskeder|nye meldinger|nowe wiadomości|yeni mesaj var mı|(?:есть )?новые сообщения|""" +
            """(?:є )?нові повідомлення|có tin nhắn mới không|新しいメッセージはある|새 메시지 있어|有新消息吗|هل هناك رسائل جديدة|नए संदेश हैं|ada pesan baru"""
    )

    suspend fun answer(goal: String, phone: Phone, closed: Closed?, says: (Line) -> String = Line::toString): Outcome? {
        val words = Normalizer.normalize(goal.flat.lowercase(), Normalizer.Form.NFC).replace('’', '\'')
            .trimEnd('.', '!', '?', '。', '？', '！', '؟', '।').trimEnd().removePrefix("¿").replace(polite, "")
        val from = sender.matchEntire(words)?.groupValues?.get(1)
        // “What did you say?” is about this conversation, not a sender called “you”.
        if (from != null && from.removeSuffix(" just") in setOf("i", "we", "you", "he", "she", "they", "it")) return null
        val kind = general.matchEntire(words)?.groupValues?.get(1)
        val all = kind == "notifications" || notifications.matches(words) || words in missed
        if (from == null && kind == null && !all && !messages.matches(words)) return null
        fun fail(key: Line.Template = Line.Key.SHADE_FAILED) = Outcome(Status.FAIL, says(Line(key)), aloud = "", localOnly = true, english = key.english)
        return try {
            if (phone.locked) return fail(Line.Key.UNLOCK_FIRST)
            val privateApps = closed?.read() ?: return fail()
            if (closed.cover("System UI", SYSTEM, "") != null) return fail()
            val lines = read(phone, closed, goal, from, all)
            currentCoroutineContext().ensureActive()
            when {
                phone.locked -> fail(Line.Key.UNLOCK_FIRST)
                lines == null || privateApps != closed.read() -> fail()
                else -> Outcome(Status.ANSWER, lines.joinToString(" ", transform = says), aloud = "", localOnly = true,
                    english = lines.joinToString(" "), speakHere = true)
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Halt) {
            throw e
        } catch (_: Exception) {
            fail()
        }
    }

    private fun Screen.allowed(key: PhoneKey, goal: String): Boolean {
        val step = Step("do" to "key", "keys" to key.word)
        return closed == null && !Gate.own(pack) && !Vaults.credentials(url) && Gate.ruledOut(step, this, goal) == null &&
            Gate.risk(step, this, spoken = goal) == null
    }

    private suspend fun read(phone: Phone, closed: Closed, goal: String, from: String?, all: Boolean): List<Line>? {
        val first = phone.current() ?: return null
        if (first.pack == SYSTEM) {
            if ((!first.isShade && first.title.isNotBlank()) || first.closed != null || phone.locked) return null
            val key = first.key
            val title = first.title
            runInterruptible { first.readAll() }
            if (phone.locked || first.closed != null || first.partial || !first.hasShadeControls() && !first.isShade) return null
            val now = phone.current() ?: return null
            if (now.pack != SYSTEM || now.key != key || now.title != title || now.closed != null) return null
            return summary(first.rows, phone.apps(), closed, from, all)
        }
        if (!first.allowed(PhoneKey.NOTIFICATIONS, goal) || phone.locked) return null
        val previous = first.key to first.pack
        currentCoroutineContext().ensureActive()
        try {
            first.key(PhoneKey.NOTIFICATIONS)
        } catch (_: Unsure) {
            // It may already be opening. Never repeat a key.
        }
        val shade = withContext(NonCancellable) { waitForShade(phone) } ?: return null
        val key = shade.key
        val title = shade.title
        fun same(screen: Screen) = screen.pack == SYSTEM && screen.key == key && screen.title == title
        var restored = false
        var verified = shade.isShade
        val result = try {
            currentCoroutineContext().ensureActive()
            if (phone.locked || shade.closed != null) return null
            runInterruptible { shade.readAll() }
            if (phone.locked || shade.closed != null || shade.partial || !same(shade)) return null
            verified = shade.isShade || shade.hasShadeControls()
            if (!verified) return null
            summary(shade.rows, phone.apps(), closed, from, all)
        } finally {
            // A blank System UI title is not proof of the shade, especially after Stop.
            suspend fun restore(checkBlank: Boolean) {
                if (phone.locked) return
                val now = phone.current() ?: return
                if (!same(now) || now.closed != null) return
                if (title.isBlank() && (verified || checkBlank)) {
                    runInterruptible { now.readAll() }
                    verified = !phone.locked && same(now) && now.closed == null && !now.partial && now.hasShadeControls()
                }
                if (!verified || !now.allowed(PhoneKey.BACK, goal) || phone.locked || !same(shade) || !same(now)) return
                val front = phone.current() ?: return
                if (!same(front) || front.closed != null || phone.locked) return
                try {
                    now.key(PhoneKey.BACK)
                } catch (_: Unsure) {
                    // Verify the result below.
                }
                restored = true
            }
            if (title.isBlank() && !currentCoroutineContext().isActive) {
                // The user stopped while this request was opening the shade. Recheck only for cleanup.
                withContext(NonCancellable) { withTimeoutOrNull(1200) { restore(checkBlank = true) } }
            } else restore(checkBlank = false)
        }
        if (restored) repeat(15) {
            if (phone.locked) return null
            val current = phone.current()
            if (current != null && current.pack != SYSTEM) return result.takeIf { previous == (current.key to current.pack) && current.closed == null }
            delay(80)
        }
        return null
    }

    private val Screen.isShade get() = pack == SYSTEM && title.lowercase().replace(" ", "") in panelNames

    private val panelNames = setOf("notificationshade", "notifications", "notificationpanel", "benachrichtigungen", "notificaciones", "notificações", "notifiche",
        "meldingen", "aviseringar", "notifikationer", "varsler", "powiadomienia", "bildirimler", "уведомления", "сповіщення", "thôngbáo", "通知", "알림", "الإشعارات", "सूचनाएं", "notifikasi")

    private fun Screen.hasShadeControls() = rows.any { it.code == "notification_stack_scroller" } ||
        rows.any { it.code == "header_label" } && rows.any {
            it.code == "dismiss_text" || it.code == "manage_text" || it.code == "app_name_text"
        }

    private suspend fun waitForShade(phone: Phone): Screen? {
        repeat(15) {
            if (phone.locked) return null
            val screen = phone.current()
            if (screen != null && screen.pack == SYSTEM && (screen.isShade || screen.title.isBlank())) {
                delay(300)
                return screen
            }
            delay(80)
        }
        return null
    }

    private data class Notice(val app: String, val age: Int, val title: String, val text: String)

    private val elapsed = Regex("""(\d{1,3}) *(s|sec|second|m|min|minute|h|hr|hour|d|day)s?(?: ago)?""")
    private fun age(text: String): Int? {
        if (text.equals("now", true) || text.equals("just now", true)) return 0
        val (n, unit) = elapsed.matchEntire(text)?.destructured ?: return null
        return n.toInt() * when (unit.first()) {
            's' -> 1
            'm' -> 60
            'h' -> 3600
            else -> 86400
        }
    }

    /** Android 16 folds the template into its clickable parent. Never infer a missing app from the sender. */
    private fun folded(row: Row): Notice? {
        if (row.kind != Kind.ROW || row.code != "expandableNotificationRow" || row.secret || row.web || !row.holds) return null
        val fields = row.label.flat.split(", ", limit = 5)
        if (fields.size != 5 || fields[1] != "•" || fields.any { it.isBlank() }) return null
        return Notice(fields[0], age(fields[2]) ?: return null, fields[3], fields[4])
    }

    /** Android 11 exposes adjacent template fields. A button, second header or unknown layout ends the card. */
    private fun notice(rows: List<Row>, start: Int): Notice? {
        if (rows[start].kind == Kind.ROW) return folded(rows[start])
        var index = start
        fun take(vararg codes: String): String? {
            val row = rows.getOrNull(index) ?: return null
            if (row.kind != Kind.TEXT || row.secret || row.web || row.code !in codes) return null
            index++
            return row.label.flat
        }
        val app = take("app_name_text")?.ifBlank { null } ?: return null
        take("time_divider")
        val age = take("time")?.let(::age) ?: Int.MAX_VALUE
        val title = take("title", "conversation_text")?.ifBlank { null } ?: return null
        if (rows.getOrNull(index)?.secret == true) return null
        val text = take("text", "big_text", "message_text").orEmpty()
        return Notice(app, age, title, text)
    }

    private val mail = Regex("""\b(messag\w*|messeng\w*|sms|chat|signal|whatsapp|telegram|e?mail|gmail|outlook|slack|discord|teams)\b""")
    private val numbers = Regex("""\p{N}(?:[\s.‐‑–—-]*\p{N}){3}""")
    private val mixed = Regex("""\b(?=[\p{L}\p{N}]*\p{N})(?=[\p{L}\p{N}]*\p{L})[\p{L}\p{N}]{4,12}\b""")
    private val code = Regex("""(?i)\b(?:codes?|otp|2fa|passcodes?|login|verification|sign[ -]?in|one[ -]?time|tan|bank\w*)\b|验证码|驗證碼|認証コード|確認コード|인증 ?번호|код подтверждения|رمز التحقق""")
    private val hidden = Regex("""(?i)\b(?:(?:content|preview|message|details|notification|text) (?:is )?hidden|hidden (?:content|preview|message)|unlock to (?:view|read|see)|sensitive content)\b""")
    private val sentence = Regex("""(?<=[.!?。！？])(?:\s+|$)""")

    private fun preview(n: Notice, app: AppInfo): Line {
        // Check the entire card before clipping. A code cue may straddle the title and the message.
        val body = "${app.name} ${n.title} ${n.text}".flat
        val probe = "$body 000000".lowercase()
        if (hidden.containsMatchIn(body) || containsSecret(body)) return Line(Line.Key.SHADE_HIDDEN)
        if (code.containsMatchIn(body) || numbers.containsMatchIn(body) || mixed.containsMatchIn(body) ||
            Describe.hideCodes(probe) != probe) return Line(Line.Key.SHADE_CODE)
        val title = n.title.cut(48).trimEnd('.', '!', '?')
        val name = app.name.flat.cut(36)
        if (n.text.isEmpty()) return Line(Line.Key.SHADE_TITLE, title, name)
        val first = sentence.split(n.text, limit = 2).first().cut(95)
        val end = if (first.last() in ".!?。！？…") "" else "."
        return Line(Line.Key.SHADE_PREVIEW, title, name, first + end)
    }

    private const val CARD = "expandableNotificationRow"
    private const val SOURCE = "app_name_text"
    private val feet = setOf("header_label", "btn_clear_all", "manage_text", "dismiss_text", "clear_all", "history")
    private val template = Regex("title|text|big_text|message_text|message_name|conversation_text|header_text\\w*|inbox_text\\d+|chronometer")

    /**
     * The open panel shows the words of every app. Those of a private app are taken out before a brain can get them.
     * A folded card often doesn't say whose it is: with private apps in the list, such a card is taken out as well.
     */
    internal fun veiled(page: Seen, closed: Closed, installed: () -> List<AppInfo>): Seen {
        if (page.pack != SYSTEM || page.rows.none { it.code == CARD || it.code == SOURCE || template.matches(it.code) }) return page
        val strict = closed.read()?.isNotEmpty() ?: true
        val sources = installed().groupBy { Words.joined(it.name) }
        fun private(source: String?): Boolean {
            val apps = source?.let { sources[Words.joined(it)] }.orEmpty()
            return if (apps.isEmpty()) strict else apps.any { closed.coverLine(it.name, it.pack, "") != null }
        }
        // "Messages, •, now, Mia, At the park" names its app. "Priya, •, now, Meet at nine" begins with the title.
        fun source(label: String) = label.flat.split(", ").let { if (it.getOrNull(1) == "•" && it.size < 5) null else it[0] }
        fun Box.holds(other: Box) = this != Box.NONE && other != Box.NONE && other.left >= left && other.top >= top && other.right <= right && other.bottom <= bottom

        var hidden = 0
        var gone: Box? = null
        var shown: Box? = null
        // A card without a frame of its own goes on until the next one begins. Null: nobody said whose words these are.
        var open: Boolean? = null
        val rows = page.rows.filter { row ->
            if (gone?.holds(row.box) == true) return@filter false
            when {
                row.code == CARD -> private(source(row.label)).also {
                    if (it) hidden++
                    gone = row.box.takeIf { _ -> it }
                    shown = row.box.takeUnless { _ -> it }
                    open = if (row.box == Box.NONE) !it else null
                }.not()
                shown?.holds(row.box) == true -> true
                row.code == SOURCE -> private(row.label).also { if (it) hidden++; open = !it }.not()
                row.code in feet -> { open = null; true }
                open == null && strict && template.matches(row.code) -> { if (row.code == "title" || row.code == "conversation_text") hidden++; false }
                else -> open != false
            }
        }
        if (rows.size == page.rows.size) return page
        return page.copy(rows = rows, hidden = maxOf(hidden, 1), focus = page.focus?.takeIf { id -> rows.any { it.id == id } }, selection = null)
    }

    private fun summary(rows: List<Row>, apps: List<AppInfo>, closed: Closed, from: String?, all: Boolean): List<Line>? {
        val sources = apps.groupBy { Words.joined(it.name) }
        val notices = rows.indices.mapNotNull { notice(rows, it) }
        if (notices.isEmpty() && rows.none { it.code == "no_notifications" }) return null
        val lines = mutableListOf<Line>()
        var privateCount = 0
        var more = 0
        for (n in notices.sortedBy { it.age }) {
            val name = Words.joined(n.app)
            val app = sources[name]?.singleOrNull() ?: continue
            if (app.pack == SYSTEM || app.pack == "android" || Gate.own(app.pack)) continue
            if (!all && from == null && !mail.containsMatchIn(name) && !mail.containsMatchIn(app.pack)) continue
            val reason = closed.coverLine(app.name, app.pack, n.title) ?: if (n.app == app.name) null else closed.coverLine(n.app, app.pack, n.title)
            if (reason != null) {
                if (reason == Closed.PRIVATE_LINE && from == null) privateCount++
                continue
            }
            if (from != null && Words.joined(n.title) != Words.joined(from)) continue
            if (lines.size < 5) lines.add(preview(n, app)) else more++
        }
        if (more > 0) lines.add(Line(Line.Key.SHADE_MORE, more))
        if (privateCount > 0) lines.add(Line(Line.Key.SHADE_PRIVATE, privateCount))
        return lines.ifEmpty { listOf(Line(if (all) Line.Key.SHADE_EMPTY else Line.Key.SHADE_NO_MESSAGES)) }
    }
}

package terp.core

import terp.core.Asked.*

/** Reads what a question is about off the page and the control in it. What it cannot see it calls unknown, and never fills in from anywhere else. */
internal object Facts {
    /** Nothing for steps that press no control: opening an address, a note, a timer. Their question is a sentence. [target] is what [step] will touch. [known]: earlier screens. */
    fun read(step: Step, page: Seen, target: Row?, known: String = ""): Asked? {
        val gesture = step.act == "point" || step.act == "swipe"
        val enter = step.act == "key" && PhoneKey.of(step.string("keys").orEmpty()) == PhoneKey.ENTER
        if (!gesture && !enter && step.act !in setOf("click", "hold", "set") || Gate.own(page.pack)) return null
        val app = App(page.app, page.pack, if (page.url.isBlank()) "" else Vaults.host(page.url))
        val how = when {
            step.act == "swipe" -> How.SWIPE
            step.act == "hold" || step.string("how") == "hold" -> How.HOLD
            enter -> How.ENTER
            target?.kind == Kind.CHECKBOX -> {
                val on = if (step.act == "set") Gate.switched(step.string("value").orEmpty()) else target.selected != true
                if (on == null) How.SET else if (on) How.ON else How.OFF
            }
            step.act == "set" -> How.SET
            else -> How.TAP
        }
        // A bare place on a map or a drawing. The user sees it marked.
        if (target == null) return if (gesture) Asked(Deed.PRESS, "", app, how) else null
        if (target.secret || step.act == "set" && target.kind.holdsText) return null
        val facts = Reading(page, target, how, app, known).asked(step.string("value").orEmpty())
        return Gate.effect(facts, page, target, step.act)
    }

    private class Reading(val page: Seen, val target: Row, val how: How, val app: App, val known: String) {
        val pack = page.pack.lowercase()
        val name = Gate.title(target)
        val word = Gate.plain(name)
        val code = Gate.code(target)
        val rows = page.rows.filter { !it.secret && it.id != target.id }
        val boxes = page.rows.filter { it.kind.holdsText && !it.secret && !Gate.searches(it.label, it.hint) }
        val messages = boxes.filter { !receives(it) && Gate.message(it, pack) }
        /** The same button once more, so a name at the top of the page cannot tell which one this is. */
        val twins = word.isNotEmpty() && rows.any { it.kind == target.kind && Gate.plain(Gate.title(it)) == word }
        val says = page.dialog.orEmpty().filter { line ->
            line.isNotBlank() && page.rows.none { (it.kind.pressable || it.kind.holdsText) && it.label == line }
        }

        fun asked(value: String): Asked {
            val deed = deed().let { if (it == Deed.SEND && how != How.ENTER && money()) Deed.PAY else it }
            // Money goes to somebody.
            val given = deed == Deed.PAY && gives.containsMatchIn(word)
            val to = when (deed) {
                Deed.SHARE -> listOf(name).filter { it.isNotBlank() }.map(::who)
                Deed.CALL -> callee()
                Deed.SEND -> people()
                Deed.POST, Deed.PAY, Deed.PRESS -> if (given) people() else receivers()
                else -> emptyList()
            }.distinct()
            val written = boxes.filter { it.value.isNotBlank() && !receives(it) }
            val body = when {
                how == How.ENTER && target.kind.holdsText -> target
                deed == Deed.SEND || deed == Deed.POST -> written.firstOrNull { it in messages } ?: written.lastOrNull { it.kind == Kind.AREA } ?: written.singleOrNull()
                else -> written.firstOrNull { it in messages }
            }
            val things = things(deed, body == null)
            val here = heading(deed)
            val money = if (deed == Deed.BUY || deed == Deed.PAY || deed == Deed.BOOK || deed == Deed.PRESS) amounts() else emptyList()
            val total = Money.one(money)
            val what = written.isNotEmpty() || things.isNotEmpty() || told(Deed.SEND) != null
            val unknown = buildSet {
                val people = deed == Deed.SEND || deed == Deed.SHARE || deed == Deed.CALL || given
                if (people && to.isEmpty()) add(Part.WHO)
                if (people && to.any(::ambiguous)) add(Part.WHICH)
                when (deed) {
                    Deed.SEND, Deed.POST -> if (!what) add(Part.WHAT)
                    Deed.DELETE, Deed.INSTALL, Deed.ALLOW -> if (things.isEmpty() && says.isEmpty() && here.isEmpty()) add(Part.WHAT)
                    Deed.BOOK -> {
                        if (things.isEmpty() && says.isEmpty() && here.isEmpty() && written.isEmpty()) add(Part.WHAT)
                        // A table at a restaurant has no price.
                        if (total == null && money.isNotEmpty()) add(Part.TOTAL)
                    }
                    Deed.BUY, Deed.PAY -> if (total == null) add(Part.TOTAL)
                    else -> {}
                }
            }
            return Asked(deed, name.ifBlank { code }, app, how, to, if (how == How.SET) value else body?.value.orEmpty(),
                written.filter { it.id != body?.id }.map { Gate.Typed(Gate.title(it), it.value) }, things, says,
                here.takeUnless { h -> to.any { it.name == h } }.orEmpty(), total, forever(), unknown)
        }

        private fun deed(): Deed {
            if (how == How.SWIPE || how == How.SET || target.kind == Kind.CHECKBOX || target.kind == Kind.SLIDER) return Deed.PRESS
            if (target.kind.holdsText) return if (how == How.ENTER && target in messages && target.value.isNotBlank()) Deed.SEND else Deed.PRESS
            // What a list shows reads like a sentence. That is no button.
            val content = target.kind == Kind.ROW && word.count { it == ' ' } > 3
            if (!content) Deeds.of(word, boxes.isNotEmpty())?.let { return it }
            val calm = Verbs.harmless(word, Tongue.ENGLISH) || Gate.denied(word)
            if (!calm && Gate.permits(pack)) return Deed.ALLOW
            // "Just once" beside the list chooses nobody.
            if (!calm && Gate.shares(pack, page.title) && (target.kind == Kind.ROW || target.kind == Kind.BUTTON && pack != "android" && "resolver" !in pack) && rows.none { opens.containsMatchIn(it.label) })
                return Deed.SHARE
            if (!calm) Deeds.ofCode(code)?.let { return it }
            return when {
                target.kind == Kind.BUTTON && Gate.priced(word) -> Deed.BUY
                !content && Gate.numbers(word).isNotEmpty() -> Deed.CALL
                else -> Deed.PRESS
            }
        }

        // Who it goes to

        private fun receives(r: Row) = r.kind.holdsText && (receiverBox.containsMatchIn(Gate.plain(r.label.ifBlank { r.hint })) || Gate.code(r).let { receiverCode.containsMatchIn(it) || it in copies })

        /** The name on the button or in the app's own question: "Send photo to Priya?" */
        private fun told(deed: Deed) = (listOf(name) + says).map { Deeds.rest(deed, it) }.firstOrNull { it.isNotEmpty() }?.let(::who)

        /** A box called "To" counts first, then the heading of a chat. */
        private fun people(): List<Who> {
            told(Deed.SEND)?.let { return listOf(it) }
            val to = rows.filter(::receives)
            if (to.isNotEmpty()) return to.map { it.value.ifBlank { beside(it).takeIf(mail::containsMatchIn).orEmpty() } }.filter { it.isNotBlank() }.map(::who)
            val partner = listOfNotNull(partner())
            // Anybody can write a message that says "To: Mum".
            return (if (Gate.chats(pack)) partner else receivers().ifEmpty { partner }).ifEmpty { listOfNotNull(hinted()) }
        }

        /** Everybody the page names as a receiver: a box called "To", a line "To: Priya", the app's own mark for it. */
        private fun receivers(): List<Who> {
            // Under the box for the message can be an older one with a line like that.
            val end = messages.filter { it.box.area > 0 }.minOfOrNull { it.box.bottom } ?: Int.MAX_VALUE
            return rows.filter { it.box.top < end }.mapNotNull { r ->
                val label = Gate.title(r)
                when {
                    r.kind.holdsText -> r.value.takeIf { it.isNotBlank() && receives(r) }
                    alone.matches(Gate.plain(label)) -> beside(r).ifBlank { null }?.takeIf { r.kind == Kind.TEXT }
                    else -> named.matchEntire(label)?.groupValues?.drop(1)?.firstOrNull { it.isNotBlank() }
                        ?: label.takeIf { receiverCode.containsMatchIn(Gate.code(r)) && person(r) }
                }
            }.map(::who)
        }

        /** Whose chat this is, from its heading. */
        private fun partner(): Who? {
            val heading = open(rows.filter { !it.kind.holdsText && Gate.header.containsMatchIn(Gate.code(it)) && person(it) })
                ?: if (Gate.chats(pack)) bar() else null
            if (heading != null) {
                // Some apps show the number in a line of its own under the name.
                val next = rows.getOrNull(rows.indexOf(heading) + 1)?.takeIf { !it.kind.holdsText }?.let { who(it.label) }
                return who(Gate.title(heading)).let { if (it.number.isEmpty() && next != null && next.name.isEmpty()) it.copy(number = next.number) else it }
            }
            return null
        }

        /** Weaker signs of who it is. */
        private fun hinted(): Who? {
            messages.firstNotNullOfOrNull { hinted.matchEntire(it.label.ifBlank { it.hint }.flat)?.groupValues?.get(1) }?.let { return who(it) }
            if (Gate.chats(pack) && own(page.title)) return who(page.title)
            // An answer in the notification shade goes to whoever the notification is from.
            if (pack.endsWith(".systemui")) return rows.filter { it.kind == Kind.ROW && it.box.area > target.box.area && it.box.has(target.box.x, target.box.y) }
                .minByOrNull { it.box.area }?.label?.takeIf { it.isNotBlank() }?.let(::Who)
            return null
        }

        private fun callee(): List<Who> {
            told(Deed.CALL)?.let { return listOf(it) }
            if (Gate.numbers(word).isNotEmpty()) return listOf(who(name))
            if (twins) return listOf(beside(target)).filter { it.isNotBlank() }.map(::who)
            boxes.firstOrNull { it !in messages && digits.matches(it.value.trim()) }?.let { return listOf(Who("", it.value.trim())) }
            people().takeIf { it.isNotEmpty() }?.let { return it }
            if (!Gate.phones(pack)) return emptyList()
            // A card in the address book: the name on top, and the number if there is only one.
            val numbers = rows.mapNotNull { r -> Gate.numbers(r.label).singleOrNull() }.distinct()
            val person = rows.firstOrNull { it.kind == Kind.TEXT && person(it) && Gate.numbers(it.label).isEmpty() }?.label.orEmpty()
            return listOf(Who(person, numbers.singleOrNull().orEmpty())).filter { it.name.isNotEmpty() || it.number.isNotEmpty() }
        }

        /** Two people called Tom, seen here or on an earlier screen with a number each, and nothing beside this one says which it is. */
        private fun ambiguous(who: Who): Boolean {
            if (who.number.isNotEmpty() || who.name.isEmpty()) return false
            val line = Regex("""${Regex.escape(who.name)}(?: ?[,;:·•|()<-]+ ?(?:\p{L}{2,12}[\s,;:·•|()<-]{1,3})?| )(\+?[\d() .-]{6,}\d|\S+@\S+\.\w+)[)>]?(?:[\s,;:·•|()-]{1,3}\p{L}{2,12})?""", RegexOption.IGNORE_CASE)
            return (known.lineSequence() + page.rows.asSequence().filter { !it.secret }.map { it.label })
                .mapNotNull { line.matchEntire(it.flat)?.groupValues?.get(1)?.let(::same) }.distinct().take(2).count() > 1
        }

        // With or without the code of the country.
        private fun same(number: String) = if ('@' in number) number.lowercase() else number.filter(Char::isDigit).takeLast(8)

        /** A name and not one of the app's own words, such as "New message". */
        private fun person(r: Row) = own(Gate.title(r))
        private fun own(text: String): Boolean {
            val n = Gate.plain(text)
            return n.any(Char::isLetterOrDigit) && n != Gate.plain(page.app) && !usual.matches(n) && !Verbs.harmless(n, Tongue.ENGLISH) && !Gate.label(text)
        }

        /** On a tablet the list stands beside the open chat, with a title of its own in the same bar. The chat's stands above the box for the message. */
        private fun open(names: List<Row>): Row? {
            val box = messages.firstOrNull { it.box.area > 0 }?.box ?: return names.firstOrNull()
            return names.firstOrNull { it.box.left < box.right && it.box.right > box.left } ?: names.firstOrNull()
        }

        /** The name in the bar at the top, beside the app's buttons. A message further down never counts. */
        private fun bar(): Row? {
            val placed = rows.filter { it.box.area > 0 && !it.kind.holdsText }
            val top = placed.minByOrNull { it.box.top }?.box ?: return null
            if (top.top > page.height / 5 || top.height > page.height / 6) return null
            val line = placed.filter { it.box.y in top.top..top.bottom && it.box.height <= page.height / 6 }
            val buttons = line.filter { it.kind == Kind.BUTTON }
            if (buttons.isEmpty()) return null
            // The name can be a button itself. Then it is the wide one between the icons.
            return open(line.sortedBy { it.box.left }.filter { (it.kind == Kind.TEXT || it.kind == Kind.ROW) && person(it) })
                ?: buttons.singleOrNull { one -> buttons.size > 1 && person(one) && buttons.all { it == one || it.box.width * 2 < one.box.width } }
        }

        /** What stands on the same line. */
        private fun beside(r: Row): String {
            val near = if (r.box.area == 0L) listOfNotNull(page.rows.getOrNull(page.rows.indexOfFirst { it.id == r.id } + 1))
                else page.rows.filter { it.id != r.id && it.box.area > 0 && it.box.height < page.height / 3 && r.box.y in it.box.top until it.box.bottom }.sortedBy { it.box.left }
            return near.filter { !it.secret && it.id != target.id && !Gate.label(Gate.title(it)) && !receives(it) }
                .map { if (it.kind.holdsText) it.value else it.label }.filter { it.isNotBlank() }.joinToString(", ")
        }

        // What it is about

        private fun heading(deed: Deed): String {
            if (own(page.title)) return page.title
            (open(rows.filter { !it.kind.holdsText && Gate.header.containsMatchIn(Gate.code(it)) && person(it) }) ?: bar())?.let { return Gate.title(it) }
            if (twins || says.isNotEmpty() || deed !in setOf(Deed.DELETE, Deed.INSTALL, Deed.BOOK, Deed.ALLOW)) return ""
            return rows.firstOrNull { it.kind == Kind.TEXT && person(it) && Money.all(it.label).isEmpty() }?.label.orEmpty()
        }

        private fun things(deed: Deed, bare: Boolean): List<String> {
            val chosen = rows.filter { it.selected == true && it.kind != Kind.TAB && !it.kind.holdsText }
            val here = if (twins) listOf(beside(target)) else emptyList()
            return when (deed) {
                Deed.SEND, Deed.POST -> chosen.map { it.name } + rows.filter { r ->
                    val label = Gate.plain(r.label)
                    !r.kind.holdsText && r.label.isNotBlank() && !Verbs.harmless(label, Tongue.ENGLISH) && (attached.containsMatchIn(label) && (r.kind != Kind.BUTTON || file.containsMatchIn(r.label)) || attachedCode.containsMatchIn(Gate.code(r)) ||
                        // Without a text the picture or the file is the message. In an open chat it can also be an old one.
                        bare && (messages.isEmpty() || messages.any { "caption" in Gate.plain(it.label + " " + it.hint) }) && (file.containsMatchIn(r.label) || r.kind == Kind.IMAGE && picture.containsMatchIn(label)))
                }.map { it.label }
                Deed.SHARE -> rows.filter { previewCode.containsMatchIn(Gate.code(it)) }.map { it.label }
                Deed.DELETE -> listOf(Deeds.rest(deed, name)) + here + chosen.map { it.name }
                Deed.INSTALL -> here
                Deed.BUY, Deed.PAY, Deed.BOOK -> here + rows.filter { r ->
                    !r.kind.holdsText && (times.containsMatchIn(r.label) || Money.all(r.label).isNotEmpty() && !extra.containsMatchIn(Gate.plain(r.label)) && sum(r).isEmpty())
                }.map { r -> if (r.label.any(Char::isLetter)) r.label else (beside(r) + " " + r.label).trim() } + chosen.map { it.name }
                Deed.PRESS -> chosen.map { it.name }
                else -> emptyList()
            }.filter { it.isNotBlank() }.distinct()
        }

        private fun forever() = (says + name).map(Gate::plain).any { line -> gone.any { it in line } }

        /** "Send" in a banking app: there is an amount to send, or a price and nowhere to write a message. */
        private fun money() = boxes.any { amount.containsMatchIn(Gate.plain(it.label + " " + it.hint)) } || messages.isEmpty() && amounts().isNotEmpty()

        /** The amounts that say what this costs. Several different ones: nobody knows which. */
        private fun amounts(): List<Total> {
            val button = Money.all(name)
            val now = button + rows.flatMap(::sum)
            if (now.isNotEmpty()) {
                if (now.any { it.per.isNotEmpty() }) return now
                // "Total today $0.00" and below it "then $9.99 a month": the first alone would not say what this costs.
                return now + rows.filter { !it.kind.holdsText }.flatMap { Money.all(it.label + " " + it.value) }
                    .filter { later -> later.per in periods && now.all { it.amount < later.amount } }
            }
            // What the user wrote into "Amount".
            val asked = boxes.filter { amount.containsMatchIn(Gate.plain(it.label + " " + it.hint)) }
            if (asked.isNotEmpty()) return asked.mapNotNull { box -> Money.all(box.value).singleOrNull() ?: Money.number(box.value)?.let { Total(it, "") } }
            if (twins) return Money.all(beside(target))
            return rows.filter { !it.kind.holdsText && !extra.containsMatchIn(Gate.plain(it.label)) }.flatMap { Money.all(it.label + " " + it.value) }
        }

        /** The amount on a line called "Total", or beside it. Several if the line names more than one that could be meant. */
        private fun sum(r: Row): List<Total> {
            if (r.kind.holdsText) return emptyList()
            val hit = totals.find(r.label) ?: return emptyList()
            if (untaxed.containsMatchIn(r.label)) return emptyList()
            val line = r.label.drop(hit.range.first) + " " + r.value
            val open = aside.replace(line, " ")
            // The tax inside it and the price before the discount are no second total.
            for (words in listOf(within.replace(open, " "), open, line)) Money.all(words).ifEmpty { null }?.let { return it }
            // Written before it: "12 € total".
            return (Money.all(r.label) + Money.all(beside(r))).take(1)
        }

        private fun who(text: String): Who {
            val words = text.flat
            if (digits.matches(words)) return Who("", words)
            val one = (mail.findAll(words).map { it.value } + Gate.numbers(words)).toList().singleOrNull()?.let { if (')' in it) it else it.trimStart('(') } ?: return Who(words)
            return Who(empty.replace(words.replaceFirst(one, " "), " ").flat.trim(*" ,;:<>()·•|-".toCharArray()), one)
        }
    }

    private val mail = Regex("""[\p{L}\p{N}._%+-]+@[\p{L}\p{N}-]+(?:\.[\p{L}\p{N}-]+)+""")
    private val digits = Regex("""\+?[\d() *#.-]*\d[\d() *#.-]{2,}""")
    private val empty = Regex("""<\s*>|\(\s*\)""")

    private const val TO = "to|cc|bcc|an|para|a|à|pour|aan|till|til|do|kime|кому|宛先|받는 ?사람|收件人|收款人|إلى|الى|प्रति|kepada|đến"
    private val receiverBox = Regex("""^(?:$TO)(?:$|[^\p{L}\p{N}]*[:：,;(<])|^(?:recipients?|to recipients?|phone number|guests|attendees|beneficiary|payee|empfanger|destinataires?|destinatarios?|destinatari[oa]?|ontvanger|odbiorca|mottagare|modtager|mottaker|alici|получатель|отримувач|penerima)(?![\p{L}\p{N}])""")
    private val copies = setOf("to", "cc", "bcc")
    private val receiverCode = Regex("""\b(?:recipients?|to field|to chip|contact chip|payee|beneficiary)\b""")
    private val alone = Regex("""(?:$TO|recipients?)[^\p{L}\p{N}]*""")
    // "To Mia" without a colon only before a name: "To reply, tap here" is none.
    private val opens = Regex("""^(?:open with|complete action|öffnen mit|abrir con|abrir com|ouvrir avec|apri con|openen met)\b""", RegexOption.IGNORE_CASE)
    private val named = Regex("""\s*(?i:$TO|recipients?|sending to|message to|chat with|replying to|reply to|invite|guests|attendees)\s*[:：]\s*(.*\S)\s*|\s*(?:To|Cc|Bcc|Sending to|Message to|Chat with|Replying to)\s+(?!Do\b|do\b)([^\p{Ll}\s].*\S|\S)\s*""")
    private val hinted = Regex("""(?:Message|Reply to|Write to|Text) ([@#]?[^\p{Ll}\s.…].*)""")
    private val usual = Regex("""(?:(?:new|your|my|all|edit|group|text|direct|write|create|compose|main|chat|chats|conversations?|messages?|messaging|message|e-?mail|mail|sms|thread|reply|post|draft|activity|details?|online|typing|today|yesterday|untitled|home|page|send|confirm|review|checkout|payment)[ .…]*)+""")

    private val gives = Regex("""^[^\p{L}\p{N}]*(?:transfer|send|überweisen|uberweisen|transferir|virer|trasferisci|overmaken|overfor|przelej|перевести|переказати|chuyen tien|送金|송금|转账|轉帳|تحويل)""")
    private val attached = Regex("""^(?:attached|attachments?|anhang|piece jointe|adjunto|anexo|allegato|bijlage|zalacznik|bilaga|vedhaeftet|vedlegg)\b.*\S""")
    private val attachedCode = Regex("""\b(?:attachments?|attached|thumbnail|media preview)\b""")
    private val previewCode = Regex("""\b(?:content preview \w+|headline|preview text|preview title)\b""")
    private val file = Regex("""\S\.(?:pdf|jpe?g|png|gif|webp|heic|mp[34]|mov|m4a|docx?|xlsx?|pptx?|txt|zip|csv|apk)\b""", RegexOption.IGNORE_CASE)
    private val picture = Regex("""\b(?:photo|picture|image|video|gif|sticker|screenshot|foto|bild|imagen|imagem|immagine)\b""")

    private val times = Regex("""\d ?[×x] ?\p{L}|\p{L} ?[×x] ?\d""")
    private val amount = Regex("""\b(?:amount|betrag|montant|importe|monto|valor|importo|bedrag|kwota|belopp|belob|tutar|jumlah|so tien)\b|сумма|сума|金額|금액|金额|المبلغ|राशि""")
    private val totals = Regex("""(?<![\p{L}-]|\bsub )(?:total(?! (?:savings?|saved|items?|discount))|grand total|amount due|to pay|you pay|gesamt(?:betrag|summe|preis)?|summe|zu zahlen|totale|totaal|te betalen|razem|do zapłaty|suma|totalt|""" +
        """att betala|i alt|at betale|å betale|toplam|ödenecek|tổng(?: cộng)?)(?!\p{L})|итого|к оплате|всього|разом|до сплати|合計|支払い金額|합계|총액|결제 금액|总计|合计|總計|应付|المجموع|الإجمالي|कुल""", RegexOption.IGNORE_CASE)
    // Lines that are part of the total, or only on the way there.
    private val extra = Regex("""\b(?:sub-?total|zwischensumme|sous-total|shipping|delivery|tax|gst|vat|mwst|tva|iva|fee|fees|discount|saved?|savings?|versand|steuer|livraison|envio|frete|spedizione)\b|小計|소계|送料|배송비|运费""")
    private const val INSIDE = """(?<!\p{L})(?:incl\w*|inkl\w*|inc|compris\w*|tax|gst|vat|mwst|tva|iva|moms|btw|was|statt|instead|saved?|savings?|discount|НДС|ПДВ)(?!\p{L})|税|부가세"""
    private val aside = Regex("""[(\[][^()\[\]]*(?:$INSIDE)[^()\[\]]*[)\]]""", RegexOption.IGNORE_CASE)
    private val within = Regex("""(?:$INSIDE).*?(?=[,;](?!\d)|[·|]|$)""", RegexOption.IGNORE_CASE)
    private val periods = ("mo month months monthly yr year years yearly annum wk week weeks weekly day days daily monat jahr woche tag mois an semaine jour mes ano año semana dia día mese anno settimana giorno maand jaar dag " +
        "månad vecka år måned uke uge miesiąc rok tydzień ay yıl hafta месяц год неделю місяць рік тиждень bulan tahun minggu tháng năm 月 年 週 周 日 월 년 주 माह वर्ष شهر شهريا سنة سنويا").split(" ").toSet()
    private val untaxed = Regex("""before|excl|without|vor steuer|ohne|hors|sin iva|小計|소계""", RegexOption.IGNORE_CASE)
    /** The words that say so by themselves, and those that also stand beside “free”: “permanently”, “forever”. */
    internal fun cannotUndo(line: String) = gone.any { it !in lasting && it in line }
    internal fun lasts(line: String) = lasting.any { it in line }
    private val lasting = listOf("permanently", "forever", "endgültig", "permanentemente", "definitivamente", "définitivement", "definitief", "trwale", "kalıcı olarak", "навсегда", "назавжди",
        "영구", "نهائيا", "हमेशा के लिए", "secara permanen", "vĩnh viễn").map(Gate::plain).toSet()
    private val gone = listOf("cannot be undone", "can't be undone", "can’t be undone", "can not be undone", "permanently", "forever", "irreversible", "cannot be recovered", "can't be recovered", "can’t be recovered",
        "endgültig", "unwiderruflich", "nicht rückgängig", "no se puede deshacer", "permanentemente", "definitivamente", "définitivement", "irréversible", "não pode ser desfeita", "não é possível desfazer",
        "non può essere annullata", "irreversibile", "niet ongedaan", "definitief", "nie można cofnąć", "trwale", "kan inte ångras", "kan ikke fortrydes", "kan ikke angres", "geri alınamaz", "geri alamazsınız", "kalıcı olarak",
        "нельзя отменить", "навсегда", "безвозвратно", "не можна скасувати", "назавжди", "元に戻せません", "元に戻すことはできません", "取り消すことはできません", "取り消せません", "完全に削除", "되돌릴 수 없", "영구", "无法撤消", "無法復原", "永久删除", "永久刪除", "لا يمكن التراجع", "لا يمكنك التراجع", "نهائيا",
        "पूर्ववत नहीं", "हमेशा के लिए", "tidak dapat diurungkan", "secara permanen", "không thể hoàn tác", "vĩnh viễn").map(Gate::plain)
}

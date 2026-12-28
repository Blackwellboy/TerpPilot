package terp.core

import java.text.Normalizer
import kotlinx.coroutines.*
import kotlinx.coroutines.selects.select

/** What the user says or types while a request runs: "wait", "no, the other one", "also add milk".
 * It comes from any thread, and the pilot looks here before each step. None of it is ever a yes. */
internal class Later(private val goal: String) {
    /** The plan does not know the newest words, so none of its steps may run. */
    class Heard : Exception()

    private val words = mutableListOf<String>()
    private var known = 0
    private var pauses = 0
    private var pause: CompletableDeferred<Unit>? = null
    private var card: CompletableDeferred<Unit>? = null
    private var over = false

    /** Rings when there are words that the plan does not know. */
    @Volatile var bell = CompletableDeferred<Unit>()
        private set

    /** false: not taken. Nothing runs any more, it was no answer to the open card, or it is something we never keep. */
    @Synchronized fun add(said: String): Boolean {
        val text = said.flat
        if (over || text.isEmpty() || containsSecret((all + text).joinToString(" "))) return false
        when (val kind = kind(text)) {
            // An open card waits for the user anyway.
            Kind.WAIT -> if (card == null && pause == null) {
                pause = CompletableDeferred()
                pauses++
            }
            Kind.GO_ON, Kind.NOD -> {
                if (card != null) return false
                if (kind == Kind.GO_ON) goOn()
            }
            else -> {
                val open = card
                if (open != null && kind != Kind.SKIP) {
                    if (refuses(plain(text))) {
                        open.complete(Unit)
                        return true
                    }
                    if (unclear(plain(text))) return false
                }
                if (words.size >= 12) return false
                words += text
                goOn()
                bell.complete(Unit)
            }
        }
        return true
    }

    private fun goOn() {
        pause?.complete(Unit)
        pause = null
    }

    val all: List<String> @Synchronized get() = listOf(goal) + words
    val fresh: Boolean @Synchronized get() = words.size > known
    val paused: Boolean @Synchronized get() = pause != null
    /** A change needs some turns of its own, but there is an end to it. */
    val turns: Int @Synchronized get() = 12 + 4 * minOf(words.size + pauses, 6)

    /** From here on the plan knows everything that was said. */
    @Synchronized fun read() {
        known = words.size
        if (bell.isCompleted) bell = CompletableDeferred()
    }

    /** Was "skip that" all that came? Then the rest of the plan is still good. */
    @Synchronized fun skipped(): Boolean {
        val new = words.drop(known)
        if (new.isEmpty() || new.any { kind(it) != Kind.SKIP }) return false
        read()
        return true
    }

    /** Until the user goes on or says something else. false: that took too long, or it was the thirteenth time. */
    suspend fun rest(ms: Long): Boolean = withTimeoutOrNull(if (synchronized(this) { pauses } > 12) 0 else ms) {
        while (true) (synchronized(this@Later) { pause } ?: break).await()
        true
    } ?: false

    /** The answer to a card. If the user says something else instead, the plan behind the card is out of date and so is any yes to it. */
    suspend fun answer(ask: suspend () -> Boolean): Boolean = coroutineScope {
        val no = CompletableDeferred<Unit>()
        synchronized(this@Later) {
            goOn()
            card = no
        }
        fun gone() = synchronized(this@Later) { card = null }
        val reply = async { ask().also { gone() } }
        try {
            select<Boolean> {
                bell.onJoin { throw Heard() }
                no.onJoin { false }
                reply.onAwait { it }
            }
        } finally {
            gone()
            reply.cancel()
        }
    }

    /** true: that was all, and nothing is taken from now on. */
    @Synchronized fun close(): Boolean {
        if (!fresh) over = true
        return over
    }

    /** The untranslated note for words that were taken but came to nothing, or null. */
    @Volatile var leftover: Line? = null
        private set

    /** Words that were taken but came to nothing are told, not lost in silence. */
    @Synchronized fun end(outcome: Outcome, says: (Line) -> String = Line::toString): Outcome {
        over = true
        val left = words.drop(known)
        if (left.isEmpty() || outcome.status == Status.STOPPED) {
            leftover = null
            return outcome
        }
        val items = left.map { Line(Line.Key.QUOTED, it.cut(80)) }.reduce { a, b -> Line(Line.Key.AND_PAIR, a, b) }
        val line = Line(Line.Key.DID_NOT_GET_TO, items)
        leftover = line
        val more = " " + says(line)
        val say = (outcome.say + more).trim()
        return outcome.copy(say = say, words = say, aloud = if (outcome.aloud.isBlank()) "" else outcome.aloud + more)
    }

    /** Everything asked for, for what the user ruled out. "No send it to Tom" rules nothing out. */
    val request: String get() = (listOf(goal) + all.drop(1).map { contrast.replace(it, "") }).joinToString(" . ")

    /** What the user added in words of their own. */
    val added: List<String> get() = all.drop(1).filterNot(::urges)

    /** The user's own words for the gate, the request itself last. */
    fun spoken(earlier: List<String>, step: Step): String {
        val label = step.string("for").orEmpty()
        // The gate looks for a label in the last line. It may be named in what was added.
        val named = added.firstOrNull { label.isNotBlank() && it.contains(label, true) }?.takeUnless { goal.contains(label, true) }
        return (earlier + added + goal + listOfNotNull(named)).joinToString("\n")
    }

    internal enum class Kind { STOP, WAIT, GO_ON, SKIP, NOD, MORE }

    internal companion object {
        private val marks = Regex("""[\s\p{Z}.,;:!?¡¿…。、，！？؟،।"“”„«»]+""")
        private val twice = Regex("""^(.+?)(?: \1)+$""")

        private fun plain(said: String) = marks.replace(Normalizer.normalize(said.lowercase(), Normalizer.Form.NFC)
            .replace('’', '\'').replace("i\u0307", "i"), " ").trim()

        private const val BEFORE = "(?:(?:no|ok|okay|yes|yeah|hey|terp|please|and|but|so|well|now|oh|just|um|uh|wait|" +
            "sí|si|oui|ja|sim|sì|nein|non|não|pero|mais|mas|ma|aber|bitte|por favor|per favore) )*"
        private const val AFTER = "(?: (?:please|now|then|terp|thanks|thank you|bitte|por favor|s'il te plaît|s'il vous plaît|per favore|" +
            "alsjeblieft|proszę|tack|tak|takk|lütfen|пожалуйста|будь ласка))*"
        private const val MOMENT = "(?: (?:for )?(?:a|one|just a|half a) (?:second|sec|moment|minute|bit))?"

        private const val FORGET = "(?:(?:actually|no|oh|ah|nah|just|never ?mind|you can|let's) )*forget (?:it|about it|the whole thing)(?: (?:stop|never ?mind|i'll do it myself))?"

        private val lead = Regex("^$BEFORE")
        private fun rule(vararg phrases: String) =
            Regex(Normalizer.normalize(BEFORE + "(?:" + phrases.joinToString("|") + ")" + AFTER, Normalizer.Form.NFC))

        // In the languages in which Reflexes knows a stop. Most phrases are from src/languages.
        private val stop = rule("stop (?:it|this|that|all of (?:it|this)|everything|right (?:there|now)|doing (?:that|this))|stop|halt|abort|enough|leave it|quit it|" +
            "cancel(?: (?:it|that|this|everything|all of it))?|$FORGET")
        private val wait = rule(
            "wait(?: up)?$MOMENT|hold (?:on|it|up)$MOMENT|hang on$MOMENT|(?:one|just a|a) (?:second|sec|moment)|just a minute|" +
                "give me a (?:second|sec|moment|minute)|not yet|pause(?: there)?|let me think",
            "warte?(?: (?:mal|kurz|mal kurz|noch|bitte|einen moment|eine sekunde))?|(?:einen )?moment(?: (?:mal|noch))?|eine sekunde|noch nicht|lass mich (?:kurz )?(?:überlegen|nachdenken)",
            "(?:espera|espérate|espere)(?: un (?:momento|segundo|poco|poquito))?|(?:dame )?un (?:momento|segundo)|todavía no|déjame pensar|pausa",
            "attend(?:s|ez)(?: (?:un peu|une seconde|une minute|un moment|un instant))?|un (?:moment|instant)|une seconde|pas encore|laisse-moi réfléchir",
            "(?:espera|espere|peraí|calma|aguarda|aguarde)(?: (?:aí|um pouco|um momento|um segundo))?|um (?:momento|segundo)|ainda não|deixa eu pensar",
            "aspett[ai](?: (?:un attimo|un momento|un secondo|un po'))?|un (?:attimo|secondo)|non ancora|fammi pensare",
            "wacht(?: (?:even|eens|eventjes))?|even wachten|(?:een )?momentje|een seconde|nog niet|laat me (?:even )?nadenken",
            "(?:po|za)?czekaj(?: (?:chwilę|chwileczkę|moment))?|chwil(?:eczk)?ę|momencik|jeszcze nie|daj mi pomyśleć",
            "vänta(?: (?:lite|ett ögonblick))?|ett ögonblick|en sekund|inte än|låt mig tänka",
            "vent(?: (?:lidt|litt|et øjeblik|et øyeblikk))?|et (?:øjeblik|øyeblikk|sekund)|ikke (?:endnu|ennå)|lad mig tænke|la meg tenke",
            "(?:biraz )?bekle|bekleyin|bir (?:saniye|dakika)(?: bekle)?|henüz değil|bırak düşüneyim",
            "подожди(?:те)?(?: (?:минутку|секунду))?|погоди|минутку|секундочку|секунду|ещё нет|еще нет|дай подумать",
            "(?:за|по)чекай(?:те)?(?: (?:хвилинку|секунду))?|хвилинку|секундочку|ще ні|дай подумати",
            "(?:ちょっと|少し)?待って(?:ください|下さい)?|まだ|考えさせて",
            "잠깐(?:만)?(?: 기다려 ?줘?)?|잠시만|기다려(?: ?줘| ?주세요)?|아직|생각 좀 할게",
            "等一下|等等|等一等|稍等|先等等|先等一下|让我想想|讓我想想",
            "انتظر(?:ي)?|لحظة(?: واحدة)?|ثانية واحدة|ليس بعد|دعني أفكر",
            "एक (?:मिनट|सेकंड)(?: रुको)?|(?:ज़रा|जरा|थोड़ा) रुको|ठहरो|अभी नहीं|मुझे सोचने दो",
            "tunggu(?: (?:sebentar|dulu))?|sebentar|nanti dulu|biar saya pikir dulu",
            "(?:chờ|đợi)(?: (?:một chút|chút|đã|tôi một chút))|khoan(?: đã)?|để tôi nghĩ"
        )
        private val onward = rule(
            "go (?:on|ahead)(?: with it)?|carry on|continue|keep going|proceed|resume|move on|you (?:can|may) (?:go on|continue|carry on)|(?:i'm )?ready",
            "weiter|mach (?:ruhig )?weiter|weitermachen|(?:geht|geht's) weiter|weiter geht's|fahr fort|du kannst weitermachen",
            "sigue(?: adelante)?|contin[uú]a|continuar|seguir|adelante|prosigue|puedes (?:seguir|continuar)",
            "continue[rz]?|vas-y(?: continue)?|on continue|poursuis|reprends|tu peux continuer",
            "segue|siga|prossiga|vai em frente|pode (?:continuar|seguir)",
            "continuare|vai avanti|avanti|prosegui|procedi(?: pure)?|puoi continuare",
            "ga (?:maar )?(?:verder|door)|verder|doorgaan|je kunt verdergaan",
            "kontynuuj|dalej|rób dalej|możesz kontynuować",
            "fortsätt|du kan fortsätta|fortsæt|bliv ved|du kan fortsætte|fortsett|(?:gå )?videre|du kan fortsette",
            "devam(?: (?:et|edin|edebilirsin))?",
            "продолжай(?:те)?|дальше|можно продолжать|продовжуй(?:те)?|далі|можна продовжувати",
            "続けて(?:ください|下さい)?|続き|どうぞ続けて|再開して",
            "계속(?:해(?: ?줘| ?주세요)?)?",
            "继续(?:吧)?|繼續(?:吧)?|接着做|接著做",
            "(?:تابع|أكمل|كمل|استمر|واصل)(?:ي)?",
            "जारी (?:रखो|रखें|रखिए)|आगे (?:बढ़ो|बढ़िए)|चालू रखो|करते रहो",
            "lanjut(?:kan|in)?(?: (?:ya|saja))?|terus(?:kan|in)?(?: ya)?",
            "tiếp tục(?: đi)?|(?:làm )?tiếp đi|làm tiếp"
        )
        private val skip = rule(
            "skip(?: (?:it|that|this|them))?(?: (?:one|step|part|bit))?|leave (?:it|that|this)(?: (?:one|step|part))? out",
            "überspring(?:e|en)?(?: (?:das|es|den schritt|diesen schritt))?|das überspringen|lass (?:das|es) (?:weg|aus)|das weglassen",
            "(?:sálta(?:te)?lo|omítelo|sáltate (?:eso|esto|ese|este|este paso)|salta (?:eso|esto|ese|este|este paso)|omite (?:eso|esto))",
            "(?:saute|passe|ignore) (?:ça|celui-ci|celui-là|cette étape)|saute-l[ea]",
            "(?:pula|pule|salta|salte|ignora) (?:isso|isto|esse|essa|este passo)|pula",
            "salta(?:l[oa])?|salta (?:questo|quello|questa|quella|questo passo)",
            "sla (?:(?:dat|dit|het|die|deze) )?over|overslaan",
            "pomiń(?: (?:to|ten|ten krok))?",
            "hoppa över(?: (?:det|den|det där))?|spring (?:(?:det|den) )?over|hopp over(?: (?:det|den))?",
            "(?:bunu |onu |bu adımı )?atla|bunu geç",
            "пропусти(?:те)?(?: (?:это|этот шаг|це|цей крок))?",
            "(?:それは?|これは?)?(?:スキップ(?:して)?|飛ばして|とばして)",
            "(?:그건 |이건 )?(?:건너뛰어|스킵해)(?: ?줘| ?주세요)?",
            "(?:跳过|跳過)(?:这个|這個|那个|那個|它|这一步|這一步)?",
            "(?:تخط|تخطى|تجاوز)(?: (?:هذا|ذلك|هذه الخطوة))?",
            "(?:इसे|उसे|यह|वह) (?:छोड़ दो|स्किप करो)|स्किप करो",
            "lewati(?: (?:itu|ini|langkah ini|saja))?",
            "bỏ qua(?: (?:cái đó|cái này|bước này|nó))?"
        )
        // "No good" is no nod.
        private val nod = Regex("(?:(?:oh|ok|okay|yes|yeah|ja|sí|oui|sim|sì) )*(?:" +
            "ok|okay|yes|alright|all right|right|good|great|fine|perfect|nice|cool|thanks|thank you|mhm|uh huh|got it|i see|um|uh|hmm?|oh|well|" +
            "ja|gut|genau|passt|super|danke|sí|vale|bueno|gracias|oui|bien|d'accord|merci|sim|tá bom|obrigad[oa]|sì|bene|va bene|certo|grazie)" + AFTER)

        private val dropped = rule(FORGET)
        /** "Forget it", "actually, forget it". With nothing running it is no request either. */
        internal fun forgets(said: String) = said.length <= 80 && dropped.matches(plain(said))

        internal fun kind(said: String): Kind {
            val s = plain(said).let { if (it.length > 80) it else twice.replace(it, "$1") }
            return when {
                s.length > 80 -> Kind.MORE
                stop.matches(s) || Reflexes.read(lead.replace(s, ""), null, emptyList()) == Move.Stop -> Kind.STOP
                wait.matches(s) -> Kind.WAIT
                onward.matches(s) -> Kind.GO_ON
                skip.matches(s) -> Kind.SKIP
                Trust.answer(s) == true || nod.matches(s) -> Kind.NOD
                else -> Kind.MORE
            }
        }

        private val noes = setOf("no", "nein", "non", "não", "nao")
        private val polite = Regex("(?:thanks|thank you|please|terp|danke|bitte|gracias|por favor|merci|obrigad[oa]|grazie| )+")

        /** Only a no to the card. "No, the other one" is a change. */
        private fun refuses(s: String): Boolean {
            if (Trust.answer(s) != false) return false
            if (s.substringBefore(' ') !in noes) return s.count { it == ' ' } < 4
            val rest = s.substringAfter(' ', "")
            return rest.isEmpty() || polite.matches(rest) || refuses(rest)
        }

        /** One lone word beside an open card can be anything that was heard. These scripts write no spaces. */
        private fun unclear(s: String) = ' ' !in s && (s.length < 3 || s.none {
            Character.UnicodeScript.of(it.code) in setOf(Character.UnicodeScript.HAN, Character.UnicodeScript.HIRAGANA, Character.UnicodeScript.KATAKANA)
        })

        // Speech often has no comma. "No send it" alone stays a refusal, "no send it to Tom" is a correction.
        private val contrast = Regex(
            """^\W*(?:no|nope|nah)\s+(?=(?:the|that|this|these|those|my|his|her|their|i|it|its|on|in|at|with|for)\b|""" +
                """(?!\w+(?:ing|s)\b)\w+ (?:it|them|him|her)(?: \w+){0,2}? (?:to|instead)\b|send to \w+ instead\b|""" +
                """(?:send|use|open|take|make|pick|choose|put|write|delete|buy|add) (?:the|that|this|these|those)(?: \w+){0,2}? (?:to|ones?|instead)\b)""",
            RegexOption.IGNORE_CASE
        )

        // "Send it" and "do that one now" name nothing. Counted as the user's words they could only take a question away.
        private val empty = (
            "yes yeah yep ok okay sure please now just then so and but no not don't do did it its that this these those them they one ones other another same the a an " +
                "him her me my you go going on ahead again back all send sent post submit share publish call dial ring buy order pay confirm approve allow accept agree " +
                "delete remove press tap click hit open close save keep remember note take make let next " +
                "ja jetzt bitte schick schicke sende senden es das den die ab los mach mache kauf kaufe bestell speicher speichere ruf an merk dir " +
                "si ahora ya envia envialo enviala manda mandalo hazlo compralo guardalo borralo llama eso lo la " +
                "oui maintenant envoie envoyer le les fais achete garde appelle ca sim agora envie isso faz compra guarda liga " +
                "ora adesso invia invialo inviala mandala fallo salvalo chiama questo quello lo"
            ).split(" ").toSet()

        private fun urges(said: String) = Trust.answer(said) == true || Words.clean(said).all { it in empty }
    }
}

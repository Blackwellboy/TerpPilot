package terp.core

import java.util.concurrent.atomic.AtomicInteger
import kotlin.concurrent.thread
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

class LaterTest {
    private fun check(kind: Later.Kind, phrases: String) {
        for (phrase in phrases.split('|')) assertEquals(phrase, kind, Later.kind(phrase))
    }

    private val waits = "Wait!|wait...|No, wait.|okay wait a second|Hold on a minute|hang on|one moment please|not yet|Pause|wait wait wait|Give me a second|" +
        "Warte mal|warte kurz|Moment|noch nicht|Espera un momento|un momento|todavía no|Attends|attendez une seconde|un instant|" +
        "Espera aí|calma|ainda não|Aspetta un attimo|un attimo|non ancora|Wacht even|momentje|Poczekaj|chwileczkę|Vänta lite|ett ögonblick|" +
        "Vent litt|et øjeblik|Bekle|bir saniye|Подожди|секундочку|Зачекай|хвилинку|ちょっと待って|待ってください。|잠깐만|기다려 줘|等一下|稍等|" +
        "انتظر|لحظة واحدة|एक मिनट|ज़रा रुको|Tunggu sebentar|sebentar|đợi đã|chờ một chút"
    private val onward = "Go on.|Okay, go on|go ahead|Continue please|carry on|keep going|I'm ready|wait, go on|" +
        "Weiter|mach weiter|weitermachen|Sigue|continúa|adelante|vas-y|continuez|tu peux continuer|Pode continuar|continua|vai avanti|avanti|" +
        "Ga verder|ga maar door|Kontynuuj|dalej|Fortsätt|fortsæt|bliv ved|fortsett|gå videre|Devam et|Продолжай|дальше|Продовжуй|далі|" +
        "続けて|続けてください|계속해 줘|계속|继续|繼續|تابع|أكمل|जारी रखो|आगे बढ़ो|Lanjutkan|terus|Tiếp tục|làm tiếp đi"
    private val skips = "Skip that|skip this one please|no, skip it|leave that out|Überspring das|lass das weg|Sáltalo|sáltate eso|Saute ça|passe cette étape|" +
        "Pula isso|salta questo|saltalo|Sla dat over|pomiń to|Hoppa över det|spring det over|hopp over|bunu atla|Пропусти это|пропусти це|" +
        "スキップして|それは飛ばして|건너뛰어 줘|跳过这个|跳過|تخطى هذا|इसे छोड़ दो|lewati itu|bỏ qua cái này"
    private val stops = "Stop!|no stop|stop it|wait, stop|stop stop|please cancel that|never mind|forget it|Stopp|nein, hör auf|para|basta|arrête|pare|fermati|" +
        "hou op|przestań|avbryt|dur|стоп|зупинись|やめて|멈춰|停一下|توقف|रुको|berhenti|dừng lại"

    @Test fun `waiting going on and skipping are read in the languages that know a stop`() {
        check(Later.Kind.WAIT, waits)
        check(Later.Kind.GO_ON, onward)
        check(Later.Kind.SKIP, skips)
        check(Later.Kind.STOP, stops)
    }

    @Test fun `none of these words is a stop and no stop is one of these words`() {
        for (phrase in (waits + "|" + onward + "|" + skips).split('|'))
            assertNotEquals(phrase, Move.Stop, Reflexes.read(phrase, null, emptyList()))
        val known = phoneWords.flatMap { it.fixed.filterValues { move -> move == Move.Stop }.keys }
            .filter { Reflexes.read(it, null, emptyList()) == Move.Stop }
        assertTrue(known.size > 60)
        for (phrase in known) assertEquals(phrase, Later.Kind.STOP, Later.kind(phrase))
    }

    @Test fun `anything that says more goes to the planner as it was said`() {
        check(Later.Kind.MORE, "No, the other one|make that seven|also add milk|wait for the page to load|wait, the blue one|don't send it|but don't send it|" +
            "skip the second paragraph|go on to the next page|stop adding milk|continue with Tom|one minute|no|not good|not that one|" +
            "nein, das andere|warte auf die Seite|sigue a Mia|espera a que cargue|passe à la page deux|non, l'altro|" +
            "salta al capitolo due|дальше по списку|继续往下滑|tiếp tục với Mia|そっちじゃなくて青いの|आगे वाला बटन")
        check(Later.Kind.NOD, "yes|Ok|okay thanks|great|do it|Sí|ja, danke|oui|sì|はい|good")
    }

    @Test fun `a card takes a no and a change but never a yes`() = runBlocking {
        suspend fun card(said: String, taken: Boolean, ends: Boolean = false): String = coroutineScope {
            val later = Later("Send Mia a greeting")
            val open = CompletableDeferred<Unit>()
            val result = async {
                try { later.answer { open.complete(Unit); awaitCancellation() }.toString() } catch (_: Later.Heard) { "heard" }
            }
            open.await()
            assertEquals(said, taken, later.add(said))
            // What has to end gets the time that a busy computer needs. What has to stay open is watched for a moment.
            withTimeoutOrNull(if (ends) 10_000L else 30L) { result.join() }
            if (!result.isCompleted) { result.cancel(); "open" } else result.await()
        }
        for (words in listOf("yes", "Ok", "go on", "Go ahead.", "do it", "weiter", "sí", "Oui.", "Da.", "Fallo.", "Ya!", "Tom", "嗯", "🙂", ""))
            assertEquals(words, "open", card(words, taken = false))
        for (words in listOf("wait", "yes but wait", "Sí, pero espera", "hold on")) assertEquals(words, "open", card(words, taken = true))
        for (words in listOf("no", "No thanks", "nein", "no no", "don't send it", "not now", "no don't", "não")) assertEquals(words, "false", card(words, taken = true, ends = true))
        for (words in listOf("No, the other one", "make that seven", "skip that", "yes, but make it seven", "nein, das andere", "don't send it, save it as a draft", "换成七个"))
            assertEquals(words, "heard", card(words, taken = true, ends = true))
    }

    @Test fun `what is taken from many threads is all there and nothing is taken after the end`() {
        val later = Later("Write a list")
        val taken = AtomicInteger()
        List(8) { n -> thread { repeat(5) { if (later.add("also add item $n$it")) taken.incrementAndGet() } } }.forEach { it.join() }
        assertEquals(12, taken.get())
        assertEquals(12, later.all.drop(1).toSet().size)
        assertFalse(later.close())
        assertTrue(later.bell.isCompleted)
        later.read()
        assertFalse(later.bell.isCompleted)
        assertTrue(later.close())
        assertFalse(later.add("wait"))
        assertFalse(later.add("also add milk"))
        assertFalse(later.paused)
    }

    @Test fun `closing and adding at the same moment never lose a word`() {
        repeat(2000) {
            val later = Later("Write a list")
            var taken = false
            val other = thread { taken = later.add("also add milk") }
            val closed = later.close()
            other.join()
            assertEquals(!closed, taken && later.fresh)
            if (!closed) assertTrue(later.end(Outcome(Status.FAIL, "No.")).say.contains("also add milk"))
        }
    }

    @Test fun `a secret is not taken even in two halves`() {
        val later = Later("Fill in the form")
        for (words in listOf("my password is private", "use sk-abcdefghijklmnopqrst", "contraseña private")) assertFalse(words, later.add(words))
        assertTrue(later.add("the verification"))
        assertFalse(later.add("code is private"))
        assertFalse("private" in later.all.toString() + later.request + later.end(Outcome(Status.FAIL, "No.")).say)
    }

    @Test fun `a correction that starts with no does not rule out what it asks for`() {
        fun out(words: String): String? {
            val later = Later("Text Priya hello")
            assertTrue(later.add(words))
            return Gate.ruledOut(Step("do" to "click", "id" to 1), FakePhone(listOf(Row(1, Kind.BUTTON, "Send"))), later.request)
        }
        for (words in listOf("no send it to Tom", "no the message for Tom", "No, send that one", "no send that one", "No, send it", "no send to Tom instead", "seven")) assertNull(words, out(words))
        for (words in listOf("but don't send it", "no don't send it", "no sending please", "never send this", "no messages", "No, no messages",
            "no send it", "no send please", "no to sending that", "no message this time", "no messages that cost money")) assertNotNull(words, out(words))
    }

    @Test fun `a refusal of one thing does not reach into the next words`() {
        val later = Later("Text Priya hello without a picture")
        assertTrue(later.add("send it to Tom"))
        assertNull(Gate.ruledOut(Step("do" to "click", "id" to 1), FakePhone(listOf(Row(1, Kind.BUTTON, "Send"))), later.request))
    }

    private fun questions(goal: String, vararg more: String): List<String?> {
        val later = Later(goal).apply { for (words in more) assertTrue(words, add(words)) }
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Search"), Row(2, Kind.TEXT, "send it to yes ok go on seven milk Tom"), Row(3, Kind.ROW, "Do Martin")),
            pack = "com.google.android.contacts")
        return listOf(
            Step("do" to "set", "id" to 1, "value" to "send it"), Step("do" to "set", "id" to 1, "value" to "yes ok"),
            Step("do" to "set", "id" to 1, "value" to "milk"), Step("do" to "click", "id" to 3),
            Step("do" to "go", "url" to "https://example.org/it"), Step("do" to "go", "url" to "https://example.org/watch?q=go+on"),
            Step("do" to "navigate", "to" to "Go On"), Step("do" to "event", "title" to "Send it", "start" to ""),
            Step("do" to "remember", "note" to "forecast"), Step("do" to "remember", "note" to "yes"),
            Step("do" to "timer", "minutes" to 7, "for" to "go on"), Step("do" to "timer", "minutes" to 7, "for" to "pasta"),
            Step("do" to "phone", "act" to "screenshot"), Step("do" to "message", "to" to "Tom", "text" to "milk")
        ).map { Gate.risk(it, phone, null, later.spoken(emptyList(), it), "") }
    }

    @Test fun `urging it on never takes a question of the gate away`() {
        val before = questions("What is the forecast")
        assertEquals(before.toString(), 14, before.count { it != null })
        for (words in listOf("yes", "ok", "go on", "send it", "yes send it now", "do that", "save it", "remember this", "and send that one", "schick es ab", "envíalo", "envoie-le", "invialo", "okay go ahead"))
            assertEquals(words, before, questions("What is the forecast", words))
        assertEquals(before, questions("What is the forecast", "wait", "go on", "skip that", "yes", "send it"))
    }

    @Test fun `what the user adds counts as their own words and the request stays the request`() {
        assertNotNull(questions("What is the forecast")[2])
        assertNull(questions("What is the forecast", "also look for milk")[2])
        assertNotNull(questions("What is the forecast", "also look for milk")[13])
        // A label has to stand in one thing they said, the request itself or something later.
        assertNull(questions("Timer for pasta", "make that ten")[11])
        assertNull(questions("Set a timer", "call it pasta")[11])
        assertNotNull(questions("Set a timer", "call it dinner")[11])
        // A second sentence never makes one screenshot request out of two halves.
        assertNull(questions("take a screenshot")[12])
        assertNotNull(questions("take", "a screenshot")[12])
        assertNotNull(questions("What is the forecast", "take a screenshot")[12])
        // No label is found across the end of one sentence and the start of the next.
        assertNotNull(Gate.risk(Step("do" to "timer", "for" to "pasta make"), FakePhone(), null,
            Later("Timer for pasta").apply { add("make that ten") }.spoken(emptyList(), Step("do" to "timer", "for" to "pasta make")), ""))
    }
}

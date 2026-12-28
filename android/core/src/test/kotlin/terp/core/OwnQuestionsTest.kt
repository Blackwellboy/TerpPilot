package terp.core

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

/** What a question of our own offers has to be understood in the language in which it offers it. */
class OwnQuestionsTest {
    private class Prepared(val reply: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String { onText(reply); return reply }
        override fun fresh() {}
    }

    private val boxes = listOf(Row(1, Kind.FIELD, "Music volume", "7"), Row(2, Kind.FIELD, "Voice volume", "8"))
    private val which = listOf(Row(1, Kind.BUTTON, "Save"), Row(2, Kind.BUTTON, "Delete"), Row(3, Kind.BUTTON, "Back"))
    private val to40 = """{"do":"phone","act":"volume","to":40}{"do":"done"}"""

    private inner class Talk(rows: List<Row> = boxes, reply: String? = null) {
        val phone = FakePhone(rows).apply { onServe = { "Done." } }
        val asked = mutableListOf<String>()
        var now = 1000L
        private val recent = mutableListOf<String>()
        val pilot = Pilot(phone, phone, { reply?.let(::Prepared) }, { null }, { asked += it.toString(); false }, now = { now })
        suspend fun say(goal: String): Outcome = pilot.run(goal, recent.toList()).also {
            recent += "user: $goal"
            recent += "assistant: ${it.english}"
        }
        fun level() = phone.served.singleOrNull()?.takeIf { it.string("act") == "volume" }?.int("to")
    }

    /** As core_clarify_volume quotes it. */
    private val names = mapOf(
        "en" to "phone volume", "ar" to "مستوى صوت الهاتف", "da" to "telefonens lydstyrke", "de" to "Handylautstärke", "es" to "volumen del teléfono",
        "fr" to "volume du téléphone", "hi" to "फ़ोन का वॉल्यूम", "in" to "volume ponsel", "it" to "volume del telefono", "ja" to "スマートフォンの音量",
        "ko" to "휴대전화 볼륨", "nb" to "telefonvolum", "nl" to "telefoonvolume", "pl" to "głośność telefonu", "pt" to "volume do celular",
        "ru" to "громкость телефона", "sv" to "mobilens volym", "tr" to "telefon sesi", "uk" to "гучність телефона", "vi" to "âm lượng điện thoại", "zh" to "手机音量",
    )

    @Test fun phoneVolumeIsAnAnswerInEveryLanguage() = runBlocking {
        for ((language, name) in names) for (brain in listOf(null, to40)) for (answer in listOf(name, "$name.", "$name 40")) {
            val talk = Talk(reply = brain)
            val question = talk.say("Set volume to 40")
            assertEquals(language, Status.ASK, question.status)
            assertEquals(Line.Key.CLARIFY_VOLUME.english, question.english)
            assertEquals("$language $answer", Status.DONE, talk.say(answer).status)
            assertEquals("$language $answer", 40, talk.level())
        }
    }

    @Test fun aQuestionOfTheBrainIsAnsweredToo() {
        val step = Step("do" to "phone", "act" to "volume", "to" to 40)
        val screen = FakePhone(boxes)
        for ((language, name) in names) for (mark in listOf("Which volume?", "哪个音量？", "أي مستوى صوت؟")) {
            fun asks(goal: String, amount: Int = 40, stopped: Boolean = false) =
                Gate.needsField(step, screen, goal, listOf("user: Set volume to $amount", "assistant: $mark"), stopped)
            assertFalse("$language $mark", asks(name))
            assertTrue("$language another amount", asks(name, 30))
            assertTrue("$language after a stop", asks(name, stopped = true))
            assertTrue("$language with more words", asks("$name maybe"))
        }
    }

    @Test fun theAnswerIsOnlyForThatQuestion() = runBlocking {
        for (brain in listOf(null, to40)) {
            for (answer in listOf("volume", "Voice volume", "Lautstärke")) Talk(reply = brain).let {
                it.say("Set volume to 40"); it.say(answer)
                assertEquals(answer, emptyList<Step>(), it.phone.served)
            }
        }
        Talk().let { it.say("Set volume to 40"); it.now += 180_001; it.say("Handylautstärke"); assertNull(it.level()) }
        Talk().let { it.say("Set volume to 40"); it.pilot.halt(); it.say("Handylautstärke"); assertNull(it.level()) }
        Talk().let { it.say("Set volume to 40"); it.say("what is on the screen"); it.say("Handylautstärke"); assertNull(it.level()) }
        Talk().let { it.say("Handylautstärke"); assertNull(it.level()) }
    }

    @Test fun theBareWordWithItsOwnPreposition() = runBlocking {
        for (goal in listOf("volume op 40", "volume à 40", "volume a 40", "volume al 40", "volume em 40", "volume para 40", "volume ke 40")) {
            Talk(which).let { assertEquals(goal, Status.DONE, it.say(goal).status); assertEquals(goal, 40, it.level()) }
            Talk().let {
                assertEquals(goal, Line.Key.CLARIFY_VOLUME.english, it.say(goal).english)
                assertEquals(goal, emptyList<Step>(), it.phone.served)
            }
        }
        for (goal in listOf("Handylautstärke auf 40", "stell die Handylautstärke auf 40", "volume du téléphone à 40", "volume ponsel ke 40", "手机音量调到40", "휴대전화 볼륨 40"))
            Talk().let { assertEquals(goal, Status.DONE, it.say(goal).status); assertEquals(goal, 40, it.level()) }
        for (goal in listOf("Handylautstärke 140", "schreib Handylautstärke 40", "Handylautstärke 40 und 50")) Talk().let { it.say(goal); assertNull(goal, it.level()) }
    }

    @Test fun numbersInEveryLanguage() = runBlocking {
        for (show in listOf("show numbers", "أظهر الأرقام", "vis numre", "zeig Nummern", "Nummern anzeigen", "muestra los números", "affiche les numéros", "नंबर दिखाओ",
            "tampilkan nomor", "mostra i numeri", "番号を表示して", "번호 표시해 줘", "vis nummer", "toon nummers", "wyświetl numery", "mostre os números", "покажи номера",
            "visa nummer", "numaraları göster", "покажи номери", "hiện các số", "显示编号")) {
            val talk = Talk(which)
            assertEquals(Line.Key.CLARIFY_WHICH_ONE.english, talk.say("press it").english)
            assertEquals(show, Line.Key.WHICH_NUMBER.english, talk.say(show).english)
        }
        for ((said, n) in mapOf("Nummer drei" to 3, "drei" to 3, "número dos" to 2, "三番" to 3, "第二" to 2, "numéro 3" to 3, "номер два" to 2, "삼 번" to 3, "tres" to 3, "zwölf" to null, "Nummer" to null))
            assertEquals(said, n, Reflexes.pick(said, 5))
        // Three in Spanish, sixty in Danish.
        assertNull(Reflexes.pick("tres", 70))
    }

    @Test fun aNameAfterWhichOneGoesThroughTheGate() = runBlocking {
        Talk(which).let { it.say("press it"); assertEquals(Status.DONE, it.say("Save").status); assertEquals(listOf("press Save"), it.phone.did.map { did -> did.take(10) }) }
        Talk(which).let {
            it.say("press it"); it.say("Delete")
            assertEquals(1, it.asked.size)
            assertEquals(emptyList<String>(), it.phone.did)
        }
        for (answer in listOf("no", "yes", "ja", "Nein")) Talk(which + Row(4, Kind.BUTTON, answer)).let { it.say("press it"); it.say(answer); assertEquals(answer, emptyList<String>(), it.phone.did) }
        Talk(which).let { it.say("show me it"); it.say("Save"); assertEquals(emptyList<String>(), it.phone.did) }
        // A page can call its buttons whatever it likes: "ok" and "none" name nothing, and "open Maps" is the app.
        for (answer in listOf("ok", "Okay.", "none", "nothing", "neither", "both")) Talk(which + Row(4, Kind.BUTTON, answer.trimEnd('.'))).let { it.say("press it"); it.say(answer); assertEquals(answer, emptyList<String>(), it.phone.did) }
        Talk(which + Row(4, Kind.BUTTON, "Open Maps")).let {
            it.phone.installed = listOf(AppInfo("Maps", "com.google.android.apps.maps"))
            it.say("press it"); it.say("open Maps")
            assertEquals(listOf("open Maps"), it.phone.did)
        }
        // Its name alone is still the button.
        Talk(which + Row(4, Kind.BUTTON, "Maps")).let {
            it.phone.installed = listOf(AppInfo("Maps", "com.google.android.apps.maps"))
            it.say("press it"); it.say("Maps")
            assertEquals(listOf("press Maps"), it.phone.did)
        }
    }

    @Test fun theTorchOnOrOff() = runBlocking {
        val on = listOf("on", "تشغيل", "tændt", "an", "encendida", "allumée", "चालू", "dinyalakan", "accesa", "オン", "켜 줘", "på", "aan", "włączona", "ligada", "включить", "açık", "увімкнути", "bật", "打开")
        val off = listOf("off", "إطفاء", "slukket", "aus", "apagada", "éteinte", "बंद", "dimatikan", "spenta", "オフ", "꺼 줘", "av", "uit", "wyłączona", "desligada", "выключить", "kapalı", "вимкнути", "tắt", "关闭")
        for ((words, act) in listOf(on to "flashlight on", off to "flashlight off")) for (word in words) {
            val talk = Talk(which)
            assertEquals(Status.ASK, talk.say("torch").status)
            assertEquals(word, Status.DONE, talk.say(word).status)
            assertEquals(word, listOf(act), talk.phone.served.map { it.string("act") })
        }
        Talk(which).let { it.say("on"); assertEquals(emptyList<Step>(), it.phone.served) }
    }

    @Test fun goOnAsItIsQuoted() {
        for (said in listOf("go on", "تابع", "fortsæt", "weiter", "sigue", "continuez", "जारी रखें", "lanjutkan", "vai avanti", "続けて", "계속해 주세요", "fortsett",
            "ga verder", "kontynuuj", "pode continuar", "продолжайте", "fortsätt", "devam edin", "продовжуйте", "tiếp tục", "继续")) assertEquals(said, Later.Kind.GO_ON, Later.kind(said))
    }
}

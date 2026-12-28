package terp.core

import java.text.Normalizer

/** Short answers to questions of our own, in every language in which they are asked. Each list begins with the words that the question itself uses. */
internal object Answers {
    private fun plain(said: String) = Normalizer.normalize(said.flat.lowercase().replace('’', '\'').replace("i\u0307", "i"), Normalizer.Form.NFC)
    private fun list(words: String) = words.split('|').map(::plain)

    /** The volume of the whole phone. The first word is the bare one that the short commands of that language know. */
    private val volumes = listOf(
        "volume" to "phone volume|system volume|media volume|device volume",
        "lautstärke" to "handylautstärke|handy-lautstärke|handy lautstärke|lautstärke des handys|lautstärke vom handy|telefonlautstärke|" +
            "lautstärke des telefons|medienlautstärke|systemlautstärke|gerätelautstärke",
        "volumen" to "volumen del teléfono|volumen del móvil|volumen del celular|volumen multimedia|volumen del sistema|volumen del dispositivo",
        "volume" to "volume du téléphone|son du téléphone|volume multimédia|volume du système|volume de l'appareil",
        "volume" to "volume do celular|volume do telefone|volume do telemóvel|volume de mídia|volume da mídia|volume do sistema|volume do aparelho",
        "volume" to "volume del telefono|volume del cellulare|volume multimediale|volume di sistema|volume del dispositivo",
        "volume" to "telefoonvolume|volume van de telefoon|volume van mijn telefoon|mediavolume|systeemvolume",
        "głośność" to "głośność telefonu|głośność multimediów|głośność systemu|głośność urządzenia",
        "volymen" to "mobilens volym|telefonens volym|volymen på mobilen|volymen på telefonen|mobilvolymen|telefonvolymen|medievolymen|medievolym|systemvolymen",
        "lydstyrken" to "telefonens lydstyrke|mobilens lydstyrke|lydstyrken på telefonen|telefonlydstyrken|medielydstyrken|medielydstyrke|systemlydstyrken",
        "volumet" to "telefonvolum|telefonvolumet|telefonens volum|volumet på telefonen|mobilvolumet|medievolumet|medievolum|systemvolumet",
        "sesi" to "telefon sesi|telefon sesini|telefonun sesini|telefonun sesi|medya sesini|medya sesi|sistem sesini|sistem sesi",
        "громкость" to "громкость телефона|громкость на телефоне|громкость мультимедиа|громкость системы|громкость устройства",
        "гучність" to "гучність телефона|гучність телефону|гучність на телефоні|гучність мультимедіа|гучність системи|гучність пристрою",
        "音量" to "スマートフォンの音量|スマホの音量|携帯の音量|端末の音量|本体の音量|メディアの音量|メディア音量",
        "볼륨" to "휴대전화 볼륨|휴대전화의 볼륨|휴대폰 볼륨|핸드폰 볼륨|미디어 볼륨|시스템 볼륨|기기 볼륨",
        "音量" to "手机音量|手机的音量|手機音量|手機的音量|媒体音量|媒體音量|系统音量|系統音量|设备音量",
        "الصوت" to "مستوى صوت الهاتف|صوت الهاتف|مستوى صوت الجوال|صوت الجوال|مستوى صوت الوسائط|صوت الوسائط|مستوى صوت الجهاز|صوت النظام",
        "वॉल्यूम" to "फ़ोन का वॉल्यूम|फोन का वॉल्यूम|फ़ोन की आवाज़|फोन की आवाज|मोबाइल का वॉल्यूम|मीडिया वॉल्यूम|सिस्टम वॉल्यूम",
        "volume" to "volume ponsel|volume hp|volume media|volume sistem|volume perangkat",
        "âm lượng" to "âm lượng điện thoại|âm lượng của điện thoại|âm lượng phương tiện|âm lượng media|âm lượng hệ thống|âm lượng thiết bị",
    ).map { (bare, names) -> plain(bare) to list(names) }

    val phoneVolume = volumes.flatMap { it.second }.toSet()

    /** What stands between a volume and its number: "op 40", "à 40", "на 40". */
    const val TO = "auf|al|a|en|à|sur|em|no|para|pra|op|naar|na|do|på|till|til|на|до|على|إلى|को|ke|jadi|di|menjadi|ở mức|ở|về|mức|thành|là"
    private const val ARTICLE = "(?:(?:the|my|die|el|le|il|o|de|het) )?"

    private val named = volumes.flatMap { (bare, names) -> names.map { it to bare } }.sortedByDescending { it.first.length }
    // Chinese, Japanese and Korean go on without a space.
    private fun joined(name: String) = name.any { Character.UnicodeScript.of(it.code) in setOf(Character.UnicodeScript.HAN, Character.UnicodeScript.HANGUL) }
    private val name = Regex(named.map { it.first }.partition(::joined).let { (joined, spaced) ->
        joined.joinToString("|", transform = Regex::escape) +
            """|(?<![\p{L}\p{M}\p{N}])(?:""" + spaced.joinToString("|", transform = Regex::escape) + """)(?![\p{L}\p{M}\p{N}])"""
    })
    private val level = Regex("$ARTICLE(?:${name.pattern})(?:[ :：をは]*)(?:(?:$TO) )?(\\p{Nd}{1,3}) ?[%٪％]?")
    private val bareName = Regex("$ARTICLE(?:${name.pattern})[.!。！।]*")

    /** Only the name of the phone's volume, as an answer to "Which volume do you mean?" */
    fun phoneVolume(said: String) = bareName.matches(plain(said))

    /** "Handylautstärke 40". [read] knows the short commands of all languages, but only with the bare word. */
    fun volume(said: String, read: (String) -> Move?): Move? {
        val s = plain(said)
        val found = name.find(s) ?: return null
        level.matchEntire(s)?.let {
            val n = it.groupValues[1].fold(0) { sum, c -> sum * 10 + c.digitToInt() }
            return if (n in 0..100) Move.Do(listOf(Step("do" to "phone", "act" to "volume", "to" to n))) else null
        }
        val move = read(s.replaceRange(found.range, named.first { it.first == found.value }.second))
        return move?.takeIf { it is Move.Do && it.steps.all { step -> step.act == "phone" && step.string("act") in sounds } }
    }
    /** The amount, if that is a whole request for the volume of the phone by its full name. */
    fun phoneLevel(said: String) = ((volume(said) { Reflexes.read(it, null, emptyList()) } as? Move.Do)?.steps?.singleOrNull())?.int("to")
    private val sounds = setOf("volume", "louder", "quieter", "mute", "unmute")

    private val on = list("on|turn it on|switch it on|an|einschalten|anmachen|mach sie an|encendida|encender|enciéndela|allumée|allumer|allume-la|" +
        "ligada|ligar|liga|ligue|accesa|accendi|accendila|accendere|aan|zet hem aan|włączona|włącz|włącz ją|włączyć|på|tændt|tænd|slå til|slå på|sätt på|skru på|" +
        "açık|aç|включить|включи|включите|увімкнути|увімкни|увімкніть|オン|オンにして|つけて|켜|켜줘|켜 줘|켜 주세요|打开|打開|开|開|تشغيل|تشغيله|شغله|شغّله|" +
        "चालू|चालू करो|चालू करें|चालू करनी है|dinyalakan|nyalakan|hidupkan|bật|bật lên").toSet()
    private val off = list("off|turn it off|switch it off|aus|ausschalten|ausmachen|mach sie aus|apagada|apagar|apágala|éteinte|éteindre|éteins-la|" +
        "desligada|desligar|desliga|desligue|spenta|spegni|spegnila|spegnere|uit|zet hem uit|wyłączona|wyłącz|wyłącz ją|wyłączyć|av|slukket|sluk|slå fra|slå av|stäng av|skru av|" +
        "kapalı|kapat|выключить|выключи|выключите|вимкнути|вимкни|вимкніть|オフ|オフにして|消して|꺼|꺼줘|꺼 줘|꺼 주세요|关闭|關閉|关|關|إطفاء|إطفاءه|إطفاؤه|أطفئه|" +
        "बंद|बंद करो|बंद करें|बंद करनी है|dimatikan|matikan|tắt|tắt đi").toSet()
    private val courtesy = Regex("[ ,،、.!。！।]+$")

    /** "Do you want the torch on or off?" */
    fun switched(said: String): Boolean? = plain(said).replace(courtesy, "").let { if (it in on) true else if (it in off) false else null }

    private const val NUMBER = "nummer|número|numéro|numero|numer|номер|nomor|số|رقم|الرقم|नंबर|numara|번호|番号|编号|編號"
    private val around = Regex("^(?:$ARTICLE(?:$NUMBER) ?|第)|(?: ?(?:번|番|号|號|个|個)| (?:$NUMBER))$")
    private val counts = listOf(ReflexNumbers.german, ReflexNumbers.spanish, ReflexNumbers.french, ReflexNumbers.portuguese, ReflexNumbers.italian)

    /** "Nummer drei", from 1 to [of]. Nothing if two of them fit: "tres" is 3 in Spanish and 60 in Danish. */
    fun number(said: String, of: Int): Int? {
        val s = plain(said).replace(courtesy, "").replace(around, "")
        return (counts.mapNotNull { it[s] } + phoneWords.mapNotNull { it.number(s) }).filter { it in 1..of }.distinct().singleOrNull()
    }
}

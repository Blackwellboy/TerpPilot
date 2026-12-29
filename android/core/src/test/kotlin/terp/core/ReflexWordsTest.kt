package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.text.Normalizer

class ReflexWordsTest {
    private val apps = listOf("Maps", "Notes", "Notes").mapIndexed { i, name -> AppInfo(name, "example.app$i") }
    private fun step(act: String, vararg args: Pair<String, Any>) = Move.Do(listOf(Step("do" to act, *args)))
    private fun timer(seconds: Int) = step("timer", "seconds" to seconds, "for" to "")
    private val time = Move.Tell("clock")
    private val expected = listOf(
        time, Move.Stop, step("key", "keys" to "back"), step("key", "keys" to "home"),
        *listOf("down", "up", "left", "right", "top", "bottom").map { step("scroll", "way" to it) }.toTypedArray(),
        *listOf("louder", "quieter", "mute", "unmute").map { step("phone", "act" to it) }.toTypedArray(),
        step("phone", "act" to "volume", "to" to 35), timer(300), timer(30), timer(7200), timer(1800),
        step("alarm", "time" to "07:30", "for" to ""), step("open", "app" to "Maps"), Move.Tell("42")
    )

    @Test fun `the longest matching courtesy phrase belongs to the request`() {
        val back = step("key", "keys" to "back")
        for (s in listOf("Vær så snill og gå tilbake", "Vær så snill gå tilbake", "请你返回", "請你返回", "请返回")) {
            assertEquals(s, back, Reflexes.read(s, null, apps))
        }
        assertEquals(null, Reflexes.read("请你返回然后打开Maps", null, apps))
    }

    @Test fun `each sentence has one meaning across all the languages`() {
        assertEquals(phoneWords.map { it.language }.toSet(), commands.keys)
        val errors = mutableListOf<String>()
        for ((code, phrases) in commands) {
            assertEquals(code, expected.size, phrases.size)
            for ((phrase, want) in phrases.zip(expected)) {
                val text = Normalizer.normalize(phrase.lowercase().replace('’', '\''), Normalizer.Form.NFC)
                    .trimEnd('?', '؟', '？')
                val matches = phoneWords.mapNotNull { words ->
                    words.read(text, apps) { time }?.let { words.language to it }
                }.toMap()
                if (matches[code] != want || matches.values.any { it != want }) errors.add("$phrase -> $matches")
                val result = Reflexes.read(phrase, null, apps)
                if (want == time) {
                    if (result !is Move.Tell || !Regex("""(?:[01]\d|2[0-3]):[0-5]\d""").matches(result.words))
                        errors.add("$phrase -> $result")
                } else if (want != result) errors.add("$phrase -> $result")
            }
        }
        assertTrue(errors.joinToString("\n"), errors.isEmpty())
    }

    @Test fun `mentions refusals reminders and neighbouring languages cannot change the phone`() {
        val errors = mutableListOf<String>()
        for ((code, examples) in rejected) {
            assertTrue(code, examples.distinct().size >= 12)
            for (phrase in examples) {
                val move = Reflexes.read(phrase, null, apps)
                if (move != null) errors.add("$phrase -> $move")
            }
        }
        assertTrue(errors.joinToString("\n"), errors.isEmpty())
    }

    @Test fun `the app name can be in a different part of the sentence`() {
        val open = step("open", "app" to "Maps")
        for (phrase in listOf("Starta Maps", "Doe Maps open", "Khởi động ứng dụng Maps")) {
            assertEquals(phrase, open, Reflexes.read(phrase, null, apps))
            assertEquals(phrase, null, Reflexes.read(phrase, null, emptyList()))
        }
    }

    @Test fun `all fixed commands agree with the complete reader`() {
        val meanings = mutableMapOf<String, Move>()
        for (words in phoneWords) {
            for ((phrase, want) in words.fixed) {
                assertEquals(phrase, want, meanings.getOrPut(phrase) { want })
                assertEquals(phrase, want, Reflexes.read(phrase, null, apps))
            }
        }
        println("${meanings.size} distinct fixed commands")
    }


    @Test fun `Dutch hour word before a time of day`() {
        fun alarm(time: String) = step("alarm", "time" to time, "for" to "")
        for (s in listOf("Zet de wekker om zeven uur ’s ochtends", "Zet de wekker om zeven 's ochtends",
                "Zet de wekker om zeven uur in de ochtend")) {
            assertEquals(s, alarm("07:00"), Reflexes.read(s, null, apps))
        }
        assertEquals(alarm("15:00"), Reflexes.read("Zet de wekker op drie uur 's middags", null, apps))
        assertEquals(null, Reflexes.read("Zet de wekker om twaalf uur in de middag", null, apps))
        assertEquals(null, Reflexes.read("Zet de wekker om zeven uur in de ochtend en open Maps", null, apps))
    }
    @Test fun `a spoken hour needs an unambiguous period`() {
        val early = step("alarm", "time" to "07:00", "for" to "")
        val late = step("alarm", "time" to "19:00", "for" to "")
        assertEquals(early, Reflexes.read("Разбуди меня в семь утра", null, apps))
        assertEquals(early, Reflexes.read("朝七時に起こして", null, apps))
        assertEquals(late, Reflexes.read("下午七点叫醒我", null, apps))
        assertEquals(late, Reflexes.read("Väck mig klockan sju på eftermiddagen", null, apps))
        assertEquals(null, Reflexes.read("Разбуди меня в семь", null, apps))
        assertEquals(null, Reflexes.read("七時に起こして", null, apps))
        assertEquals(null, Reflexes.read("下午十二点叫醒我", null, apps))
        assertEquals(null, Reflexes.read("Väck mig klockan sju", null, apps))
    }

    /** A short word that starts a longer one must not leave the rest of it in the time or the number. */
    @Test fun `japanese time questions handle punctuation and natural variants`() {
        val clock = Regex("""(?:[01]\d|2[0-3]):[0-5]\d""")
        for (phrase in listOf(
            "何時ですか？", "何時ですか?", "何時ですか。", "今は何時？", "今は何時ですか？",
            "今、何時？", "今、何時ですか？", "今、何時?", "今 何時？", "今\u3000何時ですか？",
            "いま何時？", "いま何時ですか？", "お願いします、今、何時ですか？", "今、何時ですか、お願いします"
        )) {
            val result = Reflexes.read(phrase, null, apps)
            assertTrue(phrase, result is Move.Tell && clock.matches(result.words))
        }
        for (phrase in listOf(
            "東京は今何時ですか？", "明日の今何時ですか？", "何時に出発しますか？",
            "今何時ですかと言って", "何時ですかとは何ですか", "「今何時ですか？」",
            "«今、何時ですか？»", "今、何時ですか？そして止めて", "何時ですか??"
        )) {
            assertEquals(phrase, null, Reflexes.read(phrase, null, apps))
        }
    }

    @Test fun hourBeforeAlarmPeriod() {
        fun alarm(time: String) = step("alarm", "time" to time, "for" to "")
        for (s in listOf("Разбуди меня в семь часов утра", "Розбуди мене о сьомій годині ранку",
            "Đặt báo thức lúc bảy giờ sáng", "Разбуди меня в семь утра")) {
            assertEquals(s, alarm("07:00"), Reflexes.read(s, null, emptyList()))
        }
        for (s in listOf("Разбуди меня в три часа дня", "Розбуди мене о третій годині після обіду",
            "Đặt báo thức lúc ba giờ chiều")) {
            assertEquals(s, alarm("15:00"), Reflexes.read(s, null, emptyList()))
        }
        for (s in listOf("Разбуди меня в 12 часов утра", "Đặt báo thức lúc bảy giờ",
            "Розбуди мене о сьомій годині ранку і відкрий Maps")) {
            assertEquals(s, null, Reflexes.read(s, null, emptyList()))
        }
    }

    @Test fun dutchClockApostrophes() {
        fun alarm(time: String) = step("alarm", "time" to time, "for" to "")
        for (mark in listOf("'", "‘", "’")) {
            assertEquals(alarm("07:00"), Reflexes.read("Zet de wekker om zeven ${mark}s ochtends", null, emptyList()))
            assertEquals(alarm("08:00"), Reflexes.read("Wek me om acht ${mark}s morgens", null, emptyList()))
            assertEquals(alarm("15:00"), Reflexes.read("Zet de wekker op drie ${mark}s middags", null, emptyList()))
        }
        for (s in listOf("Zet de wekker om twaalf ‘s middags", "Wek me om zeven s ochtends",
            "Wek me om zeven ‘s ochtends en open Maps")) {
            assertEquals(s, null, Reflexes.read(s, null, emptyList()))
        }
    }

    @Test fun `the longer form of a word is read whole`() {
        fun read(text: String) = Reflexes.read(text, null, apps)
        assertNotNull(read("المنبه الساعة 7:30 في الصباح"))
        assertEquals(read("المنبه الساعة 7:30 في الصباح"), read("اضبط المنبه على الساعة 7:30 في الصباح"))
        assertNotNull(read("设7:30的闹钟"))
        assertEquals(read("设7:30的闹钟"), read("设置7:30的闹钟"))
        assertEquals(read("设7:30的闹钟"), read("設定7:30的鬧鐘"))
        assertEquals(timer(300), read("设置五分钟的计时器"))
        assertEquals(timer(300), read("設定五分鐘的計時器"))
    }

    @Test fun `plain open keeps its existing English app and address meanings`() {
        val names = apps + AppInfo("example.org", "example.site")
        assertEquals(step("open", "app" to "Maps"), Reflexes.read("Open Maps", null, names))
        assertEquals(step("go", "url" to "https://example.org/"), Reflexes.read("Open example.org", null, names))
    }

    @Test fun apostrophesInsideAppNames() {
        val names = listOf("O'Reilly", "Café d'Or", "Hawai'i", "We've", "Don't", "Maps or Mail", "O'Reilly und Mail")
        val apps = names.mapIndexed { i, name -> AppInfo(name, "example.book$i") }
        for ((phrase, name) in listOf("Öffne O'Reilly" to "O'Reilly", "Öffne O’Reilly" to "O'Reilly",
            "Ouvre Café d’Or" to "Café d'Or", "Otwórz Café d'Or" to "Café d'Or", "Öppna Hawai'i" to "Hawai'i",
            "We've aç" to "We've")) {
            assertEquals(phrase, step("open", "app" to name), Reflexes.read(phrase, null, apps))
            assertEquals(phrase, null, Reflexes.read(phrase, null, emptyList()))
        }
        for (s in listOf("Öffne Don't", "Öffne Maps or Mail", "Öffne O'Reilly und Mail")) {
            assertEquals(s, null, Reflexes.read(s, null, apps))
        }
        assertEquals(null, Reflexes.read("Öffne O'Reilly", null, apps + AppInfo("O'Reilly", "example.extra")))
    }

    @Test fun `an installed curly apostrophe is matched like the spoken name`() {
        for ((phrase, name) in listOf("Öffne O'Reilly" to "O’Reilly",
            "Ouvre Café d'Or" to "Café d’Or", "Öppna Hawai'i" to "Hawai’i",
            "We've aç" to "We’ve")) {
            val installed = listOf(AppInfo(name, "example.book"))
            assertEquals(phrase, step("open", "app" to name), Reflexes.read(phrase, null, installed))
            assertEquals(phrase, null, Reflexes.read(phrase, null, installed + AppInfo(name, "example.other")))
        }
    }

    @Test fun `app apostrophe matching keeps refusals and separate requests out`() {
        val installed = listOf("Don’t", "O’Reilly und Mail", "Maps or Mail").mapIndexed { i, name ->
            AppInfo(name, "example.book$i")
        }
        for (phrase in listOf("Öffne Don’t", "Öffne O’Reilly und Mail", "Öffne Maps or Mail")) {
            assertEquals(phrase, null, Reflexes.read(phrase, null, installed))
        }
    }

    @Test fun `only one installed app and one request`() {
        val labels = listOf("Maps og Mail", "Maps и Mail", "Maps et Mail", "Maps và Mail", "MapsとMail")
            .mapIndexed { i, name -> AppInfo(name, "example.pair$i") }
        for (phrase in listOf("Åpne Maps og Mail", "Открой Maps и Mail", "Ouvre Maps et Mail",
            "Mở Maps và Mail", "MapsとMailを開いて")) {
            assertEquals(phrase, null, Reflexes.read(phrase, null, labels))
        }
    }

    @Test fun `ukrainian modifier letter apostrophe is understood in spoken numbers`() {
        val uk = phoneWords.single { it.language == "uk" }
        assertEquals(timer(300), Reflexes.read("Постав таймер на п\u02bcять хвилин", null, apps))
        assertEquals(step("phone", "act" to "volume", "to" to 50), Reflexes.read("Гучність на п\u02bcятдесят відсотків", null, apps))
        assertEquals(Move.Tell("45"), Reflexes.read("п\u02bcять × дев\u02bcять", null, apps))
        assertEquals(step("alarm", "time" to "05:00", "for" to ""), Reflexes.read("Розбуди мене о п\u02bcятій ранку", null, apps))
        assertEquals(step("alarm", "time" to "21:00", "for" to ""), Reflexes.read("Постав будильник на дев\u02bcяту вечора", null, apps))
        assertEquals(5, Reflexes.pick("п\u02bcять", 10))
        assertEquals(9, Reflexes.pick("номер дев\u02bcять", 10))
        assertEquals(5, uk.number("п'ять"))
        assertEquals(5, uk.number("п\u02bcять"))
        assertEquals(5, uk.number("п\u2019ять"))
        assertEquals(90, uk.number("дев\u02bcяносто"))
        assertEquals(null, Reflexes.pick("п\u02bcять", 4))
        assertEquals(null, Reflexes.read("Розбуди мене о п\u02bcятій", null, apps))
        for (bad in listOf("Постав таймер на п\u02bc\u02bcять хвилин", "Постав таймер на п`ять хвилин",
            "Постав таймер на пять хвилин", "п\u02bcять × девять")) {
            assertEquals(bad, null, Reflexes.read(bad, null, apps))
        }
        assertEquals(null, uk.number("п\u2018ять"))
        assertEquals(null, phoneWords.single { it.language == "ru" }.number("п\u02bcять"))
    }

    @Test fun `the original languages cannot silently override a different result`() {
        // Spanish tres is three, Danish tres is sixty.
        assertEquals(Move.Tell("6"), Reflexes.read("tres × dos", null, apps))
        assertEquals(Move.Tell("120"), Reflexes.read("tres × to", null, apps))
        assertEquals(Move.Tell("120"), Reflexes.read("tres × 2 tak", null, apps))
        assertEquals(Move.Tell("6"), Reflexes.read("tres × 2 por favor", null, apps))
        assertEquals(Move.Tell("0"), Reflexes.read("tres × 0", null, apps))
        assertEquals(Move.Tell("6"), Reflexes.read("tres por 2", null, apps))
        assertEquals(null, Reflexes.read("tres × 2", null, apps))
        assertEquals(null, Reflexes.read("2 + tres", null, apps))
    }

    @Test fun `report the time taken by the whole reader after warming up`() {
        val sample = commands.values.flatten() + rejected.values.flatten()
        fun run(): Int = sample.count { Reflexes.read(it, null, apps) != null }
        repeat(3) { run() }
        val start = System.nanoTime()
        val matches = List(10) { run() }
        val elapsed = System.nanoTime() - start
        val count = matches.size * sample.size
        println("${commands.size} languages, ${commands.values.sumOf { it.size }} commands, " +
            "${rejected.values.sumOf { it.size }} refusals. $count reads, ${elapsed / count} ns per read on average.")
        assertEquals(List(10) { commands.values.sumOf { it.size } }, matches)
    }

    private fun table(sentences: String) = sentences.trimIndent().lines().associate {
        it.substringBefore('|') to it.substringAfter('|').split('|')
    }

    private val commands = table("""
        nl|Hoe laat is het?|Stoppen|Ga terug|Toon het bureaublad|Scroll omlaag|Scroll omhoog|Scroll naar links|Scroll naar rechts|Helemaal naar boven|Helemaal naar beneden|Harder|Zachter|Zet het geluid uit|Zet het geluid aan|Zet het volume op 35 procent|Zet een timer op vijf minuten|Timer voor 30 seconden|Timer voor twee uur|Timer voor een half uur|Zet de wekker op 07:30|Open maar Maps|zes × zeven
        pl|Która godzina?|Stój|Wróć|Pokaż pulpit|Przewiń w dół|Przewiń w górę|Przewiń w lewo|Przewiń w prawo|Na samą górę|Na sam dół|Głośniej|Ciszej|Wycisz|Włącz dźwięk|Ustaw głośność na 35 procent|Ustaw minutnik na pięć minut|Minutnik na 30 sekund|Minutnik na dwie godziny|Minutnik na pół godziny|Ustaw budzik na 07:30|Otwórz Maps|sześć × siedem
        sv|Vad är klockan?|Avbryt|Gå tillbaka|Visa skrivbordet|Scrolla ner|Scrolla upp|Scrolla åt vänster|Scrolla åt höger|Högst upp|Längst ner|Höj volymen|Sänk volymen|Stäng av ljudet|Slå på ljudet|Sätt volymen på 35 procent|Ställ en timer på fem minuter|Timer på 30 sekunder|Timer på två timmar|Timer på en halvtimme|Ställ ett larm på 07:30|Öppna Maps|sex × sju
        da|Hvad er klokken?|Stop det|Gå tilbage|Vis skrivebordet|Rul ned|Rul op|Rul til venstre|Rul til højre|Rul til toppen|Rul til bunden|Skru op|Skru ned|Slå lyden fra|Slå lyden til|Sæt lyden på 35 procent|Sæt en timer på fem minutter|Sæt en timer på 30 sekunder|Sæt en timer på to timer|Timer på en halv time|Sæt en alarm til 07:30|Åbn Maps|seks × syv
        no|Hva er klokka?|Stans|Gå tilbake|Vis meg skrivebordet|Rull ned|Rull opp|Rull til venstre|Rull til høyre|Rull til toppen|Rull til bunnen|Skru opp|Skru ned|Demp lyden|Skru på lyden|Sett volumet til 35 prosent|Sett en timer på fem minutter|Sett en timer på 30 sekunder|Sett en timer på to timer|Timer på en halvtime|Sett en alarm til 07:30|Åpne Maps|seks × sju
        tr|Saat kaç?|Dur|Geri dön|Masaüstünü göster|Aşağı kaydır|Yukarı kaydır|Sola kaydır|Sağa kaydır|En üste git|En alta git|Sesi yükselt|Sesi kıs|Sesi kapat|Sesi geri aç|Sesi yüzde 35 yap|Beş dakikalık zamanlayıcı kur|30 saniyelik zamanlayıcı kur|İki saatlik zamanlayıcı kur|Yarım saatlik zamanlayıcı kur|07:30 için alarm kur|Maps aç|altı × yedi
        ru|Который час?|Стой|Назад|Покажи рабочий стол|Прокрути вниз|Прокрути вверх|Прокрути влево|Прокрути вправо|В самый верх|В самый низ|Громче|Тише|Выключи звук|Включи звук|Громкость на 35 процентов|Поставь таймер на пять минут|Таймер на 30 секунд|Таймер на два часа|Таймер на полчаса|Поставь будильник на 07:30|Открой Maps|шесть × семь
        uk|Яка зараз година?|Зупинись|Повернись назад|Покажи робочий стіл|Гортай вниз|Гортай вгору|Гортай ліворуч|Гортай праворуч|На початок|До самого низу|Гучніше|Тихіше|Вимкни звук|Увімкни звук|Гучність на 35 відсотків|Постав таймер на п’ять хвилин|Таймер на 30 секунд|Таймер на дві години|Таймер на півгодини|Постав будильник на 07:30|Відкрий Maps|шість × сім
        ja|今何時？|止めて|戻って|デスクトップを表示して|下にスクロールして|上にスクロールして|左にスクロールして|右にスクロールして|一番上まで|一番下まで|音量を上げて|音量を下げて|ミュートして|ミュートを解除して|音量を35パーセントにして|五分のタイマーをセットして|30秒タイマー|二時間のタイマー|半時間のタイマーをセットして|07:30に起こして|Mapsを開いて|六 × 七
        ko|지금 몇 시야?|멈춰|뒤로 가|바탕화면 보여줘|아래로 스크롤|위로 스크롤|왼쪽으로 스크롤|오른쪽으로 스크롤|맨 위로|맨 아래로|볼륨 올려줘|볼륨 내려줘|음소거|음소거 해제|볼륨을 35퍼센트로 설정해줘|오분 타이머 맞춰줘|30초 타이머|두 시간 타이머|반 시간 타이머 맞춰|알람을 07:30에 맞춰줘|Maps를 열어줘|육 × 칠
        zh|现在几点？|停下|返回|显示桌面|向下滚动|向上滚动|向左滚动|向右滚动|回到顶部|滚到底部|调大音量|调小音量|静音|取消静音|把音量调到百分之35|设一个五分钟的计时器|设一个30秒的计时器|设一个两小时的计时器|设一个半小时的计时器|设一个07:30的闹钟|打开Maps|六 × 七
        ar|كم الساعة الآن؟|توقف|ارجع|اعرض سطح المكتب|مرر للأسفل|مرر للأعلى|مرر لليسار|مرر لليمين|اذهب إلى أعلى الصفحة|اذهب إلى أسفل الصفحة|ارفع الصوت|اخفض الصوت|اكتم الصوت|ألغ كتم الصوت|اضبط الصوت على 35 بالمئة|اضبط مؤقت لمدة خمس دقائق|مؤقت 30 ثانية|اضبط مؤقت لمدة 2 ساعة|مؤقت نصف ساعة|اضبط المنبه على 07:30|افتح Maps|ستة × سبعة
        hi|अभी कितने बजे हैं?|रुको|वापस जाओ|डेस्कटॉप दिखाओ|नीचे स्क्रॉल करो|ऊपर स्क्रॉल करो|बाएं स्क्रॉल करो|दाएं स्क्रॉल करो|सबसे ऊपर|सबसे नीचे|आवाज़ बढ़ाओ|आवाज़ कम करो|म्यूट करो|अनम्यूट करो|वॉल्यूम 35 प्रतिशत पर सेट करो|पाँच मिनट का टाइमर लगाओ|30 सेकंड का टाइमर|दो घंटे का टाइमर|आधे घंटे का टाइमर लगाओ|07:30 बजे का अलार्म लगाओ|Maps खोलो|छह × सात
        id|Jam berapa sekarang?|Berhenti|Kembali|Tampilkan desktop|Gulir ke bawah|Gulir ke atas|Gulir ke kiri|Gulir ke kanan|Ke paling atas|Ke paling bawah|Naikkan volume|Turunkan volume|Matikan suara|Nyalakan suara|Atur volume ke 35 persen|Pasang timer lima menit|Timer 30 detik|Timer dua jam|Timer setengah jam|Pasang alarm jam 07:30|Buka Maps|enam × tujuh
        vi|Bây giờ là mấy giờ?|Dừng lại|Quay lại|Về màn hình chính|Cuộn xuống|Cuộn lên|Cuộn sang trái|Cuộn sang phải|Lên đầu trang|Xuống cuối trang|Tăng âm lượng|Giảm âm lượng|Tắt tiếng|Bật tiếng|Đặt âm lượng ở mức 35 phần trăm|Đặt hẹn giờ năm phút|Hẹn giờ 30 giây|Hẹn giờ hai tiếng|Hẹn giờ nửa tiếng|Đặt báo thức lúc 07:30|Mở Maps|sáu × bảy
    """)

    private val mentions = table("""
        nl|Wat betekent terug?|Niet harder|Open Maps niet|Herinner me eraan het geluid uit te zetten|Zet het geluid uit als ik wegga|Zeg stop
        pl|Co znaczy wstecz?|Nie wracaj|Nie otwieraj Maps|Przypomnij mi, żeby wyciszyć dźwięk|Wycisz kiedy wyjdę|Powiedz stop
        sv|Vad betyder tillbaka?|Höj inte volymen|Öppna inte Maps|Påminn mig att stänga av ljudet|Gå tillbaka om du kan|Säg stopp
        da|Hvad betyder tilbage?|Skru ikke op|Åbn ikke Maps|Mind mig om at slå lyden fra|Rul ned hvis du kan|Sig stop
        no|Hva betyr tilbake?|Ikke skru opp|Ikke åpne Maps|Minn meg på å dempe lyden|Gå tilbake hvis du kan|Si stopp
        tr|Geri ne demek?|Sesi kısma|Maps açma|Sesi kapatmamı hatırlat|Geri dön ve dur|Dur de
        ru|Что значит назад?|Не выключай звук|Не открывай Maps|Напомни мне выключить звук|Прокрути вниз и остановись|Скажи стоп
        uk|Що означає назад?|Не вимикай звук|Не відкривай Maps|Нагадай мені вимкнути звук|Гортай вниз і зупинись|Скажи стоп
        ja|戻ってとは何ですか|音量を上げないで|Mapsを開かないで|ミュートするようにリマインドして|戻ってから止めて|止めてと言って
        ko|뒤로 무슨 뜻이야|볼륨 올리지 마|Maps 열지 마|음소거하라고 알려줘|뒤로 가고 멈춰|멈춰라고 말해
        zh|返回是什么意思|不要静音|不要打开Maps|提醒我调大音量|向下滚动然后返回|说停止
        ar|ما معنى ارجع؟|لا ترفع الصوت|لا تفتح Maps|ذكرني بكتم الصوت|ارجع ثم توقف|قل توقف
        hi|वापस का क्या मतलब है?|आवाज़ मत बढ़ाओ|Maps मत खोलो|मुझे म्यूट करने की याद दिलाना|वापस जाओ और रुको|रुको कहो
        id|Apa arti kembali?|Jangan naikkan volume|Jangan buka Maps|Ingatkan saya untuk mematikan suara|Kembali lalu berhenti|Katakan berhenti
        vi|Quay lại nghĩa là gì?|Đừng tăng âm lượng|Đừng mở Maps|Nhắc tôi tắt tiếng|Cuộn xuống rồi quay lại|Nói dừng lại
    """)

    private val rejected = commands.mapValues { (code, phrases) ->
        val neighbour = when (code) {
            "nl", "pl" -> "sv"
            "sv", "no" -> "da"
            "da" -> "no"
            "ru" -> "uk"
            "tr", "uk" -> "ru"
            "ja", "zh" -> "ko"
            "ko" -> "ja"
            "ar" -> "tr"
            "hi" -> "ar"
            "vi" -> "zh"
            else -> "vi"
        }
        mentions.getValue(code) + listOf(
            mentions.getValue(neighbour).first(),
            "«${phrases[1]}»", phrases[14].replace("35", "101"), phrases[16].replace("30", "0"),
            phrases[19].replace("07:30", "24:01"), phrases[19].replace("07:30", "08:60"),
            phrases[20].replace("Maps", "Notes"), phrases[20].replace("Maps", "Missing")
        )
    }
}

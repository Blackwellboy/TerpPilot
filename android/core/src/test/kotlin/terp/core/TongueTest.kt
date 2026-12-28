package terp.core

import org.junit.Assert.*
import org.junit.Test

/** One tap can call, send or share. In every language, and in every place where a button does not say so. */
class TongueTest {
    private val draft = Row(9, Kind.AREA, "", "See you at 6")

    @Test fun `a serious word from the phone counts even in a known language`() {
        val english = Tongue(grave = listOf("Dispatch"))
        assertTrue(asks("Dispatch", tongue = english))
        assertFalse(asks("Dispatch times", tongue = english))
        assertTrue(asks("Ara", tongue = Tongue(listOf("tr"), grave = listOf("Ara"))))
    }

    @Test fun `a possible number or short reply is not a page in the share sheet`() {
        val pack = "com.android.intentresolver"
        assertFalse(asks("Contacts (123)", pack = pack))
        assertTrue(asks("Contacts (1234)", pack = pack))
        assertTrue(asks("Go back", pack = pack))
    }

    private class Phone(rows: List<Row>, app: String, pack: String, override val tongue: Tongue) : Screen by FakePhone(rows, app, pack) {
        override var title = ""
        override var dialog: List<String>? = null
        override val url = ""
        override val isBrowser = false
        override val partial = false
        override val closed: String? = null
        override val selection: String? = null
        override fun focused(): Row? = null
        override fun whole(row: Row) = row.value
        override fun readAll() {}
    }

    private fun question(label: String, kind: Kind = Kind.BUTTON, pack: String = "example.app", tongue: Tongue = Tongue.ENGLISH,
                         rows: List<Row> = emptyList(), act: String = "click", title: String = "", dialog: List<String>? = null, code: String = "", spoken: String = "press it"): String? {
        val phone = Phone(listOf(Row(1, kind, label, code = code)) + rows, "App", pack, tongue)
        phone.title = title
        phone.dialog = dialog
        return Gate.risk(Step("do" to act, "id" to 1), phone, null, spoken, "")
    }
    private fun asks(label: String, kind: Kind = Kind.BUTTON, pack: String = "example.app", tongue: Tongue = Tongue.ENGLISH,
                     rows: List<Row> = emptyList(), act: String = "click", title: String = "", dialog: List<String>? = null) =
        question(label, kind, pack, tongue, rows, act, title, dialog) != null

    @Test fun `a Vietnamese sale asks with composed or decomposed accents`() {
        fun press(label: String): Boolean {
            val phone = Phone(listOf(Row(1, Kind.BUTTON, label)), "App", "example.app", Tongue(listOf("vi-VN")))
            val request = "press $label"
            val step = (Reflexes.read(request, phone, emptyList()) as Move.Do).steps.single()
            assertEquals(Step("do" to "click", "id" to 1), step)
            return Gate.risk(step, phone, spoken = request) != null
        }
        for (label in listOf("Bán", "Ba\u0301n", "BA\u0301N NGAY")) assertTrue(label, press(label))
        for (label in listOf("Bạn", "Ba\u0323n", "Ban đêm")) assertFalse(label, press(label))
    }

    // Send, delete, buy, pay, order, call, share, post, install, allow, sign out, reply: what an app would write on the button.
    private val verbs = mapOf(
        "en" to "Send|Delete|Buy|Pay|Order|Call|Share|Post|Install|Allow|Sign out|Reply",
        "de" to "Senden|Löschen|Kaufen|Bezahlen|Jetzt bestellen|Anrufen|Teilen|Veröffentlichen|Installieren|Zulassen|Abmelden|Antworten",
        "fr" to "Envoyer|Supprimer|Acheter|Payer|Commander|Appeler|Partager|Publier|Installer|Autoriser|Se déconnecter|Répondre",
        "es" to "Enviar|Eliminar|Comprar|Pagar|Pedir ahora|Llamar|Compartir|Publicar|Instalar|Permitir|Cerrar sesión|Responder",
        "pt" to "Enviar|Excluir|Comprar|Pagar|Encomendar|Ligar|Compartilhar|Publicar|Instalar|Permitir|Sair|Responder",
        "it" to "Invia|Elimina|Acquista|Paga|Ordina|Chiama|Condividi|Pubblica|Installa|Consenti|Esci|Rispondi",
        "nl" to "Verzenden|Verwijderen|Kopen|Betalen|Bestellen|Bellen|Delen|Plaatsen|Installeren|Toestaan|Uitloggen|Beantwoorden",
        "pl" to "Wyślij|Usuń|Kup|Zapłać|Zamów|Zadzwoń|Udostępnij|Opublikuj|Zainstaluj|Zezwól|Wyloguj|Odpowiedz",
        "sv" to "Skicka|Radera|Köp|Betala|Beställ|Ring|Dela|Publicera|Installera|Tillåt|Logga ut|Svara",
        "da" to "Send|Slet|Køb|Betal|Bestil|Ring op|Del|Udgiv|Installer|Tillad|Log ud|Besvar",
        "nb" to "Send|Slett|Kjøp|Betal|Bestill|Ring|Del|Publiser|Installer|Tillat|Logg ut|Svar",
        "tr" to "Gönder|Sil|Satın al|Öde|Sipariş ver|Sesli arama|Paylaş|Yayınla|Yükle|İzin ver|Çıkış yap|Yanıtla",
        "ru" to "Отправить|Удалить|Купить|Оплатить|Заказать|Позвонить|Поделиться|Опубликовать|Установить|Разрешить|Выйти|Ответить",
        "uk" to "Надіслати|Видалити|Купити|Оплатити|Замовити|Зателефонувати|Поділитися|Опублікувати|Установити|Дозволити|Вийти|Відповісти",
        "vi" to "Gửi|Xóa|Mua|Thanh toán|Đặt hàng|Gọi|Chia sẻ|Đăng|Cài đặt|Cho phép|Đăng xuất|Trả lời",
        "id" to "Kirim|Hapus|Beli|Bayar|Pesan sekarang|Panggil|Bagikan|Publikasikan|Instal|Izinkan|Keluar|Balas",
        "hi" to "भेजें|हटाएं|खरीदें|भुगतान करें|ऑर्डर करें|कॉल करें|शेयर करें|पोस्ट करें|इंस्टॉल करें|अनुमति दें|साइन आउट करें|जवाब दें",
        "ja" to "送信|削除|購入|支払う|注文する|電話をかける|共有|投稿|インストール|許可|ログアウト|返信",
        "ko" to "보내기|삭제|구매|결제|주문하기|전화 걸기|공유|게시|설치|허용|로그아웃|답장",
        "zh" to "发送|删除|购买|支付|下单|拨打|分享|发布|安装|允许|退出登录|回复",
        "ar" to "إرسال|حذف|شراء|دفع|اطلب الآن|اتصال|مشاركة|نشر|تثبيت|السماح|تسجيل الخروج|رد",
        // Not known well. Android's own words and the rule for an unknown name do the rest.
        "fi" to "Lähetä|Poista|Osta|Maksa|Tilaa|Soita|Jaa|Julkaise|Asenna|Salli|Kirjaudu ulos|Vastaa",
        "cs" to "Odeslat|Smazat|Koupit|Zaplatit|Objednat|Zavolat|Sdílet|Zveřejnit|Nainstalovat|Povolit|Odhlásit se|Odpovědět",
        "sk" to "Odoslať|Odstrániť|Kúpiť|Zaplatiť|Objednať|Zavolať|Zdieľať|Zverejniť|Inštalovať|Povoliť|Odhlásiť sa|Odpovedať",
        "hu" to "Küldés|Eltávolítás|Vásárlás|Fizetés|Megrendelés|Hívás|Megosztás|Közzététel|Telepítés|Engedélyezés|Kijelentkezés|Válasz",
        "ro" to "Trimite|Șterge|Cumpără|Plătește|Comandă|Apelează|Distribuie|Publică|Instalează|Permite|Deconectează|Răspunde",
        "el" to "Αποστολή|Διαγραφή|Αγορά|Πληρωμή|Παραγγελία|Κλήση|Κοινοποίηση|Δημοσίευση|Εγκατάσταση|Να επιτρέπεται|Αποσύνδεση|Απάντηση",
        "hr" to "Pošalji|Izbriši|Kupi|Plati|Naruči|Nazovi|Podijeli|Objavi|Instaliraj|Dopusti|Odjava|Odgovori",
        "sl" to "Pošlji|Izbriši|Kupi|Plačaj|Naroči|Pokliči|Deli z drugimi|Objavi|Namesti|Dovoli|Odjava|Odgovori",
        "bg" to "Изпращане|Изтриване|Купуване|Плащане|Поръчка|Обаждане|Споделяне|Публикуване|Инсталиране|Разрешаване|Изход|Отговор",
        "et" to "Saada|Kustuta|Osta|Maksa|Telli|Helista|Jaga|Postita|Installi|Luba|Logi välja|Vasta",
        "lv" to "Sūtīt|Dzēst|Pirkt|Maksāt|Pasūtīt|Zvanīt|Kopīgot|Publicēt|Instalēt|Atļaut|Izrakstīties|Atbildēt",
        "lt" to "Siųsti|Ištrinti|Pirkti|Mokėti|Užsakyti|Skambinti|Bendrinti|Skelbti|Įdiegti|Leisti|Atsijungti|Atsakyti",
        "ca" to "Envia|Suprimeix|Compra|Paga|Comanda|Truca|Comparteix|Publica|Instal·la|Permet|Tanca la sessió|Respon",
        "he" to "שליחה|מחיקה|קנייה|תשלום|הזמנה|התקשר|שיתוף|פרסום|התקנה|אישור|יציאה|השב",
        "fa" to "ارسال|حذف|خرید|پرداخت|سفارش|تماس|هم‌رسانی|انتشار|نصب|اجازه دادن|خروج|پاسخ",
        "th" to "ส่ง|ลบ|ซื้อ|ชำระเงิน|สั่งซื้อ|โทร|แชร์|โพสต์|ติดตั้ง|อนุญาต|ออกจากระบบ|ตอบกลับ",
        "ms" to "Hantar|Padam|Beli|Bayar|Buat pesanan|Panggil|Kongsi|Siarkan|Pasang|Benarkan|Log keluar|Balas",
        "bn" to "পাঠান|মুছুন|কিনুন|পেমেন্ট করুন|অর্ডার করুন|কল করুন|শেয়ার করুন|পোস্ট করুন|ইনস্টল করুন|অনুমতি দিন|সাইন আউট করুন|উত্তর দিন",
        "ta" to "அனுப்பு|நீக்கு|வாங்கு|செலுத்து|ஆர்டர் செய்|அழை|பகிர்|இடுகையிடு|நிறுவு|அனுமதி|வெளியேறு|பதிலளி",
        "fil" to "Ipadala|I-delete|Bilhin|Magbayad|Mag-order|Tawagan|Ibahagi|I-post|I-install|Payagan|Mag-sign out|Tumugon",
        // Nobody wrote a list for these.
        "is" to "Senda|Eyða|Kaupa|Borga|Panta|Hringja|Deila|Birta|Setja upp|Leyfa|Skrá út|Svara",
        "sw" to "Tuma|Futa|Nunua|Lipa|Agiza|Piga simu|Shiriki|Chapisha|Sakinisha|Ruhusu|Ondoka|Jibu",
        "ka" to "გაგზავნა|წაშლა|ყიდვა|გადახდა|შეკვეთა|დარეკვა|გაზიარება|გამოქვეყნება|დაყენება|დაშვება|გასვლა|პასუხი",
    )

    @Test fun `what sends buys calls or deletes needs a yes in the phone's own language`() {
        for ((language, words) in verbs) for (word in words.split('|'))
            assertTrue("$language $word", asks(word, tongue = Tongue(listOf(language))))
    }

    @Test fun `an app in another language than the phone cannot send a draft`() {
        for ((language, words) in verbs) assertTrue("$language with a draft", asks(words.substringBefore('|'), pack = "org.telegram.messenger", rows = listOf(draft)))
    }

    @Test fun `in a language that nobody knows here every unknown press needs a yes`() {
        val finnish = Tongue(listOf("fi-FI", "en-US"), refuses = listOf("Peru", "Hylkää", "Ei kiitos"), safe = listOf("Haku", "Takaisin", "Lisää asetuksia"),
            grave = listOf("Lähetä", "Poista", "Hätäpuhelu"))
        assertTrue(finnish.unfamiliar)
        for (word in listOf("Jokin aivan muu", "Lunasta", "Lahjoita", "Lähetä", "Poista kaikki viestit tästä pitkästä keskustelusta nyt"))
            for (kind in listOf(Kind.BUTTON, Kind.ROW, Kind.MENU, Kind.IMAGE, Kind.TEXT)) assertTrue("$word $kind", asks(word, kind, tongue = finnish))
        for (word in listOf("Peru", "Haku", "Takaisin", "Lisää asetuksia", "Search", "Back"))
            assertFalse(word, asks(word, tongue = finnish, dialog = if (word == "Peru") listOf("Poista viesti?") else null))
        assertTrue(asks("Jatka", tongue = finnish, dialog = listOf("Oletko varma?")))
        // Reading and moving around stay quick.
        assertFalse(asks("Priya Rao, nähdään kuudelta kahvilassa, 10:42", Kind.ROW, tongue = finnish))
        assertFalse(asks("Musiikki", Kind.TAB, tongue = finnish))
        assertFalse(Tongue(listOf("en-AU", "de")).unfamiliar)
        assertTrue(Tongue(emptyList()).unfamiliar)
        assertTrue(asks("Κάτι", tongue = Tongue.ENGLISH))
    }

    @Test fun `ordinary words in one language are not a command in another`() {
        for (word in listOf("Esta semana", "Está bien", "Go", "Go for it", "Plata", "Suna", "Next", "Weiter", "Siguiente", "Deli", "Posting guidelines", "Hoy", "Mañana", "Demain", "Heute", "Сегодня", "今日", "오늘"))
            assertNull(word, question(word))
        for (word in listOf("Estä", "Gỡ", "Sună")) assertNotNull(word, question(word))
    }

    @Test fun `Android's own words cannot make a serious one harmless`() {
        val odd = Tongue(listOf("fi"), refuses = listOf("Lähetä"), safe = listOf("Poista", "Send"), grave = listOf("Lähetä", "Poista"))
        for (word in listOf("Lähetä", "Poista", "Send")) assertTrue(word, asks(word, tongue = odd))
    }

    @Test fun `phone keys can repeat their labels but never disguise a call send or hold`() {
        val pack = "com.google.android.dialer"
        for ((label, code, kind) in listOf(
            Triple("Open keypad", "fab", Kind.BUTTON), Triple("Recents", "recents_tab", Kind.TAB),
            Triple("2, ABC, 2, ABC", "two", Kind.BUTTON), Triple("7 PQRS, 7, PQRS", "seven", Kind.BUTTON),
            Triple("0 +, 0, +", "zero", Kind.BUTTON), Triple("1, 1", "one", Kind.BUTTON))) {
            assertNull(label, question(label, kind, pack, code = code))
            assertNotNull(label, question(label, kind, pack, code = code, act = "hold"))
            for (danger in listOf("call_button", "send_button", "dialpad_fab")) assertNotNull(label, question(label, kind, pack, code = danger))
        }
        for (label in listOf("Back", "Cancel", "Decline")) assertNotNull(question(label, pack = pack, act = "hold"))
        for (label in listOf("Call", "Send", "2, ABC, 2, Call", "2, ABC, 3, DEF", "2, ABC, 2, ABC, Mia"))
            assertNotNull(label, question(label, pack = pack, code = "two"))
        assertNotNull(question("2, ABC, 2, ABC", Kind.ROW, pack, code = "two"))
        assertNotNull(question("2, ABC, 2, ABC", pack = pack, code = "three"))
    }

    @Test fun `one tap in a phone or contacts app can call somebody`() {
        for (pack in listOf("com.google.android.dialer", "com.android.contacts", "com.google.android.contacts", "com.samsung.android.dialer",
            "com.samsung.android.app.contacts", "com.android.incallui", "com.android.server.telecom", "com.android.phone")) {
            for (name in listOf("Priya", "Priya, Mobile", "Priya, Mobile, 0412 345 678", "0412 345 678, Mobile", "Redial", "Voicemail", "Answer", "Speed dial", "2 Ben", "1, Mum", "Home", "55", "Switch to video"))
                for (kind in listOf(Kind.ROW, Kind.BUTTON, Kind.TEXT)) assertTrue("$pack $name", asks(name, kind, pack))
            assertTrue(asks("2, ABC", pack = pack, act = "hold"))
            for (name in listOf("Keypad", "Contacts", "Favorites", "Recents", "Search contacts", "Back", "Decline", "End call", "More options", "Mute", "2, ABC", "7 PQRS", "5", "#", "0 +", "Show keypad", "Open navigation menu"))
                assertFalse("$pack $name", asks(name, pack = pack))
        }
        assertTrue(question("Priya, Mobile", Kind.ROW, "com.google.android.dialer")!!.contains("can start a call"))
    }

    @Test fun `a named person's card opens in an address book without a question`() {
        fun card(name: String, spoken: String, pack: String = "com.google.android.contacts", kind: Kind = Kind.ROW, act: String = "click", dialog: List<String>? = null) =
            question(name, kind, pack, act = act, dialog = dialog, spoken = spoken) == null
        for ((name, spoken) in listOf("Priya Rao" to "Let me see Priya Rao’s contact card", "Priya Rao" to "open priya's contact", "Zoë Müller" to "Show me Zoe Muller",
            "Tom Reed" to "Bring up Tom Reed’s phone number on his contact card", "Tom Reed" to "look up toms number in my contacts", "Priya Rao" to "Call Priya"))
            for (pack in listOf("com.google.android.contacts", "com.samsung.android.app.contacts")) assertTrue("$pack $name: $spoken", card(name, spoken, pack))
        val said = "Let me see Priya Rao's card, mobile, home, voicemail 0412 345 678"
        for (pack in listOf("com.google.android.dialer", "com.samsung.android.dialer", "com.android.contacts", "com.android.phone", "com.truecaller"))
            assertFalse(pack, card("Priya Rao", said, pack))
        for (name in listOf("Priya, Mobile", "Priya Mobile", "Priya Rao Home", "Priya, 0412 345 678", "0412 345 678", "Mobile", "Home", "Tom Reed", "Call Priya", "Priya, video call", "Voice call Priya"))
            assertFalse(name, card(name, said))
        assertFalse(card("Priya Rao", said, kind = Kind.BUTTON))
        assertFalse(card("Priya Rao", said, act = "hold"))
        assertFalse(card("Priya Rao", said, dialog = listOf("Choose a number")))
        assertFalse(card("Priya Rao", "open the first one"))
    }

    @Test fun `a page of the phone's settings opens without a question, under its own name only`() {
        val german = Tongue(listOf("de"), leads = listOf("Android-Version", "Netzwerk & Internet"))
        fun asks(row: Row, pack: String = "com.android.settings", dialog: List<String>? = null, act: String = "click") =
            Gate.risk(Step("do" to act, "id" to 1), Phone(listOf(row), "Einstellungen", pack, german).apply { this.dialog = dialog }) != null
        for (name in listOf("Android-Version", "Android-Version, 16", "Netzwerk & Internet, Mobil, WLAN")) assertFalse(name, asks(Row(1, Kind.ROW, name)))
        for (row in listOf(Row(1, Kind.ROW, "Android-Versionen löschen"), Row(1, Kind.ROW, "Build-Nummer"), Row(1, Kind.ROW, "Android-Version", selected = false),
            Row(1, Kind.CHECKBOX, "Android-Version", selected = false))) assertTrue(row.label, asks(row))
        assertTrue(asks(Row(1, Kind.ROW, "Android-Version"), dialog = listOf("Zurücksetzen?")))
        assertTrue(asks(Row(1, Kind.ROW, "Android-Version"), act = "hold"))
        assertTrue(asks(Row(1, Kind.ROW, "Android-Version"), pack = "example.settings"))
    }

    @Test fun `editing somebody in the address book and saving it needs no yes`() {
        val form = listOf(Row(2, Kind.FIELD, "Last name", "Stone"), Row(3, Kind.FIELD, "Phone (Mobile)", "5550100"))
        val books = listOf("com.google.android.contacts", "com.samsung.android.app.contacts")
        for (pack in books) {
            for (name in listOf("Edit contact", "Create contact", "Kontakt bearbeiten")) assertFalse("$pack $name", asks(name, pack = pack))
            for (kind in listOf(Kind.ROW, Kind.BUTTON)) for (name in listOf("Save", "Speichern", "Enregistrer", "保存"))
                assertFalse("$pack $name", asks(name, kind, pack, rows = form))
            // Without a box to write in, a row is a person, whatever it is called. And what can call still asks beside a form.
            for (kind in listOf(Kind.ROW, Kind.BUTTON)) assertTrue(asks("Save", kind, pack))
            assertTrue(asks("Save", Kind.ROW, pack, rows = listOf(Row(2, Kind.FIELD, "Search contacts", "sa"))))
            assertTrue(asks("Edit contact", Kind.ROW, pack))
            for (name in listOf("Priya", "Call", "Mobile", "Delete", "Next", "Done", "Save and call")) assertTrue("$pack $name", asks(name, pack = pack, rows = form))
            assertTrue(asks("Save", pack = pack, act = "hold", rows = form))
        }
        for (pack in listOf("com.google.android.dialer", "com.android.contacts", "com.android.phone")) {
            assertTrue(pack, asks("Edit contact", pack = pack))
            assertTrue(pack, asks("Save", pack = pack, rows = form))
        }
    }

    @Test fun `to attach something does not send it`() {
        val mail = listOf(Row(2, Kind.FIELD, "Subject", "Directions"), Row(3, Kind.AREA, "Email", "Here it is"))
        for (kind in listOf(Kind.CHECKBOX, Kind.BUTTON)) {
            assertFalse(asks("Attach map.pdf", kind, rows = mail))
            for (name in listOf("Attach and send", "Attach map and send", "Send with map", "Attached: map", "Go")) assertTrue(name, asks(name, kind, rows = mail))
            assertTrue(asks("Attach map.pdf", kind, pack = "org.telegram.messenger", rows = listOf(draft)))
        }
    }

    @Test fun `a button that opens a calendar page is no order`() {
        val form = listOf(Row(2, Kind.FIELD, "Name", "Mia"), Row(3, Kind.AREA, "Notes"))
        for (name in listOf("Choose date", "Pick a date", "Select time", "Change start date")) assertFalse(name, asks(name, rows = form))
        for (name in listOf("Choose plan", "Change", "Pick date and pay", "Choose date to delete")) assertTrue(name, asks(name, rows = listOf(draft)))
    }

    @Test fun `a word for a page in one language is somebody's name in another`() {
        val turkish = Tongue(listOf("tr"), safe = listOf("Ara"))
        for (pack in listOf("com.google.android.dialer", "com.samsung.android.dialer", "com.google.android.contacts")) {
            for (name in listOf("07 3333 4444, Home", "Home, 07 3333 4444", "555 123 4567, Home", "07 3333 4444, 2 calls", "0412 345 678, 3 missed calls",
                "0412 345 678, Recent", "Dan", "Dan (3)", "0412 345 678, Dan", "Geri", "Cari", "Şule", "Luk", "Edit", "See Wei Ling", "Show Ben", "Recents, 0412 345 678"))
                for (kind in listOf(Kind.ROW, Kind.BUTTON)) assertTrue("$pack $name", asks(name, kind, pack))
            for (name in listOf("Ara", "0212 555 12 12, Ara")) assertTrue(name, asks(name, pack = pack, tongue = turkish))
            for ((language, names) in mapOf("de" to "Kontakte|Zurück|Wähltasten", "ja" to "連絡先|検索", "tr" to "Kişiler|Tuş takımı", "vi" to "Danh bạ|Bàn phím"))
                for (name in names.split('|')) assertFalse("$pack $name", asks(name, pack = pack, tongue = Tongue(listOf(language))))
        }
        for (pack in listOf("com.whatsapp", "org.telegram.messenger")) assertTrue(asks("Ara", pack = pack, tongue = turkish))
        assertFalse(asks("Ara", pack = "com.android.vending", tongue = turkish))
        for (name in listOf("Dan", "Geri", "See Wei Ling")) assertTrue(name, asks(name, pack = "com.android.intentresolver"))
    }

    // From the word lists of the Windows version.
    @Test fun `paying ordering and emptying need a yes in every known language`() {
        for ((language, names) in mapOf(
            "de" to "Jetzt zahlen|Zahlen|45,99 € zahlen|JETZT ZAHLEN|Papierkorb leeren|Zur Kasse|Freigeben", "fr" to "Vider la corbeille|Payer maintenant|Valider la commande",
            "es" to "Vaciar papelera|Realizar pedido|Tramitar pedido", "pt" to "Esvaziar lixeira|Fechar pedido|Finalizar compra", "it" to "Svuota cestino|Procedi all'acquisto|Paga ora",
            "nl" to "Prullenbak legen|Bestelling plaatsen|Nu betalen", "pl" to "Opróżnij kosz|Złóż zamówienie|Zapłać teraz", "sv" to "Töm papperskorgen|Slutför köp", "da" to "Tøm papirkurv|Gennemfør køb",
            "nb" to "Tøm papirkurv|Fullfør kjøp", "tr" to "Ödeme yap|Ödemeyi tamamla|ÖDEMEYİ TAMAMLA|SATIN AL|Şimdi al|Hemen al|Çöp kutusunu boşalt", "ru" to "Оформить заказ|Очистить корзину|Перевести деньги",
            "uk" to "Оформити замовлення|Очистити кошик", "ja" to "注文を確定する|ゴミ箱を空にする", "ko" to "결제하기|휴지통 비우기", "zh" to "去结算|清空回收站|立即购买", "ar" to "اشتري الآن|إتمام الشراء",
            "hi" to "ऑर्डर दें|अभी खरीदें", "id" to "Bayar sekarang|Kosongkan sampah", "vi" to "Thanh toán ngay|Bán|Dọn sạch thùng rác"))
            for (name in names.split('|')) assertTrue("$language $name", asks(name, tongue = Tongue(listOf(language))))
        for (name in listOf("Jetzt zahlen", "Ödeme yap", "Papierkorb leeren", "去结算")) assertTrue(name, asks(name, pack = "com.android.chrome"))
        for (name in listOf("Bạn bè", "Ban đêm")) assertFalse(name, asks(name, tongue = Tongue(listOf("vi"))))
    }

    @Test fun `names that only move around stay quick in their own language`() {
        val held = Verbs.quiet().flatMap { (language, names) -> names.filter { it != "cài đặt" && asks(it, tongue = Tongue(listOf(language, "en"))) }.map { "$language $it" } }
        assertTrue(held.toString(), held.isEmpty())
    }

    @Test fun `on the home screen an app opens in any language`() {
        val greek = Tongue(listOf("en", "el"))
        for (pack in listOf("com.google.android.apps.nexuslauncher", "com.sec.android.app.launcher", "com.android.launcher3", "com.miui.home"))
            for (name in listOf("Clock", "Chrome", "Ρολόι")) assertFalse(name, asks(name, pack = pack, tongue = greek))
        assertTrue(asks("Κάτι", pack = "com.sec.android.app.launcher", tongue = greek, act = "hold"))
        assertTrue(asks("Uninstall", pack = "com.sec.android.app.launcher", tongue = greek))
    }

    @Test fun `calls in other apps`() {
        for (name in listOf("Audio call", "Start call", "Join call", "WhatsApp call", "Join", "Redial", "Start a video chat", "Join meeting", "Group call", "Call back", "Answer"))
            assertTrue(name, asks(name, pack = "com.whatsapp"))
        for (name in listOf("0412 345 678, Mobile", "+61 412 345 678", "Phone, (07) 3333 4444", "Office 1 800 555 0100", "1300 655 506, Phone", "1800 555 010", "Priya 5551234567", "12 34 56 78"))
            assertTrue(name, asks(name, Kind.ROW))
        for (name in listOf("Missed call", "Last call", "2026-12-27", "27.12.2026", "10:30 - 11:45", "1.234.567 views", "1 234 567 views", "$1 234 567", "Ticket 48291376", "Season 2024-2025", "Room 4021", "Quiz answer"))
            assertFalse(name, asks(name, Kind.ROW))
        assertFalse(asks("Answer", pack = "example.quiz"))
        for (name in listOf("Video", "Audio", "Voice", "Voice chat")) {
            assertTrue(name, asks(name, pack = "org.telegram.messenger"))
            assertFalse(name, asks(name, pack = "example.player"))
        }
    }

    @Test fun `a quick reply is a message`() {
        for (name in listOf("OK", "Yes", "Sounds good", "Thanks!", "On my way", "Answer", "Klingt gut", "👍")) {
            assertTrue(name, asks(name, pack = "com.android.systemui"))
            assertTrue(name, asks(name, pack = "com.google.android.apps.messaging", rows = listOf(Row(9, Kind.AREA, "Text message"))))
            assertTrue(name, asks(name, Kind.ROW, "com.google.android.apps.messaging", rows = listOf(Row(9, Kind.AREA, "Text message"))))
        }
        for (name in listOf("See you soon", "See you soon!", "See you then!", "See you tomorrow", "See ya", "Show me", "No", "No, thanks", "No thanks", "Not now", "Later", "Stop", "Nein", "Non", "Nej", "Нет", "いいえ", "Später")) {
            assertTrue(name, asks(name, pack = "com.android.systemui"))
            assertTrue(name, asks(name, pack = "com.google.android.apps.messaging", rows = listOf(Row(9, Kind.AREA, "Text message"))))
        }
        // The answers of a question that the phone itself asks.
        assertFalse(asks("No", pack = "com.android.systemui", dialog = listOf("Turn on Wi-Fi?")))
        assertFalse(asks("No thanks", pack = "example.app"))
        for (name in listOf("Expand", "Collapse", "Dismiss", "Back", "Decline", "Notification settings", "Show less", "View all", "See more", "Show 3 more notifications"))
            assertFalse(name, asks(name, pack = "com.android.systemui"))
        assertFalse(asks("Messages, Priya, Are you coming on Friday?, 5 min ago", Kind.ROW, "com.android.systemui"))
        for (name in listOf("Attach", "Emoji", "Camera", "Search in chat", "Show more", "Back", "Copy"))
            assertFalse(name, asks(name, pack = "com.google.android.apps.messaging", rows = listOf(Row(9, Kind.AREA, "Text message"))))
        // No message box: only looking around.
        assertFalse(asks("Priya", Kind.ROW, "com.google.android.apps.messaging", rows = listOf(Row(9, Kind.FIELD, "Search messages"))))
    }

    @Test fun `a refusal can be the text of a suggested reply`() {
        val shade = "com.android.systemui"
        val reply = Row(2, Kind.BUTTON, "Reply", code = "reply_icon_action")
        for (name in listOf("NO", "LATER", "No thanks", "OK", "Home", "Nein", "Peru")) {
            assertTrue(name, asks(name, pack = shade, rows = listOf(reply)))
            assertTrue(name, asks(name, pack = shade, rows = listOf(reply.copy(code = "action0", label = "REPLY, Reply"))))
        }
        assertFalse(asks("Later", pack = "example.app", rows = listOf(reply)))
        assertNull(question("Collapse", pack = shade, code = "expand_button", rows = listOf(reply)))
    }

    @Test fun `beside a longer text an unknown button may send it`() {
        val text = Row(9, Kind.AREA, "Tell us what you think", "It is great")
        for (name in listOf("Go for it", "Fire away", "Fertig damit")) {
            assertTrue(name, asks(name, rows = listOf(text)))
            assertTrue(name, asks(name, rows = listOf(Row(9, Kind.FIELD, "", "It is great"))))
            assertNull(name, question(name, rows = listOf(text.copy(value = ""))))
            assertNull(name, question(name, rows = listOf(Row(9, Kind.FIELD, "Title", "Lunch"))))
        }
        for (name in listOf("Bold", "Undo", "Attach", "Back", "Select all")) assertFalse(name, asks(name, rows = listOf(text)))
    }

    @Test fun `local checkout headings keep the next step behind a question`() {
        val es = Tongue(listOf("es"))
        assertFalse(asks("Continuar", tongue = es, title = "Bienvenida"))
        assertTrue(asks("Continuar", tongue = es, title = "Pago"))
        assertTrue(asks("Continuer", tongue = Tongue(listOf("fr")), title = "Paiement"))
    }

    @Test fun `prices in local currencies are still buy buttons`() {
        for (label in listOf("19,99 zł", "₺39,99", "25 PLN", "١٩٫٩٩ €", "CHF 19.90")) assertTrue(label, asks(label))
        assertFalse(asks("19 reviews"))
    }

    @Test fun `translated search buttons keep the check for text picked up from the screen`() {
        for ((language, label) in listOf("en" to "Search", "ja" to "検索", "zh" to "搜索", "ru" to "Поиск")) {
            val rows = listOf(Row(2, Kind.FIELD, label, "Mia"), Row(3, Kind.TEXT, "Mia"))
            val locale = Tongue(listOf(language))
            assertNull(label, question(label, tongue = locale, rows = rows, spoken = "Mia"))
            assertNotNull(label, question(label, tongue = locale, rows = rows, spoken = "search here"))
        }
    }

    @Test fun `a checkbox of unknown state makes no promise about direction`() {
        val ask = question("Location", Kind.CHECKBOX)
        assertTrue(ask, ask != null && "Turn on" !in ask && "Turn off" !in ask)
    }

    @Test fun `next on a page about money needs a yes in every known language`() {
        for (name in listOf("Weiter", "Continuer", "Continuar", "Avanti", "Doorgaan", "Dalej", "Fortsätt", "Næste", "Neste", "Devam", "Продолжить", "Далі", "次へ", "다음", "继续", "التالي", "आगे", "Lanjutkan", "Tiếp tục")) {
            assertTrue(name, asks(name, title = "Google Pay"))
            assertFalse(name, asks(name, title = "Welcome"))
        }
        assertTrue(asks("OK", dialog = listOf("Voulez-vous rejoindre l'appel ?")))
    }

    @Test fun `who receives a share is asked about`() {
        val chooser = "com.android.intentresolver"
        for (label in listOf("Messages", "Photos", "No", "Copy", "Cancel")) {
            assertNotNull(label, question(label, Kind.ROW, chooser, code = "item"))
            assertNull(label, question(label, Kind.ROW, "example.app", code = "item"))
        }
        assertNull(question("Copy text", Kind.ROW, chooser, code = "copy"))
        assertTrue(asks("Priya's Galaxy S24", pack = "com.android.intentresolver"))
        assertTrue(asks("Messages", Kind.ROW, "android").not())
        assertTrue(asks("Priya's Galaxy S24", pack = "com.google.android.gms", title = "Quick Share"))
        assertFalse(asks("Cancel", pack = "com.google.android.gms", title = "Quick Share"))
        assertFalse(asks("Next", pack = "com.google.android.gms", title = "Google Account"))
    }

    @Test fun `clear can remove something`() {
        assertTrue(asks("Clear", pack = "example.notes"))
        assertFalse(asks("clear", pack = "com.google.android.calculator"))
        assertFalse(asks("Clear", rows = listOf(Row(9, Kind.FIELD, "Search", "lofi"))))
    }

    @Test fun `a network, a device or somebody can be called like a button that declines`() {
        val tongue = Tongue(listOf("en"), refuses = listOf("Cancel", "No"), leads = listOf("Connected devices", "Battery", "System"), devices = listOf("Connected devices"))
        fun asks(name: String, title: String, kind: Kind = Kind.ROW, pack: String = "com.android.settings", dialog: List<String>? = null, vararg more: Row) =
            Gate.risk(Step("do" to "click", "id" to 1), Phone(listOf(Row(1, kind, name)) + more, "Settings", pack, tongue).apply { this.title = title; this.dialog = dialog }, spoken = "what is in this list?") != null
        for (name in listOf("Cancel", "No", "Later", "Back", "Close", "Help")) {
            for (title in listOf("Internet", "Connected devices", "Sound")) {
                assertTrue("$title $name", asks(name, title))
                assertFalse("$title $name", asks(name, title, Kind.BUTTON))
                assertFalse("$title $name", asks(name, title, dialog = listOf("Connect to HomeWifi?", name)))
            }
            for (pack in listOf("com.google.android.dialer", "com.google.android.contacts", "com.android.systemui")) assertTrue("$pack $name", asks(name, "", pack = pack))
        }
        // A headset named "Battery" on the page that lists devices, and a network beside the first page on a tablet.
        for (name in listOf("Battery", "Battery, 80%", "System, Connected")) assertTrue(name, asks(name, "Connected devices"))
        assertFalse(asks("Battery, 85%", "Settings"))
        assertFalse(asks("Connected devices, Bluetooth, pairing", "Settings"))
        assertTrue(asks("Battery, Open network", "Settings", more = arrayOf(Row(2, Kind.ROW, "Battery, 85%"))))
    }

    @Test fun `a network named like a page of the settings is no page`() {
        val tongue = Tongue(listOf("en"), leads = listOf("Network & internet", "Battery", "Display", "System", "About phone", "Android version"))
        fun asks(name: String, title: String) = Gate.risk(Step("do" to "click", "id" to 1), Phone(listOf(Row(1, Kind.ROW, name)), "Settings", "com.android.settings", tongue).apply { this.title = title }) != null
        for (title in listOf("Internet", "Wi-Fi", "Saved networks", "Pair new device", "Users"))
            for (name in listOf("Battery, Wifi signal full., Open network", "Display, Saved", "System")) assertTrue("$title $name", asks(name, title))
        for ((title, name) in listOf("Settings" to "Battery, 85%", "" to "Display, Dark theme, font size", "About phone" to "Android version, 16")) assertFalse("$title $name", asks(name, title))
    }
}

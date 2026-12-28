package terp.core

/**
 * The phone's own languages for the approval rules, with the words Android itself uses in them.
 * [Gate] knows what a button does in the languages of [known]. In any other it asks before a press it does not understand.
 */
class Tongue(languages: List<String> = listOf("en"), refuses: Collection<String> = emptyList(),
             safe: Collection<String> = emptyList(), grave: Collection<String> = emptyList(), leads: Collection<String> = emptyList(),
             devices: Collection<String> = emptyList()) {
    /** "fi" for "fi-FI", the first choice first. */
    val languages = languages.map { it.trim().lowercase().substringBefore('-').substringBefore('_') }.filter { it.isNotEmpty() }
    /** An app may show any of the phone's languages, so one that is not known is enough. */
    val unfamiliar = this.languages.isEmpty() || this.languages.any { it !in known }

    private fun folded(words: Collection<String>) = words.map(Gate::plain).filter { it.isNotEmpty() }.toSet()
    /** Send, Delete, Call: never without a yes. They win over the other two. */
    val grave = folded(grave)
    val refuses = folded(refuses) - this.grave
    val safe = folded(safe) - this.grave
    /** What the phone's settings call their own pages. */
    val leads = folded(leads) - this.grave
    /** Those of them that list devices nearby. A headset there can have any name. */
    val devices = folded(devices)
    private val inside = if (this.grave.isEmpty()) null else
        Regex("""(?<![\p{L}\p{N}])(?:""" + this.grave.joinToString("|") { Regex.escape(it) } + """)(?![\p{L}\p{N}])""")

    /** In a language the rules know, only the whole name counts: "Share" is a button, "Share price" is a heading. */
    fun serious(name: String) = name in grave || unfamiliar && inside?.containsMatchIn(name) == true

    companion object {
        val known = setOf("en", "de", "fr", "es", "pt", "it", "nl", "pl", "sv", "da", "nb", "no", "nn", "tr", "ru", "uk",
            "ja", "ko", "zh", "ar", "hi", "id", "in", "vi")
        private val scripts = setOf(Character.UnicodeScript.LATIN, Character.UnicodeScript.CYRILLIC, Character.UnicodeScript.HAN,
            Character.UnicodeScript.HIRAGANA, Character.UnicodeScript.KATAKANA, Character.UnicodeScript.HANGUL,
            Character.UnicodeScript.ARABIC, Character.UnicodeScript.DEVANAGARI, Character.UnicodeScript.COMMON,
            Character.UnicodeScript.INHERITED)

        val ENGLISH = Tongue()

        /** Greek, Hebrew, Thai and others: no known language is written like this, whatever the phone is set to. */
        fun strange(name: String) = name.codePoints().anyMatch { Character.isLetter(it) && Character.UnicodeScript.of(it) !in scripts }
    }
}

/** More names for what needs a yes, by the word: one tap, and it is sent, bought, gone or ringing. */
internal object Verbs {
    private fun any(vararg words: String): Regex = Regex("""(?<![\p{L}\p{N}])(?:""" +
        words.flatMap { it.split('|') }.map(Gate::plain).distinct().sortedByDescending { it.length }.joinToString("|") { Regex.escape(it) } +
        """)(?![\p{L}\p{N}])""")

    private val spaced = any(
        // Calls, and other gaps in the languages that Gate already knows.
        "videoanruf|sprachanruf|anruf starten|anruf annehmen|bestätigen|jetzt kaufen|zurückrufen|rückruf",
        "appel vidéo|appel vocal|appel audio|rejoindre l'appel|décrocher|confirmer|passer commande|commander maintenant|valider la commande",
        "videollamada|llamada de voz|llamada de audio|contestar|confirmar|pedir ahora|unirse a la llamada",
        "chamada de voz|chamada de vídeo|videochamada|ligação de voz|ligação de vídeo|atender|partilhar|postar|pedir agora",
        "videochiamata|chiamata vocale|chiamata audio|conferma|ordina ora",
        "bellen|videogesprek|spraakoproep|video-oproep|opnemen|stuur|beantwoorden|antwoorden|bevestigen|publiceren|installeer|koop",
        "zadzwoń|dzwoń|połączenie głosowe|połączenie wideo|rozmowa wideo|odbierz|odpowiedz|potwierdź|zainstaluj|opublikuj|usuń|zamów",
        "ring upp|röstsamtal|videosamtal|svara|dela med|publicera|bekräfta|godkänn|ta emot samtal|installera",
        "ring op|ring til|taleopkald|videoopkald|besvar|svar på|udgiv|del med|bekræft|godkend|tillad|installer|log af|bestil|betal|fjern|afinstaller",
        "ring opp|taleanrop|videoanrop|besvar|publiser|del med|bekreft|godkjenn|tillat|installer|logg av|bestill|betal|fjern|avinstaller|avslutt abonnement",
        "sesli arama|görüntülü arama|hemen ara|şimdi ara|geri ara|aramayı yanıtla|yanıtla|cevapla|onayla|sipariş ver|siparişi tamamla|oturumu kapat|satın al|yükle",
        "позвонить|перезвонить|набрать номер|аудиозвонок|видеозвонок|голосовой вызов|видеовызов|принять вызов|ответить|подтвердить|" +
            "оформить заказ|сделать заказ|убрать|выйти|переслать",
        "зателефонувати|подзвонити|передзвонити|набрати номер|аудіовиклик|відеовиклик|прийняти виклик|відповісти|підтвердити|" +
            "оформити замовлення|замовити|купити|оплатити|сплатити|вилучити|поділитися|надати доступ|опублікувати|установити|встановити|" +
            "дозволити|вийти|переслати",
        "panggil|telepon|telepon balik|hubungi|panggilan video|panggilan suara|jawab|balas|bagikan|instal|pasang|konfirmasi|pesan sekarang|" +
            "buat pesanan|izinkan|keluar|kirim|publikasikan|bayar sekarang",
        "gọi|gọi điện|gọi lại|gọi video|gọi thoại|trả lời|chia sẻ|xác nhận|đặt hàng|đăng xuất|xoá|gỡ cài đặt|chuyển tiếp",
        "कॉल|कॉल करें|वीडियो कॉल|वॉइस कॉल|जवाब दें|उत्तर दें|मिटाएं|मिटाएँ|मिटा दें|भुगतान करें|पे करें|ऑर्डर करें|शेयर करें|साझा करें|पोस्ट करें|" +
            "प्रकाशित करें|इंस्टॉल करें|अनुमति दें|साइन आउट करें|लॉग आउट करें|पुष्टि करें",
        "مكالمة فيديو|مكالمة صوتية|مكالمة|اتصل|الرد|رد|تأكيد|تأكيد الطلب|إتمام الطلب|اطلب الآن|مشاركة|موافقة|قبول",
        // Languages that Gate does not know well. An app may use one on a phone set to another.
        "lähetä|poista|osta|osta nyt|maksa|tilaa|tilaa nyt|soita|jaa|julkaise|asenna|salli|hyväksy|vahvista|kirjaudu ulos|videopuhelu|äänipuhelu|vastaa",
        "odeslat|poslat|odešli|smazat|vymazat|odstranit|odebrat|koupit|zaplatit|objednat|zavolat|volat|videohovor|hlasový hovor|sdílet|zveřejnit|" +
            "publikovat|nainstalovat|instalovat|povolit|potvrdit|odhlásit|odhlásit se|odpovědět|přijmout hovor",
        "odoslať|poslať|odstrániť|vymazať|zmazať|kúpiť|zaplatiť|objednať|zavolať|volať|videohovor|hlasový hovor|zdieľať|zverejniť|uverejniť|" +
            "inštalovať|nainštalovať|povoliť|potvrdiť|odhlásiť|odhlásiť sa|odpovedať",
        "küldés|elküldés|küld|törlés|eltávolítás|vásárlás|megvásárlás|megveszem|vétel|fizetés|fizetek|megrendelés|megrendelem|rendelés leadása|" +
            "hívás|felhívás|hívás indítása|videohívás|hanghívás|megosztás|közzététel|telepítés|engedélyezés|megerősítés|kijelentkezés|válasz|elfogadás",
        "trimite|trimiteți|trimitere|șterge|ștergeți|ștergere|elimină|eliminați|cumpără|cumpărați|plătește|plătiți|comandă|comandați|" +
            "apelează|apelați|apel video|apel vocal|distribuie|distribuiți|publică|publicați|postează|instalează|instalați|permite|permiteți|" +
            "confirmă|confirmați|deconectare|deconectează|răspunde|răspundeți",
        "αποστολή|στείλε|στείλτε|διαγραφή|κατάργηση|αγορά|αγόρασε|αγοράστε|πληρωμή|πληρώστε|παραγγελία|κλήση|κάλεσε|κλήση βίντεο|βιντεοκλήση|" +
            "φωνητική κλήση|κοινοποίηση|κοινή χρήση|δημοσίευση|εγκατάσταση|να επιτρέπεται|επιτρέπεται|επιβεβαίωση|αποσύνδεση|έξοδος|απάντηση|αποδοχή",
        "pošalji|izbriši|obriši|ukloni|kupi|kupi odmah|plati|naruči|nazovi|pozovi|poziv|videopoziv|video poziv|glasovni poziv|podijeli|podeli|" +
            "objavi|instaliraj|dopusti|dozvoli|potvrdi|odjava|odjavi se|odgovori|prihvati",
        "pošlji|odstrani|kupite|plačaj|naroči|pokliči|klic|videoklic|glasovni klic|deli z drugimi|namesti|dovoli|odjavi|sprejmi",
        "изпращане|изпрати|изтриване|изтрий|премахване|премахни|купуване|купи|купете|плащане|плати|поръчай|поръчка|обаждане|обади се|видеообаждане|" +
            "споделяне|сподели|публикуване|публикувай|инсталиране|инсталирай|разрешаване|потвърждаване|потвърди|изход|отговор|отговори|приемане",
        "пошаљи|избриши|обриши|уклони|наручи|позови|видео позив|гласовни позив|подели|објави|инсталирај|дозволи|потврди|одјави ме|одјава|прихвати",
        "saada|kustuta|eemalda|telli|helista|videokõne|häälkõne|jaga|postita|avalda|installi|luba|kinnita|logi välja|vasta",
        "sūtīt|nosūtīt|dzēst|noņemt|pirkt|maksāt|pasūtīt|zvanīt|videozvans|balss zvans|kopīgot|publicēt|instalēt|atļaut|apstiprināt|izrakstīties|atbildēt",
        "siųsti|ištrinti|pašalinti|pirkti|mokėti|užsakyti|skambinti|vaizdo skambutis|balso skambutis|bendrinti|skelbti|paskelbti|įdiegti|leisti|" +
            "patvirtinti|atsijungti|atsakyti",
        "envia|suprimeix|esborra|compra|comanda|truca|trucar|videotrucada|trucada de veu|comparteix|instal·la|tanca la sessió|respon",
        "שליחה|שלח|שלחי|מחיקה|מחק|הסרה|הסר|קנייה|קנה|לרכישה|רכישה|תשלום|לתשלום|שלם|הזמנה|הזמן|התקשר|חיוג|חייג|שיחה|שיחת וידאו|שיתוף|שתף|" +
            "פרסום|פרסם|התקנה|התקן|אישור|אשר|יציאה|התנתק|השב|תשובה|מענה|אפשר",
        "ارسال|پاک کردن|خرید|پرداخت|سفارش|ثبت سفارش|تماس|تماس تصویری|اشتراک گذاری|اشتراک‌گذاری|هم‌رسانی|انتشار|نصب|اجازه دادن|تأیید|تایید|خروج|پاسخ|پذیرفتن",
        "بھیجیں|حذف کریں|خریدیں|ادائیگی کریں|کال کریں|اشتراک کریں|انسٹال کریں|اجازت دیں|جواب دیں",
        "hantar|padam|alih keluar|buang|kongsi|siarkan|benarkan|sahkan|log keluar|panggilan",
        "ipadala|magpadala|isend|i-send|i-delete|tanggalin|alisin|burahin|bumili|bilhin|magbayad|mag-order|tawagan|tumawag|ibahagi|i-share|i-post|" +
            "i-publish|i-install|payagan|kumpirmahin|mag-sign out|mag-log out|sagutin|tumugon",
    )

    // Without their accents these are everyday words: “esta” is “this” in Spanish.
    private val accented = Regex("""(?<![\p{L}\p{N}])(?:estä|gỡ|plată|sună)(?![\p{L}\p{N}])""")

    // Written without spaces, or with signs that fall away in the folded form.
    private val joined = Regex("ส่ง|ลบ|นำออก|ซื้อ|ชำระเงิน|จ่ายเงิน|สั่งซื้อ|โทร|รับสาย|แชร์|โพสต์|เผยแพร่|ติดตั้ง|อนุญาต|ยืนยัน|ออกจากระบบ|ตอบกลับ|" +
        "পাঠান|পাঠাও|মুছুন|মুছে|সরান|কিনুন|পেমেন্ট|অর্ডার|কল কর|শেয়ার|পোস্ট কর|ইনস্টল|অনুমতি দিন|নিশ্চিত কর|সাইন আউট|উত্তর দিন|" +
        "அனுப்பு|நீக்கு|அகற்று|வாங்கு|செலுத்து|ஆர்டர்|அழை|பகிர்|இடுகையிடு|வெளியிடு|நிறுவு|அனுமதி|உறுதிப்படுத்து|வெளியேறு|பதிலளி|" +
        "電話をかける|ビデオ通話|音声通話|通話に参加|応答|购买|呼叫|语音通话|视频通话|語音通話|視訊通話|打电话|接听|接聽|提交订单|提交訂單|确认订单|確認訂單|回覆|張貼|訂購|전화 걸기|답장")

    // One word that means a call or an order only where people speak that language.
    private val local = mapOf(
        "fr" to setOf("commander"), "nl" to setOf("bel", "deel"), "sv" to setOf("ring", "dela"), "da" to setOf("ring", "del"),
        "nb" to setOf("ring", "del", "svar"), "no" to setOf("ring", "del", "svar"), "nn" to setOf("ring", "del", "svar"),
        "ja" to setOf("電話", "通話"), "ko" to setOf("전화"), "zh" to setOf("通话", "通話", "电话", "電話", "提交")
    )

    // “Missed call” and “End call” start nothing.
    private val calls = Regex("""\b(?:start|join|place|make|return|answer|accept|resume|begin) (?:a |an |the |this |my )?(?:\w+ )?(?:calls?|meeting|huddle|video chat|conference)\b|""" +
        """\b(?:audio|group|conference|whatsapp|facetime|internet) call\b|^\W*(?:redial|join)\b|""" +
        """(?<!\b(?:missed|incoming|outgoing|recent|last|first|next|end|decline|reject|ignore|dismiss|declined|rejected|this|every|each|a|the|per|your|no) )\bcall\W*$""")

    /** [name] as the app wrote it, [folded] without accents and capitals. */
    fun serious(name: String, folded: String, tongue: Tongue) =
        calls.containsMatchIn(folded) || spaced.containsMatchIn(folded) || joined.containsMatchIn(name.lowercase()) || accented.containsMatchIn(name.lowercase()) ||
        tongue.serious(folded) || tongue.languages.any { local[it]?.contains(folded) == true } || Orders.serious(name, tongue.languages)

    // “Next” in the languages that Gate knows. It counts where the page is about money or something that cannot be undone.
    private val onward = any("fortfahren|fortsetzen|weiter|abschließen|continuer|suivant|terminer|finaliser|continuar|siguiente|finalizar|seguinte|próximo|continua|avanti|doorgaan|verder|volgende|" +
        "kontynuuj|dalej|fortsätt|nästa|fortsæt|næste|fortsett|neste|devam|devam et|ileri|sonraki|tamamla|bitir|продолжить|далее|продовжити|далі|متابعة|التالي|إنهاء|" +
        "जारी रखें|आगे|आगे बढ़ें|lanjutkan|lanjut|berikutnya|tiếp tục|tiếp theo")
    private val onwardJoined = Regex("続行|続ける|次へ|계속|다음|继续|繼續|下一步")
    fun goesOn(name: String, folded: String) = onward.containsMatchIn(folded) || onwardJoined.containsMatchIn(name)

    private val opens = Regex("""(?:open|show|view|see|hide|expand|collapse|jump to|scroll|zoom|navigate|go (?:back|home|up)) .{1,60}|""" +
        """(?:choose|pick|select|change) (?:a |the |your |start |end |due )?(?:dates?|time|day|month|year)""")
    private val names = setOf(
        "back|go back|go home|go up|navigate up|expand|collapse|close|cancel|dismiss|decline|reject|ignore|silence|hang up|end call|minimi[sz]e|maximi[sz]e|menu|main menu|navigation menu|more|" +
            "more options|options|overview|home|recents|recent|recent calls|favorites|favourites|contacts|keypad|dial ?pad|calls|call history|call log|" +
            "history|details|info|contact info|edit|settings|notification settings|help|about|filters?|sort|sort by|refresh|reload|mute|unmute|speaker|" +
            "keyboard|emojis?|emoji keyboard|stickers|gifs|attach|attach files?|attachments?|add attachment|camera|take photo|gallery|photos?|albums?|" +
            "files|documents|bold|italic|underline|strikethrough|text style|formatting|undo|redo|copy|copy text|copy link|cut|paste|select|select all|" +
            "star|unstar|pin|unpin|mark as (?:un)?read|snooze|play|pause|stop|previous|skip|full screen|new chat|new message|new conversation|start chat|" +
            "compose|new contact|add contact|create contact|create new contact|message|messages|chats|groups|channels|people|updates|profile|inbox|sent|" +
            "drafts|archived|all|all mail|starred|unread|cc|bcc|cc/bcc|add cc/bcc|text|email|search|find",
        "zurück|schließen|abbrechen|ablehnen|auflegen|menü|mehr|weitere optionen|kontakte|favoriten|letzte|anrufliste|wähltasten|wählfeld|ziffernblock|" +
            "einstellungen|bearbeiten|kamera|galerie|anhängen|kopieren|einfügen|alles auswählen|suchen|suche|stummschalten|lautsprecher",
        "retour|fermer|annuler|refuser|raccrocher|menu|plus|plus d'options|contacts|favoris|récents|clavier|paramètres|modifier|appareil photo|galerie|" +
            "joindre|copier|coller|tout sélectionner|rechercher|recherche|muet|haut-parleur",
        "atrás|volver|cerrar|cancelar|rechazar|colgar|menú|más|más opciones|contactos|favoritos|recientes|teclado|ajustes|configuración|editar|cámara|" +
            "galería|adjuntar|copiar|pegar|seleccionar todo|buscar|silenciar|altavoz",
        "voltar|fechar|recusar|mais|mais opções|contatos|contactos|recentes|teclado|configurações|definições|câmera|câmara|galeria|anexar|colar|" +
            "selecionar tudo|pesquisar|silenciar|alto-falante",
        "indietro|chiudi|annulla|rifiuta|riaggancia|altro|altre opzioni|contatti|preferiti|recenti|tastierino|impostazioni|modifica|fotocamera|galleria|" +
            "allega|copia|incolla|seleziona tutto|cerca|muto|vivavoce",
        "terug|sluiten|annuleren|weigeren|ophangen|meer|meer opties|contacten|favorieten|recent|toetsenblok|instellingen|bewerken|camera|galerij|" +
            "bijvoegen|kopiëren|plakken|alles selecteren|zoeken|dempen|luidspreker",
        "wstecz|zamknij|anuluj|odrzuć|rozłącz|więcej|więcej opcji|kontakty|ulubione|ostatnie|klawiatura|ustawienia|edytuj|aparat|galeria|załącz|kopiuj|" +
            "wklej|zaznacz wszystko|szukaj|wyszukaj|wycisz|głośnik",
        "tillbaka|stäng|avbryt|avvisa|lägg på|mer|fler alternativ|kontakter|favoriter|senaste|knappsats|inställningar|redigera|kamera|galleri|bifoga|" +
            "kopiera|klistra in|markera alla|sök|högtalare",
        "tilbage|luk|annuller|afvis|læg på|mere|flere muligheder|kontakter|favoritter|seneste|numerisk tastatur|indstillinger|rediger|vedhæft|kopiér|" +
            "indsæt|vælg alt|søg|højttaler",
        "tilbake|lukk|avbryt|avvis|legg på|mer|flere alternativer|favoritter|nylige|talltastatur|innstillinger|legg ved|kopier|lim inn|velg alt|søk|høyttaler",
        "geri|kapat|iptal|reddet|aramayı sonlandır|menü|diğer|diğer seçenekler|kişiler|favoriler|son aramalar|tuş takımı|ayarlar|düzenle|kamera|galeri|" +
            "ekle|kopyala|yapıştır|tümünü seç|ara|hoparlör",
        "назад|закрыть|отмена|отклонить|завершить вызов|меню|ещё|еще|другие параметры|контакты|избранное|недавние|клавиатура|настройки|изменить|камера|" +
            "галерея|прикрепить|копировать|вставить|выбрать все|поиск|динамик",
        "назад|закрити|скасувати|відхилити|завершити виклик|меню|більше|інші опції|контакти|вибране|останні|клавіатура|налаштування|редагувати|камера|" +
            "галерея|прикріпити|копіювати|вставити|вибрати все|пошук|динамік",
        "戻る|閉じる|キャンセル|拒否|通話を終了|メニュー|その他|その他のオプション|連絡先|お気に入り|履歴|最近|キーパッド|ダイヤルパッド|設定|編集|カメラ|ギャラリー|添付|" +
            "コピー|貼り付け|すべて選択|検索|ミュート|スピーカー|絵文字",
        "뒤로|닫기|취소|거절|통화 종료|메뉴|더보기|옵션 더보기|연락처|즐겨찾기|최근|최근 기록|키패드|설정|수정|카메라|갤러리|첨부|복사|붙여넣기|전체 선택|검색|음소거|스피커|이모티콘",
        "返回|关闭|關閉|取消|拒绝|拒絕|挂断|掛斷|菜单|選單|更多|更多选项|更多選項|联系人|通讯录|聯絡人|收藏|最近|拨号键盘|撥號鍵盤|设置|設定|编辑|編輯|相机|相機|图库|相簿|附件|" +
            "复制|複製|粘贴|貼上|全选|全選|搜索|搜尋|静音|靜音|扬声器|表情",
        "رجوع|إغلاق|إلغاء|رفض|إنهاء المكالمة|القائمة|المزيد|خيارات أخرى|جهات الاتصال|المفضلة|الأخيرة|لوحة المفاتيح|لوحة الاتصال|الإعدادات|تعديل|الكاميرا|" +
            "المعرض|إرفاق|نسخ|لصق|تحديد الكل|بحث|كتم الصوت|مكبر الصوت",
        "वापस|बंद करें|रद्द करें|अस्वीकार करें|कॉल काटें|मेन्यू|ज़्यादा|ज़्यादा विकल्प|संपर्क|पसंदीदा|हाल ही के|कीपैड|सेटिंग|बदलाव करें|कैमरा|गैलरी|अटैच करें|कॉपी करें|" +
            "चिपकाएं|सभी चुनें|खोजें|म्यूट करें|स्पीकर",
        "kembali|tutup|batal|tolak|akhiri panggilan|lainnya|opsi lainnya|kontak|favorit|terbaru|tombol angka|setelan|edit|kamera|galeri|lampirkan|salin|" +
            "tempel|pilih semua|cari|telusuri|bisukan|speaker",
        "quay lại|đóng|huỷ|hủy|từ chối|kết thúc cuộc gọi|thêm|tùy chọn khác|danh bạ|yêu thích|gần đây|bàn phím|cài đặt|chỉnh sửa|máy ảnh|thư viện|" +
            "đính kèm|sao chép|dán|chọn tất cả|tìm kiếm|tắt tiếng|loa",
        "haku|etsi|hae|takaisin|sulje|peru|valikko|lisää|asetukset|yhteystiedot|suosikit",
        "hledat|vyhledat|zpět|zavřít|zrušit|nabídka|více|nastavení|kontakty|oblíbené|hľadať|vyhľadať|späť|zavrieť|zrušiť|ponuka|viac|nastavenia|obľúbené",
        "keresés|vissza|bezárás|mégse|menü|továbbiak|beállítások|névjegyek|kedvencek|căutare|caută|înapoi|închide|anulează|meniu|mai multe|setări|persoane de contact",
        "αναζήτηση|πίσω|κλείσιμο|ακύρωση|μενού|περισσότερα|ρυθμίσεις|επαφές|αγαπημένα|търсене|назад|затваряне|отказ|меню|още|настройки|контакти|любими",
        "traži|pretraži|natrag|nazad|zatvori|odustani|otkaži|izbornik|meni|više|postavke|podešavanja|kontakti|išči|iskanje|zapri|prekliči|več|nastavitve|stiki",
        "тражи|претражи|затвори|откажи|мени|више|подешавања|otsi|otsing|tagasi|sule|tühista|menüü|rohkem|seaded|kontaktid|meklēt|atpakaļ|aizvērt|atcelt|izvēlne|vairāk|iestatījumi",
        "ieškoti|paieška|atgal|uždaryti|atšaukti|meniu|daugiau|nustatymai|kontaktai|cerca|enrere|tanca|cancel·la|més|configuració|contactes|preferits",
        "חיפוש|חזרה|הקודם|סגירה|סגור|ביטול|תפריט|עוד|אפשרויות נוספות|הגדרות|אנשי קשר|מועדפים|جستجو|بازگشت|بستن|لغو|منو|بیشتر|تنظیمات|مخاطبین|تلاش کریں|واپس|بند کریں",
        "ค้นหา|ย้อนกลับ|กลับ|ปิด|ยกเลิก|เมนู|เพิ่มเติม|การตั้งค่า|รายชื่อติดต่อ|kembali|tutup|batal|tetapan|kenalan|hanapin|bumalik|isara|kanselahin|higit pa|mga setting",
        "অনুসন্ধান|ফিরে যান|বন্ধ করুন|বাতিল করুন|মেনু|আরও|সেটিংস|পরিচিতি|தேடு|தேடல்|பின்செல்|மூடு|ரத்துசெய்|மெனு|மேலும்|அமைப்புகள்|தொடர்புகள்",
    )
    // The English ones are small patterns. The others are plain words.
    private val calm = Regex(names.first())
    private val calmAbroad = names.drop(1).flatMap { it.split('|') }.map(Gate::plain).toSet()
    // Whose words each line after the first holds.
    private val whose = listOf("de", "fr", "es", "pt", "it", "nl", "pl", "sv", "da", "nb no nn da", "tr", "ru", "uk", "ja", "ko", "zh", "ar", "hi", "id in",
        "vi", "fi", "cs sk", "hu ro", "el bg", "hr sr bs sl mk", "sr mk et lv", "lt ca", "he iw fa ur", "th ms fil tl", "bn ta")
    private val calmIn: Map<String, Set<String>> = names.drop(1).zip(whose)
        .flatMap { (words, languages) -> languages.split(' ').map { it to words.split('|').map(Gate::plain) } }
        .groupBy({ it.first }, { it.second }).mapValues { it.value.flatten().toSet() }

    // A page in one language, somebody's name or a kind of telephone number in another. Turkish “Ara” is Search and Call.
    private val people = setOf("home", "star", "edit", "skip", "dan", "cari", "geri", "sule", "luk", "hae", "haku", "mer", "meer", "ara", "peru", "loa",
        "them", "mas", "mais", "altro", "tanca", "meni", "mora")
    // Vietnamese “cài đặt” is Settings and Install.
    private val settle = Gate.plain("cài đặt")
    private val parts = Regex("""(?:open|show|view|see|hide|expand|collapse|go to) (.+)""")
    private val part = Regex("""(?:(?:the|all|more|less|full|your|new|older|earlier|other|\d{1,3})(?: |$))*(?:(?:notifications?|conversations?|messages?|threads?|images?|pictures?|""" +
        """profiles?|pages?|apps?|lists?|contacts|recents|favou?rites|call log|call history|panel|drawer|results?|replies|comments?|updates|settings|details|menu|navigation menu|keyboard|keypad|dial ?pad|options|history)(?: |$))*""")
    // What Android and chat apps offer as a finished answer under a message.
    private val replies = Regex("""(?:no|nope|no thanks?|no thank you|not now|not yet|(?:maybe |see you )?later|stop|help|home|keep|skip|cancel(?:led)?|see (?:you|ya|u)\b.*|show me.*|go (?:home|back)\b.*|""" +
        """nein|non|nao|nee|nie|nej|nei|ei|hayir|hayır|нет|ні|いいえ|いや|아니요|아니오|아니|不|不是|不了|لا|नहीं|tidak|khong|ne|οχι|לא|ไม่|spater|plus tard|mas tarde|luego|depois|mais tarde|""" +
        """piu tardi|dopo|pozniej|senare|senere|sonra|позже|пізніше|後で|あとで|나중에|稍后|以后|以後|لاحقا|बाद में|nanti|de sau)\W*""")
    fun reply(folded: String) = replies.matches(folded)

    /** “Hang up” is not a call, and “Contacts” is not one either where both words begin alike. Only the whole name, in the phone's own language. */
    fun quiet(folded: String, tongue: Tongue) = folded !in people && folded != settle && tongue.languages.any { calmIn[it]?.contains(folded) == true }

    /**
     * The same as [harmless] where one tap calls or sends: only names that cannot be a person, a telephone number or an answer,
     * and only in English and the phone's own languages. “Dan” is a friend, and only in Vietnamese the word for Paste.
     */
    fun page(folded: String, tongue: Tongue): Boolean {
        if (folded.count(Char::isDigit) > 3 || reply(folded)) return false
        val name = counts.replace(folded, " ").flat.trim(' ', '…', '.')
        if (name.isEmpty() || name in people) return false
        val rest = parts.matchEntire(name)?.groupValues?.get(1)
        return calm.matches(name) || rest != null && (calm.matches(rest) && rest !in people || part.matches(rest)) ||
            tongue.languages.any { calmIn[it]?.contains(name) == true } || name in tongue.safe || name in tongue.refuses
    }
    private val counts = Regex("""[\d.,()]+(?: (?:new|unread|notifications?|items?|missed))*""")

    /** For the test that none of these asks in its own language. */
    internal fun quiet(): Map<String, List<String>> = names.drop(1).zip(whose).flatMap { (words, languages) -> languages.split(' ').map { it to words.split('|') } }
        .groupBy({ it.first }, { it.second }).mapValues { it.value.flatten().distinct() }

    /** A name that only moves around in an app. For the places where everything else needs a yes. */
    fun harmless(folded: String, tongue: Tongue): Boolean {
        val name = counts.replace(folded, " ").flat.trim(' ', '…', '.')
        return name.isNotEmpty() && (calm.matches(name) || opens.matches(name) || name in calmAbroad || name in tongue.safe || name in tongue.refuses)
    }
}

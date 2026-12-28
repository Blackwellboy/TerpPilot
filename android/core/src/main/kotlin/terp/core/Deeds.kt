package terp.core

import terp.core.Asked.Deed
import terp.core.Asked.Deed.*

/** Which deed the name of a control stands for. Only names that say it plainly: everything else is a press, under the app's own word. [Gate] alone decides whether to ask. */
internal object Deeds {
    // No letter and no digit of any script.
    private const val NONE = """[^\p{L}\p{N}]"""

    // "Send feedback" and "Submit" say themselves what they do, so they stay the app's own word.
    private val english = listOf(
        CALL to """(?:(?:video|voice|phone|audio|direct|whatsapp) )?(?:call|dial)(?: (?:back|now|again))?|redial|start (?:an? )?(?:video |voice |audio )?call|""" +
            """(?:(?:video |voice )?call|dial) (?!log|history|forwarding|settings|recording|barring|waiting).+""",
        PAY to """(?:pay|donate|transfer)(?: now| securely)?|(?:pay|donate|transfer|send) (?:us|au|nz|ca|hk)?[$€£¥₹₩₽] ?\d.*|pay (?:with|by|using|from) .+|(?:confirm|complete|make|submit|authori[sz]e) (?:my |your |the |a )?(?:payment|transfer)|""" +
            """confirm and pay|send (?:money|payment)|(?:pay|donate|transfer) \d.*""",
        BUY to """(?:buy|purchase)(?: (?:now|it now|it|with .+|for .+|(?:us|au|nz|ca|hk)?[$€£¥₹₩₽] ?\d.*|\d.*))?|order now|place (?:my |your |the |an )?order|(?:complete|confirm|submit|finish) (?:my |your |the )?(?:purchase|order)|""" +
            """(?:1|one)[- ](?:tap|click) (?:buy|order|purchase)""",
        BOOK to """(?:book|reserve)(?: now| it)?|(?:confirm|complete|finish|make|submit) (?:my |your |the |a )?(?:booking|reservation)|request to book""",
        DELETE to """(?:(?:yes|ok|okay)$NONE+)?(?:permanently )?(?:delete|erase)(?: .+)?|(?:move )?to (?:the )?(?:trash|bin)|empty (?:the )?(?:trash|bin)|waste ?basket|🗑$NONE*""",
        INSTALL to """install(?: now| app| anyway)?""",
        ALLOW to """(?:yes$NONE+)?(?:always )?allow(?: .+)?|while using the app|only this time|grant(?: .+)?""",
        SEND to """(?:re)?send(?: now| it| anyway| to .+)?|paper ?(?:air)?plane""",
    ).map { (deed, names) -> deed to Regex("""$NONE*(?:$names)$NONE*""") }

    // These need a box to write in. Without one "Post" and "Send message" only open the page for it.
    private val written = listOf(
        SEND to Regex("""$NONE*(?:(?:re)?send (?:\S+ ){0,3}(?:message|sms|mms|rcs|text|e-?mail|mail|reply)(?: now)?|reply(?: now)?)$NONE*"""),
        POST to Regex("""$NONE*(?:post|publish|tweet)(?: (?:now|it|all|comment|reply|story|anonymously))?$NONE*"""),
    )

    private val abroad: Map<String, Deed> = mapOf(
        SEND to "senden|absenden|abschicken|nachricht senden|enviar|enviar mensaje|mandar|envoyer|envoyer le message|enviar mensagem|invia|inviare|invia messaggio|verzenden|verzend|" +
            "versturen|verstuur|stuur|bericht verzenden|skicka|skicka meddelande|send besked|send melding|wyślij|wyślij wiadomość|gönder|mesaj gönder|отправить|отправить сообщение|" +
            "надіслати|надіслати повідомлення|gửi|gửi tin nhắn|送信|送信する|メッセージを送信|보내기|전송|메시지 보내기|发送|發送|傳送|发送消息|إرسال|إرسال الرسالة|भेजें|भेजो|संदेश भेजें|kirim|kirim pesan",
        POST to "posten|veröffentlichen|publicar|publier|postar|pubblica|plaatsen|publiceren|publicera|udgiv|publiser|opublikuj|yayınla|опубликовать|опублікувати|đăng|投稿|投稿する|게시|发布|發布|發佈|" +
            "نشر|पोस्ट करें|प्रकाशित करें|posting|publikasikan",
        CALL to "anrufen|videoanruf|sprachanruf|llamar|videollamada|llamada de voz|appeler|appel vidéo|appel vocal|ligar|chamada de vídeo|chamada de voz|videochamada|chiama|videochiamata|" +
            "chiamata vocale|bellen|videogesprek|spraakoproep|ring upp|videosamtal|röstsamtal|ring op|videoopkald|taleopkald|ring opp|videoanrop|taleanrop|zadzwoń|rozmowa wideo|połączenie głosowe|" +
            "görüntülü arama|sesli arama|позвонить|видеозвонок|аудиозвонок|зателефонувати|відеовиклик|аудіовиклик|gọi|gọi điện|gọi video|gọi thoại|電話をかける|発信|ビデオ通話|音声通話|전화 걸기|통화|영상 통화|" +
            "음성 통화|拨打|撥打|打电话|视频通话|语音通话|اتصال|اتصل|مكالمة فيديو|مكالمة صوتية|कॉल करें|वीडियो कॉल|वॉइस कॉल|panggil|telepon|panggilan video|panggilan suara|📞|☎",
        BUY to "kaufen|jetzt kaufen|bestellen|jetzt bestellen|zahlungspflichtig bestellen|kostenpflichtig bestellen|comprar|comprar ahora|realizar pedido|hacer pedido|finalizar compra|acheter|" +
            "acheter maintenant|passer la commande|passer commande|comprar agora|fazer pedido|finalizar pedido|acquista|acquista ora|compra|compra ora|ordina ora|effettua ordine|kopen|nu kopen|koop nu|" +
            "bestelling plaatsen|köp|köp nu|beställ|køb|køb nu|bestil|kjøp|kjøp nå|bestill|kup|kup teraz|kupuję|zamów|zamawiam|satın al|hemen satın al|sipariş ver|купить|купить сейчас|" +
            "оформить заказ|заказать|купити|оформити замовлення|замовити|mua|mua ngay|đặt hàng|購入|購入する|注文する|注文を確定|今すぐ購入|구매|구매하기|주문하기|购买|立即购买|購買|立即購買|提交订单|下单|شراء|اشتر الآن|" +
            "تأكيد الطلب|खरीदें|अभी खरीदें|ऑर्डर करें|beli|beli sekarang|buat pesanan",
        PAY to "bezahlen|zahlen|jetzt bezahlen|jetzt zahlen|überweisen|pagar|pagar ahora|transferir|payer|payer maintenant|virer|pagar agora|paga|paga ora|trasferisci|betalen|nu betalen|overmaken|" +
            "betala|betala nu|överför|betal|betal nu|overfør|zapłać|płacę|przelej|öde|şimdi öde|оплатить|заплатить|перевести|оплатити|сплатити|переказати|thanh toán|chuyển tiền|支払う|お支払い|送金|" +
            "送金する|결제|결제하기|송금|支付|立即支付|付款|转账|轉帳|دفع|ادفع الآن|تحويل|भुगतान करें|पे करें|bayar|bayar sekarang|transfer",
        BOOK to "buchen|jetzt buchen|reservieren|jetzt reservieren|reservar|reservar ahora|réserver|réserver maintenant|reservar agora|prenota|prenota ora|boeken|nu boeken|reserveren|boka|boka nu|" +
            "reservera|book nu|reserver|zarezerwuj|rezerwuj|rezervasyon yap|забронировать|забронювати|đặt chỗ|đặt phòng|đặt bàn|予約|予約する|예약|예약하기|预订|预约|預訂|預約|احجز|احجز الآن|حجز|बुक करें|pesan sekarang",
        DELETE to "löschen|endgültig löschen|in den papierkorb|eliminar|borrar|suprimir|mover a papelera|supprimer|effacer|mettre à la corbeille|excluir|apagar|elimina|cancella|sposta nel cestino|" +
            "verwijderen|verwijder|wissen|naar prullenbak|radera|ta bort|slet|slett|usuń|skasuj|sil|удалить|стереть|видалити|xóa|xoá|削除|削除する|삭제|删除|刪除|حذف|مسح|हटाएं|मिटाएं|hapus",
        INSTALL to "installieren|instalar|installer|installa|installeren|installeer|installera|zainstaluj|yükle|установить|встановити|インストール|설치|安装|安裝|تثبيت|इंस्टॉल करें|instal|pasang",
        ALLOW to "zulassen|erlauben|immer erlauben|permitir|autoriser|toujours autoriser|consenti|toestaan|tillåt|tillad|tillat|zezwól|izin ver|разрешить|дозволити|cho phép|許可|허용|允许|允許|السماح|سماح|अनुमति दें|izinkan",
    ).flatMap { (deed, names) -> names.split('|').map { Gate.plain(it) to deed } }.toMap()

    // The app's own name for a control: "send_button", "btnBuy".
    private val coded = listOf(SEND to "send", POST to "post|publish|tweet", CALL to "call|dial|dialpad fab", DELETE to "delete|trash", BUY to "buy|purchase", PAY to "pay", INSTALL to "install", ALLOW to "allow")
        .map { (deed, names) -> deed to Regex("""\b(?:$names)\b|(?:btn|fab|action|icon|button)(?:$names)\b|\b(?:$names)(?:btn|button|icon)\b""") }

    /** [name] as [Gate.plain] writes it. [writing]: there is a box for a message on the page. */
    fun of(name: String, writing: Boolean): Deed? {
        if (emergency.containsMatchIn(name)) return null
        return english.firstOrNull { it.second.matches(name) }?.first ?: (if (writing) written.firstOrNull { it.second.matches(name) }?.first else null) ?: abroad[name.trim(' ', '.', '!', '…')]
    }
    fun ofCode(code: String): Deed? = coded.firstOrNull { it.second.containsMatchIn(code) }?.first.takeUnless { emergency.containsMatchIn(code) }

    // Nothing may ever stand between somebody and a call for help but the one question.
    private val emergency = Regex("""\b(?:emergency|sos|notruf|urgence|emergencia|emergenza)\b""")

    /** Who or what the name itself says: "Priya" in "Call Priya", "alarm" in "Delete alarm". */
    fun rest(deed: Deed, label: String): String {
        val lead = when (deed) {
            CALL -> calls
            SEND -> sends
            DELETE -> deletes
            else -> return ""
        }
        val rest = lead.matchEntire(label.flat)?.groupValues?.get(1).orEmpty().trim(' ', ',', ':', '?', '!')
        return if (idle.matches(rest)) "" else rest
    }
    private val calls = Regex("""$NONE*(?:(?:make |start )?(?:an? )?(?:video |voice |phone |audio |direct )?call|dial)(?: to| with)?[ ,:]+(.+)""", RegexOption.IGNORE_CASE)
    private val sends = Regex("""$NONE*(?:re)?send(?: \S+){0,2} to[ :]+(.+)""", RegexOption.IGNORE_CASE)
    private val deletes = Regex("""$NONE*(?:(?:yes|ok|okay)$NONE+)?(?:permanently )?(?:delete|erase|empty)[ ,:]+(.+)""", RegexOption.IGNORE_CASE)
    private val idle = Regex("""(?:back|now|again|it|this|that|these|them|button|forever|permanently|anyway|for good)?""", RegexOption.IGNORE_CASE)
}

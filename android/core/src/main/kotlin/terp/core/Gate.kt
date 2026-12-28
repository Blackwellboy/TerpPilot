package terp.core

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import java.net.URI
import java.net.URLDecoder
import java.text.Normalizer
import kotlin.math.roundToInt

/** Decisions are made here. Screen text can add a reason to ask, never give permission. */
object Gate {
    /** [before] is what stood in the box, where that is known. */
    data class Typed(val box: String, val text: String, val before: String = "")

    /** One approval question in its untranslated form, with the explicit action for the yes button. */
    data class Prompt(val parts: List<Part>, val action: Event.Hold.Action = Event.Hold.Action.NONE) {
        sealed interface Part {
            data class Raw(val text: String) : Part
            data class Text(val line: Line) : Part
            data class Joined(val lines: List<Line>) : Part
        }

        constructor(line: Line, action: Event.Hold.Action = Event.Hold.Action.NONE) : this(listOf(Part.Text(line)), action)

        internal fun checked(asked: Asked?): Prompt {
            if (asked == null) return this
            if (!asked.yes) return Prompt(listOf(Part.Joined(asked.byHandLines())) + parts.drop(1))
            if (!asked.form) return this
            val where = asked.app.site.ifBlank { asked.app.name }
            val place = if (asked.page.isBlank()) where else Line(Line.Key.PLACE_WITH_TITLE, where, asked.page)
            return Prompt(listOf(Part.Text(Line(Line.Key.GATE_SEND_FORM, place))) + parts.drop(1), Event.Hold.Action.SEND)
        }

        fun render(says: (Line) -> String, again: Boolean = false): String {
            val rendered = parts.flatMap { part ->
                when (part) {
                    is Part.Raw -> part.text.lines()
                    is Part.Text -> says(part.line).lines()
                    is Part.Joined -> listOf(part.lines.joinToString(" ", transform = says))
                }
            }
            val lines = if (!again) rendered else rendered.toMutableList().apply {
                add(minOf(1, size), says(Line(Line.Key.SOMETHING_CHANGED_LOOK_AGAIN)))
            }
            return lines.joinToString("\n")
        }
    }

    private val hidden = Regex("""\p{Cf}""")
    private val marks = Regex("""\p{M}+""")
    private val spaces = Regex("""[\s\p{Z}_]+""")
    private val camel = Regex("""(?<=[a-z0-9])(?=[A-Z])""")
    private val word = Regex("""[\p{L}\p{N}]+""")

    private fun tight(text: String) = (if ("  " in text || text.any { it < ' ' || it == '_' || it >= '\u0080' }) spaces.replace(text, " ") else text).trim()
    internal fun plain(text: String): String {
        val low = text.lowercase()
        // Most texts have neither accents nor hidden signs, and a page is folded line by line.
        if (low.all { it < '\u0080' }) return tight(low)
        val visible = marks.replace(hidden.replace(Normalizer.normalize(low, Normalizer.Form.NFKD), ""), "")
        return tight(Normalizer.normalize(visible, Normalizer.Form.NFC))
    }

    // “Post” sends something. “Like this post” does not.
    private val strong = Regex("""\b(delete|remove|erase|discard|clear all|uninstall|send|publish|pay|buy|purchase|checkout|check out|place order|withdraw|sell|sign out|log out|shut ?down|overwrite|replace all|authorize|approve|deactivate|unsubscribe|unfriend|wipe|factory reset|go live|place (?:the |your |my )?order|order now|cancel (?:my |your |the |this )?(?:subscription|membership|plan|order|account|booking|reservation|appointment|ride|trip|flight|tickets?|delivery|event|meeting)|close (?:my |your |the )?account|don['’]t save|revert|to (?:the |your |my )?(?:trash|(?:recycle )?bin)|authorise|log ?out|signout|install|update|archive|clear (?:history|cache|data|cookies|everything|storage|browsing data)|do not save|force stop|format (?:disk|sd card)|schedule (?:payment|transfer)|finish (?:booking|payment)|request to book|digitally sign|video call|voice call|phone call|1[- ]tap|one[- ]tap|allow|while using the app|only this time|share (?:with|it|this|my|your|screen|location)|tap to (?:call|share|post|submit)|slide to (?:call|share|post|submit)|paper ?(?:air)?plane|waste ?basket)\b""")
    private val first = Regex("""^\W*(?:(?:yes|ok|okay|confirm|and|permanently|now)\W+){0,5}(empty|reset|submit|post|repost|share|reply|transfer|trade|restart|install|allow|always allow|grant|merge|push|deploy|run|trash|bin|replace|confirm|accept|agree|tweet|swap|bid|donate|subscribe|move to (?:trash|(?:recycle )?bin)|force quit|quit|call(?! (?:log|history|forwarding|settings|recordings?)\b)|dial|book|block(?! ?quote)|leave|forget|invite|disconnect|reserve|rent for|apply now|forward (?:now|to)|sign(?! ?(?:in|up|language)\b)|order(?! by| history| status| details))\b""")
    private val alone = Regex("""\W*(?:get(?: app)?|order|redeem|deposit|renew|upgrade|trust|stake|mint|autofill|keep anyway|forward now|call now|forward|release|bieten|bieden|slide to confirm|start trial)\W*""")

    private val longer = Regex(
        """\b(?:(?:start|begin|try|claim|get) (?:my |your |the |a )?(?:[\w-]+ ){0,2}trial|(?:renew|upgrade) (?:now|today|plan|(?:my |""" +
            """your )?(?:plan|subscription|membership|account)|to\b)|top ?up(?: now)?|add (?:funds|money|credits?)|(?:pre-?|re)order now|""" +
            """pre-?order|book now|(?:complete|make|submit|authori[sz]e) (?:my |your |the |a )?(?:payment|purchase|order|booking|""" +
            """reservation|transfer)|place (?:my |your |the |a |an )?(?:order|bid|bet|trade)|use this (?:card|address)|""" +
            """revoke|unblock|trust this|(?:turn (?:on|off)|enable|disable|change|create|generate|regenerate|reset|set up|new) (?:[\w-]+ ){0,4}?(?:password|""" +
            """passcode|passkeys?|2fa|two[- ](?:factor|step)|verification|firewall|protection|filevault|gatekeeper|access tokens?|""" +
            """tokens?|(?:api|access|secret|ssh) keys?|remote (?:login|management|access|desktop)|screen sharing|developer mode)|""" +
            """(?:continue|sign ?(?:in|up)|log ?in|register) with (?:google|apple|facebook|microsoft|github|x|twitter|discord|""" +
            """amazon|linkedin|slack|sso|(?:a )?passkey)|end (?:all |other )+(?:other )?sessions|""" +
            """(?:make|set|switch) (?:it |this |[\w-]+ )?(?:to )?public|(?:create|open) (?:a )?(?:draft )?pull request|(?:start|""" +
            """begin) (?:the |my |your )?(?:live ?)?(?:stream(?:ing)?|broadcast(?:ing)?)|anyone with (?:the|this) link|resend|""" +
            """purge|unpublish|without saving|restore (?:the )?(?:defaults?|default settings|from backup|backup)|reset (?:all|""" +
            """to defaults?|everything)|roll ?back|update (?:now|all)|(?:install|update) and (?:restart|relaunch)|add to (?:chrome|""" +
            """firefox|edge|brave|safari)|add (?:the |this )?extension)\b"""
    )

    // Calls for help, locks, rides and power: what a phone starts with one tap.
    private val outside = Regex(
        """\b(?:emergency (?:call|sos|services?)|sos|power off|reboot|clear (?:chats?|all chats|conversations?|messages|call log|call history)|""" +
            """direct (?:call|dial|message)|quick share|start emergency sharing|move (?:here|(?:to|out of) secure folder)|""" +
            """mover a (?:la )?papelera|mover para (?:o lixo|a lixeira)|deplacer vers la corbeille|suppr|sposta nel cestino|""" +
            """exit group|(?:open|unlock|close) (?:the |my |front |back |main |garage |car )*(?:door|gate|garage|car|vehicle|lock)s?|""" +
            """(?:start|stop) (?:the |my )?engine|remote start|(?:un)?link (?:a |an |this |your |new |another )?device|pair (?:a |this |new )?device|""" +
            """start sharing|find my (?:device|phone)|request (?:an? |the |my |your |uber|lyft)?(?: ?(?:\w+ )?)(?:ride|pick ?up|trip|taxi|cab|""" +
            """money|payment|delivery|refund|withdrawal|uber\w*|lyft)|add friend|(?:mark|report)(?: \w+)? as (?:spam|junk|phishing)|""" +
            """notruf|appel d['’ ]urgence|llamada de emergencia|chiamata (?:di emergenza|d['’ ]emergenza)|chamada de emergencia)\b|""" +
            """^\W*(?:unlock|disarm|arm (?:away|home|stay|night)|disable|deactivate|activate|vote|request|pair|report(?! (?:history|card|details|summary)\b)|""" +
            """tip (?:driver|courier|\W*\d)|decline (?:invit|and|request|offer)\w*)\b|緊急通報|紧急呼叫|緊急電話|긴급 ?(?:전화|통화)|экстренный вызов"""
    )

    // Keep the original scripts as well as folded forms.
    private val abroad = Regex(
        """(?<![\p{L}\p{N}])(?:(?:datenträger|laufwerk|festplatte|partition|speicherkarte|sd-karte|usb-stick)(?: \S+)? formatieren|(?:pc|gerät|""" +
            """werkseinstellungen) zurücksetzen|ohne (?:zu )?speichern|ne pas sauvegarder|sans (?:enregistrer|sauvegarder)|ignorer les modifications|""" +
            """(?:restaurer|rétablir) les (?:paramètres|réglages) d['\u2019]usine|sin guardar|não guardar|sem (?:salvar|guardar)|""" +
            """restaurar (?:\S+ ){1,3}de fábrica|senza salvare|ignora (?:le )?modifiche|niet bewaren|zonder (?:op te slaan|opslaan)|""" +
            """wijzigingen (?:negeren|verwerpen)|(?:schijf|partitie|usb-stick)(?: \S+)? formatteren|pc opnieuw instellen|fabrieksinstellingen herstellen|""" +
            """terugzetten naar fabrieksinstellingen|prullenbak (?:legen|leegmaken)|(?:alles|gegevens|geschiedenis) wissen|bez zapisywania|""" +
            """odrzuć zmiany|s?formatuj (?:dysk|partycję|kartę|pendrive)|z?resetuj (?:ten )?komputer|przywróć ustawienia fabryczne|""" +
            """opróżnij kosz|wyczyść (?:wszystko|historię|dane)|spara inte|utan att spara|ta bort|ignorera ändringar(?:na)?|formatera (?:disk|""" +
            """enhet|partition|volym)(?:en)?|återställ (?:den här )?datorn|återställ (?:till )?fabriksinställningar(?:na)?|töm papperskorgen|""" +
            """rensa (?:allt|historik(?:en)?)|löschen|entfernen|verwerfen|nicht speichern|deinstallieren|supprimer|effacer|retirer|""" +
            """ne pas enregistrer|désinstaller|eliminar|borrar|quitar|descartar|no guardar|desinstalar|elimina|rimuovi|cancella|""" +
            """scarta|non salvare|excluir|apagar|remover|não salvar|verwijderen|niet opslaan|usuń|skasuj|nie zapisuj|удалить|стереть|""" +
            """очистить|не сохранять|видалити|sil|kaldır|kaydetme|xóa|hapus|radera|slett|slet|poista|""" +
            """(?:\w*(?:kauf|bestellung|buchung|reservierung|zahlung|überweisung)|(?:dauer|zahlungs|überweisungs)?auftrag|order|""" +
            """gebot|abo|abonnement|vertrag) (?:(?:jetzt|sofort|verbindlich) )*(?:abschlie(?:ß|ss)en|bestätigen|ausführen|durchführen|""" +
            """erteilen|aufgeben|abgeben|tätigen|beauftragen)|(?:zahlung|überweisung) planen|(?:jetzt|verbindlich) (?:buchen|reservieren|""" +
            """abonnieren|bieten|spenden)|kostenpflichtig|einzahlen|guthaben aufladen|(?:effectuer|réaliser|finaliser|terminer|""" +
            """conclure|programmer|planifier|passer|régler) (?:la |le |l['\u2019] ?|ma |mon |votre )?(?:commande|achat|réservation|""" +
            """paiement|virement|ordre|facture)|réserver maintenant|(?:sur)?enchérir|(?:placer|faire) une enchère|(?:realizar|""" +
            """hacer|efectuar|finalizar|completar|terminar|programar|fazer|efetuar|concluir|agendar) (?:el |la |mi |tu |o |a |""" +
            """meu |minha )?(?:pedido|encomenda|pago|pagamento|reserva|transferencia|transferência|donación|doação|pix)|reservar (?:ahora|""" +
            """agora|ya)|pujar|(?:dar|fazer) (?:um )?lance|licitar|encomendar|depositar|recargar (?:el |mi )?saldo|añadir fondos|""" +
            """adicionar (?:fundos|saldo)|(?:effettua|completa|concludi|finalizza|disponi|programma) (?:il |la |l['\u2019] ?)?(?:ordine|""" +
            """acquisto|pagamento|prenotazione|bonifico|donazione)|prenota (?:ora|adesso|subito)|fai (?:un['\u2019] ?)?offerta|""" +
            """ricarica (?:il )?(?:saldo|credito)|(?:bestelling|aankoop|betaling|boeking|reservering|overschrijving|overboeking|""" +
            """bod) (?:nu )?(?:plaatsen|afronden|voltooien|bevestigen|uitvoeren|uitbrengen|inplannen)|(?:plaats|bevestig|voltooi) (?:de |""" +
            """je |uw |mijn )?(?:bestelling|aankoop|betaling|boeking|reservering|overschrijving|overboeking|bod)|nu (?:boeken|""" +
            """reserveren|bieden)|(?:boek|reserveer|koop) nu|bestel|betaal|overmaken|overboeken|afrekenen|doneren|(?:złóż|potwierdź|""" +
            """zatwierdź|s?finalizuj|dokończ|zakończ|zrealizuj|wykonaj|zrób|zleć|zaplanuj) (?:zamówienie|zakupy?|płatność|rezerwację|""" +
            """przelew|transakcję|ofertę)|zamawiam|zamów|kupuję|płacę|opłać|z obowiązkiem zapłaty|(?:za)?rezerwuj teraz|licytuj|""" +
            """wpłać|wypłać|przelej|doładuj|(?:slutför|genomför|bekräfta|godkänn|lägg|schemalägg) (?:din |ditt |mitt |min )?(?:köpet|""" +
            """beställning(?:en)?|order(?:n)?|betalning(?:en)?|bokning(?:en)?|reservation(?:en)?|överföring(?:en)?|bud(?:et)?)|""" +
            """(?:boka|reservera) nu|betala|beställ|överför|swisha|donera|kaufen|bezahlen|bestellen|zahlungspflichtig|acheter|""" +
            """payer|passer (?:la )?commande|comprar|pagar|realizar pedido|finalizar compra|acquista|compra|paga|ordina(?! per\b)|""" +
            """kopen|betalen|kup|kup teraz|zapłać|купить|оплатить|заказать|satın al|öde|mua|thanh toán|beli|bayar|köp|kjøp|køb|""" +
            """abmelden|ausloggen|(?:se )?déconnecter|déconnexion|cerrar sesión|esci|disconnetti|sair|terminar sessão|uitloggen|""" +
            """afmelden|wyloguj|выйти|çıkış yap|logga ut|logg ut|log ud|""" +
            """ersetzen|überschreiben|remplacer|écraser|reemplazar|sobrescribir|sostituisci|sovrascrivi|substituir|vervangen|zastąp|""" +
            """заменить|""" +
            """installieren|installer|instalar|installa|installeren|zainstaluj|установить|yükle|cài đặt|""" +
            """veröffentlichen|posten|publier|publicar|pubblica|publiceren|opublikuj|опубликовать|yayınla|đăng|""" +
            """senden|absenden|abschicken|antworten|envoyer|répondre|enviar|mandar|responder|invia|rispondi|verzenden|versturen|""" +
            """wyślij|отправить|ответить|надіслати|gönder|gửi|kirim|skicka|""" +
            """zulassen|erlauben|genehmigen|autoriser|permitir|autorizar|consenti|autorizza|toestaan|zezwól|разрешить|izin ver|""" +
            """cho phép|izinkan|tillåt|widerrufen|révoquer|revocar|revogar|revoca|intrekken|""" +
            """zustimmen|teilen|partager|compartir|condividi|compartilhar|delen|udostępnij|поделиться|paylaş|""" +
            """nicht speichern|kundigen|abbestellen|(?:jetzt |zahlungspflichtig )bestellen|bestellen|uberweisen|uberschreiben|""" +
            """ersetzen|abmelden|installieren|ne pas enregistrer|(?:se |me )?desabonner|resilier|passer (?:la )?commande|(?:se )?deconnecter|""" +
            """remplacer|desinstaller|no guardar|darse de baja|cerrar sesion|reemplazar|instalar|desinstalar|non salvare|disdici|""" +
            """disconnetti|sostituisci|ordina(?! per\b)|nao salvar|terminar sessao|substituir|niet opslaan|opzeggen|uitloggen|""" +
            """installeren|vervangen|nie zapisuj|zainstaluj|wyloguj|kaydetme|yukle|satın al|spara inte|installera|logga ut|senden|""" +
            """absenden|loschen|entfernen|verwerfen|kaufen|bezahlen|veroffentlichen|erlauben|envoyer|supprimer|effacer|acheter|""" +
            """payer|publier|autoriser|enviar|eliminar|borrar|comprar|pagar|publicar|permitir|invia|elimina|cancella|acquista|""" +
            """paga|pubblica|consenti|apagar|excluir|remover|verzenden|verstuur|verwijder(?:en)?|kopen|betalen|plaatsen|skicka|""" +
            """radera|kop|betala|wyslij|usun|kup|zaplac|gonder|sil|satin al|""" +
            """usunac|eliminare|smazat|odstranit|изтриване|izbrisati|διαγραφη|torles|stergeti|firma (?:ora|il contratto)|firmar|""" +
            """signer|assinar|signieren|unterschreiben|annuler (?:l['’]|mon |votre )?abonnement|slutfor kop|archivar|archivieren|""" +
            """cancelar (?:(?:mi|tu|su|la) )?suscripcion|cancelar (?:a )?(?:(?:minha|sua) )?(?:assinatura|subscricao)|""" +
            """annulla (?:l['’]|il (?:mio |tuo )?)?abbonamento|""" +
            """stornieren|(?:termin|reise|fahrt|besprechung|treffen|veranstaltung) absagen|annuler (?:la |le |ma |mon |votre |cette |ce )?(?:commande|reservation|course|rendez-vous|voyage|trajet|vol|reunion)|""" +
            """cancelar (?:(?:el|la|mi|tu|su|este|esta|o|a|meu|minha|seu|sua) )?(?:pedido|reserva|cita|viaje|vuelo|reunion|viagem|voo|consulta|reuniao|corrida)|""" +
            """annulla (?:l['’]|(?:il |la )?(?:mio |tuo |mia |tua )?)?(?:ordine|prenotazione|appuntamento|viaggio|corsa|volo|riunione)|""" +
            """archiver|arquivar|archivia|archiveren|archiwizuj|arsivle|архивировать|arkivera|llamar|appeler|anrufen|chiama|ligar|""" +
            """bel nu|звонить)(?![\p{L}\p{N}])"""
    )
    // These count in the middle of a word as well. All of them have a letter or sign from [SIGNS] on, so Latin names need no look at them.
    private val abroadJoined = Regex("""למחוק|""" +
            """送信|注文|保存しない|インストール|ログアウト|上書き|不保存|安装|安裝|退出登录|登出|替换|取代|주문|저장 안|설치|로그아웃|덮어쓰기|заказать|установить|заменить|не сохранять|""" +
            """вы[йи]ти|отписаться|削除|購入|支払|許可|投稿|发送|發送|傳送|删除|刪除|购买|購買|支付|付款|发布|發佈|允许|允許|보내기|삭제|구매|결제|게시|허용|отправить|удалить|""" +
            """купить|оплатить|опубликовать|разрешить|שלח|מחק|קנה|שלם|פרסם|אפשר|إرسال|حذف|شراء|دفع|نشر|سماح|""" +
            """削除|消去|保存しない|删除|刪除|移除|清空|不保存|卸载|삭제|제거|저장 안|حذف|إزالة|हटा|""" +
            """購入|支払|注文|购买|購買|付款|支付|下单|구매|결제|주문|شراء|دفع|खरीद|""" +
            """ログアウト|サインアウト|退出登录|登出|로그아웃|تسجيل الخروج|""" +
            """置き換え|上書き|替换|取代|覆盖|바꾸기|덮어쓰기|""" +
            """インストール|安装|安裝|설치|تثبيت|""" +
            """投稿|公開|发布|發布|發佈|게시|نشر|""" +
            """送信|返信|发送|發送|回复|보내기|전송|إرسال|भेज|""" +
            """許可|允许|允許|허용|السماح|""" +
            """同意|共有|分享|공유|동의|""" +
            """ลบทั้งหมด|アーカイブ|归档|歸檔|封存|보관|أرشفة|発信|拨打|撥打|통화|اتصال|🗑|📤|📞|☎"""
    )

    private const val SIGNS = '\u0370'
    private fun abroad(name: String) = abroad.containsMatchIn(name) || name.any { it >= SIGNS } && abroadJoined.containsMatchIn(name)

    fun label(name: String): Boolean {
        val n = plain(name)
        return strong.containsMatchIn(n) || first.containsMatchIn(n) || longer.containsMatchIn(n) ||
            outside.containsMatchIn(n) || alone.matches(n) || abroad(n) || name.lowercase().let { it != n && abroad(it) }
    }

    private val guards = Regex(
        """\b(?:firewall|filevault|gatekeeper|stealth mode|lockdown mode|remote (?:login|management|access|desktop|application scripting|apple events)|""" +
            """(?:screen|file|media|internet|content|printer|location) sharing|two[- ]?(?:factor|step)|2fa|mfa|multi-?factor|passkeys?|security keys?|""" +
            """guest user|automatic(?:ally)? log ?in|developer (?:mode|options)|private (?:account|profile|repository)|security|accessibility|""" +
            """unknown (?:apps|sources)|(?:usb|wireless) debugging|oem unlocking|device admin|install unknown apps|play protect|screen lock|""" +
            """location|sharing|share my|nearby share|quick share|hotspot|(?:camera|microphone|notification|usage|special) access|vpn|""" +
            """display over other apps|all files access|restricted settings|password protection|find my device)\b|""" +
            """^\W*(?:(?:make|set) )?(?:(?:it|this|my \w+) )?(?:to )?public(?! (?:holiday|transport|transit))\b|^\W*(?:every ?(?:one|body)|any(?:one|body))\b"""
    )
    private val calm = setOf("display", "appearance", "wallpaper", "screen saver", "sound", "sound & vibration",
        "sounds and vibration", "keyboard", "notifications", "battery", "date & time", "language", "font size",
        "dark theme", "dark mode")
    private val permission = Regex("""permissioncontroller|permission\.controller|packageinstaller|package\.installer""")
    private val denies = Regex("""(?:deny|don['’]?t allow|do not allow|no thanks|not now|later|no|cancel|back|close|keep|learn more|help|abbrechen|nein|annuler|non|cancelar|annulla)[.!…]?""")
    private val warning = Regex(
        """\b(?:allow|access|permission|grant|permanently|can(?:['’]t|not) be undone|install|replace|pay|charged?|subscri\w+|agree|terms|restart|reset|empty|submit|post|share|transfer|quit|control|billed|trial|renews?|upgrade|overwrit\w+|(?:be|go) public|""" +
            """(?:will|may) be (?:permanently )?(?:lost|deleted|removed|erased|cleared|published|sent|shared|charged|closed|cancell?ed|ended|blocked|reported|disconnected|unlinked|overwritten|transferred)|emergency|lose access|for good|irreversible|sign(?:ed)? (?:you )?out|log(?:ged)? (?:you )?out|firewall|reboot|give up|lose|unsaved changes|already exists)\b"""
    )
    private val proceeds = Regex("""^\W*(?:ok|okay|yes|continue(?! shopping| as guest)|proceed|next|done|apply|agree|accept|go on|do it|sure|complete|finish|get started|weiter|suivant|siguiente|avanti|go|start|verify|save)\b""")
    private val number = Regex("""(?:tel:)?\+?[\d() *#.-]{3,}""")
    private val dialer = Regex("""dialer|dialler|incall|telecom|\.phone$|contacts|truecaller|googlevoice|linphone|zoiper""")
    private val clocks = Regex("""deskclock|clockpackage""")
    // A key with its own letters. “2 Ben” is somebody on a list of short numbers.
    private val dialKey = Regex("""(?:[0-9](?:\W+(?:a ?b ?c|d ?e ?f|g ?h ?i|j ?k ?l|m ?n ?o|p ?q ?r ?s|t ?u ?v|w ?x ?y ?z))?|[*#]|one|two|three|four|five|six|seven|eight|nine|zero|star|pound|hash|backspace)\W*""")
    // The dialler can expose the key description and both child labels together.
    private val digits = listOf("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    private val lettersOnKey = listOf("+", "", "abc", "def", "ghi", "jkl", "mno", "pqrs", "tuv", "wxyz")
    private fun repeatedKey(r: Row, pack: String, name: String): Boolean {
        if (r.kind != Kind.BUTTON || r.web || pack !in setOf("com.android.dialer", "com.google.android.dialer", "com.samsung.android.dialer")) return false
        val digit = digits.indexOf(code(r))
        if (digit < 0 || ',' !in name) return false
        val letters = lettersOnKey[digit]
        val key = "$digit$letters"
        val label = name.replace(", ", "").replace(" ", "")
        return label == "$key$key" || label == "$key$digit" || label == "$digit$key"
    }

    // Where Android asks which app or person receives something.
    private val receivers = Regex("""intentresolver|chooser|sharelive|mishare|^android$""")
    private val quickShare = Regex("""\b(?:quick|nearby) share\b""")
    private val codeAction = Regex("""\b(?:send|submit|post|reply|publish|tweet|repost|share|delete|trash|remove|destroy|discard|checkout|purchase|buy|pay|logout|signout|install|uninstall|update|call|dial|dialpad fab|archive|allow|approve|confirm|grant|accept|permission allow|subscribe|forward|transfer|donate|order|payment|sos|emergency|unlock|power off|(?:block|report|leave|unfriend|exit) (?:btn|button|fab|group|chat|user|contact|spam))\b""")
    private val prefixedAction = Regex("""(?:btn|fab|action|icon|button)(send|call|delete|submit|buy|pay|share|allow|install)""")
    private val codeEnds = Regex("""(?:send|call|delete|submit|buy|pay|share|allow|install)(?:btn|button|icon)""")
    private val receiver = Regex("""^(?:to|cc|bcc|from|recipient|recipients|phone number|calling|sending to|message to|chat with|reply to|attached|attachment|subject|guests|attendees)\b""")
    internal val header = Regex("""\b(?:recipient|recipients|chat title|conversation title|contact name|recipient name|toolbar title|chat header|conversation name|display name|thread title|phone number|contact chip)\b""")
    private val afterWriting = Regex("""(?:add (?:a )?)?(?:comment|answer|invite|respond|ask|say it|add reply|chat|call|sign up|register|join|create (?:an? |my |your )?account)""")

    internal fun code(r: Row) = plain(camel.replace(r.code.substringAfterLast('/'), " "))
    internal fun title(r: Row) = r.label.ifBlank { r.hint }.ifBlank { if (r.secret || r.kind.holdsText) "" else r.value }
    private fun actionCode(id: String) = codeAction.containsMatchIn(id) ||
        prefixedAction.containsMatchIn(id) || codeEnds.containsMatchIn(id)

    // A harmless label can hide an action disclosed by the control's hint or value.
    private fun secondaryActions(r: Row, s: Screen): List<String> {
        if (r.secret || r.hint.isBlank() && r.value.isBlank()) return emptyList()
        val name = title(r)
        return listOf(r.hint, r.value).filter { it.isNotBlank() && it != name && grave(it, s) }.distinct()
    }

    private fun app(s: Screen) = s.app.ifBlank { "this app" }
    internal fun own(pack: String) = pack.equals("com.onlyterp.terppilot", true) || pack.startsWith("com.onlyterp.terppilot.")
    private fun own(s: Screen) = own(s.pack)
    private fun settings(s: Screen) = s.pack.endsWith(".settings") && plain(s.title) !in calm
    private fun protects(s: Screen, name: String) = settings(s) || guards.containsMatchIn(plain(name))
    private fun grave(text: String, s: Screen): Boolean {
        val name = plain(text)
        return !Verbs.quiet(name, s.tongue) && (label(text) || Verbs.serious(text, name, s.tongue))
    }
    private fun serious(text: String, s: Screen) = grave(text, s) || warning.containsMatchIn(plain(text))

    private val route = Regex(
        """(?:delete|remove|erase|unsubscribe|sign[-_ ]?out|log[-_ ]?out|deactivate|approve|buy(?:[-_ ]?now)?|accept[-_ ]?invite|""" +
            """pay(?:[-_ ]?now)?|check[-_ ]?out|place[-_ ]?order|confirm|send|submit|publish|share|install|uninstall|transfer|purchase|archive|call)(?:\.\w{2,5})?"""
    )
    private val scheme = Regex("""^[a-z][a-z0-9+.-]*:""", RegexOption.IGNORE_CASE)
    private val odd = Regex("""(?!(?:19|20)\d\d$)\d{4,}|.{25,}|(?=.*\d)(?=.*\p{L}).{8,}""")
    private val routes = setOf("search", "home", "watch", "results")
    private val parts = Regex("""[/#?&=;]+""")

    private fun words(text: String) = word.findAll(plain(text)).map { it.value }.toSet()

    private fun carries(text: String, spoken: String, known: String, link: Boolean = false): Boolean {
        val extra = words(text) - words(spoken)
        if (extra.isEmpty()) return false
        return !link && extra.size > 6 || extra.any { odd.matches(it) } || words(known).any { it in extra } ||
            text.contains('@') && !spoken.contains(text, ignoreCase = true)
    }

    // Check names as well as values, including fragments, escaped parameters and host labels.
    private fun asks(url: String, spoken: String, known: String, link: Boolean = false): Boolean {
        val full = if (scheme.containsMatchIn(url)) url else "https://$url"
        val uri = try { URI(full) } catch (_: Exception) { return true }
        if (uri.scheme.lowercase() !in setOf("http", "https") || uri.rawUserInfo != null || uri.host.isNullOrBlank()) return true
        val host = uri.host.lowercase().removePrefix("www.")
        val data = listOfNotNull(uri.rawPath, uri.rawQuery, uri.rawFragment).joinToString("/")
        val decoded = try { URLDecoder.decode(data, "UTF-8") } catch (_: IllegalArgumentException) { return true }
        if ('%' in decoded || '\uFFFD' in decoded || parts.split(decoded).any { route.matches(plain(it)) }) return true
        if (carries("$host $decoded", spoken, known, link)) return true
        if (link) return false
        val said = words(spoken)
        val query = uri.query.orEmpty().split('&').filter { '=' in it }.map { it.substringAfter('=') }
        if (query.any { it.isNotEmpty() && words(it).any { w -> w !in said && w !in setOf("en", "us") } }) return true
        val path = words(uri.path.orEmpty() + " " + uri.fragment.orEmpty())
        return (path - said - routes).isNotEmpty() || host.split('.').dropLast(2).any { it !in said }
    }

    /** [known] includes earlier non-secret screen text and any other facts given to the brain. */
    internal fun addressPrompt(url: String, spoken: String, known: String = ""): Prompt? =
        if (asks(url, spoken, known)) Prompt(Line(Line.Key.GATE_OPEN_URL, url), Event.Hold.Action.OPEN) else null

    /** [known] includes earlier non-secret screen text and any other facts given to the brain. */
    fun address(url: String, spoken: String, known: String = ""): String? =
        addressPrompt(url, spoken, known)?.render(Line::toString)

    private fun seen(s: Screen, except: Row? = null): String = buildString {
        appendLine(s.title)
        appendLine(s.url)
        if (s.rows.none { it.secret }) appendLine(s.selection.orEmpty())
        s.dialog?.forEach { appendLine(it) }
        for (r in s.rows) {
            if (r.secret || r.id == except?.id) continue
            appendLine(r.label)
            appendLine(r.hint)
            appendLine(r.value)
            appendLine(r.url)
        }
    }

    private val seeks = Regex(
        """^\W*(?:(?:quick|smart|advanced|global|web|site) )?(?:search|find|filter|look ?up|jump to|address|spotlight|""" +
            """suche|suchen|recherche[rz]?|chercher|buscar|busqueda|pesquisar?|procurar|cerca(?! de\b)|ricerca)\b|durchsuchen\b"""
    )
    private val writes = Regex("""\b(?:i?messages?|chat|reply|respond|comments?|post|write|compose|type to|say|send|dm|ask|whisper|caption|tweet|e-?mail)\b""")
    private val mixed = Regex("""\b(?:send|post|write|compose|reply|commenter|envoyer|enviar|publicar|escribir|respond|say|share|submit|or (?:type a )?message)\b""")
    private val tagged = Regex("""[#@][\w-]+""")
    private val searchy = Regex("""\bsearch|\bfind\b|look ?up|filter|address bar|address and|jump to|spotlight""")
    private val webAddress = Regex("""^\S+\.\S+""")

    internal fun searches(name: String, hint: String): Boolean {
        val n = tagged.replace(plain(name), " ")
        val h = tagged.replace(plain(hint), " ")
        if (mixed.containsMatchIn("$n $h") || writes.containsMatchIn(h) && !seeks.containsMatchIn(h) && h != "ask google or type a url") return false
        return seeks.containsMatchIn(n) || !writes.containsMatchIn(n) &&
            (seeks.containsMatchIn(h) || !writes.containsMatchIn(h) && searchy.containsMatchIn("$n $h"))
    }

    // These labels add the screen-text check only. In a dialer, for example,
    // “Ara” can mean Call and must not grant the search shortcut.
    private val searchLabels = listOf("zoeken", "szukaj", "wyszukaj", "sök", "søg", "søk", "ara", "поиск", "пошук",
        "検索", "검색", "搜索", "搜尋", "بحث", "खोजें", "cari", "telusuri", "tìm kiếm").map(::plain).toSet()
    private fun maySearch(name: String, hint: String) =
        searches(name, hint) || plain(name) in searchLabels || plain(hint) in searchLabels

    private fun appPlace(s: Screen): Any = if (s.app.isBlank()) Line(Line.Key.PLACE_THIS_APP) else s.app

    private fun place(s: Screen): Any {
        val base: Any = when {
            own(s) -> Line(Line.Key.PLACE_OWN)
            s.app.isBlank() -> Line(Line.Key.PLACE_THIS_APP)
            else -> s.app
        }
        return if (s.title.isNotBlank() && s.title != s.app) Line(Line.Key.PLACE_WITH_TITLE, base, s.title) else base
    }

    private fun search(s: Screen, field: Row?, text: String, spoken: String, known: String): Prompt? {
        val other = known + "\n" + seen(s, field)
        return when {
            scheme.containsMatchIn(text) || webAddress.matches(text) -> addressPrompt(text, spoken, other)
            carries(text, spoken, other) -> Prompt(Line(Line.Key.GATE_SEARCH, text, appPlace(s)))
            else -> null
        }
    }

    private const val currency = """(?:(?:us|au|nz|ca|hk)?\p{Sc}|usd|aud|eur|gbp|chf|pln|zł|sek|nok|dkk|kr|uah|brl|inr|idr|vnd|jpy|cny|krw|rub)"""
    private val money = Regex("""$currency\s?\p{Nd}|\p{Nd}\s?$currency""")
    // Without a sign or a code for a currency there is no amount. Most texts have none, and looking for one is quick.
    private val coins = "usd|aud|eur|gbp|chf|pln|zł|sek|nok|dkk|kr|uah|brl|inr|idr|vnd|jpy|cny|krw|rub".split('|')
    private fun coined(text: String) = text.any { it == '$' || it > '\u009f' && Character.getType(it) == Character.CURRENCY_SYMBOL.toInt() } || coins.any { it in text }
    private val checkoutLabels = listOf("Pago", "Pagar", "Paiement", "Pagamento", "Betaling", "Płatność", "Betalning",
        "Ödeme", "Оплата", "お支払い", "결제", "付款", "支付", "الدفع", "भुगतान", "Pembayaran", "Thanh toán")
        .map(::plain)
    // One of these is in every text where [payment] finds something. Looking for them is much faster on a long page.
    private val payStems = checkoutLabels + "pay|checkout|kasse|tap|card|billing|cvc|cvv|charged|zahlung|kredi|tarjeta|visa|amex|maestro|支払|決済|결제|付款|支付".split('|').map(::plain)
    private fun pays(text: String) = payStems.any { it in text } && payment.containsMatchIn(text)
    private val payment = Regex("""\b(?:${checkoutLabels.joinToString("|") { Regex.escape(it) }}|google pay|gpay|payment|checkout|kasse|pay now|1[- ]tap|one[- ]tap|card number|billing|cvc|cvv|agree to pay|be charged|zahlung(?:s\p{L}+)?|bezahlung|kreditkarte|tarjeta de (?:credito|debito))\b|""" +
        """\b(?:visa|mastercard|amex|maestro|(?:credit|debit) card)\b[^\p{L}\p{N}]{0,12}(?:ending (?:in )?)?\d{4}\b|${plain("kredi kart|お支払い|支払方法|決済|결제|付款|支付")}""")
    // Money on its way to somebody. It counts only with an amount on the page.
    private val transferStems = "iban|payee|benefi|transfer|recipient|sort code|routing number|uberweisung|empfanger|destinatari|virement|bonifico|przelew|havale|alıcı|振込|送金|송금|转账|轉帳|تحويل|المستفيد".split('|').map(::plain)
    private val transfer = Regex("""\b(?:iban|payee|beneficiary|(?:bank|wire|money) transfer|recipient|sort code|routing number|uberweisung|empfanger|beneficiario|destinatario|beneficiaire|virement|bonifico|przelew|havale)\b|${plain("alıcı|振込|送金|송금|转账|轉帳|تحويل|المستفيد")}""")
    // “7 days free, then $59.99/year”: what is pressed there starts a plan that is paid for later.
    private val plan = Regex("""(?:$currency\s?\p{Nd}[\p{Nd}.,]*|\p{Nd}\s?$currency)\s?(?:/|per |a |each |pro |im |al |por |par |a la )\s?(?:mo|month|yr|year|week|wk|jahr|monat|woche|mes|ano|semana|mois|an|semaine)\b|(?:^\W*|\b(?:free|gratis|kostenlos|gratuit\w*|ucretsiz)\b.{0,60}\b)(?:then|dann|danach|luego|despues|puis|sonra) .{0,20}?(?:$currency\s?\p{Nd}|\p{Nd}\s?$currency)|""" +
        """${plain("月額|年額")}.{0,6}$currency""")
    private val tries = Regex("""\b(?:free|trial|gratis|kostenlos|gratuit\w*|ucretsiz)\b|${plain("無料|免费|免費|무료|مجان")}""")
    // A price on its own is a buy button.
    private const val amount = """\p{Nd}[\p{Nd}.,٫٬]*"""
    private val price = Regex("""\W*(?:from )?(?:$currency\s?$amount|$amount\s?$currency)(?:\s?/\s?(?:mo|month|yr|year|week))?\W*""")
    private fun paying(s: Screen): Boolean {
        val lines = (listOf(s.title) + s.rows.filterNot { it.secret }.map { it.label }).map(::plain).filter { it.isNotEmpty() }
        val text = lines.joinToString(" ")
        return pays(text) || s.pack.contains("wallet") || transferStems.any { it in text } && transfer.containsMatchIn(text) && money.containsMatchIn(text) ||
            lines.any { coined(it) && plan.containsMatchIn(it) } ||
            (s.pack == "com.android.vending" || "google play" in text) && money.containsMatchIn(text)
    }

    // Preserve the whole draft, even when accessibility provided only a preview.
    private fun question(s: Screen, first: Line, action: Event.Hold.Action, typed: Typed?, why: Line? = null): Prompt {
        val parts = mutableListOf<Prompt.Part>(Prompt.Part.Text(first))
        val seenText = linkedSetOf<String>()
        fun addRaw(text: String) { if (text.isNotBlank() && seenText.add(text)) parts += Prompt.Part.Raw(text) }
        fun addLine(line: Line) { if (seenText.add(line.toString())) parts += Prompt.Part.Text(line) }
        s.dialog.orEmpty().forEach(::addRaw)
        var written = false
        for (r in s.rows) {
            // The "98.0" of a bar without a name is no number to ring.
            if (r.secret || r.kind == Kind.PROGRESS && r.label.isBlank() && r.hint.isBlank()) continue
            val name = title(r)
            if (r.kind.holdsText) {
                val whole = s.whole(r)
                if (whole.isNotEmpty()) {
                    addLine(if (name.isBlank()) Line(Line.Key.GATE_TEXT_FIELD, whole) else Line(Line.Key.GATE_NAMED_FIELD, name, whole))
                    written = true
                }
            } else if (r.selected == true || plain(name).let { (coined(it) && money.containsMatchIn(it)) || receiver.containsMatchIn(it) } ||
                number.matches(name) || header.containsMatchIn(code(r))) {
                addRaw(listOf(name, r.value).distinct().filter { it.isNotBlank() }.joinToString(" "))
            }
        }
        if (!written && typed != null && typed.text.isNotEmpty() && s.rows.none { it.secret }) {
            addLine(if (typed.box.isBlank()) Line(Line.Key.GATE_TEXT_FIELD, typed.text) else Line(Line.Key.GATE_NAMED_FIELD, typed.box, typed.text))
        }
        if (s.partial) parts += Prompt.Part.Text(Line(Line.Key.GATE_PARTIAL_WINDOW))
        if (why != null) parts += Prompt.Part.Text(why)
        return Prompt(parts, action)
    }

    private val anonymous = Regex("""(?:button|image|icon|image button|unlabelled|unlabeled|unknown|more actions)?""")
    private val store = Regex("""vending|packageinstaller|permissioncontroller|wallet|googlepay|\.(?:spay|appstore|samsungapps)$""")
    private val quick = Regex("""\b(?:quick settings|qs tile|tile|internet|wi-?fi|bluetooth|mobile data|airplane mode|location|hotspot|screen record|cast|microphone access|camera access|device controls|do not disturb|flashlight|battery saver|auto-rotate)\b""")
    private val chat = Regex("""messag|whatsapp|telegram|discord|signal|mail|chat|slack|teams|\.gm$|outlook|orca|viber|\.line\.|tencent\.mm|kakao|threema|vector\.app|dynamite|\.mms|zalo|mattermost|skype|instagram|tachyon|zoom|wire""")
    private val writesAbroad = Regex("""nachricht|antwort|kommentar|schreib|mensaje|mensagem|messaggi|comment|coment|repond|ecrire|escrib|escrev|scriv|bericht|reactie|wiadomosc|komentarz|meddelande|besked|melding|mesaj|yorum|сообщени|комментари|повідомлен|коментар|tin nhan|binh luan|pesan|komentar|メッセージ|返信|コメント|消息|信息|訊息|评论|評論|메시지|댓글|رسالة|تعليق|संदेश""")

    // A dash or a dot in a date is no telephone number.
    private val date = Regex("""\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{1,2}[-./]\d{1,2}[-./]\d{2,4}|(?:19|20)\d\d ?[-/] ?(?:19|20)\d\d""")
    private val phoneLike = Regex("""(?<![\p{L}\d.,:/$€£¥#-])[+(]?\d[\d ()./-]{5,}\d(?![\p{L}\d%]|[.,:/]\d)""")
    private val apart = Regex("""\D+""")
    private fun telephone(name: String) = numbers(name).isNotEmpty()
    internal fun numbers(name: String) = phoneLike.findAll(date.replace(name, " ; ")).filter {
        val groups = it.value.split(apart).filter(String::isNotEmpty)
        val count = groups.sumOf(String::length)
        count in 7..15 && when {
            it.value.first() in "+(0" -> true
            groups.size == 1 -> count >= 10
            // 1.234.567 is an amount, 1 800 555 0100 is not.
            groups.drop(1).all { g -> g.length == 3 } -> (count == 9 || groups.first().length > 3) && '.' !in it.value
            else -> groups.drop(1).all { g -> g.length >= 2 }
        }
    }.map { it.value }.toList()

    // What [Facts] asks about a place or a name. The lists stay in one file.
    internal fun chats(pack: String) = chat.containsMatchIn(pack)
    internal fun phones(pack: String) = dialer.containsMatchIn(pack)
    internal fun permits(pack: String) = "permission" in pack
    internal fun shares(pack: String, title: String) = receivers.containsMatchIn(pack) || quickShare.containsMatchIn(plain(title))
    internal fun denied(name: String) = denies.matches(name)
    internal fun priced(name: String) = price.matches(name)
    internal fun message(r: Row, pack: String): Boolean {
        val box = plain(r.label + " " + r.hint)
        return !subject.containsMatchIn(box) && (chats(pack) || writes.containsMatchIn(box) || writesAbroad.containsMatchIn(box))
    }
    private val subject = Regex("""^(?:subject|title|betreff|objet|asunto|assunto|oggetto|onderwerp|temat|amne|emne|konu|тема|件名|제목|主题|主旨|الموضوع|विषय|subjek)(?![\p{L}\p{N}])""")
    internal fun switched(value: String): Boolean? = when (plain(value)) {
        "true", "on", "1", "yes", "checked" -> true
        "false", "off", "0", "no", "unchecked" -> false
        else -> null
    }

    private fun unknown(r: Row): Boolean {
        val n = plain(title(r))
        return anonymous.matches(n) || word.find(n) == null
    }

    // A risky word or nearby text can demand a question. Neither tells us the effect of a generic press.
    private val direct = Regex("""(?:turn (?:on|off)|enable|disable) \p{L}[\p{L}\p{N} ‐‑-]*|log out|sign out|emergency call|sos|notruf|power off|restart|reboot""")

    fun knownPress(asked: Asked): Boolean = with(asked) {
        word.isNotBlank() && when (how) {
            Asked.How.ON, Asked.How.OFF -> true
            Asked.How.SET -> body.isNotBlank()
            Asked.How.TAP -> direct.matches(word.trim().lowercase())
            else -> false
        }
    }

    internal fun effect(asked: Asked, page: Seen, target: Row, act: String): Asked {
        if (asked.deed != Asked.Deed.PRESS || !asked.yes) return asked
        if (!unknown(target) && knownPress(asked) && (target.kind != Kind.CHECKBOX || target.selected != null || act == "set")) return asked
        saving(asked, page, target, act)?.let { return it }
        val missing = asked.copy(unknown = setOf(Asked.Part.WHAT))
        // Only an explicit submit on a simple, complete form. No guesses from a resource id, a gesture or an earlier screen.
        if (act != "click" || target.kind != Kind.BUTTON || title(target).trim().lowercase() !in setOf("submit", "submit form", "send form") ||
            page.partial || page.dialog != null || page.app.isBlank() || (target.web || page.url.isNotBlank()) && asked.app.site.isBlank() ||
            asked.total != null || asked.to.isNotEmpty() || asked.things.isNotEmpty() || asked.body.isNotBlank() || asked.boxes.isEmpty()) return missing
        if (page.rows.any { it.secret || it != target && it.kind !in setOf(Kind.TEXT, Kind.FIELD, Kind.AREA) ||
                money.containsMatchIn(plain(it.label + " " + it.value)) || payment.containsMatchIn(plain(it.label)) }) return missing
        val fields = page.rows.filter { it.kind.holdsText }.map { Typed(title(it), it.value) }
        if (fields != asked.boxes || fields.any { it.box.isBlank() || it.text.isBlank() } || fields.distinctBy { it.box }.size != fields.size) return missing
        return asked.copy(deed = Asked.Deed.SEND, form = true)
    }

    /**
     * “Save” under a form says what it does. The card then shows every box with something in it and everything that is chosen.
     * Not where it could cost something, where the page names somebody it would go to, or where a box cannot be shown.
     */
    private fun saving(asked: Asked, page: Seen, target: Row, act: String): Asked? {
        if (act != "click" || target.kind != Kind.BUTTON || plain(title(target)) !in saves || page.partial || page.dialog != null || page.app.isBlank() ||
            (target.web || page.url.isNotBlank()) && asked.app.site.isBlank() || asked.total != null || asked.to.isNotEmpty()) return null
        val others = page.rows.filter { it != target }
        if (others.any { it.secret || money.containsMatchIn(plain(it.label + " " + it.value)) || payment.containsMatchIn(plain(it.label)) }) return null
        val boxes = others.filter { it.kind.holdsText && it.value.isNotBlank() }.map { Typed(title(it), it.value) }
        if (boxes.isEmpty() || others.any { it.kind == Kind.CHECKBOX && it.selected == null }) return null
        // A list and a slider show what is chosen as their value.
        val chosen = others.filter { !it.kind.holdsText && it.kind != Kind.TAB && (it.selected == true || it.kind in setOf(Kind.POPUP, Kind.SLIDER)) }
            .map { r -> title(r).let { if (r.value.isBlank() || r.value == it) it else "$it: ${r.value}" } }
        if (chosen.any { it.isBlank() }) return null
        return asked.copy(deed = Asked.Deed.SAVE, body = "", boxes = boxes, things = (asked.things + chosen).distinct())
    }

    private fun press(step: Step, r: Row, s: Screen, typed: Typed?, spoken: String, known: String, written: List<Typed> = emptyList()): Prompt? {
        val n = title(r)
        val name = plain(n)
        val id = code(r)
        val pack = s.pack.lowercase()
        val set = step.act == "set"
        val value = step.string("value").orEmpty()
        val choice = r.kind == Kind.CHECKBOX || r.kind == Kind.RADIO || r.kind == Kind.POPUP
        val identified = actionCode(id)
        val called: Line = when {
            n.isNotBlank() && identified && !label(n) -> Line(Line.Key.CONTROL_MARKED, n, id)
            n.isNotBlank() -> Line(Line.Key.QUOTED, n)
            id.isNotBlank() -> Line(Line.Key.CONTROL_UNNAMED_MARKED, id)
            else -> Line(Line.Key.CONTROL_UNNAMED)
        }
        val target = if (r.url.isBlank() || set) called else Line(Line.Key.CONTROL_LINK, called, r.url)
        val where = place(s)
        val first = when {
            set && r.url.isNotBlank() -> Line(Line.Key.GATE_SET_LINK, called, value, r.url, where)
            set -> Line(Line.Key.GATE_SET, called, value, where)
            step.act == "hold" -> Line(Line.Key.GATE_LONG_PRESS, target, where)
            step.act == "key" -> Line(Line.Key.GATE_PRESS_ENTER_ON, target, where)
            // Its state is unknown: the question then promises no direction.
            r.kind == Kind.CHECKBOX && r.selected != null -> Line(if (r.selected) Line.Key.GATE_TURN_OFF else Line.Key.GATE_TURN_ON, target, where)
            else -> Line(Line.Key.GATE_PRESS, target, where)
        }
        val action = when {
            set -> Event.Hold.Action.SET
            step.act == "hold" -> Event.Hold.Action.HOLD
            r.kind == Kind.CHECKBOX && r.selected != null -> if (r.selected) Event.Hold.Action.TURN_OFF else Event.Hold.Action.TURN_ON
            else -> when (n) {
                "Send" -> Event.Hold.Action.SEND
                "Delete" -> Event.Hold.Action.DELETE
                "Allow" -> Event.Hold.Action.ALLOW
                "Place order" -> Event.Hold.Action.ORDER
                else -> Event.Hold.Action.PRESS
            }
        }
        fun ask(why: Line? = null) = question(s, first, action, typed, why)
        val onward = proceeds.containsMatchIn(name) || Verbs.goesOn(n, name)
        if (r.secret) return Prompt(Line(Line.Key.GATE_USE_PASSWORD, appPlace(s)))
        if (own(s)) return ask()
        if (set && r.kind == Kind.CHECKBOX && r.selected != null) {
            if (r.selected == switched(value) && !identified && !label(n)) return null
        }
        if (identified || step.act == "hold" && phones(pack)) return ask()
        if (r.kind.holdsText && !permission.containsMatchIn(pack)) return null
        if (r.url.isNotBlank() && asks(r.url, spoken, known + "\n" + seen(s, r), link = true)) return ask()
        val secondary = secondaryActions(r, s)
        if (secondary.isNotEmpty()) return ask(Line(Line.Key.WHY_ALSO_SAYS, secondary.map { Line(Line.Key.QUOTED, it) }.reduce { a, b -> Line(Line.Key.AND_PAIR, a, b) }))
        // “No” under a message is an answer. In a question of the app it is a refusal.
        if (Verbs.reply(name) && (chats(s) || s.dialog == null && pack.endsWith(".systemui"))) return ask(Line(Line.Key.WHY_REPLY))
        // A device or contact can be named “Cancel”. A Cancel button still declines.
        if (r.kind == Kind.ROW && (pack.endsWith(".sharelive") || quickShare.containsMatchIn(plain(s.title))))
            return ask(Line(Line.Key.WHY_RECEIVER))
        if (launcher.containsMatchIn(pack) && (r.kind == Kind.ROW || shortcut.containsMatchIn(id)))
            return ask(Line(Line.Key.WHY_SHORTCUT))
        // A share target can have the same name as a tab, such as “Messages”.
        if (pack.endsWith(".intentresolver") && r.kind == Kind.ROW && id == "item") return ask(Line(Line.Key.WHY_RECEIVER))
        // Suggested replies are unmarked buttons beside the notification's Reply action.
        if (pack.endsWith(".systemui") && r.kind == Kind.BUTTON && id.isEmpty() &&
            s.rows.any { it.code == "reply_icon_action" || it.code == "action0" }) return ask(Line(Line.Key.WHY_REPLY))
        // In “Cancel your subscription?” the Cancel button can confirm the action. So can “Close” in “Do you want to close your account?”
        if (commits(name, s)) return ask()
        if (denies.matches(name) || name in s.tongue.refuses) {
            // In a list a network, a device or somebody can be called “No” or “Later”. Only a button declines there.
            // The phone's own panels lie over an app and count as a dialog, and they list the same.
            if (r.kind != Kind.ROW || r.web || s.dialog != null && s.rows.count { it.kind == Kind.ROW } < 2 || !(pack.endsWith(".settings") || pack.endsWith(".systemui") || dialer.containsMatchIn(pack))) return null
            if (!card(r, s, n, name, pack, spoken)) return ask()
        }
        if (permission.containsMatchIn(pack)) return ask()
        if (onward && (pack.endsWith(".emergency") || pack.endsWith(".safetyassurance"))) return ask()
        if (pack.endsWith(".routines") && (name == "play" || onward || unknown(r))) return ask()
        if (leads(step, r, s, name)) return null
        if (settings(s) && (r.selected != null || onward || guards.containsMatchIn(name))) return ask()
        if (pack.endsWith(".systemui") && (choice || quick.containsMatchIn("$name $id ${plain(s.title)}") || unknown(r))) return ask()
        if (choice || r.kind == Kind.SLIDER || "switch" in id || r.kind == Kind.MENU ||
            r.kind == Kind.ROW && (r.selected != null || r.web || settings(s))) {
            if (protects(s, "$name $id") || set && (grave(value, s) || protects(s, value))) return ask()
        }
        if (set && grave(value, s)) return ask()
        if (r.kind != Kind.TAB && "maps" !in pack && "waze" !in pack && guarded.containsMatchIn(name)) return ask()
        // A switch without a name of its own: what it switches stands on its line.
        if (r.kind == Kind.CHECKBOX && bare.matches(name) && s.rows.any { it.kind == Kind.TEXT && !it.secret && it.box.area > 0 && it.box.height <= 4 * r.box.height &&
                it.box.top < r.box.bottom && it.box.bottom > r.box.top && (grave(it.label, s) || protects(s, it.label)) }) return ask()
        if (s.dialog.orEmpty().any { serious(it, s) || it.split(sentences).any { line -> does(line, s) } }) return ask()
        if (s.dialog == null && (onward && !returns.matches(name) || Trust.answer(n) == true || nods.containsMatchIn(name) || name in yeses)) asksItself(s, r, name)?.let { line ->
            return ask().run { if (Prompt.Part.Raw(line) in parts) this else copy(parts = parts.take(1) + Prompt.Part.Raw(line) + parts.drop(1)) }
        }
        if (number.matches(name) && name.count(Char::isDigit) >= 3 && !date.matches(name)) return ask()
        // The last key of a code for the network or the phone carries it out at once, without a call: a new PIN for the SIM, for one.
        if (phones(pack)) keySign(name)?.let { sign -> if (s.rows.any { it.kind.holdsText && !it.secret && codes(s.whole(it) + sign) }) return ask() }
        // The number pad for a new timer. Nothing there rings anybody.
        if (step.act == "click" && r.kind == Kind.BUTTON && !r.web && clocks.containsMatchIn(pack) && s.dialog == null && (dialKey.matches(name) || name == "00")) return null
        val unnamed = unknown(r) && !(dialer.containsMatchIn(pack) && step.act == "click" && dialKey.matches(name))
        val edits = edits(step, r, s, name, pack)
        if ((unnamed || onward || r.kind == Kind.BUTTON && tries.containsMatchIn(name)) && (dialer.containsMatchIn(pack) && !edits ||
            store.containsMatchIn(pack) || paying(s) || serious(s.title, s) && s.dialog != null)) return ask()
        if (grave(n, s)) return ask()
        if (r.kind == Kind.BUTTON && price.matches(name)) return ask()
        // A note or a message can say what to write into somebody's card. What the user did not say is shown before it is saved.
        // The same for a card of somebody else, and for a “Save” that nobody spoke of.
        if (edits) return if (name in saves && (written.any { !said(it.text, spoken) } || spoken.isNotBlank() && !ordered(s, written, spoken))) ask() else null
        unclear(step, r, s, n, name, pack, typed, spoken)?.let { return ask(it) }
        val hasText = !typed?.text.isNullOrBlank() || s.rows.any { it.kind.holdsText && !it.secret && it.value.isNotBlank() }
        if (unnamed && (s.partial || hasText || chat.containsMatchIn(pack) || s.dialog != null || pack.endsWith(".cocktailbarservice") ||
            s.rows.any { it.kind.holdsText && !it.secret && s.whole(it).isNotBlank() })) return ask()
        if (hasText && afterWriting.matches(name)) return ask()
        if (hasText && onward && s.rows.any {
                !it.secret && it.kind.holdsText && !searches(it.label, it.hint) &&
                    (writes.containsMatchIn(plain(it.label + " " + it.hint)) || receiver.containsMatchIn(plain(it.label)))
            }) return ask()
        if (maySearch(n, r.hint)) {
            for (field in s.rows.filter { !it.secret && it.kind.holdsText }) {
                search(s, field, s.whole(field), spoken, known)?.let { return it }
            }
        }
        return null
    }

    private val network = Regex("""[*#][\d*#]*#[\d*#]*""")
    private fun codes(text: String) = network.matches(text.filter { it.isDigit() || it in "*#+" })
    private fun keySign(name: String) = when (name) { "*", "star" -> '*'; "#", "pound", "hash" -> '#'; else -> null }

    private val returns = Regex("""\W*go (?:back|home)\W*""")
    private val sentences = Regex("""(?<=[.!?…]),?\s+|(?<=[。！？؟])""")
    // “How do I delete it?” asks about something. “Delete it?” does it.
    private val wonders = Regex("""^\W*(?:how|what|why|where|when|which|who|whose|(?:can|could|may|should|must|did|do|have|had) (?:i|you)(?! (?:(?:really|still) )?(?:want|wish|agree|accept|consent|allow)\b)|(?:must|did|do|have|had) we|forgot|need|""" +
        """(?:(?:do|would|did) you )?(?:(?:want|like|wish) )?(?:to )?(?:learn|know|read|see|find out) (?:how|more|about|why|what)\b(?!.* and )|""" +
        """wie|was|warum|wo|wann|wer|welche\w*|kann|comment|pourquoi|ou|quand|qui|quel\w*|como|que|por que|donde|cuando|quien|cual|onde|quem|qual|come|cosa|perche|dove|quando|chi|quale|""" +
        """hoe|wat|waarom|waar|wanneer|jak|co|dlaczego|gdzie|kiedy|hur|vad|varfor|var|hvordan|hvad|hva|hvorfor|hvor|nasil|neden|как|что|почему|где|когда|як|що|чому|де|коли)(?![\p{L}\p{N}])""")
    // “Are you sure you want to” leave the group: what follows is what is done.
    private val wants = Regex("""^\W*(?:(?:are|is|do|would|will|shall|should|may|can|could|want|like|ready|sure|you|we|us|it|ok|okay|if|that|really|still|definitely|now|certain|about|going|wish|agree|to|please)\b\W*)+""")
    private val acts = Regex("""(?:cancel\W*$|charge\b|terminate\b|give up\b|start (?:my |your |the )?(?:plan|subscription|membership)|(?:end|stop) (?:my |your |the |this )?(?:membership|subscription|plan|trial|contract|service|account|payments?))""")
    private val tells = Regex("""(?:leave|share|send|submit|post) (?:us )?(?:a |an |some |your |any )*(?:thoughts?|feedback|opinions?|reviews?|ratings?|comments?|ideas?|experiences?)\b""")
    // “This will delete …” and “Your account will be deleted”, and the same in the languages of the phone's own dialogs.
    private val follows = Regex("""^\W*(?:this|that|it|doing (?:this|so)|continuing|you|(?:your|my|all|the|these|those)(?: [\p{L}\p{N}'’-]+){1,7}?)(?: will|['’]ll|(?: is| are) (?:going|about) to) """ +
        """(?!not\b|never\b|be able\b|send (?:you|us)\b|leave (?!(?:the|this|your)\b))(?:(?:now|also|then|permanently|immediately) )*""")
    private val gone = Regex("""be (?:\w+ )?(?:deleted|removed|erased|lost|cleared|charged|billed|closed|cancell?ed|ended|terminated|blocked|reported|unsubscribed|signed out|logged out|reset|overwritten|transferred)\b|""" +
        """(?:lose|charge|no longer have|end (?:your|the|all|this)|(?:sign|log) (?:you|everyone) out)\b""")
    private val ours = Regex("""^\W*(?:we(?: will|['’]ll|['’]re going to| are going to) (?:(?:now|also|then|permanently|immediately) )*(?:delete|remove|erase|close|cancel|charge|terminate|debit|bill)\b|by (?:continuing|proceeding),? you (?:(?:also|agree to|will|permanently) )*(?:delete|remove|erase|close|cancel|pay|send|publish)\b|""" +
        """(?:this|it|continuing|(?:clicking|tapping|pressing) .{1,30}?) (?:permanently )?(?:deletes|removes|erases|closes|cancels|charges|submits|publishes)\b)""")
    // Where another part of a sentence begins: “Before you go: do you want to …”, “If you continue, your account will …”, “I understand that my account will …”.
    private val clauses = Regex("""[,:;–—] |\b(?=(?:are|do|would) you )|\bthat (?=(?:this|it|you|your|my|all|the|these|those)\b)""")
    /** A sentence that asks can be long. What is longer still is a text to read. */
    private const val SENTENCE = 400
    private val goneAbroad = Regex("""(?<!\p{L})(?:(?:wird|werden|soll|sollen) .{0,120}?(?:geloscht|gesendet|verschickt|entfernt|gekundigt|geschlossen|storniert|belastet|veroffentlicht)|(?:telefon|gerat|handy|smartphone|tablet|einstellungen|daten)[^.]{0,60} zuruckgesetzt|zurucksetzen ?\?|konto (?:\p{L}+ )?schließen|""" +
        """(?:sera|seront|va etre|vont etre) (?:\p{L}+ )?(?:supprim|effac|envoy|resili|debit|ferm|annul)\p{L}+|se (?:eliminar|borrar|enviar|cobrar|cerrar|cancelar)an?|(?<!no )se (?:perder|restablecer)an?|(?:sera|seran|serao) (?:\p{L}+ )?(?:eliminad|borrad|enviad|cancelad|excluid|apagad|removid|cobrad|encerrad)\p{L}+|""" +
        """(?:verra|verranno|sara|saranno) (?:\p{L}+ )?(?:eliminat|cancellat|rimoss|inviat|addebitat|chius|annullat)\p{L}|(?:wordt|worden) .{0,120}?(?:verwijderd|gewist|verzonden|geannuleerd|opgezegd|gesloten)|""" +
        """(?:zostanie|zostana) (?:\p{L}+ )?(?:usuni|wysłan|anulowan|zamkni|obciazon)\p{L}+|raderas|tas bort|skickas|avslutas|slettes|fjernes|sendes|afsluttes|(?:bliver|blir) (?:slettet|fjernet|sendt)|""" +
        """sil(?:insin|inecek|mek)|silinir(?! ?\?)|sıfırlan(?:sın|acak)|izin verilsin|kaldır(?:ılsın|ılacak)|gonderil(?:sin|ecek)|kapatıl(?:sın|acak)|(?:будет|будут) (?:\p{L}+ )?(?:удал|стер|отправ|отмен|закры|списан)\p{L}+|(?:буде|будуть) (?:\p{L}+ )?(?:видал|надісл|скасов|закри|списан)\p{L}+|akan (?:di)?(?:hapus|kirim|batalkan|tutup))(?!\p{L})""")
    // The same in languages that write words together.
    private val goneJoined = Regex("سيتم حذف|ستتم إزالة|سيتم محو|سيتم إلغاء|سيتم إرسال|إعادة ضبط|(?:削除|消去|送信|請求|解約|キャンセル|初期化|リセット)されます|(?:リセット|初期化)しますか|失われます|" .let(::plain) +
        "(?:삭제|초기화|해지|청구|전송)됩니다|(?:초기화|재설정)하시겠습니까|(?:将|會|会)(?:被|會|会)?(?:永久)?(?:删除|刪除|清除|重置|重設|取消|扣款)".let(::plain))

    private fun asks(text: String) = (text.lastOrNull() ?: ' ').let { it in "?؟" } || text.trimEnd('。').endsWith("か")
    /** This sentence asks for something serious, or says that it happens now. */
    private fun does(line: String, s: Screen, text: String = plain(line)): Boolean {
        if (line.length > SENTENCE) return false
        if (Facts.cannotUndo(text) || Facts.lasts(text) && grave(line, s)) return true
        if (goneAbroad.containsMatchIn(text) || text.any { it >= SIGNS } && goneJoined.containsMatchIn(text)) return !wonders.containsMatchIn(text)
        val asked = asks(text) && !wonders.containsMatchIn(text)
        if (asked && grave(line, s) && !tells.matchesAt(wants.replaceFirst(text, ""), 0)) return true
        return (sequenceOf(0) + clauses.findAll(text).map { it.range.last + 1 }).map { text.substring(maxOf(0, it)) }.any { part ->
            asked && wants.replaceFirst(part, "").let { !tells.matchesAt(it, 0) && (grave(it, s) || acts.matchesAt(it, 0)) } || ours.containsMatchIn(part) ||
                follows.find(part)?.let { found -> part.substring(found.range.last + 1).let { label(it.split(' ').take(3).joinToString(" ")) || gone.matchesAt(it, 0) } } == true
        }
    }

    // A question that says nothing of what is done: that stands right beside it.
    private val sure = Regex("""^[^\p{L}\p{N}]*(?:(?:are you |do you |would you )?(?:(?:really|absolutely|quite|still|sure|certain|you|want|wish|like|to|about|this|that|it|do|continue|proceed|go|on|ahead)(?![\p{L}])[ ,]*)+|""" +
        ("sind sie sicher|sind sie sich sicher|bist du sicher|bist du dir sicher|wirklich|fortfahren|möchten sie fortfahren|êtes-vous sûr|êtes-vous sûre|es-tu sûr|voulez-vous continuer|continuer|estás seguro|está seguro|seguro|desea continuar|quieres continuar|continuar|" +
            "tem certeza|deseja continuar|sei sicuro|sei sicura|vuoi continuare|continuare|weet je het zeker|weet u het zeker|wil je doorgaan|doorgaan|czy na pewno|na pewno|kontynuować|är du säker|fortsätta|er du sikker|vil du fortsætte|vil du fortsette|emin misiniz|emin misin|devam edilsin mi|" +
            "вы уверены|продолжить|ви впевнені|продовжити|よろしいですか|続行しますか|확실합니까|확실하신가요|계속하시겠습니까|确定吗|您确定吗|你确定吗|是否继续|هل أنت متأكد|هل تريد المتابعة|apakah anda yakin|lanjutkan|bạn có chắc không|bạn có chắc chắn không").split('|').joinToString("|") { Regex.escape(plain(it)) } +
        """)[^\p{L}\p{N}]*$""")
    // The name of a page or its first line, as it stands above “Continue”.
    private val heading = Regex("""\W*(?:permanently )?(?:delete|close|remove|erase|deactivate|disable|cancel|terminate|reset|end) (?:(?:my|your|this|the|all|all my|all your) )?(?:[\w@.-]+ )?""" +
        """(?:account|profile|subscription|membership|plan|order|booking|reservation|phone|device|data|history|everything|files?|photos?|contacts?|messages?|chats?|conversations?)\W*|""" +
        """(?:konto löschen|supprimer (?:le |mon |votre )?compte|eliminar (?:la |mi )?cuenta|excluir conta|elimina(?:re)? (?:l['’])?account|account verwijderen|usun konto|удалить аккаунт|видалити обліковий запис|アカウントの?を?削除|계정 삭제|(?:删除|注销)(?:帐户|帐号|账户|账号)|حذف الحساب|hapus akun|xoa tai khoan|hesabı sil)""".let(::plain))
    private val nods = Regex("""^\W*(?:i (?:understand|agree|accept|am sure|do|want)|i['’]m sure|got it|understood|keep going|absolutely|of course|definitely|let['’]s go)\b""")
    // On a page only, below its question: as an answer to us “tak” and “ya” say something else in another language.
    private val yeses = ("tak|예|네|확인|是|好|好的|同意|ya|oke|aceptar|entendido|aceitar|entendi|accetta|capito|va bene|accepter|d'accord|compris|akzeptieren|einverstanden|verstanden|akkoord|accepteren|akceptuj|rozumiem|acceptera|godta|" +
        "tamam|kabul et|ок|принять|хорошо|понятно|гаразд|прийняти|зрозуміло|了解|موافق|حسنا|ठीक है|đồng ý").split('|').map(::plain).toSet()

    /** What reads like a sentence and no name of a control. */
    private fun reads(label: String) = label.length > 40 || label.count { it == ' ' } > 3

    /** What a page asks or warns of before its “Yes” or “Continue” does it, where Android sees no dialog: a web page, or a page of its own in an app. */
    private fun asksItself(s: Screen, r: Row, name: String): String? {
        val keeps = name in saves || name == "done"
        val list = s.rows.count { it.kind == Kind.ROW && reads(it.label) } > if (chat.containsMatchIn(s.pack.lowercase())) 1 else 3
        // A text that can be marked or has links in it counts as a button, and a page that closes its keyboard on a tap is one single row with all of its words.
        val rows = s.rows.filter { !it.secret && it.id != r.id && when (it.kind) {
            Kind.TEXT, Kind.IMAGE, Kind.OTHER -> true
            Kind.BUTTON, Kind.LINK, Kind.ROW, Kind.CHECKBOX -> !keeps && reads(it.label) && (it.kind != Kind.ROW || !list) && (it.kind != Kind.CHECKBOX || it.selected == true)
            else -> false
        } }
        class Said(val label: String, val pressable: Boolean) { val lines = label.split(sentences).map { it to plain(it) } }
        val all = rows.map { Said(it.label, it.kind.pressable) }
        fun find(from: List<Said>, test: (String, String) -> Boolean) = from.firstNotNullOfOrNull { said ->
            said.lines.firstOrNull { (line, text) -> test(line, text) }?.let { (line, _) -> said.label.flat.takeIf { it.length <= 160 } ?: line.flat }
        }
        find(all + Said(s.title, false)) { line, text -> does(line, s, text) }?.let { return it }
        find(all) { line, text -> line.length <= SENTENCE && " $name to " in " $text" && label(" $text".substringAfter(" $name to ").split(' ').take(3).joinToString(" ")) }?.let { return it }
        // What is chosen on the page already is what goes on: “Delete everything” above “Continue”.
        s.rows.firstOrNull { !it.secret && it.id != r.id && (it.selected == true || it.kind == Kind.POPUP) && listOf(it.label, it.label.substringBefore(", "), it.value).any { text -> heading.matches(plain(text)) } }
            ?.let { return (if (heading.matches(plain(it.value))) it.value else it.label).flat }
        val texts = all.filter { !it.pressable }
        val questions = texts.map { said -> said.lines.map { it.second }.filter(::asks) }
        questions.forEachIndexed { i, asked ->
            if (asked.any(sure::matches)) (find(texts.subList(maxOf(0, i - 2), minOf(texts.size, i + 3))) { line, text -> line.length <= 160 && (grave(line, s) || warning.containsMatchIn(text)) } ?:
                texts.firstOrNull { heading.matches(plain(it.label)) }?.label?.flat)?.let { return it }
        }
        // “Was this helpful?” below “Delete your account”: a “Yes” answers that. Only where it stands beside it, for anybody can write a question further up.
        if (Trust.answer(name) == true || name in yeses) {
            val at = s.rows.indexOfFirst { it.id == r.id }
            if (s.rows.subList(maxOf(0, at - 2), minOf(s.rows.size, at + 2)).any { it.kind == Kind.TEXT && !it.secret && it.label.split(sentences).map(::plain).any { text -> asks(text) && !sure.matches(text) } }) return null
        }
        return (listOf(s.title) + if (keeps) emptyList() else texts.take(3).map { it.label }).firstOrNull { heading.matches(plain(it)) }?.flat
    }

    /** The tile of a lock, a garage or an alarm shows how it stands, and a tap changes that: “Front door, Locked”. */
    private val guarded = Regex(""", (?:un)?locked\W*$|, (?:dis)?armed\b|\b(?:garage|gate|front door|back door|garagentor|haustur|cochera|puerta|garaj|kapı)(?: door| \d+)?, (?:open|closed|offen|geschlossen|abiert[oa]|cerrad[oa]|acık|kapalı)\b|""" +
        """, (?:verriegelt|entriegelt|abgeschlossen|aufgeschlossen|scharf|unscharf|bloquead[oa]|desbloquead[oa]|kilitli|kilitli degil|verrouillee?|deverrouillee?)\W*$|, (?:${plain("مقفل|مغلق|ロック中|施錠")})""")
    private val bare = Regex("""(?:switch|toggle|on|off|checkbox)?""")

    private val own = Regex("""\W*(cancel|cancelar|annuler|annulla|close|end|stop)(?: (?:it|this|that|them|now|anyway|for good))*\W*""")
    // “Abbrechen” declines in most dialogs. Below “Abo abbrechen?” it does what is asked.
    private val undoes = "abbrechen|annuleren|annuller|anul|avbry|iptal|отмен|скасу|キャンセル|취소|取消|إلغاء|रद्द|batal|huy".split('|').map(::plain)

    /** “Cancel” below “Do you want to cancel your subscription?” does it. */
    private fun commits(name: String, s: Screen): Boolean {
        // Most controls are called otherwise, and then nobody has to read the page for them.
        val lines by lazy(LazyThreadSafetyMode.NONE) {
            s.dialog?.map(::plain) ?: s.rows.filter { !it.secret && (it.kind == Kind.TEXT || !it.kind.holdsText && reads(it.label)) }.flatMap { it.label.split(sentences) }.filter { it.length <= SENTENCE }.map(::plain).filter { asks(it) && !wonders.containsMatchIn(it) }
        }
        val verb = own.matchEntire(name)?.groupValues?.get(1)
        return verb != null && lines.any {
            val prompt = it.removePrefix("¿").trimStart()
            val said = if (verb == "annulla") prompt.replace("annullare", verb) else prompt
            val asked = if (said.startsWith("$verb ")) said else if ('?' in said && !wonders.containsMatchIn(said)) said.substringAfter(" $verb ", "") else ""
            asked.isNotEmpty() && ("$verb " + asked.removePrefix("$verb ")).let { act -> label(act) || acts.matchesAt(act, 0) } ||
                verb.startsWith("cancel") && Regex("""\b$verb ?\?""").containsMatchIn(said)
        } || name.length <= 20 && name != "cancel" && undoes.any { it in name && lines.any { line -> asks(line.trimEnd()) && it in line } }
    }

    /** A chat with its box for a message open. */
    private fun chats(s: Screen) = chat.containsMatchIn(s.pack.lowercase()) && s.rows.any { it.kind.holdsText && !it.secret && !searches(it.label, it.hint) }
    private val launcher = Regex("""launcher|trebuchet|quickstep|\.home$""")
    private val shortcut = Regex("""\b(?:widget|shortcut)\b""")
    private val rings = Regex("""(?:video|audio|voice|voice chat|video chat)\W*""")

    // In these address books a tap on somebody's name opens the card with the numbers. Elsewhere it can call.
    private val book = Regex("""com\.google\.android\.contacts|com\.samsung\.android\.app\.contacts""")
    private val line = Regex("""\b(?:mobile|home|work|main|phone|other|video|voice|call|redial)\b""")
    private val letters = Regex("""\p{L}+""")

    private val opensCard = setOf("edit contact", "create contact", "new contact", "add contact", "kontakt bearbeiten", "modifier le contact",
        "editar contacto", "editar contato", "modifica contatto", "contact bewerken").map(::plain).toSet()
    // The word for “Save” in Android's own settings, in each of its languages here.
    private val saves = setOf("save", "speichern", "enregistrer", "guardar", "salvar", "salva", "opslaan", "zapisz", "spara", "gem", "lagre", "kaydet", "сохранить",
        "зберегти", "保存", "저장", "储存", "儲存", "حفظ", "सेव करें", "simpan", "lưu").map(::plain).toSet()

    /**
     * Opening somebody's card to change it, and saving that: neither can call. A list could show somebody called “Save”, so “Save” counts
     * only beside a box to write in.
     */
    private fun edits(step: Step, r: Row, s: Screen, name: String, pack: String) = step.act == "click" && !r.web && book.matches(pack) &&
        (r.kind == Kind.BUTTON && name in opensCard ||
            (r.kind == Kind.BUTTON || r.kind == Kind.ROW) && name in saves && s.rows.any { it.kind.holdsText && !it.secret && !searches(it.label, it.hint) })

    /** A row in the phone's settings with the name of one of their own pages. It only opens that page, as the step "settings" does.
     * On the first page and on one of those pages only: in the list of networks "Battery" is a network, and a tap joins it. A page that lists devices is none of them.
     * A tablet shows such a list beside the first page: then two rows are called so. */
    private fun leads(step: Step, r: Row, s: Screen, name: String): Boolean {
        if (step.act != "click" || r.kind != Kind.ROW || r.selected != null || r.web || s.dialog != null || s.pack != "com.android.settings") return false
        val here = plain(s.title)
        if (here.isNotEmpty() && here != plain(s.app) && (here !in s.tongue.leads || here in s.tongue.devices)) return false
        val page = s.tongue.leads.firstOrNull { name == it || name.startsWith("$it, ") } ?: return false
        return s.rows.count { it.kind == Kind.ROW && plain(title(it)).let { other -> other == page || other.startsWith("$page, ") } } == 1
    }

    /** The name of somebody in the address book, and the user named that person. */
    private fun card(r: Row, s: Screen, n: String, name: String, pack: String, spoken: String): Boolean {
        if (r.kind != Kind.ROW || s.dialog != null || !book.matches(pack) || n.any { it.isDigit() || it in ",;:•·\n" } || line.containsMatchIn(name)) return false
        val words = letters.findAll(name).map { it.value }.toList()
        // “Toms number” is Tom's as well.
        return words.size in 1..4 && words.first().length > 1 && letters.findAll(plain(spoken)).any { it.value == words.first() || it.value == words.first() + "s" }
    }

    /** The user said this text, in whatever order, and a number with or without the code of the country. */
    private fun said(text: String, spoken: String) = (words(text) - words(spoken)).all { it.all(Char::isDigit) } &&
        spoken.filter(Char::isDigit).contains(text.filter(Char::isDigit).takeLast(8))

    private val nameBox = Regex("""(?:name|surname|nachname|vorname|nom|prenom|nombre|apellidos?|nome|cognome|sobrenome|naam|voornaam|achternaam|imie|nazwisko|namn|fornamn|efternamn|navn|fornavn|efternavn|etternavn|adı?|soyadı?|имя|фамилия|ім|прізвище|名|姓|名前|姓名|이름|성|الاسم|नम|nama|ten|ho)""")
    private fun names(r: Row) = r.kind.holdsText && !r.secret && words(r.label.ifBlank { r.hint }).any(nameBox::matches)
    private val whose = Regex("""(?<!\b(?:it|that|what|let|there|here|he|she|who|where|today|tomorrow))['’]s\b""")
    private val open = setOf("her", "his", "their", "this", "the", "she", "he", "they")
    /** The card is of somebody the user named, or they said “her” and named nobody. One where no name stood is new. */
    private fun theirs(s: Screen, written: List<Typed>, spoken: String): Boolean {
        val card = s.rows.filter(::names).flatMap { r -> words(written.firstOrNull { it.box == r.label }?.before ?: r.value) }.toSet()
        val said = words(spoken)
        return card.isEmpty() || card.any { it in said || it + "s" in said } || !whose.containsMatchIn(spoken) && said.any { it in open }
    }
    private val presses = Regex("""\b(?:press|tap|click)\b""")
    private val changes = Regex("""\b(?:add|create|change|edit|update|rename|remove|set|make|put|star)\b""")
    /** The user wants something kept: in this card what they said, and without a word of theirs in it only on their “Save” or for a change they asked for. */
    private fun ordered(s: Screen, written: List<Typed>, spoken: String) = if (written.isNotEmpty()) theirs(s, written, spoken) else
        saysSave(spoken) || plain(spoken).let { presses.containsMatchIn(it) || changes.containsMatchIn(it) && theirs(s, written, spoken) }
    /** “… and save it”, in the languages of [saves]. */
    private fun saysSave(spoken: String) = words(spoken).let { said -> saves.any { save -> said.any { it.startsWith(if (save.length > 5) save.dropLast(2) else save) } || save.any { it >= '\u0600' } && save in plain(spoken) } }

    /** Why a press needs a yes although its name says nothing: one tap in such a place can call, send or share. */
    private fun unclear(step: Step, r: Row, s: Screen, n: String, name: String, pack: String, typed: Typed?, spoken: String): Line? {
        val phones = dialer.containsMatchIn(pack)
        val shares = receivers.containsMatchIn(pack) || "quick share" !in name && quickShare.containsMatchIn(plain(seen(s, r)))
        val strict = phones || shares || pack.endsWith(".systemui") || chats(s)
        val seeks = r.kind != Kind.ROW && searches(n, r.hint) && (!strict || name.none(Char::isDigit) && name != "ara")
        val easy = seeks || if (strict) Verbs.page(name, s.tongue) else Verbs.harmless(name, s.tongue)
        val words = word.findAll(name).count()
        // What a list shows reads like a sentence. A command is short.
        val content = r.kind == Kind.ROW && (words > 4 || name.length > 40)
        if (phones) {
            // A row can be somebody, whatever it is called, and a number is always somebody's.
            val page = easy && r.kind != Kind.ROW && name.none(Char::isDigit)
            val key = dialKey.matches(name) || step.act == "click" && repeatedKey(r, pack, name)
            return if (!page && !key && !card(r, s, n, name, pack, spoken)) Line(Line.Key.WHY_APP_CALL) else null
        }
        if (telephone(name) && !(content && words > 7 && chat.containsMatchIn(pack))) return Line(Line.Key.WHY_CALL)
        if (shares && !easy) return Line(Line.Key.WHY_RECEIVER)
        if (pack.endsWith(".systemui") && !easy && !content) return Line(Line.Key.WHY_SYSTEM_SEND)
        if (chat.containsMatchIn(pack) && r.kind != Kind.TAB) {
            if (name.startsWith("answer")) return Line(Line.Key.WHY_ANSWER_CALL)
            if (r.kind != Kind.ROW && rings.matches(name) || name == "ara" && "tr" in s.tongue.languages) return Line(Line.Key.WHY_CALL)
        }
        if (name == "clear" && "calculator" !in pack && s.rows.none { it.kind.holdsText && it.value.isNotBlank() && searches(it.label, it.hint) })
            return Line(Line.Key.WHY_REMOVE)
        // To attach is not to send: that asks later.
        if (easy || content || r.kind == Kind.TAB || !strict && r.kind != Kind.ROW && name.startsWith("attach ")) return null
        val opensPage = r.kind == Kind.LINK && r.url.isNotBlank()
        val writing = s.rows.any {
            it.kind.holdsText && !it.secret && !searches(it.label, it.hint) && (chat.containsMatchIn(pack) ||
                (it.value.isNotBlank() || !typed?.text.isNullOrBlank()) && plain(it.label + " " + it.hint).let { box ->
                    // A box of several lines, or one that does not say what it is for, can be a message as well.
                    writes.containsMatchIn(box) || writesAbroad.containsMatchIn(box) || r.kind != Kind.ROW && (it.kind == Kind.AREA || box.isBlank()) })
        }
        if (writing && !opensPage) return Line(Line.Key.WHY_MAY_SEND)
        // On the home screen a tap opens an app, whatever its name means.
        val opensApp = step.act == "click" && launcher.containsMatchIn(pack)
        if ((s.tongue.unfamiliar || Tongue.strange(n)) && !opensPage && !opensApp) return Line(Line.Key.WHY_UNKNOWN_NAME)
        return null
    }

    /** Map a point or the start of a swipe using the actual display. Ignore any id proposed by the brain. */
    fun at(step: Step, s: Screen, width: Int, height: Int): Row? {
        val from = step.raw["from"] as? JsonArray
        fun fromAt(i: Int) = (from?.getOrNull(i) as? JsonPrimitive)?.content?.toIntOrNull()
        val x = if (step.act == "swipe") fromAt(0) else step.int("x")
        val y = if (step.act == "swipe") fromAt(1) else step.int("y")
        if (x == null || y == null || x !in 0..1000 || y !in 0..1000 || width < 1 || height < 1) return null
        val px = (x * width / 1000.0).roundToInt().coerceAtMost(width - 1)
        val py = (y * height / 1000.0).roundToInt().coerceAtMost(height - 1)
        val hits = s.rows.filter { it.box.has(px, py) }
        return hits.filter { it.kind.pressable }.ifEmpty { hits }.minByOrNull { it.box.area }
    }

    private fun key(step: Step, s: Screen, typed: Typed?, spoken: String, known: String): Prompt? {
        val key = PhoneKey.of(step.string("keys").orEmpty()) ?: return null
        // Home leaves this window. The other keys are refused here, so a yes would come to nothing.
        if (own(s) && key != PhoneKey.ENTER) return null
        if (own(s)) return question(s, Line(Line.Key.GATE_PRESS, keyLine(key.word) ?: key.word, place(s)), Event.Hold.Action.PRESS, typed)
        if (key != PhoneKey.ENTER) return null
        val r = s.focused()
        if (r?.secret == true) return Prompt(Line(Line.Key.GATE_ENTER_PASSWORD, appPlace(s)), Event.Hold.Action.PRESS)
        if (r != null && !r.kind.holdsText) return press(step, r, s, typed, spoken, known)
            ?: question(s, Line(Line.Key.GATE_PRESS_ENTER_ON, Line(Line.Key.QUOTED, title(r)), place(s)), Event.Hold.Action.PRESS, typed)
        val box = r?.label ?: typed?.box.orEmpty()
        val text = r?.let { s.whole(it) }?.ifEmpty { null } ?: typed?.text.orEmpty()
        if (r != null && searches(box, r.hint) && s.dialog.orEmpty().none { serious(it, s) } && !paying(s) &&
            !permission.containsMatchIn(s.pack) && !actionCode(code(r))) {
            return search(s, r, text, spoken, known)
        }
        val first = when {
            text.isBlank() && box.isBlank() -> Line(Line.Key.GATE_PRESS_ENTER, place(s))
            text.isBlank() -> Line(Line.Key.GATE_PRESS_ENTER_BOX, box, place(s))
            box.isBlank() -> Line(Line.Key.GATE_PRESS_ENTER_SEND, place(s))
            else -> Line(Line.Key.GATE_PRESS_ENTER_SEND_BOX, box, place(s))
        }
        return question(s, first, if (text.isBlank()) Event.Hold.Action.PRESS else Event.Hold.Action.SEND, typed)
    }

    // Clock labels and destinations must appear in order, including symbols.
    private fun mentions(request: String, label: String): Boolean {
        if (label.isBlank() || label.length > request.length) return false
        val phrase = Regex("""(?<![\p{L}\p{N}\p{M}])""" + Regex.escape(label) + """(?![\p{L}\p{N}\p{M}])""", RegexOption.IGNORE_CASE)
        return phrase.containsMatchIn(request)
    }

    private fun clock(step: Step, spoken: String): Prompt? {
        if (step.act == "timer" && "cancel" in step.raw) return null
        // The phone leaves out a name that only says how long it is.
        val label = step.string("for")?.takeIf { it.isNotBlank() && !Words.onlyTiming(it) } ?: return null
        if (mentions(spoken.substringAfterLast('\n'), label)) return null
        val key = if (step.act == "timer") Line.Key.GATE_TIMER_LABEL else Line.Key.GATE_ALARM_LABEL
        return Prompt(Line(key, label))
    }

    // A reference to an earlier picture or a question about taking one is not a request to save one.
    private val screenshot = Regex(
        """(?:(?:hey terp|terp|please|can you|could you|would you|will you),? ){0,3}""" +
            """(?:(?:take |grab |capture |save )?(?:a |the )?screen ?shot|capture (?:the |my |this )?screen)""" +
            """(?:,? (?:please|for me|thanks|thank you))?[.?!]?""", RegexOption.IGNORE_CASE
    )

    /** A service may do these even when no app window can be read. */
    internal fun gravePrompt(step: Step): Prompt? {
        fun field(key: String) = step.string(key).orEmpty()
        val action = if (step.act == "phone") plain(field("act")) else step.act
        fun details() = listOf("app", "name", "amount", "to").map(::field).filter(String::isNotBlank).joinToString(" ")
        return when (action) {
            "app" -> ReflexApps.questionPrompt(step)
            "navigate" -> Prompt(Line(Line.Key.GATE_NAVIGATE, field("to")), Event.Hold.Action.SHARE)
            "timer", "alarm" -> clock(step, "")
            "screenshot" -> Prompt(Line(Line.Key.GATE_SCREENSHOT))
            "dial" -> Prompt(Line(Line.Key.GATE_DIAL, field("number")), Event.Hold.Action.OPEN)
            "call" -> Prompt(Line(Line.Key.GATE_CALL, field("number").ifBlank { field("to") }), Event.Hold.Action.CALL)
            "message" -> Prompt(Line(Line.Key.GATE_MESSAGE, field("to"), field("text")), Event.Hold.Action.DRAFT)
            "event" -> Prompt(Line(Line.Key.GATE_EVENT, field("title"), field("start"), field("end"), field("place")), Event.Hold.Action.SHARE)
            "private" -> if (step.bool("off")) Prompt(Line(Line.Key.GATE_PRIVATE_OFF, field("name")), Event.Hold.Action.SHOW_APP) else null
            "forget" -> Prompt(Line(Line.Key.GATE_FORGET, field("note")), Event.Hold.Action.FORGET)
            "pay" -> Prompt(Line(Line.Key.GATE_PAY, details()), Event.Hold.Action.PAY)
            "buy" -> Prompt(Line(Line.Key.GATE_BUY, details()), Event.Hold.Action.BUY)
            "purchase" -> Prompt(Line(Line.Key.GATE_PURCHASE, details()), Event.Hold.Action.BUY)
            "payment" -> Prompt(Line(Line.Key.GATE_PAYMENT, details()), Event.Hold.Action.PAY)
            "install" -> Prompt(Line(Line.Key.GATE_INSTALL, details()), Event.Hold.Action.INSTALL)
            "update" -> Prompt(Line(Line.Key.GATE_UPDATE, details()), Event.Hold.Action.INSTALL)
            "uninstall" -> Prompt(Line(Line.Key.GATE_UNINSTALL, details()), Event.Hold.Action.DELETE)
            "remove" -> Prompt(Line(Line.Key.GATE_REMOVE, details()), Event.Hold.Action.DELETE)
            "delete" -> Prompt(Line(Line.Key.GATE_DELETE, details()), Event.Hold.Action.DELETE)
            else -> null
        }
    }

    /** A service may do these even when no app window can be read. */
    fun grave(step: Step): String? = gravePrompt(step)?.render(Line::toString)

    // A named numeric edit must refer to one field. Never match a box by its current value.
    private val numberEdit = Regex(
        """(?:please )?(?:set|change|adjust|update|make|put) (?:the |my )?(.{1,120}?) (?:(?:to|at) )?([+-]?\d+(?:[.,]\d+)?)(?: ?%| percent)?[.!]?""" +
            """(?:,? (?:but )?(?:do not|don['’]t) change (?:the )?(.{1,120}))?"""
    )
    private val putNumber = Regex("""(?:please )?put ([+-]?\d+(?:[.,]\d+)?)%? (?:in|into) (?:the )?(.{1,120}?)( field| box)?[.!]?""")
    private val noChange = Regex("""(?:please )?(?:do not|don['’]t|never) change (?:the )?(.{1,120})""")

    private fun fieldName(text: String) = Normalizer.normalize(text.flat.lowercase(), Normalizer.Form.NFC)
    // “Price*”, “Amount:” and “Quantity (required)” are called Price, Amount and Quantity. “Not the price: weight” is no price.
    private val behind = Regex("""(?:\s*(?:[(\[（][^()\[\]（）]{1,40}[)\]）]|, ?(?:°?[cf]|kg|g|lbs?|mm|cm|m|km|px|pt|%|sec|min|h|[a-z]{2}d|eur|[$€£¥]|required|optional)))?[\s*:：.…,;?!]*$""")
    private fun matchesField(row: Row, name: String): Boolean {
        val label = fieldName(row.label.ifBlank { row.hint })
        val bare = behind.replace(label.trimStart('*', ' '), "")
        return label.isNotEmpty() && (" $label ".contains(" $name ") || bare.isNotEmpty() && " $bare ".contains(" ${name.trimEnd(':', '*', ' ')} "))
    }

    private val globalVolume = setOf("volume", "sound", "phone volume", "system volume", "media volume", "device volume")
    private val wholeVolume = globalVolume + Answers.phoneVolume
    // "Volume op 40": the bare word is the same in many languages, the word behind it is not.
    private val volumeTo = Regex("""^(volume(?: .{1,60}?)?) (?:${Answers.TO}) (?=[+-]?\d)""")

    // Parse both clauses before matching either control, so a trailing number
    // never becomes the value for the whole request.
    private fun paired(text: String): List<NumberEdit>? {
        if (" and " !in text) return null
        val parts = text.split(" and ", limit = 3)
        if (parts.size != 2) return null
        val first = numberEdit.matchEntire(parts.first()) ?: return null
        val second = numberEdit.matchEntire(parts.last()) ?: numberEdit.matchEntire("set " + parts.last()) ?: return null
        return listOf(first, second).map { NumberEdit(it.groupValues[1], it.groupValues[2]) }
    }

    private val literalLevel = Regex("""(?:please )?(?:(?:type|write)|(?:set|change|update) (?:the |my )?(.{1,120}?) to) ((?:.{1,80} )?volume [+-]?\d+(?:[.,]\d+)?%?)[.!]?""")

    private data class NumberEdit(val name: String, val amount: String)

    internal fun numberName(spoken: String) = singleNumber(spoken)?.name
    internal fun numberAmount(spoken: String) = singleNumber(spoken)?.amount?.toIntOrNull()

    private fun singleNumber(spoken: String): NumberEdit? {
        if (spoken.length > 320 || '\n' in spoken) return null
        val text = fieldName(spoken)
        if (paired(text) != null || literalLevel.matches(text)) return null
        // “The volume box” is a box somewhere, never the sound of the phone.
        putNumber.matchEntire(text)?.let { return NumberEdit(it.groupValues[2] + if (it.groupValues[2] in wholeVolume) it.groupValues[3].takeIf { box -> box == " box" }.orEmpty() else "", it.groupValues[1]) }
        val match = numberEdit.matchEntire(if (text.startsWith("volume ")) "set " + volumeTo.replace(text, "$1 ") else text) ?: return null
        return NumberEdit(match.groupValues[1], match.groupValues[2])
    }

    internal fun volumeChoice(screen: Screen?, name: String): Boolean {
        if (name != "volume" && name != "sound") return false
        return screen?.rows?.any {
            it.enabled && !it.secret && (it.kind.holdsText || it.kind == Kind.SLIDER) &&
                "volume" in words(it.label.ifBlank { it.hint })
        } == true
    }

    private fun editors(s: Screen, name: String) = s.rows.filter {
        it.enabled && !it.secret && (it.kind.holdsText || it.kind == Kind.SLIDER) && matchesField(it, name)
    }
    private fun editor(s: Screen, name: String) = editors(s, name).singleOrNull()

    // “Change Mia's number to 0400 111 222” names the only box for a number on Mia's open card. A telephone number is no amount.
    private val telephone = Regex("""(?:please )?(?:set|change|update) (.{1,120}?) to (\+?\d[\d ()-]{5,}\d)[.!]?""")
    private val called = setOf("phone", "telephone", "number", "mobile")
    private val which = setOf("mobile", "home", "work")
    private val nameWords = setOf("name", "first", "last", "middle", "full", "given", "family", "surname", "nickname")
    private fun telephone(s: Screen, r: Row, value: String?, spoken: String): Boolean {
        if (!book.matches(s.pack) || s.partial || s.dialog != null || spoken.length > 320) return false
        val (name, number) = telephone.matchEntire(fieldName(spoken))?.destructured ?: return false
        fun of(text: String) = letters.findAll(plain(text)).map { if (it.value == "cell") "mobile" else it.value }.toSet()
        fun label(row: Row) = of(row.label.ifBlank { row.hint })
        fun digits(text: String) = text.filterNot { it in " ()-" }
        val said = of(name)
        val boxes = s.rows.filter { it.enabled && !it.secret && it.kind.holdsText && label(it).any { word -> word in called } }
        val kinds = label(r) intersect which
        // The kind can stand on a list of its own beside the box.
        val beside = kinds.ifEmpty { s.rows.filter { it.kind == Kind.POPUP }.flatMap { of(it.label + " " + it.value) }.toSet() intersect which }
        val card = s.rows.filter { it.kind.holdsText && !it.secret && label(it).let { words -> words.isNotEmpty() && nameWords.containsAll(words) } }.flatMap { of(it.value) }
        val who = said - called - which - setOf("s", "the")
        return number.count(Char::isDigit) in 7..15 && digits(number) == digits(value.orEmpty()) && said.any { it in called } &&
            boxes.singleOrNull()?.id == r.id && label(r).all { it in called || it in which } && beside.containsAll(said intersect which) &&
            who.isNotEmpty() && who.all { it in card || it.removeSuffix("s") in card }
    }

    private fun numberConflict(s: Screen, r: Row, value: String?, spoken: String): Boolean {
        if (telephone(s, r, value, spoken)) return false
        val name = numberName(spoken) ?: return false
        return s.partial || editor(s, name)?.id != r.id
    }

    private val level = Regex("""[+-]?\d+(?:[.,]\d+)?""")
    private val sentenceEnd = Regex("""[,.;:!?]+(?= |$)""")
    private fun bare(value: String?) = value?.trim()?.removeSuffix("%")?.trimEnd()?.replace(',', '.')

    /** The numbers that are said there, also in words: "no, make that seven". */
    private fun amounts(text: String): Set<String?> {
        val parts = text.trim().split(" ")
        return level.findAll(text).map { bare(it.value) }.toSet() + parts.indices.flatMap { i ->
            (1..minOf(4, parts.size - i)).mapNotNull { n -> spokenInt(parts.subList(i, i + n).joinToString(" "))?.toString() }
        }
    }

    /** A yes or no cannot say which field is meant, so that is asked for in words.
     * [recent] is earlier talk, which can hold other, cancelled requests. [added]: what the user said while [goal] ran.
     * The field and the amount both have to come from the two of them. */
    internal fun needsField(step: Step, s: Screen, goal: String, recent: List<String>, stopped: Boolean, added: List<String> = emptyList()): Boolean {
        val phone = step.act == "phone" && step.string("act") == "volume"
        val target = when {
            phone -> null
            step.act == "set" -> s.row(step.id)
            step.act == "type" -> s.focused()
            else -> return false
        }
        val value = if (phone) step.int("to")?.toString() else step.string(if (step.act == "type") "text" else "value")
        if (target != null && added.isEmpty() && !appends(step, target) && telephone(s, target, value, goal)) return false
        val more = " " + sentenceEnd.replace(fieldName(added.joinToString(" . ")), " ").flat + " "
        fun inMore(text: String) = text.isNotBlank() && " $text " in more
        val amounts = amounts(more)
        fun amount(edit: NumberEdit) = bare(value).let { it == bare(edit.amount) || it in amounts }
        fun named(row: Row) = fieldName(row.label.ifBlank { row.hint }).let { inMore(it) && editor(s, it)?.id == row.id }
        if (goal.length <= 320 && '\n' !in goal) {
            val text = fieldName(goal)
            if (added.isEmpty()) paired(text)?.let { clauses ->
                if (phone || s.partial || target == null) return true
                val requested = clauses.associate { (editor(s, it.name) ?: return true).id to it.amount }
                return requested.size != clauses.size || bare(requested[target.id]) != bare(value) || appends(step, target)
            }
            // "Set title to Volume 40" names text, not the phone's sound level.
            literalLevel.matchEntire(text)?.let { literal ->
                val name = literal.groups[1]?.value
                val row = if (name == null) s.focused() else editor(s, name)
                return phone || s.partial || target == null || row?.id != target.id && !named(target) ||
                    !target.kind.holdsText || fieldName(value.orEmpty()).let { it != literal.groupValues[2] && !inMore(it) }
            }
        }
        val edits = (listOf(goal) + added).flatMap { said -> said.takeIf { it.length <= 320 && '\n' !in it }?.let { paired(fieldName(it)) } ?: listOfNotNull(singleNumber(said)) }
            // Our own question asks for the name and the value, and "Music volume 40" is both.
            .ifEmpty { listOfNotNull(if (recent.lastOrNull()?.let { it.endsWith(Line.Key.NEED_FIELD.english) || it.endsWith(Line.Key.CLARIFY_VOLUME.english) } == true) singleNumber("set $goal") else null)
                .filter { it.name in wholeVolume || editors(s, it.name).isNotEmpty() } }
        // Compare with this request, even when the planner recalls an earlier value for the same field.
        if (edits.isNotEmpty()) return edits.none { edit ->
            if (!amount(edit)) false
            else if (phone) (listOf(edit.name) + wholeVolume.filter(::inMore)).any { it in wholeVolume && !volumeChoice(s, it) }
            else target != null && !s.partial && (editor(s, edit.name)?.id == target.id || named(target)) && !appends(step, target)
        }

        // "Handylautstärke auf 40" names the phone and the amount, so nothing is left to ask.
        if (phone && value != null && Answers.phoneLevel(goal)?.toString() == value) return false

        val reply = fieldName(goal).trimEnd('.', '!')
        val numeric = bare(value) ?: return false
        if (!level.matches(numeric)) return false
        val named = editors(s, reply)
        val prior = recent.indexOfLast { it.startsWith("user:") && numberName(it.substringAfter(':').trim()) != null }
        val answering = prior >= 0 && prior == recent.size - 2 && recent.last().let { it.startsWith("terp:") || it.startsWith("assistant:") } &&
            recent.last().trimEnd().let { it.last() in "?？؟" || it.endsWith(Line.Key.CLARIFY_VOLUME.english) }
        if (!answering && named.isEmpty() && reply !in globalVolume) return false
        if (stopped || !answering || s.partial) return true
        val (topic, amount) = singleNumber(recent[prior].substringAfter(':').trim()) ?: return true
        if (bare(amount) != numeric) return true
        if (phone) return topic !in globalVolume || reply !in globalVolume && !Answers.phoneVolume(goal) || volumeChoice(s, reply)
        return target == null || named.singleOrNull { matchesField(it, topic) }?.id != target.id
    }

    /** The amount is to stand there alone, not behind the old one. */
    private fun appends(step: Step, target: Row) = (step.act == "type" || step.bool("add")) && target.value.isNotEmpty()

    private fun forbiddenChange(step: Step, s: Screen, goal: String): Boolean {
        if (goal.length > 320 || '\n' in goal) return false
        val text = fieldName(goal).trimEnd('.', '!')
        val name = noChange.matchEntire(text)?.groupValues?.get(1)
            ?: numberEdit.matchEntire(text)?.groups?.get(3)?.value ?: return false
        if (step.act == "phone" && step.string("act") == "volume")
            return name in wholeVolume
        val r = when (step.act) {
            "set" -> s.row(step.id)
            "type" -> s.focused()
            else -> null
        }
        return r != null && (r.kind.holdsText || r.kind == Kind.SLIDER) && matchesField(r, name)
    }

    /** [spoken] is the user's words. [known] is everything else shown to the brain, including earlier screens. [written]: all that this request put into boxes. */
    internal fun riskPrompt(step: Step, s: Screen, typed: Typed? = null, spoken: String = "", known: String = "", written: List<Typed> = listOfNotNull(typed)): Prompt? {
        fun allKnown() = known + "\n" + seen(s)
        fun field(key: String) = step.string(key).orEmpty()
        when (step.act) {
            "timer", "alarm" -> return clock(step, spoken)
            "phone" -> if (plain(field("act")) == "volume") {
                val name = numberName(spoken)
                if (name != null && (name !in wholeVolume || volumeChoice(s, name))) return Prompt(Line(Line.Key.GATE_PHONE_VOLUME))
            } else if (plain(field("act")) == "screenshot") {
                if ('\n' !in spoken && screenshot.matches(spoken.flat)) return null
                return Prompt(if (s.app.isBlank()) Line(Line.Key.GATE_SCREENSHOT_HERE) else Line(Line.Key.GATE_SCREENSHOT_APP, s.app))
            }
            "go" -> return addressPrompt(field("url"), spoken, allKnown())
            "event" -> {
                val details = listOf("title", "place", "start", "end").joinToString(" ") { field(it) }
                return if (carries(details, spoken, allKnown()) ||
                    (words(field("title") + " " + field("place")) - words(spoken)).isNotEmpty()) gravePrompt(step) else null
            }
            "navigate" -> {
                val to = field("to")
                val request = spoken.substringAfterLast('\n')
                // Unquoted shortcuts flatten whitespace and straighten apostrophes.
                return if (mentions(request, to) || mentions(request.flat.replace('’', '\''), to)) null else gravePrompt(step)
            }
            "remember", "routine", "private" -> {
                gravePrompt(step)?.let { return it }
                if (step.bool("list") && step.act == "private") return null
                val name = field(if (step.act == "remember") "note" else "name")
                val goals = step.strings("goals")
                if (step.act == "routine" || (words(name) - words(spoken)).isNotEmpty() ||
                    step.act == "remember" && !keeps.containsMatchIn(plain(spoken)) || step.act == "private" && !hides(name, spoken)) {
                    return when (step.act) {
                        "remember" -> Prompt(Line(Line.Key.GATE_REMEMBER, name), Event.Hold.Action.REMEMBER)
                        "routine" -> Prompt(Line(Line.Key.GATE_ROUTINE, name, goals.joinToString("\n")), Event.Hold.Action.KEEP)
                        else -> Prompt(Line(Line.Key.GATE_PRIVATE_ON, name))
                    }
                }
                return null
            }
            "key" -> return key(step, s, typed, spoken, known)
            "click", "hold", "set", "type" -> {
                val r = if (step.act == "type") s.focused() else s.row(step.id)
                if (r?.secret == true) return Prompt(Line(Line.Key.GATE_USE_PASSWORD, appPlace(s)))
                // Without a control both ask below.
                if (r != null && (step.act == "set" || step.act == "type") && numberConflict(s, r, step.string(if (step.act == "type") "text" else "value"), spoken)) {
                    val first = if (step.act == "type") Line(Line.Key.GATE_TYPE, field("text"), place(s))
                        else Line(Line.Key.GATE_SET, title(r).let { if (it.isBlank()) Line(Line.Key.CONTROL_UNNAMED) else Line(Line.Key.QUOTED, it) }, field("value"), place(s))
                    return question(s, first, if (step.act == "type") Event.Hold.Action.TYPE else Event.Hold.Action.SET, typed, Line(Line.Key.NEED_FIELD))
                }
                if (step.act == "type" || step.act == "set" && r?.kind?.holdsText == true) {
                    val text = field(if (step.act == "type") "text" else "value")
                    if (own(s) || r == null || !r.kind.holdsText || phones(s.pack.lowercase()) && codes(if (appends(step, r)) s.whole(r) + text else text))
                        return question(s, Line(Line.Key.GATE_TYPE, text, place(s)), Event.Hold.Action.TYPE, typed)
                    if (step.act == "set" && !step.bool("add")) {
                        val old = s.whole(r)
                        if (old != text && (old.length > 1500 || old.isNotBlank() && text.isBlank()) && old != typed?.text)
                            return question(s, Line(Line.Key.GATE_REPLACE_CHARS, old.length, title(r), text, place(s)), Event.Hold.Action.REPLACE, typed)
                    }
                    if (maySearch(r.label, r.hint)) return search(s, r, text, spoken, known)
                    return null
                }
                if (r == null) return question(s, Line(Line.Key.GATE_USE_UNIDENTIFIED, place(s)), Event.Hold.Action.NONE, typed)
                return press(step, r, s, typed, spoken, known, written)
            }
            "point", "swipe" -> {
                val on = field("on")
                val where = place(s)
                val (line, action) = when {
                    step.act == "swipe" -> Line(Line.Key.GATE_SWIPE, step.raw["from"].toString(), step.raw["to"].toString(), on, where) to Event.Hold.Action.SWIPE
                    field("how") == "hold" -> Line(Line.Key.GATE_LONG_PRESS_AT, step.int("x").toString(), step.int("y").toString(), on, where) to Event.Hold.Action.HOLD
                    else -> Line(Line.Key.GATE_TAP_AT, step.int("x").toString(), step.int("y").toString(), on, where) to Event.Hold.Action.TAP
                }
                return question(s, line, action, typed)
            }
            // The phone keeps out of TerpPilot's own window by itself. A yes would change nothing.
            "scroll" -> if (own(s)) return null
        }
        return gravePrompt(step)
    }

    /** [spoken] is the user's words. [known] is everything else shown to the brain, including earlier screens. */
    fun risk(step: Step, s: Screen, typed: Typed? = null, spoken: String = "", known: String = ""): String? {
        val prompt = riskPrompt(step, s, typed, spoken, known) ?: return null
        if (step.act !in setOf("click", "hold", "key")) return prompt.render(Line::toString)
        // A screen alone has no display size. Do not infer a recipient from the position of a toolbar.
        val page = Seen.read(s, 0, 0)
        val target = page.row(if (step.act == "key") page.focus else step.id)
        val asked = Facts.read(step, page, target, known)
        return prompt.checked(asked?.takeIf { it.deed == Asked.Deed.SEND }).render(Line::toString)
    }

    private val keeps = Regex("""\b(?:remember|memori[sz]e|note|keep in mind|don['’]?t forget|routine|always|never|save)\b""")
    private const val FILLERS = "(?:(?:the|my|our|a|an|app|apps|page|site|website|in|into|inside|at|on|onto|of|as|to|for|always|also|too) )*"
    private const val LOOKS = "(?:look|looking|read|reading|open|opening|touch|touching|use|using|see|seeing|watch|watching|go|going)"

    // "Don't make it private" and "how do I make it private" ask for nothing.
    private const val ASKS = "(?:^|\n ?|\\b(?:and|then) )(?:(?:please|ok|okay|hey|terp|just|also|now|can you|could you|would you|will you|i want you to|and|then) )*"

    /** "Make Chase private", "never look at Chase". An app that is only named with something else to do there stays as it is: a private one is closed to every later request. */
    private fun hides(name: String, spoken: String): Boolean {
        val app = word.findAll(plain(name)).joinToString(" ") { Regex.escape(it.value) }
        val said = plain(spoken).replace(Regex("(?<=n)['’]t\\b"), "t").replace(Regex("[^\\p{L}\\p{N}\\n]+"), " ")
        return app.isNotEmpty() && Regex("$ASKS(?:make|keep|mark|set|treat|turn|put|add) $FILLERS$app ${FILLERS}private(?: (?:app|apps|list|page|pages|please|now|too|again|from now on|for me|thanks|thank you))*$").containsMatchIn(said.trim()) ||
            app.isNotEmpty() && Regex("^(?:please )?(?:never|stop|dont ever|do not ever|no longer) $LOOKS $FILLERS$app(?: (?:app|again|please|ever|any more|anymore))*$").containsMatchIn(said.trim())
    }
    private const val HELD = """(send|post|submit|publish|shar|reply|tweet|text|messag|call|dial|delete|delet|remove|remov|erase|eras|archive|archiv|""" +
        """buy|order|pay|purchase|purchas|install|uninstall|update|updat|allow|grant|save|sav|clos|quit|forget|remember|open|cancel|change|chang|""" +
        """forward|upload|book|reserv|subscrib)"""
    private val hold = Regex("""\b(?:(?:don['’]?t|do not|never|without|avoid|not to|no)\b(?: \w+){0,3}?(?: (?:actually|really|ever|already))?|(?:and|but|must|should|to) not|neither(?! \w+ed\b)|stop before(?: you)?|hold off(?: on)?) $HELD""")
    private val PLAIN = HELD.replaceFirst("(", "(?:") + "e?\\b"
    // Other words for the same, right after the no.
    private val alike = listOf("""(?:ring|phone)(?:ing)?""" to "call", """(?:clear|discard|trash)(?:ing)?|bin(?:ning)?|throw(?:ing)?(?: \w+){0,2} away|get(?:ting)? rid of""" to "delete",
        """accept(?:ing)?""" to "allow", """spend(?:ing)?(?= (?:\w+ )?money\b)""" to "pay", """writ(?:e|ing)(?= (?:to|back)\b)""" to "text")
        .map { (words, verb) -> Regex("""(\b(?:don['’]?t|do not|never|without|avoid|not to|need to|neither|nor|or) )(?:$words)\b""") to verb }
    /** "Don't worry, just send it" and "why don't you text her" want it. "Don't worry about sending it" and "never mind the text" don't. */
    private val polite = Regex("""\b(?:(?:don['’]?t|do not) (?:worry|mind|wait|hesitate(?: to)?|hurry|rush)|no (?:problems?|worries|rush|hurry)|never ?mind(?: the (?:typos?|mistakes?|spelling))?|(?<=\bwhy )don['’]?t (?:you|we))""" +
        """(?=(?: (?:and|then|just|please))* $PLAIN)""")
    /** What is not there, or not wanted with it: "if there is no message from Mia, text her", "a pizza with no onions and order it". */
    private val missing = Regex("""(?<=\b(?:is|are|was|were|s|have|has|had|got|see) )no (?:new )?(?:messages?|reply|replies|texts?|calls?|posts?)(?= (?:from(?! (?:my|our|this|me|us)\b)|yet|so far)\b)|\bwithout (?:any )?text\b(?! messag)|""" +
        """\b(?:with no|without)(?: (?!$HELD)\w+){1,2} (?:and|then)(?= $PLAIN)""")
    /** "I'll send it myself". */
    private val myself = Regex("""\bi(?:['’]?ll| will| want to| would like to|['’]?d rather) $HELD\w* (?:it|that|this|them|those|these|her|him) myself\b""")
    private val unsent = Regex("""\b(?:(?:don['’]?t|do not) want (?:\w+ ){1,3}?(?:to be )?|(?:should|must)(?: not|n['’]?t) be )sent\b|\b(?:leave|keep) (?:it|this|that) as (?:a )?draft\b""")
    private val named = setOf("the", "a", "an", "my", "your", "his", "her", "our", "their", "any", "this", "that", "these", "those", "last", "new", "old")
    /** [deed]: "don't message her" and not "don't read my messages". */
    private class Held(val verb: String, val deed: Boolean)
    /** "Don't call or text her" rules out both, and "never delete, post or send anything" all three. After "don't save it, text Mia" the text is wanted. */
    private val holdToo = Regex("""^\w*(?: \w+){0,2}?(?:,? (?:or|nor)(?: to)?|,(?= [a-z]+(?:, [a-z]+)*,? (?:or|nor) [a-z]+)) $HELD""")
    private fun heldBack(said: String): List<Held> {
        val goal = alike.fold(polite.replace(missing.replace(said, "none"), "ok")) { text, (words, verb) -> words.replace(text, "$1$verb") }
        return hold.findAll(goal).flatMap { first ->
            generateSequence(first.groupValues[1] to first.range.last + 1) { (verb, end) ->
                // "Don't forget to call or text" wants both.
                if (verb == "forget") null else holdToo.find(goal.substring(end))?.let { it.groupValues[1] to end + it.range.last + 1 }
            }.map { (verb, end) ->
                val before = goal.substring(0, end - verb.length).trim().substringAfterLast(' ')
                Held(verb, before !in named && goal.substring(end).takeWhile(Char::isLetter) in setOf("", "e", "ing"))
            }
        }.toList() + myself.findAll(said).map { Held(it.groupValues[1], true) } + if (unsent.containsMatchIn(said)) listOf(Held("send", true)) else emptyList()
    }

    private val stays = Regex("""\b(?:don['’]?t|do not|never|without|not to|no need to)\b(?: \w+){0,3}? (?:chang(?:e|ing)|touch(?:ing)?|(?:turn|switch|flip)(?:ing)?|toggl(?:e|ing))((?: [\p{L}\p{N}-]+){1,5})""")
    private val whatever = setOf("it", "this", "that", "them", "these", "those", "any", "anything", "something", "everything", "things", "setting", "settings", "switches")
    private val both = Regex("""\b(?:on (?:or|and) off|off (?:or|and) on)\b""")
    /** "Don't change anything" and "don't turn the wifi off" are about a switch too, and its name says nothing of that. */
    private fun untouched(step: Step, row: Row, goal: String): Boolean {
        if (step.act !in setOf("click", "hold", "set") || row.kind != Kind.CHECKBOX && row.kind != Kind.RADIO) return false
        val to = if (step.act == "set") mapOf("on" to true, "true" to true, "off" to false, "false" to false)[plain(step.string("value").orEmpty())]
            else if (row.kind == Kind.RADIO) true else row.selected?.not()
        val name = plain(title(row)).filter(Char::isLetterOrDigit)
        return stays.findAll(goal).any { found ->
            val said = found.groupValues[1].trim().split(' ')
            // "Turn on the dark theme but don't change anything else" wants one of them.
            if (said.any { it in setOf("else", "other", "others", "rest") }) return@any false
            val way = if (both.containsMatchIn(found.groupValues[1])) null else said.firstOrNull { it == "on" || it == "off" }
            (way == null || to == null || to == (way == "on")) &&
                said.any { it in whatever || it.length > 2 && it != "the" && it.filter(Char::isLetterOrDigit) in name }
        }
    }

    private val ownNo = Regex("""(?:^(?:no,? )?(?:don['’]?t|do not)|\bwithout) (\w+)""")
    private val twice = Regex("""\b(?:don['’]?t|do not|never|not to|no)(?: \w+){1,6}? without\b""")
    private val codeNo = Regex("""\b(?:dont|don t|do not|without) \w+""")
    /** "Don't save" and "Close without saving" are what "don't save it" asks for. "Don't close it without saving" asks for the opposite. */
    private fun agrees(step: Step, row: Row, more: List<String>, verbs: Set<String>, goal: String): Boolean {
        fun means(text: String) = words(text).any { a -> verbs.any { a.startsWith(it) } }
        val name = plain(title(row))
        return step.act == "click" && !twice.containsMatchIn(goal) && row.selected == null && row.kind != Kind.CHECKBOX && row.kind != Kind.RADIO &&
            ownNo.findAll(name).any { means(it.groupValues[1]) } && !means((more.map { ownNo.replace(plain(it), " ") } + ownNo.replace(name, " ") + codeNo.replace(code(row), " ") + row.url).joinToString(" "))
    }

    private val place = Regex("""(?:(?:my|your|all|the|new|newest|recent|older|other) )*(?:(?:sent )?messages|orders|posts|calls|texts|replies|updates|payments|shared(?: with (?:me|you)| by (?:me|you)| (?:albums?|files|photos|folders?))?|""" +
        """saved(?: (?:posts|places|items))?|call (?:history|log)|order (?:history|status|details)|payment (?:methods|history)|check for updates)(?:\W+\d+)?""")
    /** "Read my messages but don't send anything": Messages only leads there. Not after "don't read my messages". */
    private fun leadsTo(step: Step, row: Row, s: Screen) = step.act == "click" && s.dialog == null && row.kind != Kind.CHECKBOX && row.kind != Kind.RADIO &&
        place.matches(plain(title(row))) && riskPrompt(step, s) == null

    private val with = Regex("""\b(?:to|with|from) (\p{L}{2,})\b|\b(\p{L}{2,})['’]s\b""")
    private val nobody = setOf("the", "my", "me", "her", "him", "them", "it", "this", "that", "all", "every", "everyone", "everybody", "anyone", "anybody", "someone", "somebody", "today", "let", "what", "who", "there", "group", "status", "story", "channel")
    private val heldPart = Regex("""\b(?:don['’]?t|do not|never|without|not to)\b[^,.;]*""")
    private val at = Regex("""(?:\d{1,2}[:.]\d{2}(?: ?[ap]\.?m\.?)?|now|just now|\d{1,2} ?(?:m|h|d|w|mins?|minutes?|hrs?|hours?|days?)(?: ago)?|yesterday|(?:mon|tue|wed|thu|fri|sat|sun)(?:day|sday|nesday|rsday|urday)?|\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\p{L}* \d{1,2}|\d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\p{L}*)""")

    /**
     * In a list of chats "Mia, Please text me later, 10:42" opens the one with Mia. What stands behind her name is her message and no command:
     * then this is the row's name without it. Only for somebody the user wants something of, with the time at the end as such a list has it, and
     * not where there is a box for a message: there it could be an answer.
     */
    private fun chatWith(step: Step, row: Row, s: Screen, said: String): String? {
        if (step.act != "click" || row.kind != Kind.ROW || row.web || row.selected != null || s.dialog != null || !chat.containsMatchIn(s.pack.lowercase()) ||
            // “Forward to” and “Share with” show the same people.
            plain(s.title).let { it.isNotEmpty() && it != plain(s.app) } || s.rows.any { it.kind.holdsText && !searches(it.label, it.hint) || it.kind == Kind.TEXT && ("forward" in words(it.label) || grave(it.label, s)) }) return null
        val parts = title(row).split(", ")
        if (parts.size < 3 || !at.matches(plain(parts.last()))) return null
        val people = with.findAll(heldPart.replace(said, " ")).map { it.groupValues[1] + it.groupValues[2] }.toSet() - nobody
        // “Unread, Mia, …”. In “Tom, Mia, …” it is Tom who wrote.
        val i = parts.indexOfFirst { plain(it) !in setOf("", "unread", "new", "pinned", "online", "active now") }
        val name = parts.getOrNull(i)?.takeIf { it.none(Char::isDigit) }?.let { part -> letters.findAll(plain(part)).map { it.value }.toList() }.orEmpty()
        return if (name.size !in 1..3 || name.first() !in people || i >= parts.size - 2 || riskPrompt(step, s) != null) null else parts.take(i + 1).joinToString(", ")
    }

    private val instead = Regex("""\b(?:don['’]?t|do not) (send (?:it|this|that|them)) to (\p{L}+)[,.;]? (?:(?:but|just|please) )*send (?:it|this|that|them) to (\p{L}+)""")
    /** "Don't send it to Tom, send it to Mia": only where Mia stands on the page, not just in the message, and Tom doesn't. Sending still asks. */
    private fun corrected(step: Step, s: Screen, goal: String): String = instead.replace(goal) { found ->
        val (what, not, to) = found.destructured
        fun there(rows: List<Row>) = words(s.title + " " + rows.filterNot { it.secret }.joinToString(" ") { it.label + " " + it.value } + " " + s.dialog.orEmpty().joinToString(" "))
        if (not != to && to in there(s.rows.filter { it.kind != Kind.AREA }) && not !in there(s.rows) && !s.partial && riskPrompt(step, s) != null) "$what to $to" else found.value
    }
    private val related = listOf(
        setOf("send", "post", "submit", "publish", "share", "reply", "tweet", "text", "message", "resend", "forward"),
        setOf("delete", "remove", "erase", "trash", "discard", "wipe", "purge", "clear", "uninstall", "forget"),
        setOf("upload"), setOf("book", "reserve"), setOf("call", "dial"), setOf("buy", "order", "pay", "purchase", "checkout", "subscribe", "bid"),
        setOf("allow", "grant", "approve", "accept", "agree", "authorize"), setOf("close", "quit"),
        setOf("save"), setOf("update"), setOf("change"), setOf("archive")
    )

    private val ruledOutKeys = mapOf(
        "send" to Line.Key.RULED_OUT_SEND, "post" to Line.Key.RULED_OUT_POST, "submit" to Line.Key.RULED_OUT_SUBMIT,
        "publish" to Line.Key.RULED_OUT_PUBLISH, "share" to Line.Key.RULED_OUT_SHARE, "reply" to Line.Key.RULED_OUT_REPLY,
        "tweet" to Line.Key.RULED_OUT_TWEET, "text" to Line.Key.RULED_OUT_TEXT, "message" to Line.Key.RULED_OUT_MESSAGE,
        "call" to Line.Key.RULED_OUT_CALL, "dial" to Line.Key.RULED_OUT_DIAL, "delete" to Line.Key.RULED_OUT_DELETE,
        "remove" to Line.Key.RULED_OUT_REMOVE, "erase" to Line.Key.RULED_OUT_ERASE, "archive" to Line.Key.RULED_OUT_ARCHIVE,
        "buy" to Line.Key.RULED_OUT_BUY, "order" to Line.Key.RULED_OUT_ORDER, "pay" to Line.Key.RULED_OUT_PAY,
        "purchase" to Line.Key.RULED_OUT_PURCHASE, "install" to Line.Key.RULED_OUT_INSTALL, "uninstall" to Line.Key.RULED_OUT_UNINSTALL,
        "update" to Line.Key.RULED_OUT_UPDATE, "allow" to Line.Key.RULED_OUT_ALLOW, "grant" to Line.Key.RULED_OUT_GRANT,
        "save" to Line.Key.RULED_OUT_SAVE, "close" to Line.Key.RULED_OUT_CLOSE, "quit" to Line.Key.RULED_OUT_QUIT,
        "forget" to Line.Key.RULED_OUT_FORGET, "remember" to Line.Key.RULED_OUT_REMEMBER, "open" to Line.Key.RULED_OUT_OPEN,
        "cancel" to Line.Key.RULED_OUT_CANCEL, "change" to Line.Key.RULED_OUT_CHANGE,
        "forward" to Line.Key.RULED_OUT_SEND, "upload" to Line.Key.RULED_OUT_SHARE, "book" to Line.Key.RULED_OUT_ORDER,
        "reserve" to Line.Key.RULED_OUT_ORDER, "subscribe" to Line.Key.RULED_OUT_BUY,
    )
    /** These rule out only themselves: "don't forward it" still wants the answer, and "don't forget to delete it" wants it deleted. */
    private val itself = mapOf("forget" to setOf("forget"), "forward" to setOf("forward"), "subscrib" to setOf("subscribe"))

    private val draftRequest = Regex("""^(?:please )?(?:draft\b|(?:write|create|prepare|make) (?:me )?(?:a )?draft\b)""")
    // What was added while it ran stands behind " . ". There "send it" alone is enough.
    private val sendDraft = Regex("""\b(?:and|then) (?:send|post|publish|submit)(?: it| the draft)?[.!]?(?:$| \. )|""" +
        """ \. (?:(?:ok|okay|yes|now|please|just|and|then|go ahead and|you can)[, ]+)*(?:send|post|publish|submit)(?: (?:it|that|this|the draft))?(?: (?:now|please|to \p{L}+))*[.!]?(?:$| \. )""")
    private val reaching = setOf("click", "hold", "key", "point", "swipe")
    private val composes = Regex("""\b(?:write|draft|compose|type)\b""")
    private val opensDraft = Regex("""(?:new )?(?:message|text)""")
    private val opensReply = Regex("""reply(?: (?:to )?all)?""")
    /** A draft has to begin somewhere: "New message" on a page where nothing is written yet sends nothing. "Reply" is asked about, as always, where only the word "draft" speaks against it. */
    private fun beginsDraft(step: Step, row: Row?, s: Screen, said: String, implied: Boolean): Boolean {
        if (row == null || step.act != "click" || s.dialog != null || !composes.containsMatchIn(said) || row.kind == Kind.CHECKBOX || row.kind == Kind.RADIO ||
            s.rows.any { it.kind.holdsText && it.value.isNotBlank() }) return false
        val name = plain(title(row))
        val prompt = riskPrompt(step, s)
        return opensDraft.matches(name) && prompt == null || implied && opensReply.matches(name) && "reply" in words(said) && prompt != null
    }

    /** Keep an explicit refusal even if a plan changes how it tries to get there. */
    internal fun ruledOutLine(step: Step, s: Screen, goal: String): Line? {
        val said = corrected(step, s, plain(goal))
        if (goal.split(" . ").any { forbiddenChange(step, s, it) } || s.row(step.id)?.let { untouched(step, it, said) } == true) return Line(Line.Key.RULED_OUT_CHANGE)
        // Composing a draft permits editing and opening a draft, never an implicit send.
        val spoken = heldBack(said)
        val refusals = spoken + if (step.act in reaching && draftRequest.containsMatchIn(said) && !sendDraft.containsMatchIn(said))
            listOf(Held("send", true)) else emptyList()
        if (refusals.isEmpty()) return null
        // Only the exact, fully quoted draft can contain a refusal as its text. Sending it is a separate action.
        if (step.act == "message" && Reflexes.read(goal, null, emptyList()) == Move.Do(listOf(step))) return null
        val enter = step.act == "key" && PhoneKey.of(step.string("keys").orEmpty()) == PhoneKey.ENTER
        val row = when {
            enter -> s.focused()
            step.act in setOf("click", "hold", "set") -> s.row(step.id)
            else -> null
        }
        if (row != null && row.kind.holdsText && !enter) return null
        val effects = when (step.act) {
            "key" -> if (enter) "send" else step.string("keys").orEmpty()
            "point", "swipe" -> step.string("on").orEmpty()
            "click", "hold" -> ""
            "set" -> "change " + step.string("value").orEmpty()
            "go" -> "open " + step.string("url").orEmpty()
            "phone" -> step.string("act").orEmpty()
            "timer" -> if (step.string("cancel") != null) "cancel" else ""
            "type", "mark", "wait", "look", "answer", "done" -> return null
            else -> step.act
        }
        // A prefix hides the verb from the refusal check. Only expand complete tokens.
        val more = if (row == null) emptyList() else words(code(row)).mapNotNull { prefixedAction.matchEntire(it)?.groupValues?.get(1) } + secondaryActions(row, s)
        fun names(shown: String) = buildString {
            append(effects)
            if (row != null && !row.kind.holdsText) {
                append(" ").append(shown).append(" ").append(code(row)).append(" ").append(row.url)
                for (action in more) append(" ").append(action)
                if (!denies.matches(plain(title(row)))) s.dialog?.forEach { append(" ").append(it) }
            }
        }
        val all = words(names(row?.let(::title).orEmpty()))
        val chat = row?.let { chatWith(step, it, s, said) }?.let { words(names(it)) }
        val leads = row != null && refusals.any { it.deed } && leadsTo(step, row, s)
        val begins = refusals.any { it.verb == "send" } && beginsDraft(step, row, s, said, spoken.isEmpty())
        for (held in refusals) {
            val verb = held.verb
            if (leads && held.deed || begins && verb == "send") continue
            // "Write to Mia but don't send it" wants the draft. This step only opens one, and a press on Send is refused on its own.
            if (step.act == "message" && verb in setOf("send", "post", "submit", "publish")) continue
            val actions = if (chat != null && held.deed) chat else all
            val same = itself[verb] ?: related.firstOrNull { group -> group.any { it.startsWith(verb) } } ?: emptySet()
            if (row != null && agrees(step, row, more, same + verb, said)) continue
            // A book is not a booking.
            val hit = actions.any { a -> if (verb == "book" || verb == "reserv") a in same else a.startsWith(verb) || same.any { a.startsWith(it) } } ||
                "call" in same && row != null && number.matches(plain(title(row))) ||
                "allow" in same && row != null && permission.containsMatchIn(s.pack) && !denies.matches(plain(title(row)))
            val uncertain = verb != "forget" && (step.act in setOf("swipe", "point") ||
                row != null && !row.kind.holdsText && (unknown(row) || proceeds.containsMatchIn(plain(title(row)))) &&
                riskPrompt(step, s) != null)
            if (hit || uncertain) {
                val word = same.firstOrNull { it.startsWith(verb) } ?: verb
                return Line(ruledOutKeys.getValue(word))
            }
        }
        return null
    }

    /** Keep an explicit refusal even if a plan changes how it tries to get there. */
    fun ruledOut(step: Step, s: Screen, goal: String): String? = ruledOutLine(step, s, goal)?.toString()
}

package terp.core

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import java.net.URI
import java.net.URLDecoder
import java.text.Normalizer
import kotlin.math.roundToInt

/** Decisions are made here. Screen text can add a reason to ask, never give permission. */
object Gate {
    data class Typed(val box: String, val text: String)

    private val hidden = Regex("""\p{Cf}""")
    private val marks = Regex("""\p{M}+""")
    private val spaces = Regex("""[\s\p{Z}_]+""")
    private val camel = Regex("""(?<=[a-z0-9])(?=[A-Z])""")
    private val word = Regex("""[\p{L}\p{N}]+""")

    internal fun plain(text: String): String {
        val letters = Normalizer.normalize(text.lowercase(), Normalizer.Form.NFKD)
        val visible = marks.replace(hidden.replace(letters, ""), "")
        return spaces.replace(Normalizer.normalize(visible, Normalizer.Form.NFC), " ").trim()
    }

    // “Post” sends something. “Like this post” does not.
    private val strong = Regex("""\b(delete|remove|erase|discard|clear all|uninstall|send|publish|pay|buy|purchase|checkout|check out|place order|withdraw|sell|sign out|log out|shut ?down|overwrite|replace all|authorize|approve|deactivate|unsubscribe|unfriend|wipe|factory reset|go live|place (?:the |your |my )?order|order now|cancel (?:my |your |the )?(?:subscription|membership|plan|order|account|booking)|close (?:my |your |the )?account|don['’]t save|revert|to (?:the )?(?:trash|bin)|authorise|log ?out|signout|install|update|archive|clear (?:history|cache|data|cookies|everything|storage|browsing data)|do not save|force stop|format (?:disk|sd card)|schedule (?:payment|transfer)|finish (?:booking|payment)|request to book|digitally sign|video call|voice call|phone call|1[- ]tap|one[- ]tap|allow|while using the app|only this time|share (?:with|it|this|my|your|screen|location)|tap to (?:call|share|post|submit)|slide to (?:call|share|post|submit)|paper ?(?:air)?plane|waste ?basket)\b""")
    private val first = Regex("""^\W*(?:(?:yes|ok|okay|confirm|and|permanently|now)\W+){0,5}(empty|reset|submit|post|repost|share|reply|transfer|trade|restart|install|allow|always allow|grant|merge|push|deploy|run|trash|bin|replace|confirm|accept|agree|tweet|swap|bid|donate|subscribe|move to trash|force quit|quit|call(?! (?:log|history|forwarding|settings|recordings?)\b)|dial|book|block(?! ?quote)|leave|forget|invite|disconnect|reserve|rent for|apply now|forward (?:now|to)|sign(?! ?(?:in|up|language)\b)|order(?! by| history| status| details))\b""")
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

    // The last group also appears in the middle of a word. Keep the original scripts as well as folded forms.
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
            """archiver|arquivar|archivia|archiveren|archiwizuj|arsivle|архивировать|arkivera|llamar|appeler|anrufen|chiama|ligar|""" +
            """bel nu|звонить)(?![\p{L}\p{N}])|למחוק|""" +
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

    fun label(name: String): Boolean {
        val n = plain(name)
        return strong.containsMatchIn(n) || first.containsMatchIn(n) || longer.containsMatchIn(n) ||
            outside.containsMatchIn(n) || alone.matches(n) || abroad.containsMatchIn(n) || abroad.containsMatchIn(name.lowercase())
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
    // A key with its own letters. “2 Ben” is somebody on a list of short numbers.
    private val dialKey = Regex("""(?:[0-9](?:\W+(?:a ?b ?c|d ?e ?f|g ?h ?i|j ?k ?l|m ?n ?o|p ?q ?r ?s|t ?u ?v|w ?x ?y ?z))?|[*#]|one|two|three|four|five|six|seven|eight|nine|zero|star|pound|hash|backspace)\W*""")
    // Where Android asks which app or person receives something.
    private val receivers = Regex("""intentresolver|chooser|sharelive|mishare|^android$""")
    private val quickShare = Regex("""\b(?:quick|nearby) share\b""")
    private val codeAction = Regex("""\b(?:send|submit|post|reply|publish|tweet|repost|share|delete|trash|remove|destroy|discard|checkout|purchase|buy|pay|logout|signout|install|uninstall|update|call|dial|dialpad fab|archive|allow|approve|confirm|grant|accept|permission allow|subscribe|forward|transfer|donate|order|payment|sos|emergency|unlock|power off|(?:block|report|leave|unfriend|exit) (?:btn|button|fab|group|chat|user|contact|spam))\b""")
    private val prefixedAction = Regex("""(?:btn|fab|action|icon|button)(send|call|delete|submit|buy|pay|share|allow|install)""")
    private val codeEnds = Regex("""(?:send|call|delete|submit|buy|pay|share|allow|install)(?:btn|button|icon)""")
    private val receiver = Regex("""^(?:to|cc|bcc|from|recipient|recipients|phone number|calling|sending to|message to|chat with|reply to|attached|attachment|subject|guests|attendees)\b""")
    private val header = Regex("""\b(?:recipient|recipients|chat title|conversation title|contact name|recipient name|toolbar title|chat header|conversation name|display name|thread title|phone number|contact chip)\b""")
    private val afterWriting = Regex("""(?:add (?:a )?)?(?:comment|answer|invite|respond|ask|say it|add reply|chat|call|sign up|register|join|create (?:an? |my |your )?account)""")

    private fun actionCode(id: String) = codeAction.containsMatchIn(id) ||
        prefixedAction.containsMatchIn(id) || codeEnds.containsMatchIn(id)

    // A harmless label can hide an action disclosed by the control's hint or value.
    private fun secondaryActions(r: Row, s: Screen): List<String> {
        if (r.secret || r.hint.isBlank() && r.value.isBlank()) return emptyList()
        val name = title(r)
        return listOf(r.hint, r.value).filter { it.isNotBlank() && it != name && grave(it, s) }
    }

    private fun code(r: Row) = plain(camel.replace(r.code.substringAfterLast('/'), " "))
    private fun title(r: Row) = r.label.ifBlank { r.hint }.ifBlank { if (r.secret || r.kind.holdsText) "" else r.value }
    private fun app(s: Screen) = s.app.ifBlank { "this app" }
    private fun own(s: Screen) = s.pack.equals("com.onlyterp.terppilot", true) || s.pack.startsWith("com.onlyterp.terppilot.")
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
    fun address(url: String, spoken: String, known: String = ""): String? =
        if (asks(url, spoken, known)) "Open “$url” and give the site everything in this address?" else null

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

    private fun searches(name: String, hint: String): Boolean {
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

    private fun search(s: Screen, field: Row?, text: String, spoken: String, known: String): String? {
        val other = known + "\n" + seen(s, field)
        return when {
            scheme.containsMatchIn(text) || webAddress.matches(text) -> address(text, spoken, other)
            carries(text, spoken, other) -> "Search for “$text” in ${app(s)}?"
            else -> null
        }
    }

    private const val currency = """(?:(?:us|au|nz|ca|hk)?\p{Sc}|usd|aud|eur|gbp|chf|pln|zł|sek|nok|dkk|kr|uah|brl|inr|idr|vnd|jpy|cny|krw|rub)"""
    private val money = Regex("""$currency\s?\p{Nd}|\p{Nd}\s?$currency""")
    private val checkoutLabels = listOf("Pago", "Pagar", "Paiement", "Pagamento", "Betaling", "Płatność", "Betalning",
        "Ödeme", "Оплата", "お支払い", "결제", "付款", "支付", "الدفع", "भुगतान", "Pembayaran", "Thanh toán")
        .joinToString("|") { Regex.escape(plain(it)) }
    private val payment = Regex("""\b(?:$checkoutLabels|google pay|gpay|payment|checkout|kasse|pay now|1[- ]tap|one[- ]tap|card number|billing|cvc|cvv|agree to pay|be charged)\b""")
    // A price on its own is a buy button.
    private const val amount = """\p{Nd}[\p{Nd}.,٫٬]*"""
    private val price = Regex("""\W*(?:from )?(?:$currency\s?$amount|$amount\s?$currency)(?:\s?/\s?(?:mo|month|yr|year|week))?\W*""")
    private fun paying(s: Screen): Boolean {
        val text = plain(s.title + " " + s.rows.filterNot { it.secret }.joinToString(" ") { it.label })
        return payment.containsMatchIn(text) || s.pack.contains("wallet") ||
            (s.pack == "com.android.vending" || "google play" in text) && money.containsMatchIn(text)
    }

    // Preserve the whole draft, even when accessibility provided only a preview.
    private fun question(s: Screen, action: String, typed: Typed?): String = buildString {
        append(action).append(" in ").append(if (own(s)) "my own window" else app(s))
        if (s.title.isNotBlank() && s.title != s.app) append(" (“").append(s.title).append("”)")
        append('?')
        val context = linkedSetOf<String>()
        context.addAll(s.dialog.orEmpty().filter { it.isNotBlank() })
        var written = false
        for (r in s.rows) {
            if (r.secret) continue
            val name = title(r)
            if (r.kind.holdsText) {
                val whole = s.whole(r)
                if (whole.isNotEmpty()) {
                    context.add(name.ifBlank { "Text" } + " — “$whole”")
                    written = true
                }
            } else if (r.selected == true || money.containsMatchIn(plain(name)) ||
                receiver.containsMatchIn(plain(name)) || number.matches(name) || header.containsMatchIn(code(r))) {
                context.add(listOf(name, r.value).distinct().filter { it.isNotBlank() }.joinToString(" "))
            }
        }
        if (!written && typed != null && typed.text.isNotEmpty() && s.rows.none { it.secret }) {
            context.add(typed.box.ifBlank { "Text" } + " — “${typed.text}”")
        }
        for (line in context) if (line.isNotBlank()) append('\n').append(line)
        if (s.partial) append("\nI could not read all of this window.")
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
    private fun telephone(name: String) = phoneLike.findAll(date.replace(name, " ; ")).any {
        val groups = it.value.split(apart).filter(String::isNotEmpty)
        val count = groups.sumOf(String::length)
        count in 7..15 && when {
            it.value.first() in "+(0" -> true
            groups.size == 1 -> count >= 10
            // 1.234.567 is an amount, 1 800 555 0100 is not.
            groups.drop(1).all { g -> g.length == 3 } -> (count == 9 || groups.first().length > 3) && '.' !in it.value
            else -> groups.drop(1).all { g -> g.length >= 2 }
        }
    }

    private fun unknown(r: Row): Boolean {
        val n = plain(title(r))
        return anonymous.matches(n) || word.find(n) == null
    }

    private fun press(step: Step, r: Row, s: Screen, typed: Typed?, spoken: String, known: String): String? {
        val n = title(r)
        val name = plain(n)
        val id = code(r)
        val pack = s.pack.lowercase()
        val set = step.act == "set"
        val value = step.string("value").orEmpty()
        val choice = r.kind == Kind.CHECKBOX || r.kind == Kind.RADIO || r.kind == Kind.POPUP
        val identified = actionCode(id)
        val called = when {
            n.isNotBlank() && identified && !label(n) -> "“$n” (marked “$id” by the app)"
            n.isNotBlank() -> "“$n”"
            id.isNotBlank() -> "the unnamed control marked “$id”"
            else -> "a control without a name"
        }
        val what = when {
            set -> "Set $called to “$value”"
            step.act == "hold" -> "Long press $called"
            step.act == "key" -> "Press Enter on $called"
            r.kind == Kind.CHECKBOX -> when (r.selected) {
                true -> "Turn off $called"
                false -> "Turn on $called"
                null -> "Toggle $called"
            }
            else -> "Press $called"
        }
        fun ask(why: String = "") = question(s, what + (if (r.url.isBlank()) "" else " leading to “${r.url}”"), typed) +
            (if (why.isEmpty()) "" else "\n$why")
        val onward = proceeds.containsMatchIn(name) || Verbs.goesOn(n, name)
        if (r.secret) return "Use a password field in ${app(s)}?"
        if (own(s)) return ask()
        if (set && r.kind == Kind.CHECKBOX && r.selected != null) {
            val to = when (plain(value)) {
                "true", "on", "1", "yes", "checked" -> true
                "false", "off", "0", "no", "unchecked" -> false
                else -> null
            }
            if (r.selected == to && !identified && !label(n)) return null
        }
        if (identified) return ask()
        if (r.kind.holdsText && !permission.containsMatchIn(pack)) return null
        if (r.url.isNotBlank() && asks(r.url, spoken, known + "\n" + seen(s, r), link = true)) return ask()
        val secondary = secondaryActions(r, s)
        if (secondary.isNotEmpty()) return ask("The control also says “" + secondary.distinct().joinToString("”, “") + "”.")
        // “No” under a message is an answer. In a question of the app it is a refusal.
        if (Verbs.reply(name) && (chats(s) || s.dialog == null && pack.endsWith(".systemui"))) return ask("This can be an answer that is sent at once.")
        // A device or contact can be named “Cancel”. A Cancel button still declines.
        if (r.kind == Kind.ROW && (pack.endsWith(".sharelive") || quickShare.containsMatchIn(plain(s.title))))
            return ask("This can choose who receives it.")
        if (launcher.containsMatchIn(pack) && (r.kind == Kind.ROW || shortcut.containsMatchIn(id)))
            return ask("A shortcut can call or run a routine.")
        // A share target can have the same name as a tab, such as “Messages”.
        if (pack.endsWith(".intentresolver") && r.kind == Kind.ROW && id == "item") return ask("This can choose who receives it.")
        // Suggested replies are unmarked buttons beside the notification's Reply action.
        if (pack.endsWith(".systemui") && r.kind == Kind.BUTTON && id.isEmpty() &&
            s.rows.any { it.code == "reply_icon_action" || it.code == "action0" }) return ask("This can be an answer that is sent at once.")
        // In “Cancel your subscription?” the Cancel button can confirm the action.
        val verb = name.trimEnd('.', '!', '…')
        if (verb in setOf("cancel", "cancelar", "annuler", "annulla") && s.dialog.orEmpty().any {
                val prompt = plain(it).removePrefix("¿").trimStart()
                prompt.startsWith("$verb ") && label(it)
            }) return ask()
        if (denies.matches(name) || name in s.tongue.refuses) return null
        if (permission.containsMatchIn(pack)) return ask()
        if (onward && (pack.endsWith(".emergency") || pack.endsWith(".safetyassurance"))) return ask()
        if (pack.endsWith(".routines") && (name == "play" || onward || unknown(r))) return ask()
        if (settings(s) && (r.selected != null || onward || guards.containsMatchIn(name))) return ask()
        if (pack.endsWith(".systemui") && (choice || quick.containsMatchIn("$name $id ${plain(s.title)}") || unknown(r))) return ask()
        if (choice || r.kind == Kind.SLIDER || "switch" in id || r.kind == Kind.MENU ||
            r.kind == Kind.ROW && (r.selected != null || r.web || settings(s))) {
            if (protects(s, "$name $id") || set && (grave(value, s) || protects(s, value))) return ask()
        }
        if (set && grave(value, s)) return ask()
        if (s.dialog.orEmpty().any { serious(it, s) }) return ask()
        if (number.matches(name) && name.count(Char::isDigit) >= 3 && !date.matches(name)) return ask()
        val unnamed = unknown(r) && !(dialer.containsMatchIn(pack) && step.act == "click" && dialKey.matches(name))
        if ((unnamed || onward) && (dialer.containsMatchIn(pack) ||
            store.containsMatchIn(pack) || paying(s) || serious(s.title, s) && s.dialog != null)) return ask()
        if (grave(n, s)) return ask()
        if (r.kind == Kind.BUTTON && price.matches(name)) return ask()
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

    /** A chat with its box for a message open. */
    private fun chats(s: Screen) = chat.containsMatchIn(s.pack.lowercase()) && s.rows.any { it.kind.holdsText && !it.secret && !searches(it.label, it.hint) }
    private val launcher = Regex("""launcher|trebuchet|quickstep|\.home$""")
    private val shortcut = Regex("""\b(?:widget|shortcut)\b""")
    private val rings = Regex("""(?:video|audio|voice|voice chat|video chat)\W*""")

    // In these address books a tap on somebody's name opens the card with the numbers. Elsewhere it can call.
    private val book = Regex("""com\.google\.android\.contacts|com\.samsung\.android\.app\.contacts""")
    private val line = Regex("""\b(?:mobile|home|work|main|phone|other|video|voice|call|redial)\b""")
    private val letters = Regex("""\p{L}+""")

    /** The name of somebody in the address book, and the user named that person. */
    private fun card(r: Row, s: Screen, n: String, name: String, pack: String, spoken: String): Boolean {
        if (r.kind != Kind.ROW || s.dialog != null || !book.matches(pack) || n.any { it.isDigit() || it in ",;:•·\n" } || line.containsMatchIn(name)) return false
        val words = letters.findAll(name).map { it.value }.toList()
        return words.size in 1..4 && words.first().length > 1 && words.first() in letters.findAll(plain(spoken)).map { it.value }
    }

    /** Why a press needs a yes although its name says nothing: one tap in such a place can call, send or share. */
    private fun unclear(step: Step, r: Row, s: Screen, n: String, name: String, pack: String, typed: Typed?, spoken: String): String? {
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
            return if (step.act == "hold" || !page && !dialKey.matches(name) && !card(r, s, n, name, pack, spoken)) "In this app one tap can start a call." else null
        }
        if (telephone(name) && !(content && words > 7 && chat.containsMatchIn(pack))) return "This can start a call."
        if (shares && !easy) return "This can choose who receives it."
        if (pack.endsWith(".systemui") && !easy && !content) return "One tap here can answer or send at once."
        if (chat.containsMatchIn(pack) && r.kind != Kind.TAB) {
            if (name.startsWith("answer")) return "This can answer a call."
            if (r.kind != Kind.ROW && rings.matches(name) || name == "ara" && "tr" in s.tongue.languages) return "This can start a call."
        }
        if (name == "clear" && "calculator" !in pack && s.rows.none { it.kind.holdsText && it.value.isNotBlank() && searches(it.label, it.hint) })
            return "This can remove something."
        // To attach is not to send: that asks later.
        if (easy || content || r.kind == Kind.TAB || !strict && r.kind != Kind.ROW && name.startsWith("attach ")) return null
        val opensPage = r.kind == Kind.LINK && r.url.isNotBlank()
        val writing = s.rows.any {
            it.kind.holdsText && !it.secret && !searches(it.label, it.hint) && (chat.containsMatchIn(pack) ||
                (it.value.isNotBlank() || !typed?.text.isNullOrBlank()) && plain(it.label + " " + it.hint).let { box ->
                    // A box of several lines, or one that does not say what it is for, can be a message as well.
                    writes.containsMatchIn(box) || writesAbroad.containsMatchIn(box) || r.kind != Kind.ROW && (it.kind == Kind.AREA || box.isBlank()) })
        }
        if (writing && !opensPage) return "I do not know this button. It may send something."
        // On the home screen a tap opens an app, whatever its name means.
        val opensApp = step.act == "click" && launcher.containsMatchIn(pack)
        if ((s.tongue.unfamiliar || Tongue.strange(n)) && !opensPage && !opensApp) return "I do not know this name, so I ask."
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

    private fun key(step: Step, s: Screen, typed: Typed?, spoken: String, known: String): String? {
        val key = PhoneKey.of(step.string("keys").orEmpty()) ?: return null
        if (own(s)) return question(s, "Press ${key.word}", typed)
        if (key != PhoneKey.ENTER) return null
        val r = s.focused()
        if (r?.secret == true) return "Press Enter in a password field in ${app(s)}?"
        if (r != null && !r.kind.holdsText) return press(step, r, s, typed, spoken, known)
            ?: question(s, "Press Enter on “${title(r)}”", typed)
        val box = r?.label ?: typed?.box.orEmpty()
        val text = r?.let { s.whole(it) }?.ifEmpty { null } ?: typed?.text.orEmpty()
        if (r != null && searches(box, r.hint) && s.dialog.orEmpty().none { serious(it, s) } && !paying(s) &&
            !permission.containsMatchIn(s.pack) && !actionCode(code(r))) {
            return search(s, r, text, spoken, known)
        }
        val action = if (text.isBlank()) "Press Enter" else "Press Enter to send the text below"
        return question(s, action + (if (box.isBlank()) "" else " in “$box”"), typed)
    }

    // Clock labels and destinations must appear in order, including symbols.
    private fun mentions(request: String, label: String): Boolean {
        if (label.isBlank() || label.length > request.length) return false
        val phrase = Regex("""(?<![\p{L}\p{N}\p{M}])""" + Regex.escape(label) + """(?![\p{L}\p{N}\p{M}])""", RegexOption.IGNORE_CASE)
        return phrase.containsMatchIn(request)
    }

    private fun clock(step: Step, spoken: String): String? {
        if (step.act == "timer" && "cancel" in step.raw) return null
        val label = step.string("for")?.takeIf { it.isNotBlank() } ?: return null
        if (mentions(spoken.substringAfterLast('\n'), label)) return null
        return "Give Clock this " + step.act + " label?\n“$label”"
    }

    // A reference to an earlier picture or a question about taking one is not a request to save one.
    private val screenshot = Regex(
        """(?:(?:hey terp|terp|please|can you|could you|would you|will you),? ){0,3}""" +
            """(?:(?:take |grab |capture |save )?(?:a |the )?screen ?shot|capture (?:the |my |this )?screen)""" +
            """(?:,? (?:please|for me|thanks|thank you))?[.?!]?""", RegexOption.IGNORE_CASE
    )

    /** A service may do these even when no app window can be read. */
    fun grave(step: Step): String? {
        fun field(key: String) = step.string(key).orEmpty()
        val action = if (step.act == "phone") plain(field("act")) else step.act
        return when (action) {
            "app" -> ReflexApps.question(step)
            "navigate" -> "Share “${field("to")}” with Maps for directions?"
            "timer", "alarm" -> clock(step, "")
            "screenshot" -> "Save a screenshot to your gallery?"
            "dial" -> "Open the dialler with “${field("number")}”?"
            "call" -> "Call “${field("number").ifBlank { field("to") }}”?"
            "message" -> "Open a message to “${field("to")}” with this text?\n${field("text")}"
            "event" -> "Share this event with Calendar?\n${field("title")}\n${field("start")} – ${field("end")}\n${field("place")}"
            "private" -> if (step.bool("off")) "Look at “${field("name")}” again? What is there may go to your brain." else null
            "forget" -> "Forget “${field("note")}”?"
            "pay", "buy", "purchase", "payment", "install", "update", "uninstall", "remove", "delete" ->
                "${action.capital} ${listOf("app", "name", "amount", "to").map(::field).filter(String::isNotBlank).joinToString(" ")}?"
            else -> null
        }
    }

    // A named numeric edit must refer to one field. Never match a box by its current value.
    private val numberEdit = Regex(
        """(?:please )?(?:set|change|adjust|update|make|put) (?:the |my )?(.{1,120}?) (?:(?:to|at) )?([+-]?\d+(?:[.,]\d+)?)(?: ?%| percent)?[.!]?""" +
            """(?:,? (?:but )?(?:do not|don['’]t) change (?:the )?(.{1,120}))?"""
    )
    private val putNumber = Regex("""(?:please )?put ([+-]?\d+(?:[.,]\d+)?)%? (?:in|into) (?:the )?(.{1,120}?)(?: field)?[.!]?""")
    private val noChange = Regex("""(?:please )?(?:do not|don['’]t|never) change (?:the )?(.{1,120})""")

    private fun fieldName(text: String) = Normalizer.normalize(text.flat.lowercase(), Normalizer.Form.NFC)
    private fun matchesField(row: Row, name: String): Boolean {
        val label = fieldName(row.label.ifBlank { row.hint })
        return label.isNotEmpty() && (" $label ").contains(" $name ")
    }

    private val globalVolume = setOf("volume", "sound", "phone volume", "system volume", "media volume", "device volume")

    // Parse both clauses before matching either control, so a trailing number
    // never becomes the value for the whole request.
    private fun paired(text: String): List<MatchResult>? {
        if (" and " !in text) return null
        val parts = text.split(" and ", limit = 3)
        if (parts.size != 2) return null
        val first = numberEdit.matchEntire(parts.first()) ?: return null
        val second = numberEdit.matchEntire(parts.last()) ?: numberEdit.matchEntire("set " + parts.last()) ?: return null
        return listOf(first, second)
    }

    private val literalLevel = Regex("""(?:please )?(?:(?:type|write)|(?:set|change|update) (?:the |my )?(.{1,120}?) to) ((?:.{1,80} )?volume [+-]?\d+(?:[.,]\d+)?%?)[.!]?""")

    private data class NumberEdit(val name: String, val amount: String)

    internal fun numberName(spoken: String) = singleNumber(spoken)?.name

    private fun singleNumber(spoken: String): NumberEdit? {
        if (spoken.length > 320 || '\n' in spoken) return null
        val text = fieldName(spoken)
        if (paired(text) != null || literalLevel.matches(text)) return null
        putNumber.matchEntire(text)?.let { return NumberEdit(it.groupValues[2], it.groupValues[1]) }
        val match = numberEdit.matchEntire(if (text.startsWith("volume ")) "set $text" else text) ?: return null
        return NumberEdit(match.groupValues[1], match.groupValues[2])
    }

    internal fun volumeChoice(screen: Screen?, name: String): Boolean {
        if (name != "volume" && name != "sound") return false
        return screen?.rows?.any {
            it.enabled && !it.secret && (it.kind.holdsText || it.kind == Kind.SLIDER) &&
                "volume" in words(it.label.ifBlank { it.hint })
        } == true
    }

    private fun editor(s: Screen, name: String) = s.rows.singleOrNull {
        it.enabled && !it.secret && (it.kind.holdsText || it.kind == Kind.SLIDER) && matchesField(it, name)
    }

    private fun numberConflict(s: Screen, r: Row?, spoken: String): Boolean {
        val name = numberName(spoken) ?: return false
        return s.partial || r == null || editor(s, name)?.id != r.id
    }

    // A yes/no approval cannot identify a field. Check the current request separately
    // from earlier turns, which may contain other (now cancelled) instructions.
    internal fun needsField(step: Step, s: Screen, goal: String, recent: List<String>, stopped: Boolean): Boolean {
        val phone = step.act == "phone" && step.string("act") == "volume"
        val target = when {
            phone -> null
            step.act == "set" -> s.row(step.id)
            step.act == "type" -> s.focused()
            else -> return false
        }
        val value = if (phone) step.int("to")?.toString() else step.string(if (step.act == "type") "text" else "value")
        if (goal.length <= 320 && '\n' !in goal) {
            val text = fieldName(goal)
            paired(text)?.let { clauses ->
                if (phone || s.partial || target == null) return true
                val requested = clauses.associate { clause ->
                    val row = editor(s, clause.groupValues[1]) ?: return true
                    row.id to clause.groupValues[2]
                }
                return requested.size != clauses.size || requested[target.id] != value?.trim()?.removeSuffix("%")?.trimEnd()
            }
            // "Set title to Volume 40" names text, not the phone's sound level.
            literalLevel.matchEntire(text)?.let { literal ->
                val name = literal.groups[1]?.value
                val row = if (name == null) s.focused() else editor(s, name)
                return phone || s.partial || row == null || row.id != target?.id ||
                    !row.kind.holdsText || fieldName(value.orEmpty()) != literal.groupValues[2]
            }
        }
        singleNumber(goal)?.let { edit ->
            // Compare with this request, even when the planner recalls an earlier value for the same field.
            val amount = value?.trim()?.removeSuffix("%")?.trimEnd()?.replace(',', '.')
            if (amount != edit.amount.replace(',', '.')) return true
            if (phone) return edit.name !in globalVolume || volumeChoice(s, edit.name)
            if (target == null || s.partial || editor(s, edit.name)?.id != target.id) return true
            return (step.act == "type" || step.bool("add")) && target.value.isNotEmpty()
        }

        val reply = fieldName(goal).trimEnd('.', '!')
        val numeric = value?.trim()?.removeSuffix("%")?.trimEnd() ?: return false
        if (!level.matches(numeric)) return false
        val named = s.rows.filter {
            it.enabled && !it.secret && (it.kind.holdsText || it.kind == Kind.SLIDER) && matchesField(it, reply)
        }
        val prior = recent.indexOfLast { it.startsWith("user:") && numberName(it.substringAfter(':').trim()) != null }
        val answering = prior >= 0 && prior == recent.size - 2 && recent.last().startsWith("terp:") &&
            recent.last().trimEnd().endsWith('?')
        if (!answering && named.isEmpty() && reply !in globalVolume) return false
        if (stopped || !answering || s.partial) return true
        val original = recent[prior].substringAfter(':').trim()
        val (topic, amount) = singleNumber(original) ?: return true
        if (amount.replace(',', '.') != numeric.replace(',', '.')) return true
        if (phone) return topic !in globalVolume || reply !in globalVolume || volumeChoice(s, reply)
        return target == null || named.singleOrNull { matchesField(it, topic) }?.id != target.id
    }

    private val level = Regex("""[+-]?\d+(?:[.,]\d+)?""")

    private fun forbiddenChange(step: Step, s: Screen, goal: String): Boolean {
        if (goal.length > 320 || '\n' in goal) return false
        val text = fieldName(goal).trimEnd('.', '!')
        val name = noChange.matchEntire(text)?.groupValues?.get(1)
            ?: numberEdit.matchEntire(text)?.groups?.get(3)?.value ?: return false
        if (step.act == "phone" && step.string("act") == "volume")
            return name in globalVolume
        val r = when (step.act) {
            "set" -> s.row(step.id)
            "type" -> s.focused()
            else -> null
        }
        return r != null && (r.kind.holdsText || r.kind == Kind.SLIDER) && matchesField(r, name)
    }

    /** [spoken] is the user's words. [known] is everything else shown to the brain, including earlier screens. */
    fun risk(step: Step, s: Screen, typed: Typed? = null, spoken: String = "", known: String = ""): String? {
        fun allKnown() = known + "\n" + seen(s)
        fun field(key: String) = step.string(key).orEmpty()
        when (step.act) {
            "timer", "alarm" -> return clock(step, spoken)
            "phone" -> if (plain(field("act")) == "volume") {
                val name = numberName(spoken)
                if (name != null && (name !in globalVolume || volumeChoice(s, name))) return "Did you mean the phone's media volume?"
            } else if (plain(field("act")) == "screenshot") {
                if ('\n' !in spoken && screenshot.matches(spoken.flat)) return null
                return "Save a screenshot of " + app(s) + " to your gallery?"
            }
            "go" -> return address(field("url"), spoken, allKnown())
            "event" -> {
                val details = listOf("title", "place", "start", "end").joinToString(" ") { field(it) }
                return if (carries(details, spoken, allKnown()) ||
                    (words(field("title") + " " + field("place")) - words(spoken)).isNotEmpty()) grave(step) else null
            }
            "navigate" -> {
                val to = field("to")
                val request = spoken.substringAfterLast('\n')
                // Unquoted shortcuts flatten whitespace and straighten apostrophes.
                return if (mentions(request, to) || mentions(request.flat.replace('’', '\''), to)) null else grave(step)
            }
            "remember", "routine", "private" -> {
                grave(step)?.let { return it }
                if (step.bool("list") && step.act == "private") return null
                val name = field(if (step.act == "remember") "note" else "name")
                val goals = step.strings("goals")
                if (step.act == "routine" || (words(name) - words(spoken)).isNotEmpty() ||
                    step.act == "remember" && !keeps.containsMatchIn(plain(spoken))) {
                    return when (step.act) {
                        "remember" -> "Remember “$name”?"
                        "routine" -> "Keep the routine “$name”?\n" + goals.joinToString("\n")
                        else -> "Stop looking at “$name”?"
                    }
                }
                return null
            }
            "key" -> return key(step, s, typed, spoken, known)
            "click", "hold", "set", "type" -> {
                val r = if (step.act == "type") s.focused() else s.row(step.id)
                if (r?.secret == true) return "Use a password field in ${app(s)}?"
                if ((step.act == "set" || step.act == "type") && numberConflict(s, r, spoken))
                    return "Which field should I change? Please give its full name."
                if (step.act == "type" || step.act == "set" && r?.kind?.holdsText == true) {
                    val text = field(if (step.act == "type") "text" else "value")
                    if (own(s) || r == null || !r.kind.holdsText)
                        return question(s, "Type “$text”", typed)
                    if (step.act == "set" && !step.bool("add")) {
                        val old = s.whole(r)
                        if (old != text && (old.length > 1500 || old.isNotBlank() && text.isBlank()) && old != typed?.text)
                            return question(s, "Replace all ${old.length} characters of “${title(r)}” with “$text”", typed)
                    }
                    if (maySearch(r.label, r.hint)) return search(s, r, text, spoken, known)
                    return null
                }
                if (r == null) return question(s, "Use an unidentified control", typed)
                return press(step, r, s, typed, spoken, known)
            }
            "point", "swipe" -> {
                val gesture = when {
                    step.act == "swipe" -> "Swipe from ${step.raw["from"]} to ${step.raw["to"]}"
                    field("how") == "hold" -> "Long press at ${step.int("x")}, ${step.int("y")}"
                    else -> "Tap at ${step.int("x")}, ${step.int("y")}"
                }
                return question(s, "$gesture on what looks like “${field("on")}”", typed)
            }
            "scroll" -> if (own(s)) return question(s, "Scroll ${field("way")}", typed)
        }
        return grave(step)
    }

    private val keeps = Regex("""\b(?:remember|memori[sz]e|note|keep in mind|don['’]?t forget|routine|always|never|save)\b""")
    private val hold = Regex(
        """\b(?:don['’]?t|do not|never|without|avoid|not to|no)\b(?: \w+){0,3}? """ +
            """(send|post|submit|publish|shar|reply|tweet|text|messag|call|dial|delete|delet|remove|remov|erase|eras|archive|archiv|""" +
            """buy|order|pay|purchase|purchas|install|uninstall|update|updat|allow|grant|save|sav|clos|quit|forget|remember|open|cancel|change|chang)"""
    )
    private val related = listOf(
        setOf("send", "post", "submit", "publish", "share", "reply", "tweet", "text", "message", "resend", "forward"),
        setOf("delete", "remove", "erase", "trash", "discard", "wipe", "purge", "clear", "uninstall", "forget"),
        setOf("call", "dial"), setOf("buy", "order", "pay", "purchase", "checkout", "subscribe", "bid"),
        setOf("allow", "grant", "approve", "accept", "agree", "authorize"), setOf("close", "quit"),
        setOf("save"), setOf("update"), setOf("change"), setOf("archive")
    )

    private val draftRequest = Regex("""^(?:please )?(?:draft\b|(?:write|create|prepare|make) (?:me )?(?:a )?draft\b)""")
    private val sendDraft = Regex("""\b(?:and|then) (?:send|post|publish|submit)(?: it| the draft)?[.!]?$""")
    /** Keep an explicit refusal even if a plan changes how it tries to get there. */
    fun ruledOut(step: Step, s: Screen, goal: String): String? {
        if (forbiddenChange(step, s, goal)) return "You asked me not to change that setting."
        val request = plain(goal)
        val refusals = hold.findAll(request).map { it.groupValues[1] }.toMutableList()
        // Composing a draft permits editing and opening a draft, never an implicit send.
        if (step.act in setOf("click", "hold", "key", "point", "swipe") &&
            draftRequest.containsMatchIn(request) && !sendDraft.containsMatchIn(request)) refusals += "send"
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
        val names = buildString {
            append(effects)
            if (row != null && !row.kind.holdsText) {
                val id = code(row)
                append(" ").append(title(row)).append(" ").append(id).append(" ").append(row.url)
                // A prefix hides the verb from the refusal check. Only expand complete tokens.
                for (token in words(id)) prefixedAction.matchEntire(token)?.let { append(" ").append(it.groupValues[1]) }
                for (action in secondaryActions(row, s)) append(" ").append(action)
                if (!denies.matches(plain(title(row)))) s.dialog?.forEach { append(" ").append(it) }
            }
        }
        val actions = words(names)
        for (verb in refusals) {
            val same = related.firstOrNull { group -> group.any { it.startsWith(verb) } } ?: emptySet()
            val hit = actions.any { a -> a.startsWith(verb) || same.any { a.startsWith(it) } } ||
                "call" in same && row != null && number.matches(plain(title(row))) ||
                "allow" in same && row != null && permission.containsMatchIn(s.pack) && !denies.matches(plain(title(row)))
            val uncertain = step.act in setOf("swipe", "point") ||
                row != null && !row.kind.holdsText && (unknown(row) || proceeds.containsMatchIn(plain(title(row)))) &&
                risk(step, s) != null
            if (hit || uncertain) {
                val action = same.firstOrNull { it.startsWith(verb) } ?: verb
                return when (action) {
                    "reply", "call" -> "You asked me not to $action."
                    "text", "message" -> "You asked me not to send a $action."
                    else -> "You asked me not to $action it."
                }
            }
        }
        return null
    }
}

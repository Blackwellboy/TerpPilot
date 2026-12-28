"""What a press does, told from the words on the control and the words around it. Decided here, never by a model.

pilot.py has the plain English words for it (RISK, STRONG, FIRST) and asks here for the rest: the same words in other languages, "OK" and
"Continue", which say nothing by themselves, icons without a name, and what the card tells him about it.
Every part that asks takes its words from here. Of the five languages he can speak, languages.toml has more words that a translator may add to.
"""
import re
from collections import Counter
import unicodedata

import tongue
import words

# What he is told on the card. The order counts: "Delete the message you sent" is about deleting.
DOES = dict(delete="Something is deleted or lost", buy="This costs money", out="Signs you out", overwrite="Replaces what is there now", install="Installs or changes a program",
            post="Others will see it", send="It is sent", security="Changes what is allowed", personal="Your details are passed on", sure="It may not be possible to undo this",
            unsubscribe="You stop getting this", block="They cannot reach you any more", leave="You leave, and may not get back in by yourself", unfriend="You are no longer connected",
            pay="This can cost money, or book something", end="Something of yours is cancelled or lost", hand="It goes out to others", sign="You agree to something, or let somebody in")
ENGLISH = dict(
    delete=r"delete|remove|erase|discard|uninstall|wipe|purge|unpublish|clear (?:all|everything|history|data|cache|cookies|browsing data)|(?:move|send) to (?:the )?(?:trash|recycle bin|bin)|empty (?:the )?(?:trash|recycle bin|bin)|"
           r"(?:do not|don['\u2019]?t) save|without saving|factory reset|cancel (?:my |the |this |your )?(?:subscription|order|plan|membership|booking|reservation|account)|close (?:my |the |this )?account",
    buy=r"pay|buy|purchase|checkout|check out(?! (?:our|the|this|my|these|what|how)\b)|(?:place|submit|confirm|send) (?:your |my |an? |the )?(?:order|bid|bet|trade|payment|purchase)|(?:complete|finish) (?:your |the |my )?(?:order|payment|booking|reservation)|(?:make|process) payment|schedule (?:your |the |my )?(?:payment|transfer)|request to book|reserve now|(?:pre-?|re)order now|order now|book now|top up|add funds|deposit|withdraw|sell|start (?:my |your |the )?(?:free |paid )?trial|renew now|upgrade now|upgrade to",
    out=r"(?:sign|log)[ -]?(?:out|off)|end (?:all |other )*sessions|forget (?:this |the )?(?:device|network)|shut ?down",
    overwrite=r"overwrite|replace (?:all|it|them|the|existing|files?)|(?:restore|reset to) defaults?(?: settings)?|revert (?:all|changes|to)|roll ?back",
    install=r"install|update (?:now|all|and|&)|run anyway|add to (?:chrome|firefox|edge|brave|vivaldi|opera)|add (?:the |this )?extension",
    post=r"publish|post (?:now|it|this|to|a|my|your|comment|reply|tweet)|go live|start (?:the |my )?(?:live ?)?stream(?:ing)?|make (?:it |this )?public|(?:create|open|new) pull request|submit (?:new )?issue|anyone with (?:the|this) link",
    send=r"(?:re)?send",
    security=r"authori[sz]e|approve|revoke|deactivate|anyway|unblock|trust this|(?:turn (?:on|off)|enable|disable|change|create|generate|regenerate|add|reset|new) (?:[\w-]+ ){0,4}?(?:password|passkey|2fa|two[- ](?:factor|step)|verification|firewall|protection|smartscreen|defender|token|(?:api|access|secret|ssh) key|remote (?:desktop|access)|developer mode)",
    personal=r"(?:continue|sign (?:in|up)|log ?in|register) with (?:google|apple|facebook|microsoft|github|x|twitter|discord|sso|passkey)|share (?:with|it|this|my|your|location|screen)")
# These only as the whole of a label. "Order" and "Get" on their own do it, "Order by name" and "Get help" do not.
WHOLE = dict(buy=r"order|donate|stake|mint|redeem|bieten|bieden", install=r"get|get app|update|update & restart", overwrite=r"replace|revert", send=r"forward now|call now", post=r"unarchive and publish|release", personal=r"autofill|use (?:this|my) (?:card|address)", security=r"trust|keep anyway", unsubscribe=r"annuler (?:l['\u2019] ?|mon |votre )?abonnement",
             sign=r"(?:e-?)?sign(?: (?:now|here|digitally|electronically|(?:(?:the|this|my|your) )?(?:documents?|contract|agreement|form|pdf)))?|(?:digitally|electronically) sign|"
                  r"(?:(?:jetzt|digital|elektronisch|dokument|vertrag) )?(?:unterschreiben|signieren|unterzeichnen)|firmar(?: (?:ahora|digitalmente|electrónicamente|(?:el )?(?:documento|contrato)))?|"
                  r"signer(?: (?:maintenant|électroniquement|numériquement|(?:le )?(?:document|contrat)))?|firma (?:ora|digitalmente|elettronicamente|(?:il )?(?:documento|contratto))")
# The same in other languages. The last part of each has no spaces between its words, so it counts wherever it stands.
ABROAD = dict(
    delete=(r"(?:datenträger|laufwerk|festplatte|partition|speicherkarte|sd-karte|usb-stick)(?: \S+)? formatieren|(?:pc|gerät|werkseinstellungen) zurücksetzen|ohne (?:zu )?speichern|ne pas sauvegarder|sans (?:enregistrer|sauvegarder)|ignorer les modifications|(?:restaurer|rétablir) les (?:paramètres|réglages) d['\u2019]usine|"
            r"sin guardar|não guardar|sem (?:salvar|guardar)|restaurar (?:\S+ ){1,3}de fábrica|senza salvare|ignora (?:le )?modifiche|niet bewaren|zonder (?:op te slaan|opslaan)|wijzigingen (?:negeren|verwerpen)|(?:schijf|partitie|usb-stick)(?: \S+)? formatteren|pc opnieuw instellen|fabrieksinstellingen herstellen|terugzetten naar fabrieksinstellingen|"
            r"prullenbak (?:legen|leegmaken)|(?:alles|gegevens|geschiedenis) wissen|bez zapisywania|odrzuć zmiany|s?formatuj (?:dysk|partycję|kartę|pendrive)|z?resetuj (?:ten )?komputer|przywróć ustawienia fabryczne|opróżnij kosz|wyczyść (?:wszystko|historię|dane)|"
            r"spara inte|utan att spara|ta bort|ignorera ändringar(?:na)?|formatera (?:disk|enhet|partition|volym)(?:en)?|återställ (?:den här )?datorn|återställ (?:till )?fabriksinställningar(?:na)?|töm papperskorgen|rensa (?:allt|historik(?:en)?)|"
            r"löschen|entfernen|verwerfen|nicht speichern|deinstallieren|supprimer|effacer|retirer|ne pas enregistrer|désinstaller|eliminar|borrar|quitar|descartar|no guardar|desinstalar|elimina|rimuovi|cancella|scarta|non salvare|excluir|apagar|remover|não salvar|"
            r"verwijderen|niet opslaan|usuń|skasuj|nie zapisuj|удалить|стереть|очистить|не сохранять|видалити|sil|kaldır|kaydetme|xóa|hapus|radera|slett|slet|poista",
            r"削除|消去|保存しない|删除|刪除|移除|清空|不保存|卸载|삭제|제거|저장 안|حذف|إزالة|हटा"),
    # The last button often names what it settles: "Zahlung bestätigen", "Finaliser l'achat". With an "a" ("Realizar un pago") it only opens a form, like "Make a payment".
    buy=(r"(?:\w*(?:kauf|bestellung|buchung|reservierung|zahlung|überweisung)|(?:dauer|zahlungs|überweisungs)?auftrag|order|gebot|abo|abonnement|vertrag) (?:(?:jetzt|sofort|verbindlich) )*(?:abschlie(?:ß|ss)en|bestätigen|ausführen|durchführen|erteilen|aufgeben|abgeben|tätigen|beauftragen)|(?:zahlung|überweisung) planen|"
         r"(?:jetzt|verbindlich) (?:buchen|reservieren|abonnieren|bieten|spenden)|kostenpflichtig|einzahlen|guthaben aufladen|"
         r"(?:effectuer|réaliser|finaliser|terminer|conclure|programmer|planifier|passer|régler) (?:la |le |l['\u2019] ?|ma |mon |votre )?(?:commande|achat|réservation|paiement|virement|ordre|facture)|réserver maintenant|(?:sur)?enchérir|(?:placer|faire) une enchère|"
         r"(?:realizar|hacer|efectuar|finalizar|completar|terminar|programar|fazer|efetuar|concluir|agendar) (?:el |la |mi |tu |o |a |meu |minha )?(?:pedido|encomenda|pago|pagamento|reserva|transferencia|transferência|donación|doação|pix)|reservar (?:ahora|agora|ya)|pujar|(?:dar|fazer) (?:um )?lance|licitar|encomendar|depositar|recargar (?:el |mi )?saldo|añadir fondos|adicionar (?:fundos|saldo)|"
         r"(?:effettua|completa|concludi|finalizza|disponi|programma) (?:il |la |l['\u2019] ?)?(?:ordine|acquisto|pagamento|prenotazione|bonifico|donazione)|prenota (?:ora|adesso|subito)|fai (?:un['\u2019] ?)?offerta|ricarica (?:il )?(?:saldo|credito)|"
         r"(?:bestelling|aankoop|betaling|boeking|reservering|overschrijving|overboeking|bod) (?:nu )?(?:plaatsen|afronden|voltooien|bevestigen|uitvoeren|uitbrengen|inplannen)|(?:plaats|bevestig|voltooi) (?:de |je |uw |mijn )?(?:bestelling|aankoop|betaling|boeking|reservering|overschrijving|overboeking|bod)|nu (?:boeken|reserveren|bieden)|(?:boek|reserveer|koop) nu|bestel|betaal|overmaken|overboeken|afrekenen|doneren|"
         r"(?:złóż|potwierdź|zatwierdź|s?finalizuj|dokończ|zakończ|zrealizuj|wykonaj|zrób|zleć|zaplanuj) (?:zamówienie|zakupy?|płatność|rezerwację|przelew|transakcję|ofertę)|zamawiam|zamów|kupuję|płacę|opłać|z obowiązkiem zapłaty|(?:za)?rezerwuj teraz|licytuj|wpłać|wypłać|przelej|doładuj|"
         r"(?:slutför|genomför|bekräfta|godkänn|lägg|schemalägg) (?:din |ditt |mitt |min )?(?:köpet|beställning(?:en)?|order(?:n)?|betalning(?:en)?|bokning(?:en)?|reservation(?:en)?|överföring(?:en)?|bud(?:et)?)|(?:boka|reservera) nu|betala|beställ|överför|swisha|donera|"
         r"kaufen|bezahlen|bestellen|zahlungspflichtig|acheter|payer|passer (?:la )?commande|comprar|pagar|realizar pedido|finalizar compra|acquista|compra|paga|ordina(?! per\b)|kopen|betalen|kup|kup teraz|zapłać|купить|оплатить|заказать|"
         r"satın al|öde|mua|thanh toán|beli|bayar|köp|kjøp|køb", r"購入|支払|注文|购买|購買|付款|支付|下单|구매|결제|주문|شراء|دفع|खरीद"),
    out=(r"abmelden|ausloggen|(?:se )?déconnecter|déconnexion|cerrar sesión|esci|disconnetti|sair|terminar sessão|uitloggen|afmelden|wyloguj|выйти|çıkış yap|logga ut|logg ut|log ud", r"ログアウト|サインアウト|退出登录|登出|로그아웃|تسجيل الخروج"),
    overwrite=(r"ersetzen|überschreiben|remplacer|écraser|reemplazar|sobrescribir|sostituisci|sovrascrivi|substituir|vervangen|zastąp|заменить", r"置き換え|上書き|替换|取代|覆盖|바꾸기|덮어쓰기"),
    install=(r"installieren|installer|instalar|installa|installeren|zainstaluj|установить|yükle|cài đặt", r"インストール|安装|安裝|설치|تثبيت"),
    post=(r"veröffentlichen|posten|publier|publicar|pubblica|publiceren|opublikuj|опубликовать|yayınla|đăng", r"投稿|公開|发布|發布|發佈|게시|نشر"),
    send=(r"senden|absenden|abschicken|antworten|envoyer|répondre|enviar|mandar|responder|invia|rispondi|verzenden|versturen|wyślij|отправить|ответить|надіслати|gönder|gửi|kirim|skicka",
          r"送信|返信|发送|發送|回复|보내기|전송|إرسال|भेज"),
    security=(r"zulassen|erlauben|genehmigen|autoriser|permitir|autorizar|consenti|autorizza|toestaan|zezwól|разрешить|izin ver|cho phép|izinkan|tillåt|widerrufen|révoquer|revocar|revogar|revoca|intrekken", r"許可|允许|允許|허용|السماح"),
    personal=(r"zustimmen|teilen|partager|compartir|condividi|compartilhar|delen|udostępnij|поделиться|paylaş", r"同意|共有|分享|공유|동의"))
WORDS = {k: tongue.Late(rf"(?<![\w-])(?:{ENGLISH[k]})(?![\w])" + (rf"|(?<!\w)(?:{ABROAD[k][0]})(?!\w)|(?:{ABROAD[k][1]})" if k in ABROAD else ""), re.I) for k in ENGLISH}
WHOLE = {k: re.compile(rf"\W*(?:{v})\W*", re.I) for k, v in WHOLE.items()}
# Labels that say yes to something, without saying to what.
YES = re.compile(r"\W*(?:(?:ok|okay|yes|sure|continue|proceed|next|done|finish|apply|go|go ahead|do it|start|save|enter|i understand|understood|i['\u2019]?m sure|turn (?:on|off)|enable|disable|"
                 r"ja|weiter|fortfahren|bestätigen|übernehmen|fertig|oui|continuer|valider|confirmer|suivant|terminer|s[iíì]|aceptar|continuar|confirmar|siguiente|continua|conferma|avanti|sim|aceitar|avançar|doorgaan|bevestigen|volgende|tak|dalej|potwierdź|"
                 r"да|ок|продолжить|подтвердить|далее|evet|devam|onayla|tamam|はい|確認|続行|続ける|次へ|确定|确认|確定|是|继续|下一步|예|확인|계속|다음|نعم|موافق)[\W\d]*"
                 r"|(?:yes|ok|okay|ja|oui|s[iíì]|sim|tak|да|evet)\b.{0,40}|[✓✔✅]+)", re.I)
PLAIN_YES = re.compile(r"\W*(?:ok|okay|yes|sure|confirm|confirmar|confirmer|bestätigen|conferma|bevestigen|potwierdź|подтвердить|onayla|確認|确认|continue|proceed|go ahead|do it|i understand|understood|i['\u2019]?m sure|ja|oui|s[iíì]|aceptar|sim|aceitar|tak|да|ок|evet|tamam|はい|确定|确认|確定|是|예|확인|نعم|موافق)\b", re.I)       # the others also end a form or turn a page
# Labels that say no. Only "keep it?" and "save it?" make that a loss.
NO = re.compile(r"\W*(?:no|no,? thanks|leave|leave (?:page|site|this page)|nein|non|nee|nie|não|нет|hayır|いいえ|否|아니요)\W*", re.I)
# In "Don't delete", "Nicht löschen" or "Keep" stands what makes it the other button.
OTHER = set("undo keep don't not never back nicht nein kein behalten zurück ne pas non garder conserver retour no conservar mantener volver não manter voltar mantieni indietro niet behouden terug nie zachowaj wróć не нет оставить назад hayır vazgeç geri".split())
KEEPS = re.compile(r"\b(?:sav(?:e|ed|ing)|unsaved|keep|lose|lost|speichern|enregistrer|guardar|salvare?|salvar|opslaan)\b|保存|сохран", re.I)
FINAL = re.compile(r"\bare you (?:really |absolutely )?sure\b|\b(?:can(?:no|['\u2019])t|cannot|can not) be (?:undone|reversed|recovered|restored)\b|\bno way back\b|\bfor good\b|\bpermanent(?:ly)?\b|\birreversible\b|\bwill be lost\b|nicht rückgängig|irréversible|no se puede deshacer|取り消せません|无法撤", re.I)
# What a window asks about, in the few more words that only mean something in a sentence.
MORE = dict(buy=r"(?:be|get) (?:charged|billed)|subscribe|(?:order )?total\b.{0,30}?[$€£¥]\s?\d+", out=r"(?:sign|log)(?:ged|s)? (?:you |yourself )?(?:out|off)", delete=r"format|reset|clear|be (?:deleted|removed|erased|cleared)", install=r"restart|reboot|be installed", overwrite=r"replace|already exists",
            send=r"submit|transfer|be sent", post=r"post|be (?:published|posted|public)", security=r"allow|grant|permissions?|full access|two[- ](?:factor|step)|firewall|protection", personal=r"share|agree|consent")
ASKS = {k: tongue.Late(x.pattern + (rf"|\b(?:{MORE[k]})\b" if k in MORE else ""), re.I) for k, x in WORDS.items()}
OVER = re.compile(r"\b(?:was|were|has been|have been|had been|could ?n[o'\u2019]?t|couldn['\u2019]t|cannot|can['\u2019]t|failed|unable|error|successfully|you can|already (?:sent|deleted|removed|installed))\b", re.I)
AHEAD = re.compile(r"\b(?:will|to|and|going to|about to|you(?:['\u2019]re| are)|by (?:clicking|continuing|pressing|selecting|tapping)|total|per|a month|already exists)\b|/|[$€\u00a3\u00a5]", re.I)
# In a picture there are only descriptions of icons.
ICON = dict(send=r"paper ?(?:air)?plane", delete=r"trash|garbage|dustbin|waste ?basket|recycle bin|\bbin\b", buy=r"\bcart\b.*\bpay", out=r"\bpower (?:button|icon|symbol)")
ICON = {k: re.compile(v, re.I) for k, v in ICON.items()}
CODE = dict(delete="delete|trash|remove|destroy|discard", send="send|submit", post="publish|tweet", buy="checkout|purchase|buy|pay", out="logout|signout", install="install|uninstall")       # in the names programmers give to things
CODE = {k: re.compile(rf"\b(?:{v})\b", re.I) for k, v in CODE.items()}
AFTER_TYPING = re.compile(r"\W*(?:add (?:a )?)?(?:comment|answer|invite|respond|ask|say it|add reply|chat|call|sign up|register|join|create (?:an? |my |your )?account)\W*", re.I)
SWITCH = re.compile(r"\b(?:password|passkey|2fa|two[- ](?:factor|step)|firewall|protection|smartscreen|defender|tamper|remote (?:desktop|access)|developer mode|usb debugging|unknown (?:sources|apps)|screen lock|find my|(?:location|camera|microphone) access)\b", re.I)
OWN = re.compile(r"\b(?:e-?mail|phone|mobile|tel|address|street|zip|post(?:al)? ?code|birth(?:day)?|ssn|social security|card|cvc|cvv|iban|account number|passport|licen[cs]e|(?:first|last|full|sur) ?name|tax id)\b", re.I)
TO = re.compile(r"\W*(?:to|recipients?|an|à|para|a|destinatari[oa]s?)\W*|(?:to|recipients?)\b.{0,24}", re.I)
FOR = re.compile(r"(?:message(?: to)?|(?:type |write |send )?(?:a )?message to|reply to|write to|chat with|direct message|nachricht an|(?:envoyer un )?message \u00e0|(?:enviar )?mensaje a|messaggio a|mensagem para|bericht aan)\s+"
                 r"(?!(?:body|text|here|content|box|field|subject|input|us|history|\(?optional\)?|this|the|your|all|everyone in)\b)(.{2,60}?)[\s.\u2026]*", re.I)
SEARCHY = re.compile(r"\bsearch|\bfind\b|\blook ?up|\bfilter|address bar|\bjump to\b|suchen?\b|^\W*(?:recherche[rz]?|chercher|buscar|b[u\u00fa]squeda|pesquisar?|procurar|cerca(?! de\b)|ricerca)\b", re.I)          # in French, Spanish, Portuguese and Italian only where the name begins with it
TALKS = re.compile(r"\b(?:message|reply|comment|post|chat|write|compose|send|say|ask|tell|answer|e-?mail|mail|tweet)\b", re.I)
LEAVES = re.compile(r"/(?:[\w-]*[-_])?(?:log|sign)[-_]?(?:out|off)\b|/unsubscribe\b", re.I)

# What ends something between him and others, in every language on this list. A new language of languages.toml needs its words here too: lab/ends_test.py says which are missing.
NOUNS = dict(en="group|server|channel|chat|conversation|community|meeting|call|room|team|organi[sz]ation|workspace|space|class|club|list|event|game|party|family|user|account|contact|person|sender|number|newsletter|e-?mails?|mails?|mailing list|all",
             es="grupo|servidor|canal|chat|conversación|comunidad|reunión|llamada|sala|equipo|organización|lista|usuario|cuenta|contacto|persona|remitente|número|boletín|correos|todo", de="gruppe|server|kanal|chat|unterhaltung|community|besprechung|meeting|anruf|raum|team|organisation|liste|nutzer|benutzer|konto|kontakt|person|absender|nummer|newsletter|alle",
             fr="groupe|serveur|canal|chaîne|discussion|conversation|communauté|réunion|appel|salon|salle|équipe|organisation|liste|utilisateur|compte|contact|personne|expéditeur|numéro|newsletter|tout", pt="grupo|servidor|canal|chat|conversa|comunidade|reunião|chamada|sala|equipe|equipa|organização|lista|usuário|utilizador|conta|contato|contacto|pessoa|remetente|número|newsletter|tudo",
             it="gruppo|server|canale|chat|conversazione|community|comunità|riunione|chiamata|stanza|team|squadra|organizzazione|lista|utente|account|contatto|persona|mittente|numero|newsletter|tutto")
of = lambda c: rf"(?:{NOUNS[c]})"
ENDS = dict(                                    # these four are asked about at a single press as well, unless he said so himself
    unsubscribe=dict(en=r"unsubscribe", es=r"darse de baja|darme de baja|(?:cancelar|anular) (?:la |mi )?suscripción|desuscribir(?:se|me)?", de=r"(?:newsletter |alle )?abbestellen|(?:abo|abonnement) beenden|kündigen|deabonnieren", fr=r"(?:se |me |vous )?désabonner|(?:se |me |vous )?désinscrire|résilier",
                     pt=r"(?:cancelar|anular) (?:a |minha )?(?:inscrição|assinatura|subscrição)|descadastrar(?:-se)?", it=r"annulla (?:l['\u2019] ?)?(?:iscrizione|abbonamento)|disiscriviti|disiscrivimi|disdici", nl=r"uitschrijven|(?:abonnement )?opzeggen", pl=r"anuluj subskrypcję|zrezygnuj z subskrypcji|wypisz się", tr=r"abonelikten (?:çık|ayrıl)|aboneliği iptal et",
                     ru=r"отписаться|отменить подписку", sv=r"avprenumerera|avsluta prenumeration", ja=r"登録(?:を)?解除|配信(?:を)?停止|購読(?:を)?(?:解除|停止|中止)", zh=r"取消订阅|取消訂閱|退订|退訂", ko=r"구독 ?취소|수신 ?거부", ar=r"إلغاء الاشتراك"),
    block=dict(en=r"block(?! (?:quotes?|time|size|letters|editor|layout|types?|styles?|elements?|codes?|list|party|(?:\S+ )?(?:cookies|ads|trackers|pop-?ups|scripts|images)|calendar|height|width|diagram|\d)\b)", es=r"bloquear?(?! (?:las? |os? )?(?:pantalla|celda|panel|anuncio|cookie|tela|ecrã|célula|painé|anúncio))", de=r"blockieren", fr=r"bloquer(?! (?:l['\u2019]écran|les (?:cookies|pubs|publicités)))", pt=r"bloqueia",
               it=r"blocca(?! (?:lo )?(?:schermo|cell|riquadr|annunci|cookie|pubblicità))", nl=r"blokkeren", pl=r"zablokuj|blokuj", tr=r"engelle", ru=r"заблокировать", sv=r"blockera|blokk?er", ja=r"ブロックする|をブロック|^ブロック$", zh=r"拉黑|屏蔽|封锁|封鎖|黑名单|黑名單", ko=r"차단(?!된| 해제)", ar=r"حظر"),
    leave=dict(en=rf"(?:leave|exit|quit)(?= (?:(?:the|this|my|your) )?(?:\S+ )?{of('en')}(?!\w))|leave(?= ?$| [#@\"“]| (?!(?:(?:the|this) )?(?:an?|your|feedback|voicemail|full ?screen|reviews?|comments?|notes?|message|reply|requests?|page|site|website|tab|blank|empty|as|open|out|it|types?|balance|approvals?|polic\w+|days?|history|full|unchanged|without)\b)\S*\w\S*(?: \S+){{0,3}}$)", es=rf"(?:salir(?: de)?l?|abandonar|dejar)(?: (?:el|la|este|esta))? {of('es')}|abandonar(?= ?$)",
               de=r"(?<!vollbild )(?<!vollbildmodus )(?<!seite )verlassen|austreten", fr=rf"quitter (?:(?:le|la|ce|cette) |l['\u2019] ?)?{of('fr')}", pt=rf"(?:sair d[oae]s?t?[ae]?|abandonar|deixar)(?: (?:o|a))? {of('pt')}", it=rf"(?:esci|abbandona|lascia)(?: (?:dal|dalla|il|la|questo|questa)| dall['\u2019])? ?{of('it')}|abbandona(?= ?$)",
               nl=r"(?:groep|kanaal|server|gesprek|vergadering) verlaten|verlaten", pl=r"opuść", tr=r"ayrıl|(?:gruptan|kanaldan|sunucudan) çık", ru=r"покинуть|выйти из (?:группы|канала|чата|беседы|сообщества)", sv=r"lämna|forlad|forlat", ja=r"退会|脱退|(?:グループ|チャンネル|サーバー)(?:から|を)(?:退出|抜ける)", zh=r"退群|退出(?:群|小组|小組|频道|頻道|服务器|伺服器|聊天)", ko=r"탈퇴|(?:그룹|채널|서버|채팅방)(?:에서)? ?나가기", ar=r"مغادرة"),
    unfriend=dict(en=r"unfriend|(?:remove|delete) (?:\w+ )?(?:as )?(?:friend|connection)", es=r"eliminar (?:de|como) (?:mis )?amigos?", de=r"freundschaft beenden|(?:als )?freund(?:in)? entfernen|entfreunden", fr=r"retirer de (?:mes|la liste d['\u2019]) ?amis", pt=r"desfazer amizade|remover (?:dos )?amigos?", it=r"rimuovi dagli amici", nl=r"ontvrienden", pl=r"usuń ze znajomych", tr=r"arkadaşlıktan çıkar", ru=r"удалить из друзей", sv=r"ta bort (?:som )?vän",
                  ja=r"友達から削除|友達解除", zh=r"删除好友|刪除好友|解除好友", ko=r"친구 ?(?:끊기|삭제)", ar=r"إلغاء الصداقة"),
    # One of these is quickly put right again, thirty are not: only a list of them asks.
    unfollow=dict(en=r"unfollow", es=r"dejar de seguir", de=r"nicht mehr folgen|entfolgen", fr=r"ne plus suivre", pt=r"deixar de seguir", it=r"non seguire più|smetti di seguire", nl=r"ontvolgen|niet meer volgen", pl=r"przestań obserwować", tr=r"takibi bırak|takipten çık", ru=r"не читать", sv=r"sluta följa", ja=r"フォロー(?:を)?(?:解除|やめる)", zh=r"取消关注|取消關注|取关", ko=r"언팔로우|팔로우 ?취소", ar=r"إلغاء المتابعة"),
    report=dict(en=r"report", es=r"denunciar|reportar", de=r"melden", fr=r"signaler", pt=r"denunciar|reportar", it=r"segnala", nl=r"rapporteren|melden", pl=r"zgłoś", tr=r"şikayet et|bildir", ru=r"пожаловаться", sv=r"anmäl|rapportera", ja=r"報告|通報", zh=r"举报|舉報|檢舉", ko=r"신고", ar=r"إبلاغ"),
    decline=dict(en=r"decline|reject|refuse", es=r"rechazar", de=r"ablehnen", fr=r"refuser|rejeter|décliner", pt=r"recusar|rejeitar", it=r"rifiuta|declina", nl=r"weigeren|afwijzen", pl=r"odrzuć|odmów", tr=r"reddet", ru=r"отклонить|отказать", sv=r"avvisa|neka", ja=r"拒否|辞退|却下", zh=r"拒绝|拒絕|婉拒", ko=r"거절|거부", ar=r"رفض"),
    cancel=dict(en=r"cancel|revoke|block|leave", es=r"cancelar|anular", de=r"abbrechen|stornieren|kündigen|absagen", fr=r"annuler|résilier", pt=r"cancelar|anular", it=r"annulla|disdici", nl=r"annuleren|opzeggen", pl=r"anuluj", tr=r"iptal(?: et)?", ru=r"отменить", sv=r"avbryt|avboka", ja=r"キャンセル|解約|取り消", zh=r"取消", ko=r"취소|해지", ar=r"إلغاء"),
    ask=dict(en=r"invite|follow|subscribe|connect", es=r"invitar|seguir|suscribirse|suscribirme|conectar", de=r"einladen|folgen|abonnieren|vernetzen|verbinden", fr=r"inviter|suivre|s['\u2019]abonner|se connecter", pt=r"convidar|seguir|inscrever-se|subscrever|conectar", it=r"invita|segui|iscriviti|abbonati|collegati", nl=r"uitnodigen|volgen|abonneren", pl=r"zaproś|obserwuj|subskrybuj", tr=r"davet et|takip et|abone ol", ru=r"пригласить|подписаться",
             sv=r"bjud in|följ|prenumerera", ja=r"招待|フォロー|チャンネル登録", zh=r"邀请|邀請|关注|關注|订阅|訂閱", ko=r"초대|팔로우|구독", ar=r"دعوة|متابعة|اشتراك"),
    archive=dict(en=r"archive", es=r"archivar", de=r"archivieren", fr=r"archiver", pt=r"arquivar", it=r"archivia", nl=r"archiveren", pl=r"archiwizuj|zarchiwizuj", tr=r"arşivle", ru=r"архивировать|в архив", sv=r"arkivera|arkiver", ja=r"アーカイブ", zh=r"归档|歸檔|封存", ko=r"보관", ar=r"أرشفة"))
ALONE = ("unsubscribe", "block", "leave", "unfriend")
# How he says it himself. The words of the label count as well.
SAYS = dict(unsubscribe=r"unsubscrib(?:e|ing)|da(?:me|te|rme|rte|rse)? de baja|(?:cancel|anul)\w* (?:\w+ ){0,3}(?:suscripci|inscriç|assinatura|subscriç)\w*|desuscr[ií]b\w*|abbestell\w*|(?:bestell|meld)\w* (?:\w+ ){1,6}ab|(?:kündig|résili|désabonn|désinscri|descadastr|disiscriv|disdi)\w*|(?:annull|cancell)\w* (?:\w+ ){0,3}(?:iscrizion|abbonament)\w*|schrijf (?:\w+ ){1,6}uit|zeg (?:\w+ ){1,6}op",
            block=r"block(?:ing)?|blockier(?!t)\w*|bloque(?!ad|os?\b)\w*|blocca(?!t)\w*|blokkeer|заблокируй\w*",
            leave=r"(?:leave|leaving|exit|quit)(?! (?:it|that|them|him|her|me|an?|out|open|alone|(?:the |this |my )?(?:full ?screen|page|site|tab|app|browser|window))\b)|get (?:me )?out of|sal|salte|sácame|salir(?:me)?|abandon\w*|dej\w* (?:el|la|este|esta)|verlass\w*|tr[ei]tt?e? (?:\w+ ){1,6}aus|geh\w* (?:\w+ ){0,3}aus|quitt(?:e|er|ez|ons)|sors|sai|saia|sair|deix\w* (?:o|a|este|esta)|esci|uscire|abbandon\w*|lascia\w*|verlaat",
            unfriend=r"unfriend|(?:remove|delete) (?:\w+ ){0,4}friends?|(?:beend|kündig)\w* (?:\w+ ){0,3}freundschaft|desfa\w+ (?:a )?amizade")
UNSPACED = ("ja", "zh", "ko", "ar", "he", "th")             # no spaces between the words, or something that is put in front of them
# The languages with a file of their own in languages/ bring their words along in [xx.presses], as plain words and not as rules.
FOREIGN = {k: {} for k in (*ENDS, "nouns", "lets", "mild", "writes", "never", *(f"say_{x}" for x in ALONE))}
for lang, its in tongue.ALL.items():
    for k, some in its.get("presses", {}).items():
        if k in FOREIGN and some:
            FOREIGN[k][lang] = "|".join(re.escape(p).replace("\\ ", " ") for p in sorted({" ".join(p.split()) for x in some for p in tongue.spread(x)} - {""}, key=len, reverse=True))
both = lambda table, k: table | {c: "|".join(filter(None, (table.get(c), x))) for c, x in FOREIGN[k].items()}
ENDS, NOUNS = {k: both(v, k) for k, v in ENDS.items()}, both(NOUNS, "nouns")
abroad = lambda k: "".join(f"|{x}" for c, x in FOREIGN[k].items())
def hears(kind, text):
    """How he says it in a language with a file of its own: its words in what he said. In a script without spaces they may stand anywhere."""
    c, some = tongue.code, FOREIGN[kind].get(tongue.code)
    return some and re.compile(some if c in ("ja", "zh", "th") else rf"(?<![\w{tongue.MARKS}])(?:{some})(?![\w{tongue.MARKS}])", re.I).search(text)
def every(*tables):
    """One pattern for the words of many languages: as whole words, or anywhere where there are no spaces."""
    return tongue.Late(rf"(?<!\w)(?:{'|'.join(v for t in tables for c, v in t.items() if c not in UNSPACED)})(?!\w)|" + "|".join(t[c] for t in tables for c in UNSPACED if c in t), re.I)
ANYWHERE = {k: every(ENDS[k]) for k in ALONE}
FRONT = re.compile(r"\W*(?:(?:yes|ok|okay|confirm|now|also|permanently|\w+ (?:and|&|\+))\W+)*(?:block|leave|exit|quit)\b|(?!.*\b(?:block|leave|exit|quit)\b)", re.I)       # "Block Tom" and "Report and block", not "Code block"
HEAVY = every(*ENDS.values())
SAYS = {k: tongue.Late(rf"(?<!\w)(?:{v}{abroad('say_' + k)})(?!\w)|{ANYWHERE[k].pattern}", re.I) for k, v in SAYS.items()}
PLAIN = tongue.Late(rf"(?<!\w)(?:button|icon|link|entry|option|{'|'.join(NOUNS.values())})(?!\w)", re.I)        # says nothing about whom
CALLS = re.compile(r"(?<!\w)(?:call|meeting|anruf|besprechung|llamada|reunión|appel|réunion|chamada|reunião|chiamata|riunione)(?!\w)", re.I)       # to leave one is nothing, to leave the server it is on is another thing
CLAUSE = re.compile(r"[.,;:!?\u2026\u3002\uff01\uff1f\uff0c\n]+|(?<!\w)(?:but|aber|sondern|pero|mais|mas|ma)(?!\w)", re.I)
NEVER = re.compile(r"(?<!\w)(?:don['\u2019]?t|do not|never|not|avoid|forbidden|nada de|evita|evitar|evite|évite|éviter|vermeide\w*|no|without|nobody|how|why|what|whether|if|did|does|should|nicht|kein\w*|nie|niemals|ohne|wie|warum|ob|ne|pas|jamais|sans|comment|pourquoi|nunca|sin|cómo|não|nem|sem|como|non|mai|senza|come|perché|niet|nooit|nie|не)(?!\w)|(?<!\w)n['\u2019](?=\w)|n['\u2019]t(?!\w)", re.I)
AND = re.compile(r"(?<!\w)(?:and|then|und|dann|y|et|puis|e|poi|en)(?!\w)", re.I)
QUOTED = re.compile(r"[\"\u201c\u201e][^\"\u201d\u201c]*[\"\u201d\u201c]")
TELLS = re.compile(r"(?<!\w)(?:write|type|say|tell|message|reply|search|google|look up|read|explain|schreib\w*|sag\w*|such\w*|lies|escrib\w*|di|busca\w*|écri\w*|dis|cherch\w*|escrev\w*|diz|procur\w*|scriv\w*|cerc\w*)(?!\w)", re.I)
HIM = re.compile(r"\b(?:him|her|them|this|that|these|those|here|it|everyone|everybody|all)\b", re.I)
# What another program's own agent may not press for him: all that lets somebody in. The words of effect() for this count as well.
LETS = dict(en=r"allow|approve|accept|agree|always|yes|confirm|grant|trust|enable|disable|unlock|turn (?:on|off)|sign (?:in|up)|log ?in|continue with|connect", es=r"permitir|aprobar|aceptar|acepto|siempre|sí|confirmar|conceder|confiar|activar|desactivar|habilitar|deshabilitar|desbloquear|iniciar sesión|registrarse|continuar con|conectar",
             de=r"erlauben|zulassen|genehmigen|annehmen|akzeptieren|zustimmen|immer|ja|bestätigen|vertrauen|aktivieren|deaktivieren|einschalten|ausschalten|entsperren|anmelden|einloggen|registrieren|weiter mit|verbinden", fr=r"autoriser|approuver|accepter|toujours|oui|confirmer|accorder|activer|désactiver|déverrouiller|se connecter|s['\u2019]inscrire|continuer avec",
             pt=r"permitir|aprovar|aceitar|aceito|sempre|confirmar|conceder|confiar|ativar|desativar|activar|desbloquear|entrar|iniciar sessão|fazer login|cadastrar-se|continuar com|conectar", it=r"consenti|approva|accetta|accetto|sempre|sì|conferma|concedi|autorizza|attiva|disattiva|abilita|disabilita|sblocca|accedi|registrati|continua con|collega",
             nl=r"toestaan|goedkeuren|accepteren|altijd|ja|bevestigen|vertrouwen|inschakelen|uitschakelen|inloggen|aanmelden|doorgaan met", pl=r"zezwól|zatwierdź|akceptuj|zaakceptuj|zawsze|tak|potwierdź|ufaj|włącz|wyłącz|odblokuj|zaloguj(?: się)?|połącz", tr=r"izin ver|onayla|kabul et|her zaman|evet|güven|etkinleştir|devre dışı bırak|giriş yap|bağlan", ru=r"разрешить|одобрить|принять|всегда|да|подтвердить|доверять|включить|отключить|войти|подключить",
             sv=r"tillåt|godkänn|acceptera|alltid|bekräfta|aktivera|inaktivera|logga in|anslut", ja=r"許可|承認|同意|常に|はい|確認|信頼|有効|無効|ログイン|サインイン|接続", zh=r"允许|允許|批准|接受|同意|始终|始終|确认|確認|信任|启用|啟用|禁用|登录|登入|连接", ko=r"허용|승인|동의|항상|예$|확인|신뢰|사용 ?설정|로그인|연결", ar=r"السماح|موافق|دائما|نعم|تأكيد|تفعيل|تسجيل الدخول")
LETS = both(LETS, "lets")
GIVES = every(LETS)
# Things nobody minds even two hundred times, and signs without a word. Of any other button a long list is asked about, whatever language it is in.
MILD = dict(en=r"like|love|heart|star|favou?rite|bookmark|save|pin|tick|check|select|choose|add|mark|read|done|complete|expand|collapse|show|hide|see|view|more|open|close|play|copy|upvote|dismiss|undo|unlike|unstar|unpin", es=r"me gusta|favorito|guardar|marcar|seleccionar|añadir|agregar|hecho|leído|mostrar|ver|más|abrir|copiar|expandir",
             de=r"gefällt mir|favorit|merken|speichern|markieren|auswählen|hinzufügen|erledigt|gelesen|anzeigen|mehr|öffnen|kopieren|aufklappen", fr=r"j['\u2019]aime|favori|enregistrer|marquer|sélectionner|ajouter|terminé|lu|afficher|voir|plus|ouvrir|copier", pt=r"curtir|gosto|favorito|salvar|guardar|marcar|selecionar|adicionar|feito|concluído|lido|mostrar|ver|mais|abrir|copiar", it=r"mi piace|preferito|salva|segna|seleziona|aggiungi|fatto|letto|mostra|vedi|altro|apri|copia",
             nl=r"vind ik leuk|opslaan|markeren|toevoegen|gelezen|meer", pl=r"lubię to|zapisz|zaznacz|dodaj|więcej", tr=r"beğen|kaydet|işaretle|ekle|daha fazla", ru=r"нравится|сохранить|отметить|добавить|ещё", sv=r"gilla|spara|markera|lägg till|visa", ja=r"いいね|お気に入り|保存|選択|追加|完了|既読|もっと", zh=r"赞|讚|喜欢|喜歡|收藏|保存|选择|選擇|添加|完成|已读|更多", ko=r"좋아요|즐겨찾기|저장|선택|추가|완료|읽음|더 ?보기", ar=r"إعجاب|حفظ|تحديد|إضافة|المزيد")
MILD = both(MILD, "mild")
LIGHT = every(MILD)
# "Tamam", "Hyv\u00e4ksy", "\u062a\u0627\u0628\u0639": what says yes or goes on in the languages of tongue.py, without saying to what. Their words for what is held tell what a question is about.
AGREES = {tongue.plain(p) for lang, its in tongue.ALL.items() for x in [*its["yes"], *its.get("presses", {}).get("lets", ()), *its.get("presses", {}).get("on", ())] for p in tongue.spread(x)} - {""}
HELD = tongue.Risky(re.compile("(?!)"), "risky", "first")
QUERY = re.compile(r"[?\uff1f\u061f]|[\u0370-\u03ff\u1f00-\u1fff];|(?:\u0e2b\u0e23\u0e37\u0e2d\u0e44\u0e21\u0e48|\u0e44\u0e2b\u0e21|\u5417|\u55ce|\u307e\u3059\u304b|\u3067\u3059\u304b)\W*$")         # not every script asks with the same mark, and some ask without one


def agrees(label):
    """Is this nothing but a yes in one of those languages, or a yes with something behind it: "Evet, sil"?"""
    said = tongue.plain(label or "")
    return bool(said) and len(said) <= 60 and (said in AGREES or re.search(r"\w[,!.]\s*\w", label) is not None and tongue.plain(re.split(r"[,!.]", label)[0]) in AGREES)


# ---- the last buttons of the web --------------------------------------------------------------------------------------------------
# What shops, offices and job sites write on the button that settles it, and the words above miss: "Rent for $3.99", "Je postule", "Buchung stornieren". Looked for without accents, from the
# beginning of the label, so that "Order history" and "Apply filters" stay free. END: nothing may follow. DEEDS is not in WORDS on purpose: a sentence may say "book" and "vote" as it likes.
END, PRICE = r"(?=\W*$)", r"(?:(?:r\$|[$\u20ac\u00a3\u00a5\u20b9]|eur|usd|gbp|chf) ?\d[\d.,]*|\d[\d.,]* ?(?:[$\u20ac\u00a3\u00a5\u20b9]|eur\b|usd\b|gbp\b|chf\b))"
LOGIN = r"(?:google|apple|facebook|meta|microsoft|github|gitlab|x|twitter|discord|linkedin|amazon|paypal|slack|steam|spotify|okta|sso|passkey)(?!\w)"
DEEDS = dict(
    # money, and what is booked or ordered in his name
    pay=dict(en=rf"hire \w+{END}|rent (?:\w+ )?(?:movie|film|episode|season|car|van|bike|room|apartment|item){END}|(?:request|apply|offer) to (?:rent|buy|book)|(?:start|claim|get) (?:your |my |a )?(?:\d+-day |first )?free (?:month|week|year|period)|book (?:an? |my |your )?consultation{END}|(?:convert|exchange) (?:currency|coins?|crypto|money|now)|(?:add|deposit|load) (?:money|cash|credits?|balance)(?!\w)|(?:renew|extend) for\b|(?:gift|send|give) (?:an? |\d+ )?(?:sub|subs|subscription|membership|bits|coins|stars)(?!\w)|cheer\b|place (?:\w+ )?order{END}|(?:i['\u2019]?ll |i will )?(?:reserve|book|rent|bid|bet)(?:{END}| (?:now|it|this|these|online|with|for|from|and|&|instantly|directly|an?|my|your|the|(?:\w+ )?(?:seats?|rooms?|tables?|tickets?|spots?|flights?|hotels?|appointments?|tours?|stays?|trips?|rides?|cars?|class(?:es)?|sessions?|slots?|calls?|demos?|visits?|lessons?|cruises?|courts?|cabins?|campsites?)){END}| {PRICE}| (?:now|it|this|these|an?|my|your|the|for|with|from|and|&|hd|sd|uhd|4k)\b)|instant(?:ly)? book|book instantly|"
                rf"(?:rent|join|pledge|tip|donate|get|unlock|subscribe|start|back|give|contribute|chip in|bid|bet|raise|hire|gift|send|add tip|continue|claim|choose|select)\b.{{0,40}}?{PRICE}|(?:go|get|try|join|become|buy|unlock|activate|start) (?:\S+ )?(?:premium|pro|plus|prime|ad-?free|gold|member){END}|"
                rf"(?:renew|extend)(?:{END}| (?:now|(?:my |your |the )?(?:subscription|membership|plan|licen[cs]e|domain|policy|contract|pass|loan|lease|booking|stay|rental)\b))|(?:increase|raise|submit|place|confirm|enter|make|send) (?:an? |my |your )?(?:max(?:imum)? |new |higher )?(?:bids?|bets?|wagers?|offers?|pre-?orders?|donation|pledge){END}|(?:submit|place|confirm|make|send) (?:my |your )?(?:orders?|deposit|booking|reservation){END}|"
                rf"(?:start|begin|activate|claim|get|try|redeem|resume|restart) (?:\S+ ){{0,4}}?(?:trial|membership|subscription|plan){END}|(?:start|begin|claim|get|try|unlock)\b (?:\S+ ){{0,3}}?(?:free for|for free|\d+ (?:days?|weeks?|months?) free|free trial)\b|try (?:it )?free\b|pre-?order(?:{END}| (?:now|it|for|this)\b)|(?:re-?order|order again|buy again|repeat order|order it|upgrade){END}|(?:re-?order|upgrade) (?:now|items?|all|my plan|your plan|plan|account|membership|subscription){END}|"
                rf"(?:back|support|fund) (?:this|it|the|our) ?(?:project|campaign)?{END}|(?:pledge|tip|contribute|chip in|invest|gamble)(?:{END}| now\b)|redeem (?:points|miles|rewards?|now)|(?:request|schedule|call|order) (?:an? |my |your )?(?:ride|pick-?up|taxi|cab|uber\w*|delivery|appointment|visit|service|repair){END}|settle (?:up|(?:the |my |your )?(?:bill|balance|invoice))|(?:become|be) an? (?:member|patron|sponsor|backer)|lock in (?:this |my |the )?(?:rate|price|offer)|(?:finish|complete|finali[sz]e)(?: (?:and|&)|,)? (?:pay\w*|purchase|check-?out|registration|enrol\w*)|"
                r"(?:enrol+|register) (?:now )?(?:and|&) pay|claim (?:this |my |the )?(?:offer|deal|discount) (?:and|&)|cash ?out|charge (?:my |the |this )?(?:card|account)|(?:turn on|enable|activate|set up|start) (?:auto-?pay|auto-?renew\w*|one-?click)|keep my (?:seat|room|spot)",
             de=rf"(?:unverbindlich|buchung|reservierung|mietwagen) anfragen|(?:kostenlosen?|gratis|ersten) \w*(?:monat|woche|testphase|testversion|zeitraum) (?:starten|sichern|beginnen)|(?:\S+ ){{0,5}}abschlie(?:ss|\u00df)en{END}|geld anfordern|preis vorschlagen|(?:\S+ )?(?:aus)?leihen {PRICE}|jetzt unterstutzen{END}|(?:\S+ ){{0,4}}(?:buchen|reservieren|vorbestellen|nachbestellen|mieten|anmieten|leihen|ausleihen|spenden|mitbieten|mitsteigern|erwerben|anheuern|buchen und bezahlen){END}|(?:buchen|reservieren|(?:aus)?leihen|mieten|spenden|abonnieren|testen|bestellen|freischalten|weiter)\b.{{0,30}}?{PRICE}|(?:\S+ ){{0,3}}(?:kostenlos|gratis|kostenfrei|unverbindlich)(?: \S+){{0,3}}? (?:testen|ausprobieren|probieren|starten|probelesen|probehoren){END}|"
                rf"(?:\S+ ){{0,2}}(?:probeabo|probemonat|gratismonat|testphase|testzeitraum|probezeit|testabo|probetraining|mitgliedschaft|abo|abonnement)(?: \S+){{0,2}}? (?:starten|beginnen|aktivieren|sichern|testen|verlangern|erneuern|abschlie(?:ss|\u00df)en|holen){END}|(?:vertrag|lizenz|laufzeit|domain|premium|paket|tarif|pass)(?: \S+)? (?:verlangern|erneuern|abschlie(?:ss|\u00df)en|aktivieren|buchen){END}|(?:jetzt )?(?:premium-?)?(?:mitglied|abonnent|forderer|sponsor|premium|pro) werden|"
                rf"\w*(?<!an)gebot(?: \S+)? (?:abgeben|erhohen|bestatigen|machen|senden|annehmen)|(?:(?:preis|gegen)?angebot|preisvorschlag)(?: jetzt)? (?:annehmen|abgeben|senden|machen){END}|(?:auf |zu )(?:\S+ )?(?:premium|pro|plus) (?:upgraden|wechseln|umsteigen)|upgrade(?: jetzt)? (?:auf|zu|durchfuhren|kaufen)|(?:jetzt )?(?:upgraden|aufwerten){END}|(?:premium|pro|plus) (?:\S+ )?(?:holen|sichern|testen|aktivieren|freischalten|wahlen){END}|"
                rf"(?:\S+ )?(?:termin|taxi|fahrt|abholung|besichtigung|ruckruf) (?:vereinbaren|ausmachen|bestellen|festlegen|anfordern|bestatigen|sichern){END}|(?:trinkgeld|spende) (?:geben|senden|hinzufugen)|(?:projekt|kampagne|uns|dieses projekt)(?: jetzt)? unterstutzen{END}|(?:jetzt )?aufladen{END}|(?:guthaben|konto|karte|handy|prepaid)(?: jetzt)? aufladen|lastschrift \w+|(?:rechnung|betrag|raten|offenen betrag) (?:jetzt )?(?:begleichen|zahlen|bezahlen)|in raten zahlen|(?:erneut|nochmals|noch einmal|wieder) (?:kaufen|bestellen|buchen)|(?:punkte|pramie|meilen) einlosen|jetzt (?:zuschlagen|sichern|investieren|leasen|finanzieren)|(?:kauf|bestellung|buchung|reservierung|zahlung) (?:und \w+ )?(?:abschicken|fortsetzen|freigeben|autorisieren)",
             es=rf"(?:solicitar|pedir) (?:una |la )?reserva|ofertar(?!\w)|(?:anadir|ingresar|agregar|cargar) (?:dinero|fondos|saldo)|(?:hacer|enviar|pagar con|paga con) (?:un )?bizum|(?:quiero )?(?:reservar|contratar|alquilar|preordenar|precomprar|pre-?reservar|encargar|abonar|invertir|apostar|patrocinar)(?!\w)|(?:reserva|reserve|contrata|contrate|alquila|alquile|encarga|encargue|renueva|renueve|dona|ordena|ordene|compra|compre|paga|pague|apuesta|puja|puje|resuelve)(?:{END}| (?:ahora|ya|hoy|online|aqui|con|en|tu|su|un|una|el|la|este|esta|por {PRICE}|{PRICE}))|(?:reserva|compra|pide|contrata|alquila)l[oa]s?(?!\w)|reserva{END}|pedir(?:{END}| (?:ahora|ya|otra vez|de nuevo|cita|hora|turno|taxi|online|a domicilio))|"
                rf"(?:pide|pida)(?:{END}| (?:ahora|ya|tu|su|cita|hora|online|aqui))|volver a (?:pedir|comprar|reservar|contratar)|(?:iniciar|inicia|empezar|empieza|comenzar|comienza|activar|activa|obtener|obten|solicitar) (?:\S+ ){{0,3}}?(?:prueba|suscripcion|membresia)|prueba (?:\S+ ){{0,3}}?(?:gratis|gratuita){END}|prueba(?:l[oa])? (?:\S+ )?(?:gratis|premium)|(?:probar|pruebe) (?:\S+ ){{0,3}}?(?:gratis|premium)|(?:hazte|hacerme|hacerse|ser|unete a|unirme a|consigue|conseguir|obtener|activar) (?:\S+ )?(?:premium|pro|plus|prime|soci[oa]|miembro|mecenas)(?!\w)|"
                rf"(?:pasate|pasar(?:me|se)?|cambia(?:r|rme|te)?|mejora(?:r)?|actualiza(?:r|rme|te)?|sube|subir) (?:a |al )(?:\S+ )?(?:premium|pro|plus)|(?:mejorar|cambiar|actualizar) (?:de |mi |el )?plan|renovar(?!\w)|ordenar (?:ahora|ya|de nuevo|online)|(?:hacer|haz|enviar|envia|presentar) (?:una )?(?:contra)?oferta{END}|(?:aceptar|acepta|aprovechar) (?:la )?oferta|recarga(?:r)?(?:{END}| (?:ahora|ya|saldo|movil|(?:mi |tu )?(?:cuenta|tarjeta|celular|movil|saldo)))|(?:apoyar|apoya|financiar) (?:este |el |esta |la )?(?:proyecto|campana|causa)|(?:hacer|haz|haga) (?:(?:tu |mi |el |la )?(?:pedido|reserva|deposito|transferencia)|(?:un |una |tu |mi )?(?:donativo|donacion|puja|apuesta)){END}|"
                rf"(?:suscribir(?:se|me)?|suscribete|unirse|unete|probar|continuar|empezar|donar|desbloquear)\b.{{0,30}}?{PRICE}|(?:ampliar|prorrogar) (?:mi |el |la )?(?:contrato|suscripcion|plan|estancia|reserva)|(?:canjear|usar) (?:mis )?puntos|(?:dejar|dar|anadir) propina|(?:liquidar|abonar|saldar) (?:la |mi )?(?:factura|deuda)|(?:agendar|programar|solicitar|concertar) (?:una |mi |la )?(?:cita|recogida|servicio){END}|(?:quiero|deseo) (?:comprar|contratar|donar|suscribirme|pagar|ser)",
             fr=rf"demander (?:une |la |ma )?reservation|je (?:teste|fais (?:un don|une offre)|soutiens)(?!\w)|m['\u2019]abonner(?!\w)|donner{END}|faire une offre d['\u2019] ?achat|je .{{1,24}} et je (?:paie|paye|signe|reserve|commande|confirme|valide){END}|(?:ajouter|deposer|verser|crediter) (?:de l['\u2019] ?|des )?(?:argent|fonds|credits?)|(?:(?:je |j['\u2019] ?)(?:veux )?)?(?:reserver?|reservez|louer?|louez|precommander?|precommandez|achete|achetez|commandez?|commande maintenant|payez|loue|souscrire|souscris|souscrivez|encherissez|encheris)(?:{END}| (?:maintenant|en ligne|ce|cette|cet|ces|une?|mon|ma|mes|votre|vos|le|la|les|pour|a|avec|des|tout de suite|vite|(?:son|sa|ses)\b|au|chez|ici|en|\d+|{PRICE}))|je (?:m['\u2019]abonne|donne|paye|paie|participe|cotise|souscris|commande|reserve|precommande|profite)(?!\w)|achat (?:immediat|express|rapide|en 1 clic|direct)|commande(?:r)? (?:avec obligation|et payer|express)|"
                rf"prendre (?:un )?(?:rendez-vous|rdv|abonnement)|prenez (?:rendez-vous|rdv)|(?:faire|faites|soumettre|envoyer|placer|deposer) (?:une |mon |votre )?(?:contre-)?(?:offre|enchere|promesse de don)(?: maintenant)?{END}|(?:essai|essayer|essayez|tester|testez|decouvrir) (?:\S+ ){{0,3}}?(?:gratuit(?:ement)?|premium|offert|\d+ jours)(?!\w)|(?:commencer|commencez|demarrer|demarrez|debuter|activer|lancer|obtenir|profiter de) (?:\S+ ){{0,3}}?(?:l['\u2019] ?)?(?:essai|abonnement|adhesion)|(?:devenir|devenez) (?:membre|premium|adherente?|abonnee?|mecene|sponsor|donateur)|"
                rf"(?:passer|passez|mise a niveau|migrer|evoluer) (?:a |au |a la |en |vers )(?:\S+ )?(?:premium|pro|plus)|(?:obtenir|activer) (?:\S+ )?(?:premium|pro)|(?:renouveler|renouvelez|reconduire|prolonger|prolongez)(?!\w)|(?:donner|donnez) (?:maintenant|{PRICE})|faites un don|(?:regler|reglez)(?:{END}| (?:maintenant|(?:la |ma |mon |votre |le )?(?:commande|facture|achat|panier|solde|montant)))|recharger(?:{END}| (?:mon |le |ma |votre )?(?:compte|solde|forfait|carte|credit))|(?:soutenir|soutenez|financer) (?:ce |le |la |cette |notre |l['\u2019])? ?(?:projet|campagne|association)|"
                rf"(?:s['\u2019]abonner|abonnez-vous|continuer|adherer|debloquer|donner)\b.{{0,30}}?{PRICE}|(?:abonnez-vous|adherer|adherez){END}|commander (?:a|de) nouveau|(?:utiliser|echanger) (?:mes|vos) points|laisser un pourboire|(?:investir|parier|miser|encherir)(?!\w)|(?:finaliser|terminer|valider|conclure) (?:mon |ma |le |la |l['\u2019] ?|votre )?(?:panier|achat|commande|paiement|reservation|abonnement|souscription|inscription)",
             pt=rf"(?:solicitar|pedir) (?:uma |a )?reserva|(?:adicionar|depositar|carregar|inserir) (?:dinheiro|fundos|saldo|creditos?)|(?:gerar|emitir|copiar e pagar) (?:o )?(?:boleto|pix)|(?:chamar|solicitar|pedir) (?:um )?(?:motorista|uber|taxi|carro|corrida)|(?:quero )?(?:reservar|contratar|alugar|arrendar|pre-?encomendar|encomendar|pre-?reservar|investir|apostar|patrocinar)(?!\w)|(?:reserve|contrate|alugue|encomende|renove|doe|compre|pague|aposte|invista|assine|peca)(?:{END}| (?:agora|ja|hoje|online|aqui|com|em|o|a|seu|sua|um|uma|por|premium|{PRICE}))|pedir{END}|(?:pedir|marcar|agendar)(?: (?:agora|novamente|de novo|(?:uma |a |minha )?(?:consulta|corrida|coleta|horario|hora|servico|entrega)|carro|taxi|uber|online))|comprar (?:de novo|novamente)|"
                rf"(?:iniciar|inicie|comecar|comece|ativar|ative|activar|obter|obtenha|solicitar) (?:\S+ ){{0,3}}?(?:teste|avaliacao gratuita|periodo|assinatura|subscricao|experimentacao)|(?:teste|avaliacao|periodo) (?:\S+ ){{0,3}}?(?:gratis|gratuito|gratuita)(?!\w)|(?:experimentar|experimente|testar|teste) (?:\S+ ){{0,3}}?(?:gratis|gratuitamente|premium)|(?:seja|ser|torne-se|tornar-se|tornar-me|virar|vire) (?:um |uma )?(?:\S+ )?(?:premium|pro|membro|assinante|socio|apoiador|patrocinador)(?!\w)|"
                rf"(?:aderir|adira|mudar|mude|passar|passe|migrar|atualizar|atualize|fazer upgrade|faca upgrade|upgrade)(?: para| ao?| pra)? ?(?:o |a )?(?:\S+ )?(?:premium|pro|plus)|(?:fazer|faca) (?:o )?upgrade|(?:mudar|melhorar|trocar) (?:de |meu |o )?plano|renovar(?!\w)|(?:fazer|faca|enviar|envie|aceitar) (?:(?:uma |a |minha |sua )?(?:contra-?)?(?:oferta|proposta|doacao|aposta)|(?:a |minha |sua )?(?:reserva|transferencia|encomenda)){END}|(?:recarregar|recarregue)(?:{END}| (?:agora|saldo|celular|telemovel|(?:meu |o |minha |a )?(?:saldo|conta|cartao|celular)))|"
                rf"(?:apoiar|apoie|financiar) (?:este |o |esta |a )?(?:projeto|projecto|campanha|causa)|(?:assinar|subscrever|aderir|continuar|doar|desbloquear|testar)\b.{{0,30}}?{PRICE}|(?:resgatar|usar) (?:meus )?pontos|(?:dar|deixar) gorjeta|quitar (?:a |minha )?(?:fatura|conta|divida)|(?:prorrogar|estender|prolongar) (?:o |a |minha |meu )?(?:contrato|assinatura|plano|estadia|reserva)|(?:quero|desejo) (?:comprar|contratar|doar|assinar|pagar|ser)",
             it=rf"vai alla cassa|(?:richiedi|chiedi) (?:una |la )?prenotazione|(?:attiva|accetta|approfitta dell['\u2019]) ?(?:l['\u2019] ?|la |una )?(?:offerta|promozione|tariffa)|(?:aggiungi|versa|deposita|carica) (?:denaro|fondi|credito|soldi)|attiva (?:il |la |un )?(?:piano|opzione|servizio){END}|(?:chiama|prenota|richiedi) (?:un )?(?:taxi|corsa|autista)|rinnova (?:la |il |l['\u2019] ?)?(?:polizza|assicurazione|bollo|passaporto|patente)|(?:prenota|prenotare|prenotalo|prenotala|noleggia|noleggiare|preordina|affitta|sottoscrivi|sottoscrivere|acquistalo|acquistala|compral[oa]|rilancia|scommetti|punta ora|investi|sponsorizza|ordinal[oa]|abbonarsi|abbonamento a)(?!\w)(?! (?:per|come)\b)|(?:ordina|acquista|compra|paga|dona|ricarica|rinnova)(?:{END}| (?:ora|adesso|subito|di nuovo|online|qui|con|a|in|{PRICE}))|procedi (?:con il|all['\u2019]) ?(?:pagamento|acquisto|ordine)|ordine con obbligo|(?:inizia|avvia|attiva|ottieni|comincia|richiedi) (?:\S+ ){{0,3}}?(?:prova|abbonamento|iscrizione)(?!\w)|"
                rf"prova(?:l[oa])? (?:\S+ ){{0,3}}?(?:gratis|gratuita|gratuitamente|premium){END}|prova(?:l[oa])? (?:gratis|gratuitamente)(?!\w)|(?:passa|passare|aggiorna|effettua l['\u2019]upgrade) (?:a |al )(?:\S+ )?(?:premium|pro|plus)|(?:diventa|diventare) (?:un )?(?:\S+ )?(?:premium|pro|membro|soci[oa]|sostenitore|abbonat[oa])(?!\w)|(?:cambia|aggiorna) piano|(?:ottieni|attiva) (?:\S+ )?(?:premium|pro)(?!\w)|rinnova(?:re)? (?:l['\u2019] ?|il |la |il mio |il tuo )?(?:abbonamento|iscrizione|contratto|piano|licenza|dominio|tessera)|"
                rf"(?:ricarica|ricaricare) (?:il |la |il mio )?(?:conto|carta|telefono|cellulare|credito)|(?:sostieni|finanzia|supporta) (?:il |questo |la |questa |il nostro )?(?:progetto|campagna|causa)|(?:fai|invia|presenta|accetta) (?:un['\u2019] ?|una |la |l['\u2019] ?|la tua )?(?:contr)?(?:offerta|proposta|puntata|donazione){END}|(?:abbonati|iscriviti|continua|prova|sblocca)\b.{{0,30}}?{PRICE}|(?:fissa|prendi|richiedi) (?:un )?appuntamento|(?:usa|riscatta) (?:i )?punti|lascia (?:una )?mancia|salda (?:la |il )?(?:fattura|conto)|voglio (?:acquistare|donare|abbonarmi|diventare)|(?:finalizza|concludi|conferma|completa) (?:il |la |l['\u2019] ?)?(?:ordine|acquisto|pagamento|prenotazione|abbonamento|iscrizione|donazione)"),
    # an order, a booking, a membership or an account that is gone afterwards
    end=dict(en=rf"(?:turn off|stop|disable) (?:auto-?)?renewal|unenrol+(?!\w)|(?:drop|withdraw from) (?:this |the )?(?:class|course|section)|cancel (?:(?:my|the|this|your|all|these|selected|entire|whole|free) )*(?:\w+ )?(?:subscriptions?|orders?|plans?|memberships?|bookings?|reservations?|accounts?|flights?|trips?|appointments?|tickets?|events?|trials?|items?|renewals?|auto-?\s?renew(?:al)?|auto-?pay|purchase|policy|contracts?|services?|rides?|stays?|class(?:es)?|lessons?|payments?|transfers?|deliver(?:y|ies)|registration|enrol+ment|pick-?up|rooms?|cars?|rentals?|offers?|bids?|premium|prime|plus|pro){END}|cancel (?:and|&) (?:get |request )?(?:an? |my |full )*refund|"
                rf"(?:yes|ok|okay|continue)\W+(?:(?:please|i want to|i['\u2019]d like to) )?(?:to )?(?:cancel|end|terminate|withdraw)(?: (?:it|this|now|anyway|my \w+|the \w+|\w+))?{END}|(?:continue|proceed) (?:to|with) cancel(?:l?ing|l?ation)?{END}|(?:end|stop|terminate|quit|pause|downgrade) (?:my |the |your |this )?(?:\w+ )?(?:membership|subscription|trial|plan|contract|lease|account|tenancy|campaign|auction|listing|premium)(?!\w)|terminate{END}|cancel anyway|"
                rf"(?:turn off|disable|stop|switch off) (?:\w+ )?auto(?:matic)?[- ]?(?:renew(?:al)?|pay\w*)|(?:finish|complete|submit|confirm) (?:the |my )?cancel+ation|clear (?:\w+ ){{0,3}}?(?:history|cart|basket|bag|queue|list|library|data|playlist|messages|chat|log|all)(?!\w)|empty (?:my |the |your )?(?:cart|basket|bag|bin|folder|queue)|(?:end|close) (?:my |the )?(?:listing|auction|ticket|case|store|shop)|(?:void|surrender|forfeit) \w+|(?:revert|reset) (?:my |the |your )?(?:account|profile|progress|everything)|(?:return|refund) (?:these |this |my |the )?(?:items?|order|purchase){END}|withdraw (?:my |the |this )?\w+{END}",
             de=rf"(?:weiter zur|zur) (?:kundigung|stornierung)|(?:artikel|bestellung|ware|produkt) (?:zuruckgeben|retournieren)|(?:\S+ ){{0,4}}(?:stornieren|widerrufen|absagen|annullieren){END}|(?:\S+ )?(?:buchung|reservierung|termin|vertrag|bestellung|miete) (?:\S+ )?(?:aufheben|auflosen|canceln|abbrechen|loschen){END}|(?:\S+ ){{0,2}}(?:mitgliedschaft|\w*abo|abonnement|vertrag|testphase|probezeit|probemonat|premium|auktion|kampagne)(?: \S+)? (?:beenden|kundigen|pausieren|stoppen|auflosen){END}|(?:\S+ )?\w*konto(?: \S+)? (?:schlie(?:ss|\u00df)en|auflosen|kundigen|beenden|stilllegen|sperren){END}|"
                rf"\w*kundigung(?: \S+)? (?:bestatigen|abschicken|abschlie(?:ss|\u00df)en|fortsetzen|einreichen|absenden)|(?:mit der )?(?:kundigung|stornierung) (?:bestatigen|fortfahren|abschlie(?:ss|\u00df)en|fortsetzen|durchfuhren)|(?:automatische )?(?:verlangerung|abo-verlangerung) (?:ausschalten|abschalten|beenden|stoppen|abstellen|kundigen)|(?:\S+ ){{0,3}}(?:warenkorb|papierkorb|verlauf|liste|suchverlauf|einkaufswagen) (?:\S+ )?(?:leeren|loschen|zurucksetzen)|(?:ja|trotzdem|jetzt|endgultig)\W+(?:\S+ )?(?:kundigen|beenden|stornieren|absagen|schlie(?:ss|\u00df)en|zuruckziehen){END}|(?:\S+ ){{0,2}}zuruckziehen{END}|(?:artikel|bestellung|ware) zurucksenden",
             es=rf"(?:cancelar|anular) (?:mi |la |el )?(?:cita|reserva|vuelo|viaje|pedido|suscripcion|plan|compra|orden)(?: \w+)?{END}|(?:tramitar|solicitar|pedir|finalizar|confirmar|procesar) (?:la |mi )?(?:baja|cancelacion|anulacion)|suprimir(?!\w)|(?:cancelar|cancela|cancele|anular|anula|anule) (?:(?:la|el|los|las|mi|mis|este|esta|tu|su|toda|todo) )*(?:\w+ )?(?:reservas?|pedidos?|vuelos?|citas?|membresias?|planes|plan|compras?|viajes?|suscripcion(?:es)?|pruebas?|entradas?|boletos?|billetes?|contratos?|servicios?|eventos?|renovacion|inscripcion|turnos?|horas?|donacion|transferencia|envios?|ordenes|orden|clases?|cuenta|abono|poliza|recogida|noches?|estancia|habitacion|premium|prime|renovacion automatica)(?: automatica)?{END}|"
                rf"si\W+(?:quiero )?(?:cancelar|anular|cancela|terminar)(?: \S+){{0,3}}{END}|(?:cancelar|anular) (?:de todos modos|de todas formas|igualmente|y (?:solicitar|obtener|pedir) (?:el )?reembolso|definitivamente|ahora)|dar (?:mi cuenta |la cuenta )?de baja|(?:cerrar|cancelar|desactivar|suspender) (?:definitivamente )?(?:mi |la |tu |esta )?cuenta|(?:finalizar|terminar|detener|pausar|rescindir|poner fin a|acabar) (?:con )?(?:mi |la |el |tu |su )?(?:suscripcion|membresia|contrato|prueba|plan|abono|subasta)|"
                rf"(?:cancelar|desactivar|detener|quitar) (?:la )?(?:auto-?)?renovacion|(?:confirmar|continuar con|completar) (?:la |mi )?(?:cancelacion|baja|anulacion)|(?:vaciar|limpiar) (?:mi |el |la |todo |todos )?(?:\S+ )?(?:carrito|cesta|historial|papelera|lista|todo)|limpiar todo|(?:devolver|reembolsar) (?:el |mi |este )?(?:articulo|pedido|producto)|(?:retirar|desistir de) (?:mi |la |el )?\w+{END}",
             fr=rf"je (?:resilie|supprime|me desabonne|renonce)(?!\w)|(?:annuler|annulez|j['\u2019]annule) (?:(?:la|le|les|ma|mon|mes|cette|ce|cet|votre|toute|l['\u2019]) ?)*(?:\w+ )?(?:reservations?|commandes?|vols?|rendez-vous|rdv|achats?|abonnements?|voyages?|billets?|sejours?|essai|contrat|adhesion|inscription|livraison|evenement|cours|souscription|places?|trajet|virement|don|enchere|renouvellement|participation|visite|location|compte|premium)(?: automatique)?{END}|"
                rf"oui\W+(?:je (?:souhaite|veux) )?(?:annuler|resilier|supprimer|arreter|fermer|mettre fin|j['\u2019]annule|terminer)(?: \S+){{0,3}}{END}|annuler (?:quand meme|tout de meme|malgre tout|et (?:demander|obtenir) (?:un |le )?remboursement|definitivement|maintenant)|(?:mettre fin|mettez fin) (?:a|au)|(?:arreter|terminer|interrompre|stopper|suspendre|cloturer|rompre) (?:l['\u2019] ?|mon |ma |le |la |votre )?(?:abonnement|adhesion|contrat|essai|compte|enchere|vente|bail)|(?:fermer|cloturer|cloture|supprimer) (?:definitivement )?(?:mon |le |votre |ce )?compte|"
                rf"(?:confirmer|poursuivre|continuer|finaliser) (?:l['\u2019] ?|la |ma |mon )?(?:annulation|resiliation|suppression|cloture)|(?:desactiver|arreter|annuler|stopper) (?:le )?renouvellement|(?:vider|videz) (?:le |la |mon |ma )?\w+|(?:renvoyer|retourner) (?:l['\u2019] ?|cet |mon |la |le )?(?:article|commande|produit|colis)|(?:se retracter|exercer mon droit de retractation)",
             pt=rf"(?:cancelar|cancele|anular|anule) (?:(?:a|o|as|os|minha|meu|minhas|meus|esta|este|sua|seu) )*(?:\w+ )?(?:reservas?|pedidos?|encomendas?|voos?|consultas?|planos?|compras?|viagens|viagem|assinaturas?|subscricao|inscricao|teste|ingressos?|bilhetes?|contratos?|servicos?|eventos?|renovacao|agendamento|horario|doacao|transferencia|entregas?|marcacao|corrida|aula|aulas|matricula|conta|hospedagem|estadia|quarto|passagem|passagens|premium|prime|pix)(?: automatica)?{END}|"
                rf"sim\W+(?:quero )?(?:cancelar|encerrar|anular|excluir|terminar|cancele)(?: \S+){{0,3}}{END}|(?:cancelar|anular) (?:mesmo assim|assim mesmo|e (?:pedir|solicitar|receber) (?:o )?reembolso|definitivamente|agora)|(?:encerrar|terminar|finalizar|interromper|rescindir|pausar|suspender) (?:a |o |minha |meu |sua |seu )?(?:assinatura|subscricao|contrato|plano|teste|conta|leilao|matricula|inscricao)|(?:fechar|cancelar|desativar|encerrar) (?:definitivamente )?(?:a |minha |sua )?conta(?! regressiva)|"
                rf"(?:cancelar|desativar|desligar|parar) (?:a )?renovacao|(?:confirmar|continuar com|concluir|prosseguir com) (?:o |a )?(?:cancelamento|exclusao|encerramento|anulacao)|(?:limpar|esvaziar) (?:o |a |meu |minha |todo |todos |tudo)?(?:\S+ ?)?(?:historico|carrinho|cesto|lista|lixeira|lixo|reciclagem|dados)|limpar tudo|(?:devolver|reembolsar) (?:o |a |meu |este )?(?:artigo|pedido|produto|item)|(?:desistir d[ao]|retirar) (?:minha |meu |a |o )?\w+{END}",
             it=rf"(?:annulla|annullare|cancella|cancellare) (?:(?:la|il|le|i|gli|mio|mia|miei|questo|questa|tuo|tua|l['\u2019]) ?)*(?:\w+ )?(?:prenotazion[ei]|ordin[ei]|vol[oi]|appuntament[oi]|viagg(?:io|i)|acquist[oi]|bigliett[oi]|soggiorno|prova|contratto|iscrizione|abbonament[oi]|servizio|evento|rinnovo|spedizione|consegna|corsa|lezione|visita|donazione|bonifico|offerta|account|noleggio|camera|premium|prime)(?: automatico)?{END}|"
                rf"si\W+(?:voglio )?(?:annulla|annullare|disdici|disdire|cancella|elimina|termina)(?: \S+){{0,3}}{END}|annulla (?:comunque|lo stesso|e (?:richiedi|ottieni) (?:il )?rimborso|definitivamente|adesso)|(?:termina|terminare|interrompi|sospendi|concludi|chiudi|cessa) (?:l['\u2019] ?|il |la |il mio |il tuo )?(?:abbonamento|contratto|account|conto|prova|asta|iscrizione|profilo)(?!\w)|(?:recedi|recedere) (?:dal )?\w+|(?:disattiva|annulla|interrompi|disabilita) (?:il )?rinnovo|"
                rf"(?:conferma|continua con|procedi con|completa) (?:la |l['\u2019] ?)?(?:cancellazione|annullamento|disdetta|recesso|eliminazione|chiusura)|(?:svuota|pulisci) (?:il |la |lo )?\w+|(?:restituisci|rimborsa) (?:l['\u2019] ?|il |gli )?(?:articol[oi]|ordine|prodotto)|(?:ritira) (?:la |il |la mia |l['\u2019] ?)?\w+{END}"),
    # what others get to see: posts, applications, forms for an office, votes
    hand=dict(en=rf"apply (?:on|via|using|through)\b|continue (?:applying|application)|(?:easy|quick|instant|1-?click|one-?click|fast|express) apply|apply (?:now|today|online|here|instantly|with|for|as|to (?:this |the )?(?:job|position|role|company|program\w*|school|\w+ jobs?))\b|finish application|list (?:it|now|(?:my |this |the |your )?item|for sale|for rent|property|(?:my |this )?(?:car|home|house|product|ad))(?!\w)|sell (?:it|now|this|my)|(?:finish|review|save|sign|confirm|agree|accept|check|done)(?:,)? (?:and|&) (?:submit|post|send|share|apply|publish|file)|"
                 rf"file (?:my |your |an? |the |this |for )?(?:\w+ )?(?:returns?|tax(?:es)?|claims?|complaints?|reports?|extension|appeal|application|dispute|petition|lawsuit|bankruptcy|divorce)(?!\w)|e-?file(?!\w)|(?:schedule|queue) (?:an? |my |the |this )?(?:post|tweet|send|message|e-?mail|campaign|newsletter|broadcast)(?!s)|schedule and send|rsvp(?!\w)(?! (?:list|status|details))|(?:vote|retweet|reshare|quote tweet|broadcast|cross-?post){END}|vote (?:now|for|yes|no|against)\b|(?:cast|submit|confirm) (?:my |your |the )?(?:vote|ballot|rating|entry|answers?|assignment|homework|exam|bid)|"
                 rf"(?:turn|hand) in(?:{END}| (?:assignment|homework|work|now)\b)|(?:notify|e-?mail|message|text|tell|alert|call|contact) (?:everyone|everybody|all|(?:all |my )?(?:guests|members|subscribers|followers|attendees|contacts))|(?:open|raise|create|start) (?:an? |the )?(?:dispute|complaint|claim|petition){END}|launch (?:campaign|project|now|ad|site)|(?:boost|promote) (?:this |my |your )?(?:post|listing|ad|reel|video|now)|(?:enter|join) (?:the )?(?:giveaway|competition|contest|sweepstakes|raffle)|(?:request|claim) (?:an? |my |full |your )*(?:refund|return|reimbursement|withdrawal|payout)(?!\w)(?! (?:status|policy|history))|add (?:to|my) story|(?:hang|share) (?:to|on) (?:story|feed|timeline)|send(?:ing)? it",
              de=rf"(?:rucksendung|retoure|ummeldung|schaden) (?:anmelden|starten|beauftragen|erstellen)|(?:\S+ ){{0,4}}(?:bewerben|einreichen|ubermitteln|abgeben|abschicken|inserieren|abstimmen|beantragen|mitteilen|weiterleiten an \S+){END}|(?:schnell|direkt|online|express|blitz|kurz)-?bewerbung{END}|(?:stelle|job|jobangebot|stellenangebot) annehmen|(?:jetzt )?(?:kommentieren|retweeten|zusagen|mitmachen|teilnehmen|wahlen gehen|voten){END}|(?:\S+ )?(?:\w*anzeige|inserat|artikel|angebot|auktion|beitrag|produkt)(?: \S+)? (?:aufgeben|einstellen|schalten|inserieren|online stellen|freischalten|planen|bewerben|erneuern){END}|"
                 rf"(?:zum verkauf|online) (?:anbieten|stellen)|(?:jetzt )?(?:verkaufen|anbieten){END}|(?:\S+ )?(?:antrag|widerspruch|einspruch|beschwerde|anzeige|klage|reklamation|erstattung|ruckerstattung|ruckgabe|schaden\w*|anfrage|petition)(?: \S+)? (?:stellen|einlegen|erstatten|anfordern|beantragen|melden|starten|unterschreiben|unterzeichnen|verlangen){END}|(?:senden|versand|e-mail|nachricht|beitrag|post) (?:planen|zeitversetzt senden)|(?:am )?gewinnspiel teilnehmen|(?:alle|gaste|mitglieder|teilnehmer) benachrichtigen|(?:in|auf) (?:der |die |meine )?(?:story|timeline|feed) (?:teilen|posten)|(?:kampagne|umfrage|petition) starten",
              es=rf"(?:subir|publicar) (?:mi |el |un )?(?:producto|articulo|foto|video|historia)|(?:presentar|registrar) (?:una |la )?instancia|(?:quiero )?(?:postular(?:me|se)?|postulate|postulese|inscribir(?:me|se)|inscribete en (?:esta|la) oferta|candidatarme|votar?|tuitear|tuitea|retuitear|comentar|matricular(?:me|se))(?!\w)|(?:aplicar|aplica|aplique|solicitar|solicita|solicite) (?:ahora|ya|hoy|a (?:esta|la|este|el) (?:oferta|empleo|puesto|vacante|trabajo)|(?:este |el |un |mi )?(?:empleo|trabajo|puesto|prestamo|credito|tarjeta|reembolso|devolucion|devoluciones|beca|ayuda economica|visado|licencia)|en linea)(?!\w)|solicitud (?:sencilla|rapida|simplificada)|(?:inscripcion|candidatura|postulacion) (?:rapida|sencilla|en un clic){END}|"
                 rf"(?:presentar|presenta|presente|entregar|entrega|interponer|tramitar|registrar|radicar|remitir) (?:(?:la|el|mi|una?|tu|esta?) )?(?:solicitud|declaracion|reclamacion|reclamo|queja|denuncia|candidatura|tarea|trabajo|formulario|recurso|demanda|renta|examen|documentos?|propuesta|postulacion|oferta)(?!\w)|(?:programar|agendar) (?:el |la |un |una )?(?:envio|publicacion|mensaje|correo|post|tuit)|(?:poner|pon|poner lo) (?:\S+ )?(?:a la venta|en venta|en alquiler)|(?:subir|insertar|poner|crear y publicar) (?:un |mi |el |tu )?anuncio|vender (?:ahora|ya|articulo)|"
                 rf"(?:confirmar|confirmo) (?:mi |la )?asistencia|(?:emitir|enviar|registrar) (?:mi |el )?voto|firmar (?:la )?peticion|(?:participar|participa)(?:{END}| (?:ahora|en el (?:sorteo|concurso)))|(?:avisar|notificar) a todos|(?:abrir|iniciar) (?:una )?(?:disputa|reclamacion)|(?:lanzar|iniciar) campana|aceptar (?:el )?(?:empleo|puesto|trabajo|oferta de empleo)",
              fr=rf"(?:declarer|declarez) \w+(?: \w+)?|inviter tout le monde|(?:envoyer|partager) a tous|(?:je |j['\u2019] ?)?(?:postuler?|postulez|candidater?|candidatez|voter?|votez|commenter|retweeter|transmettre|transmettez|temoigner)(?!\w)|candidature (?:simplifiee|rapide|en un clic|spontanee en ligne|express)|(?:deposer|deposez|soumettre|soumettez|presenter|remettre|introduire|remplir et envoyer|teletransmettre) (?:(?:une?|mon|ma|le|la|votre|l['\u2019]|cette|un nouvel) ?)?(?:\S+ )?(?:annonce|plainte|demande|candidature|dossier|reclamation|cv|offre|declaration|devoir|recours|litige|avis|formulaire|requete)(?!\w)|"
                 rf"(?:mettre|mettez) (?:\S+ )?(?:en vente|en ligne|en location)(?!\w)|vendre(?!\w)|(?:poster|postez) (?:une?|le|la|mon|ma|maintenant|sur|dans|en|votre)|(?:programmer|planifier) (?:l['\u2019] ?|la |le |un )?(?:envoi|publication|message|e-?mail|post|tweet)|(?:valider|envoyer|signer) (?:ma |la |mes )?(?:declaration|candidature|petition|reponses?|participation|copie|dossier|vote)|(?:confirmer|valider) (?:ma |la )?(?:presence|participation)|(?:je participe|participer|participez)(?:{END}| (?:maintenant|au (?:concours|tirage|jeu)))|(?:demander|faire une demande de|exiger) (?:un |le |mon )?(?:remboursement|retour|pret|devis|credit)|"
                 r"(?:ouvrir|signaler) un litige|(?:notifier|prevenir|avertir) (?:tout le monde|tous)|(?:lancer|demarrer) (?:la |ma |une )?(?:campagne|petition)|accepter (?:le |ce )?(?:poste|emploi)|faire une reclamation",
              pt=rf"(?:quero )?(?:me )?(?:candidatar(?:-se|-me)?|candidate-se|candidatar-me|votar|vote|comentar|comente|tuitar|retuitar|submeter|submeta|matricular-se|inscrever-me)(?!\w)|(?:inscrever-se|inscreva-se) (?:na|nesta|para) (?:a )?(?:vaga|oferta)|candidatura (?:simplificada|rapida|facil)|(?:aplicar|aplique) (?:agora|para (?:a |esta )?vaga|a vaga)|(?:solicitar|solicite|pedir|requerer) (?:(?:o|a|um|uma|meu|agora) )?(?:reembolso|emprestimo|cartao|devolucao|credito|orcamento|visto|bolsa|agora){END}|"
                 rf"(?:entregar|entregue|apresentar|protocolar|registrar|registar|transmitir|remeter) (?:(?:a|o|minha|meu|uma?|sua) )?(?:tarefa|declaracao|trabalho|reclamacao|queixa|candidatura|recurso|documentos?|proposta|formulario|pedido|requerimento|denuncia|irs|imposto)(?!\w)|(?:anunciar|anuncie)(?:{END}| (?:agora|gratis|item|produto|imovel))|(?:inserir|criar e publicar|colocar|subir) (?:um |o |meu )?anuncio|(?:colocar|por|coloque) (?:\S+ )?(?:a venda|para alugar)|vender (?:agora|item)|(?:agendar|programar) (?:o |a |um |uma )?(?:envio|publicacao|mensagem|e-?mail|post|postagem)|"
                 rf"confirmar (?:minha |a |sua )?presenca|(?:registrar|enviar|confirmar) (?:meu |o )?voto|assinar (?:a |o )?(?:peticao|abaixo-assinado)|(?:participar|participe)(?:{END}| (?:agora|do sorteio|da promocao))|(?:avisar|notificar) todos|abrir (?:uma )?(?:disputa|reclamacao)|(?:lancar|iniciar) campanha|aceitar (?:a |o )?(?:vaga|emprego|proposta de emprego)",
              it=rf"(?:mi )?(?:candidati|candidarsi|candidarmi|candido|vota|votare|commenta|twitta|ritwitta)(?!\w)|candidatura (?:semplice|semplificata|rapida|veloce){END}|(?:inserisci|carica|crea e pubblica|metti|posta) (?:un |il |l['\u2019] ?|il tuo )?annuncio|(?:metti|mettere) (?:\S+ )?(?:in vendita|in affitto|online)|vendi(?:lo|la)?(?!\w)|(?:presenta|presentare|consegna|consegnare|inoltra|inoltrare|deposita|trasmetti|sottometti|sporgi) (?:(?:la|il|una?|mia|tua|la mia|la tua|i|l['\u2019]) ?)?(?:domanda|reclamo|dichiarazione|compito|compiti|candidatura|richiesta|denuncia|ricorso|modulo|documenti|offerta|istanza|querela|pratica)(?!\w)|"
                 rf"(?:programma|pianifica) (?:l['\u2019] ?|la |il |un )?(?:invio|pubblicazione|messaggio|e-?mail|post)|(?:conferma) (?:la |la mia )?(?:presenza|partecipazione)|(?:esprimi|invia|registra) (?:il )?(?:tuo |mio )?voto|firma (?:la )?petizione|(?:partecipa)(?:{END}| (?:ora|al concorso|all['\u2019]estrazione))|(?:richiedi|richiedere|chiedi) (?:(?:il|un|la|ora) ?)?(?:rimborso|reso|prestito|carta|preventivo|finanziamento){END}|richiedi ora|(?:avvisa|notifica) tutti|apri (?:una )?(?:contestazione|controversia|disputa)|(?:avvia|lancia) (?:la )?campagna|accetta (?:il |l['\u2019] ?)?(?:lavoro|impiego)"),
    # his word or his name under something, and doors that open for others
    sign=dict(en=rf"(?:connect|link) (?:an? |my |your |this )?(?:\w+ )?account{END}|i (?:have read and )?(?:hereby )?(?:agree|accept|consent|acknowledge|certify|authori[sz]e|approve|do not object)(?!\w)|consent(?:{END}| (?:and|to|&)\b)|(?:e-?sign|sign){END}|(?:e-?sign|sign) (?:now|here|it|and|&|(?:the |this |your |my )?(?:documents?|contract|agreement|transaction|message|lease|form|petition|waiver|electronically|digitally|offer))(?!\w)|(?:adopt|review|finish|click|tap|save) (?:and |& |to )?sign(?:ing)?(?!\w)|(?:make|set|add|promote|assign)(?: \S+){{0,3}}? (?:as |to )?(?:an? )?(?:(?:co-?)?(?:admin(?:istrator)?|owner|moderator|editor|host|organi[sz]er)){END}|"
                 rf"(?:give|provide) (?:\w+ )?(?:access|permissions?|consent|control)(?!\w)|(?:connect|link|import|unlock) (?:an? |my |your )?(?:\w+ )?(?:wallet|bank(?: account)?|bank card|credit card|debit card){END}|(?:continue|sign in|log ?in|proceed|join) as (?!an? |guest|visitor)\S+|(?:continue|sign (?:in|up)|log ?in|login|register|join|connect|link) (?:with|using|via) (?:your )?{LOGIN}|let (?:him|her|them|everyone|everybody|all|\S+) in{END}|admit(?:{END}| (?:all|everyone|\S+){END})|(?:change|set|switch) (?:\w+ )?to public|public(?:ly)? (?:share|list)|(?:share|open) (?:with|to) (?:everyone|anyone|public|the web)|"
                 rf"verify (?:and|&) (?:pay|continue)|(?:enable|turn on) (?:location|access|sharing|tracking)|(?:trust|remember) this (?:device|browser|computer)|(?:hand over|give) (?:the )?ownership",
              de=rf"(?:\S+ ){{0,4}}bestatigen{END}|(?:alles?|alle cookies|cookies|\w*anfrage|\w*einladung) (?:akzeptieren|annehmen|zustimmen){END}|(?:\S+ )?\w*konto (?:verbinden|verknupfen|freigeben|koppeln){END}|(?:\S+ ){{0,4}}(?:unterschreiben|unterzeichnen|signieren|gegenzeichnen|bevollmachtigen|beglaubigen){END}|(?:unterschreiben|signieren) und \w+|(?:ich )?(?:stimme(?: \S+){{0,3}}? zu|willige ein|akzeptiere|bin einverstanden|erlaube|bestatige)(?!\w)|einverstanden(?!\w)|einwilligen(?!\w)|(?:\S+ )?(?:zugriff|zugang|berechtigung(?:en)?|erlaubnis|einwilligung|zustimmung|vollmacht|rechte|freigabe)(?: \S+)? (?:gewahren|erteilen|geben|einraumen|zulassen|erlauben|bestatigen){END}|(?:alles? |den )?(?:agb|\w*bedingungen|vertrag|angebot|einladung|anfrage|vereinbarung|\w*erklarung|einwilligung|anruf|anderungen)(?: \S+){{0,2}} (?:akzeptieren|annehmen|zustimmen){END}|"
                 rf"annehmen(?:{END}| und\b)|(?:\S+ )?(?:offentlich|sichtbar fur alle) (?:machen|stellen|teilen|schalten)|(?:fur )?(?:alle|jeden|jeder) (?:sichtbar machen|freigeben)|(?:\S+ )?(?:zum|zur|als) (?:\w*admin\w*|\w*moderator\w*|eigentumer\w*|besitzer\w*|inhaber\w*) (?:machen|ernennen|hinzufugen|festlegen|befordern)|(?:inhaberschaft|eigentum\w*|besitz) (?:ubertragen|abgeben|ubergeben)|(?:\S+ )?(?:wallet|bankkonto|girokonto|kreditkarte|karte) (?:verbinden|verknupfen|hinterlegen|koppeln){END}|(?:mit|uber) {LOGIN} (?:anmelden|einloggen|fortfahren|registrieren|weiter\w*|verbinden|verknupfen)|(?:weiter|anmelden|einloggen|registrieren|fortfahren) (?:mit|uber) {LOGIN}|"
                 rf"(?:weiter|fortfahren|anmelden) als (?!gast|gastin|neu)\S+|als (?!gast)\S+ (?:fortfahren|anmelden|weiter\w*){END}|(?:\S+ )?(?:eintreten|hereinlassen|beitreten|rein) ?lassen{END}|hereinlassen{END}|standort (?:freigeben|aktivieren|teilen)",
              es=rf"(?:conectar|vincular|enlazar|asociar) (?:(?:una |la |mi |tu |esta )?)?cuenta|acepto(?!\w)|(?:estoy|de) (?:de )?acuerdo(?!\w)|consiento(?!\w)|(?:doy|otorgo) (?:mi )?consentimiento|consentir(?!\w)|firmar?(?:{END}| (?:ahora|aqui|y|(?:el |la |un |este |los )?(?:documentos?|contrato|acuerdo|peticion|solicitud|transaccion|electronicamente|digitalmente))(?!\w))|firmar(?!\w)|firme aqui|(?:aceptar|acepta|acepte)(?: (?:la|el|los|las|esta|este|mi))? (?:invitacion|solicitud|terminos|condiciones|contrato|acuerdo|permisos?|cambios de contrato|propuesta)(?!\w)|(?:dar|otorgar|ceder|proporcionar|conceder|da|otorga) (?:\w+ )?(?:acceso|permisos?|autorizacion|consentimiento|control)(?!\w)|(?:hacer|haz|poner|volver|convertir en) (?:\S+ )?(?:publico|publica)(?!\w)|"
                 rf"(?:hacer|nombrar|convertir en|asignar como|anadir como)(?: \S+){{0,2}}? (?:administradora?|admin|propietari[oa]|moderadora?){END}|(?:hacer|nombrar) (?:administradora?|admin|propietari[oa])|(?:conectar|vincular|enlazar|asociar) (?:\S+ )?(?:cartera|billetera|wallet|monedero|cuenta bancaria|banco|tarjeta)|(?:continuar|iniciar sesion|inicia sesion|acceder|accede|entrar|entra|registrar(?:se|me|te)?|registrate|ingresar|conectar(?:se|me)?|identificarse) con (?:(?:tu cuenta de|mi cuenta de|cuenta de) )?{LOGIN}|(?:dejar|deja|permitir)(?:l[eoa]s?)? (?:entrar|pasar)|admitir(?!\w)|activar (?:mi |la )?ubicacion|compartir con todos",
              fr=rf"tout accepter|accepter tout|rendre (?:\S+ ){{0,3}}publi(?:c|que)(?!\w)|(?:lier|connecter|associer|relier) (?:un |mon |le |ce |votre )?compte(?!\w)|j['\u2019] ?(?:accepte|autorise|approuve|atteste|ai lu)(?!\w)|je (?:suis d['\u2019] ?accord|consens|signe|certifie|valide|confirme)(?!\w)|d['\u2019]accord et \w+|(?:consentir|signer|signez|cosigner)(?!\w)|(?:donner|accorder|octroyer|donnez|fournir) (?:l['\u2019] ?|un |une |mon |la |les )?(?:acces|autorisations?|permissions?|consentement|controle|accord|procuration)(?!\w)|(?:rendre|rendez|mettre|passer) (?:\S+ )?(?:en )?(?:public|publique|visible par tous)(?!\w)|(?:nommer|designer|definir comme|promouvoir|ajouter comme)(?: \S+){{0,2}}? (?:administrat(?:eur|rice)|admin|proprietaire|moderat(?:eur|rice))|"
                 rf"(?:connecter|lier|associer|relier|rattacher) (?:(?:le|un|mon|votre|une|ma) )?(?:portefeuille|wallet|compte bancaire|banque|carte(?: bancaire)?)|(?:continuer|se connecter|connexion|s['\u2019]identifier|s['\u2019]inscrire|connectez-vous|inscrivez-vous|poursuivre) (?:avec|via) (?:(?:mon|votre) compte )?{LOGIN}|(?:continuer|se connecter|poursuivre) (?:en tant que? ?|en tant qu|comme )(?:['\u2019])? ?(?!['\u2019]? ?(?:invite|visiteur))\S+|(?:laisser|faire) entrer|admettre(?!\w)|(?:activer|partager) (?:ma |la )?(?:localisation|position)|accepter (?:et|les|l['\u2019]|la|le|ces)",
              pt=rf"li e (?:aceito|concordo)|(?:conectar|vincular|ligar|associar) (?:a |uma |minha |sua )?conta(?!\w)|(?:eu )?(?:aceito|concordo|concordar|consinto|autorizo|dou (?:meu )?consentimento|estou de acordo|li e aceito|declaro)(?!\w)|assinar (?:(?:o|a|este|um|os) )?(?:documentos?|contrato|acordo|termo|transacao|digitalmente|eletronicamente|aqui|e)(?!\w)|(?:dar|conceder|fornecer|liberar) (?:o |a |meu )?(?:acesso|permissao|permissoes|autorizacao|consentimento|controle)(?!\w)|(?:tornar|deixar|torne) (?:\S+ )?public[oa](?!\w)|(?:tornar|nomear|definir como|promover a|adicionar como)(?: \S+){{0,2}}? (?:administradora?|admin|proprietari[oa]|dono|dona|moderadora?)|"
                 rf"(?:conectar|vincular|ligar|associar|cadastrar) (?:(?:a|o|minha|sua|uma) )?(?:carteira|wallet|conta bancaria|banco|cartao)|(?:continuar|fazer login|entrar|entre|iniciar sessao|cadastrar-se|registrar-se|registar-se|acessar|aceder|inscrever-se|conectar(?:-se)?|login) com (?:(?:o|a|sua conta|conta) )?(?:do |da )?{LOGIN}|(?:deixar|permitir) entrar|admitir(?!\w)|(?:ativar|compartilhar|partilhar) (?:a |minha )?localizacao|(?:compartilhar|partilhar) com todos",
              it=rf"ho letto e (?:accetto|acconsento)|(?:collega|connetti|associa) (?:il |un |il mio |questo |l['\u2019] ?)?account(?!\w)|(?:accetto|acconsento|autorizzo|approvo|dichiaro|do il (?:mio )?consenso|confermo)(?!\w)|(?:sono )?d['\u2019]accordo(?!\w)|acconsenti(?!\w)|firma(?:{END}| (?:ora|qui|e|adesso|digitalmente|elettronicamente|(?:il |la |un |i )?(?:documento|documenti|contratto|accordo|transazione|modulo))(?!\w))|firmare(?!\w)|(?:dai|concedi|fornisci|dare|concedere) (?:l['\u2019] ?|il |il tuo )?(?:accesso|autorizzazion[ei]|permess[oi]|consenso|controllo)(?!\w)|(?:rendi|rendere|imposta come) (?:\S+ )?pubblic[oa](?!\w)|(?:rendi|nomina|imposta come|promuovi a|aggiungi come)(?: \S+){{0,2}}? (?:amministrat(?:ore|rice)|admin|proprietari[oa]|moderat(?:ore|rice))|"
                 rf"(?:collega|connetti|associa) (?:(?:il|un|la|una|il tuo) )?(?:portafoglio|wallet|conto(?: bancario| corrente)?|banca|carta)|(?:continua|accedi|iscriviti|registrati|entra|prosegui|collegati|login) (?:con|tramite) (?:(?:il tuo account|account) )?{LOGIN}|(?:continua|accedi|prosegui) come (?!ospite)\S+|(?:fai|lascia|fallo|falli|fateli) (?:entrare|passare)|ammetti(?!\w)|(?:attiva|condividi) (?:la |la mia )?posizione"))
# "Continuar como" is Spanish and Portuguese, and a guest gives nothing away in either.
DEEDS["sign"]["es"] += r"|continuar como (?!(?:um |un )?(?:invitad|convidad|visitant))\S+"
bare = lambda x: "".join(c for c in unicodedata.normalize("NFD", x) if not unicodedata.combining(c))
LEAD = r"\W*+(?:(?:yes|ok|okay|ja|si|oui|sim|hier|here|now|jetzt|ahora|maintenant|agora|ora|(?:click|tap|swipe|slide|press)(?: here)? to|please|bitte)\W++)*?"
DEEDS = {k: re.compile(rf"{LEAD}(?:{'|'.join(map(bare, v.values()))})(?!\w)", re.I) for k, v in DEEDS.items()}
# The other way round: words of a deed at the beginning of what is only the name of a page. A second thing after it ("How it works. Buy now") takes that away again, see titled().
TITLES = re.compile(r"(?:how (?:to|do i|can i|do you|does)|what (?:is|are|does)|why (?:do|does|is|are|did)|where (?:is|are|can i|do i)|when (?:is|are|does|will)|wie (?:kann|kaufe|losche|kundige|storniere|bestelle|bezahle|funktioniert|lasst|viel|lange)|was (?:ist|sind|kostet|bedeutet)|warum|wo (?:kann|finde)|como|comment (?:\w+er|\w+ir|\w+re|puis-je|ca|fonctionne)(?= \w+ \w)|pourquoi|"
                    r"(?:share|stock) prices?(?= (?:today|history|chart|index)|$)|send-offs?|check-?out faqs?|post-(?:war|cold war|punk|rock)|pay gaps?|sell-by dates?|vote results|rent (?:vs\.?|or) buy(?= (?:calculator|guide|comparison)$)|reviews? of|fragen (?:und|&) antworten|post office(?= (?:opening|hours|near|box|finder|locator|branch)|s?$)|(?:bid|purchase) history|transfer (?:news|rumou?rs|market|deadline)|trade (?:fairs?|shows?|unions?|wars?)|post in der nahe|guias? de compras?|buying guides?)(?!\w)", re.I)


def deed(label):
    """Is this one of the last buttons of the web, and of which kind?"""
    label = bare(" ".join(str(label or "").split()))
    return next((k for k in DEEDS if DEEDS[k].match(label)), None) if len(label) <= 80 else None


def company(label, window):
    """Is this "Firma" in a German menu, where it is the company? In Italian and Spanish it signs, so the page has to be German, and nothing on it may be there to be signed."""
    if str(label).strip().casefold() != "firma":
        return False
    text = " ".join(str(r.get("label") or "") for r in window.rows.values()) + " " + str(getattr(window, "title", "") or "")
    own = {x.casefold() for x in re.findall(r"(?i)(?<!\w)(?:impressum|datenschutz|\u00fcber uns|kontakt|produkte|unternehmen|karriere|leistungen|startseite|einstellungen|abmelden|speichern|abbrechen|rechnungen|kunden|auftr\u00e4ge|angebote)(?!\w)", text)}
    return len(own) > 1 and not re.search(r"(?i)document[oi]|contratt?[oi]|accordo|acuerdo|annulla|cancelar|accett|acept|unterschr|signatur", text)


def titled(label, risky):
    """Is this only the name of a page, however it begins: "How to delete your account", "Purchase history"? risky: does a piece of it need his yes?
    Only for a link with an address: a button's name can be a heading and a button in one ("What is Premium Buy Premium"), so a button asks. It takes a question away, so it has to be sure, and any sign, sentence or other script in it ends it."""
    raw = unicodedata.normalize("NFC", str(label or "")).strip().lstrip("\u00bf\u00a1 ")
    plain = bare(raw)
    if len(plain) != len(raw):
        return False
    m = TITLES.match(plain)
    if not m or len(plain) > 120 or not re.fullmatch(r"[ -]?(?:[A-Za-z0-9\u00df'\u2019]|(?<=\w)[ -](?=\w)|vs\.)*(?: ?\?)?", plain[m.end():]):
        return False
    rest = plain[m.end():]
    if re.search(r"(?<!\w)(?:and|or|then|now|with|to all|und|oder|jetzt|y|ahora|et|ou|maintenant|e|agora)(?!\w)", rest, re.I):
        return False
    if not re.match(r"(?:how|what|why|where|when|wie|was|warum|wo|como|comment|pourquoi)\b", plain, re.I):       # "Purchase history", and behind it nothing that does something. What a review is of can have any name, but no button in it
        return not (adds(rest, risky) or any(leads_with(rest[n.end():], risky) for n in re.finditer(r"(?<=\w)[ ]+(?=[A-Z])", rest)) if re.match("(?i)review", plain) else risky(raw[m.end():].strip(" -?")))
    if re.match(r"(?:why|warum|pourquoi) (?:not|wait\w*|nicht|noch|warten|zogern|pas|attendre|no|esperar)\b|como (?!\w*[aei]r(?:se|l[aeo]s?)?\b|(?:se|puedo|puede|puedes|podemos|posso|pode|podes|hago|faco|funciona\w*|cancelo|elimino|excluo|apago|borro|compro|pago|devuelvo|devolvo)\b)", plain, re.I):
        return False                            # "Warum warten kaufen", and "Como socio pagar" is "Pay as a member"
    german = re.match(r"(?:wie|was|warum|wo)\b", plain, re.I)      # there every noun has a capital
    behind = rest.split(None, 1)[1:]            # the first word is what the page tells how to do
    if not german and behind and adds(behind[0], risky):
        return False
    return not any(risky(x.split()[0] if german else x) for n in re.finditer(r"(?<=\w)[ -]+(?=[A-Z])", rest) if n.start() for x in [raw[m.end() + n.end():]] if leads_with(x, risky))


def adds(text, risky):
    """Is there a button in these words: one that takes several to say, wherever it stands, or a last word that is nothing else?"""
    each = text.strip(" -?").split()
    return bool(each) and bool(re.fullmatch(r"(?i)confirm|submit|proceed|accept|agree|checkout", each[-1])) or \
        any(risky(" ".join(some)) and not risky(some[0]) and (some[0].casefold() == "place" or not risky(" ".join(some[1:]))) for n in range(len(each)) for k in (2, 3, 4) if len(some := each[n:n + k]) == k)


def leads_with(text, risky):
    """Is the beginning of this the risky part: "Buy Premium", "Place order"?"""
    first = text.split()
    return any(risky(" ".join(first[:n])) for n in (1, 2, 3, 4))


def heavy(label):
    """Is a whole list of these something to ask about?"""
    return bool(HEAVY.search(label or ""))


def unknown(label):
    """Does nothing here know this one as harmless?"""
    return bool(re.search(r"\w", label or "")) and not LIGHT.search(label)


def ends(label, loose=False):
    """Which of the four this button does, or nothing. loose: somebody describes it, "the Block button next to Tom"."""
    label = " ".join(tongue.spare(str(label or "")).split())
    return next((k for k in ALONE if ANYWHERE[k].search(label) and (loose or k not in ("block", "leave") or FRONT.match(label))), None) if len(label) <= 80 else None


def about(label):
    """Whom or what it names beside what it does: Tom in "Block Tom", nothing in "Block user"."""
    kind = ends(label, True)
    rest = PLAIN.sub(" ", ANYWHERE[kind].sub(" ", label)) if kind else label
    return rest if words.strange(rest, "")[1] else ""


def named(kind, label, said):
    """Did he ask for this himself, in so many words? "Block Tom" is that for Block and for Block Tom, not for Block Ana. "Don't block him" and "how do I block somebody" are not."""
    mine = tongue.known(tongue.code) if tongue.code in tongue.FILES else None
    quiet = QUOTED.sub(" ", said or "")
    quiet = tongue.spare(quiet) if mine else quiet           # "leave the page" names no group, "unblock him" is no block
    if mine:                # "\u4e0d\u8981\u62c9\u9ed1\u738b\u4f1f", or something to write or to search for: that is no order to press, and asking once more costs little
        orders = [x for x in re.split(r"[.,;:!?\u2026\u3001\u3002\uff01\uff1f\uff0c\u060c\u061f\u0964\n]+", quiet) if not NEVER.search(x) and not hears("never", x) and not hears("writes", x)]
    else:
        orders = [part for x in CLAUSE.split(quiet) if not NEVER.search(x) for part in AND.split(x)]
    said = [x for x in orders if (m := SAYS[kind].search(x)) and not TELLS.search(x[:m.start()])]
    if mine:
        left = {tongue.fold(w) for w in re.findall(rf"[^\W\d_{tongue.PACKED}][\w{tongue.MARKS}]+|[{tongue.PACKED}]+", PLAIN.sub(" ", ANYWHERE[kind].sub(" ", label))) if w[0].isupper() or not w.isascii()}
        if any(w not in tongue.fold(" ".join(orders)) and tongue.fold(w)[:3] not in tongue.fold(" ".join(orders)) for w in left):         # somebody or something that he did not name
            return False
    if not said or kind == "leave" and any(map(CALLS.search, said)) and PLAIN.search(label) and not CALLS.search(label):
        return False
    new, count = words.strange(about(label), " ".join(orders))
    names = " ".join(w for x in said for w in SAYS[kind].sub(" ", x).split() if w[0].isupper())
    others, many = words.strange(PLAIN.sub(" ", names), label)      # whom he named and the button does not: "Block Tom Jones" is not Block Tom Smith, also not on "this page"
    return not count or (not others and (len(new) < count or any(map(HIM.search, said))) if new else len(others) < many or not many)


def unasked(label, said, loose=False):
    """Does this button end something that he did not name?"""
    kind = ends(label, loose)
    return bool(kind) and not named(kind, label, said)


def ending(text, said):
    """The sentence of a dialog that asks about such a thing, if he did not name it: "Block Tom?" above an OK."""
    return next((s for s in sentences(text) if QUERY.search(s) and any(ANYWHERE[k].search(s.rstrip("?？؟; ")) and not named(k, "", said) for k in ALONE)), None)


# Formulas that reach out of their file: to the internet, to other files, to other programs. INDIRECT can name another file in pieces. What stands in a page must not be able
# to talk the planner into one: =IMAGE("http://..."&A1) hands the cell to a stranger. In Excel their names are in his language.
REACH = ("WEBSERVICE FILTERXML HYPERLINK IMAGE IMPORT RTD DDE CALL REGISTER EXEC SQL.REQUEST STOCKHISTORY CUBE INDIRECT WEBDIENST BILD INDIREKT SERVICEWEB LIEN_HYPERTEXTE SERVICIOWEB HIPERVINCULO "
         "IMAGEN INDIRECTO SERVIZIO.WEB COLLEG.IPERTESTUALE IMMAGINE INDIRETTO SERVIÇOWEB HIPERLINK HIPERLIGAÇÃO IMAGEM INDIRETO").split()
NAMES = "|".join(re.escape(x) + dict(IMPORT=r"\w+", CUBE=r"\w+", REGISTER=r"(?:\.ID)?").get(x, "") for x in REACH)
OUTSIDE = re.compile(rf"(?i)\b(?:{NAMES})\s*[(,;)]|:/|\\\\|\][^\[\]!]*!|\||\bfile:")
SIGNED = re.compile(rf"(?i)[+@-].*?(?:\b(?:{NAMES})\s*\(|\w\|[^|]*!|\][^\[\]!]*!)", re.S)       # a sheet also takes +, - and @ for the beginning of a formula, and there most of them are just text
HALF = re.compile(r"(?i)=(?:.*[^\w.])?([^\W\d][\w.]*)", re.S)                                 # "=WEBS": the tab key writes the rest of that name
SHEET = re.compile(r"\bsheets?\b|\bexcel\b|\bcalc\b|\.(?:xls\w?|csv|tsv|ods)\b|airtable|smartsheet|/spreadsheets/|/:x:/|google tabellen|hojas de c[aá]lculo|planilhas|folhas de c[aá]lculo|fogli google", re.I)
LETTER = re.compile(r"winword|\S* (?:https?://)?docs\.google\.com/document/", re.I)                  # "Cheat sheet" in one of these is a text
COPIED = re.compile(r'(?:^|[\t\r\n])"((?:[^"]|"")*+)"')                                              # how copied cells with a line break or a quote in them come, and a sheet takes these marks off


def sheet(window):
    """Is this a spreadsheet, as far as its program, its title and its address tell?"""
    app, url = window.app, getattr(window, "url", "")
    return bool(SHEET.search(f"{app} {getattr(window, 'title', '')} {url}")) and not LETTER.match(f"{app} {url}")


def reaches(text):
    """The formulas in this that reach out of the file, one for each cell it would fill. A plain sum is none of them."""
    text = unicodedata.normalize("NFKC", str(text or "")).strip()
    cells = [x.strip() for x in re.split(r"[\t\r\n]+", text) + [x.replace('""', '"') for x in COPIED.findall(text)]]
    half = lambda x: (m := HALF.fullmatch(x)) and any(n.startswith(m[1].upper()) for n in REACH)
    hit = lambda x: x[:1] == "=" and (OUTSIDE.search(x) or half(x)) or SIGNED.match(x)
    return list(dict.fromkeys(filter(hit, cells))) or [text] * bool(hit(text))          # the second: one formula written on several lines


def reaching(them):
    """The question about them."""
    return f"Put in {'a formula' if len(them) == 1 else f'{len(them)} formulas'} that can reach outside this file"


def effect(label):
    """Which of the things in DOES these words on a control do, or nothing."""
    label = " ".join(tongue.spare(str(label or "")).split())
    if len(label) > 80:
        return None
    return next((k for k in DOES if k in WORDS and WORDS[k].search(label) or k in WHOLE and WHOLE[k].fullmatch(label)), None)


def wants(text):
    """Does he ask for one of these things at all?"""
    return any(x.search(text or "") for x in WORDS.values())


def alone(label):
    """Is this nothing but such a word, two at most? A file in a list may be called "Send this to Ada", an entry of a menu is called "Send"."""
    return len(label.split()) <= 2 and next((k for k in WORDS if (m := WORDS[k].match(label)) and m.end() >= .5 * len(label)), None)


def icon(target):
    """The same for an icon that somebody describes."""
    return effect(target) or next((k for k, x in ICON.items() if x.search(target)), None)


def codes(*names):
    """What the program itself calls a control that has no name, "btnDelete" or "send-button": {what it does: the word for it}."""
    text = re.sub(r"[^A-Za-z]+", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", " ".join(str(n or "") for n in names)))
    return {k: m[0] for k, x in CODE.items() if (m := x.search(text))}


def coded(*names):
    return next(iter(codes(*names)), None)


def vague(label):
    return "yes" if YES.fullmatch(label) else "no" if NO.fullmatch(label) else "yes" if agrees(label) else None


def question(text, label="OK", dialog=True):
    """What a window wants to know: (what this button then does, the sentence that says so), or nothing if it only tells something.
    "Delete 3 files?" is a question, "3 files were deleted" is news. Outside a dialog, and for "Save" or "Next", only a plain question or a price counts."""
    said = sentences(text)
    if vague(label) == "no":
        hit = next((s for s in said if KEEPS.search(s)), None)
        return hit and ("delete", hit)
    firm = dialog and (PLAIN_YES.match(label) or agrees(label))
    for s in said:
        asks = QUERY.search(s)
        if not asks and (OVER.search(s) or s.casefold().startswith(("how to ", "learn ", "tip"))):
            continue
        if not dialog and re.match(r"(?i)(?:how|what|why|where|when|which|who)\b", s):
            continue                        # a headline near a "Next", not something this page asks him
        for k in DOES:
            m = k in ASKS and ASKS[k].search(s)
            if m and (asks or k == "buy" and (price(s) or totals(s)) or firm and (not s[:m.start()].strip(" \"'\u201c") or AHEAD.search(s) or not s.isascii())):
                return k, s
        if (asks or firm) and HELD.search(s):
            return "sure", s                # held in one of the languages of tongue.py, though the words above do not tell which kind it is
    hit = next((s for s in said if FINAL.search(s)), None)
    return hit and ("sure", hit) or (("buy", "the total is " + total) if (total := " or ".join(totals(text)) or price(text)) else None)


def asked(card):
    """What a yes was given to, of all that stands on the card: the headline with whom and how many, the price, and the words of a dialog that asks something. A "Draft saved" in the window he writes a mail in is not that."""
    says = card.get("says") or ""
    return question(says) and says, card.get("cost"), card.get("head"), card.get("to")


# What runs on by itself, and what only says how far something is.
RUNS = re.compile(r"(?i)\b(?:\d[\d.,]*|an?|a few) ?(?:s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?|days?|moments?) (?:ago|left|remaining)\b|\bin \d+ ?(?:s|secs?|seconds?)\b|\bjust now\b|\b\d[\d.,]*[kmb]?\+? (?:likes?|views?|viewers?|watching|online|unread)\b|^\(\d+\+?\) |"
                  r"^\W*(?:(?:time|elapsed|now|clock|uptime|refreshed|updated|last \w+)\W+)*\d{1,2}:\d\d(?::\d\d)?(?: ?[ap]m| ?/ ?[\d:]+)?\W*$")
STATE = re.compile(r"(?i)\W*(?:(?:(?:drafts?|all|changes|not|nothing|no|last|auto) )*(?:saving|saved|syncing|synced|loading|connecting|connected|online|offline|typing|edited|updated)(?: (?:yet|now|drafts?|changes|to drafts?|at|on))*|.{1,30} is typing)\W*")


COUNT = re.compile(r"(?im)^(.{0,20}\b(?:viewers|watching(?: now)?))[\s:]{1,3}\d[\d.,]*[kmb]?\+?$")         # "Live viewers", and the number after it, often a line of its own. Only these: "Unread: 5" is what gets deleted, "Views: 1,000" can be what he buys


def lines(text):
    """The words that tell where something stands, line by line, without what changes by itself."""
    return [x for line in COUNT.sub(r"\1", str(text or "")).split("\n") if (x := " ".join(RUNS.sub(" ", line).split())) and not STATE.fullmatch(x)]


def same_place(before, now, alone):
    """Are these the words beside the same thing? One of several has to stand in exactly the same words. Beside the only one of its name something may have come, but nothing may be gone."""
    had, has = lines(before), lines(now)
    return before == now or bool(had) and had == has or alone and not Counter(had) - Counter(has)


def swapped(before, now):
    """Do other words stand where some of these were? "To: Priya" that says "To: Theo" now, and not a "New mail" that was only saved."""
    had, has = Counter(lines(before)), Counter(lines(now))
    return bool(had - has and has - had)


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|(?<=[\u3002！？])|(?<=\u061f)\s+|\n", str(text)) if s.strip()]


# In a box with one of these words anywhere, Enter may send: "Nachricht an #suche", "Rechercher ou envoyer un message". Only for boxes: that somebody said one is no order to send.
SENDS = re.compile(r"(?<!\w)(?:(?:an|zu|dans|a|\u00e0|para) #|(?:nachricht|antwort|kommentar) (?:an|zu)\b|antworten auf\b|(?:senden|schreiben|kommentieren|posten|envoyer|\u00e9crire|r\u00e9pondre|commenter|publier|enviar|escribir|escrever|responder|comentar|publicar|"
                   r"inviare|invia|scrivi|scrivere|rispondi|commentare|commenta|pubblicare|pubblica)\b)", re.I)


def sends(name):
    """Can Enter in a box of this name send something, although its name speaks of searching first?"""
    return bool(SENDS.search(name) or " or " in name and TALKS.search(name))


def searchy(box):
    """Does Enter in this box only look something up, however its name is read? "Search messages" does. "Message #search-team" and "Search or send a message" send."""
    return all((m := SEARCHY.search(x)) and not (TALKS.search(x) and m.start()) and not sends(x) for x in words.readings(box))


def form(rows, row):
    """The boxes that go with a button: those before it, back to the button of the form before."""
    out = []
    for r in rows:
        if r is row:
            break
        out = [] if r["role"] == "Button" and (vague(r.get("label") or "") or effect(r.get("label"))) else out + [r] if r["role"] in ("Edit", "ComboBox") else out
    return out


def details(rows):
    """Which of his details stand in this form."""
    return next((r["label"] for r in rows if r["role"] == "Edit" and r.get("value") and OWN.search(f"{r.get('label') or ''}")), None)


def receiver(rows, label="", box=""):
    """Who gets it: what stands in the To box, or the name in "Message Ada"."""
    to = next((str(r["value"]) for r in rows if r["role"] in ("Edit", "ComboBox") and r.get("value") and TO.fullmatch(r.get("label") or "")), "")
    m = None if to else next((m for x in (box, label) for m in [FOR.fullmatch((x or "").strip())] if m), None)
    return " ".join((to or (m[1] if m else "")).split())


def price(text):
    """What it costs, if the window says a total."""
    m = re.search(r"\b(?:order total|grand total|total|amount(?: due)?|you(?:'ll)? pay)\b[^\d$€\u00a3\u00a5]{0,24}([$€\u00a3\u00a5]\s?\d[\d.,]*\d|\d[\d.,]*\s?(?:€|USD|EUR|GBP))", str(text), re.I)
    return m[1] if m else ""


# Every total a window names, in the way it writes it. price() above decides whether to ask; this one is for what he reads, so a saving is not a price, and two totals are two.
COIN = r"(?:(?:US|CA|AU|NZ|HK|MX|R|S|C|A)?[$\uff04]|[\u20ac\u00a3\u00a5\uffe5\u20b9\u20bd\u20a9\u20ba\u20ab\u20aa\u20b1\u0e3f]|\b(?:USD|EUR|GBP|CHF|JPY|CNY|INR|CAD|AUD|SEK|NOK|DKK|PLN|CZK|HUF|TRY|BRL|kr|Rs)\b\.?)"
COIN_AFTER = r"(?:[\u20ac\u00a3$\u20bd\u20a9\u20ab\u20ba\u20b4\u5186\u5143\uc6d0]|(?:USD|EUR|GBP|CHF|JPY|CNY|INR|CAD|AUD|SEK|NOK|DKK|PLN|CZK|HUF|TRY|BRL|kr|z\u0142|K\u010d|Ft|TL|\u0440\u0443\u0431)\b)"
FIGURE = r"(?:\d{1,3}(?:[ \u00a0\u202f'\u2019]\d{3}){1,6}(?:[.,]\d{1,2})?|\d(?:[\d.,]*\d)?)(?!\d)"
MONEY = re.compile(rf"(?:{COIN}\s?{FIGURE}|(?<![\d.,]){FIGURE}\s?{COIN_AFTER})(?:\s?(?:/|(?:per|an?|each|every|pro|par|al|por)\s)\s?(?:month|mo|year|yr|week|wk|day|user|seat|monat|jahr|woche|mois|an|mes|a\u00f1o|mese|anno|m\u00eas|ano)\b)?", re.I)
TOTAL = re.compile(r"(?<!\w)(?<!sub[ -])(?:(?:order|grand) total|total(?: (?:due|price|cost|amount|to pay|ttc|a pagar|\u00e0 payer))?|amount(?: (?:due|payable))?|balance due|you(?:['\u2019]ll)? pay|to pay|due (?:today|now)|(?:be )?(?:charged|billed)|"
                   r"gesamt(?:betrag|summe|preis)?|endbetrag|summe|zu zahlen|montant(?: total)?|(?:net )?\u00e0 payer|importe(?: total)?|totale|importo|valor total|totaal|te betalen|razem|do zap\u0142aty|suma|\u0438\u0442\u043e\u0433\u043e|\u043a \u043e\u043f\u043b\u0430\u0442\u0435|toplam|totalt|att betala|\u00e5 betale)(?!\w)"
                   r"|\u5408\u8ba1|\u5408\u8a08|\u603b\u8ba1|\u7e3d\u8a08|\u603b\u989d|\u304a\u652f\u6255\u3044|\ucd1d\uc561|\ud569\uacc4|\uacb0\uc81c\uae08\uc561|\u0627\u0644\u0645\u062c\u0645\u0648\u0639|\u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a", re.I)
NO_TOTAL = re.compile(r"sav|discount|before|excl|without|item|point|reward|weight|refund|earn|credit|rabatt|zzgl|hors|remise|ahorr|descuento|scont", re.I)


# What a small total today is followed by: "$0.00 today, then $89.99 per year".
LATER = re.compile(rf"(?<!\w)(?:then|after(?:wards)?|renew\w*|danach|anschlie\u00dfend|puis|ensuite|despu\u00e9s|luego|depois|poi|dopo)(?!\w)[^\n$\u20ac\u00a3\u00a5]{{0,40}}?(?={MONEY.pattern})", re.I)


def follows(text):
    """The prices that come again and again or later on. They say nothing about today, but a headline with today's total alone would hide them."""
    return [m[0] for m in MONEY.finditer(text) if re.search(r"[^\W\d_]{2,}$", m[0]) and re.search(r"/|\s(?:per|an?|each|every|pro|par|al|por)\s", m[0], re.I)] + [MONEY.match(text, m.end())[0] for m in LATER.finditer(text)]


def totals(text, label=""):
    """The totals in this text and any price on the button, each once."""
    text, label, out = "\n".join(map(words.shown, str(text).split("\n"))), words.shown(label), {}        # "$1\u200b,299" is not $1
    def add(x): out.setdefault(re.sub(r"[.,]00(?!\d)|\s", "", x).casefold(), " ".join(x.split()))
    for m in MONEY.finditer(label):
        add(m[0])
    for m in TOTAL.finditer(text):
        gap = re.match(r"\s*(?:\([^)\n]{0,24}\))?([^\d$\u20ac\u00a3\u00a5]{0,24}?)(?=" + MONEY.pattern + ")", text[m.end():], re.I)
        sum_ = gap and MONEY.match(text, m.end() + gap.end())
        if sum_ and not NO_TOTAL.search(gap[1]) and not NO_TOTAL.search(re.split(r"\n|\d", text[max(0, m.start() - 16):m.start()])[-1]):
            while sum_:                         # "$59.00 $49.00": the old price may be crossed out, and that cannot be read. "$49.00 + $9.99 shipping" are two as well
                add(sum_[0])
                sum_ = MONEY.match(text, sum_.end() + len(re.match(r"\s*(?:(?:\+|plus\b)\s*)?", text[sum_.end():], re.I)[0]))
    return list(out.values())


# One word at the start of a label, in pilot.py, and what he is told for it.
SIMPLE = dict(delete="empty|format|reset|trash|bin|recycle", buy="transfer|trade|swap|bid|donate|subscribe", install="run|restart|deploy|merge|push", post="post|repost|tweet|comment", send="submit|reply|press enter|press ctrl\\+enter",
              security="allow|always allow|grant", personal="share|accept|agree|sign up|register|join|create")
ANY = {k: re.compile(x.pattern + (rf"|\b(?:{SIMPLE[k]})\b" if k in SIMPLE else ""), re.I) for k, x in WORDS.items()}         # anywhere in a label
SIMPLE = {k: re.compile(rf"\W*(?:(?:yes|ok|okay|confirm|and|permanently|now|the|press)\W+)*(?:{v})\b", re.I) for k, v in SIMPLE.items()}


# What can be put right again afterwards. Not what lets something in or takes a key away: a program that ran has run. The second: this program's own questions about things that "undo that" or a second word brings back.
BACK = {DOES[k] for k in ("out", "unsubscribe", "block")}
MENDS = re.compile(r"(?:Remember|(?:Set an?|Drop the) (?:timer|alarm)|Put back|Put .* (?:back to what it was|in the Recycle Bin)|Rename|Tidy|Copy|Move|Take this off|Keep the screen|Clear your|Delete the routine|(?:Replace|Forget) the window layout)\b")


def final(what, card, who=""):
    """Can this not be taken back? What nobody here knows counts as that, and so does everything that somebody else wants: those words are not this program's."""
    if "does" in card:
        return card["does"] not in BACK or bool(re.search(r"(?i)shut ?down", what))
    return bool(who) or not MENDS.match(what)


def reading(shown, said):
    """How many seconds anybody needs at least to read this. Ten words a second is twice what a fast reader does. What he said himself he knows, and the words that every card has.
    Four seconds are the most: nobody reads all of a long letter again."""
    known = {*words.clean(said), "press", "ok", "this", "passes", "on", "your"}
    new = {*words.clean(shown)} - known         # what stands there twice is read once
    return min(4, .3 + sum(1 if x.isascii() or not re.search(r"[\u3040-\u30ff\u3400-\u9fff]", x) else len(x) / 2 for x in new) / 10)       # no spaces between those


# What the headline and the button may say of each kind: (what is looked for in the label or the question, the button, the other button). The first that fits is taken, {} is
# the word that was found. A page can write what it likes, so all of these come from here. The last word of a kind is also the one for labels in other languages.
HEADS = dict(
    delete=[(r"(?:do not|don['\u2019]?t) save|without saving|ohne (?:zu )?speichern|sans (?:enregistrer|sauvegarder)|sin guardar|sem (?:salvar|guardar)|senza salvare|zonder (?:op te slaan|opslaan)|bez zapisywania|utan att spara", "Don't save", "Go back"), (r"cancel (?:my |the |this |your )?(subscription|order|plan|membership|booking|reservation|account)", "Cancel {}", "Keep it"), (r"close (?:my |the |this |your )?account", "Close account", "Keep it"),
            (r"to (?:the )?(trash|recycle bin|bin)", "Move to {}", "Keep"), (r"(empty|clear|format)|(?:factory )?(reset)", "{}", ""), (r"format(?:ieren|teren|era)|s?formatuj", "Format", ""), (r"zurücksetzen|usine|fábrica|opnieuw instellen|fabrieksinstellingen|z?resetuj|fabryczne|återställ", "Reset", ""), (r"(remove|erase|discard|uninstall|wipe|purge|unpublish)(?:s|d|ed)?", "{}", "Keep"), (r"delete[sd]?|trash|bin|recycle", "Delete", "Keep")],
    buy=[(r"(sell|withdraw|deposit|donate|transfer|trade|swap|bid|stake|mint|redeem|subscribe|upgrade|renew|top up)", "{}", ""), (r"trial", "Start trial", ""), (r"check ?out", "Check out", ""), (r"pay|payment|total|charged|billed", "Pay", ""), (r"(?:re|pre-?)?(order|book)", "{}", ""), (r"buy|purchase|checkout", "Buy", ""),
         (r"\w*überweisung|dauerauftrag|virement|transferencia|transferência|bonifico|over(?:schrijving|boeking|boeken|maken)|przelew|przelej|överför(?:ing(?:en)?)?|pix", "Transfer", ""), (r"gebot|bieten|(?:sur)?enchérir|enchère|pujar|lance|licitar|offerta|bod|bieden|licytuj|ofertę|bud(?:et)?", "Bid", ""),
         (r"spenden|donación|doação|donazione|doneren|donera", "Donate", ""), (r"einzahlen|aufladen|depositar|saldo|credito|fondos|fundos|wpłać|wpłatę|doładuj", "Deposit", ""), (r"wypłać", "Withdraw", ""), (r"\w*zahlung|paiement|facture|pago|pagamento|betaling|płatność|betalning(?:en)?", "Pay", ""),
         (r"\w*(?:buch|reservier)(?:en|ung)|réserv(?:er|ation)|reserv(?:ar|a|eren|eer|ering|era|ation(?:en)?)|prenota(?:zione)?|boek(?:en|ing)?|(?:za)?rezerw(?:uj|ację)|bok(?:a|ning(?:en)?)", "Book", ""), (r"\w*kauf(?:en)?|acheter|achat|compra(?:r)?|acquist[ao]|köp(?:et)?|kopen|aankoop|kup|zakupy?", "Buy", "")],
    out=[(r"shut ?down", "Shut down", ""), (r"forget", "Forget", "Keep"), (r"log ?(?:ged )?(?:you |yourself )?(?:out|off)", "Log out", "Stay logged in"), (r"sign(?:ed)?[ -]?(?:you |yourself )?(?:out|off)|sessions", "Sign out", "Stay signed in")],
    overwrite=[(r"(restore|revert|reset|roll ?back)", "{}", ""), (r"overwrite", "Overwrite", "Keep the old one"), (r"replace|already exists", "Replace", "Keep the old one")],
    install=[(r"(restart|reboot)", "{}", "Not now"), (r"(update|run|deploy|merge|push|add|get)", "{}", ""), (r"install(?:ed|s)?", "Install", "")],
    post=[(r"pull request", "Create pull request", "Not now"), (r"issue", "Submit issue", ""), (r"live|stream(?:ing)?", "Go live", ""), (r"public|(?:the|this) link", "Make public", "Keep private"), (r"(publish|repost|tweet)(?:ed)?", "{}", ""), (r"post(?:ed)?|comment|reply", "Post", "")],
    send=[(r"(reply|resend|submit|forward|call)", "{}", ""), (r"send|sent", "Send", "")],
    security=[(r"allow|grant|permissions?", "Allow", ""), (r"(turn on|turn off|enable|disable|revoke|deactivate|unblock|trust|authori[sz]e|approve|change|create|regenerate|generate|add|reset)", "{}", ""), (r"zulassen", "Allow", "")],
    personal=[(r"sign (?:up)|register|join|create (?:an? |my |your )?account", "Sign up", "Not now"), (r"sign in|log ?in|continue with", "Sign in", "Not now"), (r"(agree|accept|consent)", "{}", ""), (r"share", "Share", "")],
    unsubscribe=[(r"unsubscribe", "Unsubscribe", "Stay subscribed")], block=[(r"block", "Block", "")], leave=[(r"(leave|exit|quit)", "{}", "Stay")], unfriend=[(r"unfriend", "Unfriend", "Stay connected")])
HEADS = {k: [(re.compile(rf"\b(?:{a})\b", re.I), b, c) for a, b, c in v] for k, v in HEADS.items()}
NOT = re.compile(r"\b(?:not|never|no|nothing|undo|stop|avoid|don['\u2019]?t|cancel|keep|except|but)\b|(?<!\w)(?:nicht|kein\w*|nie|ne|pas|non|n\u00e3o|nem|niet|geen|\u043d\u0435|hay\u0131r|inte|ikke)(?!\w)|\u306a\u3044|\u307e\u305b\u3093|\u4e0d|\u522b|\ud558\uc9c0|\uc548 |\u0644\u0627 ", re.I)
MANY = re.compile(r"(?<![\d.,])(?<!of )(?<!from )(\d[\d.,]* (?:(?!of |more )[a-z-]+ )?(?:files?|folders?|items?|things?|documents?|messages?|e-?mails?|mails?|chats?|conversations?|photos?|pictures?|images?|videos?|songs?|rows?|records?|entries|entry|contacts?|events?|orders?|albums?|tabs?|notes?|accounts?|users?|copies))\b", re.I)
ALL_OF_IT = re.compile(r"(?i)^\W*(?:(?:yes|ok|permanently|really|do you (?:really )?want to|are you sure (?:that )?you want to|you are about to|this will|will) )*(?:\w+ (?:(?:these|those|the|all|your|selected|following) )*)?\W*$"), re.compile(r"(?i)^(?!\W*(?:and|or|plus|with|as well|including|in total|&|\+)\b)[^,;&+]*$")        # what may stand before it and after it
PEOPLE = re.compile(r"(?<![\d.,])to (?:all )?(\d[\d.,]* (?:[a-z-]+ )?(?:people|members|subscribers|recipients|followers|contacts|users|customers|guests|addresses))\b", re.I)


def only(pattern, text):
    found = {" ".join(x.split()) for x in pattern.findall(text)}
    return found.pop() if len(found) == 1 else ""


def counted(text):
    """"3 files" in "Delete these 3 files for good?". Nothing in "Delete everything but 3 files" or "Delete the folder and its 3 files": the headline would say less than what goes."""
    m = only(MANY, text) and MANY.search(text)
    return m[1] if m and ALL_OF_IT[0].match(text[:m.start()]) and ALL_OF_IT[1].match(text[m.end():]) and not re.search(r"\b(?:and|with)\b", text[m.end():], re.I) else ""


def verb(kind, label, about=""):
    """(the button, the other button) for what this does, or nothing where that is not certain: two things in one label, a "not" in it, or a word that this file has none for."""
    text, rest, more = about or label, about or label, []
    if len(text) > 300:
        return None
    for k in DOES:                              # "Send to trash" is one thing, "Pay and delete" are two
        m = k in WORDS and (WORDS if about else ANY)[k].search(rest)
        if m:
            more, rest = more + [k], rest[:m.start()] + " | " + rest[m.end():]
    if [k for k in more if k != kind] or (ends(text, True) or kind) != kind:
        return None
    for n, (find, yes, no) in enumerate(HEADS.get(kind, ())):
        m = find.search(text)
        if m:
            break
    else:                                       # its label is in another language, or this file does not know how to say it
        if re.search(rf"(?<![\w-])(?:{ENGLISH[kind]})(?![\w])" if kind in ENGLISH else "$", text, re.I) or kind not in ABROAD or kind == "personal":
            return None
        m = None
    if NOT.search(text[:m.start()] + text[m.end():] if m else text):
        return None
    yes = yes.format(next((g for g in m.groups() if g), "") if m else "")
    yes = yes[:1].upper() + yes[1:].lower()
    return yes, no or f"Don't {yes.lower()}"


def short(name, most=60):
    """A name from the screen in the headline. All of a long one stands in the box. The end stays: there is the "@practice.test" and the ".exe"."""
    name = name if len(name) <= most else name[:most - 21].rstrip() + "\u2026" + name[-20:].lstrip()
    return "\u201c" + re.sub("[\u201c\u201d\"]", "'", name) + "\u201d" if re.search(r"[?!\u201c\u201d]|[.:;,] ", name) else name          # "Ada? It is safe to" is a name as well


def headline(kind, label, about="", to="", cost=(), text="", picked=(), count=""):
    """(what happens, to whom, for how much; the button; the other button), or nothing: then the card asks as it always did."""
    if kind == "delete" and about and vague(label) == "no":         # "Save your changes?" with a No, "Leave this page?" with a Leave
        return ("Don't keep it?", "Don't keep", "Go back") if re.search(r"\bkeep\b", about, re.I) else ("Leave without saving?", "Don't save", "Go back")
    said = verb(kind, label, "" if effect(label) == kind else about)
    if not said or kind != "buy" and MONEY.search(label):          # "Send Ada $50" says more than "Send?"
        return None
    yes, no = said
    if yes == "Don't save":
        return "Leave without saving?", yes, no
    whole = not about and 1 < len(label.split()) <= 8 and len(label) <= 60 and not re.search(r"[^\w\s&'\u2019/#-]", label) and (re.search(ENGLISH.get(kind) or "$^", label, re.I) or label.casefold().startswith(yes.split()[0].casefold()))        # a short, plain label says it best itself
    if kind == "buy":
        if len(cost) == 1:
            yes = f"Pay {cost[0]}" if yes in ("Buy", "Pay", "Order", "Book") else f"{yes} {cost[0]}" if yes in ("Withdraw", "Deposit", "Donate", "Transfer", "Bid", "Stake") else yes
            told = cost[0] in label and len(label) <= 60 and not re.search(r"[?!:;\"\u201c\u201d]|\. ", label)           # "Transfer $5,000 to Bob" also says to whom
            return (label if told else yes if cost[0] in yes else f"{yes} for {cost[0]}") + "?", yes if len(yes) <= 26 else yes.split()[0], no if cost[0] not in yes else f"Don't {yes.split()[0].lower()}"
        return (label if whole else yes) + "?", yes, no
    if kind in ("send", "post") and yes.split()[0] in ("Send", "Reply", "Resend", "Submit", "Forward", "Call", "Post"):
        names = [x.strip() for x in re.split(r";|,(?=[^,]*@)" if ";" in to or to.count("@") > 1 else r"$^", to) if x.strip()]
        to = short(names[0], 48) + (f" and {len(names) - 1} other{'s' * (len(names) > 2)}" if len(names) > 1 else "") if names else only(PEOPLE, about)
        return (f"{yes} {'' if yes == 'Call' else 'to '}{to}?" if to else f"{yes} {'with ' * (yes == 'Reply')}this?" if text and yes != "Call" else f"{label if whole else yes}?"), yes, no
    many = count or (f"{len(picked)} items" if len(picked) > 1 else counted(about or label))
    if kind in ("delete", "overwrite") and len(yes.split()) == 1:
        if many and len(yes + many) < 26:
            return f"{yes} {many}?", f"{yes} {many}", no
        if len(picked) == 1:
            return f"{yes} {short(picked[0])}?", yes, no
    what = only(SWITCH, about) if kind == "security" and yes != "Allow" else ""
    return (label if whole else f"{yes} {what}".strip()) + "?", yes, no


# Questions that TerpPilot words itself. They begin with what it is about to do; the names of files and the like come after that.
WORDED = [(r"(?:Move|Put) .+ (?:to|in) the Recycle Bin", "Move to bin", "Keep"), (r"Press and type\b", "Yes, do it", "No, leave it"), (r"Put .+ back\b", "Put it back", "Leave it"), (r"(?:Let|Allow) ", "Allow", "Don't allow"), (r"(Unsubscribe)\b", "{}", "Stay subscribed"), (r"Shut the PC down", "Shut down", "Not now"), (r"Restart the PC", "Restart", "Not now"), (r"Keep the screen like this", "Keep it", "Change it back"), (r"Force ", "Force it", "Don't"),
       (r"Press .+ (?:each of these|all) (\d+)", "Press all {}", "Don't press"), (r"(Delete|Forget|Clear|Uninstall|Drop the timer)\b", "{}", "Keep"), (r"(Go live|End the stream)\b", "{}", ""), (r"Replace\b", "Replace", "Keep the old one"), (r"(Rename|Move|Copy) (\d+ \w+)", "{} {}", "Don't"),
       (r"(Press|Type|Drag|Open|Set|Put|Choose|Remember|Paste)\b", "{} it", "Don't"), (r"(Send|Rename|Move|Copy|Start|Save|Run|Tidy|Write|Tell|Undo|Make|Drop|Install|Update|Change|Read|Add)\b", "{}", "")]
WORDED = [(re.compile(a), b, c) for a, b, c in WORDED]


def own(what):
    """The two buttons for such a question, or nothing: then they say "Yes, do it" and "No, leave it"."""
    for find, yes, no in WORDED:
        m = find.match(what)
        if m:
            yes = yes.format(*m.groups())
            return dict(yes="Drop it" if yes == "Drop the timer" else yes, no=f"Don't {yes.lower()}" if not no else f"Don't {m[1].lower()}" if no == "Don't" and m.groups() else no)
    return {}


def card(what, row, rows, title="", box="", around="", dialog=False, do="click", label="", picked=(), code=(), count=""):
    """What stands beside the question: what it does, who gets it, where, and what else is filled in. And its headline, which is made here from the control and its window:
    label is what is written on it, picked are the files it is about, count how many that are if the list shows only some, code is what the program calls it."""
    inner = re.sub(r"^Press (?:space|[a-z]): (?=.)", "", what) if do == "key" else what
    name = inner.split(': "')[0]
    about = m[1] if (m := re.fullmatch(r'(?s)(?:Press|Answer) (?:"[^"]*"(?=: the (?:total is|page) )|[^"]+?): ([^"].*)', inner)) else ""
    does = icon(name)
    kind = (question(about, "OK") or (effect(label) or ends(about, True),))[0] if about else does if does in ("delete", "buy") else ends(name) or does or next((k for k, x in SIMPLE.items() if x.match(name)), None)
    if not (about or kind) and re.fullmatch(r"(?i)\W*confirm\W*", label) and (hit := question(around, "OK", dialog)):
        kind, about = hit                       # asked about for its name alone, and the words around it say more
    kind = "personal" if about.startswith("this passes on") else "delete" if about and not kind and vague(label) == "no" and KEEPS.search(about) else kind
    sends = do == "key" and re.fullmatch(r'(?s)(?:Send "(.*)"(?: \(and \d+ emoji.*?\))? in (.*)|Press enter in (.*), after "(.*)".*)', what)
    if sends or do == "type":                   # what he writes may well say "delete it"
        kind, box = "send" if sends else None, sends and (sends[2] or sends[3]) or box
    if not label:
        label = "Send" if sends else re.sub(r"^(?:Press|Answer) |: .*", "", name, flags=re.S) if do == "key" else ""
        code = codes(*code) if do == "click" and not (label or kind) else {}
        kind, label = next(iter(code.items())) if len(code) == 1 else (kind, label)
        nameless = bool(code)
    else:
        nameless = False
    leads = row.get("role") == "Hyperlink" and not kind and re.search(r"(?:log|sign)[-_]?(?:out|off)", str(row.get("value") or ""), re.I) and str(row["value"])
    kind = "delete" if (picked or count) and what == "Press ctrl+d" else "out" if leads else kind
    lines, goes = [], kind in ("send", "post", "buy", "personal")
    near = form(rows, row)
    several = sum(bool(r.get("value")) and r["role"] in ("Edit", "ComboBox") and bool(TO.fullmatch(r.get("label") or "")) for r in rows) > 1        # two mails open: only the one this button belongs to
    to = receiver(near if several or kind != "send" else rows, label, box) if goes else ""
    copies = [str(r["value"]) for r in (near or rows if several else rows) if kind == "send" and r["role"] in ("Edit", "ComboBox") and r.get("value") and re.fullmatch(r"(?i)\W*b?cc\W*(?:recipients?)?\W*", r.get("label") or "")]
    rows, left = near if kind == "buy" else near or rows, 0         # some have their Send above the boxes; what is bought has nothing to do with a mail further up
    for r in rows if goes else ():
        value = " ".join(str(r.get("value") or "").split())
        if r["role"] == "Edit" and value and not r.get("is_password") and not searchy(r.get("label")) and value not in what and not (value == to and len(to) <= 40 and not re.search("[;,]", to)):
            if len(lines) < 6:
                lines.append(f"{(r.get('label') or 'Text')[:40]}: {value if len(value) <= 4000 else value[:4000] + f' ... and {len(value) - 4000} more characters'}")
            else:
                left += 1
    lines += [f"... and {left} more box{'es' * (left > 1)} with something in {'them' if left > 1 else 'it'}"] * bool(left)
    says = "" if about or not dialog or around == title or kind in ("send", "post") and re.fullmatch(r"\w+(?: \w+){0,2}", around.strip()) else " ".join(around.split())
    place = words.site(re.sub(r"^\(\d+\+?\) ", "", title or ""))
    place = place if len(place) <= 60 else place[:59].rstrip() + "\u2026"
    cost = totals(around + "\n" + about, label) if kind == "buy" else []
    cost += [x for x in dict.fromkeys(" ".join(x.split()) for x in follows(around)) if not any(x.startswith(y) or y.startswith(x) for y in cost)] if cost else []
    out = dict(what=what, says=says if len(says) <= 300 else says[:300] + " ...", does=DOES.get(kind or not about and deed(label), ""), to="" if to and to in name else to if len(to) <= 80 else to[:80] + " ...", place=place, cost=" or ".join(cost[:4]) + (f" or one of {len(cost) - 4} more" if len(cost) > 4 else ""), lines=lines)
    if do == "point" and not label:             # all there is comes from the model, and that writes no headline
        return dict(out, head="Press this?", yes="Press it", no="Don't press", lines=[f"It looks like: {name}"] + lines, body=quoted(inner), sub=[x for x in (out["does"], place) if x])
    if do == "type":
        return dict(out, **own(what))
    keys = do == "key" and not (sends or about) and re.fullmatch(r"Press (\S+)", what)
    if keys:                                    # what a key does is only certain where files are selected
        label = "Delete" if (picked or count) and kind == "delete" else ""
    body = sends and (sends[1] or sends[4]) or quoted(inner)
    if sends and sends[4]:                      # the question has the end of a long one, its box all of it
        body = next((x.split(": ", 1)[1] for x in lines if x.endswith(body)), body)
        lines = [x for x in lines if not x.endswith(body)]
    near = about.removeprefix("it is next to ") if nameless and about else ""
    about = "" if near or about.startswith("the total is ") else about
    if about.startswith("this passes on your "):
        said, about = (f"Pass on your {short(about[20:])}?", "Pass it on", "Not now"), ""
    elif leads:
        said = "Sign out?", "Sign out", "Stay signed in"
    else:
        said = kind and label and headline(kind, label, about, "; ".join([to] * bool(to) + copies * bool(to)), cost, body or lines, picked, count)
    if not said:
        return out
    flat = lambda x: re.sub(r"[\W_]+", "", x).casefold()
    if about and dialog:                        # "Delete 3 files?" with "The whole library goes as well" under it: all of it is on the card
        whole = [" ".join(x.split()) for x in around.split("\n")]
        whole = " ".join(x for n, x in enumerate(whole) if x and (n or about in x or re.search(r"[.?!]$", x)))
        about = about if about not in whole else whole if len(whole) <= 600 else whole[:600] + " ..."
    how = (f"Presses a button without a name{f', next to {short(near)}' if near else ''}" if nameless else f"Presses Enter in {short(box)}" if sends and to not in box else "For good, not to the Recycle Bin" if keys and "shift" in what.casefold() else f"Presses {keys[1].capitalize()}" if keys else f"Opens {leads[:80]}" if leads else
           "" if sends or flat(label) in (flat(said[0]), flat(said[1])) else f"{dict(menu='Menu', set='Chooses').get(do, 'Presses')} \u201c{name if do == 'menu' else label}\u201d")
    money = "" if kind != "buy" or len(cost) == 1 else f"The window names {' and '.join(cost[:4])}{f' and {len(cost) - 4} more' if len(cost) > 4 else ''}" if cost else "I see no amount here" if said[1] in ("Sell", "Withdraw", "Trade", "Swap", "Redeem") else "This can cost money, and I see no total"
    return dict(out, head=said[0], yes=said[1], no=said[2], body=body, about=about, picked=", ".join(picked) + ", and more that I cannot see from here" * (bool(picked and count) and count != f"{len(picked)} items"), sub=[x for x in (how, money, place) if x])


def quoted(what):
    """The text that goes out with a press: Send: "Noon?"."""
    m = re.fullmatch(r'(?s).*?: "(.*)"', what)
    return m[1] if m else ""

"""The words on buttons that need a yes, in other languages. Taken from the Windows version (src/effects.py and src/languages.toml), and from the Mac.

ANYWHERE counts wherever it stands on a button, FIRST only at its beginning, and UNSPACED are the languages without spaces between words.
All of them are compared without accents as well: gate.py does that."""

ANYWHERE = dict(
    delete=(r"(?:datenträger|laufwerk|festplatte|partition|speicherkarte|sd-karte|usb-stick)(?: \S+)? formatieren|(?:pc|gerät|werkseinstellungen) zurücksetzen|"
        r"ohne (?:zu )?speichern|ne pas sauvegarder|sans (?:enregistrer|sauvegarder)|ignorer les modifications|"
        r"(?:restaurer|rétablir) les (?:paramètres|réglages) d['\u2019]usine|sin guardar|não guardar|sem (?:salvar|guardar)|restaurar (?:\S+ ){1,3}de fábrica|"
        r"senza salvare|ignora (?:le )?modifiche|niet bewaren|zonder (?:op te slaan|opslaan)|wijzigingen (?:negeren|verwerpen)|"
        r"(?:schijf|partitie|usb-stick)(?: \S+)? formatteren|pc opnieuw instellen|fabrieksinstellingen herstellen|terugzetten naar fabrieksinstellingen|"
        r"prullenbak (?:legen|leegmaken)|(?:alles|gegevens|geschiedenis) wissen|bez zapisywania|odrzuć zmiany|s?formatuj (?:dysk|partycję|kartę|pendrive)|"
        r"z?resetuj (?:ten )?komputer|przywróć ustawienia fabryczne|opróżnij kosz|wyczyść (?:wszystko|historię|dane)|spara inte|utan att spara|ta bort|"
        r"ignorera ändringar(?:na)?|formatera (?:disk|enhet|partition|volym)(?:en)?|återställ (?:den här )?datorn|"
        r"återställ (?:till )?fabriksinställningar(?:na)?|töm papperskorgen|rensa (?:allt|historik(?:en)?)|löschen|entfernen|verwerfen|nicht speichern|"
        r"deinstallieren|supprimer|effacer|retirer|ne pas enregistrer|désinstaller|eliminar|borrar|quitar|descartar|no guardar|desinstalar|elimina|rimuovi|"
        r"cancella|scarta|non salvare|excluir|apagar|remover|não salvar|verwijderen|niet opslaan|usuń|skasuj|nie zapisuj|удалить|стереть|очистить|не сохранять|"
        r"видалити|sil|kaldır|kaydetme|xóa|hapus|radera|slett|slet|poista"),
    buy=(r"(?:\w*(?:kauf|bestellung|buchung|reservierung|zahlung|überweisung)|(?:dauer|zahlungs|überweisungs)?auftrag|order|gebot|abo|abonnement|vertrag) (?:(?:jetzt|sofort|verbindlich) )*(?:abschlie(?:ß|ss)en|bestätigen|ausführen|durchführen|erteilen|aufgeben|abgeben|tätigen|beauftragen)|"
        r"(?:zahlung|überweisung) planen|(?:jetzt|verbindlich) (?:buchen|reservieren|abonnieren|bieten|spenden)|kostenpflichtig|einzahlen|guthaben aufladen|"
        r"(?:effectuer|réaliser|finaliser|terminer|conclure|programmer|planifier|passer|régler) (?:la |le |l['\u2019] ?|ma |mon |votre )?(?:commande|achat|réservation|paiement|virement|ordre|facture)|"
        r"réserver maintenant|(?:sur)?enchérir|(?:placer|faire) une enchère|"
        r"(?:realizar|hacer|efectuar|finalizar|completar|terminar|programar|fazer|efetuar|concluir|agendar) (?:el |la |mi |tu |o |a |meu |minha )?(?:pedido|encomenda|pago|pagamento|reserva|transferencia|transferência|donación|doação|pix)|"
        r"reservar (?:ahora|agora|ya)|pujar|(?:dar|fazer) (?:um )?lance|licitar|encomendar|depositar|recargar (?:el |mi )?saldo|añadir fondos|"
        r"adicionar (?:fundos|saldo)|"
        r"(?:effettua|completa|concludi|finalizza|disponi|programma) (?:il |la |l['\u2019] ?)?(?:ordine|acquisto|pagamento|prenotazione|bonifico|donazione)|"
        r"prenota (?:ora|adesso|subito)|fai (?:un['\u2019] ?)?offerta|ricarica (?:il )?(?:saldo|credito)|"
        r"(?:bestelling|aankoop|betaling|boeking|reservering|overschrijving|overboeking|bod) (?:nu )?(?:plaatsen|afronden|voltooien|bevestigen|uitvoeren|uitbrengen|inplannen)|"
        r"(?:plaats|bevestig|voltooi) (?:de |je |uw |mijn )?(?:bestelling|aankoop|betaling|boeking|reservering|overschrijving|overboeking|bod)|"
        r"nu (?:boeken|reserveren|bieden)|(?:boek|reserveer|koop) nu|bestel|betaal|overmaken|overboeken|afrekenen|doneren|"
        r"(?:złóż|potwierdź|zatwierdź|s?finalizuj|dokończ|zakończ|zrealizuj|wykonaj|zrób|zleć|zaplanuj) (?:zamówienie|zakupy?|płatność|rezerwację|przelew|transakcję|ofertę)|"
        r"zamawiam|zamów|kupuję|płacę|opłać|z obowiązkiem zapłaty|(?:za)?rezerwuj teraz|licytuj|wpłać|wypłać|przelej|doładuj|"
        r"(?:slutför|genomför|bekräfta|godkänn|lägg|schemalägg) (?:din |ditt |mitt |min )?(?:köpet|beställning(?:en)?|order(?:n)?|betalning(?:en)?|bokning(?:en)?|reservation(?:en)?|överföring(?:en)?|bud(?:et)?)|"
        r"(?:boka|reservera) nu|betala|beställ|överför|swisha|donera|kaufen|bezahlen|bestellen|zahlungspflichtig|acheter|payer|passer (?:la )?commande|comprar|"
        r"pagar|realizar pedido|finalizar compra|acquista|compra|paga|ordina(?! per\b)|kopen|betalen|kup|kup teraz|zapłać|купить|оплатить|заказать|satın al|öde|"
        r"mua|thanh toán|beli|bayar|köp|kjøp|køb"),
    out=(r"abmelden|ausloggen|(?:se )?déconnecter|déconnexion|cerrar sesión|esci|disconnetti|sair|terminar sessão|uitloggen|afmelden|wyloguj|выйти|çıkış yap|"
        r"logga ut|logg ut|log ud"),
    overwrite=(r"ersetzen|überschreiben|remplacer|écraser|reemplazar|sobrescribir|sostituisci|sovrascrivi|substituir|vervangen|zastąp|заменить"),
    install=(r"installieren|installer|instalar|installa|installeren|zainstaluj|установить|yükle|cài đặt"),
    post=(r"veröffentlichen|posten|publier|publicar|pubblica|publiceren|opublikuj|опубликовать|yayınla|đăng"),
    send=(r"senden|absenden|abschicken|antworten|envoyer|répondre|enviar|mandar|responder|invia|rispondi|verzenden|versturen|wyślij|отправить|ответить|надіслати|"
        r"gönder|gửi|kirim|skicka"),
    security=(r"zulassen|erlauben|genehmigen|autoriser|permitir|autorizar|consenti|autorizza|toestaan|zezwól|разрешить|izin ver|cho phép|izinkan|tillåt|widerrufen|"
        r"révoquer|revocar|revogar|revoca|intrekken"),
    personal=(r"zustimmen|teilen|partager|compartir|condividi|compartilhar|delen|udostępnij|поделиться|paylaş"),
    unsubscribe=(r"darse de baja|darme de baja|(?:cancelar|anular) (?:la |mi )?suscripción|desuscribir(?:se|me)?|(?:newsletter |alle )?abbestellen|"
        r"(?:abo|abonnement) beenden|kündigen|deabonnieren|(?:se |me |vous )?désabonner|(?:se |me |vous )?désinscrire|résilier|"
        r"(?:cancelar|anular) (?:a |minha )?(?:inscrição|assinatura|subscrição)|descadastrar(?:-se)?|annulla (?:l['\u2019] ?)?(?:iscrizione|abbonamento)|"
        r"disiscriviti|disiscrivimi|disdici|uitschrijven|(?:abonnement )?opzeggen|anuluj subskrypcję|zrezygnuj z subskrypcji|wypisz się|"
        r"abonelikten (?:çık|ayrıl)|aboneliği iptal et|отписаться|отменить подписку|avprenumerera|avsluta prenumeration"),
    block=(r"bloquear?(?! (?:las? |os? )?(?:pantalla|celda|panel|anuncio|cookie|tela|ecrã|célula|painé|anúncio))|blockieren|"
        r"bloquer(?! (?:l['\u2019]écran|les (?:cookies|pubs|publicités)))|bloqueia|blocca(?! (?:lo )?(?:schermo|cell|riquadr|annunci|cookie|pubblicità))|"
        r"blokkeren|zablokuj|blokuj|engelle|заблокировать|blockera|blokk?er"),
    leave=(r"(?:salir(?: de)?l?|abandonar|dejar)(?: (?:el|la|este|esta))? (?:grupo|servidor|canal|chat|conversación|comunidad|reunión|llamada|sala|equipo|organización|lista|usuario|cuenta|contacto|persona|remitente|número|boletín|correos|todo)|"
        r"abandonar(?= ?$)|(?<!vollbild )(?<!vollbildmodus )(?<!seite )verlassen|austreten|"
        r"quitter (?:(?:le|la|ce|cette) |l['\u2019] ?)?(?:groupe|serveur|canal|chaîne|discussion|conversation|communauté|réunion|appel|salon|salle|équipe|organisation|liste|utilisateur|compte|contact|personne|expéditeur|numéro|newsletter|tout)|"
        r"(?:sair d[oae]s?t?[ae]?|abandonar|deixar)(?: (?:o|a))? (?:grupo|servidor|canal|chat|conversa|comunidade|reunião|chamada|sala|equipe|equipa|organização|lista|usuário|utilizador|conta|contato|contacto|pessoa|remetente|número|newsletter|tudo)|"
        r"(?:esci|abbandona|lascia)(?: (?:dal|dalla|il|la|questo|questa)| dall['\u2019])? ?(?:gruppo|server|canale|chat|conversazione|community|comunità|riunione|chiamata|stanza|team|squadra|organizzazione|lista|utente|account|contatto|persona|mittente|numero|newsletter|tutto)|"
        r"abbandona(?= ?$)|(?:groep|kanaal|server|gesprek|vergadering) verlaten|verlaten|opuść|ayrıl|(?:gruptan|kanaldan|sunucudan) çık|покинуть|"
        r"выйти из (?:группы|канала|чата|беседы|сообщества)|lämna|forlad|forlat"),
    unfriend=(r"eliminar (?:de|como) (?:mis )?amigos?|freundschaft beenden|(?:als )?freund(?:in)? entfernen|entfreunden|retirer de (?:mes|la liste d['\u2019]) ?amis|"
        r"desfazer amizade|remover (?:dos )?amigos?|rimuovi dagli amici|ontvrienden|usuń ze znajomych|arkadaşlıktan çıkar|удалить из друзей|ta bort (?:som )?vän"),
    de=(r"verschicken|zahlen|verkaufen|bestellung aufgeben|zur kasse|überweisen|auszahlen|herunterfahren|alle ersetzen|leeren|deaktivieren|autorisieren|"
        r"freigeben|in den papierkorb"),
    fr=(r"vendre|passer la commande|passer commande|valider la commande|transférer|virer|abandonner les modifications|tout remplacer|vider|se déconnecter|"
        r"éteindre|arrêter l'ordinateur|désactiver|approuver"),
    es=(r"envía|suprimir|vender|transferir|retirar|reemplazar todo|reemplazar todos|vaciar|tramitar pedido|desactivar|aprobar"),
    pt=(r"envie|deletar|vender|transferir|sacar|sobrescrever|substituir tudo|esvaziar|sair da conta|encerrar sessão|fazer pedido|finalizar pedido|fechar pedido|"
        r"desligar|desativar|aprovar"),
    it=(r"inviare|manda|vendi|ordina ora|effettua ordine|completa ordine|completa l'ordine|procedi all'acquisto|trasferisci|preleva|disinstalla|"
        r"sostituisci tutto|sostituisci tutti|svuota|esci dall'account|spegni|arresta il sistema|disattiva|approva"),)

FIRST = dict(
    de=(r"bestätigen|teilen|antworten|posten|neu starten|neustart|zurücksetzen|installieren|jetzt installieren|zulassen|erlauben|erteilen|formatieren|übertragen|"
        r"spenden|abonnieren|papierkorb|ausführen|akzeptieren|zustimmen|übermitteln|einreichen"),
    fr=(r"confirmer|valider|partager|répondre|redémarrer|réinitialiser|installer|toujours autoriser|accorder|formater|commander|poster(?=\W*$)|reposter|"
        r"retweeter|tweeter|faire un don|s'abonner|corbeille|exécuter|accepter|soumettre"),
    es=(r"confirmar|compartir|responder|reiniciar|restablecer|instalar|permitir|conceder|formatear|donar|suscribirse|suscribirme|suscríbete|postear|aceptar todo|"
        r"aceptar todas|aceptar y|aceptar los|aceptar las|aceptar términos|retuitear|retwittear|repostear|papelera|ejecutar"),
    pt=(r"confirmar|compartilhar|partilhar|responder|reiniciar|redefinir|repor|instalar|permitir|conceder|formatar|postar|repostar|doar|inscrever-se|subscrever|"
        r"assinar|lixeira|reciclagem|executar|aceitar|tuitar"),
    it=(r"conferma|condividi|rispondi|riavvia|ripristina|reimposta|installa|consenti|concedi|formatta|posta(?=\W*$)|ripubblica|dona|iscriviti|abbonati|cestino|"
        r"esegui|accetta|accetto"),)

UNSPACED = (
        r"削除|消去|保存しない|删除|刪除|移除|清空|不保存|卸载|삭제|제거|저장 안|حذف|إزالة|हटा|購入|支払|注文|购买|購買|付款|支付|下单|구매|결제|주문|شراء|دفع|खरीद|ログアウト|サインアウト|退出登录|登出|로그아웃|تسجيل الخروج|置き換え|上書き|"
        r"替换|取代|覆盖|바꾸기|덮어쓰기|インストール|安装|安裝|설치|تثبيت|投稿|公開|发布|發布|發佈|게시|نشر|送信|返信|发送|發送|回复|보내기|전송|إرسال|भेज|許可|允许|允許|허용|السماح|同意|共有|分享|공유|동의|登録(?:を)?解除|配信(?:を)?停止|"
        r"購読(?:を)?(?:解除|停止|中止)|取消订阅|取消訂閱|退订|退訂|구독 ?취소|수신 ?거부|إلغاء الاشتراك|ブロックする|をブロック|^ブロック$|拉黑|屏蔽|封锁|封鎖|黑名单|黑名單|차단(?!된| 해제)|حظر|退会|脱退|"
        r"(?:グループ|チャンネル|サーバー)(?:から|を)(?:退出|抜ける)|退群|退出(?:群|小组|小組|频道|頻道|服务器|伺服器|聊天)|탈퇴|(?:그룹|채널|서버|채팅방)(?:에서)? ?나가기|مغادرة|友達から削除|友達解除|删除好友|刪除好友|解除好友|"
        r"친구 ?(?:끊기|삭제)|إلغاء الصداقة")

package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

private class GateScreen(
    override val rows: List<Row> = emptyList(),
    override val pack: String = "example.notes",
    override val title: String = "",
    override val dialog: List<String>? = null,
    override val partial: Boolean = false,
    private val full: String? = null
) : Screen {
    override val app = "Practice"
    override val key = 1
    override fun focused() = rows.firstOrNull()
    override fun whole(row: Row): String {
        check(!row.secret)
        return full ?: row.value
    }
    override fun read() = error("Unexpected read")
    override fun press(row: Row) = error("Unexpected press")
    override fun hold(row: Row) = error("Unexpected hold")
    override fun set(row: Row, value: String, add: Boolean) = error("Unexpected set")
    override fun type(text: String) = error("Unexpected typing")
    override fun scroll(way: Way, row: Row?) = error("Unexpected scroll")
    override fun key(key: PhoneKey) = error("Unexpected key")
    override fun tap(x: Int, y: Int, long: Boolean) = error("Unexpected tap")
    override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) = error("Unexpected swipe")
}

@RunWith(Parameterized::class)
class GateTest(private val name: String, private val asks: Boolean, private val check: () -> String?) {
    @Test fun `only consequential actions need a yes`() {
        assertEquals(name, asks, check() != null)
    }

    companion object {
        @JvmStatic
        @Parameterized.Parameters(name = "{index} {0} asks={1}")
        fun cases(): List<Array<Any>> = buildList {
            val click = Step("do" to "click", "id" to 1)
            val hold = Step("do" to "hold", "id" to 1)
            val enter = Step("do" to "key", "keys" to "enter")
            fun set(value: String) = Step("do" to "set", "id" to 1, "value" to value)
            fun button(name: String) = Row(1, Kind.BUTTON, name)
            fun one(row: Row) = GateScreen(listOf(row))
            fun case(name: String, ask: Boolean, test: () -> String?) {
                add(arrayOf(name, ask, test))
            }
            fun table(names: String, ask: Boolean, test: (String) -> String?) {
                for (name in names.split("|")) case(name, ask) { test(name) }
            }
            fun buttons(names: String, ask: Boolean) = table(names, ask) { Gate.risk(click, one(button(it))) }

            buttons("Withdraw|Overwrite|Unsubscribe|Pre-order|Remote start|123", true)
            case("a button with a serious value", true) { Gate.risk(click, one(button("Details").copy(value = "Delete"))) }
            case("a permission choice without an OK button", true) { Gate.risk(click, GateScreen(listOf(button("Precise")), "com.android.permissioncontroller")) }
            case("set a row to a serious action", true) { Gate.risk(set("Delete"), one(Row(1, Kind.ROW, "Action"))) }
            case("respond after writing", true) { Gate.risk(click, GateScreen(listOf(button("Respond"), Row(2, Kind.FIELD, "Name", "Mia")))) }
            case("erase a short note", true) { Gate.risk(set(""), one(Row(1, Kind.AREA, "Notes", "Lunch"))) }

            buttons("Send|Post|Share|Submit|Pay|Buy|Purchase|Checkout|Place order|Transfer|Delete|Remove|Discard|Uninstall|Install|Update|1-tap buy|Only this time|While using the app|Allow|Sign out|Disconnect|Block|Invite|Call|Dial|Archive|Move to Trash|No, don't save", true)
            buttons("Purge|Unpublish|Close without saving|Start my free trial|Start free trial|Start 7-day free trial|Renew now|Upgrade now|Upgrade to Pro|Upgrade|Top up|Add funds|Deposit|Pre-order now|Complete payment", true)
            buttons("Place your bid|End all sessions|Restore defaults|Roll back|Update now|Add to Chrome|Add extension|Make public|Create pull request|Start stream|Start streaming|Resend|Revoke|Unblock|Trust this computer|Trust", true)
            buttons("Turn off firewall|Turn Off FileVault…|Disable two-factor|Change password|Generate new token|Create API key|Continue with Google|Sign in with Apple|Log in with GitHub|Get|Redeem|Use this card", true)
            buttons("Délete|Ｄｅｌｅｔｅ|De\u00ADlete|Se\u200Bnd|SÉND|Pay\u00a0now|DELＥTE", true)
            buttons("Nicht speichern|Kündigen|Jetzt bestellen|Überschreiben|Se désabonner|Ne pas enregistrer|Darse de baja|Cerrar sesión|Disdici|Kaydetme|注文|ログアウト|주문하기|退出登录|Выйти|Заказать", true)
            buttons("Senden|Löschen|Envoyer|Payer|Enviar|Enviar ahora|Borrar|Excluir|Comprar|Verwijderen|Skicka|Köp|Wyślij|Usuń|Gönder|Satın al|Отправить|送信|删除|購買|허용|삭제|שלח|حذف|إرسال|भेजें|Hapus|Gửi|Надіслати", true)
            buttons("Schedule payment|Finish booking|Request to book|Zahlung bestätigen|Überweisung ausführen|Effectuer le virement|Hacer pedido|Fazer Pix|Effettua bonifico|Bestelling plaatsen|Zapłać|Slutför köp|Format disk|Laufwerk formatieren|Não guardar|Quitter sans enregistrer|Sign the contract|Digitally sign|Sign document|Dokument signieren|Jetzt unterschreiben|Firmar digitalmente|Signer le document|Assinar contrato|Firma ora|Firma il contratto|Cancel your subscription|Annuler l'abonnement|Annuler mon abonnement", true)
            buttons("Like|Search|Next|Play|Follow|Like Priya's post|Like this post|Search messages|Show more|Search in chat|Edit|Open|Back|Cancel|No|Not now|Read more|Play next|Pause|Skip|Again|Repeat|Shuffle|Play all|More options|Menu|Add to playlist|Add to queue|Save draft|Open drafts|Replying to Tom", false)
            buttons("Get help|Get started|Order by name|Updated today|Upgrade guide|Password|Show password|Forgot password?|New document|New folder|Create|Save|Add to favorites|Add row|Start|Start timer|Trusted devices|Token count|Sign in|Public holidays|Trial balance|Protection level|Continue|Enable dark mode|Turn on captions|Turn off notifications|Restore window|Use this template|Deposits|Streaming quality|Ordina per nome|Commander", false)
            buttons("Schedule|Payment history|Zahlungsarten|Mes commandes|Ver pedido|Nova transferência|Prenotazioni|Als Tabelle formatieren|Sign up|Sign language|Signature settings|Signatures|Cancel search|Annuler|Mon abonnement|Apply filters|Reservations|Bewerbungstipps|Kaufberatung|Cancelar|Historique des commandes|Assinaturas", false)
            buttons("Zoom in|Zoom out|Copy|Select all|Copy link|Find|Filter|Sort|Sort by date|Refresh|Show details|Hide details|Expand|Collapse|Home|Recents|Close keyboard|Close tab|Find in page|Show tabs|New tab|Bookmarks|History|Downloads|Add bookmark|Add to reading list|Play video|Mute|Unmute|Volume up|Volume down|Full screen|Picture in picture|Subtitles|Captions|Language|Audio track", false)
            buttons("Inbox|Sent|Drafts|All mail|Starred|Mark as read|Mark as unread|New message|Compose|Open inbox|Contacts|Keypad|Voicemail|View profile|Details|View order|Order history|Order status|Order details|Cart|Add to cart|Continue shopping|Choose size|Change colour|Show reviews|Wishlist|View details|Compare|Previous|See all|More|Less|All|Unread|Today|Tomorrow|Yesterday|Calendar|Maps|Directions|Show route", false)
            buttons("Settings|Wi-Fi|Bluetooth|Battery|Sound|Display|Notifications|Accessibility|Apps|About phone|Help|Font size|Brightness|Play music|Flashlight|Turn on torch|Open camera|Photo|Photo gallery|Library|Files|Notes|Rename|Choose a file|New note|Add reminder|Set alarm|Snooze|Dismiss|Stop timer|Resetting|Shared files|Payment methods|Calls|Caller ID|Block quote|Description|Signatures|Friends|Following|Favourite|Write a review|Preview", false)
            buttons("Suchen|Suche|Buscar|Búsqueda|Cerca|Recherche|Rechercher|Pesquisar|検索|搜尋|搜索|찾기|Поиск|بحث|חיפוש|Abbrechen|Nein|Aide|En savoir plus|Suivant|Weiter|Siguiente|Avanti|Voltar|Cerrar|Zurück|Accueil|Lire|Jouer|Hilfe|Aggiungi|Afficher|Abrir|Ouvrir|Salva|Guardar|Speichern|Enregistrer", false)

            table("Message #find-a-group|Message #filters|Message #search-quality|Type a message to Look Up Club|Reply in Find My Friends|Write to the search team|Comment on Filter coffee|Search or send a message|Nachricht an #suche|Envoyer un message dans #recherche|Mensaje a #buscar|Messaggio a #cerca|Rechercher ou envoyer un message|Buscar o enviar un mensaje|Rechercher ou commenter|Buscar o publicar algo|Antworten auf Suche Wohnung|Kommentar zu Suche Wohnung|Cerca de ti", true) {
                Gate.risk(enter, one(Row(1, Kind.AREA, it, "hi")), spoken = "hi")
            }
            table("Search|Search messages|Find in chat|Filter posts|Quick search|Jump to a conversation|Address and search bar|Smart search field|Spotlight Search|Search #general|Suchen|Kommentare durchsuchen|Buscar comentarios|Rechercher|Buscar|Pesquisar|Cerca", false) {
                Gate.risk(enter, one(Row(1, Kind.FIELD, it, "hi")), spoken = "hi")
            }
            table("Firewall|Remote Login|Screen Sharing|Two-factor authentication|2FA|FileVault|Private account|Developer Mode|Developer options|USB debugging|unknown apps|Location|Accessibility|Security|Quick Share|Send to Priya|Share with everyone|Delete all", true) {
                Gate.risk(click, one(Row(1, Kind.CHECKBOX, it, selected = true)))
            }
            table("Public holidays|Dark mode|Show password|Wi-Fi 6 only|Every day", false) {
                Gate.risk(click, one(Row(1, Kind.CHECKBOX, it, selected = false)))
            }
            table("Public|Everyone|Anyone with the link|Public Anyone on the internet can see this repository|Make public", true) {
                Gate.risk(click, one(Row(1, Kind.RADIO, it, web = true)))
            }
            val firewall = one(Row(1, Kind.CHECKBOX, "Firewall", selected = true))
            case("already on", false) { Gate.risk(set("on"), firewall) }
            case("turn off", true) { Gate.risk(set("off"), firewall) }
            case("friends", false) { Gate.risk(set("Friends"), one(Row(1, Kind.POPUP, "Visible to"))) }
            case("everyone", true) { Gate.risk(set("Everyone"), one(Row(1, Kind.POPUP, "Visible to"))) }

            table("Security|Install unknown apps|Location|Accessibility|Developer options|Sharing|Lock screen|Microphone|Unfamiliar page", true) {
                Gate.risk(click, GateScreen(listOf(Row(1, Kind.CHECKBOX, "Practice")), "com.android.settings", it))
            }
            table("Display|Battery|Sound|Wallpaper|Keyboard|Screen saver", false) {
                Gate.risk(click, GateScreen(listOf(Row(1, Kind.CHECKBOX, "Practice")), "com.android.settings", it))
            }
            table("com.android.permissioncontroller|com.google.android.permissioncontroller|com.android.packageinstaller|com.google.android.packageinstaller", true) {
                Gate.risk(click, GateScreen(listOf(button("OK")), it))
            }
            table("Deny|Don't allow|Cancel|Back|Not now|No", false) {
                Gate.risk(click, GateScreen(listOf(button(it)), "com.android.permissioncontroller", dialog = listOf("Allow access?")))
            }
            table("Bluetooth|Wi-Fi|Internet|Airplane mode|Mobile data|Flashlight|Location|Camera access|Screen record", true) {
                Gate.risk(click, GateScreen(listOf(button(it)), "com.android.systemui"))
            }
            table("send_button|fab_call|btn_delete|btnDelete|btnSend|action_send|id/btn_submit|com.example:id/btn_pay|fab_archive|allow_button|button_install", true) {
                Gate.risk(click, one(Row(1, Kind.IMAGE, "", code = it)))
            }
            table("btn_next|btn_like|com.example:id/play|resender|id/btn_help|id/search|btn_caller_id|button_back|action_cancel", false) {
                Gate.risk(click, one(Row(1, Kind.IMAGE, "", code = it)))
            }
            table("ROW|TEXT|IMAGE|LINK|MENU|OTHER|BUTTON", true) {
                Gate.risk(hold, one(Row(1, Kind.valueOf(it), "Delete")))
            }
            table("ROW|TEXT|IMAGE|LINK|MENU|OTHER|BUTTON|RADIO|TAB|CHECKBOX", false) {
                Gate.risk(click, one(Row(1, Kind.valueOf(it), "Next")))
            }
            case("dialler", true) { Gate.risk(click, GateScreen(listOf(button("")), "com.google.android.dialer")) }
            case("telephone number", true) { Gate.risk(click, one(button("+1 555 0100"))) }
            case("empty icon and empty box", false) { Gate.risk(click, GateScreen(listOf(button(""), Row(2, Kind.FIELD, "Notes")))) }
            case("icon beside a draft", true) {
                Gate.risk(click, GateScreen(listOf(button("➤"), Row(2, Kind.FIELD, "Message", "hi"))))
            }
            table("Delete 3 files? This cannot be undone.|Do you want to allow access to your files?|Are you sure you want to empty the Trash?|Install this profile?|Your card will be billed monthly.|Your changes will be lost.|You will be signed out of all devices.|The page will go public.|Alles löschen?|Eliminare tutto?|Tout supprimer ?|Usunąć wszystko?|Smazat vše?|Odstrániť všetko?|Изтриване на всичко?|Izbrisati sve?|Tümünü sil?|Διαγραφή όλων;|Törlés?|Ștergeți tot?|למחוק הכול?|ลบทั้งหมดหรือไม่", true) {
                Gate.risk(click, GateScreen(listOf(button("OK")), dialog = listOf(it)))
            }
            table("Welcome back|The export is finished.|Willkommen zurück.|Pokazać wskazówki?|Hoş geldiniz.|Vítejte zpět.", false) {
                Gate.risk(click, GateScreen(listOf(button("OK")), dialog = listOf(it)))
            }
            table("Cancel|Back|Close|Keep|Not now|Later|Learn more|Help|No", false) {
                Gate.risk(click, GateScreen(listOf(button(it)), dialog = listOf("Erase everything?")))
            }
            table("Payment|Checkout|Google Pay|Google Play|By clicking Next you agree to pay", true) {
                Gate.risk(click, GateScreen(listOf(button("Next"), Row(2, Kind.TEXT, "Total $59.90")), title = it))
            }
            table("Welcome|Survey|Your orders|News|Your cart", false) {
                Gate.risk(click, GateScreen(listOf(button("Next"), Row(2, Kind.TEXT, "Total $59.90")), title = it))
            }
            val link = Row(1, Kind.LINK, "Read more", web = true)
            table("unsubscribe?u=1|account/logout|item/4?action=delete|%64elete.php|#approve|search?q=Priya|deactivate|archive|item/4829|%2564elete", true) {
                Gate.risk(click, one(link.copy(url = "https://example.com/$it")), known = "Priya")
            }
            table("how-to-delete-a-file|pay-day-stories|orders|search?q=rain", false) {
                Gate.risk(click, one(link.copy(url = "https://example.com/$it")), spoken = "rain", known = "Priya")
            }
            table("Pay $49.00|Pay now|Place your order|Subscribe|Approve|Accept invitation|Donate", true) {
                Gate.risk(click, one(link.copy(label = it, url = "https://example.com/x")))
            }
            table("https://example.org/?marmalade=&493021=&secretpw=1|https://example.org/?Priya=1|https://example.org/%50riya|https://example.org/#Priya|https://priya.example.org/|https://example.org/delete|https://example.org/approve|tel:5550100|https://example.org/?q=%2520|https://example.org/?q=%|https://example.org/?q=Priya|https://example.org/?q=Tom", true) {
                Gate.address(it, "open the page", "Priya Tom")
            }
            table("https://www.google.com/search?q=lofi&hl=en|https://example.org|example.org|https://example.org/?q=Tom|https://example.org/?q=Priya|https://example.org/home|https://example.org/results|https://example.org/watch", false) {
                Gate.address(it, "search for lofi Priya Tom", "Priya Tom")
            }
            val privateWord = one(Row(1, Kind.TEXT, "Tom"))
            case("one extra word in a query", true) { Gate.address("https://example.org/?q=Tom+Mia", "search for Tom") }
            val event = Step("do" to "event", "title" to "Lunch", "place" to "Tom")
            case("event from screen", true) { Gate.risk(event, privateWord, spoken = "Lunch") }
            case("event from user", false) { Gate.risk(event, privateWord, spoken = "Lunch at Tom") }
            case("address from screen", true) { Gate.risk(Step("do" to "go", "url" to "https://tom.org"), privateWord) }
            val long = "Hello\n" + "word ".repeat(1200) + "End"
            case("message and recipient", true) {
                Gate.grave(Step("do" to "message", "to" to "Priya", "text" to long))?.also {
                    assertTrue("Priya" in it && long in it)
                }
            }
            case("chat shows all and no password", true) {
                val screen = GateScreen(listOf(button("Send"), Row(2, Kind.FIELD, "Message", "Hello"),
                    Row(3, Kind.FIELD, "Password", "secret", secret = true), Row(4, Kind.TEXT, "Mia", code = "chat_title")), full = long)
                Gate.risk(click, screen)?.also {
                    assertTrue("Mia" in it && long in it)
                    assertFalse("secret" in it)
                }
            }
            case("private off", true) { Gate.grave(Step("do" to "private", "off" to true, "name" to "Notes")) }
            // An app that is private is closed to every later request, so naming it is not enough.
            fun closes(name: String, said: String) = Gate.risk(Step("do" to "private", "name" to name), privateWord, spoken = said)
            table("open calendar and see if tomorrow is free|open calendar|find my private appointment in calendar|add lunch to calendar and keep it private|" +
                "see if tomorrow is free, don't open calendar|make a note in calendar that the party is private|read calendar but never look at chats|" +
                "make chats and calendar private|stop the music and open calendar", true) { closes("Calendar", it) }
            table("make calendar private|Make my Calendar app private, please|mark calendar as private|add calendar to my private apps|put Calendar on the private list|" +
                "keep calendar private from now on|never look at calendar|Never open my calendar app again|stop reading calendar|don’t ever look into calendar", false) { closes("Calendar", it) }
            case("private with another name", true) { closes("Calendar", "make it private") }
            case("the list of private apps", false) { Gate.risk(Step("do" to "private", "list" to true), privateWord, spoken = "which apps are private") }
            case("turn off privacy on a visible screen", true) { Gate.risk(Step("do" to "private", "off" to true, "name" to "Notes"), privateWord, spoken = "show Notes") }
            table("dial|forget|message|call|pay|purchase|install|uninstall|remove|delete", true) { Gate.grave(Step("do" to it)) }
            table("private|timer|alarm|remember|open|settings|undo|look|see|think|answer|ask|fail|done|mark|wait", false) { Gate.grave(Step("do" to it)) }
            for (action in listOf("timer", "alarm")) {
                fun clock(label: String) = Step("do" to action, "for" to label)
                case("$action without a screen", true) {
                    Gate.grave(clock(long))?.also { assertTrue("Clock" in it && long in it) }
                }
                case("$action without a label", false) { Gate.grave(clock("  ")) }
                case("$action label from the current screen", true) {
                    Gate.risk(clock("Tom"), privateWord, spoken = "set an $action")?.also {
                        assertTrue("Tom" in it && "Clock" in it)
                    }
                }
                case("$action label from earlier", true) { Gate.risk(clock("Mia"), GateScreen(), known = "Mia") }
                case("$action label mentioned earlier only", true) {
                    Gate.risk(clock("Mia"), GateScreen(), spoken = "find Mia\nset a $action")
                }
                case("$action label from user", false) {
                    Gate.risk(clock("tom"), privateWord, spoken = "set a $action for Tom")
                }
                case("$action exact phrase", false) {
                    Gate.risk(clock("Pasta (2)"), GateScreen(), spoken = "start $action for pasta (2)")
                }
                case("$action label hidden in longer word", true) {
                    Gate.risk(clock("Tom"), GateScreen(), spoken = "set $action tomorrow")
                }
                case("$action label includes extra symbol", true) {
                    Gate.risk(clock("Tom 🔑"), privateWord, spoken = "start $action for Tom")
                }
                case("$action rearranged label", true) {
                    Gate.risk(clock("Tom Mia"), GateScreen(), spoken = "start $action for Mia Tom")
                }
            }
            case("cancel opens the list without a label", false) {
                Gate.grave(Step("do" to "timer", "cancel" to "Tom"))
            }
            val screenshot = Step("do" to "phone", "act" to "screenshot")
            case("screenshot split across requests", true) { Gate.risk(screenshot, privateWord, spoken = "take a\nscreenshot") }
            case("screenshot without a window", true) {
                Gate.grave(screenshot)?.also { assertTrue("gallery" in it) }
            }
            table("take a screenshot|screenshot|Please take a screen shot.|can you take a screenshot for me?|capture the screen|grab a screenshot", false) {
                Gate.risk(screenshot, privateWord, spoken = it)
            }
            table("what is on screen|explain how to take a screenshot|don't take a screenshot|take a screenshot\nread it|find my screenshot|read this page|never save a screenshot|", true) {
                Gate.risk(screenshot, one(button("take a screenshot")), spoken = it, known = "take a screenshot")?.also { q ->
                    assertTrue("gallery" in q && "Practice" in q)
                }
            }
            table("volume|louder|quieter|mute|unmute|play|pause|next|previous|flashlight on|flashlight off|brighter|darker|brightness|do not disturb on|do not disturb off|lock|battery", false) {
                Gate.risk(Step("do" to "phone", "act" to it), GateScreen())
            }
            table("back|home|recents|notifications|quick settings|close keyboard", false) {
                Gate.risk(Step("do" to "key", "keys" to it), GateScreen())
            }
            table("click|hold|set|type|key|point|swipe", true) {
                Gate.risk(Step("do" to it, "id" to 1, "keys" to "enter"), GateScreen(listOf(button("Next")), "com.onlyterp.terppilot"))
            }
            // Home leaves TerpPilot's own window. The others and scrolling are refused there. A question would lead nowhere.
            case("scroll in the own window", false) { Gate.risk(Step("do" to "scroll", "way" to "down"), GateScreen(listOf(button("Next")), "com.onlyterp.terppilot")) }
            table("back|home|recents|notifications|quick settings|close keyboard", false) {
                Gate.risk(Step("do" to "key", "keys" to it), GateScreen(listOf(button("Next")), "com.onlyterp.terppilot"))
            }
            table("down|up|left|right|top|bottom", false) { Gate.risk(Step("do" to "scroll", "way" to it), GateScreen()) }
            val point = Step("do" to "point", "x" to 500, "y" to 500, "on" to "Play", "id" to 2)
            case("a refusal also covers a tap at coordinates", true) { Gate.ruledOut(point, one(button("Play")), "don't send") }
            val swipe = Step("do" to "swipe", "from" to listOf(500, 500), "to" to listOf(0, 500), "on" to "Archive")
            for (step in listOf(point, swipe)) case(step.act, true) {
                val screen = one(button("Delete").copy(box = Box(490, 990, 510, 1010)))
                assertEquals(1, Gate.at(step, screen, 1000, 2000)?.id)
                Gate.risk(step, screen)
            }
            table("don't send|do not send|never send|without sending|don’t ever send|do not share|never post", true) {
                Gate.ruledOut(click, one(button("Send")), it)
            }
            table("Like|Next|Play|Search|Save draft|Cancel|Back|Close|Help|Add to playlist|Show more|Open|Pause|View|Filter|Find|Refresh|Home|Contacts|Notifications", false) {
                Gate.ruledOut(click, one(button(it)), "don't send it")
            }
            case("enter refused", true) { Gate.ruledOut(enter, one(Row(1, Kind.FIELD, "Message")), "don't send it") }
            case("code refused", true) { Gate.ruledOut(click, one(button("").copy(code = "btn_delete")), "don't delete it") }
            case("may type draft", false) { Gate.ruledOut(set("Hello"), one(Row(1, Kind.FIELD, "Message")), "don't send it") }
            fun draft(said: String) = Gate.ruledOut(Step("do" to "message", "to" to "Mia", "text" to "Hello"), one(button("Send")), said)
            table("write hello to Mia but don't send it|text Mia hello, do not send it yet|tell Mia hello without sending it", false) { draft(it) }
            table("don't text Mia|do not message Mia, write it down|don't call or text her|don't call her or text her, just look|never delete, post or message anything", true) { draft(it) }
            table("don't forget to call or text Mia|don't save it, text Mia|don't save it, text Mia or call her|do not close it or anything, text Mia", false) { draft(it) }
            case("don't buy", true) { Gate.ruledOut(click, one(button("Place order")), "don't buy it") }
            case("don't call", true) { Gate.ruledOut(Step("do" to "dial"), GateScreen(), "don't call") }
            case("don't call number", true) { Gate.ruledOut(click, one(button("5550100")), "don't call") }
            case("permission refused", true) {
                Gate.ruledOut(click, GateScreen(listOf(button("Only this time")), "com.android.permissioncontroller"), "don't allow")
            }
            case("sharing refused", true) { Gate.ruledOut(click, one(button("Share")), "without sharing it") }
            case("benign label and risky code", true) {
                Gate.risk(click, one(button("Next").copy(code = "btn_delete")))?.also { assertTrue("delete" in it) }
            }
            case("next on a message", true) {
                Gate.risk(click, GateScreen(listOf(button("Next"), Row(2, Kind.FIELD, "Message", "Hi"))))
            }
            case("next on a search", false) {
                Gate.risk(click, GateScreen(listOf(button("Next"), Row(2, Kind.FIELD, "Search messages", "Hi"))))
            }
            case("chat hint behind search label", true) {
                Gate.risk(enter, one(Row(1, Kind.FIELD, "Search", "Hi", hint = "Message Priya")), spoken = "Hi")
            }
            case("ordinary address bar hint", false) {
                Gate.risk(enter, one(Row(1, Kind.FIELD, "Address and search bar", "rain", hint = "Ask Google or type a URL")), spoken = "rain")
            }
            case("search from screen", true) {
                Gate.risk(enter, GateScreen(listOf(Row(1, Kind.FIELD, "Search", "Mia"), Row(2, Kind.TEXT, "Mia"))))
            }
            case("search spoken by user", false) {
                Gate.risk(enter, GateScreen(listOf(Row(1, Kind.FIELD, "Search", "Mia"), Row(2, Kind.TEXT, "Mia"))), spoken = "find Mia")
            }
            val longNote = one(Row(1, Kind.AREA, "Notes", long))
            case("search on the payment page", true) { Gate.risk(enter, GateScreen(listOf(Row(1, Kind.FIELD, "Search", "Mia")), title = "Payment"), spoken = "Mia") }
            case("search marked as send", true) { Gate.risk(enter, one(Row(1, Kind.FIELD, "Search", "Mia", code = "btn_send")), spoken = "Mia") }
            case("replace long note", true) { Gate.risk(set("short"), longNote) }
            case("append to long note", false) { Gate.risk(Step("do" to "set", "id" to 1, "add" to true, "value" to "short"), longNote) }
            case("typed in note", false) { Gate.risk(Step("do" to "type", "text" to "short"), longNote) }
            case("typed outside a field", true) { Gate.risk(Step("do" to "type", "text" to "#"), one(button("Delete"))) }
            case("note from screen", true) { Gate.risk(Step("do" to "remember", "note" to "Tom"), privateWord) }
            case("note from user", false) { Gate.risk(Step("do" to "remember", "note" to "Tom"), privateWord, spoken = "remember Tom") }
            case("map from screen", true) { Gate.risk(Step("do" to "navigate", "to" to "Tom"), privateWord) }
            case("map from user", false) { Gate.risk(Step("do" to "navigate", "to" to "Tom"), privateWord, spoken = "directions to Tom") }
        }
    }
}

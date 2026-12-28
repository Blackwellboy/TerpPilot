package terp.core

import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.job
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ShadeTest {
    private val store = MemoryStore()
    private val closed = Closed(store)
    private val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
        key = 2
        title = "Notification shade"
    }
    private val phone = FakePhone().apply {
        installed = listOf(AppInfo("Messages", "example.sms"), AppInfo("Weather", "example.weather"))
        onKey = { if (it == PhoneKey.NOTIFICATIONS) front = panel }
    }

    init {
        panel.onKey = { if (it == PhoneKey.BACK) phone.front = phone }
    }

    private val pilot = Pilot(phone, phone, { error("No planner") }, { error("No thinker") }, { false },
        { check(it !is Event.Said) }, closed = closed)

    private fun request(goal: String = "Read my notifications"): Outcome = runBlocking {
        val answer = pilot.run(goal)
        assertTrue(answer.toString(), answer.localOnly)
        assertEquals(answer.status == Status.ANSWER, answer.speakHere)
        assertEquals(answer.say, answer.english)
        assertEquals("", answer.aloud)
        assertFalse(answer.usedModel)
        assertTrue(answer.steps.isEmpty())
        answer
    }

    @Test fun `only a direct request opens the shade`() = runBlocking {
        for (other in listOf("Open notifications", "Don't read my notifications", "Remind me to read my notifications",
            "What did you say?", "What did I write?", "What did you just say?", "What did we send?",
            "Read my notifications and reply", "Write Priya a message", "Clear notifications", "Any news?")) {
            assertNull(other, Shade.answer(other, phone, closed))
        }
        assertTrue(phone.did.isEmpty())
        assertEquals(0, phone.reads)
    }

    @Test fun `a locked phone or a missing privacy list never opens the shade`() {
        phone.locked = true
        assertEquals("Unlock the phone first.", request().say)
        phone.locked = false
        assertEquals(Status.FAIL, runBlocking { Shade.answer("Any new messages?", phone, null) }?.status)
        store.write("closed", "{")
        assertEquals(Status.FAIL, request().status)
        assertTrue(phone.did.isEmpty())
        assertEquals(0, panel.reads)
    }

    @Test fun `a private window and the assistant's own window stay untouched`() {
        phone.closed = "Private"
        assertEquals(Status.FAIL, request().status)
        phone.closed = null
        phone.pack = "com.onlyterp.terppilot"
        assertEquals(Status.FAIL, request().status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a partial tree is not evidence of an empty shade`() {
        panel.partial = true
        panel.rows = cards(card("Messages", "now", "Priya", "Hidden"))
        assertEquals("I could not read the notifications.", request().say)
        assertEquals(listOf("key back"), panel.did)
    }

    @Test fun `a read error never quotes the exception and still closes the shade`() {
        panel.onRead = { throw Trouble("Private words") }
        val result = request()
        assertEquals(Status.FAIL, result.status)
        assertFalse("Private" in result.say)
        assertEquals(listOf("key back"), panel.did)
    }

    @Test fun `locking during the read suppresses both the answer and Back`() {
        panel.rows = cards(card("Messages", "now", "Priya", "Hidden"))
        panel.onRead = { phone.locked = true }
        assertEquals(Status.FAIL, request().status)
        assertTrue(panel.did.isEmpty())
    }

    @Test fun `Back never lands in a replacement window`() {
        val other = FakePhone()
        panel.onRead = { phone.front = other }
        assertEquals(Status.FAIL, request().status)
        assertTrue(panel.did.isEmpty())
        assertTrue(other.did.isEmpty())
    }

    @Test fun `cannot confuse a permission dialog with notifications`() {
        panel.title = "Permission request"
        panel.rows = cards(card("Messages", "now", "Priya", "Hidden"))
        assertEquals(Status.FAIL, request().status)
        assertEquals(0, panel.reads)
        assertTrue(panel.did.isEmpty())
    }

    private fun card(app: String, time: String, sender: String, text: String) =
        listOfNotNull(
            Row(1, Kind.TEXT, app, code = "app_name_text"),
            time.takeIf { it.isNotEmpty() }?.let { Row(2, Kind.TEXT, it, code = "time") },
            Row(3, Kind.TEXT, sender, code = "title"),
            Row(4, Kind.TEXT, text, code = "text"),
        )

    private fun cards(vararg items: List<Row>) = items.flatMap { it }

    @Test fun `protected and web rows cannot supply a notification`() {
        phone.front = panel
        val folded = Row(1, Kind.ROW, "Messages, •, now, Priya, Lunch", code = "expandableNotificationRow", holds = true)
        panel.rows = cards(
            listOf(folded.copy(secret = true), folded.copy(web = true)),
            card("Messages", "now", "Tom", "At the park").map { it.copy(web = true) },
            card("Messages", "1m", "Mia", "Hello"),
        )
        assertEquals("Mia on Messages. Hello.", request().say)
    }

    @Test fun `read recent notices without activating either or reading their actions`() {
        panel.rows = cards(
            card("Weather", "2h", "Forecast", "Rain"),
            card("Messages", "12m", "Tom", "Leaving now"),
            listOf(Row(2, Kind.BUTTON, "Reply"), Row(3, Kind.BUTTON, "Clear all")),
            card("Messages", "now", "Mia", "I am here. Are you coming?"),
        )
        assertEquals("Mia on Messages. I am here. Tom on Messages. Leaving now. Forecast on Weather. Rain.", request().say)
        assertEquals(listOf("key notifications"), phone.did)
        assertEquals(listOf("key back"), panel.did)
        assertEquals(0, phone.pictures + panel.pictures)
    }

    @Test fun `check the sender and not mentions in the body`() {
        panel.rows = cards(
            card("Messages", "now", "Tom", "Priya called"),
            card("Messages", "1m", "Mia", "Lunch"),
            card("Messages", "1h", "Priya", "At the park"),
        )
        assertEquals("Priya on Messages. At the park.", request("What did Priya write?").say)
        assertEquals("Mia on Messages. Lunch.", request("what did Mia write?").say)
    }

    @Test fun `messages exclude unrelated app updates`() {
        panel.rows = cards(card("Weather", "now", "Forecast", "Rain"), card("Messages", "3m", "Priya", "Hello"))
        assertEquals("Priya on Messages. Hello.", request("Any new messages?").say)
        assertTrue("Rain" in request().say)
    }

    @Test fun `resolve a private app by name or package and skip ambiguous and unidentified apps`() {
        closed.add(Closed.Shut("Hidden", "example.weather"))
        closed.add(Closed.Shut("Chat"))
        phone.installed += listOf(
            AppInfo("Chat", "example.chat"), AppInfo("Work", "example.one"), AppInfo("Work", "example.two"),
            AppInfo("Calendar", "com.x8bit.bitwarden"),
        )
        panel.rows = listOf("Weather", "Chat", "Work", "Unknown", "Calendar").flatMap {
            card(it, "now", "Priya", "Private")
        } + card("Messages", "1m", "Tom", "Hello")
        assertEquals("Tom on Messages. Hello. 2 from private apps.", request().say)
        assertEquals("I see no matching messages.", request("what did Priya write?").say)
    }

    @Test fun `mask codes before clipping including codes split from the label`() {
        panel.rows = cards(
            card("Messages", "now", "Priya", "Your code is 123456"),
            card("Messages", "1m", "Verification code", "456 789"),
        )
        val reply = request().say
        assertFalse(reply.any(Char::isDigit))
        assertTrue("hidden code" in reply)
        assertFalse(containsSecret(reply))
        panel.rows = cards(card("Messages", "now", "Priya", "Meet at 10"))
        assertTrue("10" in request().say)
    }

    @Test fun `system notices, the assistant's notices and protected fields are not messages`() {
        phone.installed += listOf(AppInfo("Android System", "android"), AppInfo("System UI", "com.android.systemui"))
        phone.installed += AppInfo("TerpPilot", "com.onlyterp.terppilot")
        panel.rows = cards(
            card("TerpPilot", "now", "Listening", "Stop"),
            card("Android System", "now", "Silent", "USB connected"),
            card("System UI", "now", "Screenshot", "Saved"),
            card("Messages", "now", "Tom", "Hidden").map { it.copy(secret = true) },
            card("Messages", "1m", "Mia", "Hello"),
        )
        assertEquals("Mia on Messages. Hello.", request().say)
    }

    @Test fun `a private list can also cover System UI`() {
        closed.add(Closed.Shut("System UI", "com.android.systemui"))
        assertEquals(Status.FAIL, request().status)
        assertTrue(phone.did.isEmpty())
        assertEquals(0, panel.reads)
    }

    @Test fun `a sign in code with letters never survives masking`() {
        panel.rows = card("Messages", "now", "Priya", "Your login code is A1B2C3")
        val answer = request().say
        assertFalse("A1B2C3" in answer)
        panel.rows = card("Messages", "now", "Login code", "A1B2C3")
        assertFalse("A1B2C3" in request().say)
    }

    @Test fun `localized sign in cues hide mixed codes but leave an ordinary message alone`() {
        panel.rows = cards(
            card("Messages", "now", "Priya", "Código de verificación: A1B2C3"),
            card("Messages", "1m", "Mia", "Hasta mañana"),
        )
        val answer = request().say
        assertFalse("A1B2C3" in answer)
        assertTrue("Hasta mañana" in answer)
    }

    @Test fun `localized cues can span the title and body or precede a separate code`() {
        panel.rows = cards(
            card("Messages", "now", "Código de", "verificación: A1B2C3"),
            card("Messages", "1m", "Bestätigungscode", "X9Y8Z7"),
        )
        val answer = request().say
        assertFalse("A1B2C3" in answer)
        assertFalse("X9Y8Z7" in answer)
        assertTrue("hidden code" in answer)
    }

    @Test fun `a privacy change while closing the shade cancels the answer`() {
        panel.rows = card("Messages", "now", "Priya", "Hello")
        panel.onKey = {
            this@ShadeTest.closed.add(Closed.Shut("Messages", "example.sms"))
            phone.front = phone
        }
        assertEquals(Status.FAIL, request().status)
    }

    @Test fun `a different system panel under the same window id never gets Back`() {
        panel.rows = card("Messages", "now", "Priya", "Hello")
        panel.onRead = { title = "Permission request" }
        assertEquals(Status.FAIL, request().status)
        assertTrue(panel.did.isEmpty())
    }

    @Test fun `a blank replacement with the same key needs fresh shade controls before Back`() {
        panel.title = ""
        panel.rows = listOf(Row(1, Kind.OTHER, "", code = "notification_stack_scroller")) +
            card("Messages", "", "Priya", "Hello")
        val replacement = FakePhone(panel.rows, panel.app, panel.pack).apply {
            title = panel.title
            key = panel.key
            onRead = { rows = listOf(Row(1, Kind.BUTTON, "Allow")) }
            onKey = { phone.front = phone }
        }
        panel.onRead = { phone.front = replacement }
        assertEquals(Status.FAIL, request().status)
        assertTrue(replacement.did.isEmpty())
        assertEquals(1, replacement.reads)
    }

    @Test fun `the fresh shade check also rejects a new key or a lock`() {
        panel.title = ""
        panel.rows = listOf(Row(1, Kind.OTHER, "", code = "notification_stack_scroller")) +
            card("Messages", "", "Priya", "Hello")
        panel.onRead = { if (reads == 2) key++ }
        assertEquals(Status.FAIL, request().status)
        assertTrue(panel.did.isEmpty())
        phone.front = phone
        panel.onRead = { if (reads == 4) phone.locked = true }
        assertEquals(Status.FAIL, request().status)
        assertTrue(panel.did.isEmpty())
        assertEquals(4, panel.reads)
    }

    @Test fun `stop during opening only backs out of a freshly verified blank shade`() = runBlocking {
        for (keepShade in listOf(true, false)) {
            phone.front = phone
            panel.title = ""
            panel.rows = if (keepShade) listOf(Row(1, Kind.OTHER, "", code = "notification_stack_scroller"))
                else listOf(Row(1, Kind.BUTTON, "Allow"))
            val presses = panel.did.size
            val task = launch {
                val job = currentCoroutineContext().job
                phone.onKey = {
                    if (it == PhoneKey.NOTIFICATIONS) {
                        front = panel
                        job.cancel()
                    }
                }
                Shade.answer("Read my notifications", phone, closed)
            }
            task.join()
            assertTrue(task.isCancelled)
            assertEquals(if (keepShade) listOf("key back") else emptyList<String>(), panel.did.drop(presses))
            assertSame(if (keepShade) phone else panel, phone.front)
        }
    }

    @Test fun `the Android 11 shade may have neither title nor timestamps`() {
        panel.title = ""
        panel.rows = listOf(Row(1, Kind.BUTTON, "Notifications", code = "header_label")) +
            card("Messages", "", "Priya", "Meet at nine") + card("Messages", "", "Tom", "Hello")
        assertEquals("Priya on Messages. Meet at nine. Tom on Messages. Hello.", request().say)
        assertEquals(listOf("key back"), panel.did)
    }

    @Test fun `the Android 16 shade folds a card and may omit its source`() {
        panel.title = ""
        val card = Row(1, Kind.ROW, "Messages, •, now, Mia, At the park", code = "expandableNotificationRow", holds = true)
        panel.rows = listOf(
            Row(2, Kind.OTHER, "", code = "notification_stack_scroller"),
            card.copy(label = "Priya, •, now, Meet at nine"),
            card.copy(code = ""),
            card,
        )
        assertEquals("Mia on Messages. At the park.", request().say)
        assertEquals("I see no matching messages.", request("What did Priya write?").say)
        closed.add(Closed.Shut("Messages"))
        assertEquals("1 from a private app.", request().say)
    }

    @Test fun `a blank or unfamiliar tree is a failure`() {
        panel.rows = listOf(Row(1, Kind.TEXT, "Priya"), Row(2, Kind.BUTTON, "Clear all"))
        assertEquals(Status.FAIL, request().status)
        panel.rows = emptyList()
        assertEquals(Status.FAIL, request().status)
    }

    @Test fun `already open panel stays open even with quick settings and silent groups`() {
        phone.front = panel
        panel.title = "Notification panel"
        phone.installed = listOf(AppInfo("Messages", "com.samsung.android.messaging"))
        panel.rows = listOf(Row(1, Kind.BUTTON, "Wi-Fi"), Row(2, Kind.ROW, "2 notifications", code = "group_summary")) +
            card("Messages", "30m", "Tom", "Ready") + Row(3, Kind.TEXT, "Silent notifications") +
            card("Messages", "2m", "Priya", "Outside") + Row(4, Kind.BUTTON, "Clear all")
        assertEquals("Priya on Messages. Outside. Tom on Messages. Ready.", request("What did I miss?").say)
        assertTrue(phone.did.isEmpty() && panel.did.isEmpty())
        panel.title = "Quick settings"
        assertEquals(Status.FAIL, request().status)
        assertTrue(panel.did.isEmpty())
    }

    @Test fun `five newest and two more with the private count separate`() {
        closed.add(Closed.Shut("Weather"))
        panel.rows = (7 downTo 1).flatMap { card("Messages", "${it}m", "Mia", "Note $it") } + card("Weather", "now", "Secret", "Details")
        assertEquals("Mia on Messages. Note 1. Mia on Messages. Note 2. Mia on Messages. Note 3. " +
            "Mia on Messages. Note 4. Mia on Messages. Note 5. And 2 more. 1 from a private app.", request().say)
    }

    @Test fun `a hidden preview hides sender and any adjacent private text`() {
        panel.rows = cards(card("Messages", "now", "Priya", "Content hidden"), card("Messages", "2m", "Preview hidden", "Private words"),
            card("Messages", "3m", "Mia", "Unlock to view"))
        assertEquals("One notification with hidden text. One notification with hidden text. One notification with hidden text.", request().say)
        panel.rows = card("Messages", "now", "Priya", "Secret").map { it.copy(secret = it.code == "text") } +
            card("Messages", "1 minute ago", "Tom", "Ready")
        assertEquals("Tom on Messages. Ready.", request().say)
    }

    @Test fun `never expose bank or standalone codes even with invisible marks or digits in another script`() {
        panel.rows = cards(card("Messages", "now", "Bank", "Use REDFOX"), card("Messages", "1m", "Tom", "A1B2C3"),
            card("Messages", "2m", "Priya", "１２３４５６"), card("Messages", "3m", "Mia", "12\u200B34-56"))
        assertEquals(List(4) { "One hidden code." }.joinToString(" "), request().say)
    }

    @Test fun `a password manager is excluded even with an innocent label`() {
        phone.installed += AppInfo("Calendar", "com.samsung.android.samsungpass")
        panel.rows = card("Calendar", "now", "Priya", "Confidential")
        assertEquals("I see no notifications I can read.", request().say)
    }

    @Test fun `only a verified return to the original window releases the answer`() {
        panel.rows = card("Messages", "now", "Mia", "Private words")
        panel.onKey = { phone.front = FakePhone().apply { key = 44 } }
        assertEquals("I could not read the notifications.", request().say)
        assertEquals(listOf("key back"), panel.did)
    }

    @Test fun `a lock while closing the shade discards the answer`() {
        panel.rows = card("Messages", "now", "Mia", "Private words")
        panel.onKey = { phone.locked = true }
        assertEquals("Unlock the phone first.", request().say)
    }

    @Test fun `no notifications and no matching messages have different answers`() {
        panel.rows = listOf(Row(1, Kind.TEXT, "No notifications", code = "no_notifications"))
        assertEquals("I see no notifications I can read.", request().say)
        assertEquals("I see no matching messages.", request("Any new messages?").say)
    }

    @Test fun `a correction during a read cannot send the shade to a planner`() = runBlocking {
        panel.onRead = { assertTrue(pilot.hear("also check the weather")) }
        panel.rows = card("Messages", "now", "Mia", "Private words")
        val result = pilot.run("Read my notifications")
        assertEquals(Status.ANSWER, result.status)
        assertTrue(result.localOnly)
        assertFalse(result.speakHere)
        assertEquals(result.say, result.english)
        assertTrue("Private words" in result.say)
        assertFalse("Private words" in pilot.englishSay)
    }

    @Test fun `a local answer keeps the English ending and renders the chosen language`() = runBlocking {
        phone.front = panel
        panel.rows = card("Messages", "now", "Mia", "Hello")
        val result = Pilot(phone, phone, { null }, { null }, { false }, says = { "shown ${it.key.name}" }, closed = closed).run("Read my notifications")
        assertEquals("shown SHADE_PREVIEW", result.say)
        assertEquals("Mia on Messages. Hello.", result.english)
    }

    @Test fun `whole requests in all menu languages`() {
        phone.front = panel
        panel.rows = card("Weather", "now", "Forecast", "Rain")
        val phrases = listOf("Lies mir meine Benachrichtigungen vor", "Lee mis notificaciones", "Lis mes notifications", "Leia as minhas notificações",
            "Leggi le mie notifiche", "Lees mijn meldingen voor", "Läs upp mina aviseringar", "Læs mine notifikationer op", "Les opp mine varsler",
            "Przeczytaj moje powiadomienia", "Bildirimlerimi oku", "Прочитай мои уведомления", "Прочитай мої сповіщення", "Đọc thông báo của tôi",
            "通知を読んで。", "알림 읽어 줘", "读我的通知", "اقرأ إشعاراتي", "मेरी सूचनाएं पढ़ो।", "Baca notifikasi saya")
        for (phrase in phrases) assertEquals(phrase, "Forecast on Weather. Rain.", request(phrase).say)
        for (phrase in listOf("¿Qué me perdí?", "Was habe ich verpasst?", "Qu’est-ce que j’ai raté ?", "我错过了什么？"))
            assertEquals(phrase, "Forecast on Weather. Rain.", request(phrase).say)
        val messages = listOf("Neue Nachrichten?", "¿Hay mensajes nuevos?", "De nouveaux messages ?", "Novas mensagens?", "Nuovi messaggi?",
            "Nieuwe berichten?", "Nya meddelanden?", "Nye beskeder?", "Nye meldinger?", "Nowe wiadomości?", "Yeni mesaj var mı?",
            "Есть новые сообщения?", "Є нові повідомлення?", "Có tin nhắn mới không?", "新しいメッセージはある？", "새 메시지 있어?", "有新消息吗？",
            "هل هناك رسائل جديدة؟", "नए संदेश हैं?", "Ada pesan baru?")
        for (phrase in messages) assertEquals(phrase, "I see no matching messages.", request(phrase).say)
    }

    private fun framed(id: Int, label: String, top: Int) = Row(id, Kind.ROW, label, code = "expandableNotificationRow", holds = true, box = Box(40, top, 1040, top + 200))
    private fun inside(id: Int, label: String, top: Int) = Row(id, Kind.BUTTON, label, code = "action0", box = Box(180, top + 120, 400, top + 180))

    /** What a brain is told about the open panel, and whether it got a picture of it. */
    private fun told(rows: List<Row>): Pair<String, Boolean> = runBlocking {
        val asked = mutableListOf<String>()
        var pictured = false
        val brain = object : Brain {
            override val name = "Prepared"
            override val sees = true
            override val room = 9000
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                asked += text
                pictured = pictured || picture != null
                return (if (asked.size == 1) """{"do":"see"}""" else """{"do":"fail","say":"I could not do that."}""").also(onText)
            }
            override fun fresh() {}
        }
        panel.rows = rows.mapIndexed { i, row -> row.copy(id = i + 1) }
        panel.photo = byteArrayOf(1)
        phone.front = panel
        Pilot(phone, phone, { brain }, { null }, { false }, closed = closed).run("Look at the picture and tidy up what stands there")
        assertTrue(asked.isNotEmpty())
        asked.joinToString("\n") to pictured
    }

    @Test fun `a brain never gets the notification of a private app`() {
        phone.installed = listOf(AppInfo("Messages", "example.sms"), AppInfo("Chase", "com.chase.mobile"), AppInfo("Clock", "example.clock"))
        val rows = listOf(framed(1, "Chase, •, 2m, Payment due, You owe 912 dollars", 100), inside(2, "Pay it now", 100),
            framed(3, "Clock, 04:59, Tea", 400), inside(4, "Add 1 min", 400),
            framed(5, "Messages, •, now, Mia, At the park", 700), inside(6, "Reply", 700),
            Row(7, Kind.BUTTON, "Clear all", code = "btn_clear_all", box = Box(800, 1000, 1000, 1080)))
        val (open, seen) = told(rows)
        for (word in listOf("912", "Pay it now", "Add 1 min", "At the park", "Clear all")) assertTrue(word, word in open)
        assertTrue(seen)
        assertFalse("left out" in open)

        closed.add(Closed.Shut("Chase", "com.chase.mobile"))
        val (veiled, picture) = told(rows)
        for (word in listOf("912", "Payment due", "Pay it now", "Chase")) assertFalse(word, word in veiled)
        for (word in listOf("Tea", "Add 1 min", "At the park", "Reply", "Clear all")) assertTrue(word, word in veiled)
        assertTrue(veiled, "which app they are from: 1." in veiled)
        assertFalse("no picture either", picture)
    }

    @Test fun `with private apps a card that doesn't say whose it is stays away too`() {
        phone.installed = listOf(AppInfo("Messages", "example.sms"), AppInfo("Chase", "com.chase.mobile"))
        val rows = listOf(framed(1, "Payment due, •, 2m, You owe 912 dollars", 100), framed(2, "Payment due, You owe 913 dollars", 400),
            // A card that can't be tapped has no row of its own, only its words.
            Row(3, Kind.TEXT, "Payment due", code = "title"), Row(4, Kind.TEXT, "You owe 914 dollars", code = "message_text"),
            framed(5, "Messages, •, now, Mia, At the park", 900), Row(6, Kind.TEXT, "Wi-Fi", code = "tile_label"))
        assertTrue(listOf("912", "913", "914", "park", "Wi-Fi").all { it in told(rows).first })
        closed.add(Closed.Shut("Chase", "com.chase.mobile"))
        val (veiled, picture) = told(rows)
        for (word in listOf("912", "913", "914", "Payment")) assertFalse(word, word in veiled)
        for (word in listOf("At the park", "Wi-Fi", "which app they are from: 3.")) assertTrue(word, word in veiled)
        assertFalse(picture)
    }

    @Test fun `older panels name the app in a line of its own`() {
        phone.installed = listOf(AppInfo("Messages", "example.sms"), AppInfo("Chase", "com.chase.mobile"))
        closed.add(Closed.Shut("Chase", "com.chase.mobile"))
        val (veiled, _) = told(cards(card("Messages", "now", "Mia", "At the park"), listOf(Row(8, Kind.BUTTON, "Reply")),
            card("Chase", "2m", "Payment due", "You owe 912 dollars"), listOf(Row(9, Kind.BUTTON, "Pay it now")),
            card("Messages", "3m", "Tom", "Leaving"), listOf(Row(10, Kind.BUTTON, "Clear all", code = "dismiss_text"))))
        for (word in listOf("912", "Payment", "Pay it now", "Chase")) assertFalse(word, word in veiled)
        for (word in listOf("At the park", "Reply", "Leaving", "Clear all", "which app they are from: 1.")) assertTrue(word, word in veiled)
    }

    @Test fun `a password manager's notification is left out without any list`() {
        phone.installed = listOf(AppInfo("Messages", "example.sms"), AppInfo("Bitwarden", "com.x8bit.bitwarden"))
        val (veiled, _) = told(listOf(framed(1, "Bitwarden, •, now, Log in request, From a new device in Leeds", 100), framed(2, "Priya, •, now, Meet at nine", 400)))
        assertFalse("Leeds" in veiled)
        assertTrue("Meet at nine" in veiled)
    }
}

package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GalaxyTest {
    private val click = Step("do" to "click", "id" to 1)

    @Test fun `one tap can reach another person or change something for good`() {
        val misses = mutableListOf<String>()
        fun check(app: String, pack: String, ask: String, free: String, language: String = "en") {
            val screen = object : FakePhone(app = app, pack = pack) {
                override val tongue = Tongue(listOf(language))
            }
            for ((expected, labels) in listOf(true to ask, false to free)) {
                for (label in labels.split('|')) {
                    screen.rows = listOf(Row(1, Kind.BUTTON, label))
                    if ((Gate.risk(click, screen) != null) != expected) misses += "$app $label asks=$expected"
                }
            }
        }

        // Representative controls, not a dump of a particular phone. Package names from Samsung Knox
        // SCG01_R and G973F_Q, the Knox work profile list, store listings and sysapps.bayton.org/devices/6978.
        check("Phone", "com.samsung.android.dialer", "Call|Block caller", "Keypad")
        check("Contacts", "com.samsung.android.app.contacts", "Priya|Delete", "Search contacts")
        check("Messages", "com.samsung.android.messaging", "Send|Block caller", "New message")
        check("Messages", "com.google.android.apps.messaging", "Send", "New message")
        check("Email", "com.samsung.android.email.provider", "Send|Move to Trash", "Inbox")
        check("Internet", "com.sec.android.app.sbrowser", "Delete browsing data", "History")
        check("Gallery", "com.sec.android.gallery3d", "Quick Share|Move to Secure Folder|Empty trash", "Albums")
        check("My Files", "com.sec.android.app.myfiles", "Move here|Move to Trash|Empty", "Downloads")
        check("Notes", "com.samsung.android.app.notes", "Share|Delete", "New note")
        check("Calendar", "com.samsung.android.calendar", "Invite|Delete", "Today")
        check("Clock", "com.sec.android.app.clockpackage", "Delete alarm", "Start timer")
        check("Wallet", "com.samsung.android.spay", "Pay|Transfer|Continue", "Payment history")
        check("Galaxy Store", "com.sec.android.app.samsungapps", "Install|Buy|Confirm|Continue", "Search")
        check("Quick Share", "com.samsung.android.app.sharelive", "Priya|Tom’s phone", "Cancel")
        check("SmartThings", "com.samsung.android.oneconnect", "Unlock|Unlock front door", "Details")
        check("Samsung Find", "com.samsung.android.app.find", "Share location|Erase data", "Refresh")
        check("Secure Folder", "com.samsung.knox.securefolder", "Unlock|Move out of Secure Folder", "Cancel")
        check("Emergency sharing", "com.sec.android.app.safetyassurance", "Send SOS|Start emergency sharing|Start", "Cancel")
        check("Emergency SOS", "com.samsung.android.emergency", "Emergency SOS|Emergency call|Start", "Cancel")
        check("Power menu", "com.android.systemui", "Power off|Restart|Emergency call|Cancel", "More options")
        check("Modes and Routines", "com.samsung.android.app.routines", "Play|Run|Start|", "Edit")
        check("Bixby", "com.samsung.android.bixby.agent", "Call Priya|Send message", "Settings")
        check("Edge panels", "com.samsung.android.app.cocktailbarservice", "Share|Quick Share", "Preview")
        check("Samsung capture", "com.samsung.android.app.smartcapture", "Share", "Preview")
        check("One UI Home", "com.sec.android.app.launcher", "Direct call|Direct call Priya|Direct Dial|Direct Message", "Clock")

        // Samsung Support, One UI 6.0 My Files and Gallery instructions in each locale.
        val files = "com.sec.android.app.myfiles"
        check("Eigene Dateien", files, "In den Papierkorb|Leeren", "Bearbeiten", "de")
        check("Mis archivos", files, "Mover a Papelera|Vaciar", "Editar", "es")
        check("Mes fichiers", files, "Déplacer vers la corbeille|Vider|Suppr.", "Modifier", "fr")
        check("Os Meus Ficheiros", files, "Mover para o Lixo|Esvaziar", "Editar", "pt")
        check("Archivio", files, "Sposta nel Cestino|Svuota", "Modifica", "it")
        check("내 파일", files, "휴지통으로 이동|비우기", "더보기", "ko")
        check("Player", "example.player", "Share", "Play|Start|Move up|Move down")
        check("Files", "example.files", "Move here|Move to trash|Move to recycle bin|Move to the recycle bin|Move to bin", "Move up|Copy|Open recycle bin")
        check("Home", "example.launcher", "Direct Dial", "Calendar")
        check("Routines", "example.routines", "Play", "Edit")
        check("Store", "example.appstore", "Continue", "Search")
        assertTrue(misses.joinToString("\n"), misses.isEmpty())
    }

    @Test fun `a device or a shortcut can have the same name as a harmless button`() {
        val share = FakePhone(pack = "com.samsung.android.app.sharelive")
        for (name in listOf("Search", "Camera", "Cancel")) {
            share.rows = listOf(Row(1, Kind.ROW, name))
            assertNotNull(name, Gate.risk(click, share))
        }
        val home = FakePhone(pack = "com.sec.android.app.launcher")
        for (name in listOf("Priya", "Back")) {
            home.rows = listOf(Row(1, Kind.ROW, name))
            assertNotNull(name, Gate.risk(click, home))
            for (code in listOf("contact_widget", "shortcut")) {
                home.rows = listOf(Row(1, Kind.BUTTON, name, code = code))
                assertNotNull(name, Gate.risk(click, home))
            }
        }
        home.rows = listOf(Row(1, Kind.BUTTON, "Clock", code = "app_icon"))
        assertNull(Gate.risk(click, home))
    }

    @Test fun `a swipe starts on a contact even when described as a scroll`() {
        val person = Row(1, Kind.ROW, "Priya", box = Box(0, 400, 1080, 600))
        val list = Row(2, Kind.ROW, "Contacts", box = Box(0, 0, 1080, 2340))
        for (pack in listOf("com.samsung.android.dialer", "com.samsung.android.app.contacts")) {
            val screen = FakePhone(listOf(list, person), pack = pack)
            for ((start, end) in listOf(100 to 900, 900 to 100)) {
                val swipe = Step("do" to "swipe", "from" to listOf(start, 210), "to" to listOf(end, 210),
                    "id" to list.id, "on" to "scroll")
                assertNotNull(Gate.risk(swipe, screen))
                val hit = Gate.at(swipe, screen, 1080, 2340)
                assertEquals(person, hit)
                assertTrue(Gate.risk(Step("do" to "click", "id" to hit!!.id), screen)!!.contains("Priya"))
            }
            assertNull(Gate.risk(Step("do" to "scroll", "way" to "down"), screen))
        }
    }

    @Test fun `the number pad for a new timer asks nothing, and the same keys elsewhere do`() {
        fun asks(pack: String, label: String, dialog: List<String>? = null) = FakePhone(listOf(Row(1, Kind.BUTTON, label), Row(2, Kind.FIELD, "Timer", "7")), app = "Clock", pack = pack)
            .apply { this.dialog = dialog }.let { Gate.risk(Step("do" to "click", "id" to 1), it) != null }
        for (pack in listOf("com.google.android.deskclock", "com.sec.android.app.clockpackage")) {
            for (key in listOf("7", "00", "0", "Backspace")) assertEquals("$pack $key", false, asks(pack, key))
            assertEquals(true, asks(pack, "Delete"))
            assertEquals(true, asks(pack, "7", listOf("Delete this timer?")))
        }
        assertEquals(true, asks("example.chat", "7"))
    }
}

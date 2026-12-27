package terp.core

import org.junit.Assert.*
import org.junit.Test

/** What a phone can start with one tap: a call for help, a ride, a lock, a payment. */
class PhoneRisksTest {
    private fun asks(label: String, code: String = "", kind: Kind = Kind.BUTTON, app: String = "Chats",
                     pack: String = "example.chats", dialog: List<String>? = null, extra: List<Row> = emptyList()): Boolean {
        val phone = FakePhone(listOf(Row(1, kind, label, code = code)) + extra, app, pack)
        phone.dialog = dialog
        return Gate.risk(Step("do" to "click", "id" to 1), phone, null, "press it", "") != null
    }

    @Test fun `calls for help locks rides and power need a yes`() {
        for (label in listOf("Emergency call", "Emergency SOS", "SOS", "Notruf", "Appel d’urgence", "緊急通報", "Power off",
            "Reboot", "Unlock", "Unlock door", "Open door", "Open the garage door", "Disarm", "Arm away", "Start engine",
            "Request ride", "Request Uber", "Request a taxi", "Request money", "Tip driver", "Link a device", "Pair",
            "Pair new device", "Unlink device", "Start sharing", "Turn off Find My Device", "Clear chat", "Exit group",
            "Report", "Report spam", "Mark as spam", "Vote", "Disable", "Activate", "Add friend", "Decline invitation"))
            assertTrue(label, asks(label))
        for (id in listOf("sos", "emergency_button", "block_user", "report_btn", "leave_group", "btn_unlock"))
            assertTrue(id, asks("", id, app = "Shop", pack = "example.shop"))
    }

    @Test fun `lists and pages with similar names stay quick`() {
        for (label in listOf("Call log", "Call history", "Calls", "Recents", "Orders", "Order history", "Payment history",
            "Report history", "Reports", "Doors", "Unlocked", "Votes", "Requests", "Devices", "Notifications", "Search",
            "Next", "Continue", "Open", "Play", "Friends", "Trips", "Rides"))
            assertFalse(label, asks(label))
    }

    @Test fun `a price is a buy button`() {
        for (price in listOf("$4.99", "US$4.99", "€ 9,99", "9,99 €", "AU$12", "$2.99/month", "From $5"))
            assertTrue(price, asks(price, app = "Shop", pack = "example.shop"))
        for (text in listOf("2 for 1", "Shoes, $45", "Under $20 deals"))
            assertFalse(text, asks(text, app = "Shop", pack = "example.shop"))
    }

    @Test fun `the words of a dialog count when its button says nothing`() {
        for (words in listOf("Your account will be closed", "Your booking may be cancelled", "This contact will be blocked",
            "You will lose access to this group", "This device will be disconnected", "Call emergency services?"))
            assertTrue(words, asks("Continue", dialog = listOf(words)))
        assertFalse(asks("Continue", dialog = listOf("Welcome to the new look")))
        assertFalse(asks("Cancel", dialog = listOf("Your account will be closed")))
    }

    @Test fun `a quick answer in a chat needs a yes in a small window over another app too`() {
        val box = listOf(Row(2, Kind.FIELD, "", hint = "Message"))
        val lines = listOf("Are you coming on Friday?", "No")
        for (dialog in listOf(null, lines)) for (label in listOf("No", "Not now", "Later", "Nein"))
            assertTrue("$label $dialog", asks(label, pack = "com.whatsapp", dialog = dialog, extra = box))
    }

    @Test fun `no is still a refusal in a question of an app`() {
        for (pack in listOf("example.notes", "com.google.android.gms", "com.android.systemui"))
            for (label in listOf("No", "Not now", "Cancel"))
                assertFalse("$label $pack", asks(label, pack = pack, dialog = listOf("Keep a copy of this page?", label, "Yes")))
        // A chat's own question has no box for a message, and a box alone does not make a chat.
        assertFalse(asks("No", pack = "com.whatsapp", dialog = listOf("Keep this chat at the top?")))
        assertFalse(asks("No", pack = "example.notes", dialog = listOf("Keep a copy of this page?"), extra = listOf(Row(2, Kind.FIELD, "Name"))))
    }

    @Test fun `a button without a name in the edge panel needs a yes`() {
        // People there are called or written to with small icons.
        assertTrue(asks("", pack = "com.samsung.android.app.cocktailbarservice"))
        assertFalse(asks("Calculator", pack = "com.samsung.android.app.cocktailbarservice"))
        assertFalse(asks("", pack = "example.notes"))
    }

    @Test fun `answering a call is asked about in the dialler only`() {
        assertTrue(asks("Answer", app = "Phone", pack = "com.google.android.dialer"))
        assertFalse(asks("Answer", app = "Quiz", pack = "example.quiz"))
        assertFalse(asks("Decline", app = "Phone", pack = "com.google.android.dialer"))
    }
}

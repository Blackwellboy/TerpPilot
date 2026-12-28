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

    @Test fun `the model never gets a sign-in code`() {
        for ((text, code) in listOf("Your verification code is 482913" to "482913", "G-482913 is your Google verification code" to "482913",
            "482 913 is your one-time code. Do not share it." to "482 913", "Use 4829 as your security code" to "4829",
            "Your Example code: 48291376" to "48291376", "OTP 482913 expires in 5 minutes" to "482913",
            "Ihr Bestätigungscode lautet 482913" to "482913", "Votre code de vérification : 482913" to "482913",
            "Tu código de verificación es 482913" to "482913", "您的验证码是482913" to "482913")) {
            val hidden = Describe.hideCodes(text)
            assertFalse(text, code in hidden)
            assertTrue(text, "(hidden code)" in hidden)
        }
        for (text in listOf("Your postcode 4000", "Promo code 20262027", "Meeting at 1530 in room 4021", "Total $1,482,913",
            "Order 482913 is on its way", "Error code 40412", "Call 0412 345 678", "Area code 0412"))
            assertEquals(text, Describe.hideCodes(text))
        val phone = FakePhone(listOf(Row(1, Kind.ROW, "Bank, Your login code is 482913, 10:42"),
            Row(2042, Kind.FIELD, "Message", "My security code is 482913")), "Messages")
        phone.dialog = listOf("Your verification code is 482913")
        phone.title = "482913 is your verification code"
        val list = Describe.list(Seen.read(phone, 1080, 1920), "what does it say", 20_000)
        assertFalse(list.text, "482913" in list.text)
        assertTrue(list.text, "10:42" in list.text && "[2042]" in list.text)
        assertEquals(setOf(1, 2042), list.ids)
    }

    @Test fun `a sign-in code beside its explanation or in a new dialog stays hidden too`() {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Your verification code"), Row(2, Kind.TEXT, "482913"), Row(3, Kind.TEXT, "Room"),
            Row(4, Kind.TEXT, "Building"), Row(5, Kind.TEXT, "4021")), "Bank")
        val before = Seen.read(phone, 1080, 1920)
        val list = Describe.list(before, "what does it say", 20_000).text
        assertFalse(list, "482913" in list)
        assertTrue(list, "4021" in list)
        phone.dialog = listOf("Your one-time code", "482 913", "Copy")
        val said = Describe.complaint(before, Seen.read(phone, 1080, 1920))!!
        assertFalse(said, "482 913" in said)
        assertTrue(said, "one-time code" in said && "Copy" in said)
        phone.dialog = null
        phone.rows = listOf(Row(1, Kind.TEXT, "Error: the verification code 482913 has expired"))
        val line = Describe.complaint(before, Seen.read(phone, 1080, 1920))!!
        assertFalse(line, "482913" in line)
    }

    private fun listed(vararg rows: Row, title: String = "Bank", selection: String? = null, dialog: List<String>? = null): String {
        val phone = FakePhone(rows.toList(), "Bank")
        phone.title = title
        phone.dialog = dialog
        val seen = Seen.read(phone, 1080, 1920).copy(selection = selection)
        return Describe.list(seen, "what does it say", 20_000).text
    }

    @Test fun `a sign-in code that stands in a box stays hidden too`() {
        val code = "482913"
        for (name in listOf("Verification code", "Security code", "Code", "Enter code", "Enter the 6-digit code", "Bestätigungscode", "Code eingeben",
            "Código de verificación", "Introduce el código", "Code de vérification", "验证码", "PIN")) {
            for (text in listOf(listed(Row(1, Kind.FIELD, name, code)), listed(Row(1, Kind.FIELD, "", code, hint = name)))) {
                assertFalse("$name: $text", code in text)
                assertTrue("$name: $text", "(hidden code)" in text && "[1]" in text)
            }
        }
        assertFalse(code in listed(Row(1, Kind.TEXT, "We sent your verification code"), Row(2, Kind.FIELD, "Number", code)))
        assertFalse(code in listed(Row(1, Kind.FIELD, "Number", code), title = "Verification code"))
        assertFalse(code in listed(Row(1, Kind.FIELD, "Number", code), dialog = listOf("Your one-time code", "OK")))
        assertFalse("482 913" in listed(Row(1, Kind.FIELD, "Verification code", "482 913")))
    }

    @Test fun `a sign-in code with a box for each digit stays hidden`() {
        val boxes = "482913".mapIndexed { i, c -> Row(i + 2, Kind.FIELD, "Digit ${i + 1}", c.toString()) }.toTypedArray()
        val text = listed(Row(1, Kind.TEXT, "Your verification code"), *boxes)
        assertEquals(text, 6, Regex("hidden code").findAll(text).count())
        val four = listed(Row(1, Kind.TEXT, "Your verification code"), *boxes.take(4).toTypedArray())
        assertEquals(four, 4, Regex("hidden code").findAll(four).count())
        for (c in listOf("4", "8", "2", "9", "1", "3")) assertFalse(text, Regex("""["= ]$c"""").containsMatchIn(text.replace(Regex("Digit \\d"), "Digit")))
        val sizes = listed(Row(1, Kind.TEXT, "How many of each?"), *boxes)
        assertFalse(sizes, "hidden" in sizes)
        val few = listed(Row(1, Kind.TEXT, "Your verification code"), Row(2, Kind.FIELD, "Rooms", "3"), Row(3, Kind.FIELD, "Guests", "2"))
        assertFalse(few, "hidden" in few)
    }

    @Test fun `a sign-in code stays hidden wherever the page shows it again`() {
        val text = listed(Row(1, Kind.TEXT, "Your verification code is 482913"), Row(2, Kind.BUTTON, "Copy 482913"), Row(3, Kind.TEXT, "482 913"),
            Row(4, Kind.TEXT, "Order 771204"), Row(5, Kind.FIELD, "Search", "482913"), title = "482913")
        assertFalse(text, Regex("482 ?913").containsMatchIn(text))
        assertTrue(text, "771204" in text && "Copy (hidden code)" in text)
        for (code in listOf("482\u200b913", "482\u00a0913", "\u2068482913\u2069", "G-482913."))
            for (way in listOf(listed(Row(1, Kind.TEXT, "Your verification code is $code")), listed(Row(1, Kind.TEXT, "Verification code"), Row(2, Kind.TEXT, code)),
                listed(Row(1, Kind.FIELD, "Verification code", code)))) assertFalse(way, "913" in way)
        assertFalse("4829 1376" in listed(Row(1, Kind.TEXT, "Backup recovery code"), Row(2, Kind.TEXT, "4829 1376")))
    }

    @Test fun `marking a sign-in code does not show it`() {
        val box = Row(1, Kind.FIELD, "Verification code", "482913")
        for (mark in listOf("482913", "4829", " 482913 ", "Code 482913")) assertFalse(mark, mark.trim() in listed(box, selection = mark))
        assertTrue("4021" in listed(box, selection = "Room 4021"))
        assertTrue("Verification" in listed(box, selection = "Verification"))
    }

    @Test fun `an ordinary number in a box is not hidden`() {
        for ((name, value) in listOf("Postcode" to "4000", "Postal code" to "4000", "ZIP code" to "90210", "Country code" to "0061", "Promo code" to "20262027",
            "Product code" to "482913", "Order number" to "482913", "Amount" to "1500", "Phone" to "0412 345 678", "Barcode" to "93482913",
            "Shipping" to "4829", "Opinion" to "4829", "Year" to "2026"))
            listed(Row(1, Kind.FIELD, name, value)).let { assertTrue("$name: $it", value in it) }
        listed(Row(1, Kind.FIELD, "Verification code", "482913"), Row(2, Kind.TEXT, "a"), Row(3, Kind.TEXT, "b"), Row(4, Kind.FIELD, "Amount", "1500")).let {
            assertFalse(it, "482913" in it)
            assertTrue(it, "1500" in it)
        }
    }

    @Test fun `only a damaged private list can be started again`() {
        val store = MemoryStore()
        val closed = Closed(store)
        closed.add(Closed.Shut("Bank", "example.bank"))
        closed.startAgain()
        assertEquals(1, closed.all.size)
        store.write("closed", "12345\n[{\"name\":\"Bank\"}]")
        assertTrue(closed.damaged)
        assertNotNull(closed.cover("Notes", "example.notes", ""))
        closed.startAgain()
        assertFalse(closed.damaged)
        assertTrue(closed.all.isEmpty())
        assertNull(closed.cover("Notes", "example.notes", ""))
        assertNotNull(closed.cover("Bitwarden", "com.x8bit.bitwarden", ""))
    }
}

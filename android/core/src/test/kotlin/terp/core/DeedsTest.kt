package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed
import terp.core.Asked.Deed.*

class DeedsTest {
    private fun of(name: String, writing: Boolean = true) = Deeds.of(Gate.plain(name), writing)

    @Test fun `plain names say what they do`() {
        val all = mapOf(
            SEND to "Send,Send now,Resend,Send to Priya,Send message,Send SMS,Reply,Senden,Envoyer,Отправить,送信,إرسال,भेजें",
            POST to "Post,Publish,Post reply,Veröffentlichen,投稿する", CALL to "Call,Call Priya,Video call,Dial,Anrufen,통화,📞",
            BUY to "Buy now,Place order,Buy for $4,Kaufen,購入", PAY to "Pay,Pay $12.00,Confirm payment,Transfer,Send money,Bezahlen",
            BOOK to "Book now,Reserve,Buchen", DELETE to "Delete,Delete chat,Yes, delete,Move to trash,Löschen,삭제", INSTALL to "Install,Installieren",
            ALLOW to "Allow,While using the app,Only this time,Always allow,Zulassen")
        for ((deed, names) in all) for (name in names.replace("Yes, ", "Yes; ").split(',')) assertEquals(name, deed, of(name))
    }

    @Test fun `names that say something else stay a press`() {
        for (name in listOf("Submit", "Send feedback", "Next", "Call log", "Call history", "Payments", "Delivery", "Booking details", "OK", "Continue", "Installed apps", "Allowed apps", "Calling plans", "Buyer protection", "Postpone"))
            assertNull(name, of(name))
    }

    @Test fun `without a box to write in Post only opens a page`() {
        for (name in listOf("Post", "Reply", "Send message", "Publish")) assertNull(name, of(name, false))
        assertEquals(SEND, of("Send", false))
    }

    @Test fun `a call for help is never held up`() {
        for (name in listOf("Emergency call", "Call emergency", "SOS", "Notruf", "Send SOS")) assertNull(name, of(name))
        assertNull(Deeds.ofCode("emergency call button"))
        assertEquals(CALL, Deeds.ofCode("call button"))
    }

    @Test fun `who or what stands in the name itself`() {
        fun rest(deed: Deed, name: String) = Deeds.rest(deed, name)
        assertEquals("Priya", rest(CALL, "Call Priya"))
        assertEquals("Tom Becker", rest(CALL, "Voice call Tom Becker"))
        assertEquals("Mia", rest(SEND, "Send to Mia"))
        assertEquals("shopping list", rest(DELETE, "Delete shopping list"))
        for ((deed, name) in listOf(CALL to "Call back", CALL to "Call", SEND to "Send now", DELETE to "Delete it", DELETE to "Delete permanently", BUY to "Buy tea")) assertEquals(name, "", rest(deed, name))
    }
}

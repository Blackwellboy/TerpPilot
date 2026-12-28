package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

/** Replace the foreground screen from inside the final read, leaving the old object intact. */
class FinalApprovalTest {
    private val to = Row(3, Kind.TEXT, "To: Priya", box = Box(40, 100, 880, 180))
    private val message = Row(2, Kind.FIELD, "Message", "Hello", box = Box(40, 900, 880, 1000))
    private val send = Row(1, Kind.BUTTON, "Send", box = Box(900, 900, 1060, 1000))
    private val amount = Row(4, Kind.FIELD, "Amount", "20,00 €", box = Box(40, 300, 880, 400))

    private fun checkSwitch(bank: Boolean = false, change: FakePhone.() -> Unit) = runBlocking {
        val phone = if (bank) FakePhone(listOf(to, amount, message, send), "Bank", "example.bank")
                    else FakePhone(listOf(to, message, send), "Chats", "example.notes")
        var highlighted = false
        var switched = false
        val cards = mutableListOf<Event.Hold>()
        phone.onRead = {
            if (highlighted && !switched) {
                switched = true
                change()
            }
        }
        val pilot = Pilot(phone, phone, { null }, { null }, {
            cards += it
            cards.size == 1
        }, { if (it is Event.Touch && !it.amber) highlighted = true })
        withTimeout(5000) { pilot.run("press send") }
        assertTrue("must reach final read", switched)
        assertEquals(1, cards.size)
        assertEquals(if (bank) Asked.Deed.PAY else Asked.Deed.SEND, cards.single().asked?.deed)
        assertTrue("pressed on stale screen: " + phone.did, phone.did.isEmpty())
        assertTrue("pressed on replacement", (phone.front as? FakePhone)?.did.isNullOrEmpty())
    }

    @Test fun notificationTakesForegroundDuringFinalRead() = checkSwitch {
        front = FakePhone(listOf(Row(1, Kind.BUTTON, "Reply")), "Notifications", "com.android.systemui").apply { key = 82 }
    }

    @Test fun lockDuringFinalRead() = checkSwitch { locked = true }

    @Test fun differentChatInSameWindowDuringFinalRead() = checkSwitch {
        front = FakePhone(listOf(to.copy(label = "To: Mia"), message, send), app, pack).also { it.key = key }
    }

    @Test fun equivalentScreenUsesCurrentWrapperOnce() = runBlocking {
        val phone = FakePhone(listOf(to, message, send), "Chats", "example.notes")
        val next = FakePhone(phone.rows, phone.app, phone.pack)
        var highlighted = false
        phone.onRead = { if (highlighted) front = next }
        val pilot = Pilot(phone, phone, { null }, { null }, { true },
            { if (it is Event.Touch && !it.amber) highlighted = true })
        withTimeout(5000) { pilot.run("press send") }
        assertTrue(highlighted)
        assertTrue(phone.did.isEmpty())
        assertEquals(listOf("press Send"), next.did)
    }

    @Test fun newTransferInSameWindowDuringFinalRead() = checkSwitch(bank = true) {
        front = FakePhone(listOf(to, amount.copy(value = "80,00 €"), message, send), app, pack).also { it.key = key }
    }
}

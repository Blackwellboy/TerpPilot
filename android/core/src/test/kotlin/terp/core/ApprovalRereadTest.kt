package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

class ApprovalRereadTest {
    @Test fun notificationArrivesDuringReplacementRead() = runBlocking {
        val rows = listOf(
            Row(3, Kind.TEXT, "To: Priya", box = Box(40, 100, 880, 180)),
            Row(2, Kind.FIELD, "Message", "Hello", box = Box(40, 900, 880, 1000)),
            Row(1, Kind.BUTTON, "Send", box = Box(900, 900, 1060, 1000)))
        val phone = FakePhone(rows, "Chats", "example.notes")
        val replacement = FakePhone(rows, phone.app, phone.pack)
        val alert = FakePhone(listOf(Row(1, Kind.BUTTON, "Reply")), "Notifications", "com.android.systemui").apply { key = 82 }
        var highlighted = false
        var switched = false
        var approvals = 0
        phone.onRead = { if (highlighted) front = replacement }
        replacement.onRead = {
            switched = true
            phone.front = alert
        }
        val pilot = Pilot(phone, phone, { null }, { null }, { ++approvals == 1 },
            { if (it is Event.Touch && !it.amber) highlighted = true })
        withTimeout(5000) { pilot.run("press send") }
        assertTrue(highlighted && switched && approvals >= 1)
        assertSame(alert, phone.front)
        assertTrue(phone.did.isEmpty())
        assertTrue("pressed stale replacement: " + replacement.did, replacement.did.isEmpty())
        assertTrue(alert.did.isEmpty())
    }
}

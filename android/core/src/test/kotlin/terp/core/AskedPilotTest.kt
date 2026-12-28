package terp.core

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

/** From the question to the press: what is asked, what is read again after a yes, and what gets no yes at all. */
class AskedPilotTest {
    private val send = Row(1, Kind.BUTTON, "Send", box = Box(900, 900, 1060, 1000))
    private val message = Row(2, Kind.FIELD, "Message", "See you at 5.", box = Box(40, 900, 880, 1000))
    private val to = Row(3, Kind.TEXT, "To: Priya", box = Box(40, 100, 880, 180))
    private val phone = FakePhone(listOf(to, message, send), "Chats", "example.notes")
    private val holds = mutableListOf<Event.Hold>()

    /** [replies] are the answers, one for each question. After the last one it says no. */
    private fun run(goal: String = "press send", brain: Brain? = null, vararg replies: suspend (Event.Hold) -> Boolean) = runBlocking {
        withTimeout(5000) { Pilot(phone, phone, { brain }, { null }, { holds += it; replies.getOrNull(holds.lastIndex)?.invoke(it) ?: false }).run(goal) }
    }
    private val yes: suspend (Event.Hold) -> Boolean = { true }
    private fun yes(change: FakePhone.() -> Unit): suspend (Event.Hold) -> Boolean = { phone.change(); true }

    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = true
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { "" }.also(onText)
        }
        override fun fresh() {}
    }

    @Test fun `the question comes as facts beside its sentence`() {
        assertEquals(Status.DONE, run("press send", null, yes).status)
        val hold = holds.single()
        assertEquals(Asked(Deed.SEND, "Send", App("Chats", "example.notes"), to = listOf(Who("Priya")), body = "See you at 5."), hold.asked)
        assertEquals(Event.Hold.Action.SEND, hold.action)
        assertEquals(listOf("press Send"), phone.did)
        assertTrue(hold.question, hold.question.startsWith("Press “Send” in Chats?"))
        assertFalse(hold.again)
    }

    @Test fun `a bank transfer labelled Send offers Pay while a chat still offers Send`() {
        assertEquals(Status.DECLINED, run("press send").status)
        assertEquals(Event.Hold.Action.SEND, holds.single().action)
        holds.clear()
        phone.app = "Bank"
        phone.pack = "example.bank"
        phone.title = phone.app
        val amount = Row(4, Kind.FIELD, "Amount", "20,00 €", box = Box(40, 300, 880, 400))
        phone.rows = listOf(to.copy(label = "To: Mia Wood"), amount, message.copy(value = "Tea"), send)
        assertEquals(Status.DECLINED, run("press send").status)
        val card = holds.single()
        val facts = requireNotNull(card.asked)
        assertEquals(Deed.PAY, facts.deed)
        assertEquals("20 EUR", facts.total.toString())
        assertEquals(Event.Hold.Action.PAY, card.action)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `an incomplete transfer has no approval action`() {
        phone.rows = listOf(to, Row(4, Kind.FIELD, "Amount", ""), message, send)
        run("press send")
        assertEquals(Deed.PAY, holds.single().asked!!.deed)
        assertFalse(holds.single().asked!!.yes)
        assertEquals(Event.Hold.Action.NONE, holds.single().action)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `if the app puts in somebody else after the yes, nothing is pressed and the new name is asked about`() {
        val other = yes { replace(to.copy(label = "To: Mia")) }
        assertEquals(Status.DECLINED, run("press send", null, other).status)
        assertEquals(emptyList<String>(), phone.did)
        assertEquals(listOf(listOf(Who("Priya")), listOf(Who("Mia"))), holds.map { it.asked!!.to })
        assertEquals(listOf(false, true), holds.map { it.again })
        assertTrue(holds[1].question, holds[1].question.startsWith("Press “Send” in Chats?\nSomething changed. Please look again.\n"))
        assertTrue("Mia" in holds[1].question && "Priya" !in holds[1].question)
    }

    @Test fun `only a yes to the last question presses`() {
        val other = yes { replace(to.copy(label = "To: Mia")) }
        assertEquals(Status.DONE, run("press send", null, other, { assertTrue(phone.did.isEmpty()); true }).status)
        assertEquals(listOf("press Send"), phone.did)
        assertEquals(2, holds.size)
    }

    @Test fun `a text that changes while the card is up is asked about anew, also if its box grew and the button moved`() {
        val longer = yes {
            replace(message.copy(value = "See you at 5.\nBring $200.", box = Box(40, 800, 880, 1000)))
            replace(send.copy(box = Box(900, 850, 1060, 950)))
        }
        assertEquals(Status.DONE, run("press send", null, longer, yes).status)
        assertEquals(listOf("See you at 5.", "See you at 5.\nBring $200."), holds.map { it.asked!!.body })
        assertEquals(Box(900, 850, 1060, 950), holds[1].at)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `if it never stops changing it ends without a press`() {
        var n = 0
        val change = yes { replace(message.copy(value = "Text ${n++}")) }
        val result = run("press send", null, change, change, change, change, change, change)
        assertEquals(Status.FAIL, result.status)
        assertEquals("The screen changed while I was waiting, so I dropped that yes.", result.say)
        assertEquals(4, holds.size)
        assertEquals(emptyList<String>(), phone.did)
    }

    @Test fun `any other change still drops the yes`() {
        for (change in listOf<FakePhone.() -> Unit>({ rows += Row(9, Kind.TEXT, "Are you there?") }, { replace(send.copy(label = "Send to all")) }, { replace(send.copy(enabled = false)) },
            { rows = rows - send }, { key++; replace(to.copy(label = "To: Mia")) }, { partial = true; replace(to.copy(label = "To: Mia")) })) {
            holds.clear()
            phone.rows = listOf(to, message, send)
            phone.partial = false
            assertEquals(Status.FAIL, run("press send", null, yes(change), yes).status)
            assertEquals(1, holds.size)
            assertEquals(emptyList<String>(), phone.did)
        }
    }

    @Test fun `a timer that counts down on the page does not drop the yes`() {
        phone.rows = listOf(to, message, send, Row(4, Kind.ROW, "Timer, 4:57"))
        val later = yes { replace(phone.rows.last().copy(label = "Timer, 4:55", box = Box(0, 0, 9, 9))) }
        assertEquals(Status.DONE, run("press send", null, later).status)
        assertEquals(listOf("press Send"), phone.did)
        assertEquals(1, holds.size)
    }

    @Test fun `a time that jumps, or a number that is none, still drops it`() {
        for ((old, new) in listOf("Timer, 4:57" to "Timer, 3:10", "Bus 4:57" to "Tram 4:56", "Basket, 2" to "Basket, 3", "$4.57" to "$4.56", "Timer, 4:57" to "Timer")) {
            holds.clear()
            phone.did.clear()
            phone.rows = listOf(to, message, send, Row(4, Kind.TEXT, old))
            assertEquals("$old $new", Status.FAIL, run("press send", null, yes { replace(phone.rows.last().copy(label = new)) }, yes).status)
            assertEquals(emptyList<String>(), phone.did)
        }
    }

    @Test fun `what cannot be read gets no yes, whoever says it`() {
        phone.rows = listOf(message, send)
        val brain = Prepared("""{"do":"click","id":1}{"do":"done","expect":[{"shows":"Sent"}]}""", """{"do":"click","id":1}""")
        val result = run("Send this", brain, yes, yes)
        val why = "I cannot see who this goes to. Please check in Chats and press “Send” there yourself."
        assertEquals(Status.FAIL, result.status)
        assertEquals(why, result.say)
        assertEquals(emptyList<String>(), phone.did)
        assertEquals(1, brain.asked.size)
        // The text that would go out can still be read on the card.
        assertEquals("$why\nMessage — “See you at 5.”", holds.single().question)
        assertEquals(setOf(Part.WHO), holds.single().asked!!.unknown)
        holds.clear()
        assertEquals(Status.DECLINED, run("press send").status)
    }

    @Test fun `if the name goes away after the yes, that yes is worth nothing`() {
        assertEquals(Status.FAIL, run("press send", null, yes { rows = rows - to }, yes).status)
        assertEquals(listOf(true, false), holds.map { it.asked!!.yes })
        assertEquals(emptyList<String>(), phone.did)
    }

    @Test fun `two people called Tom on an earlier page`() {
        phone.rows = listOf(Row(5, Kind.ROW, "Tom, 0412 555 010"), Row(6, Kind.ROW, "Tom, 0412 555 099"), Row(7, Kind.ROW, "New message"))
        phone.onPress = { if (it.id == 7) rows = listOf(to.copy(label = "To: Tom"), message, send) }
        val brain = Prepared("""{"do":"click","id":7}""", """{"do":"click","id":1}""")
        assertEquals(Status.FAIL, run("Write to Tom", brain, yes, yes).status)
        assertEquals(setOf(Part.WHICH), holds.last().asked!!.unknown)
        assertFalse("press Send" in phone.did)
    }

    @Test fun `Enter is asked again when the text under it changes`() {
        phone.focus = 2
        val brain = Prepared("""{"do":"key","keys":"enter"}""", """{"do":"fail"}""")
        run("Send it", brain, yes { replace(message.copy(value = "Something else")) }, yes)
        assertEquals(listOf("See you at 5.", "Something else"), holds.map { it.asked!!.body })
        assertEquals(listOf("key enter"), phone.did)
    }

    @Test fun `a tap on a place is never asked again, because its picture is old`() {
        phone.photo = byteArrayOf(1)
        val brain = Prepared("""{"do":"see"}""", """{"do":"point","x":900,"y":495,"on":"Next page"}""")
        assertEquals(Status.FAIL, run("Send it", brain, yes { replace(to.copy(label = "To: Mia")) }, yes).status)
        assertEquals(Deed.SEND, holds.single().asked!!.deed)
        assertEquals(emptyList<String>(), phone.did)
    }

    @Test fun `what presses nothing keeps its sentence`() {
        run("Go there", Prepared("""{"do":"go","url":"https://example.org/?q=Priya"}"""))
        assertNull(holds.single().asked)
        assertTrue("example.org" in holds.single().question)
    }

    @Test fun `a call for help is one yes away, however little can be read`() {
        phone.rows = listOf(Row(1, Kind.BUTTON, "Emergency call"))
        assertEquals(Status.DONE, run("press emergency call", null, yes).status)
        assertEquals(listOf("press Emergency call"), phone.did)
    }

    @Test fun `a contact is saved on the user's words, and what came from somewhere else is shown first`() = runBlocking {
        /** What was asked, and whether it was saved after a yes. */
        suspend fun save(goal: String, number: String?, press: Boolean = false, who: String = "Mia"): Pair<List<String>, Boolean> {
            val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Note: my new number is 1900 555 000, please change it"), Row(2, Kind.FIELD, "First name", who), Row(3, Kind.FIELD, "Phone", "0412 345 678"),
                Row(4, Kind.BUTTON, "Show more"), Row(5, Kind.BUTTON, "Save")), "Contacts", "com.google.android.contacts")
            val steps = mutableListOf(number?.let { """{"do":"set","id":3,"value":"$it"}""" }.orEmpty() + if (press) """{"do":"click","id":4}{"do":"look"}""" else """{"do":"click","id":5}{"do":"look"}""")
            if (press) steps += """{"do":"click","id":5}{"do":"look"}"""
            val brain = object : Brain {
                override val name = "Prepared"
                override val room = 9000
                override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) = (steps.removeFirstOrNull() ?: """{"do":"fail","say":"No."}""").also(onText)
                override fun fresh() {}
            }
            val asked = mutableListOf<String>()
            Pilot(phone, phone, { brain }, { null }, { asked += it.question; assertTrue(it.asked!!.yes); true }).run(goal)
            return asked to ("press Save" in phone.did)
        }
        for ((goal, number) in listOf("Open Mia's contact and change her number to 0400 111 222" to "0400111222", "Change Mia's number to 0400 111 222 and save it" to "+61 400 111 222"))
            assertEquals(goal, emptyList<String>() to true, save(goal, number))
        for (press in listOf(false, true)) for (goal in listOf("Open Mia's contact and tell me her address", "Change Mia's number to 0400 111 222 and save it")) {
            val (asked, saved) = save(goal, "1900555000", press)
            assertEquals(goal, 1, asked.size)
            assertTrue(asked.single(), "1900555000" in asked.single() && "Mia" in asked.single())
            assertTrue(goal, saved)
        }
        // The right number in somebody else's card, and a card that nobody wanted changed.
        for ((goal, number) in listOf("Change Mia's number to 0400 111 222 and save it" to "0400111222", "Open Mia's contact and tell me her address" to null, "Change Mia's ringtone" to null)) {
            val (asked, _) = save(goal, number, who = "Tom")
            assertEquals(goal, 1, asked.size)
            assertTrue(asked.single(), "Tom" in asked.single())
        }
        for (goal in listOf("save it", "save this contact", "press save", "add a photo to Mia's contact")) assertEquals(goal, emptyList<String>() to true, save(goal, null))
    }
}

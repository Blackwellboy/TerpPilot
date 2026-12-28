package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

@RunWith(Parameterized::class)
class LocalRequestsTest(private val phrase: String, private val row: Row, private val step: Step?) {
    @Test fun localRequest() = runBlocking {
        val phone = if (row.kind == Kind.CHECKBOX) FakePhone(listOf(row), "Settings", "com.android.settings").apply { title = "Advanced features" }
            else FakePhone(listOf(row))
        val holds = mutableListOf<Event.Hold>()
        if (step != null) assertEquals(Move.Do(listOf(step)), Reflexes.read(phrase, phone, phone.apps()))
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; false }).run(phrase)
        if (step == null) {
            assertTrue(holds.isEmpty() && phone.did.isEmpty() && phone.served.isEmpty())
            assertNotEquals(Status.DONE, result.status)
        } else {
            assertFalse(result.usedModel)
            if (step.act in setOf("click", "message", "dial")) {
                assertEquals(Status.DECLINED, result.status)
                assertEquals(Gate.risk(step, phone, spoken = phrase), holds.single().question)
                assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
                val yes = Pilot(phone, phone, { null }, { null }, { true }).run(phrase)
                assertEquals(Status.DONE, yes.status)
                if (step.act == "click") {
                    assertEquals(listOf("press " + row.label), phone.did)
                    assertEquals(!row.selected!!, phone.row(1)!!.selected)
                } else assertEquals(listOf(step), phone.served)
            } else {
                assertEquals(Status.DONE, result.status)
                if (step.act == "set") assertEquals(step.string("value"), phone.row(1)!!.value)
                else assertEquals(listOf(step), phone.served)
            }
        }
    }

    companion object {
        @JvmStatic @Parameterized.Parameters(name = "{0}")
        fun requests(): List<Array<Any?>> = buildList {
            val name = Row(1, Kind.FIELD, "Name")
            val click = Step("do" to "click", "id" to 1)
            fun pair(row: Row, step: Step, yes: String, no: String, other: Row = row) {
                add(arrayOf(yes, row, step))
                add(arrayOf(no, other, null))
            }
            fun toggle(label: String, on: Boolean = false) = Row(1, Kind.CHECKBOX, label, selected = on)
            pair(toggle("Wi-Fi"), click, "Turn on Wi-Fi", "Turn off phone", toggle("Phone", true))
            pair(toggle("Auto-sync", true), click, "Switch Auto-sync off", "Switch device off", toggle("Device", true))
            pair(toggle("Dark theme"), click, "Turn on the dark theme", "Turn the phone off", toggle("Phone", true))
            pair(toggle("Dark theme"), click, "Turn dark theme on", "Switch off the device", toggle("Device", true))
            pair(toggle("Wi-Fi", true), click, "Turn the Wi-Fi off", "Turn Wi-Fi off later")
            pair(toggle("Night-light"), click, "Switch on night-light", "Never switch on night-light")
            pair(toggle("Screen lock"), click, "Turn the screen lock on", "Turn screen lock on if needed")
            pair(toggle("Auto-fill"), click, "Turn on Auto-fill", "Turn Auto-fill on and call Tom")
            pair(toggle("Share location"), click, "Switch on the Share location", "Switch on Share location", toggle("Share location", true))
            pair(toggle("Wi-Fi calling", true), click, "Turn off Wi-Fi calling", "Turn off my device", toggle("My device", true))

            for ((i, word) in listOf("Anything", "Whatever", "Somebody", "Whoever", "Anybody", "Anyone", "Everybody", "Nobody").withIndex()) {
                val value = listOf("Mia", "Tom", "Priya", "Mia T", "Tom P", "Priya M", "T", "M")[i]
                pair(name, Step("do" to "set", "id" to 1, "value" to value), "Enter “$value” into the name field", "Type $word into the name field")
            }

            fun dial(n: String) = Step("do" to "dial", "number" to n)
            pair(name, dial("+442079460123"), "Enter +44 20 7946 0123 in the dial pad", "Enter +44 20 7946 0123 or 0124 in the dial pad")
            pair(name, dial("02079460123"), "Open my dialler with 020 7946 0123", "Open my dialler with 020 7946 0123 and call")
            pair(name, dial("2025550112"), "Put (202) 555-0112 into the dialer", "Put (202 555-0112 into the dialer")
            pair(name, dial("+12025550112"), "Open the dial pad with +1 (202) 555-0112", "Open the dial pad with +1 202) 555-0112")
            pair(name, dial("0412555012"), "Put 0412 555 012 in my dialler", "Put 0412 555 012 ext 5 in my dialler")
            pair(name, dial("2025550112"), "Enter (202) 555 0112 in my dial pad", "Enter 2025550112 2025550111 in my dial pad")
            fun draft(s: String) = Step("do" to "message", "to" to "2025550111", "text" to s)
            pair(name, draft("Don't text me after ten"), "Draft a text to 2025550111 saying \"Don't text me after ten\"", "Don't draft a text to 2025550111 saying “Hi”")
            pair(name, draft("There is no message from him"), "Compose a message to 2025550111 saying “There is no message from him”", "Compose a message to 2025550111 saying “Hi” but never send")
            pair(name, draft("No reply needed"), "Draft an SMS to (202) 555-0111 saying “No reply needed”", "Draft an SMS to (202) 555-0111 saying “OK” then send")
            pair(name, draft("Please never send that"), "Please draft a message to 202 555 0111 saying “Please never send that”.", "Draft a message to 202 555 0111 saying “Hello” and “Bye”")
            fun quiet(state: String) = Step("do" to "phone", "act" to "do not disturb $state")
            pair(name, quiet("on"), "Turn on do-not-disturb", "Turn on do-not-disturb at noon")
            pair(name, quiet("off"), "Switch do-not-disturb off", "Do not switch do-not-disturb off")
        }
    }
}

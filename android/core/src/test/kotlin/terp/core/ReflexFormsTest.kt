package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

@RunWith(Parameterized::class)
class ReflexFormsTest(private val phrase: String, private val step: Step?) {
    @Test fun `only a complete instruction can act and a refusal leaves the phone alone`() = runBlocking {
        val phone = form()
        if (phrase.startsWith("Draft ")) phone.rows = phone.rows.filter { it.id == 2 || it.id == 3 }
        assertEquals(listOf(phrase), Reflexes.split(phrase))
        assertEquals(step?.let { Move.Do(listOf(it)) }, Reflexes.read(phrase, phone, phone.apps()))
        val questions = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { questions.add(it); false }).run(phrase)
        assertEquals(step == null, result.usedModel)
        when (step?.act) {
            null -> {
                assertTrue(phone.did.isEmpty())
                assertTrue(phone.served.isEmpty())
            }
            "dial", "message", "click" -> {
                assertEquals(Status.DECLINED, result.status)
                assertEquals(Gate.risk(step, phone, spoken = phrase), questions.single().question)
                assertTrue(phone.did.isEmpty())
                assertTrue(phone.served.isEmpty())
            }
            "set" -> {
                assertEquals(Status.DONE, result.status)
                assertEquals(step.string("value"), phone.row(step.id)?.value)
                assertEquals(1, phone.did.size)
            }
            else -> assertEquals(listOf(step), phone.served)
        }
    }

    companion object {
        fun form() = FakePhone(listOf(
            Row(1, Kind.FIELD, "Name"),
            Row(2, Kind.AREA, "Message"),
            Row(3, Kind.BUTTON, "Send"),
            Row(4, Kind.CHECKBOX, "Share location", selected = false),
            Row(5, Kind.CHECKBOX, "Share my location", selected = true),
        ))

        @JvmStatic @Parameterized.Parameters(name = "{index} {0}")
        fun requests(): List<Array<Any?>> = buildList {
            fun pair(step: Step, request: String, other: String) {
                add(arrayOf(request, step))
                add(arrayOf(other, null))
            }
            fun page(name: String) = Step("do" to "settings", "page" to name)
            fun phone(act: String) = Step("do" to "phone", "act" to act)
            fun write(id: Int, text: String) = Step("do" to "set", "id" to id, "value" to text)
            fun dial(number: String) = Step("do" to "dial", "number" to number)
            fun draft(number: String, body: String) = Step("do" to "message", "to" to number, "text" to body)

            pair(page("display"), "Take me to the display settings.", "Take me to display settings and change the font")
            pair(page("display"), "Show me my display settings", "Tell me my display settings")
            pair(page("battery"), "Where do I change Battery Saver? Take me there.", "Where do I change Battery Saver?")
            pair(page("battery"), "Open Battery Saver", "Open Battery Saver at 20 percent")
            pair(page("battery"), "Go to the battery saver settings", "Turn on battery saver")
            pair(page("wifi"), "Please open Wi-Fi settings", "Open Wi-Fi settings if I'm offline")
            pair(page("wifi"), "Bring up the WiFi settings", "Connect to WiFi")
            pair(page("wifi"), "Open the wi fi settings for me", "Never open WiFi settings")
            pair(page("bluetooth"), "Go to Bluetooth settings", "Go to Bluetooth settings on my watch")
            pair(page("bluetooth"), "Where can I change Bluetooth? Show me.", "Where can I change Bluetooth? Tell me.")
            pair(page("sound"), "Pull up sound settings", "Open sound settings for calls")
            pair(page("apps"), "Open Apps settings", "Open the app settings for Maps")
            pair(page("location"), "Show location settings", "Show my location")
            pair(page("accessibility"), "Could you open Accessibility settings?", "Enable accessibility")
            pair(page("notifications"), "bring up my notification settings", "Bring up my notification history")
            pair(page("notifications"), "take me to the notification settings", "take me to the notification settings for mail")
            pair(page("about phone"), "Open about phone", "Open about phone and read it")
            pair(page("about phone"), "Show me my about device settings", "Tell me about my phone")
            pair(page("date and time"), "Open date and time settings", "What are the date and time")
            pair(page("date and time"), "Show me the time settings", "Show me the time machine")
            pair(page("battery"), "Open battery settings", "Open the battery")
            pair(page("network"), "Open the network & internet settings", "Open network settings or accounts")
            pair(page("keyboard"), "Open keyboard settings", "Open the keyboard")
            pair(page("storage"), "Open storage settings", "Open storage settings and clear it")
            pair(page(""), "Open Android settings", "Open Android developer settings")
            pair(page(""), "Take me to the system settings", "Take me to the system settings for language")

            pair(phone("lock"), "Lock my phone", "Lock my phone when I leave")
            pair(phone("lock"), "Please lock the screen", "Lock the screen orientation")
            pair(phone("do not disturb on"), "Turn on Do Not Disturb", "Turn on Do Not Disturb for an hour")
            pair(phone("do not disturb on"), "Switch DND on", "Don't switch DND on")
            pair(phone("do not disturb off"), "Disable Do Not Disturb", "Disable Do Not Disturb except at night")
            pair(phone("do not disturb off"), "Turn DND off", "Turn DND off until noon")

            pair(dial("2025550112"), "Put 202 555 0112 in the dialler for me", "Put 202 555 0112 in the dialler for me, but don’t call.")
            pair(dial("+12025550112"), "Open the dialer with +1 202-555-0112", "Open the dialer with +1 202-555-0112 and call")
            pair(dial("2025550112"), "Enter 202-555-0112 in my dialer", "Enter *21*2025550112# in my dialer")
            pair(dial("2025550112"), "Bring up the dial pad with 2025550112", "Call 2025550112")
            pair(draft("2025550111", "See you at six."), "Draft a text to 202 555 0111 saying “See you at six.” Leave it unsent.", "Draft a text to 202 555 0111 saying “See you at six.” Send it.")
            pair(draft("+12025550111", "I’m here!"), "Draft an SMS to +12025550111 saying \"I’m here!\"", "Draft an SMS to +12025550111 saying I’m here!")
            pair(draft("2025550111", "A  B"), "Compose a message to 202-555-0111 saying “A  B”", "Compose a message to Tom saying “A  B”")
            pair(draft("2025550111", "Go home and open Maps"), "Draft a text to 2025550111 saying “Go home and open Maps”", "Draft a text to 2025550111 saying “Go home” and open Maps")
            pair(write(2, "See you there"), "Draft “See you there” in this chat.", "Draft “See you there” in Mia’s chat.")
            pair(write(2, "Don’t send."), "Draft \"Don’t send.\" in this conversation", "Draft \"Hi\" in this chat then send")
            pair(write(1, "Mia"), "Put Mia in the name box.", "Put it in the name box.")
            pair(write(1, "Priya Rao"), "Type “Priya Rao” in the Name field", "Type “Priya Rao” in the Name field unless it's full")
            pair(write(1, "Tom"), "Enter Tom in the name field", "Enter Tom or Mia in the name field")
            pair(write(2, "hello, thanks"), "Put \"hello, thanks\" in the message box", "Put “hello\" in the message box")
            pair(Step("do" to "click", "id" to 4), "Switch on Share location.", "Switch on Share location and weekly reminders")
            pair(Step("do" to "click", "id" to 5), "Turn off Share my location", "Turn off Share my location next week")

            for (trap in listOf(
                "Open the dialer with 20255501112025550112", "Put 2025550112 ext 9 in the dialer",
                "Put 2025550112 or 2025550111 in the dialer", "Put 123 in the dialer", "Put +0 2025550112 in the dialer",
                "Draft a text to 2025550111 saying “Hello” and “Bye”", "Draft a text to 2025550111 saying “ ”",
                "Draft a text to 2025550111 saying “Hello” in German", "Draft a text to 2025550111 saying “Hi\"",
                "Draft a text to 2025550111 saying “Hi” and tell me the time", "Send a text to 2025550111 saying “Hi”",
                "Draft “Hello” in this chat if Tom is online", "Draft “Hi” and “Bye” in this chat", "Draft it in this chat",
                "Put This in the name box", "Enter my name in the name field", "Put Mia in the name box and save",
                "Turn on Share location unless I'm at home", "Switch off Share location", "Turn on Share my location",
                "Open the location settings without changing anything", "Lock screen", "Do not disturb me",
                "Put Mine in the name field", "Put Nothing in the name box", "Put Whatever in the name field", "Put Anything in the name box", "Turn off phone", "Turn off the device", "Where do I change system? Take me there.",
                "Draft a text to +12025550111 saying “Hi\u202Ebye”", "Draft a text to 2025550111 saying “Hi\nTom”"
            )) add(arrayOf(trap, null))
        }
    }
}

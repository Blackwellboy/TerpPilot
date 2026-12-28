package terp.core

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

/** Rules of the pilot that no other test held yet, most of them promised in the README. Each test fails when its rule is taken out. */
class PilotPromisesTest {
    private val holds = mutableListOf<String>()
    private val next = Row(1, Kind.BUTTON, "Next")
    private val field = Row(2, Kind.FIELD, "Note")
    private val press = """{"do":"click","id":1}"""
    private val write = """{"do":"set","id":2,"value":"Hello Mia"}"""
    private val fail = """{"do":"fail","say":"I could not do that."}"""

    /** Gives its prepared replies one after another, the last one again and again. */
    private class Planner(vararg val replies: String, override val room: Int = 9000) : Brain {
        override val name = "Prepared"
        override val sees = true
        val asked = mutableListOf<String>()
        val pictures = mutableListOf<ByteArray?>()
        var meanwhile: () -> Unit = {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            pictures += picture
            meanwhile()
            return replies[minOf(asked.size, replies.size) - 1].also(onText)
        }
        override fun fresh() {}
    }

    private fun pilot(phone: FakePhone, plan: Brain? = null, yes: Boolean = true) =
        Pilot(phone, phone, { plan }, { null }, { holds += it.question; yes })

    private val done = """{"do":"done","expect":[{"shows":"10:00"}],"say":"All of it is done."}"""

    @Test fun `what a service says itself needs no proof from the screen and nothing more is claimed`() = runBlocking {
        val timer = """{"do":"timer","minutes":10}"""
        val phone = FakePhone(listOf(next)).apply { onServe = { "The timer is running." } }
        var result = pilot(phone, Planner(timer + "\n" + done)).run("Do the thing with the ten minutes")
        assertEquals(Status.DONE to "The timer is running.", result.status to result.say)
        result = pilot(phone, Planner(timer + "\n{\"do\":\"look\"}", done)).run("Do the thing with the ten minutes")
        assertEquals(Status.DONE to "The timer is running.", result.status to result.say)
        // It forgets the ending, and a step that did not work goes well the second time.
        for (plan in listOf(listOf(timer, done), listOf("""{"do":"timer"}""", timer + "\n" + done), listOf("Setting it.$timer", done))) {
            result = pilot(phone, Planner(*plan.toTypedArray())).run("Do the thing with the ten minutes")
            assertEquals("$plan", Status.DONE to "The timer is running.", result.status to result.say)
        }
        assertEquals(5, phone.served.size)
        // With a press in it the page has to show what came of it, and so does a service that said nothing.
        for (plan in listOf(press + "\n" + timer, timer + "\n" + press)) {
            result = pilot(phone, Planner(plan + "\n" + done, done)).run("Do the thing with the ten minutes")
            assertEquals(plan, Status.UNPROVEN, result.status)
        }
        phone.onServe = { "" }
        assertEquals(Status.UNPROVEN, pilot(phone, Planner(timer + "\n" + done, done)).run("Do the thing with the ten minutes").status)
    }

    @Test fun `a question that ends with a timer gets its answer and the timer is not started twice`() = runBlocking {
        val timer = """{"do":"timer","minutes":6}"""
        val end = """{"do":"done","expect":[{"shows":"6:00"}],"say":"There are 6 people, and a 6-minute timer is running."}"""
        val phone = FakePhone(listOf(next)).apply { onServe = { "The timer is running: 6 minutes." }; onPress = { rows = listOf(Row(5, Kind.TEXT, "Sam")) } }
        var result = pilot(phone, Planner(press + "\n" + timer + "\n" + end)).run("How many people are in my contacts? Start a timer for that many minutes")
        assertEquals(Status.ANSWER to "There are 6 people, and a 6-minute timer is running.", result.status to result.say)
        assertEquals(1, phone.served.size)
        // Without a question the page still has to prove the rest, and what the phone confirmed is told with it.
        phone.rows = listOf(next)
        result = pilot(phone, Planner(press + "\n" + timer + "\n" + end, end)).run("Press next and start a timer for 6 minutes")
        assertEquals(Status.UNPROVEN to "The timer is running: 6 minutes. I could not confirm the rest.", result.status to result.say)
        assertEquals(2, phone.served.size)
        // A press after the timer: nobody knows what came of it.
        phone.rows = listOf(next)
        assertEquals(Status.UNPROVEN, pilot(phone, Planner(timer + "\n" + press + "\n" + end, end)).run("How many people are in my contacts? Start a timer for that many minutes").status)
    }

    @Test fun `what could not be checked is named`() = runBlocking {
        val phone = FakePhone(listOf(next)).apply { onPress = { throw Unsure(Line(Line.Key.UNCERTAIN)) } }
        val result = pilot(phone, Planner(press)).run("Do the thing with the ten minutes")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(result.say, result.say.endsWith("Please check the screen.\nTried, not confirmed: Pressed Next"))
        assertFalse(result.aloud, "Pressed" in result.aloud)
        assertEquals(listOf("Tried, not confirmed: Pressed Next"), result.steps)
    }

    @Test fun `whoever goes by ear hears the names behind the numbers, and nothing keeps them`() = runBlocking {
        val phone = FakePhone(listOf(next, Row(3, Kind.BUTTON, "Send to Mia")))
        val seen = pilot(phone).run("Show numbers")
        assertEquals("Which number?", seen.say)
        assertFalse(seen.localOnly)
        val heard = Pilot(phone, phone, { null }, { null }, { false }, byEar = { true }).run("Show numbers")
        assertEquals("Which number? 1, Next. 2, Send to Mia.", heard.say)
        assertTrue(heard.localOnly)
        assertEquals("" to "Which number?", heard.aloud to heard.english)
    }

    @Test fun `closing words on the first step of a longer request finish nothing`() = runBlocking {
        val open = """{"do":"open","app":"Contacts","say":"Opened Contacts."}"""
        val wifi = """{"do":"settings","page":"wifi","say":"Wi-Fi is on."}"""
        val search = """{"do":"go","url":"https://www.google.com/search?q=museum+opening+hours","say":"Here it is."}"""
        fun phone() = FakePhone(listOf(next)).apply { installed = listOf(AppInfo("Contacts", "example.contacts")); onServe = { "" } }
        for ((goal, first) in listOf("Rename Mia to Mira in Contacts" to open, "Open Contacts and call Mia" to open, "Turn the wifi on" to wifi, "Look up when the museum opens" to search)) {
            val planner = Planner(first, fail)
            val result = pilot(phone(), planner).run(goal)
            assertEquals(goal, 2, planner.asked.size)
            assertEquals(goal, Status.FAIL, result.status)
        }
        // The same again gets nobody any further.
        val stuck = phone()
        assertEquals(Status.UNPROVEN, pilot(stuck, Planner(open)).run("Rename Mia to Mira in Contacts").status)
        assertEquals(listOf("open Contacts"), stuck.did)
        // Here getting there is all of it. A draft is the goal itself.
        for ((goal, first) in listOf("I would like you to take me over to Contacts now" to open, "I want to see the Wi-Fi settings page" to wifi, "Would you get me to Google please" to search,
            "Let Mia know that I am late" to """{"do":"message","to":"2025550111","text":"I am late","say":"Drafted."}""")) {
            val planner = Planner(first, fail)
            val result = pilot(phone(), planner).run(goal)
            assertEquals(goal, 1, planner.asked.size)
            assertEquals(goal, Status.DONE, result.status)
        }
    }

    @Test fun `a forgotten ending is no failure and the same press again is one`() = runBlocking {
        val scroll = """{"do":"scroll","way":"down"}"""
        fun phone() = FakePhone(listOf(next, Row(9, Kind.TEXT, "Choose an item"))).apply { onPress = { rows = listOf(next, Row(9, Kind.TEXT, "Selected 42")) } }
        val chosen = """{"do":"done","expect":[{"shows":"Selected 42"}],"say":"Picked it."}"""
        var phone = phone()
        var planner = Planner("Scrolling.$scroll", scroll, scroll, scroll, press, chosen)
        var result = pilot(phone, planner).run("Scroll down to item 42 and pick it")
        assertEquals(Status.DONE to "Picked it.", result.status to result.say)
        assertEquals(6, planner.asked.size)
        assertFalse("ending" in planner.asked[0])
        assertTrue(planner.asked.drop(1).all { "had no ending" in it && "problem" !in it })
        // Once a press changed nothing on the page, it is not made again. One that only talks ends after three.
        phone = phone(); planner = Planner(press)
        result = pilot(phone, planner).run("Scroll down to item 42 and pick it")
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(2, phone.did.size)
        // Two teas are the same press twice. It does not go on for ever.
        fun shop() = FakePhone(listOf(next, Row(9, Kind.TEXT, "Tea x 0"))).apply { onPress = { rows = listOf(next, Row(9, Kind.TEXT, "Tea x ${did.size}")) } }
        phone = shop()
        result = pilot(phone, Planner(press, press, """{"do":"done","expect":[{"shows":"Tea x 2"}],"say":"Two teas."}""")).run("Put two teas in the basket")
        assertEquals(Triple(Status.DONE, "Two teas.", 2), Triple(result.status, result.say, phone.did.size))
        phone = shop()
        assertEquals(Status.UNPROVEN, pilot(phone, Planner(press)).run("Put two teas in the basket").status)
        assertEquals(5, phone.did.size)
        // Never a second timer, and never the same words once more.
        phone = FakePhone(listOf(next)).apply { onServe = { "The timer is running." } }
        val timer = """{"do":"timer","minutes":10}"""
        assertEquals(Status.UNPROVEN, pilot(phone, Planner(timer)).run("Do the thing with the ten minutes").status)
        assertEquals(1, phone.served.size)
        phone.served.clear()
        assertEquals(Status.DONE, pilot(phone, Planner(timer, timer, done)).run("Do the thing with the ten minutes").status)
        assertEquals(1, phone.served.size)
        phone = phone(); planner = Planner("I am on it.")
        assertEquals(Status.UNPROVEN, pilot(phone, planner).run("Scroll down to item 42 and pick it").status)
        assertEquals(0 to 3, phone.did.size to planner.asked.size)
        // It never goes on for ever.
        planner = Planner(scroll)
        assertEquals(Status.UNPROVEN, pilot(phone(), planner).run("Scroll down to item 42 and pick it").status)
        assertEquals(12, planner.asked.size)
    }

    @Test fun `a scroll at the end of a page takes nothing back from the one before`() = runBlocking {
        fun down(way: String) = """{"do":"scroll","way":"$way"}"""
        val end = """{"do":"done","expect":[{"shows":"Item 42"}],"say":"That is the end."}"""
        fun phone(first: String) = object : FakePhone(listOf(next, Row(9, Kind.TEXT, first))) {
            override fun scroll(way: Way, row: Row?) { super.scroll(way, row); rows = listOf(next, Row(9, Kind.TEXT, "Item 42")) }
        }
        val planner = Planner(down("down"), down("bottom"), end)
        val result = pilot(phone("Item 7"), planner).run("Go to the very end of this list for me")
        assertEquals(Triple(Status.DONE, "That is the end.", 3), Triple(result.status, result.say, planner.asked.size))
        // Nothing moved at all, so nothing is new.
        assertEquals(Status.UNPROVEN, pilot(phone("Item 42"), Planner(down("down"), down("bottom"), end)).run("Go to the very end of this list for me").status)
    }

    @Test fun `a field may take a moment until it tells what was written`() = runBlocking {
        for ((late, status) in listOf(3 to Status.DONE, 1_000 to Status.UNPROVEN)) {
            var reads = 0
            val phone = FakePhone(listOf(field.copy(value = "Pebble"), next))
            phone.onRead = { if (did.isNotEmpty()) { rows = listOf(field.copy(value = if (reads++ >= late) "Hello Mia" else "Pebble"), next) } }
            val result = pilot(phone, Planner(write + "\n" + """{"do":"done","expect":[{"id":2,"value":"Hello Mia"}],"say":"Written."}""")).run("Change the note")
            assertEquals("$late", status, result.status)
            assertEquals(1, phone.did.size)
        }
    }

    @Test fun `an alarm repeats only on days that are days`() = runBlocking {
        val phone = FakePhone(listOf(next)).apply { onServe = { "Alarm set." } }
        fun alarm(days: String) = """{"do":"alarm","time":"07:10","days":$days}"""
        for (wrong in listOf("[\"weekday\"]", "[\"mon\",\"x\"]", "\"mon\"", "[1]", "[\"mo\"]")) {
            pilot(phone, Planner(alarm(wrong), fail)).run("Wake me on some days")
            assertTrue(wrong, phone.served.isEmpty())
        }
        val result = pilot(phone, Planner(alarm("[\"mon\",\"Friday\"]") + "\n" + done)).run("Wake me on some days")
        assertEquals("Alarm set.", result.say)
        assertEquals(setOf(java.time.DayOfWeek.MONDAY, java.time.DayOfWeek.FRIDAY), phone.served.single().days)
        assertEquals("Set an alarm for 07:10 (Mon, Fri)", phone.served.single().toldLine(null).toString())
        assertEquals(emptySet<java.time.DayOfWeek>(), Step("do" to "alarm", "time" to "07:10").days)
    }

    @Test fun `typing stops if the selection moves within the same field`() = runBlocking {
        val phone = FakePhone(listOf(field.copy(value = "Tom and Mia"))).apply { focus = 2; selection = "Tom" }
        val planner = Planner("""{"do":"type","text":"Priya"}""", fail)
        planner.meanwhile = { phone.selection = "Mia" }
        pilot(phone, planner).run("Change the selected name")
        assertTrue("Tom" in planner.asked.first())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a screen that becomes private while being read is never photographed`() = runBlocking {
        val phone = FakePhone().apply {
            photo = byteArrayOf(1)
            onRead = { closed = "Private." }
        }
        assertEquals(Status.FAIL, pilot(phone).run("take a screenshot").status)
        assertTrue(phone.reads > 0)
        assertEquals(0, phone.pictures)
    }

    @Test fun `a picture taken across a window change is neither saved nor sent to the planner`() = runBlocking {
        val phone = object : FakePhone(listOf(next)) {
            override suspend fun picture(keep: Boolean): ByteArray? {
                key++
                return super.picture(keep)
            }
        }.apply { photo = byteArrayOf(1) }
        assertEquals(Status.FAIL, pilot(phone).run("take a screenshot").status)
        assertEquals(1, phone.pictures)
        assertTrue(phone.served.isEmpty())

        val planner = Planner("""{"do":"see"}""", fail)
        pilot(phone, planner).run("Go on")
        assertEquals(2, phone.pictures)
        assertEquals(1, planner.asked.size)
        assertTrue(planner.pictures.all { it == null })
    }

    @Test fun `a locked place stays shut in any language, under a translated name and for a model`() = runBlocking {
        for ((goal, label) in listOf("Open Secure Folder" to "Secure Folder", "Öffne Sicherer Ordner" to "Sicherer Ordner",
            "Abre Carpeta segura" to "Carpeta segura", "Ouvre Dossier sécurisé" to "Dossier sécurisé")) {
            val phone = FakePhone().apply { installed = listOf(AppInfo(label, "com.samsung.knox.securefolder"), AppInfo("Maps", "example.maps")) }
            val rules = pilot(phone).run(goal)
            assertFalse(goal, rules.usedModel)
            val planner = Planner("""{"do":"open","app":"$label","say":"Opened."}""")
            val model = pilot(phone, planner).run("Check my papers")
            assertEquals(goal, 1, planner.asked.size)
            for (result in listOf(rules, model)) {
                assertEquals(goal, Status.FAIL, result.status)
                assertTrue(result.say, "Open $label yourself" in result.say)
            }
            assertTrue(goal, phone.did.isEmpty() && holds.isEmpty())
        }
    }

    @Test fun `the icon of a locked place is not pressed, a button about a password is`() = runBlocking {
        val apps = listOf(AppInfo("Sicherer Ordner", "com.samsung.knox.securefolder"), AppInfo("Samsung Pass", "com.samsung.android.samsungpass"), AppInfo("Maps", "example.maps"))
        for ((label, shut) in listOf("Sicherer Ordner" to true, "Samsung Pass" to true, "Samsung Pass, 2 notifications" to true, "Maps" to false, "Forgot password?" to false, "Next" to false)) {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, label))).apply { installed = apps }
            val result = pilot(phone, Planner(press, fail)).run("Look around")
            assertEquals(label, !shut, "press $label" in phone.did)
            if (shut) assertTrue(result.say, "yourself. I stay out of passwords" in result.say)
        }
    }

    @Test fun `an email and a contact show their details and wait for a yes, on a screen that cannot be read too`() = runBlocking {
        for ((goal, detail) in listOf("draft an email to mia@example.org subject Trip text See you at six" to "See you at six",
            "add a new contact Mia with phone number +12025550111" to "+12025550111")) {
            for (readable in listOf(true, false)) for (yes in listOf(false, true)) {
                holds.clear()
                val phone = FakePhone().apply { if (!readable) front = null }
                val result = pilot(phone, yes = yes).run(goal)
                assertFalse(goal, result.usedModel)
                assertTrue("$goal: $holds", detail in holds.single())
                assertEquals(goal, if (yes) Status.DONE else Status.DECLINED, result.status)
                assertEquals(goal, if (yes) 1 else 0, phone.served.size)
            }
        }
    }

    @Test fun `in another language an email or a contact is left to the model, which has no such step`() = runBlocking {
        for (goal in listOf("Schreib eine E-Mail an mia@example.org mit dem Betreff Reise und dem Text Bis um sechs", "Neuer Kontakt Mia +12025550111",
            "Escribe un correo a mia@example.org con el asunto Viaje", "Añade un contacto nuevo Mia +12025550111")) {
            val phone = FakePhone(listOf(next))
            val planner = Planner("""{"do":"app","kind":"email","to":"mia@example.org","subject":"Reise","text":"Bis um sechs"}""",
                """{"do":"app","kind":"contact","name":"Mia","number":"+12025550111"}""", fail)
            assertTrue(goal, pilot(phone, planner).run(goal).usedModel)
            assertEquals(goal, 3, planner.asked.size)
            assertTrue(goal, phone.did.isEmpty() && phone.served.isEmpty())
        }
    }

    @Test fun `a control that was not on the model's list is never pressed`() = runBlocking {
        val phone = FakePhone((1..30).map { Row(it, Kind.BUTTON, "Page $it") })
        val planner = Planner("""{"do":"click","id":30}""", fail, room = 400)
        pilot(phone, planner).run("Go on")
        assertFalse("[30]" in planner.asked.first())
        assertTrue("[1]" in planner.asked.first())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `the same button on another page is not the button that was meant`() = runBlocking {
        val phone = FakePhone(listOf(next))
        val planner = Planner(press, fail)
        planner.meanwhile = { phone.key++ }
        pilot(phone, planner).run("Go on")
        assertEquals(2, planner.asked.size)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a password box is not filled in and no picture of it is taken`() = runBlocking {
        val box = Row(2, Kind.FIELD, "Entry", "example", secret = true)
        for (step in listOf(write, """{"do":"click","id":2}""", """{"do":"type","text":"Hello"}""")) {
            val phone = FakePhone(listOf(next, box)).apply { focus = 2; photo = byteArrayOf(1) }
            val planner = Planner("""{"do":"see"}""", step, fail)
            pilot(phone, planner).run("Fill this in")
            assertEquals(step, 3, planner.asked.size)
            assertTrue(step, phone.did.isEmpty())
            assertEquals(step, 0, phone.pictures)
            assertTrue(step, planner.pictures.all { it == null } && planner.asked.none { "example" in it })
        }
    }

    @Test fun `a sign-in code never stands in a question to the model, even when an error repeats it`() = runBlocking {
        val phone = FakePhone(listOf(next, field, Row(3, Kind.TEXT, "Your verification code is 482913")))
        phone.onPress = { dialog = listOf("The verification code 482913 has expired") }
        val planner = Planner(press, fail)
        pilot(phone, planner).run("Go on")
        assertEquals(2, planner.asked.size)
        assertTrue(planner.asked.all { "(hidden code)" in it && "482913" !in it })
    }

    @Test fun `an error on the same page stops the steps that were still to come`() = runBlocking {
        val phone = FakePhone(listOf(next, field))
        phone.onPress = { rows += Row(3, Kind.TEXT, "Could not save") }
        val planner = Planner(press + write, fail)
        pilot(phone, planner).run("Go on and write a note")
        assertEquals(listOf("press Next"), phone.did)
        assertTrue("Could not save" in planner.asked.last())
    }

    @Test fun `an error that comes late cannot be called done`() = runBlocking {
        val phone = FakePhone(listOf(next))
        var pressed = 0
        phone.onPress = { pressed = reads }
        phone.onRead = { if (pressed > 0 && reads == pressed + 2) rows += Row(3, Kind.TEXT, "Payment failed") }
        val planner = Planner("""$press{"do":"done","expect":[{"changed":0}],"say":"All done."}""", fail)
        assertEquals(Status.FAIL, pilot(phone, planner).run("Go on").status)
        assertTrue("Payment failed" in planner.asked.last())
    }

    @Test fun `a yes that could not be used is not followed by another try`() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send"), Row(2, Kind.TEXT, "To: Priya"), Row(3, Kind.AREA, "Message", "Hello")))
        phone.onPress = { throw Trouble("That button went away.") }
        val planner = Planner(press)
        assertEquals(Status.FAIL, pilot(phone, planner).run("Send it").status)
        assertEquals(listOf("press Send"), phone.did)
        assertEquals(1, holds.size)
        assertEquals(1, planner.asked.size)
    }

    @Test fun `a model gets nothing done with a grey button, half a screen or none`() = runBlocking {
        val grey = FakePhone(listOf(next.copy(enabled = false)))
        pilot(grey, Planner(press, fail)).run("Go on")
        val half = FakePhone(listOf(next)).apply { partial = true }
        pilot(half, Planner("""{"do":"message","to":"Tom","text":"Hello"}""", fail)).run("Go on")
        val none = FakePhone().apply { front = null }
        pilot(none, Planner("""{"do":"go","url":"https://example.org"}""", fail)).run("Go on")
        for (phone in listOf(grey, half, none)) assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        assertTrue(holds.isEmpty())
    }

    @Test fun `a page that is still loading after a press is looked at again`() = runBlocking {
        var blind = 0
        val phone = object : FakePhone(listOf(next)) {
            override fun current(): Screen? = if (blind-- > 0) throw Trouble("I cannot check which web page is open here.") else super.current()
        }
        phone.onPress = { blind = 3; rows = listOf(Row(5, Kind.TEXT, "Next train 10:00")) }
        val result = pilot(phone, Planner(press + done)).run("Go on")
        assertEquals(result.say, Status.DONE, result.status)
        assertEquals(listOf("press Next"), phone.did)
        val never = object : FakePhone(listOf(next)) {
            override fun current(): Screen? = if (did.isNotEmpty()) throw Trouble("Not readable.") else super.current()
        }
        assertEquals(Status.UNPROVEN, pilot(never, Planner(press + done)).run("Go on").status)
        assertEquals(listOf("press Next"), never.did)
    }

    @Test fun `a countdown goes on between the answer and the check`() = runBlocking {
        val tea = Row(1, Kind.BUTTON, "Add tea"); val timer = "{\"do\":\"timer\",\"minutes\":4}"; val look = "{\"do\":\"look\"}"
        fun left(n: Int) = "3:%02d, 3 minutes %d seconds remaining".format(n, n)
        fun phone(name: (Int) -> String) = FakePhone(listOf(tea)).apply {
            var n = 0
            onServe = { rows = listOf(Row(2, Kind.TEXT, "4m Timer"), Row(3, Kind.TEXT, name(0)), Row(4, Kind.PROGRESS, "", "98.0")); n = 1; "The timer is running." }
            onRead = { if (n > 0) { rows = listOf(rows[0], rows[1].copy(label = name(n)), rows[2].copy(value = "${98 - n}.0")); n++ } }
        }
        fun end(saw: String) = "{\"do\":\"done\",\"expect\":[{\"shows\":\"4m Timer\"},{\"shows\":\"$saw\"}],\"say\":\"Tea is in and the timer runs.\"}"
        // The brain says what it just read on the page.
        class Reader(val also: String = "") : Brain {
            var turn = 0
            override val name = "Reader"
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                val say = if (turn++ == 0) "{\"do\":\"click\",\"id\":1}$timer$look" else end(also.ifEmpty { Regex("\"([^\"]*(?:remaining|in the basket))\"").find(text)?.groupValues?.get(1) ?: "nothing" })
                return say.also(onText)
            }
        }
        val good = pilot(phone { left(59 - it) }, Reader()).run("Put a tea in and set a timer for four minutes")
        assertEquals(Status.DONE to "Tea is in and the timer runs.", good.status to good.say)
        // A time that never stood there proves nothing, and neither does a number that is no clock.
        assertEquals(Status.UNPROVEN, pilot(phone { left(59 - it) }, Reader("1:07")).run("Put a tea in and set a timer for four minutes").status)
        assertEquals(Status.UNPROVEN, pilot(phone { "$it teas in the basket" }, Reader()).run("Put a tea in and set a timer for four minutes").status)
    }

    @Test fun `after only looking around the phone's own word on a timer is proof enough`() = runBlocking {
        val wrong = "{\"do\":\"done\",\"expect\":[{\"shows\":\"no such thing\"}],\"say\":\"Three people. The timer is set.\"}"
        val home = "{\"do\":\"key\",\"keys\":\"home\"}"
        val timer = "{\"do\":\"timer\",\"minutes\":3}"
        fun phone() = FakePhone(listOf(next)).apply { onServe = { "The timer is running." }; onKey = { rows = listOf(Row(7, Kind.TEXT, "Clock")) } }
        val quiet = pilot(phone(), Planner(home + timer + wrong)).run("Go home and set a timer for as many minutes as it shows")
        assertEquals("The timer is running.", quiet.say)
        assertEquals(Status.DONE, quiet.status)
        // Something was pressed: then the page has to show it.
        val pressed = pilot(phone().apply { onPress = { rows = listOf(Row(8, Kind.TEXT, "Other")) } }, Planner(press + timer + wrong)).run("Press next and set a timer for as many minutes as it shows")
        assertEquals(Status.UNPROVEN, pressed.status)
        // A tab only shows another page, and two timers are told in one sentence.
        val tab = Row(1, Kind.TAB, "Timer")
        val both = pilot(FakePhone(listOf(tab)).apply { onServe = { "The timer is running." }; onPress = { rows = listOf(tab.copy(selected = true), Row(8, Kind.TEXT, "No timers")) } },
            Planner(press + timer + timer + wrong)).run("Start two timers, one for 3 minutes and one for 3 minutes more")
        assertEquals("The timer is running.", both.say)
        assertEquals(Status.DONE, both.status)
    }

    @Test fun `a model that answers instead of ending is told how to say that it cannot be done`() = runBlocking {
        val planner = Planner("{\"do\":\"key\",\"keys\":\"home\"}{\"do\":\"answer\",\"say\":\"I cannot feed your cat.\"}", fail)
        val phone = FakePhone(listOf(next)).apply { onKey = { rows = listOf(Row(7, Kind.TEXT, "Clock")) } }
        assertEquals(Status.FAIL, pilot(phone, planner).run("Feed my cat").status)
        assertTrue(planner.asked.last(), "end with fail" in planner.asked.last())
    }

    @Test fun `it gives up after twelve looks and after sixty steps`() = runBlocking {
        val looking = Planner("""{"do":"look"}""")
        assertEquals(Status.UNPROVEN, pilot(FakePhone(listOf(next)), looking).run("Go on").status)
        assertEquals(12, looking.asked.size)
        val busy = pilot(FakePhone(listOf(next)), Planner("""{"do":"wait","seconds":0}""".repeat(70) + fail)).run("Go on")
        assertEquals(Status.UNPROVEN, busy.status)
        assertEquals(60, busy.steps.size)
    }

    @Test fun `a second request does not start while one is still running`() = runBlocking {
        val started = CompletableDeferred<Unit>()
        val phone = FakePhone(listOf(next))
        val silent = object : Brain {
            override val name = "Silent"
            override val room = 9000
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String { started.complete(Unit); awaitCancellation() }
            override fun fresh() {}
        }
        val pilot = pilot(phone, silent)
        val first = async { pilot.run("Write to Mia") }
        withTimeout(2000) { started.await() }
        val second = withTimeout(2000) { pilot.run("press next") }
        assertEquals(Status.FAIL, second.status)
        assertTrue(second.say, "still working" in second.say)
        assertTrue(phone.did.isEmpty())
        pilot.halt()
        assertEquals(Status.STOPPED, withTimeout(2000) { first.await() }.status)
    }
}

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

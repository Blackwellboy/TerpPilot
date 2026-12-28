package terp.core

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

class PilotDestinationTest {
    @Test fun `direct settings names and right now still respect an app control`() = runBlocking {
        for ((goal, label) in listOf("Open Battery Saver" to "Battery saver", "Open the Wi-Fi settings right now" to "Wi-Fi settings")) {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, label)))
            assertNotEquals(goal, Status.DONE, pilot(phone).run(goal).status)
            assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
        }
    }

    @Test fun `a quoted refusal belongs only to the exact draft`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send")))
        val goal = "Draft a text to 2025550111 saying “Never send it”"
        val step = Step("do" to "message", "to" to "2025550111", "text" to "Never send it")
        assertNotNull(Gate.ruledOut(Step("do" to "click", "id" to 1), phone, goal))
        // Another draft is only a draft too: nothing goes out before somebody sends it.
        assertNull(Gate.ruledOut(Step("do" to "message", "to" to "2025550112", "text" to "Never send it"), phone, goal))
        assertNotNull(Gate.ruledOut(step, phone, "$goal . Don't text"))
        assertNull(Gate.ruledOut(step, phone, goal))
    }

    @Test fun `a scrolled Practice draft cannot silently lose its recipient`() = runBlocking {
        val draft = Row(1, Kind.FIELD, "Message", "See you soon")
        val send = Row(2, Kind.BUTTON, "Send", code = "send_button")
        val phone = FakePhone(listOf(draft, send), "Practice", "com.onlyterp.practice")
        val holds = mutableListOf<Event.Hold>()
        Pilot(phone, phone, { null }, { null }, { holds += it; true }).run("Press Send")
        val warning = "I cannot see who this goes to."
        assertTrue(warning in holds.single().question && draft.value in holds.single().question)
        assertEquals(Event.Hold.Action.NONE, holds.single().action)
        assertTrue(phone.did.isEmpty())
        val click = Step("do" to "click", "id" to 2)
        for (label in listOf("Send", "SEND", "")) {
            phone.rows = listOf(draft, send.copy(label = label))
            assertTrue(warning in Gate.risk(click, phone)!!)
            phone.rows += Row(3, Kind.TEXT, "Priya", code = "chat_title")
            val visible = Gate.risk(click, phone)!!
            assertTrue("Priya" in visible && warning !in visible)
        }
    }

    @Test fun `a refusal stops every consequential press`() = runBlocking {
        for ((label, detail) in listOf("Send" to "To: Mia", "Buy" to "Total $12", "Delete" to "Report.pdf", "Call" to "2025550111")) {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, label), Row(2, Kind.TEXT, detail), Row(3, Kind.AREA, "Message", "Hello")))
            val holds = mutableListOf<Event.Hold>()
            val result = Pilot(phone, phone, { null }, { null }, { holds += it; false }).run("Tap $label")
            assertEquals(label, Status.DECLINED, result.status)
            assertEquals(1, holds.size)
            assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        }
    }

    @Test fun `dropping the article must not pick between two switches`() {
        val phone = FakePhone(listOf(Row(1, Kind.CHECKBOX, "Dark theme", selected = false), Row(2, Kind.CHECKBOX, "The dark theme", selected = false)))
        assertNull(Reflexes.read("Turn on the dark theme", phone, emptyList()))
    }

    private fun pilot(phone: FakePhone) = Pilot(phone, phone, { null }, { null }, { false })
    private fun items(first: Int) = (0..2).map { Row(it + 1, Kind.BUTTON, "Item " + (first + it)) }
    private val find = "Find item 7 in this list and select it."

    @Test fun `quick scrolls wait for the moving rows and stop cancels the next one`() = runBlocking {
        for (stop in listOf(false, true)) {
            val moving = CompletableDeferred<Unit>()
            val phone = object : FakePhone(items(1)) {
                var frame = 0
                override fun scroll(way: Way, row: Row?) {
                    if (did.isNotEmpty()) assertEquals(6, frame)
                    super.scroll(way, row)
                    onRead = {
                        if (frame < 6) rows = items(++frame + 1)
                        moving.complete(Unit)
                    }
                }
            }
            val driver = pilot(phone)
            val result = async { driver.run("scroll down then scroll up") }
            withTimeout(3000) { moving.await() }
            if (stop) driver.halt()
            assertEquals(if (stop) Status.STOPPED else Status.DONE, result.await().status)
            assertEquals(if (stop) listOf("scroll down") else listOf("scroll down", "scroll up"), phone.did)
        }
    }

    @Test fun `a page with a clock in it can still be scrolled`() = runBlocking {
        val phone = object : FakePhone(items(1)) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                var ticks = 0
                onRead = { rows = items(4) + Row(9, Kind.TEXT, "12:00:" + (10 + ticks++)) }
            }
        }
        assertEquals(Status.DONE, pilot(phone).run("scroll down").status)
        assertEquals(listOf("scroll down"), phone.did)
    }

    @Test fun `read each settled page again even if Android recycles every row`() = runBlocking {
        val phone = object : FakePhone(items(1)) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                rows = items(3)
                onRead = { rows = items(5); onRead = {} }
            }
        }
        phone.onPress = { rows += Row(8, Kind.TEXT, "Selected 7") }
        assertEquals(Status.DONE, pilot(phone).run(find).status)
        assertEquals(listOf("scroll down", "press Item 7"), phone.did)
    }

    @Test fun `a changed list or an ambiguous name never selects a neighbour`() = runBlocking {
        val changed = object : FakePhone(items(1)) {
            override fun scroll(way: Way, row: Row?) { key++; rows = items(6) }
        }
        for (phone in listOf(changed, FakePhone(items(6) + Row(9, Kind.BUTTON, "Item 7")),
            FakePhone(items(6)).apply { partial = true }, FakePhone(items(6)).apply { closed = "Private." })) {
            assertNotEquals(Status.DONE, pilot(phone).run(find).status)
            assertTrue(phone.did.isEmpty())
        }
    }

    @Test fun `selection needs new confirmation for the requested number`() = runBlocking {
        for (label in listOf("Selected 70", "Selected 6", "Selected 7")) {
            val phone = FakePhone(items(6) + Row(8, Kind.TEXT, "Selected 7"))
            phone.onPress = { replace(Row(8, Kind.TEXT, label)) }
            assertEquals(Status.UNPROVEN, pilot(phone).run(find).status)
        }
        val selected = FakePhone(items(7)).apply { onPress = { replace(it.copy(selected = true)) } }
        assertEquals(Status.DONE, pilot(selected).run(find).status)
    }

    @Test fun `the whole request must ask for a selection and even an exact row goes through approval`() = runBlocking {
        val phone = FakePhone(items(6))
        for (trap in listOf("Do not " + find, find + " Then remove it.", "Find item 7 and show it.")) {
            assertNotEquals(Status.DONE, pilot(phone).run(trap).status)
        }
        phone.replace(phone.row(2)!!.copy(code = "send_button"))
        assertEquals(Status.DECLINED, pilot(phone).run(find).status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a translated item label still has to identify just one list`() = runBlocking {
        val translated = items(6).map { it.copy(label = it.label.replace("Item", "Élément")) }
        val phone = FakePhone(translated).apply { onPress = { replace(it.copy(selected = true)) } }
        assertEquals(Status.DONE, pilot(phone).run(find).status)
        assertEquals(listOf("press Élément 7"), phone.did)
        val mixed = FakePhone(translated + Row(9, Kind.BUTTON, "Item 7"))
        assertNotEquals(Status.DONE, pilot(mixed).run(find).status)
        assertTrue(mixed.did.isEmpty())
    }

    private val menu = Row(1, Kind.BUTTON, "Show roots")
    private val drawer = listOf(Row(2, Kind.ROW, "Downloads"), Row(3, Kind.ROW, "Recent"))
    private val downloads = listOf(menu, Row(4, Kind.TEXT, "Files in Downloads", code = "header_title"),
        Row(5, Kind.TEXT, "Downloads"))
    private val recent = listOf(menu, Row(4, Kind.TEXT, "Recent files", code = "header_title"),
        Row(5, Kind.TEXT, "Recent"))
    private fun files(rows: List<Row>) = FakePhone(rows, "Files", "com.android.documentsui")

    @Test fun `an inactive category chip beside the correct title does not change the destination`() = runBlocking {
        for (kind in listOf(Kind.BUTTON, Kind.CHECKBOX)) {
            val chip = Row(9, kind, "Images", selected = false)
            assertEquals(Status.DONE, pilot(files(downloads + chip)).run("Open Downloads").status)
            for (active in listOf(true, null)) {
                val phone = files(downloads + chip.copy(selected = active))
                assertEquals(Status.UNPROVEN, pilot(phone).run("Open Downloads").status)
            }
        }
    }

    @Test fun `one file called Downloads cannot substitute for a navigation list`() = runBlocking {
        val phone = files(listOf(drawer.first()))
        assertNotEquals(Status.DONE, pilot(phone).run("Open Downloads").status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a permanent sidebar does not cover the toolbar or the heading`() = runBlocking {
        val side = drawer.map { it.copy(box = Box(0, 0, 200, 400)) }
        val content = downloads.drop(1).map { it.copy(box = Box(250, 10, 800, 100)) }
        val phone = files(side + content)
        assertEquals(Status.DONE, pilot(phone).run("Open Downloads").status)
        assertTrue(phone.did.isEmpty())
        val covered = files(side + content.map { it.copy(box = Box(100, 10, 800, 100)) })
        assertNotEquals(Status.DONE, pilot(covered).run("Open Downloads").status)
    }

    @Test fun `an exact tap can open a page but selecting still needs a selected item`() = runBlocking {
        for (dialog in listOf(false, true)) {
            fun page() = FakePhone(items(6)).apply {
                onPress = {
                    if (dialog) this.dialog = listOf("Choose a colour") else title = "Item details"
                    rows = listOf(Row(8, Kind.BUTTON, "Blue"))
                }
            }
            val tapped = page()
            val result = pilot(tapped).run("Find item 7 and tap it")
            assertEquals(Status.DONE, result.status)
            assertFalse(result.say.contains("Selected"))
            assertEquals(listOf("press Item 7"), tapped.did)
            assertEquals(Status.UNPROVEN, pilot(page()).run(find).status)
        }
    }

    @Test fun `a translated Downloads heading still needs the right toolbar and no drawer`() = runBlocking {
        val german = downloads.map { if (it.code == "header_title") it.copy(label = "Dateien in Downloads") else it }
        for (request in listOf("Open Downloads", "Zeig mir den Ordner Downloads")) {
            assertEquals(Status.DONE, pilot(files(german)).run(request).status)
            assertNotEquals(Status.DONE, pilot(files(german.dropLast(1))).run(request).status)
            assertNotEquals(Status.DONE, pilot(files(german + drawer)).run(request).status)
        }
    }

    @Test fun `use the roots menu and verify the new heading outside the drawer`() = runBlocking {
        val phone = files(recent)
        phone.onPress = { rows = if (it == menu) recent + drawer else downloads }
        assertEquals(Status.DONE, pilot(phone).run("Open my Downloads folder").status)
        assertEquals(listOf("press Show roots", "press Downloads"), phone.did)
        assertEquals(Status.DONE, pilot(files(recent)).run("Show recent files").status)
    }

    @Test fun `late drawer and folder changes can be proved without repeating a press`() = runBlocking {
        val phone = files(recent)
        phone.onPress = {
            rows = if (it == menu) recent + drawer else downloads
            throw Unsure("Timed out.")
        }
        assertEquals(Status.DONE, pilot(phone).run("Open Downloads").status)
        assertEquals(listOf("press Show roots", "press Downloads"), phone.did)
        val stale = files(recent)
        stale.onPress = { throw Unsure("Timed out.") }
        assertEquals(Status.UNPROVEN, pilot(stale).run("Open Downloads").status)
        assertEquals(listOf("press Show roots"), stale.did)
    }

    @Test fun `a stale page a filter or a drawer entry cannot prove a folder`() = runBlocking {
        for (page in listOf(downloads, recent + drawer, recent + Row(8, Kind.BUTTON, "Images"),
            recent.dropLast(1), recent + Row(8, Kind.ROW, "Downloads"), recent + Row(9, Kind.TEXT, "IMAGES"))) {
            val phone = files(downloads + drawer)
            phone.onPress = { rows = page }
            assertEquals(Status.UNPROVEN, pilot(phone).run("Open Recent").status)
            assertEquals(listOf("press Recent"), phone.did)
        }
    }

    @Test fun `ordinals use a numbered list or our own unchanged numbers`() = runBlocking {
        for ((request, label) in listOf("the third one" to "Item", "Wähle den dritten" to "Eintrag",
            "Elige la tercera" to "Opción", "Choisis le troisième" to "Élément",
            "Escolha o terceiro" to "Item", "Scegli la terza" to "Voce")) {
            val rows = items(1).map { it.copy(label = "$label " + it.id) }
            val phone = FakePhone(rows).apply { onPress = { replace(it.copy(selected = true)) } }
            assertEquals(request, Status.DONE, pilot(phone).run(request).status)
            assertEquals(listOf("press $label 3"), phone.did)

            val options = FakePhone(rows.map { it.copy(label = "Mia") })
            options.onPress = { assertEquals(3, it.id) }
            val assistant = pilot(options)
            assertEquals(Status.ASK, assistant.run("Show numbers").status)
            assertEquals(Status.DONE, assistant.run(request).status)
            assertEquals(listOf("press Mia"), options.did)
        }
    }

    @Test fun `an ordinal outside the offered choices cannot press an unrelated list`() = runBlocking {
        val phone = FakePhone(items(1) + listOf(Row(8, Kind.BUTTON, "Mia"), Row(9, Kind.BUTTON, "Mia")))
        val assistant = pilot(phone)
        assertEquals(Status.ASK, assistant.run("Press Mia").status)
        assertEquals(Status.FAIL, assistant.run("La tercera").status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `partial sequences two lists and negatives cannot choose an ordinal`() = runBlocking {
        for (rows in listOf(items(2), items(1).drop(1), items(1) + Row(9, Kind.BUTTON, "Item 3"),
            items(1) + Row(10, Kind.BUTTON, "Voce 1"))) {
            val phone = FakePhone(rows)
            assertNotEquals(Status.DONE, pilot(phone).run("la terza").status)
            assertTrue(phone.did.isEmpty())
        }
        val phone = FakePhone(items(1))
        for (request in listOf("No elijas la tercera", "the third one then send it", "Nicht den dritten")) {
            assertNotEquals(Status.DONE, pilot(phone).run(request).status)
            assertTrue(phone.did.isEmpty())
        }
    }

    @Test fun `localized numbered rows need a new matching selection`() = runBlocking {
        for ((verb, label) in listOf("Wähle" to "Eintrag", "Elige" to "Elemento", "Sélectionne" to "Élément",
            "Selecione" to "Opção", "Seleziona" to "Voce")) {
            val phone = FakePhone(items(1).map { it.copy(label = "$label " + it.id) })
            phone.onPress = { replace(it.copy(selected = true)) }
            assertEquals(Status.DONE, pilot(phone).run("$verb $label 3").status)
            phone.onPress = { replace(it.copy(label = "$label 20", selected = true)) }
            assertEquals(Status.UNPROVEN, pilot(phone).run("$verb $label 2").status)
        }
    }

    @Test fun `a localized drawer leads to a matching title and heading with inactive chips`() = runBlocking {
        for ((verb, latest, folder) in listOf(
            Triple("Öffne", "Zuletzt verwendet", "Downloads"), Triple("Abre", "Recientes", "Descargas"),
            Triple("Ouvre", "Récents", "Téléchargements"), Triple("Abra", "Recentes", "Transferências"),
            Triple("Apri", "Recenti", "Download"))) {
            val button = menu.copy(label = "☰", box = Box(0, 10, 50, 60))
            val chip = Row(9, Kind.CHECKBOX, "Images", selected = false)
            fun view(name: String) = listOf(button, chip,
                Row(4, Kind.TEXT, name.uppercase(), code = "header_title"),
                Row(5, Kind.TEXT, name, box = Box(60, 10, 300, 60))) +
                if (name == folder) listOf(Row(6, Kind.TEXT, folder, code = "breadcrumb_text")) else emptyList()
            val phone = files(view(latest))
            phone.onPress = {
                rows = if (it == button) rows + listOf(drawer[0].copy(label = folder), drawer[1].copy(label = latest))
                else view(it.name)
            }
            assertEquals(folder, Status.DONE, pilot(phone).run("$verb $folder").status)
            assertEquals(latest, Status.DONE, pilot(phone).run("$verb $latest").status)
            assertEquals(listOf("press ☰", "press $folder", "press ☰", "press $latest"), phone.did)
            phone.replace(chip.copy(selected = true))
            assertEquals(Status.UNPROVEN, pilot(phone).run("$verb $latest").status)
        }
    }

    @Test fun `refusing the handoff never counts as filling a form`() = runBlocking {
        val phone = FakePhone()
        val draft = "Draft a text to 202 555 0111 saying “See you at six.” Leave it unsent."
        val dial = "Put 202 555 0112 in the dialler for me"
        for (goal in listOf(draft, dial)) {
            val result = pilot(phone).run(goal)
            assertEquals(Status.DECLINED, result.status)
            assertTrue(result.say.contains("did not open"))
            assertTrue(result.steps.isEmpty())
        }
        assertEquals(Status.FAIL, pilot(phone).run("$dial, but don’t call.").status)
        assertTrue(phone.served.isEmpty())
        val yes = Pilot(phone, phone, { null }, { null }, { true })
        assertEquals(Status.DONE, yes.run(draft).status)
        assertEquals("See you at six.", phone.served.single().string("text"))
    }

    @Test fun `a changed caption does not prove the switch moved`() = runBlocking {
        val switch = Row(1, Kind.CHECKBOX, "Weekly reminders", selected = false)
        val phone = FakePhone(listOf(switch)).apply { onPress = { rows += Row(2, Kind.TEXT, "Saving") } }
        assertEquals(Status.UNPROVEN, pilot(phone).run("Turn on weekly reminders").status)
        assertEquals(listOf("press Weekly reminders"), phone.did)
        val guard = FakePhone(listOf(switch.copy(label = "Share location")))
        assertEquals(Status.DECLINED, pilot(guard).run("Turn on Share location").status)
        assertTrue(guard.did.isEmpty())
    }

    @Test fun `a page that is built anew by its own switch still proves it`() = runBlocking {
        val switch = Row(1, Kind.CHECKBOX, "Dark theme", selected = false)
        fun phone(then: FakePhone.() -> Unit) = FakePhone(listOf(switch, Row(2, Kind.CHECKBOX, "Night light", selected = false)), "Settings", "com.android.settings").apply {
            title = "Display"
            onPress = { key++; then() }
        }
        val on = phone { rows = listOf(Row(11, Kind.CHECKBOX, "Dark theme", selected = true), Row(12, Kind.CHECKBOX, "Night light", selected = false)) }
        val good = pilot(on)
        assertEquals(Status.DONE, good.run("Turn on dark theme").status)
        assertEquals(listOf("press Dark theme"), on.did)
        // It did not move, it stands there twice, another page came, or somebody asks something first.
        val bad = listOf<FakePhone.() -> Unit>(
            { rows = listOf(Row(11, Kind.CHECKBOX, "Dark theme", selected = false)) },
            { rows = listOf(Row(11, Kind.CHECKBOX, "Dark theme", selected = true), Row(12, Kind.CHECKBOX, "Dark theme", selected = false)) },
            { title = "Battery"; rows = listOf(Row(11, Kind.CHECKBOX, "Dark theme", selected = true)) },
            { dialog = listOf("Turn on dark theme?"); rows = listOf(Row(11, Kind.CHECKBOX, "Dark theme", selected = true)) })
        for ((at, then) in bad.withIndex()) {
            val phone = phone(then)
            assertNotEquals("$at", Status.DONE, pilot(phone).run("Turn on dark theme").status)
            assertEquals("$at", listOf("press Dark theme"), phone.did)
        }
    }

    @Test fun `an app setting takes precedence over the same Android setting`() = runBlocking {
        for ((goal, label) in listOf("Open the notification settings" to "Notification settings",
            "Where can I change my location? Show me." to "Location",
            "Where can I change my apps? Show me." to "Apps")) {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, label)))
            assertNotEquals(Status.DONE, pilot(phone).run(goal).status)
            assertTrue(phone.served.isEmpty())
            assertTrue(phone.did.isEmpty())
            phone.rows = emptyList()
            assertEquals(Status.DONE, pilot(phone).run(goal).status)
            assertEquals("settings", phone.served.single().act)
        }
        // Inside Android's own Settings the same row is no other place.
        val own = FakePhone(listOf(Row(1, Kind.ROW, "Bluetooth")), pack = "com.android.settings")
        assertEquals(Status.DONE, pilot(own).run("Open the Bluetooth settings").status)
        assertEquals("settings", own.served.single().act)
    }
}

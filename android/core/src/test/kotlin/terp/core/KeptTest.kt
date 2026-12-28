package terp.core

import org.junit.Assert.*
import org.junit.Test

class KeptTest {
    private val store = MemoryStore()
    private val settings = Settings(store)
    private var now = 100L * 86_400_000
    private val history = History(store) { now }
    private fun entry(said: String = "Open Maps") =
        History.Entry(now, said, Status.DONE, "Here it is.", listOf("Opened Maps"), "local")

    @Test fun `settings remember every choice and reject unsafe addresses before writing`() {
        assertEquals(Settings.All(), settings.all)
        val chosen = Settings.All(
            Settings.BrainKind.ADDRESS, "http://192.168.1.20:8080/v1", "local", true, true, false,
            "https://listen.example.org", "http://127.0.0.1:8081", false, "es", 7, true
        )
        settings.all = chosen
        assertEquals(chosen, Settings(store).all)
        assertEquals(chosen.addressKey(), chosen.copy(address = " " + chosen.address + "/ ").addressKey())
        assertNotEquals(chosen.addressKey(), chosen.copy(address = "https://example.org").addressKey())
        for (bad in listOf("https://name:unsafe@example.org", "https://example.org?key=unsafe",
            "https://example.org/#unsafe", "http://example.org", "not an address", "file:///unsafe")) {
            for (change in listOf(chosen.copy(address = bad), chosen.copy(earsAddress = bad), chosen.copy(voiceAddress = bad))) {
                assertThrows(Trouble::class.java) { settings.all = change }
                assertEquals(chosen, settings.all)
                assertFalse(store.read("settings")!!.contains("unsafe"))
            }
        }
    }

    @Test fun `damaged settings never enable pictures or network access or history`() {
        settings.all = Settings.All(brain = Settings.BrainKind.ANTHROPIC, pictures = true, nearEars = false)
        val good = store.read("settings")!!
        for (bad in listOf("{", "{}", "", good.replace("30", "31"), good.dropLast(1))) {
            store.write("settings", bad)
            assertEquals(Settings.All(speaks = false, historyDays = 0), settings.all)
            history.add(entry())
            assertTrue(history.all.isEmpty())
        }
    }

    @Test fun `notes keep only distinct facts and forget only the full fact`() {
        val notes = Notes(store)
        notes.add("  Tea\nfor Priya ")
        notes.add("tea for Priya")
        notes.add("Mia likes \"coffee\"")
        val again = Notes(store)
        assertEquals(listOf("Tea for Priya", "Mia likes \"coffee\""), again.all)
        assertFalse(again.remove("Tea"))
        assertTrue(again.remove("tea for priya"))
        assertEquals(listOf("Mia likes \"coffee\""), notes.all)
        assertThrows(Trouble::class.java) { notes.add(" ") }
    }

    @Test fun `a deleted routine comes back where it stood, unless its name is taken`() {
        val routines = Routines(store)
        val all = listOf("Morning", "Lunch", "Bedtime").map { Routines.Routine(it, listOf("Open Maps")) }
        all.forEach(routines::save)
        assertTrue(routines.remove("Lunch"))
        assertTrue(routines.restore(all[1], 1))
        assertEquals(all, Routines(store).all)
        assertFalse("it is there already", routines.restore(all[1], 1))
        assertEquals(all, routines.all)
        assertTrue(routines.remove("Lunch")); assertTrue(routines.remove("Bedtime"))
        assertTrue("the list became shorter", routines.restore(all[2], 7))
        assertEquals(listOf(all[0], all[2]), routines.all)
        store.write("routines", "broken")
        assertThrows(Trouble::class.java) { routines.restore(all[1], 1) }
        assertEquals("broken", store.read("routines"))
    }

    @Test fun `a routine runs only by its own name and a replacement is seen on restart`() {
        val routines = Routines(store)
        val first = Routines.Routine("Leaving home", listOf("Open Maps", "Play music"))
        routines.save(first)
        assertEquals(first, Routines(store).find("Run my leaving home routine."))
        assertNull(routines.find("don't run my leaving home routine"))
        assertNull(routines.find("leaving"))
        val next = first.copy(name = "leaving home", goals = listOf("Open Clock"))
        routines.save(next)
        assertEquals(listOf(next), Routines(store).all)
        assertFalse(routines.remove("leaving"))
        assertTrue(routines.remove("Leaving Home"))
        assertNull(routines.find("leaving home"))
        assertThrows(Trouble::class.java) { routines.save(first.copy(name = "stop")) }
        assertThrows(Trouble::class.java) { routines.save(first.copy(goals = listOf(""))) }
    }

    @Test fun `no two routines answer to the same words`() {
        val routines = Routines(store)
        routines.save(Routines.Routine("Morning", listOf("Open Maps")))
        for (name in listOf("Run Morning", "Start my morning", "Morning routine", "It's morning")) {
            assertThrows(name, Trouble::class.java) { routines.save(Routines.Routine(name, listOf("Open Clock"))) }
            assertThrows(name, Trouble::class.java) { routines.change(null, Routines.Routine(name, listOf("Open Clock"))) }
        }
        val run = Routines.Routine("Run in the park", listOf("Open Maps"))
        routines.save(run)
        assertThrows("the other way round", Trouble::class.java) { routines.save(run.copy(name = "in the park")) }
        assertEquals("the same one again", true, routines.change(run, run.copy(goals = listOf("Play music"))))
        assertEquals("Run in the park", routines.find("run in the park")?.name)
        assertEquals("Morning", routines.find("Start my morning routine")?.name)
    }

    @Test fun `history expires by day and is removed from disk when switched off`() {
        history.days = 2
        assertEquals(2, settings.all.historyDays)
        val first = entry()
        history.add(first)
        now += 86_400_000L
        val second = entry("Open Clock")
        history.add(second)
        assertEquals(listOf(second, first), History(store) { now }.all)
        now += 86_400_000L
        assertEquals(listOf(second), history.all)
        assertFalse(store.read("history")!!.contains("Open Maps"))
        history.days = 0
        history.add(first)
        assertNull(store.read("history"))
        history.days = 1
        assertTrue(history.all.isEmpty())
        history.add(entry())
        assertTrue(history.all.isNotEmpty())
        settings.all = settings.all.copy(historyDays = 0)
        assertNull(store.read("history"))
    }

    @Test fun `scheduled cleanup removes expired entries without opening history`() {
        history.days = 2
        history.add(entry("Open Maps"))
        now += 86_400_000L
        history.add(entry("Open Clock"))
        val afterRestart = History(store) { now }
        now += 86_400_000L
        assertTrue(store.read("history")!!.contains("Open Maps"))
        afterRestart.removeExpired()
        val saved = store.read("history")!!
        assertFalse(saved.contains("Open Maps"))
        assertTrue(saved.contains("Open Clock"))
        now += 86_400_000L
        afterRestart.removeExpired()
        assertNull(store.read("history"))
    }

    @Test fun `only the newest five hundred remain even across restarts`() {
        repeat(501) {
            now++
            history.add(entry("Request $it"))
        }
        val again = History(store) { now }
        assertEquals(500, again.all.size)
        assertEquals("Request 500", again.all.first().said)
        assertEquals("Request 1", again.all.last().said)
        again.clear()
        assertTrue(history.all.isEmpty())
    }

    @Test fun `a secret anywhere keeps the whole record out`() {
        val ordinary = entry("Open Maps")
        history.add(ordinary)
        for (sensitive in listOf("password is private", "passcode private", "PIN private", "my API key private",
            "Recovery code private", "https://example.org/?secret=private",
            "verification code private", "contraseña private", "密码 private", "one-time code private",
            "https://user:private@example.org", "https://example.org?token=private")) {
            history.add(entry(sensitive))
            history.add(entry().copy(told = sensitive))
            history.add(entry().copy(steps = listOf(sensitive)))
            history.add(entry().copy(brain = sensitive))
            assertThrows(Trouble::class.java) { Notes(store).add(sensitive) }
            assertThrows(Trouble::class.java) { Routines(store).save(Routines.Routine("Daily", listOf(sensitive))) }
        }
        assertFalse(store.read("history")!!.contains("private"))
        assertEquals(listOf(ordinary), history.all)
    }

    @Test fun `broken files never stop startup and are never written over`() {
        for (bad in listOf("", "{}", "[true]", "null", "[".repeat(12000))) {
            for (name in listOf("notes", "routines", "history")) store.write(name, bad)
            assertTrue(Notes(store).all.isEmpty())
            assertTrue(Routines(store).all.isEmpty())
            assertTrue(history.all.isEmpty())
            assertThrows(Trouble::class.java) { Notes(store).add("Tea") }
            assertThrows(Trouble::class.java) { Routines(store).save(Routines.Routine("Morning", listOf("Open Maps"))) }
            assertEquals(bad, store.read("notes"))
            assertEquals(bad, store.read("routines"))
            assertThrows(Trouble::class.java) { history.add(entry("New")) }
            history.removeExpired()
            history.days = 7
            assertEquals(bad, store.read("history"))
        }
        // Only the person can end it.
        history.clear()
        history.add(entry("New"))
        assertEquals(listOf("New"), history.all.map { it.said })
    }

    @Test fun `history survives settings that cannot be read for a moment`() {
        settings.all = Settings.All(historyDays = 7)
        repeat(3) { now++; history.add(entry("Request $it")) }
        val good = store.read("settings")!!
        val kept = store.read("history")!!
        store.write("settings", good.dropLast(1))
        history.add(entry("Not kept"))
        history.removeExpired()
        assertTrue(history.all.isEmpty())
        assertEquals(kept, store.read("history"))
        store.write("settings", good)
        assertEquals(3, history.all.size)
        // Choosing the settings again after damage keeps what the new limit allows.
        store.write("settings", "damaged")
        // What a page of the app does: it saves a copy of what it was shown.
        settings.save(settings.all.copy(welcomed = true), history)
        assertEquals(3, history.all.size)
        store.write("settings", "damaged")
        settings.save(Settings.All(historyDays = 0), history)
        assertNull(store.read("history"))
    }

    @Test fun `a setting that a newer version adds does not reset the others`() {
        settings.all = Settings.All(Settings.BrainKind.ADDRESS, "http://192.168.1.20:8080/v1", "local", pictures = true, historyDays = 7, welcomed = true)
        history.add(entry())
        val body = store.read("settings")!!.substringAfter('\n')
        store.writeChecked("settings", body.replace(Regex(""","pictures":true"""), ""))
        assertEquals(Settings.All(Settings.BrainKind.ADDRESS, "http://192.168.1.20:8080/v1", "local", historyDays = 7, welcomed = true), settings.all)
        assertEquals(1, history.all.size)
        // A value of the wrong kind is damage, not an older version.
        store.writeChecked("settings", body.replace("\"pictures\":true", "\"pictures\":\"true\""))
        // Nothing is switched on, and the history that is still there is not thrown away by the next save.
        assertEquals(Settings.All(speaks = false), settings.all)
        store.delete("history")
        assertEquals(Settings.All(speaks = false, historyDays = 0), settings.all)
    }

    @Test fun `no note is dropped in silence and damaged ones can be started again`() {
        val notes = Notes(store)
        repeat(200) { notes.add("Fact $it") }
        assertThrows(Trouble::class.java) { notes.add("One more") }
        assertEquals("Fact 0", notes.all.first())
        notes.startAgain()
        assertEquals(200, notes.all.size)
        val routines = Routines(store)
        for (name in listOf("notes", "routines")) store.write(name, "{")
        assertTrue(notes.damaged && routines.damaged)
        notes.startAgain(); routines.startAgain()
        assertFalse(notes.damaged || routines.damaged)
        notes.add("Tea")
        assertEquals(listOf("Tea"), notes.all)
    }

    @Test fun `a refused write leaves the previous list intact`() {
        val closed = Closed(store)
        closed.add(Closed.Shut("Chase"))
        val full = object : Store by store {
            override fun write(name: String, text: String) = throw Trouble("Full.")
        }
        assertThrows(Trouble::class.java) { Closed(full).remove("Chase") }
        assertNotNull(closed.cover("Chase", "", ""))
    }
}

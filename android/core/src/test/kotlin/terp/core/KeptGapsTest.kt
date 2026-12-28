package terp.core

import org.junit.Assert.*
import org.junit.Test

class KeptGapsTest {
    private val store = MemoryStore()
    private val settings = Settings(store)
    private val day = 86_400_000L
    private var now = 100 * day
    private val history = History(store) { now }
    private val entry = History.Entry(now, "Open Maps", Status.DONE, "Opened.", emptyList())

    @Test fun `a missing hearing setting keeps recognition on the phone`() {
        store.writeChecked("settings", """{"speaks":false}""")
        assertEquals(Settings.All(speaks = false), settings.all)
        store.writeChecked("settings", """{"nearEars":false}""")
        assertFalse(settings.all.nearEars)
    }

    @Test fun `server paths that differ in case have separate keys`() {
        val server = Settings.All(address = "https://example.org/Mia")
        assertNotEquals(server.addressKey(), server.copy(address = "https://example.org/mia").addressKey())
        assertEquals(server.addressKey(), server.copy(address = "https://example.org/Mia/").addressKey())
    }

    @Test fun `do not extend retention while the history cannot be read`() {
        val backing = MemoryStore()
        var busy = false
        val files = object : Store by backing {
            override fun read(name: String): String? {
                if (busy && name == "history") throw Trouble("Busy")
                return backing.read(name)
            }
        }
        val log = History(files) { now }
        log.days = 1
        log.add(entry)
        now += day
        val today = entry.copy(at = now, said = "Open Calendar")
        val saved = backing.read("history")
        busy = true
        assertThrows(Trouble::class.java) { log.days = 7 }
        assertEquals(1, log.days)
        assertEquals(saved, backing.read("history"))
        busy = false
        log.days = 7
        log.add(today)
        assertEquals(7, log.days)
        assertEquals(listOf(today), History(files) { now }.read())
    }

    @Test fun `increasing retention cannot bring expired entries back`() {
        history.days = 1
        history.add(entry)
        now += 2 * day
        history.days = 7
        assertTrue(history.all.isEmpty())
        history.add(entry.copy(at = now))
        assertEquals(1, history.all.size)
    }

    @Test fun `saving settings after damage prunes the file before any history read`() {
        history.add(entry)
        now += 2 * day
        store.write("settings", "damaged")
        assertNotNull(store.read("history"))
        history.days = 1
        assertNull(store.read("history"))
    }

    @Test fun `future entries are left out even after the clock catches up`() {
        history.add(entry)
        history.add(entry.copy(at = now + 1))
        now++
        assertEquals(listOf(entry), history.all)
    }

    @Test fun `a clock that is wrong for a while loses nothing that was saved`() {
        history.add(entry)
        val right = now
        now -= 60 * day
        assertEquals(listOf(entry), history.read())
        history.removeExpired()
        val early = entry.copy(at = now, said = "Battery")
        history.add(early)
        assertEquals(listOf(entry, early), history.all)
        now = right + 1
        assertEquals(listOf(entry), history.all)
        assertTrue(history.remove(entry))
        assertEquals(emptyList<History.Entry>(), history.read())
    }

    @Test fun `the newest request stays whatever the clock said before`() {
        // The clock was a day ahead for 500 requests, and is right again.
        repeat(500) { now++; history.add(entry.copy(at = now, said = "Request $it")) }
        now -= day
        history.add(entry.copy(at = now, said = "Battery"))
        assertEquals(500, history.read()!!.size)
        assertEquals("Battery", history.read()!!.last().said)
        now++
        history.add(entry.copy(at = now, said = "Alarm"))
        assertEquals(listOf("Alarm", "Battery"), history.read()!!.takeLast(2).map { it.said })
        assertTrue(history.remove(history.read()!!.first()))
        now++
        history.add(entry.copy(at = now, said = "Tea"))
        now++
        history.add(entry.copy(at = now, said = "Coffee"))
        assertEquals(listOf("Coffee", "Tea", "Alarm", "Battery"), history.read()!!.takeLast(4).map { it.said })
        assertEquals(500, history.all.size)
    }

    @Test fun `unreadable settings are quiet and never keep the history for longer`() {
        val time = System.currentTimeMillis()
        val history = History(store)
        settings.all = Settings.All(speaks = false, historyDays = 1)
        history.add(entry.copy(at = time - 3_600_000))
        store.write("settings", "damaged")
        assertTrue(settings.damaged)
        assertFalse(settings.all.speaks)
        assertEquals(1, settings.all.historyDays)
        // Setting up again saves what it was shown. Only somebody who chooses a limit changes it.
        settings.all = settings.all.copy(welcomed = true, historyDays = 30)
        assertFalse(settings.damaged)
        assertEquals(1, settings.all.historyDays)
        assertEquals(1, history.all.size)
        for ((age, days) in listOf(3 to 7, 20 to 30)) {
            store.write("settings", "damaged")
            store.delete("history")
            store.write("history", """[{"at":${time - age * day},"said":"Open Maps","status":"DONE","told":"Opened.","steps":[],"brain":""}]""")
            settings.all = settings.all.copy(welcomed = true)
            assertEquals(days, settings.all.historyDays)
            assertEquals(1, history.all.size)
        }
        store.write("settings", "damaged")
        history.days = 7
        assertEquals(7, settings.all.historyDays)
        assertTrue(history.all.isEmpty())
    }

    @Test fun `a settings read failure never lets the quiet defaults replace the file`() {
        val chosen = Settings.All(model = "small", language = "de", welcomed = true)
        settings.all = chosen
        history.add(entry)
        var stuck = true
        val files = object : Store by store {
            override fun read(name: String) = if (stuck && name == "settings") throw Trouble("Busy") else store.read(name)
        }
        val phone = Settings(files)
        val quiet = phone.all
        assertFalse(quiet.speaks)
        assertThrows(Trouble::class.java) { phone.all = chosen.copy(language = "en") }
        assertThrows(Trouble::class.java) { phone.all = quiet.copy(language = "en") }
        assertThrows(Trouble::class.java) { History(files).days = 0 }
        assertEquals(listOf(entry), history.all)
        stuck = false
        assertThrows(Trouble::class.java) { phone.all = quiet.copy(language = "en") }
        assertEquals(chosen, phone.all)
        phone.all = phone.all.copy(language = "en")
        assertEquals(chosen.copy(language = "en"), phone.all)
    }

    @Test fun `what can not even be read is never deleted by saving the settings`() {
        var stuck = false
        val store = object : Store by store {
            override fun read(name: String) = if (stuck && name == "history") throw Trouble("I could not read what was saved on this phone.") else this@KeptGapsTest.store.read(name)
        }
        val settings = Settings(store)
        val history = History(store)
        history.add(entry.copy(at = System.currentTimeMillis() - 1000))
        store.write("settings", "damaged")
        stuck = true
        for (next in listOf(settings.all.copy(welcomed = true), Settings.All(historyDays = 30), Settings.All(historyDays = 0)))
            assertThrows(Trouble::class.java) { settings.all = next }
        assertThrows(Trouble::class.java) { history.days = 7 }
        assertTrue(settings.damaged)
        assertFalse(settings.all.speaks)
        stuck = false
        assertEquals(1, settings.all.historyDays)
        settings.all = settings.all.copy(welcomed = true)
        assertEquals("Open Maps", history.all.single().said)
    }

    @Test fun `a saved secret makes notes unreadable until explicitly reset`() {
        val notes = Notes(store)
        store.write("notes", """["Tea","My PIN is private"]""")
        assertTrue(notes.damaged)
        assertTrue(notes.all.isEmpty())
        assertThrows(Trouble::class.java) { notes.add("Coffee") }
        notes.startAgain()
        notes.add("Coffee")
        assertEquals(listOf("Coffee"), notes.all)
    }

    @Test fun `routine names and every step must be safe before replacing a routine`() {
        val routines = Routines(store)
        val routine = Routines.Routine("Morning", listOf("Open Maps", "Battery"))
        routines.save(routine)
        assertThrows(Trouble::class.java) { routines.save(routine.copy(name = "My password")) }
        for (bad in listOf(" ", "My PIN is private")) {
            assertThrows(Trouble::class.java) { routines.save(routine.copy(goals = listOf("Open Maps", bad))) }
        }
        assertEquals(listOf(routine), routines.all)
    }
}

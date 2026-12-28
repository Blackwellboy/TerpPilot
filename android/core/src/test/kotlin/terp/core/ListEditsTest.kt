package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Closed.Shut
import terp.core.Routines.Routine

class ListEditsTest {
    private val store = MemoryStore()
    private val closed = Closed(store)
    private val first = Shut("Notes", "example.first")
    private val other = Shut("Notes", "example.other")
    private val morning = Routine("Morning check", listOf("Battery", "Weather"))
    private val bedtime = Routine("Bedtime", listOf("Set an alarm"))
    private val routines = Routines(store)

    @Test fun onlyTheConfirmedPackageIsRemoved() {
        closed.add(first); closed.add(other)
        assertFalse(closed.remove(first.name))
        assertFalse(closed.remove(first.copy(name = "Calendar")))
        assertTrue(closed.remove(first))
        assertEquals(listOf(other), closed.all)
        assertNotNull(closed.cover("New name", "example.other", ""))
        assertFalse(closed.remove(first))
    }

    @Test fun recoverOnlyAfterCheckingTheCompleteNewList() {
        store.write("closed", "broken")
        assertFalse(closed.replaceDamaged(emptyList()))
        assertTrue(closed.damaged)
        val site = Shut("https://example.com/private?name=Mia")
        assertTrue(closed.replaceDamaged(listOf(first, site)))
        assertEquals(listOf(first, Shut("example.com")), Closed(store).all)
        assertNull(store.read("closed-next"))
        assertFalse(closed.replaceDamaged(listOf(other)))
        assertNotNull(closed.cover("Browser", "example.browser", "", "https://news.example.com"))
        assertNotNull(closed.cover("Bitwarden", "com.x8bit.bitwarden", ""))
        assertNull(closed.cover("Calendar", "example.calendar", ""))
    }

    @Test fun failedStagingVerificationOrReplacementLeavesAllAppsClosed() {
        for (fail in listOf("stage", "read", "truncated", "delete", "commit")) {
            store.write("closed", "broken")
            val difficult = object : Store by store {
                override fun write(name: String, text: String) {
                    assertTrue(Thread.holdsLock(this))
                    assertEquals("broken", store.read("closed"))
                    if (fail == "commit" && name == "closed" || fail == "stage" && name != "closed") throw Trouble("Full")
                    store.write(name, text)
                }
                override fun read(name: String): String? {
                    if (name != "closed" && fail == "read") throw Trouble("Unavailable")
                    if (name != "closed" && fail == "truncated") return "broken"
                    return store.read(name)
                }
                override fun delete(name: String) {
                    assertNotEquals("closed", name)
                    if (fail == "delete") throw Trouble("Busy")
                    store.delete(name)
                }
            }
            val result = try { Closed(difficult).replaceDamaged(listOf(first)) } catch (_: Trouble) { false }
            assertFalse(fail, result)
            assertTrue(Closed(store).damaged)
            assertNotNull(Closed(store).cover("Calendar", "example.calendar", ""))
        }
    }

    @Test fun renameIsAtomicAndCannotTakeAnotherName() {
        routines.save(morning); routines.save(bedtime)
        val before = store.read("routines")
        assertFalse(routines.change(morning, morning.copy(name = "BEDTIME!")))
        assertFalse(routines.change(null, morning))
        assertFalse(routines.change(morning.copy(goals = listOf("Weather")), morning))
        assertEquals(before, store.read("routines"))
        val new = morning.copy(name = "Start my day")
        val full = object : Store by store {
            override fun write(name: String, text: String) { throw Trouble("Full") }
        }
        assertThrows(Trouble::class.java) { Routines(full).change(morning, new) }
        assertEquals(before, store.read("routines"))
        assertTrue(routines.change(morning, new))
        assertEquals(listOf(new, bedtime), routines.all)
        assertTrue(routines.change(new, new.copy(goals = listOf("Weather"))))
        assertEquals(listOf("Weather"), routines.all.first().goals)
    }

    /** What the reflex takes for "stop", in every language. The five older ones have a pattern and no list. */
    private val stops = phoneWords.flatMap { words -> words.fixed.filterValues { it == Move.Stop }.keys } + listOf("Stop now", "Stop, now!", "cancel", "Never mind", "That's enough",
        "Stopp", "Hör auf", "Para todo", "Detente", "Arrête tout", "Ça suffit", "Cancela tudo", "Chega", "Fermati", "Basta così")

    @Test fun aNameThatMeansStopCannotBeSaved() {
        assertTrue(phoneWords.all { words -> words.fixed.containsValue(Move.Stop) })
        routines.save(morning)
        for (name in stops) {
            assertTrue(name, Routines.taken(name))
            assertThrows(name, Trouble::class.java) { routines.save(bedtime.copy(name = name)) }
            assertThrows(name, Trouble::class.java) { routines.change(null, bedtime.copy(name = name)) }
            assertThrows(name, Trouble::class.java) { routines.change(morning, morning.copy(name = name)) }
        }
        assertEquals(listOf(morning), routines.all)
        for (name in listOf("Stop work", "Bus stop", "Morning check")) assertFalse(name, Routines.taken(name))
    }

    /** One from before is still there, and its button runs it. */
    @Test fun anOlderRoutineWithSuchANameStillRuns() {
        assertEquals("Bedtime", Routines.request("Bedtime"))
        // Some of them answer a question, too.
        for (name in stops + listOf("Mai", "Sì", "Sure")) {
            store.write("routines", """[{"name":"$name","goals":["Set an alarm"]}]""")
            assertEquals(name, listOf(name), routines.all.map { it.name })
            val said = Routines.request(name)
            assertNotEquals(said, Move.Stop, Reflexes.read(said, null, emptyList()))
            assertNull(said, Trust.answer(said))
            assertEquals(said, name, routines.find(said)?.name)
        }
        assertTrue(routines.change(routines.all.single(), bedtime))
    }

    /** "Mai" was a name like any other until it meant "never". */
    @Test fun aNameThatGotAMeaningTakesNoOtherRoutineWithIt() {
        fun saved() = store.write("routines", """[{"name":"Morning check","goals":["Battery","Weather"]},{"name":"Mai","goals":["Set an alarm"]}]""")
        val mai = bedtime.copy(name = "Mai")
        saved()
        assertFalse(routines.damaged)
        assertEquals(listOf(morning, mai), routines.read())
        assertEquals(morning, routines.find("run my morning check"))
        val longer = mai.copy(goals = listOf("Set an alarm", "Weather"))
        assertTrue(routines.change(mai, longer))
        assertEquals(listOf(morning, longer), routines.read())
        assertTrue(routines.change(longer, bedtime))
        assertThrows(Trouble::class.java) { routines.change(bedtime, mai) }
        assertThrows(Trouble::class.java) { routines.save(mai) }
        assertEquals(listOf(morning, bedtime), routines.read())
        saved()
        assertTrue(routines.remove("Mai"))
        assertEquals(listOf(morning), routines.read())
    }

    @Test fun deleteAndRestoreRespectTheTimestampAndRetention() {
        var now = 100_000_000L
        val history = History(store) { now }
        history.days = 1
        val first = History.Entry(now - 10, "Calendar", Status.DONE, "Opened", listOf("Open Calendar"))
        val next = first.copy(at = now)
        history.add(first); history.add(next)
        assertFalse(history.remove(first.copy(said = "Other")))
        assertTrue(history.remove(first))
        assertEquals(listOf(next), history.all)
        assertTrue(history.restore(first))
        assertFalse(history.restore(first))
        assertEquals(listOf(next, first), history.all)
        assertTrue(history.remove(first))
        now += 86_400_000L - 5
        assertFalse(history.restore(first))
        assertEquals(listOf(next), history.all)
        history.days = 0
        assertFalse(history.restore(next))
        assertTrue(history.all.isEmpty())
    }

    @Test fun undoNeverDisplacesARequestFromAFullHistory() {
        val history = History(store) { 10_000L }
        store.write("history", (1..500).joinToString(",", "[", "]") { at ->
            """{"at":$at,"said":"Calendar","status":"DONE","told":"Opened","steps":[],"brain":""}"""
        })
        val all = history.read()!!
        assertEquals(500, all.size)
        val middle = all[250]
        assertTrue(history.remove(middle))
        assertEquals(all - middle, history.read())
        history.add(middle.copy(at = 501))
        assertFalse(history.restore(middle))
        assertEquals(500, history.read()!!.size)
        assertEquals(1L, history.all.last().at)
    }

    @Test fun unreadableHistoryIsNotAnEmptyListOrAnUndoTarget() {
        val history = History(store)
        store.write("history", "broken")
        assertThrows(Trouble::class.java) { history.read() }
        assertThrows(Trouble::class.java) { history.restore(History.Entry(1, "Weather", Status.DONE, "", emptyList())) }
        assertEquals("broken", store.read("history"))
    }
}

package terp.core

import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import kotlin.concurrent.thread
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

/** What the user says while the pilot works, with prepared brains. */
class PilotLaterTest {
    private val message = Row(1, Kind.FIELD, "Message")
    private val seats = Row(2, Kind.FIELD, "Seats")
    private val send = Row(3, Kind.BUTTON, "Send")
    private val tom = Row(4, Kind.ROW, "Tom Becker")
    private val mia = Row(5, Kind.ROW, "Mia Wood")
    private val phone = FakePhone(listOf(message, seats, send, tom, mia, Row(6, Kind.TEXT, "To: Mia"), Row(7, Kind.TEXT, "Attached: List.pdf")))
    private val events = java.util.concurrent.CopyOnWriteArrayList<Event>()
    private val holds get() = events.filterIsInstance<Event.Hold>().map { it.question.lines().first() }

    private fun set(id: Int, text: String) = """{"do":"set","id":$id,"value":"$text"}"""
    private fun click(id: Int) = """{"do":"click","id":$id}"""
    private fun done(id: Int, text: String) = """{"do":"done","expect":[{"id":$id,"value":"$text"}],"say":"Ready."}"""
    private val look = """{"do":"look"}"""
    private val failed = """{"do":"fail","say":"I could not do that."}"""

    /** Each reply is one turn. A reply can do something between its parts. */
    private class Scripted(vararg val turns: suspend ((String) -> Unit) -> Unit) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            turns.getOrElse(asked.lastIndex) { { out -> out("""{"do":"fail","say":"Nothing is left to say."}""") } }(onText)
            return ""
        }
        override fun fresh() {}
    }
    private fun says(text: String): suspend ((String) -> Unit) -> Unit = { it(text) }

    private lateinit var pilot: Pilot
    private fun pilot(brain: Brain?, thinker: Brain? = null, approve: suspend (Event.Hold) -> Boolean = { true }) =
        Pilot(phone, phone, { brain }, { thinker }, approve, { synchronized(events) { events += it } }).also { pilot = it }
    private suspend fun run(goal: String, talk: List<String> = emptyList()) = withTimeout(5000) { pilot.run(goal, talk) }
    private suspend fun until(what: () -> Boolean) = withTimeout(3000) { while (!what()) delay(5) }

    @Test fun `steps for the old plan never run after a correction and what is done stays known`() = runBlocking {
        val brain = Scripted({ out ->
            out(set(1, "Hello") + set(2, "5"))
            until { phone.did.size == 2 }
            assertTrue(pilot.hear("No, make that seven"))
            out(click(4) + set(2, "5") + done(2, "5"))
            awaitCancellation()
        }, says(set(2, "7") + done(2, "7")))
        pilot(brain)
        val result = run("Book five seats and say hello")
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("set Message", "set Seats", "set Seats"), phone.did)
        assertEquals("7", phone.row(2)?.value)
        assertEquals(2, brain.asked.size)
        assertFalse("make that seven" in brain.asked[0])
        assertTrue("\"No, make that seven\"" in brain.asked[1])
        assertTrue("""Already performed, do not repeat "Wrote text in Message", "Wrote text in Seats"""" in brain.asked[1])
        assertEquals(listOf("No, make that seven"), pilot.added)
    }

    @Test fun `steps that wait in the queue behind a slow one are dropped as well`() = runBlocking {
        val brain = Scripted(says("""{"do":"wait","seconds":0.3}""" + set(1, "Old") + click(4) + done(1, "Old")),
            says(set(1, "New") + done(1, "New")))
        pilot(brain)
        val work = async { run("Write a note") }
        until { brain.asked.size == 1 && phone.reads > 1 }
        assertTrue(pilot.hear("the other text"))
        assertEquals(Status.DONE, work.await().status)
        assertEquals(listOf("set Message"), phone.did)
        assertEquals("New", phone.row(1)?.value)
        assertTrue("Already performed, do not repeat \"Waited\"" in brain.asked[1])
    }

    @Test fun `a press under way when the word comes counts as done and is not repeated`() = runBlocking {
        phone.onPress = { pilot.hear("also write hello"); rows += Row(9, Kind.TEXT, "Chosen") }
        val brain = Scripted(says(click(4) + click(5) + failed), says(set(1, "hello") + done(1, "hello")))
        pilot(brain)
        val result = run("Choose Tom")
        assertEquals(listOf("press Tom Becker", "set Message"), phone.did)
        assertTrue("Already performed, do not repeat \"Pressed Tom Becker\"" in brain.asked[1])
        assertTrue("Planned before that but not done \"Pressed Mia Wood\"" in brain.asked[1])
        assertEquals(listOf("Pressed Tom Becker", "Wrote text in Message"), result.steps)
    }

    @Test fun `other words at a card take it away and a late yes to it is worth nothing`() = runBlocking {
        val shown = AtomicInteger()
        val old = CompletableDeferred<Boolean>()
        val brain = Scripted(says(set(1, "Five") + click(3) + failed), says(set(1, "Seven") + click(3) + failed))
        pilot(brain) {
            if (shown.incrementAndGet() == 1) try { old.await() } finally { old.complete(true) } else false
        }
        val work = async { run("Tell Mia how many come") }
        until { shown.get() == 1 }
        assertTrue(pilot.hear("make that seven"))
        until { shown.get() == 2 }
        val result = work.await()
        assertEquals(Status.DECLINED, result.status)
        assertEquals(listOf("set Message", "set Message"), phone.did)
        assertEquals(listOf("Press “Send” in Notes?", "Press “Send” in Notes?"), holds)
        assertTrue("— “Five”" in events.filterIsInstance<Event.Hold>()[0].question)
        assertTrue("— “Seven”" in events.filterIsInstance<Event.Hold>()[1].question)
        assertEquals(2, events.count { it == Event.Released })
        assertTrue("Planned before that but not done \"Pressed Send\"" in brain.asked[1])
    }

    @Test fun `a new instruction on the read after highlight stops the old press`() = runBlocking {
        var highlighted = false
        var amended = false
        phone.onRead = {
            if (highlighted && !amended) amended = pilot.hear("not Tom, Mia")
        }
        val brain = Scripted(says(click(4) + failed), says(click(5) + failed))
        pilot = Pilot(phone, phone, { brain }, { null }, { true }, { event ->
            if (event is Event.Touch && !event.amber) highlighted = true
        })
        run("Choose Tom")
        assertTrue(amended)
        assertEquals(listOf("press Mia Wood"), phone.did)
    }

    @Test fun `a yes for the old plan is dropped when words come before the press`() = runBlocking {
        var asked = 0
        val brain = Scripted(says(set(1, "Five") + click(3) + failed), says(click(3) + failed))
        pilot(brain) { if (++asked == 1) { assertTrue(pilot.hear("No, the other one")); true } else false }
        assertEquals(Status.DECLINED, run("Tell Mia").status)
        assertEquals(2, asked)
        assertEquals(listOf("set Message"), phone.did)
    }

    @Test fun `a correction at the final highlight retires the approved Send`() = runBlocking {
        val brain = Scripted(says(click(3) + failed), says(failed))
        var corrected = false
        pilot = Pilot(phone, phone, { brain }, { null }, { true }, { event ->
            events += event
            if (event is Event.Touch && !event.amber && !corrected) {
                corrected = pilot.hear("No, the other one")
            }
        })
        run("Tell Mia")
        assertTrue(corrected)
        assertEquals(1, holds.size)
        assertTrue(phone.did.isEmpty())
        assertEquals(2, brain.asked.size)
    }

    @Test fun `a pause during the last read times out without pressing`() = runBlocking {
        var finalRead = false
        var heard = false
        phone.onRead = { if (finalRead && !heard) heard = pilot.hear("wait") }
        pilot = Pilot(phone, phone, { Scripted(says(click(4) + failed)) }, { null }, { true }, { event ->
            if (event is Event.Touch && !event.amber) finalRead = true
        })
        pilot.pauseMs = 80
        val result = run("Choose Tom")
        assertTrue(heard)
        assertEquals(Status.DECLINED, result.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `words between the yes and the press also drop the yes`() = runBlocking {
        var asked = 0
        phone.onRead = { if (asked == 1) { asked++; pilot.hear("wait, the other one") } }
        pilot(Scripted(says(click(3) + failed), says(failed))) { asked++; true }
        assertEquals(Status.FAIL, run("Tell Mia").status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `no agreeing word answers a card and a plain no declines it`() = runBlocking {
        for (words in listOf("yes", "ok", "go on", "Go ahead", "do it", "weiter", "sí", "send", "no")) {
            val shown = CompletableDeferred<Unit>()
            pilot(Scripted(says(click(3) + failed))) { shown.complete(Unit); awaitCancellation() }
            val work = async { run("Tell Mia") }
            shown.await()
            assertEquals(words, words == "no", pilot.hear(words))
            if (words != "no") {
                delay(60)
                assertTrue(words, work.isActive)
                assertTrue(pilot.hear("no"))
            }
            val result = work.await()
            assertEquals(words, Status.DECLINED, result.status)
            assertEquals(words, "Okay, I left it alone.", result.say)
            assertTrue(words, phone.did.isEmpty())
        }
    }

    @Test fun `a refusal added later is in force at once and one from before stays in force`() = runBlocking {
        // Said while the reply is still coming in, with the press already written.
        pilot(Scripted({ out ->
            out(set(1, "Hello"))
            until { phone.did.size == 1 }
            pilot.hear("but don't send it")
            out(click(3) + failed)
            awaitCancellation()
        }, says(click(3) + failed)))
        val late = run("Write hello to Mia")
        assertEquals(Status.FAIL, late.status)
        assertEquals("You asked me not to send it.", late.say)
        for (words in listOf("ok send it now", "yes", "send that one", "go on", "no send it")) {
            pilot(Scripted({ out -> pilot.hear(words); out(click(3) + failed) }, says(click(3) + failed)))
            assertEquals(words, "You asked me not to send it.", run("Write hello to Mia but don't send it").say)
        }
        assertTrue(holds.isEmpty())
        assertEquals(listOf("set Message"), phone.did)
    }

    @Test fun `wait holds the next step and going on looks at the screen again`() = runBlocking {
        val brain = Scripted({ out ->
            pilot.hear("Wait a moment")
            out(click(4) + failed)
            awaitCancellation()
        }, says(click(4) + failed))
        pilot(brain)
        val work = async { run("Choose Tom") }
        until { events.any { it is Event.Said } }
        delay(100)
        assertTrue(phone.did.isEmpty())
        // The user moves on to another page meanwhile, where the same number is something else.
        phone.rows = listOf(send.copy(id = 4, label = "Delete all"), mia)
        assertTrue(pilot.hear("ok"))
        delay(60)
        assertTrue(work.isActive && brain.asked.size == 1)
        assertTrue(pilot.hear("Go on"))
        work.await()
        assertEquals(2, brain.asked.size)
        assertTrue("Delete all" in brain.asked[1])
        assertTrue("Delete all" in holds.single())
        assertTrue(pilot.added.isEmpty())
    }

    @Test fun `no card opens during a wait or for a plan that is out of date`() = runBlocking {
        pilot(Scripted({ out ->
            pilot.hear("wait")
            out(click(3) + failed)
            awaitCancellation()
        }, says(failed)))
        val work = async { run("Tell Mia") }
        until { events.any { it is Event.Said } }
        delay(60)
        assertTrue(holds.isEmpty())
        pilot.hear("leave Mia for later")
        assertEquals(Status.FAIL, work.await().status)
        assertTrue(holds.isEmpty() && phone.did.isEmpty())
    }

    @Test fun `other words end a wait too`() = runBlocking {
        pilot(Scripted({ out -> pilot.hear("wait"); out(click(4) + failed); awaitCancellation() }, says(click(5) + failed)))
        val work = async { run("Choose Tom") }
        until { events.any { it is Event.Said } }
        assertTrue(pilot.hear("not Tom, Mia"))
        work.await()
        assertEquals(listOf("press Mia Wood"), phone.did)
    }

    @Test fun `a wait ends by itself without doing the step`() = runBlocking {
        pilot(Scripted({ out -> pilot.hear("wait"); out(click(4) + failed) })).pauseMs = 80
        val result = run("Choose Tom")
        assertEquals(Status.DECLINED, result.status)
        assertEquals("I waited a while and stopped there.", result.say)
        assertTrue(phone.did.isEmpty())
        assertFalse(pilot.hear("go on"))
    }

    @Test fun `stop and halt end a wait at once and stop beats every other word`() = runBlocking {
        for (stop in listOf<() -> Unit>({ pilot.halt() }, { assertTrue(pilot.hear("Stop!")) }, { pilot.hear("wait, stop") })) {
            events.clear()
            pilot(Scripted({ out -> pilot.hear("wait"); out(click(4) + failed) }))
            val work = async { run("Choose Tom") }
            until { events.any { it is Event.Said } }
            val start = System.nanoTime()
            stop()
            assertEquals(Status.STOPPED, work.await().status)
            val ms = (System.nanoTime() - start) / 1_000_000
            println("stop during a wait: $ms ms")
            assertTrue("$ms ms", ms < 100)
            assertTrue(phone.did.isEmpty())
        }
    }

    @Test fun `a correction does not wait for a brain that is still thinking`() = runBlocking {
        val first = CompletableDeferred<Unit>()
        val brain = Scripted({ first.complete(Unit); awaitCancellation() }, says(click(5) + failed))
        pilot(brain)
        val work = async { run("Choose Tom") }
        first.await()
        val start = System.nanoTime()
        pilot.hear("no, Mia")
        until { brain.asked.size == 2 }
        println("asked again after ${(System.nanoTime() - start) / 1_000_000} ms")
        work.await()
        assertEquals(listOf("press Mia Wood"), phone.did)
    }

    @Test fun `an answer that is still being written is planned again too`() = runBlocking {
        val brain = Scripted(says("""{"do":"think","needs":"nothing"}"""), says("""{"do":"answer","say":"Zwei."}"""))
        val thinker = Scripted({ out -> out("One. Two. "); pilot.hear("in German please"); delay(50); out("Three. Four."); awaitCancellation() })
        pilot(brain, thinker)
        val result = run("Explain it")
        assertEquals("Zwei.", result.say)
        assertTrue("in German please" in brain.asked[1])
        assertTrue(events.filterIsInstance<Event.Said>().none { "Three" in it.sentence })
    }

    @Test fun `sign-in secrets are not taken sent or kept`() = runBlocking {
        val brain = Scripted({ out -> assertFalse(pilot.hear("my password is private")); out(set(1, "Hello") + done(1, "Hello")) })
        pilot(brain)
        val result = run("Write hello")
        assertEquals(Status.DONE, result.status)
        assertEquals(1, brain.asked.size)
        assertFalse("private" in brain.asked.toString() + result + events + pilot.added)
    }

    @Test fun `turns steps and repairs stay limited however much is said`() = runBlocking {
        val taken = AtomicInteger()
        fun brain(reply: String) = Scripted(*Array(200) { n -> { out: (String) -> Unit ->
            if (pilot.hear("also add item $n")) taken.incrementAndGet()
            pilot.hear("wait")
            pilot.hear("go on")
            out(reply)
        } })
        val looking = brain(look)
        pilot(looking)
        assertEquals(Status.UNPROVEN, run("Write a list").status)
        println("${taken.get()} additions, ${looking.asked.size} turns")
        assertEquals(12, taken.get())
        // The last word came with turn 12, and the plan that knows it has 12 turns.
        assertEquals(24, looking.asked.size)
        // Never more than 36, however the words are spread.
        val slow = Scripted(*Array(200) { n -> { out: (String) -> Unit ->
            if (n % 6 == 0) pilot.hear("also add item $n")
            out(look)
        } })
        pilot(slow)
        assertEquals(Status.UNPROVEN, withTimeout(20_000) { pilot.run("Write a list") }.status)
        println("${slow.asked.size} turns with a word in every sixth")
        assertEquals(36, slow.asked.size)
        // Three bad endings are the end, as without any words.
        val wrong = Scripted(*Array(50) { n -> { out: (String) -> Unit ->
            out(done(1, "Hello"))
            if (n < 3) pilot.hear("also add item $n")
        } })
        pilot(wrong)
        assertEquals(Status.UNPROVEN, withTimeout(20_000) { pilot.run("Write a list") }.status)
        println("${wrong.asked.size} turns with wrong endings, ${events.count { it is Event.Repair }} repairs")
        assertTrue(wrong.asked.size <= 36)
        assertTrue(events.count { it is Event.Repair } <= 2)
        // Without a brain a step starts over after each wait.
        phone.did.clear()
        phone.onRead = { pilot.hear("wait") }
        pilot = Pilot(phone, phone, { null }, { null }, { true }, { if (it is Event.Said) { events += it; pilot.hear("go on") } })
        assertEquals(Status.DECLINED, withTimeout(20_000) { pilot.run("press send") }.status)
        println("${events.count { it is Event.Said }} waits without a brain")
        assertTrue(events.count { it is Event.Said } in 2..13)
        assertTrue(phone.did.isEmpty())
        phone.onRead = {}
        val busy = Scripted(*Array(200) { n -> { out: (String) -> Unit ->
            repeat(10) { out(set(1, "a$n$it")) }
            until { phone.did.size >= 10 * (n + 1) || phone.did.size >= 60 }
            pilot.hear("also add item $n")
            out(look)
        } })
        pilot(busy)
        assertEquals(Status.UNPROVEN, withTimeout(20_000) { pilot.run("Write a list") }.status)
        assertEquals(60, phone.did.size)
    }

    @Test fun `a word that comes with the last step is planned on or named at the end`() = runBlocking {
        // Before the end: it is still done.
        val brain = Scripted({ out -> out(set(1, "Milk") + done(1, "Milk")); until { phone.did.size == 1 }; delay(20); pilot.hear("also add tea") },
            says(set(1, "Milk, tea") + done(1, "Milk, tea")))
        pilot(brain)
        assertEquals(Status.DONE, run("Write milk").status)
        assertEquals("Milk, tea", phone.row(1)?.value)
        // After it: not taken, and the caller knows.
        assertFalse(pilot.hear("also add bread"))
        assertFalse(pilot.hear("stop"))
        // The brain is lost before it can read it: the user is told.
        val last = Scripted({ pilot.hear("also add bread"); awaitCancellation() })
        var there = true
        pilot = Pilot(phone, phone, { if (there) last.also { there = false } else throw Down("I lost the connection.") }, { null }, { true })
        val result = run("Write milk")
        assertEquals(Status.ERROR, result.status)
        assertEquals("I lost the connection. I did not get to “also add bread”.", result.say)
        assertEquals(result.say, result.aloud)
    }

    @Test fun `a reply that breaks off after a step says that the step stays`() = runBlocking {
        fun cut(first: String) = Scripted({ out -> out(first); if (first.isNotEmpty()) until { phone.did.size == 1 }; throw Down(Line(Line.Key.LOST_CONNECTION)) })
        pilot(cut(""))
        assertEquals("I lost the connection. Please try again.", run("Write milk").say)
        pilot(cut(set(1, "Milk")))
        val result = run("Write milk")
        assertEquals(Status.ERROR, result.status)
        assertEquals("I stopped there. What I did before that stays. I lost the connection. Please try again.", result.say)
        assertEquals(result.say, result.aloud)
        assertEquals(result.say, result.english)
    }

    @Test fun `words during the last check are not lost`() = runBlocking {
        val said = AtomicBoolean()
        phone.onRead = { if (row(1)?.value == "Milk" && reads > 4 && said.compareAndSet(false, true)) pilot.hear("also add tea") }
        val brain = Scripted(says(set(1, "Milk") + done(1, "Milk")), says(set(1, "Milk, tea") + done(1, "Milk, tea")))
        pilot(brain)
        assertEquals(Status.DONE, run("Write milk").status)
        assertTrue(said.get())
        assertEquals("Milk, tea", phone.row(1)?.value)
    }

    @Test fun `every word that was taken reaches the brain or the last sentence`() = runBlocking {
        repeat(40) { round ->
            val brain = Scripted(*Array(20) { says(set(1, "a$round$it") + done(1, "a$round$it")) })
            pilot(brain)
            val taken = java.util.Collections.synchronizedList(mutableListOf<String>())
            val work = async { run("Write a list") }
            val others = List(3) { n -> thread { repeat(2) { Thread.sleep((round % 7).toLong()); val w = "also add $n$it$round"; if (pilot.hear(w)) taken += w } } }
            val result = work.await()
            others.forEach { it.join() }
            for (words in taken) assertTrue(words, words in brain.asked.last() || words in result.say)
        }
    }

    // ---- without a brain

    private val draft = "Draft a text to 2025550111 saying “See you at ten”"

    @Test fun `a request without a brain hands the rest and the words to the brain`() = runBlocking {
        val brain = Scripted(says("""{"do":"message","to":"2025550111","text":"See you at twenty past","say":"Ready."}"""))
        var asked = 0
        pilot(brain) { if (++asked == 1) { pilot.hear("make that twenty"); awaitCancellation() } else true }
        val result = run(draft)
        assertEquals(Status.DONE, result.status)
        assertEquals("See you at twenty past", phone.served.single().string("text"))
        assertEquals(2, holds.size)
        assertTrue("See you at ten" in brain.asked.single() && "make that twenty" in brain.asked.single())
    }

    @Test fun `without any brain nothing wrong is done and the words are named`() = runBlocking {
        pilot(null) { pilot.hear("make that twenty"); true }
        val result = run(draft)
        assertEquals(Status.FAIL, result.status)
        assertEquals("Choose a brain in Settings to do that. I did not get to “make that twenty”.", result.say)
        assertTrue(phone.served.isEmpty())
        // What was done already still counts.
        phone.onServe = { pilot.hear("also add milk"); "The battery is full." }
        val late = run("check my battery")
        assertEquals(Status.DONE, late.status)
        assertEquals("The battery is full. I did not get to “also add milk”.", late.say)
    }

    @Test fun `skip that leaves out one step of a chain without a brain`() = runBlocking {
        phone.onServe = { if (it.act == "timer") "Timer set." else "" }
        phone.photo = byteArrayOf(1)
        pilot(null) { assertTrue(pilot.hear("skip that")); awaitCancellation() }
        val result = run("Take a screenshot and set a timer for five minutes", listOf("user: What is this?"))
        assertEquals(Status.DONE, result.status)
        assertEquals("I skipped that. Timer set.", result.say)
        assertEquals(listOf("timer"), phone.served.map { it.act })
        val alone = run(draft)
        assertEquals(Status.ANSWER, alone.status)
        assertEquals("I skipped that.", alone.say)
        assertEquals(1, phone.served.size)
    }

    @Test fun `wait and go on work without a brain and an earlier yes does not outlive the wait`() = runBlocking {
        var asked = 0
        phone.onRead = { if (asked == 1) { asked++; pilot.hear("hold on") } }
        pilot(null) { asked++; asked == 1 }
        val work = async { run("press send") }
        until { events.any { it is Event.Said } }
        delay(50)
        assertTrue(phone.did.isEmpty())
        assertTrue(pilot.hear("okay, go on"))
        assertEquals(Status.DECLINED, work.await().status)
        assertEquals(2, holds.size)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a folder named later is the one that is checked`() = runBlocking {
        val heading = Row(2, Kind.TEXT, "Recent files", code = "header_title")
        val files = FakePhone(listOf(Row(1, Kind.BUTTON, "Show roots"), Row(3, Kind.TEXT, "Recent"), heading), "Files", "com.google.android.documentsui")
        files.onPress = { rows = listOf(Row(3, Kind.TEXT, "Downloads"), heading.copy(label = "Files in Downloads")) }
        lateinit var p: Pilot
        val brain = Scripted({ p.hear("no, Downloads"); awaitCancellation() },
            says(click(1) + """{"do":"done","expect":[{"shows":"Files in Downloads"}],"say":"Ready."}"""))
        p = Pilot(files, files, { brain }, { null }, { true })
        assertEquals(Status.DONE, withTimeout(5000) { p.run("Switch the file view to Recent") }.status)
    }
}

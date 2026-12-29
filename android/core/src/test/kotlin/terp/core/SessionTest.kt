package terp.core

import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.Assert.*
import org.junit.Test
import terp.core.View.Mode

class SessionTest {
    private class Listening(val partial: (String) -> Unit, val level: (Float) -> Unit, val job: Job) {
        val words = CompletableDeferred<String>()
        suspend fun finish(text: String) {
            words.complete(text)
            job.join()
        }
    }

    private class Pretend : Ears, Voice {
        val listening = Channel<Listening>(Channel.UNLIMITED)
        val spoken = Channel<Pair<String, Job>>(Channel.UNLIMITED)
        val offline = Channel<String>(Channel.UNLIMITED)
        override suspend fun speakHere(text: String) { offline.send(text) }
        var finishes = 0
        var hushes = 0
        @Volatile var playing = false
        @Volatile var pause = false
        @Volatile var broken = false
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
            check(!playing)
            val turn = Listening(onPartial, onLevel, currentCoroutineContext().job)
            listening.send(turn)
            return turn.words.await()
        }
        override fun finish() { finishes++ }
        override suspend fun speak(text: String) {
            playing = true
            try {
                spoken.send(text to currentCoroutineContext().job)
                if (broken) throw Down("Install a voice.")
                if (pause) awaitCancellation()
            } finally { playing = false }
        }
        override suspend fun ask(text: String) = speak(text)
        override fun hush() { hushes++ }
        suspend fun said(): String {
            val (text, job) = spoken.receive()
            job.join()
            return text
        }
    }

    private class Prepared : Brain {
        override val name = "Prepared"
        override val room = 9000
        val requests = mutableListOf<String>()
        var sse: String? = null
        var send: suspend () -> String = { """{"do":"answer","say":"A clear day."}""" }
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            requests.add(text)
            sse?.let { data ->
                return terp.core.brains.reply(java.io.BufferedReader(java.io.StringReader(data)), false, {}, onText)
            }
            return send().also(onText)
        }
        override fun fresh() {}
    }

    private val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send"), Row(2, Kind.BUTTON, "Next"), Row(3, Kind.TEXT, "To: Mia"), Row(4, Kind.TEXT, "Attached: List.pdf")))
    private val sound = Pretend()
    private val brain = Prepared()
    private val store = MemoryStore()
    private val settings = Settings(store)
    private val routines = Routines(store)
    private val closed = Closed(store)
    private var time = 500_000L
    private val history = History(store) { time }

    private fun checkSession(speaks: Boolean = false, test: suspend Session.() -> Unit) = runBlocking {
        settings.all = settings.all.copy(speaks = speaks)
        withTimeout(6000) {
            val session = Session(this, sound, sound, history, settings, { time }, passed = { time }) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit, { time }, closed = closed)
            }
            session.routines = routines
            session.closed = closed
            try { session.test() } finally { session.stop() }
        }
    }

    private suspend fun Session.done() = view.first { it.mode == Mode.DONE }.outcome!!
    private suspend fun Session.question() = view.first { it.mode == Mode.ASKING }.question!!
    private suspend fun Session.listen(card: String? = view.value.question): Listening {
        talk(card)
        return sound.listening.receive()
    }

    @Test fun formattingOnlyStreamWithHistory() = failedStream(7, interrupted = false)
    @Test fun formattingOnlyStreamWithoutHistory() = failedStream(0, interrupted = false)
    @Test fun interruptedStreamWithHistory() = failedStream(7, interrupted = true)
    @Test fun interruptedStreamWithoutHistory() = failedStream(0, interrupted = true)

    private fun failedStream(days: Int, interrupted: Boolean) = checkSession {
        settings.all = settings.all.copy(historyDays = days)
        fun event(piece: String) =
            """data: {"choices":[{"delta":{"content":${piece.json}}}]}""" + "\n\n"
        val end = "data: [DONE]\n\n"
        val first = "What is the forecast?"
        val failed = "What about the canyon?"
        val next = "And tomorrow?"
        brain.sse = event("""{"do":"answer","say":"A clear day."}""") + end
        say(first)
        assertEquals(Status.ANSWER, done().status)

        time += 1000
        brain.sse = if (interrupted) {
            event("{\"do\":\"answer\",\"say\":\"unfinished ridge")
        } else {
            event("\u200B\u200F\uFEFF") + end
        }
        say(failed)
        val error = done()
        assertEquals(Status.ERROR, error.status)
        val reason = if (interrupted) Line.Key.BRAIN_INTERRUPTED else Line.Key.BRAIN_NO_ANSWER
        assertEquals(Line(reason).toString(), error.english)

        time += 1000
        brain.sse = event("""{"do":"answer","say":"Light rain."}""") + end
        say(next)
        assertEquals(Status.ANSWER, done().status)
        assertEquals(3, brain.requests.size)
        val prompt = brain.requests.last()
        assertTrue(next in prompt)
        assertFalse(failed in prompt)
        assertFalse("unfinished ridge" in prompt)
        assertEquals(listOf("user: $first", "assistant: A clear day.").joinToString { it.json },
            prompt.lineSequence().single { it.startsWith("Recent talk ") }.removePrefix("Recent talk "))

        // Turning off saved history still allows the healthy turn in this live conversation.
        if (days == 0) {
            assertNull(store.read("history"))
            assertTrue(history.all.isEmpty())
        } else {
            val saved = History(store) { time }.all
            assertEquals(listOf(next, failed, first), saved.map { it.said })
            assertEquals(listOf(Status.ANSWER, Status.ERROR, Status.ANSWER), saved.map { it.status })
            assertEquals(error.say, saved[1].told)
        }
    }

    @Test fun `the result has a time even without history`() = checkSession {
        settings.all = settings.all.copy(historyDays = 0)
        brain.send = { time += 5000; throw Down(Line(Line.Key.BRAIN_TIMEOUT)) }
        say("How is the weather?")
        assertEquals(Status.ERROR, done().status)
        assertEquals(505_000L, view.value.finishedAt)
        val asked = View(View.Mode.DONE, outcome = Outcome(Status.ASK, "How long?"), finishedAt = 505_000L)
        assertEquals(listOf("How long?", "How long?", null, null), listOf(505_000L, 684_999L, 685_000L, 504_999L).map(asked::asks))
        assertNull(asked.copy(mode = View.Mode.WORKING).asks(505_000L))
        assertNull(asked.copy(outcome = Outcome(Status.DONE, "Done.")).asks(505_000L))
        assertTrue(history.all.isEmpty())
    }

    @Test fun `quick scroll requests wait their turn and stop drops the waiting scroll`() = checkSession {
        say("scroll down")
        say("scroll up")
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("scroll down", "scroll up"), phone.did)
        phone.did.clear()
        say("scroll down")
        view.first { it.steps.isNotEmpty() }
        say("scroll up")
        say("stop")
        say("press Next")
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("scroll down", "press Next"), phone.did)
        assertTrue(brain.requests.isEmpty())
    }

    @Test fun `hearing starts on demand and only final words run`() = checkSession {
        assertEquals(Mode.IDLE, view.value.mode)
        assertEquals(0, phone.reads)
        val hearing = listen()
        hearing.partial("press send")
        hearing.level(1.5f)
        assertEquals(Mode.LISTENING, view.value.mode)
        assertEquals("press send", view.value.heard)
        assertEquals(1f, view.value.level)
        assertEquals(0, phone.reads)
        talk()
        assertEquals(1, sound.finishes)
        hearing.finish("press next")
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Next"), phone.did)
        assertEquals("press next", history.all.single().said)
        assertTrue(view.value.steps.single().ok)
        assertTrue(sound.spoken.tryReceive().isFailure)
        dismiss()
        assertEquals(Mode.IDLE, view.value.mode)
    }

    @Test fun `an unfinished bubble request survives another question and a reset in memory only`() = checkSession {
        bubbleDraft.value = "Describe this pho"
        bubbleBefore = listOf(Session.Draft("Is it raining?", "Describe this photo"))
        say("press Send")
        question()
        assertEquals("Describe this pho", bubbleDraft.value)
        reset()
        say("press Next")
        assertEquals(Status.DONE, done().status)
        assertEquals("Describe this pho", bubbleDraft.value)
        assertEquals("Is it raining?", bubbleBefore.single().before)
        assertTrue(history.all.none { bubbleDraft.value in it.said || "raining" in it.said })
        assertTrue(brain.requests.isEmpty())
        assertEquals(listOf("press Next"), phone.did)
    }

    @Test fun `Spanish hearing requires an unambiguous Spanish yes for the read delete card`() {
        settings.all = settings.all.copy(language = "es-MX")
        phone.rows = listOf(Row(1, Kind.BUTTON, "Delete"))
        phone.dialog = listOf("Delete the note?")
        checkSession(true) {
            say("press Delete")
            val card = question()
            assertEquals(card, sound.said())
            for (word in listOf("Ya!", "Fallo.", "Sí?", "Oui.", "Ano.", "Sí, pero espera")) {
                listen(card).finish(word)
                assertSame(word, card, view.value.question)
                assertTrue(phone.did.isEmpty())
            }
            listen(card).finish("No.")
            assertEquals(Status.DECLINED, done().status)
            assertTrue(phone.did.isEmpty())
            sound.said()
            say("press Delete")
            val next = question()
            assertEquals(next, sound.said())
            listen(next).finish("Sí.")
            assertEquals(Status.DONE, done().status)
            assertEquals(listOf("press Delete"), phone.did)
        }
    }

    @Test fun `without a chosen language only the phone's own yes counts`() {
        phone.rows = listOf(Row(1, Kind.BUTTON, "Delete"))
        phone.dialog = listOf("Delete the note?")
        checkSession(true) {
            phoneLanguage = { "en" }
            say("press Delete")
            val card = question()
            assertEquals(card, sound.said())
            for (word in listOf("Da.", "Iya.", "Igen.")) {
                listen(card).finish(word)
                assertSame(word, card, view.value.question)
                assertTrue(phone.did.isEmpty())
            }
            listen(card).finish("Yes.")
            assertEquals(Status.DONE, done().status)
            assertEquals(listOf("press Delete"), phone.did)
        }
    }

    @Test fun `a fresh partial preposition waits for the final request`() = checkSession {
        val hearing = listen()
        hearing.partial("Para")
        assertEquals(Mode.LISTENING, view.value.mode)
        hearing.finish("Para mañana pon una alarma a las 07:00")
        assertEquals(Status.ANSWER, done().status)
        assertTrue(brain.requests.single().contains("Para mañana"))
        listen().finish("Para")
        assertEquals(Status.STOPPED, done().status)
    }

    @Test fun `silence and failed hearing never become requests`() = checkSession {
        listen().finish("")
        assertEquals(Mode.IDLE, view.value.mode)
        val hearing = listen()
        hearing.words.completeExceptionally(Down("Try typing."))
        assertEquals("Try typing.", done().say)
        assertEquals(0, phone.reads)
        assertTrue(history.all.isEmpty())
    }

    @Test fun `equal questions take only their own buttons`() = checkSession {
        say("press send")
        val first = question()
        answer(first, false)
        assertEquals(Status.DECLINED, done().status)
        say("press send")
        val second = question()
        assertEquals(first, second)
        assertNotSame(first, second)
        answer(first, true)
        answer(String(second.toCharArray()), true)
        say("yes")
        dismiss()
        assertSame(second, view.value.question)
        assertTrue(phone.did.isEmpty())
        answer(second, true)
        answer(second, true)
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `yes during playback is ignored and the repeated reading needs a new answer`() = checkSession(true) {
        sound.pause = true
        say("press send")
        val shown = question()
        val reading = sound.spoken.receive()
        assertEquals(shown, reading.first)
        val early = listen()
        assertTrue(reading.second.isCancelled)
        assertFalse(sound.playing)
        sound.pause = false
        early.finish("yes")
        assertEquals(shown, sound.said())
        assertTrue(phone.did.isEmpty())
        val new = listen()
        new.partial("yes")
        assertSame(shown, view.value.question)
        new.finish("yes but wait")
        assertSame(shown, view.value.question)
        listen().finish("yes please")
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `a stale or missing card cannot start an affirmative voice answer`() = checkSession(true) {
        say("press send")
        val shown = question()
        assertEquals(shown, sound.said())
        listen(String(shown.toCharArray())).finish("yes")
        listen(null).finish("yes")
        assertSame(shown, view.value.question)
        listen(shown).finish("no")
        assertEquals(Status.DECLINED, done().status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a failed reading cannot authorize by voice but the visible card still works`() = checkSession(true) {
        sound.broken = true
        say("press send")
        val shown = question()
        assertEquals(shown, sound.said())
        listen().finish("yes")
        assertSame(shown, view.value.question)
        answer(shown, true)
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `a voice that fails twice is named once and stays out of what is copied`() = checkSession(true) {
        sound.broken = true
        say("press send")
        val shown = question()
        assertEquals(shown, sound.said())
        answer(shown, false)
        val end = done()
        sound.said()
        assertEquals(1, end.say.lines().count { it == "Install a voice." })
        assertFalse("Install" in end.words)
        assertTrue(end.words.isNotBlank())
        // It is told below the answer, even if the voice only fails once the answer stands there.
        val told = view.value.outcome!!
        assertEquals(1, told.say.lines().count { it == "Install a voice." })
        assertEquals("Install a voice.", told.notes)
        assertEquals(end.words, told.answer)
    }

    @Test fun displayNotesDoNotSplitAnAnswerThatAlreadyHasSeveralLines() {
        val reply = "First line\nSecond line"
        val plain = Outcome(Status.ANSWER, reply)
        assertEquals(reply, plain.answer)
        assertEquals("", plain.notes)
        val withNote = plain.copy(say = "$reply\nInstall a voice.")
        assertEquals(reply, withNote.answer)
        assertEquals("Install a voice.", withNote.notes)
        for (other in listOf("", "First", "Something else")) {
            val different = plain.copy(words = other)
            assertEquals(reply, different.answer)
            assertEquals("", different.notes)
        }
    }

    @Test fun `speech begun before the question cannot approve it`() = checkSession(true) {
        val planning = CompletableDeferred<Unit>()
        val ready = CompletableDeferred<Unit>()
        brain.send = {
            planning.complete(Unit)
            ready.await()
            """{"do":"click","id":1}{"do":"fail","say":"Stopped."}"""
        }
        say("Send a greeting")
        planning.await()
        val old = listen()
        ready.complete(Unit)
        val shown = question()
        old.finish("yes")
        assertEquals(shown, sound.said())
        assertSame(shown, view.value.question)
        assertTrue(phone.did.isEmpty())
        answer(shown, false)
        assertEquals(Status.DECLINED, done().status)
    }

    @Test fun `a partial stop beats an approval and stale callbacks cannot touch the next request`() = checkSession {
        say("press send")
        val first = question()
        val hearing = listen()
        hearing.partial("please stop")
        assertEquals(Status.STOPPED, done().status)
        say("press send")
        val next = question()
        hearing.partial("stop")
        hearing.finish("yes")
        answer(first, true)
        assertSame(next, view.value.question)
        assertTrue(phone.did.isEmpty())
        say("stop")
        assertEquals(Status.STOPPED, done().status)
        assertNull(view.value.question)
    }

    @Test fun `an abandoned card expires`() = checkSession {
        say("press send")
        val asked = question()
        time += 181_000
        answer(asked, true)
        assertEquals(Status.DECLINED, done().status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `stop cancels suspended work and an immediate restart is independent`() = checkSession {
        val writing = CompletableDeferred<Unit>()
        val stopped = CompletableDeferred<Unit>()
        brain.send = {
            writing.complete(Unit)
            try { awaitCancellation() } finally { stopped.complete(Unit) }
        }
        say("Tell me about rivers")
        writing.await()
        say("press next")
        listen().finish("Stop.")
        assertEquals(Status.STOPPED, done().status)
        say("press next")
        stopped.await()
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Next"), phone.did)
    }

    @Test fun `a refusal says why, even if its own words name passwords`() = checkSession(true) {
        for ((words, why) in listOf("open Bitwarden" to "Open Bitwarden yourself. I stay out of passwords and private spaces.", "open sound settings" to Line.Key.STAY_OUT_PASSWORDS.english)) {
            if ("sound" in words) phone.closed = why
            say(words)
            assertEquals(Status.FAIL, done().status)
            assertEquals(why, done().say)
            assertTrue(done().localOnly)
            assertEquals("", done().aloud)
            dismiss()
        }
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `marked goals never reach the display or even the first prompt`() = checkSession(true) {
        val snapshots = mutableListOf<View>()
        coroutineScope {
            val reader = launch(Dispatchers.Unconfined) { view.collect { snapshots += it } }
            try {
                for (secret in listOf("password is private", "passcode private", "PIN private", "my API key private",
                    "verification code private", "contraseña private", "密码 private", "one-time code private",
                    "https://user:private@example.org", "https://example.org?token=private", "sign-in code private")) {
                    say(secret)
                    assertEquals(Status.FAIL, done().status)
                    assertTrue(done().localOnly)
                    dismiss()
                }
                listen().finish("My PIN is private")
                assertEquals(Status.FAIL, done().status)
                val partial = listen()
                partial.partial("My next")
                partial.partial("My password is private")
                partial.finish("press next")
                assertEquals(Status.FAIL, done().status)
            } finally { reader.cancelAndJoin() }
        }
        assertTrue(snapshots.any { it.heard == "My next" })
        assertTrue(snapshots.none { containsSecret(it.toString()) || "private" in it.toString() })
        assertTrue(phone.did.isEmpty())
        assertEquals(0, phone.reads)
        assertTrue(brain.requests.isEmpty())
        assertTrue(sound.spoken.tryReceive().isFailure)
        assertTrue(history.all.isEmpty())

        say("What is the forecast?")
        assertEquals(Status.ANSWER, done().status)
        assertEquals("A clear day.", sound.said())
        assertFalse("Recent talk" in brain.requests.single())
        assertEquals("What is the forecast?", history.all.single().said)
    }

    @Test fun `a marked partial cannot turn into a yes`() = checkSession(true) {
        say("press send")
        val shown = question()
        assertEquals(shown, sound.said())
        val response = listen(shown)
        response.partial("my verification code is private")
        response.finish("yes")
        assertEquals(Status.FAIL, done().status)
        assertTrue(phone.did.isEmpty())
        assertFalse("private" in view.value.toString())
        assertTrue(sound.spoken.tryReceive().isFailure)
    }

    private fun notifications() {
        settings.all = settings.all.copy(historyDays = 30, voiceAddress = "https://voice.test")
        phone.installed += AppInfo("Messages", "example.sms")
        val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
            title = "Notifications"
            rows = listOf(Row(1, Kind.ROW, "Messages, •, now, Priya, Meet at the park", code = "expandableNotificationRow", holds = true))
            onKey = { phone.front = phone }
        }
        phone.onKey = { front = panel }
    }

    @Test fun `notifications go only to the offline voice and never to history or the next prompt`() {
        notifications()
        checkSession(true) {
            say("What did I miss?")
            val result = done()
            assertTrue(result.localOnly)
            assertEquals("Priya on Messages. Meet at the park.", result.say)
            assertEquals(result.say, sound.offline.receive())
            assertTrue(sound.spoken.tryReceive().isFailure)
            assertTrue(brain.requests.isEmpty())
            assertTrue(history.all.isEmpty())
            say("What is the forecast?")
            assertEquals(Status.ANSWER, done().status)
            assertEquals("A clear day.", sound.said())
            val prompt = brain.requests.single()
            assertFalse("Meet at the park" in prompt || "What did I miss?" in prompt || "Recent talk" in prompt)
            assertEquals("What is the forecast?", history.all.single().said)
        }
    }

    @Test fun `turning off answers also silences notifications`() {
        notifications()
        checkSession {
            say("Read my notifications")
            assertEquals("Priya on Messages. Meet at the park.", done().say)
        }
        assertTrue(sound.offline.tryReceive().isFailure)
        assertTrue(sound.spoken.tryReceive().isFailure)
        assertTrue(history.all.isEmpty())
    }

    @Test fun `a voice without offline support must stay silent`() = runBlocking {
        val ordinary = object : Voice {
            override suspend fun speak(text: String) = fail("“$text” reached the normal voice")
            override fun hush() {}
        }
        ordinary.speakHere("Private answer")
        ordinary.ask("Send “Late” to Priya?")
    }

    @Test fun `the private list stays on the phone and out of later conversations`() = checkSession(true) {
        val goal = "Which apps are private?"
        val list = "I stay out of the password managers and authenticators I know. You also chose \"Mia Mail\"."
        phone.onServe = { list }
        brain.send = { """{"do":"private","list":true}{"do":"look"}""" }
        say(goal)
        val reply = done()
        assertTrue(reply.localOnly)
        assertEquals(Status.ANSWER, reply.status)
        assertEquals(list, reply.say)
        assertTrue(sound.offline.tryReceive().isFailure)
        assertEquals("", reply.aloud)
        assertTrue(sound.spoken.tryReceive().isFailure)
        assertTrue(history.all.isEmpty())
        assertEquals(1, brain.requests.size)

        phone.onServe = { "Tom Maps" }
        say(goal)
        assertEquals("Tom Maps", done().say)
        assertTrue(history.all.isEmpty())
        assertTrue(sound.spoken.tryReceive().isFailure)
        phone.onServe = { throw Trouble("Mia Mail") }
        say(goal)
        assertEquals(Status.FAIL, done().status)
        assertTrue(done().localOnly)
        assertTrue(history.all.isEmpty())
        assertTrue(sound.spoken.tryReceive().isFailure)

        brain.send = { """{"do":"answer","say":"A clear day."}""" }
        say("What is the forecast?")
        assertEquals(Status.ANSWER, done().status)
        assertEquals("A clear day.", sound.said())
        assertEquals(4, brain.requests.size)
        assertTrue(brain.requests.none { "Mia Mail" in it || "Tom Maps" in it || "Recent talk" in it })
        assertEquals("What is the forecast?", history.all.single().said)
    }

    @Test fun `marked answers and streamed words never get repeated`() = checkSession(true) {
        brain.send = { """{"do":"answer","say":"My PIN is private."}""" }
        say("How are you?")
        assertEquals(Status.FAIL, done().status)
        assertFalse("private" in view.value.toString())
        brain.send = {
            if (brain.requests.size == 2) """{"do":"think","needs":"nothing"}"""
            else "My PIN is private. More words."
        }
        say("Explain the three ideas")
        assertEquals(Status.FAIL, done().status)
        assertFalse("private" in view.value.toString())
        assertTrue(sound.spoken.tryReceive().isFailure)
        assertTrue(history.all.isEmpty())
    }

    @Test fun `recent conversation expires and does not cross a privacy or server change`() = checkSession {
        say("What is the forecast?")
        assertEquals(Status.ANSWER, done().status)
        time += 20_000
        say("What about tonight?")
        done()
        assertTrue("user: What is the forecast?" in brain.requests.last())
        assertTrue("assistant: A clear day." in brain.requests.last())
        time += 190_000
        say("And tomorrow?")
        done()
        assertFalse("Recent talk" in brain.requests.last())
        settings.all = settings.all.copy(model = "other")
        say("How about next week?")
        done()
        assertFalse("Recent talk" in brain.requests.last())
        this@SessionTest.closed.add(Closed.Shut("Mail"))
        say("Will it rain?")
        done()
        assertFalse("Recent talk" in brain.requests.last())
    }

    @Test fun `streamed sentences and the remaining words are each spoken once in order`() = checkSession(true) {
        var first = true
        brain.send = {
            if (first) {
                first = false
                """{"do":"think","needs":"nothing"}"""
            } else "One. Two. Three."
        }
        say("Explain the three ideas")
        assertEquals("One. Two. Three.", done().say)
        assertEquals("One. Two.", view.value.answer)
        assertEquals(listOf("One.", "Two.", "Three."), List(3) { sound.said() })
        assertTrue(sound.spoken.tryReceive().isFailure)
    }

    @Test fun `a press hushes an unfinished result before the next utterance`() = checkSession(true) {
        sound.pause = true
        say("What is the forecast?")
        done()
        val job = sound.spoken.receive().second
        val before = sound.hushes
        val turn = listen()
        assertTrue(job.isCancelled)
        assertTrue(sound.hushes > before)
        turn.finish("")
        assertEquals(Mode.IDLE, view.value.mode)
    }

    @Test fun `a second press while the voice still closes keeps the microphone shut`() = checkSession(true) {
        sound.pause = true
        say("What is the forecast?")
        done()
        sound.spoken.receive()
        talk(null)
        talk(null)
        view.first { it.mode == Mode.IDLE }
        assertTrue(sound.listening.tryReceive().isFailure)
        // The next press listens as usual.
        listen().finish("")
        view.first { it.mode == Mode.IDLE }
    }

    @Test fun `a routine leaves every later goal alone after a failure`() = checkSession {
        this@SessionTest.routines.save(Routines.Routine("Morning", listOf("press next", "battery", "press next")))
        phone.onServe = { throw Trouble("I cannot read the battery.") }
        say("start my morning routine")
        assertEquals(Status.FAIL, done().status)
        assertEquals(listOf("press Next"), phone.did)
        assertEquals(listOf("battery", "press next"), history.all.map { it.said })
    }

    @Test fun `without the routines a request means its own words, even if they are back before it starts`() = checkSession {
        this@SessionTest.routines.save(Routines.Routine("Press next", listOf("press send")))
        val entered = CompletableDeferred<Unit>(); val open = CompletableDeferred<Unit>()
        brain.send = { withContext(NonCancellable) { entered.complete(Unit); open.await() }; """{"do":"answer","say":"Late."}""" }
        say("what is the weather like")
        entered.await()
        stop()
        routines = null
        // It waits for the first one to let go.
        say("press next")
        routines = this@SessionTest.routines
        open.complete(Unit)
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Next"), phone.did)
    }

    @Test fun `a refusal stops the routine and a later run can complete`() = checkSession {
        this@SessionTest.routines.save(Routines.Routine("Evening", listOf("press send", "press next")))
        say("Evening")
        answer(question(), false)
        assertEquals(Status.DECLINED, done().status)
        assertTrue(phone.did.isEmpty())
        say("Evening")
        answer(question(), true)
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send", "press Next"), phone.did)
    }

    @Test fun `numbered choices survive into the next user turn and still need approval`() = checkSession {
        say("show numbers")
        assertEquals(Status.ASK, done().status)
        assertEquals(2, view.value.numbers.size)
        say("one")
        answer(question(), false)
        assertEquals(Status.DECLINED, done().status)
        assertTrue(view.value.numbers.isEmpty())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `muted speech requires a button for yes even with a clear reply`() = checkSession {
        say("press send")
        val shown = question()
        listen(shown).finish("yes")
        assertSame(shown, view.value.question)
        assertTrue(phone.did.isEmpty())
        answer(shown, true)
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("press Send"), phone.did)
    }

    @Test fun `reset drops pending questions choices and conversation before starting again`() = checkSession {
        say("press send")
        val held = question()
        reset()
        assertNull(view.value.question)
        assertEquals("cut off, and it says so", Status.STOPPED, view.value.outcome?.status)
        answer(held, true)
        talk(held)
        assertEquals(Mode.DONE, view.value.mode)
        say("show numbers")
        assertEquals(Status.ASK, done().status)
        reset()
        say("two")
        done()
        assertTrue(phone.did.isEmpty())
        say("What about rain?")
        done()
        reset()
        say("What about tonight?")
        done()
        assertFalse("Recent talk" in brain.requests.last())
    }

    @Test fun `what a reset cuts off says Stopped until something else is asked`() = checkSession {
        say("press Next")
        assertEquals(Status.DONE, done().status)
        reset()
        assertEquals("a result that was there before is put away", View(), view.value)
        // The screen went dark, and then a setting was saved.
        say("press Send")
        question()
        reset()
        reset()
        assertEquals(Status.STOPPED, view.value.outcome?.status)
        assertEquals(View(Mode.DONE, outcome = view.value.outcome), view.value)
        dismiss()
        assertEquals(View(), view.value)
        // Nothing was asked yet while it listened.
        listen(null).partial("press")
        reset()
        assertEquals(View(), view.value)
        assertEquals("no yes was given", listOf("press Next"), phone.did)
    }

    @Test fun `undo survives a normal turn and ends on reset`() = checkSession {
        say("volume up")
        assertTrue(done().undo)
        say("undo")
        assertEquals(Status.DONE, done().status)
        assertEquals("undo", phone.served.last().act)
        say("volume up")
        assertTrue(done().undo)
        reset()
        say("undo")
        assertEquals(Status.FAIL, done().status)
        assertEquals(1, phone.served.count { it.act == "undo" })
    }

    @Test fun `stop drops an app question even without numbers and a fresh question still works`() = checkSession {
        phone.installed = listOf(AppInfo("Calculator", "com.google.android.calculator"), AppInfo("Calculator", "com.sec.android.app.popupcalculator"))
        say("open Calculator")
        assertEquals(Status.ASK, done().status)
        stop()
        say("Google")
        done()
        assertTrue(phone.did.isEmpty())
        say("open Calculator")
        assertEquals(Status.ASK, done().status)
        say("Google")
        assertEquals(Status.DONE, done().status)
        assertEquals(listOf("open com.google.android.calculator"), phone.did)
    }

    @Test fun `a provider error stays in history but not in the next prompt`() = checkSession {
        val healthy = brain.send
        say("What is the forecast?")
        assertEquals(Status.ANSWER, done().status)
        time += 1000
        brain.send = { throw Down(Line(Line.Key.BRAIN_TIMEOUT)) }
        say("What about the canyon?")
        assertEquals(Status.ERROR, done().status)
        assertTrue(history.all.any { it.status == Status.ERROR && "canyon" in it.said })
        time += 1000
        brain.send = healthy
        say("And tomorrow?")
        assertEquals(Status.ANSWER, done().status)
        assertTrue("What is the forecast?" in brain.requests.last())
        assertFalse("canyon" in brain.requests.last())
    }

    @Test fun `stop also drops the last numbered choices`() = checkSession {
        say("show numbers")
        assertEquals(Status.ASK, done().status)
        stop()
        say("two")
        done()
        assertTrue(phone.did.isEmpty())
    }
}

package terp.core

import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import terp.core.View.Mode

/** Hears one thing. */
interface Ears {
    /** Listens until the user stops talking. [onPartial]: what was heard so far. [onLevel]: how loud, 0 to 1. Gives the words, or "" if nobody spoke. Throws [Down]. */
    suspend fun listen(onPartial: (String) -> Unit = {}, onLevel: (Float) -> Unit = {}): String
    /** That was all: finish with what was heard. */
    fun finish()
}

/** Says something out loud. */
interface Voice {
    val automaticQuestions: Boolean get() = true
    /** Comes back when it has been said, or hushed. */
    suspend fun speak(text: String)
    /** Private answers stay silent unless this implementation has an offline voice. */
    suspend fun speakHere(text: String) {}
    /** A question before a yes. It can hold a name and a draft, so this phone says it by itself and no server gets it. Silent unless this implementation has an offline voice. */
    suspend fun ask(text: String) {}
    fun hush()
}

/** What the bubble shows. */
data class View(
    val mode: Mode = Mode.IDLE,
    /** What was heard so far, or typed. */
    val heard: String = "",
    val level: Float = 0f,
    /** What was done, the newest last. */
    val steps: List<Event.Did> = emptyList(),
    /** What waits for a yes. */
    val question: String? = null,
    /** The same as facts, if a control is pressed. No yes button if they have no [Asked.yes]: answering true then only means "I do it myself". */
    val asked: Asked? = null,
    /** Something in it changed after the last yes. */
    val again: Boolean = false,
    val outcome: Outcome? = null,
    /** An answer while it is still being written. */
    val answer: String = "",
    val mark: Event.Mark? = null,
    val numbers: List<Box> = emptyList(),
    /** Where a finger is about to touch. */
    val touch: Event.Touch? = null,
    /** Which request this is. A Stop that hangs in a notification names it. */
    val run: Int = 0,
    /** What the affirmative button on an approval card does. */
    val action: Event.Hold.Action = Event.Hold.Action.NONE,
    /** When the request finished, even with history off. */
    val finishedAt: Long = 0,
) {
    enum class Mode { IDLE, LISTENING, WORKING, ASKING, DONE }

    /** What TerpPilot asked, as long as the next words count as the answer. */
    fun asks(now: Long) = outcome?.takeIf { mode == Mode.DONE && it.status == Status.ASK && now - finishedAt in 0L until TALK }?.say
}

/** So long the conversation is a part of the next request. */
private const val TALK = 180_000L

/** Joins the ears, the pilot, the voice and the history. The app draws [view] and calls the rest. One request at a time; everything is safe to call from any thread. */
class Session(
    private val scope: CoroutineScope,
    private val ears: Ears,
    private val voice: Voice,
    private val history: History,
    private val settings: Settings,
    private val now: () -> Long = System::currentTimeMillis,
    private val says: (Line) -> String = Line::toString,
    /** Milliseconds on a clock that nobody can set. */
    val passed: () -> Long = { System.nanoTime() / 1_000_000 },
    /** Makes the pilot of this session, given who is asked and who is told. */
    private val pilot: (ask: suspend (Event.Hold) -> Boolean, emit: (Event) -> Unit) -> Pilot,
) {
    /** Keep unfinished typing in memory if Android reconnects the bubble. Never put it in the view, history or a prompt. */
    val bubbleDraft = MutableStateFlow("")
    /** What waits below it, the newest last: each made room for a request that had begun and came back to be read again. With nothing here the words in the field are new. */
    class Draft(val before: String, val repeat: String)
    @Volatile var bubbleBefore = emptyList<Draft>()
    private val display = MutableStateFlow(View())
    val view: StateFlow<View> = display.asStateFlow()
    private var state by display::value

    @Volatile var routines: Routines? = null
    @Volatile var closed: Closed? = null
    /** "en" for "en-AU". It counts for a spoken yes when the user chose no language. */
    @Volatile var phoneLanguage: () -> String = { "" }
    @Volatile var preferences = Settings.All()
        private set

    // Calls into the pilot never overlap, even across stop and an immediate restart.
    private val turns = Mutex()
    private var work: Job? = null
    private var scrolls: ArrayDeque<String>? = null
    private fun scroll(words: String) = (Reflexes.read(words, null, emptyList()) as? Move.Do)?.steps?.singleOrNull()?.act == "scroll"
    private var running: Job? = null
    private var driver = pilot(::ask, ::show)
    private var numbered = false
    private class Talk(val at: Long, val since: Long, val text: String)
    private val recent = mutableListOf<Talk>()
    private var privateList: List<Closed.Shut> = emptyList()

    private class Question(val hold: Event.Hold, val at: Long) {
        // The button keeps this exact instance, even if the next prompt is worded identically.
        val shown = String(hold.question.toCharArray())
        val reply = CompletableDeferred<Boolean>()
        private var until = 180_000L
        fun remaining(passed: Long, turned: Boolean = false): Long {
            if (passed < at) return 0
            val age = passed - at
            if (turned && age < until) until = minOf(600_000L, age + 180_000L)
            return (until - age).coerceAtLeast(0)
        }
        var read = false
        /** Nothing: the card shows all of it at once. */
        var pages: Shown? = null
        val seen get() = pages?.all != false || hold.asked?.yes == false
    }
    private var pending: Question? = null
    private var runs = 0

    // Do not start recognition until playback (including cancellation cleanup) has finished.
    private val audio = Mutex()
    private var hearing: Job? = null
    /** Which fresh utterance this is, even before the microphone opens. */
    var listening = 0L
        private set
    /** Tapped a second time, perhaps before the ears had opened. */
    @Volatile private var ended: Job? = null
    private var speaking: Job? = null
    private var last: Job? = null
    private var generation = 0L
    private var quietSince = 0L
    private data class SpeechProblem(val shown: String, val english: String)
    private var voiceError: SpeechProblem? = null

    private fun speechProblem(error: Exception, fallback: Line.Key): SpeechProblem {
        val down = error as? Down
        val english = down?.message
        val shown = down?.line?.let(says) ?: english
        if (shown != null && english != null && !containsSecret(shown) && !containsSecret(english)) return SpeechProblem(shown, english)
        return SpeechProblem(says(Line(fallback)), fallback.english)
    }

    /** The user pressed the bubble. A second press finishes this one utterance. */
    fun talk() = talk(view.value.question)

    /** Pass the question actually on the card, or null if it has not been shown. */
    @Synchronized fun talk(question: String?) {
        if (hearing != null) {
            ended = hearing
            ears.finish()
            return
        }
        if (work == null && question != null) return
        val fresh = work == null
        val asked = pending?.takeIf { it.shown === question }
        val ready = asked?.read == true && asked.seen
        hush()
        if (fresh) {
            listening++
            state = View(Mode.LISTENING, numbers = state.numbers)
        }
        val listen = scope.launch(Dispatchers.IO, start = CoroutineStart.LAZY) {
            val me = coroutineContext.job
            try {
                val words = audio.withLock {
                    if (quietSince != 0L) delay(350 - (System.nanoTime() - quietSince) / 1_000_000)
                    ensureActive()
                    if (ended === me) "" else ears.listen({ partial(me, it) }, { level(me, it) })
                }
                heard(me, words.trim(), fresh, asked, ready)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                val why = speechProblem(e, Line.Key.HEAR_FAILED)
                synchronized(this@Session) {
                    if (hearing === me) {
                        hearing = null
                        if (fresh) state = View(Mode.DONE, outcome = Outcome(Status.ERROR, why.shown, "", english = why.english))
                        else state = state.copy(level = 0f, answer = why.shown)
                    }
                }
            }
        }
        hearing = listen
        listen.start()
    }

    private fun stopping(words: String) = Reflexes.read(words, null, emptyList()) == Move.Stop || Later.forgets(words)

    private fun refusal() = Outcome(Status.FAIL, says(Line(Line.Key.REFUSE_SIGN_IN)), aloud = "", localOnly = true, english = Line.Key.REFUSE_SIGN_IN.english)

    @Synchronized private fun partial(me: Job, words: String) {
        if (hearing !== me) return
        if (containsSecret(words)) halt(false, refusal())
        // “Stop” can begin “stop the music”, and nothing runs yet that could wait for no more words. “Forget it” can go on with something else.
        else if (state.mode != Mode.LISTENING && stopping(words) && !Later.forgets(words)) stop()
        else if (state.mode == Mode.LISTENING) state = state.copy(heard = words)
    }

    @Synchronized private fun level(me: Job, value: Float) {
        if (hearing === me) state = state.copy(level = if (value.isFinite()) value.coerceIn(0f, 1f) else 0f)
    }

    @Synchronized private fun heard(me: Job, words: String, fresh: Boolean, asked: Question?, ready: Boolean) {
        if (hearing !== me) return
        hearing = null
        state = state.copy(level = 0f)
        when {
            containsSecret(words) -> halt(false, refusal())
            stopping(words) -> stop()
            fresh -> if (words.isBlank()) state = View() else begin(words)
            asked != null && pending === asked -> {
                val verdict = Trust.answer(words, preferences.language.ifBlank(phoneLanguage))
                // The pilot tells "no" from "no, the other one". It never takes a yes.
                if (ready && verdict == true && asked.seen) answer(asked.shown, true)
                else if (verdict != true && add(words)) return
                else if (verdict == false) answer(asked.shown, false)
                else if (verdict == true && asked.read) state = state.copy(answer = says(Line(Line.Key.SAY_YES_LAST_PAGE)))
                else if (!asked.read) speak(asked.shown, asked)
            }
            else -> add(words)
        }
    }

    /** Words for the request that runs. false: it did not take them, and the bubble says so. */
    private fun add(words: String): Boolean {
        if (words.isBlank()) return false
        // Consecutive scrolls are separate requests, not a correction for the planner.
        scrolls?.let {
            if (pending == null && scroll(words)) {
                it.addLast(words)
                return true
            }
            scrolls = null
        }
        val taken = driver.hear(words)
        state = state.copy(answer = says(when {
            taken -> Line(Line.Key.HEARD_WORDS, words.flat.cut(80))
            pending != null -> Line(Line.Key.NEED_YES_NO)
            else -> Line(Line.Key.COULD_NOT_TAKE_IN)
        }))
        return taken
    }

    /** Typed requests have no proof of which card was seen. They can stop or change the work but never approve. */
    @Synchronized fun say(text: String) {
        val words = text.trim()
        if (containsSecret(words)) {
            val fail = refusal()
            if (work == null) halt(false, fail) else state = state.copy(answer = fail.say)
        } else if (stopping(words)) stop()
        else if (work != null) add(words)
        else if (words.isNotBlank()) begin(words)
    }

    private fun begin(words: String) {
        cancelHearing()
        hush()
        state = View(Mode.WORKING, heard = words, run = ++runs)
        val request = driver
        val book = routines
        scrolls = if (scroll(words)) ArrayDeque() else null
        val next = scope.launch(Dispatchers.IO, start = CoroutineStart.LAZY) {
            val me = coroutineContext.job
            turns.withLock {
                synchronized(this@Session) {
                    if (work !== me) return@launch
                    running = me
                }
                try {
                    val routine = book?.find(words)
                    val goals = ArrayDeque(routine?.goals ?: listOf(words))
                    while (goals.isNotEmpty()) {
                        ensureActive()
                        val goal = goals.removeFirst()
                        if (containsSecret(goal)) {
                            synchronized(this@Session) { if (work === me) halt(false, refusal()) }
                            return@launch
                        }
                        val choice = settings.all
                        val shut = closed?.all.orEmpty()
                        val talk = synchronized(this@Session) {
                            ensureActive()
                            if (routine != null) scrolls = null
                            if (preferences != choice || privateList != shut) recent.clear()
                            preferences = choice
                            privateList = shut
                            state = View(Mode.WORKING, heard = goal, run = state.run)
                            voiceError = null
                            val time = now()
                            // A clock that somebody sets back never makes it last longer.
                            val since = passed() - TALK
                            recent.removeAll { time - it.at !in 0L..TALK || it.since < since }
                            recent.map { it.text }
                        }
                        val outcome = request.run(goal, talk)
                        ensureActive()
                        val english = request.englishSay
                        val result = when {
                            outcome.localOnly -> outcome.copy(aloud = "")
                            containsSecret(outcome.say) || containsSecret(outcome.aloud) || containsSecret(english) || outcome.steps.any(::containsSecret) -> refusal()
                            else -> record((listOf(goal) + request.added).joinToString(". "), outcome, english, choice)
                        }
                        val success = result.status in setOf(Status.DONE, Status.ANSWER)
                        val spoken = synchronized(this@Session) {
                            ensureActive()
                            if (success && !result.usedModel) scrolls?.removeFirstOrNull()?.let {
                                goals.addLast(it)
                                return@synchronized null
                            }
                            if (!success || goals.isEmpty()) done(result)
                            if (!result.localOnly) speak(result.aloud)
                            else if (result.speakHere && !containsSecret(result.say)) speak(result.say, here = true)
                            last
                        }
                        if (!success || goals.isEmpty()) break
                        spoken?.join()
                    }
                } catch (e: CancellationException) {
                    throw e
                } catch (_: Exception) {
                    synchronized(this@Session) {
                        if (work === me) done(Line(Line.Key.SOMETHING_WENT_WRONG).let { Outcome(Status.ERROR, says(it), english = it.toString()) })
                    }
                } finally {
                    synchronized(this@Session) { running = null }
                }
            }
        }
        work = next
        next.start()
    }

    private fun record(goal: String, result: Outcome, englishSay: String, choice: Settings.All): Outcome {
        val at = now()
        val text = result.say.ifBlank { if (result.status == Status.STOPPED) says(Line(Line.Key.STOPPED)) else "" }
        val english = englishSay.ifBlank { if (result.status == Status.STOPPED) Line(Line.Key.STOPPED).toString() else "" }
        val entry = History.Entry(at, goal, result.status, text, result.steps, if (result.usedModel) choice.model else "")
        val saved = try { history.add(entry); true } catch (_: Trouble) { false }
        synchronized(this) {
            // Keep diagnostics in local history without resending failed requests to the model.
            if (work === running && result.status != Status.STOPPED && result.status != Status.ERROR &&
                history.canKeep(entry) && !containsSecret(english)) {
                val since = passed()
                recent.add(Talk(at, since, "user: " + goal.cut(400)))
                recent.add(Talk(at, since, "assistant: " + english.cut(400)))
                while (recent.size > 12) recent.removeAt(0)
            }
        }
        if (saved) return result.copy(say = text, english = english)
        val notice = Line(Line.Key.HISTORY_SAVE_FAILED)
        return result.copy(say = noted(text, says(notice)), english = noted(english, notice.toString()))
    }

    /** What else there is to know stands on a line of its own: "77 Install a voice" would be no sentence. */
    private fun noted(text: String, vararg notes: String?) = notes.fold(text) { all, note ->
        // The voice can fail at the question and again at the answer. Once is enough.
        if (note.isNullOrBlank() || note in all.lines()) all else if (all.isBlank()) note else "$all\n$note"
    }

    private fun done(result: Outcome) {
        scrolls = null
        work = null
        val missed = Line(Line.Key.DONE_BEFORE_FINISHED).takeIf { hearing != null }
        cancelHearing()
        val shown = result.copy(
            say = noted(result.say, voiceError?.shown, missed?.let(says)),
            english = noted(result.english, voiceError?.english, missed?.toString()),
        )
        state = state.copy(mode = Mode.DONE, finishedAt = now(), level = 0f, question = null, asked = null, again = false, outcome = shown, touch = null, action = Event.Hold.Action.NONE)
    }

    @Synchronized private fun show(event: Event) {
        if (work == null || work !== running) return
        val words = when (event) {
            is Event.Did -> event.what
            is Event.Mark -> event.name
            is Event.Said -> event.sentence
            else -> null
        }
        if (words != null && containsSecret(words)) {
            halt(false, refusal())
            return
        }
        state = when (event) {
            is Event.Did -> state.copy(steps = (state.steps + event).takeLast(8), touch = null)
            is Event.Touch -> state.copy(touch = event)
            is Event.Mark -> state.copy(mark = event)
            Event.Unmark -> state.copy(mark = null)
            is Event.Numbers -> {
                numbered = event.at.isNotEmpty()
                state.copy(numbers = event.at)
            }
            is Event.Said -> {
                speak(event.sentence)
                state.copy(answer = (state.answer + " " + event.sentence).trim())
            }
            Event.Released -> state.copy(touch = null)
            Event.Thinking, is Event.Hold, is Event.Repair -> state
        }
    }

    private suspend fun ask(hold: Event.Hold): Boolean {
        val q = Question(hold, passed())
        synchronized(this) {
            if (running == null || running !== work) return false
            if (containsSecret(hold.question) || containsSecret(hold.canonical) || hold.asked?.texts.orEmpty().any(::containsSecret)) {
                halt(false, refusal())
                return false
            }
            pending = q
            state = state.copy(mode = Mode.ASKING, question = q.shown, asked = hold.asked, again = hold.again, action = hold.action)
            if (pending === q && voice.automaticQuestions) speak(q.shown, q)
        }
        try {
            while (true) {
                val left = synchronized(this) { q.remaining(passed()) }
                if (left == 0L) return false
                withTimeoutOrNull(left) { q.reply.await() }?.let { return it }
            }
        } finally {
            synchronized(this) { if (pending === q) release() }
        }
    }

    /** The card shows this question on several pages. Tell it at once and after every turn: yes counts on the last page only. */
    @Synchronized fun pages(question: String, shown: Shown) {
        pending?.takeIf { it.shown === question }?.pages = shown
    }

    /** Only actual page turns extend reading time. Neither a redraw nor uncovering the window does. */
    @Synchronized fun questionTime(question: String, turned: Boolean = false): Long? =
        pending?.takeIf { it.shown === question }?.remaining(passed(), turned)

    @Synchronized fun readQuestion(question: String) {
        val q = pending ?: return
        if (q.shown === question && q.seen && q.remaining(passed()) > 0 && speaking == null && hearing == null) speak(q.shown, q)
    }

    /** An answer to an older question does nothing, and neither does a yes before the last page. */
    @Synchronized fun answer(question: String, yes: Boolean) {
        val q = pending ?: return
        if (q.shown !== question || state.question !== question || yes && !q.seen) return
        release()
        q.reply.complete(yes && q.remaining(passed()) > 0)
    }

    private fun release() {
        pending = null
        cancelHearing()
        hush()
        state = state.copy(mode = Mode.WORKING, level = 0f, question = null, asked = null, again = false, touch = null, action = Event.Hold.Action.NONE)
    }

    // Keep streamed sentences in order. A hush also drops every sentence still waiting.
    private fun speak(text: String, question: Question? = null, here: Boolean = false) {
        if (!preferences.speaks || text.isBlank() || hearing != null && question == null) return
        val before = last
        val turn = generation
        last = scope.launch(Dispatchers.IO) {
            before?.join()
            audio.withLock {
                val me = coroutineContext.job
                synchronized(this@Session) {
                    if (turn != generation) return@launch
                    speaking = me
                }
                try {
                    ensureActive()
                    when {
                        here -> voice.speakHere(text)
                        question != null -> voice.ask(text)
                        else -> voice.speak(text)
                    }
                    synchronized(this@Session) {
                        if (turn == generation && question != null && pending === question) question.read = true
                    }
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    val why = speechProblem(e, Line.Key.SPEAK_FAILED)
                    synchronized(this@Session) {
                        if (turn == generation) {
                            voiceError = why
                            val result = state.outcome
                            if (result != null) state = state.copy(outcome = result.copy(say = noted(result.say, why.shown), english = noted(result.english, why.english)))
                            else state = state.copy(answer = why.shown)
                        }
                    }
                } finally {
                    quietSince = System.nanoTime()
                    synchronized(this@Session) { speaking = null }
                }
            }
        }
    }

    private fun hush() {
        generation++
        speaking?.cancel()
        voice.hush()
    }

    private fun cancelHearing() {
        val old = hearing
        hearing = null
        old?.cancel()
    }

    /** Leave an unfinished request. Listening for Stop or an answer belongs to the work and stays. */
    @Synchronized fun cancelListening() {
        if (state.mode != Mode.LISTENING || work != null) return
        cancelHearing()
        state = View(numbers = state.numbers)
    }

    /** At once, whatever happens. */
    @Synchronized fun stop() = halt(false)

    /** Only if that request still runs. */
    @Synchronized fun stop(run: Int) { if (work != null && state.run == run) halt(false) }

    private fun halt(reset: Boolean, result: Outcome = Outcome(Status.STOPPED, says(Line(Line.Key.STOPPED)), "", english = Line.Key.STOPPED.english)) {
        val old = work
        // What was cut off stays "Stopped". Without a word an older result would look like its own.
        val empty = reset && old == null && state.outcome?.status != Status.STOPPED
        scrolls = null
        work = null
        pending = null
        old?.cancel()
        driver.halt()
        cancelHearing()
        hush()
        if (reset || numbered) {
            driver = pilot(::ask, ::show)
            numbered = false
        }
        state = if (empty) View() else View(Mode.DONE, outcome = result)
    }

    /** Put the last result away. */
    @Synchronized fun dismiss() {
        if (state.mode == Mode.DONE) state = View()
    }

    @Synchronized fun reset() {
        recent.clear()
        privateList = emptyList()
        preferences = Settings.All()
        halt(true)
    }
}

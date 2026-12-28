package terp.core

import kotlinx.serialization.json.*

private fun List<String>.array() = JsonArray(map { JsonPrimitive(it) })
private fun JsonElement.strings() = jsonArray.map { it.keptText() }

// A password row is never read. Also keep requests that name a secret out of the records.
private val secret = Regex(
    """(?i)\b(?:pass[\s_-]?(?:words?|phrase|code|key)|pwd|pin|otp|(?:one[\s-]?time|sign[\s-]?in|verification|security|recovery|backup) codes?|""" +
        """api[\s_-]?key|access[\s_-]?token|bearer|contraseña|senha|passwort|mot de passe|parola|пароль|hasło)\b|""" +
        """密码|密碼|パスワード|비밀번호|كلمة المرور|पासवर्ड|sk-[a-zA-Z0-9_-]{16,}|https?://[^\s/?#]*@|""" +
        """[?&#](?:key|token|api_key|password|secret|access_token)="""
)

fun containsSecret(text: String) = secret.containsMatchIn(text)

private fun checkForSecrets(text: String) {
    if (containsSecret(text)) throw Trouble(Line(Line.Key.NO_KEEP_SECRETS))
}

/** Lasting facts about the user, only what they asked to keep. */
class Notes(private val store: Store) {
    private fun load(): List<String>? = store.load("notes", emptyList(), null) {
        it.strings().onEach(::checkForSecrets)
    }
    val all: List<String> get() = synchronized(store) { load().orEmpty() }
    val damaged: Boolean get() = synchronized(store) { load() == null }
    /** Only for notes that cannot be read, and only after the user confirmed it on the page. */
    fun startAgain() = synchronized(store) { if (load() == null) store.delete("notes") }

    fun add(note: String) = synchronized(store) {
        val text = note.flat
        if (text.isEmpty()) throw Trouble(Line(Line.Key.NOTHING_TO_REMEMBER))
        checkForSecrets(text)
        val before = load() ?: throw Trouble(Line(Line.Key.NOTES_UNREADABLE))
        if (before.none { it.equals(text, true) }) {
            if (before.size >= 200) throw Trouble(Line(Line.Key.NOTES_LIMIT, 200))
            store.write("notes", (before + text).array().toString())
        }
    }

    fun remove(note: String): Boolean = synchronized(store) {
        val before = load() ?: throw Trouble(Line(Line.Key.NOTES_UNREADABLE))
        val after = before.filterNot { it.equals(note.flat, true) }
        if (before == after) return false
        store.write("notes", after.array().toString())
        true
    }
}

/** Several requests under one name. */
class Routines(private val store: Store) {
    data class Routine(val name: String, val goals: List<String>)

    private fun load(): List<Routine>? = store.load("routines", emptyList(), null) { saved ->
        saved.jsonArray.map {
            val name = it.jsonObject.getValue("name").keptText()
            val goals = it.jsonObject.getValue("goals").strings()
            checked(Routine(name, goals))
        }
    }

    private fun checked(routine: Routine): Routine {
        val name = routine.name.flat
        val goals = routine.goals.map { it.flat }
        val words = Words.joined(name)
        if (words.isEmpty() || goals.isEmpty() || goals.any { it.isEmpty() }) {
            throw Trouble(Line(Line.Key.ROUTINE_NEEDS_BOTH))
        }
        checkForSecrets(name)
        goals.forEach(::checkForSecrets)
        return Routine(name, goals)
    }

    /** For what is saved from now on. An older routine may have a name that only later got a meaning. It keeps it until somebody gives it another one. */
    private fun named(routine: Routine, old: String? = null) = checked(routine).also {
        if (it.name != old && (taken(it.name) || clashes(it.name, all.map(Routine::name) - old))) throw Trouble(Line(Line.Key.ROUTINE_NAME_TAKEN))
    }

    private fun write(items: List<Routine>) {
        val saved = buildJsonArray {
            items.forEach {
                addJsonObject {
                    put("name", it.name)
                    put("goals", it.goals.array())
                }
            }
        }
        store.write("routines", saved.toString())
    }

    val all: List<Routine> get() = read().orEmpty()
    fun read(): List<Routine>? = synchronized(store) { load() }
    val damaged: Boolean get() = synchronized(store) { load() == null }
    /** Only for routines that cannot be read, and only after the user confirmed it on the page. */
    fun startAgain() = synchronized(store) { if (load() == null) store.delete("routines") }
    fun save(routine: Routine) = synchronized(store) {
        val next = named(routine)
        val before = load() ?: throw Trouble(Line(Line.Key.ROUTINES_UNREADABLE))
        write(before.filterNot { Words.joined(it.name) == Words.joined(next.name) } + next)
    }

    /** Only replace the routine that was shown. A rename must never take another routine’s name. */
    fun change(original: Routine?, routine: Routine): Boolean = synchronized(store) {
        val next = named(routine, original?.name)
        val before = load() ?: throw Trouble(Line(Line.Key.ROUTINES_UNREADABLE))
        if (original != null && original !in before) return false
        if (before.any { it != original && Words.joined(it.name) == Words.joined(next.name) }) return false
        write(if (original == null) before + next else before.map { if (it == original) next else it })
        true
    }

    fun remove(name: String): Boolean = synchronized(store) {
        val before = load() ?: throw Trouble(Line(Line.Key.ROUTINES_UNREADABLE))
        val after = before.filterNot { Words.joined(it.name) == Words.joined(name) }
        if (before == after) return false
        write(after)
        true
    }

    /** Puts one back that was just deleted, where it stood, unless its name is taken by now. */
    fun restore(routine: Routine, at: Int): Boolean = synchronized(store) {
        val next = named(routine)
        val before = load() ?: throw Trouble(Line(Line.Key.ROUTINES_UNREADABLE))
        if (before.any { Words.joined(it.name) == Words.joined(next.name) }) return false
        write(before.toMutableList().apply { add(at.coerceIn(0, size), next) })
        true
    }

    fun find(said: String): Routine? {
        val words = Words.joined(said)
        val bare = bare(said)
        val list = all
        return list.singleOrNull { Words.joined(it.name) == words }
            ?: list.singleOrNull { Words.joined(it.name) == bare }
    }

    companion object {
        private val request = Regex("""^(?:run|start|do|begin) (?:the |my )?|^(?:it's|its) | routine$""")
        private fun bare(said: String) = Words.joined(said).replace(request, "")

        /** "Run Mai" beside "Mai": the same words would start either of them. The same name again is no clash, it is that routine. */
        fun clashes(name: String, others: Collection<String?>) =
            others.any { it != null && Words.joined(it) != Words.joined(name) && bare(it) == bare(name) }

        /** Names that would answer a question, or only stop what runs. As it is written, and as it is heard: "Stop, now" is "stop now". */
        fun taken(name: String) = listOf(name, Words.joined(name)).any { Trust.answer(it) != null || Reflexes.read(it, null, emptyList()) == Move.Stop }

        /** What a button asks for that runs the routine [name]. With "run" before it, an older one called "Stop now" is no order to stop, and "Mai" is no answer. */
        fun request(name: String) = if (taken(name)) "run $name" else name
    }
}

/** What was asked and what came of it. Kept on this phone only. */
class History(private val store: Store, private val now: () -> Long = System::currentTimeMillis) {
    data class Entry(val at: Long, val said: String, val status: Status, val told: String, val steps: List<String>, val brain: String = "")

    private val settings = Settings(store)
    var days: Int
        get() = settings.all.historyDays
        set(value) = synchronized(store) { settings.save(settings.all.copy(historyDays = value), this) }

    /** Nothing while the settings cannot be read. Then nothing is added, and nothing is lost either. */
    private fun kept() = settings.kept()?.historyDays

    val all: List<Entry> get() = synchronized(store) {
        // A read-only or full disk must not prevent startup.
        try { kept()?.let { prune(it) }.orEmpty().sortedByDescending { it.at } } catch (_: Exception) { emptyList() }
    }

    /** The scheduled job must use the same lock and retention setting as a new request. */
    fun removeExpired() = synchronized(store) {
        kept()?.let { prune(it) }
        Unit
    }

    /** A history that cannot be read is never written over. It says so, and only the person can delete it. */
    fun add(entry: Entry) {
        synchronized(store) { kept()?.let { prune(it, entry, strict = true) } }
    }
    fun clear() = synchronized(store) { store.delete("history") }

    /** The History page distinguishes an empty list from a failed read. */
    fun read(): List<Entry>? = synchronized(store) {
        val days = kept() ?: return null
        if (days <= 0) return emptyList()
        prune(days, strict = true).sortedByDescending { it.at }
    }

    /** The shortest of the limits that takes nothing of what is there. A longer one would keep it for longer than the person may have wanted. 0: there is nothing. */
    internal fun reach(): Int = synchronized(store) {
        val saved = load() ?: return 1
        val oldest = saved.minOfOrNull { it.at } ?: return 0
        val age = maxOf(now(), saved.maxOf { it.at }) - oldest
        listOf(1, 7).firstOrNull { age < it * 86_400_000L } ?: 30
    }

    fun remove(entry: Entry): Boolean = synchronized(store) {
        val days = kept()?.takeIf { it > 0 } ?: return false
        val before = prune(days, strict = true)
        if (before.singleOrNull { it.at == entry.at } != entry) return false
        write(before - entry)
        true
    }

    fun restore(entry: Entry): Boolean = synchronized(store) {
        val before = read() ?: return false
        if (before.size >= 500 || before.any { it.at == entry.at }) return false
        val days = kept() ?: return false
        entry in prune(days, entry, strict = true)
    }

    private fun load(): List<Entry>? = store.load("history", emptyList(), null) { saved ->
        saved.jsonArray.map {
            val row = it.jsonObject
            fun text(name: String) = row.getValue(name).keptText()
            Entry(row.getValue("at").jsonPrimitive.long, text("said"), Status.valueOf(text("status")),
                text("told"), row.getValue("steps").strings(), text("brain"))
        }
    }

    /** In the order in which they were added, the newest first. The clock can have been wrong, so the times don't tell which one has to go. */
    internal fun prune(days: Int, entry: Entry? = null, strict: Boolean = false): List<Entry> {
        if (days <= 0) {
            clear()
            return emptyList()
        }
        val before = load() ?: if (strict) throw Trouble("I cannot read the history.") else emptyList()
        val time = now()
        val since = time - days * 86_400_000L
        // A phone that was empty can start with a date long ago. What was saved before is then ahead of the clock, and must still be there once the clock is right.
        val kept = (listOfNotNull(entry?.takeIf { it.at <= time }) + before)
            .filter { it.at > since && it.safe() }.take(500)
        if (before != kept) write(kept)
        return kept
    }

    private fun write(kept: List<Entry>) {
        if (kept.isEmpty()) clear() else store.write("history", buildJsonArray {
            kept.forEach {
                addJsonObject {
                    put("at", it.at)
                    put("said", it.said)
                    put("status", it.status.name)
                    put("told", it.told)
                    put("steps", it.steps.array())
                    put("brain", it.brain)
                }
            }
        }.toString())
    }

    internal fun canKeep(entry: Entry) = entry.safe()

    private fun Entry.safe() =
        listOf(said, told, brain).none(secret::containsMatchIn) && steps.none(secret::containsMatchIn)
}

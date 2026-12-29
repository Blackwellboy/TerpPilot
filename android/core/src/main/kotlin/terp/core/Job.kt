package terp.core

enum class Status { DONE, ANSWER, ASK, FAIL, DECLINED, STOPPED, UNPROVEN, ERROR }

/** [localOnly] prevents ordinary speech, history and reuse as conversation. Only [speakHere] permits the offline voice for such an answer. */
data class Outcome(val status: Status, val say: String, val aloud: String = say, val steps: List<String> = emptyList(), val undo: Boolean = false, val ms: Long = 0, val usedModel: Boolean = false, val localOnly: Boolean = false,
    /** The same before it was translated: for telling one ending from another, never to be shown. */ val english: String = say,
    val speakHere: Boolean = false,
    /** Only what was answered, without the notes that [say] may carry below it. This is what is copied and read out again. */ val words: String = say) {
    /** Those notes, such as a voice that is missing. They are shown apart from the [answer]. */
    val notes: String get() = if (words.isNotBlank() && say.startsWith(words + "\n")) say.substring(words.length + 1) else ""
    val answer: String get() = if (notes.isEmpty()) say else words
}

/** What happens while a request is carried out, for whoever draws it. */
sealed interface Event {
    data object Thinking : Event
    /** [act]: the name of the step, for those who must not repeat [what]. */
    data class Did(val what: String, val ok: Boolean = true, val ms: Long = 0, val act: String = "") : Event
    /** Waiting for the user's yes to this. [asked]: the same as facts, if a control is pressed. If they have no yes, a yes only means "I do it myself". [again]: something in it changed after the last yes. [action]: what the affirmative button does. [canonical]: the untranslated question. */
    data class Hold(
        val question: String,
        val at: Box? = null,
        val asked: Asked? = null,
        val again: Boolean = false,
        val action: Action = Action.NONE,
        val canonical: String = question,
    ) : Event {
        enum class Action {
            NONE, DRAFT, SEND, DELETE, ALLOW, ORDER, HOLD, SHOW_APP, TURN_OFF, TURN_ON,
            PRESS, TAP, SWIPE, TYPE, REPLACE, SET, OPEN, SHARE, CALL, PAY, BUY,
            INSTALL, FORGET, REMEMBER, KEEP,
        }
    }
    data object Released : Event
    /** A finger is about to touch here. */
    data class Touch(val at: Box, val amber: Boolean = false) : Event
    /** Show the user where something is. */
    data class Mark(val at: Box, val name: String) : Event
    data object Unmark : Event
    /** Numbers beside controls, to choose by. None: take them away. */
    data class Numbers(val at: List<Box>) : Event
    /** A sentence of an answer that is still being written. */
    data class Said(val sentence: String) : Event
    /** For the log only: what was put right on the way. */
    data class Repair(val why: String) : Event
}

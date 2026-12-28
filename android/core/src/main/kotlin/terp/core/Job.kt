package terp.core

enum class Status { DONE, ANSWER, ASK, FAIL, DECLINED, STOPPED, UNPROVEN, ERROR }

/** How a request ended. [say] is for the bubble, [aloud] for the voice (the same if nothing else is given, "" for silence). [undo]: it can be taken back. [localOnly] prevents speech, history and reuse as conversation. */
data class Outcome(val status: Status, val say: String, val aloud: String = say, val steps: List<String> = emptyList(), val undo: Boolean = false, val ms: Long = 0, val usedModel: Boolean = false, val localOnly: Boolean = false)

/** What happens while a request is carried out, for whoever draws it. */
sealed interface Event {
    data object Thinking : Event
    data class Did(val what: String, val ok: Boolean = true, val ms: Long = 0) : Event
    /** Waiting for the user's yes to this. */
    data class Hold(val question: String, val at: Box? = null) : Event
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

package terp.core

/** Whoever writes the steps and does the thinking. It only returns text: it has no tools and cannot act. */
interface Brain {
    val name: String
    /** How many characters of a screen fit in one question. */
    val room: Int
    val sees: Boolean get() = false
    /** It runs on this phone or in the user's own network, so nobody else hears what is asked. */
    val near: Boolean get() = false
    /** One question in this conversation. [onText] gets each new piece of the answer as it is being written. Gives the whole answer. Throws [Down]. */
    suspend fun ask(text: String, picture: ByteArray? = null, onText: (String) -> Unit = {}): String
    /** Forget the conversation so far. The rules stay. */
    fun fresh()
    /** Get ready before the first question. */
    suspend fun warm() {}
    fun close() {}
}

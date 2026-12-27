package terp.core

/** A step did not run. The text goes back to the brain once, then to the user. */
open class Trouble(why: String) : Exception(why)

/** It may have been done, or not. Nobody should do it a second time without looking. */
class Unsure(what: String) : Exception(what)

/** The user said stop. */
class Halt : Exception("stopped")

/** The user said no to [what]. */
class Declined(val what: String) : Exception(what)

/** The model cannot be used right now, or turned the request down. The text is for the user. */
class Down(why: String) : Exception(why)

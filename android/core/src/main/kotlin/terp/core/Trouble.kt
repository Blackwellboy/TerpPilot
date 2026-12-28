package terp.core

/** A step did not run. The text goes back to the brain once, then to the user. */
open class Trouble(val line: Line?, message: String = line?.toString().orEmpty(), val lines: List<Line>? = null) : Exception(message) {
    constructor(why: String) : this(null, why)
    constructor(line: Line) : this(line, line.toString())
    constructor(lines: List<Line>) : this(null, lines.joinToString(" ", transform = Line::toString), lines)
}

/** It may have been done, or not. Nobody should do it a second time without looking. */
class Unsure(val line: Line?, message: String = line?.toString().orEmpty()) : Exception(message) {
    constructor(what: String) : this(null, what)
    constructor(line: Line) : this(line, line.toString())
}

/** The user said stop. */
class Halt : Exception("stopped")

/** The user said no to [what]. */
class Declined(val what: String) : Exception(what)

/** The model cannot be used right now, or turned the request down. The text is for the user. */
class Down(val line: Line?, message: String = line?.toString().orEmpty()) : Exception(message) {
    constructor(why: String) : this(null, why)
    constructor(line: Line) : this(line, line.toString())
}

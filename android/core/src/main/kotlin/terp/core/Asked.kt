package terp.core

import java.math.BigDecimal

/**
 * What a question is about, as facts: what for, to whom, in which app, the exact text, what it costs.
 * [Facts] fills it from the screen and the control that will be pressed, never from what a model says about them.
 * Two of them are equal only if every part is, so it is another question as soon as anything in it changes.
 */
data class Asked(
    val deed: Deed,
    /** The app's own word on what is pressed. The app's name for it in its code if it shows none, "" if there is neither. */
    val word: String,
    val app: App,
    val how: How = How.TAP,
    val to: List<Who> = emptyList(),
    /** The exact text, whole. With [How.SET] what is chosen. */
    val body: String = "",
    /** What stands in the other boxes, such as the subject of a mail. It goes out with the body. */
    val boxes: List<Gate.Typed> = emptyList(),
    /** What is sent along, bought or deleted, each by the app's name for it. */
    val things: List<String> = emptyList(),
    /** The app's own question, line by line, if it asks one. */
    val says: List<String> = emptyList(),
    /** What the page in front calls itself. */
    val page: String = "",
    val total: Total? = null,
    /** The app says that it cannot be undone. false: nobody knows. */
    val forever: Boolean = false,
    /** What this deed needs and nobody could read. Then there is no yes. */
    val unknown: Set<Part> = emptySet(),
    /** A complete, named set of fields submitted to this app or site. */
    val form: Boolean = false,
) {
    enum class Deed { SEND, POST, SHARE, CALL, BUY, PAY, BOOK, DELETE, INSTALL, ALLOW, SAVE, PRESS }
    enum class How { TAP, HOLD, SWIPE, ENTER, ON, OFF, SET }
    /** [WHICH]: several people have this name, and the screen does not say which one it is. */
    enum class Part { WHO, WHICH, WHAT, TOTAL }

    data class App(val name: String, val pack: String, /** The page's host in a browser. */ val site: String = "")
    /** At least one of the two is there. [number] is a telephone number or an address. */
    data class Who(val name: String, val number: String = "")
    /** [currency] is a code such as "EUR", or the sign if that stands for several, or "". [per]: "month" for what comes back every month. */
    data class Total(val amount: BigDecimal, val currency: String, val per: String = "") {
        override fun toString() = when {
            currency.isEmpty() -> amount.toPlainString()
            currency.first().isLetter() -> amount.toPlainString() + " " + currency
            else -> currency + amount.toPlainString()
        } + if (per.isEmpty()) "" else " / $per"
    }

    /** Can this be answered with yes? If not, the card offers to do it by hand. */
    val yes: Boolean get() = unknown.isEmpty()

    /** Why there is no yes, and what the user can do instead, as translatable [Line]s. */
    fun byHandLines(): List<Line> {
        val why = unknown.map {
            when (it) {
                Part.WHO -> Line(if (deed == Deed.CALL) Line.Key.ASKED_WHO_CALL else Line.Key.ASKED_WHO_TO)
                Part.WHICH -> Line(Line.Key.ASKED_WHICH, to.first().name)
                Part.WHAT -> Line(when (deed) {
                    Deed.SEND -> Line.Key.ASKED_WHAT_SEND
                    Deed.POST -> Line.Key.ASKED_WHAT_POST
                    Deed.SHARE -> Line.Key.ASKED_WHAT_SHARE
                    Deed.CALL -> Line.Key.ASKED_WHAT_CALL
                    Deed.BUY -> Line.Key.ASKED_WHAT_BUY
                    Deed.PAY -> Line.Key.ASKED_WHAT_PAY
                    Deed.BOOK -> Line.Key.ASKED_WHAT_BOOK
                    Deed.DELETE -> Line.Key.ASKED_WHAT_DELETE
                    Deed.INSTALL -> Line.Key.ASKED_WHAT_INSTALL
                    Deed.ALLOW -> Line.Key.ASKED_WHAT_ALLOW
                    Deed.SAVE, Deed.PRESS -> Line.Key.ASKED_WHAT_PRESS
                })
                Part.TOTAL -> Line(Line.Key.ASKED_TOTAL)
            }
        }
        val press = word.isNotBlank() && how != How.ENTER
        val check = when {
            app.name.isNotBlank() && press -> Line(Line.Key.ASKED_CHECK_APP_PRESS, app.name, word)
            app.name.isNotBlank() -> Line(Line.Key.ASKED_CHECK_APP_DO, app.name)
            press -> Line(Line.Key.ASKED_CHECK_HERE_PRESS, word)
            else -> Line(Line.Key.ASKED_CHECK_HERE_DO)
        }
        return why + check
    }

    /** Why there is no yes, and what the user can do instead, in the person's language. */
    fun byHand(says: (Line) -> String): String = byHandLines().joinToString(" ", transform = says)

    /** Why there is no yes, and what the user can do instead. */
    val byHand: String get() = byHand(Line::toString)

    /** Every text in it, to look through for what must never be shown. */
    internal val texts: List<String> get() = listOf(word, body, page) + to.flatMap { listOf(it.name, it.number) } +
        boxes.flatMap { listOf(it.box, it.text) } + things + says
}

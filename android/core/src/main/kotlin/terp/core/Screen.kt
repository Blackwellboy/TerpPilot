package terp.core

/** What a control is. The names are what a brain reads, so they are short and the same as in the other versions of TerpPilot. */
enum class Kind(val word: String) {
    BUTTON("button"), LINK("link"), FIELD("field"), AREA("area"), TEXT("text"), CHECKBOX("checkbox"), RADIO("radio"), TAB("tab"),
    POPUP("popup"), ROW("row"), SLIDER("slider"), IMAGE("image"), MENU("menu"), PROGRESS("progress"), OTHER("other");

    /** Things a name can press. */
    val pressable get() = this in setOf(BUTTON, LINK, TAB, RADIO, CHECKBOX, ROW, MENU, POPUP)
    val holdsText get() = this == FIELD || this == AREA
}

/** A place on the screen in pixels, from the top left corner. */
data class Box(val left: Int, val top: Int, val right: Int, val bottom: Int) {
    val width get() = right - left
    val height get() = bottom - top
    val area get() = width.toLong().coerceAtLeast(0) * height.coerceAtLeast(0)
    val x get() = (left + right) / 2
    val y get() = (top + bottom) / 2
    fun has(x: Int, y: Int) = x in left until right && y in top until bottom
    companion object { val NONE = Box(0, 0, 0, 0) }
}

/** What a brain writes to put a switch on or off. */
fun switchedOn(value: String): Boolean? = when (value.trim().lowercase()) {
    "on", "true", "yes", "1", "checked" -> true
    "off", "false", "no", "0", "unchecked" -> false
    else -> null
}

/** One control on the screen, as the brain sees it. */
data class Row(
    val id: Int,
    val kind: Kind,
    val label: String,
    val value: String = "",
    val hint: String = "",
    val selected: Boolean? = null,
    val enabled: Boolean = true,
    val box: Box = Box.NONE,
    val url: String = "",
    /** It is part of a web page. */
    val web: Boolean = false,
    /** The app's own name for it, such as "send_button". Never shown to a brain. The approval rules read it when nothing else says what an icon does. */
    val code: String = "",
    /** What stands in it is a password. `value` is always empty then. */
    val secret: Boolean = false,
    /** It takes a long press. */
    val holds: Boolean = false,
) {
    val name: String get() = label.ifEmpty { hint.ifEmpty { value.cut(60) } }

    /** A button's words without its numbers: a like count may move on, "Save draft" may not turn into "Publish". */
    val wording: String get() = kind.word + "|" + plain(label)

    /** How it looks, to tell afterwards whether anything changed. */
    val looks: String get() = if (kind == Kind.PROGRESS) label else "$label|$value|${selected ?: "-"}|$enabled"

    /** One line for the brain. [more]: how much of a text box is shown. */
    fun line(more: Int = 300): String = buildString {
        append("[").append(id).append("] ").append(kind.word).append(" ").append(label.cut(160).json)
        if (secret) append(" (password)")
        else if (value.isNotEmpty()) append(" = ").append(value.cut(if (kind == Kind.AREA) more else 300).json)
        else if (hint.isNotEmpty() && hint != label) append(" hint ").append(hint.cut(80).json)
        if (selected == true) append(if (kind == Kind.CHECKBOX) " (on)" else " (selected)") else if (selected == false && kind == Kind.CHECKBOX) append(" (off)")
        if (!enabled) append(" (disabled)")
    }

    companion object {
        private val digits = Regex("\\d+")
        fun plain(s: String) = digits.replace(s, "")
    }
}

enum class Way(val word: String) { DOWN("down"), UP("up"), LEFT("left"), RIGHT("right"), TOP("top"), BOTTOM("bottom");
    companion object { fun of(s: String) = entries.firstOrNull { it.word == s.trim().lowercase() } }
}

/** Keys of the phone itself, and the ones a keyboard has beside the letters. */
enum class PhoneKey(val word: String) { BACK("back"), HOME("home"), RECENTS("recents"), NOTIFICATIONS("notifications"), QUICK_SETTINGS("quick settings"), ENTER("enter"), CLOSE_KEYBOARD("close keyboard");
    companion object { fun of(s: String) = entries.firstOrNull { it.word == s.trim().lowercase() } }
}

/**
 * What is in front on the phone: one window of one app. The real one reads Android's accessibility tree; the tests have one made of plain values.
 * Everything that acts throws [Trouble] if it did not happen, and [Unsure] if nobody can tell.
 */
interface Screen {
    /** The app's name, as people see it. */
    val app: String
    /** Its package, such as "com.android.settings". */
    val pack: String
    val title: String
    /** The address of the page, if this is a browser and it shows one. */
    val url: String get() = ""
    val isBrowser: Boolean get() = false
    /** The same number as long as it is the same window. */
    val key: Int
    val rows: List<Row>
    /** There was more than could be read in time, so what is missing in [rows] may still be there. */
    val partial: Boolean get() = false
    /** The words of a dialog that is open here, or nothing. */
    val dialog: List<String>? get() = null
    /** Why nobody may look here, if the user or this program keeps it private. [rows] is empty then. */
    val closed: String? get() = null
    fun closedLine(reason: String): Line? = Closed.lineOf(reason)
    /** What the user has marked, or nothing. */
    val selection: String? get() = null
    /** What the approval rules know about the phone's languages. */
    val tongue: Tongue get() = Tongue.ENGLISH

    fun read()
    /** The same with more patience: for what a yes depends on. */
    fun readAll() = read()
    fun press(row: Row)
    /** A long press. */
    fun hold(row: Row)
    /** Puts this text in a box, or chooses this option. [add]: after what is there. */
    fun set(row: Row, value: String, add: Boolean = false)
    /** Writes where the cursor is. */
    fun type(text: String)
    /** Moves what can be scrolled. [row]: the list to move, or whatever is biggest. */
    fun scroll(way: Way, row: Row? = null)
    fun key(key: PhoneKey)
    /** A finger on a place, for what no control stands for. */
    fun tap(x: Int, y: Int, long: Boolean = false)
    fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long = 300)
    fun focused(): Row? = null
    /** All of the text in it. A row holds only the beginning of a long one. */
    fun whole(row: Row): String = row.value
    fun row(id: Int?): Row? = id?.let { i -> rows.firstOrNull { it.id == i } }
    /** A picture of it as PNG or JPEG, or nothing: the user has not allowed it, or the app does not let anybody take one.
     *  [keep]: a screenshot for their own gallery. No model gets it, so it needs no leave to send pictures. */
    suspend fun picture(keep: Boolean = false): ByteArray? = null
    val text: String get() = rows.joinToString("\n") { it.label + "\n" + it.value }
}

/** [name]: as it stands on the phone. [other]: the same in the language of TerpPilot, if that is another one. */
data class AppInfo(val name: String, val pack: String, val preferred: Boolean = false, val other: String = "")

/** Everything beyond the window in front. */
interface Phone {
    /** What is in front now. Nothing while the phone is locked. */
    fun current(): Screen?
    val locked: Boolean
    fun apps(): List<AppInfo>
    /** Starts an app or brings it up, by its name or its package, and gives its window once it is there. */
    suspend fun open(app: String): Screen
    /** Opens an address in the user's browser. */
    suspend fun go(url: String): Screen
    /** The size of the display in pixels. */
    val width: Int
    val height: Int
}

/**
 * Sound, light, timers, notes and the like: what needs no window. Each call reads back what it did, and throws if it did not take.
 * Gives words worth telling, or "".
 */
interface Services {
    suspend fun serve(step: Step, screen: Screen?): String

    data class Reply(val english: String, val line: Line? = null) {
        constructor(line: Line) : this(line.toString(), line)
        fun shown(says: (Line) -> String) = line?.let(says) ?: english
    }

    suspend fun reply(step: Step, screen: Screen?): Reply = Reply(serve(step, screen))

    /** Facts for the brain: the time, timers, notes, routines. Short. */
    fun facts(): String = ""
}

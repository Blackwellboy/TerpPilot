package terp.core

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.json.*

/** How the app looks, where the bubble is and how far the first start got.
 * None of it decides what may be read or done. So a change never ends a request, and if it can't be read the usual look is back. */
class Look(private val store: Store) {
    enum class Theme { PHONE, LIGHT, DARK }
    enum class Size(val dp: Int) { SMALL(48), MEDIUM(56), LARGE(72) }
    data class All(
        val theme: Theme = Theme.PHONE,
        /** Colours of the wallpaper, where Android has them. */
        val wallpaper: Boolean = false,
        /** Black on white, white on black, clear edges. */
        val strong: Boolean = false,
        /** Language of the menus as a tag, or "" for the phone's own. Android 13 and later keep it themselves. */
        val menus: String = "",
        val right: Boolean = true,
        /** 0 is the top of the free space, 1 the bottom. */
        val height: Float = .65f,
        val size: Size = Size.MEDIUM,
        /** How much of what lies behind shows through the resting bubble, in percent. Never more than 40. */
        val fade: Int = 0,
        /** At rest only a small tab stays at the edge. */
        val tuck: Boolean = false,
        /** The bubble comes back at this time, in milliseconds since 1970. */
        val away: Long = 0,
        /** A tone when it starts and stops listening. */
        val sounds: Boolean = true,
        /** May a widget show the last answer, and a person's own names for routines? */
        val answers: Boolean = false,
        val names: Boolean = false,
        /** Apps over which the bubble does not rest. This hides the bubble, it does not make an app private. */
        val hidden: Set<String> = emptySet(),
        /** The step of the first start to go on with. */
        val step: Int = 0,
        /** The resting bubble can stay hidden. A pending question still needs an answer. */
        val showBubble: Boolean = true,
    )

    private val now = MutableStateFlow(read())
    val view: StateFlow<All> get() = now.asStateFlow()
    val all: All get() = now.value

    private var unsaved = false

    /** [anyway]: it counts at once and until the app ends, also if it can't be saved, because the person sees it there already. */
    @Synchronized fun change(anyway: Boolean = false, edit: (All) -> All) {
        val next = tidy(edit(now.value))
        if (next == now.value && !unsaved) return
        if (anyway) { unsaved = true; now.value = next }
        store.write("look", buildJsonObject {
            put("theme", next.theme.name)
            put("wallpaper", next.wallpaper)
            put("strong", next.strong)
            put("menus", next.menus)
            put("right", next.right)
            put("height", next.height)
            put("size", next.size.name)
            put("fade", next.fade)
            put("tuck", next.tuck)
            put("away", next.away)
            put("sounds", next.sounds)
            put("answers", next.answers)
            put("names", next.names)
            put("hidden", JsonArray(next.hidden.sorted().map(::JsonPrimitive)))
            put("step", next.step)
            put("showBubble", next.showBubble)
        }.toString())
        unsaved = false
        now.value = next
    }

    private fun tidy(all: All) = all.copy(
        height = if (all.height.isFinite()) all.height.coerceIn(0f, 1f) else .65f,
        fade = all.fade.coerceIn(0, 40), step = all.step.coerceAtLeast(0),
        hidden = all.hidden.filterTo(sortedSetOf()) { it.isNotBlank() })

    private fun read(): All = store.load("look", All(), All()) { saved ->
        val row = saved.jsonObject
        val usual = All()
        // One value that a newer or older version wrote in another way must not take the others with it.
        fun <T> value(name: String, other: T, take: (JsonPrimitive) -> T?): T =
            runCatching { row[name]?.jsonPrimitive?.let(take) }.getOrNull() ?: other
        tidy(All(
            theme = value("theme", usual.theme) { word -> Theme.entries.find { it.name == word.content } },
            wallpaper = value("wallpaper", usual.wallpaper) { it.booleanOrNull },
            strong = value("strong", usual.strong) { it.booleanOrNull },
            menus = value("menus", usual.menus) { it.content.takeIf(tag::matches) },
            right = value("right", usual.right) { it.booleanOrNull },
            height = value("height", usual.height) { it.floatOrNull },
            size = value("size", usual.size) { word -> Size.entries.find { it.name == word.content } },
            fade = value("fade", usual.fade) { it.intOrNull },
            tuck = value("tuck", usual.tuck) { it.booleanOrNull },
            away = value("away", usual.away) { it.longOrNull },
            sounds = value("sounds", usual.sounds) { it.booleanOrNull },
            answers = value("answers", usual.answers) { it.booleanOrNull },
            names = value("names", usual.names) { it.booleanOrNull },
            hidden = runCatching { row["hidden"]?.jsonArray?.map { it.jsonPrimitive.content }?.toSet() }.getOrNull().orEmpty(),
            step = value("step", usual.step) { it.intOrNull },
            showBubble = value("showBubble", usual.showBubble) { if (it.isString) null else it.booleanOrNull },
        ))
    }

    private companion object { val tag = Regex("""[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*""") }
}

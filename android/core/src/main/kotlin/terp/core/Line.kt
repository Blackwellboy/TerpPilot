package terp.core

import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.util.Locale

/** One sentence from core, with its arguments. [toString] is always English; the app turns it into the person's language. */
data class Line(val key: Template, val args: List<Any> = emptyList()) {
    constructor(key: Template, vararg args: Any) : this(key, args.toList())

    init {
        require(args.size == key.kinds.length) { "${key.name} expects ${key.kinds.length} args, got ${args.size}" }
        for (i in args.indices) when (key.kinds[i]) {
            'd' -> require(args[i] is Int) { "${key.name} arg $i must be Int" }
            's' -> require(args[i] is String || args[i] is Line || args[i] is Argument) { "${key.name} arg $i must be String, Line or Argument" }
            else -> error("Unknown arg kind ${key.kinds[i]}")
        }
    }

    override fun toString(): String = render(Line::toString)

    fun render(says: (Line) -> String): String {
        val values = args.map { if (it is Line) says(it) else it }.toTypedArray()
        val pattern = if (key.plural && values.first() == 1) key.one else key.english
        return if (values.isEmpty()) pattern else String.format(Locale.ROOT, pattern, *values)
    }

    /** A platform value whose toString is the model's English spelling. */
    interface Argument

    data class Time(val value: LocalTime) : Argument {
        override fun toString(): String = value.format(DateTimeFormatter.ofPattern("HH:mm", Locale.ROOT))
    }

    interface Template {
        val name: String
        val english: String
        val kinds: String
        val one: String get() = ""
        val plural: Boolean get() = one.isNotEmpty()
    }

    enum class Key(override val english: String, override val kinds: String = "", override val one: String = "") : Template {
        // General replies
        REFUSE_SIGN_IN("I cannot handle sign-in details."),
        SOMETHING_WENT_WRONG("Something went wrong. Please check the phone."),
        STOPPED("Stopped."),

        // Pilot
        BUSY("I am still working on the last request."),
        NO_SIGN_IN_PAGE("I cannot read a page with sign-in details."),
        UNLOCK_FIRST("Unlock the phone first."),
        WHAT_TO_DO("What would you like me to do?"),
        DECLINED_ALONE("Okay, I left it alone."),
        DECLINED_STOPPED("I stopped there. What I did before that stays."),
        UNPROVEN_CHECK("%1\$s Please check the screen.", "s"),
        COULD_NOT_DO("I could not do that."),
        LOST_CONNECTION("I lost the connection. Please try again."),
        NUMBER_NOT_SHOWN("I did not show that number."),
        NUMBERS_CHANGED("Those numbers no longer match the screen."),
        UNCLEAR_LIST("I could not tell which list you meant."),
        NO_MATCHING_APP("I could not match that app. Check its name on this phone."),
        CANNOT_READ_SCREEN("I cannot read this screen."),
        NO_CONTROLS_TO_NUMBER("I could not find controls to number here."),
        WHICH_NUMBER("Which number?"),
        LIST_KEPT_CHANGING("The list kept changing."),
        UNCLEAR_ITEM("I could not tell which item you meant."),
        ITEM_ALREADY_SELECTED("That item is already selected."),
        CONFIRM_SELECTION_FAILED("I could not confirm the selection."),
        SELECTED_ITEM("Selected %1\$s %2\$s.", "ss"),
        ITEM_NOT_FOUND("I could not find one matching item in this list."),
        FOLDER_NOT_FOUND("I could not find that folder in Files."),
        CONFIRM_FILES_VIEW("I could not confirm the view in Files."),
        APP_SHOWING_FOLDER("%1\$s is showing %2\$s.", "ss"),
        FILES_SHOWING_FOLDER("Files is showing %1\$s.", "s"),
        CONFIRM_FILES_MENU("I could not confirm the Files menu."),
        FILES_OTHER_CATEGORIES("Files shows %1\$s alongside other categories.", "s"),
        NOTHING_TO_UNDO("I have nothing here to undo."),
        UNDO_CHANGED("That changed since I worked on it, so I stopped."),
        OPEN_READABLE_SCREEN("Open a readable screen first."),
        CHECK_WHOLE_SCREEN("I could not check the whole screen."),
        SCREEN_CHANGED_DROPPED_YES("The screen changed while I was waiting, so I dropped that yes."),
        DECLINED_SEND_DRAFT("I filled in the draft and did not send it."),
        DECLINED_CALL_NUMBER("I filled in the number and did not call."),
        DECLINED_NEXT_DIALLER("I filled in the dialler and stopped there."),
        DECLINED_NEXT_DRAFT("I filled in the draft and stopped there."),
        DECLINED_OPEN_DIALLER("I did not open the dialler, and I did not call."),
        DECLINED_OPEN_DRAFT("I did not open the draft, and I did not send anything."),
        CANNOT_CHECK_SCREEN("I cannot check this screen."),
        CANNOT_USE_SCREEN("I cannot use this screen."),
        CANNOT_TAKE_PICTURE("I cannot take a picture here."),
        CONTROL_NOT_LISTED("That control was not listed."),
        PASSWORD_FIELD("I cannot use a password field."),
        CONTROL_DISABLED("That control is disabled."),
        TAP_TEXT_BOX("Tap a text box first."),
        NEED_NEW_PICTURE("I need a new picture first."),
        ALREADY_TRIED_PRESS("I already tried that press. Check the result first."),
        PRIVATE_LIST_READ_FAILED("I could not read your private list."),
        DIALOG_OPENED("A dialog opened."),
        SCREEN_SAYS("The screen says “%1\$s”.", "s"),
        SCREEN_SAYS_CHECK("The screen says “%1\$s”. Check that first.", "s"),
        CHECK_WHAT_CHANGED("I could not check what changed."),
        CHECK_WHAT_WRITTEN("I could not check what was written."),
        CHECK_SWITCH("I could not check the switch."),
        CHOOSE_BRAIN("Choose a brain in Settings to do that."),
        CHECK_WITH_DONE("Check the result with done first."),
        CHECKS_NO_RESULT("Those checks do not show a new result. Give a fresh check or use fail."),
        TOO_MANY_STEPS("I stopped after too many steps."),
        FINISH_ONE_ENDING("Please finish with one ending."),
        UNKNOWN_INFO("I do not know what information to use."),
        REPLY_TOO_LONG("The reply was too long. Try a shorter request."),
        NEED_VALID_FIELD("I need a valid %1\$s.", "s"),
        NEED_FIELD("Which field should I change? Please give its full name and value."),
        UNREADABLE_STEP("I could not read that step."),
        SPOT_NOT_FOUND("I could not find that spot."),
        SCREEN_CHANGED_LOOK("The screen changed. Look again first."),
        UNCERTAIN("I could not confirm that it worked."),
        UNCERTAIN_SCREEN_SAYS("I could not confirm that it worked. The screen says “%1\$s”.", "s"),
        BRAIN_SILENT("The brain stopped answering. Please try again."),
        OR_PAIR("%1\$s or %2\$s", "ss"),

        // Reflex and Words
        UNKNOWN_MUSIC_APP("I could not match that music app."),
        TIME_IS("It is %1\$s.", "s"),
        ABOUT_NUMBER("About %1\$s", "s"),
        NO_VOICE_RECORDER("I could not find a voice recorder on this phone."),
        APP_OPEN_NOT_RECORDING("%1\$s is open. I did not start recording.", "s"),
        OPEN_VAULT_YOURSELF("Open %1\$s yourself. I stay out of passwords and private spaces.", "s"),
        OPEN_THAT_APP_YOURSELF("Open that app yourself. I stay out of passwords and private spaces."),
        CLARIFY_WHICH_ONE("Which one? Tell me its name or ask me to show numbers."),
        CLARIFY_BAD_DATE("That date does not exist. Which date did you mean?"),
        CLARIFY_APP("Which one should I open: %1\$s?", "s"),
        CLARIFY_SAME_APP("Which %1\$s should I open: %2\$s?", "ss"),
        CLARIFY_MULTIPLE_APPS("There is more than one %1\$s app on this phone. Which one should I open?", "s"),
        CLARIFY_VOLUME("Which volume do you mean? Say phone volume for the whole phone."),

        // Phone keys, directions and settings pages
        KEY_BACK("back"),
        KEY_HOME("home"),
        KEY_RECENTS("recents"),
        KEY_NOTIFICATIONS("notifications"),
        KEY_QUICK_SETTINGS("quick settings"),
        KEY_ENTER("enter"),
        KEY_CLOSE_KEYBOARD("close keyboard"),
        PAGE_WIFI("wifi"),
        PAGE_BLUETOOTH("bluetooth"),
        PAGE_BATTERY("battery"),
        PAGE_DISPLAY("display"),
        PAGE_SOUND("sound"),
        PAGE_APPS("apps"),
        PAGE_LOCATION("location"),
        PAGE_ACCESSIBILITY("accessibility"),
        PAGE_NOTIFICATIONS("notifications"),
        PAGE_STORAGE("storage"),
        PAGE_SECURITY("security"),
        PAGE_DEFAULT_APPS("default apps"),

        // Steps (progress and history)
        STEP_PRESSED("Pressed %1\$s", "s"),
        STEP_PRESSED_CONTROL("Pressed a control"),
        STEP_HELD("Held %1\$s", "s"),
        STEP_HELD_CONTROL("Held a control"),
        STEP_ADDED_TEXT("Added text"),
        STEP_ADDED_TEXT_IN("Added text in %1\$s", "s"),
        STEP_WROTE_TEXT("Wrote text"),
        STEP_WROTE_TEXT_IN("Wrote text in %1\$s", "s"),
        STEP_TYPED_TEXT("Typed text"),
        STEP_PRESSED_KEY_ANY("Pressed a key"),
        STEP_SCROLLED_TOP("Scrolled to the top"),
        STEP_SCROLLED_BOTTOM("Scrolled to the bottom"),
        STEP_SCROLLED_DOWN("Scrolled down"),
        STEP_SCROLLED_UP("Scrolled up"),
        STEP_SCROLLED_LEFT("Scrolled left"),
        STEP_SCROLLED_RIGHT("Scrolled right"),
        STEP_SCROLLED_WAY("Scrolled %1\$s", "s"),
        STEP_MARKED("Marked %1\$s", "s"),
        STEP_MARKED_CONTROL("Marked a control"),
        STEP_WAITED("Waited"),
        STEP_HELD_SPOT("Held a spot"),
        STEP_TAPPED("Tapped %1\$s", "s"),
        STEP_TAPPED_SPOT("Tapped a spot"),
        STEP_SWIPED("Swiped on %1\$s", "s"),
        STEP_SWIPED_SCREEN("Swiped on the screen"),
        STEP_VOLUME_SET("Set the volume to %1\$d%%", "d"),
        STEP_VOLUME_CHANGED("Changed the volume"),
        STEP_BRIGHTNESS_SET("Set the brightness to %1\$d%%", "d"),
        STEP_BRIGHTNESS_CHANGED("Changed the brightness"),
        STEP_VOLUME_UP("Turned the volume up"),
        STEP_VOLUME_DOWN("Turned the volume down"),
        STEP_MUTED("Muted media"),
        STEP_UNMUTED("Unmuted media"),
        STEP_VIBRATE("Set the phone to vibrate"),
        STEP_SILENT("Set the phone to silent"),
        STEP_RINGER_ON("Turned the ringer on"),
        STEP_PLAY("Pressed play"),
        STEP_PAUSE("Pressed pause"),
        STEP_NEXT("Pressed next"),
        STEP_PREVIOUS("Pressed previous"),
        STEP_FLASHLIGHT_ON("Turned flashlight on"),
        STEP_FLASHLIGHT_OFF("Turned flashlight off"),
        STEP_DND_ON("Turned do not disturb on"),
        STEP_DND_OFF("Turned do not disturb off"),
        STEP_BRIGHTER("Made the screen brighter"),
        STEP_DARKER("Made the screen darker"),
        STEP_SCREENSHOT("Took a screenshot"),
        STEP_LOCKED("Locked the phone"),
        STEP_BATTERY("Checked the battery"),
        STEP_USED_PHONE("Used the phone"),
        STEP_TIMER_CANCELLED("Opened the timers in Clock"),
        STEP_TIMER_SET("Set a timer"),
        STEP_ALARM_SET("Set an alarm for %1\$s", "s"),
        STEP_ALARM_LATER("Set an alarm for later"),
        STEP_REMEMBERED("Remembered that"),
        STEP_FORGOT("Forgot that"),
        STEP_ROUTINE_SAVED("Saved the routine %1\$s", "s"),
        STEP_ROUTINE_SAVED_UNNAMED("Saved the routine"),
        STEP_PRIVATE_CHECKED("Checked what is private"),
        STEP_PRIVATE_REMOVED("Stopped keeping %1\$s private", "s"),
        STEP_PRIVATE_REMOVED_IT("Stopped keeping it private"),
        STEP_PRIVATE_ADDED("Made %1\$s private", "s"),
        STEP_PRIVATE_ADDED_IT("Made it private"),
        STEP_UNDO("Took it back"),
        STEP_OPENED("Opened %1\$s", "s"),
        STEP_OPENED_APP("Opened an app"),
        STEP_WENT_TO("Went to %1\$s", "s"),
        STEP_WENT_TO_PAGE("Went to a page"),
        STEP_NAVIGATE("Opened Maps. Check the route there."),
        STEP_CALENDAR("Opened Calendar"),
        STEP_MESSAGES("Opened Messages"),
        STEP_DIALLER("Opened the dialler"),
        STEP_SETTINGS("Opened Settings"),
        STEP_SETTINGS_PAGE("Opened %1\$s settings", "s"),
        STEP_READ_SCREEN("Read the screen"),
        STEP_LOOKED_PICTURE("Looked at a picture of the screen"),
        STEP_FINISHED("Finished"),
        STEP_ANSWERED("Answered"),
        STEP_THOUGHT("Thought it over"),
        STEP_ASKED("Asked a question"),
        STEP_FAILED("That step did not work"),
        STEP_UNREADABLE("Could not read a step"),
        STEP_ASKED_APP_OPEN("Asked Android to open an app");

        val resource: String get() = "core_" + name.lowercase(Locale.ROOT)
    }
}

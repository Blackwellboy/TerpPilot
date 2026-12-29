package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

@RunWith(Parameterized::class)
class ReflexTest(private val phrase: String, private val expected: Any?) {
    private data class Choice(val of: Int, val number: Int?)
    private object Time

    @Test fun `only a complete request has a move`() {
        when (expected) {
            is Choice -> assertEquals(phrase, expected.number, Reflexes.pick(phrase, expected.of))
            is List<*> -> assertEquals(phrase, expected, Reflexes.split(phrase))
            Time -> {
                val answer = Reflexes.read(phrase, null, emptyList()) as? Move.Tell
                assertTrue(phrase, answer?.words?.matches(Regex("""It is (?:[01]\d|2[0-3]):[0-5]\d\.""")) == true)
            }
            else -> assertEquals(phrase, expected, Reflexes.read(phrase, screen, apps))
        }
    }

    companion object {
        private val apps = listOf("Maps", "YouTube", "Clock", "WhatsApp", "Spotify", "Google Play Store", "Calendar", "Messages")
            .mapIndexed { i, name -> AppInfo(name, "example.app$i") } + listOf(AppInfo("Notes", "example.one"), AppInfo("Notes", "example.two"))
        private val first = Row(7, Kind.BUTTON, "Save", box = Box(0, 0, 40, 40))
        private val last = Row(5, Kind.BUTTON, "Save", box = Box(0, 70, 40, 110))
        private val screen = object : Screen {
            override val app = "Practice"
            override val pack = "example.practice"
            override val title = "Practice"
            override val key = 1
            override val rows = listOf(
                last, first, Row(4, Kind.BUTTON, "Resend code"), Row(3, Kind.LINK, "Learn more"),
                Row(6, Kind.TAB, "Home"), Row(8, Kind.BUTTON, "Share", enabled = false),
                Row(9, Kind.FIELD, "Search"), Row(10, Kind.TEXT, "Delete"), Row(11, Kind.BUTTON, "Next"),
                Row(12, Kind.BUTTON, "Publish"), Row(13, Kind.BUTTON, "Save", enabled = false)
            )
            override fun read() = error("The caller reads the screen")
            override fun press(row: Row) = error("Unexpected press")
            override fun hold(row: Row) = error("Unexpected hold")
            override fun set(row: Row, value: String, add: Boolean) = error("Unexpected set")
            override fun type(text: String) = error("Unexpected typing")
            override fun scroll(way: Way, row: Row?) = error("Unexpected scroll")
            override fun key(key: PhoneKey) = error("Unexpected key")
            override fun tap(x: Int, y: Int, long: Boolean) = error("Unexpected tap")
            override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) = error("Unexpected swipe")
            override suspend fun picture(keep: Boolean) = error("Unexpected picture")
        }

        @JvmStatic @Parameterized.Parameters(name = "{index} {0}")
        fun sentences(): List<Array<Any?>> = buildList {
            fun expect(value: Any?, vararg phrases: String) {
                for (phrase in phrases) add(arrayOf(phrase, value))
            }
            fun doStep(act: String, vararg args: Pair<String, Any?>) = Move.Do(listOf(Step("do" to act, *args)))
            fun key(name: String) = doStep("key", "keys" to name)
            fun scroll(way: String) = doStep("scroll", "way" to way)
            fun phone(name: String) = doStep("phone", "act" to name)
            fun level(act: String, n: Int) = doStep("phone", "act" to act, "to" to n)
            fun open(name: String) = doStep("open", "app" to name)
            fun go(url: String) = doStep("go", "url" to url)
            fun timer(seconds: Int, label: String = "") = doStep("timer", "seconds" to seconds, "for" to label)
            fun alarm(time: String, label: String = "") = doStep("alarm", "time" to time, "for" to label)

            expect(key("back"), "back", "GO BACK", "take me back", "press back", "go back a page", "press the back button", "Hey Terp, could you go back please?")
            expect(key("home"), "home", "go home", "show my home screen", "go to the home screen", "press home")
            expect(key("recents"), "recents", "open recents", "show recent apps", "show me my recent apps", "app switcher", "open the app switcher", "overview")
            expect(key("notifications"), "notifications", "show notifications", "open my notifications", "pull down the notification shade", "show me the notification bar")
            expect(key("quick settings"), "quick settings", "expand quick settings", "open the quick settings panel", "pull down quick settings")
            expect(key("close keyboard"), "hide keyboard", "close the keyboard", "put away my keyboard", "dismiss keyboard")
            expect(key("enter"), "press enter", "hit enter")
            expect(scroll("down"), "scroll", "scroll down", "page down", "scroll down a bit", "scroll a little bit", "scroll a little bit down", "scroll down more", "go down")
            expect(scroll("up"), "scroll up", "go up", "scroll back up", "scroll up a bit", "scroll a little up", "page up")
            expect(scroll("left"), "scroll left", "scroll left a little")
            expect(scroll("right"), "scroll right", "scroll right a bit")
            expect(scroll("top"), "to the top", "go back to the top", "scroll to the very top", "scroll all the way up", "scroll to the top of this page")
            expect(scroll("bottom"), "to the bottom", "go to the very bottom", "scroll all the way down", "scroll down to the bottom of the list")
            expect(phone("louder"), "louder", "make it louder", "volume up", "turn it up", "turn the volume up", "raise the volume a bit", "turn up my music")
            expect(phone("quieter"), "quieter", "volume down", "turn it down a little", "turn down the sound", "turn my volume down", "lower the volume")
            expect(phone("mute"), "mute", "mute it", "mute the music", "mute the phone")
            expect(phone("unmute"), "unmute", "unmute the sound")
            expect(level("volume", 30), "set my volume to 30", "set the volume to thirty percent", "volume 30%", "change the volume to 30 %")
            expect(level("volume", 0), "volume zero", "put the volume at zero percent")
            expect(level("volume", 47), "turn the volume down to forty seven per cent", "volume forty-seven")
            expect(level("volume", 100), "volume max", "volume full", "volume one hundred percent")
            expect(level("volume", 50), "volume half", "set volume to halfway")
            expect(phone("flashlight on"), "flashlight on", "turn the flashlight on", "turn on my flashlight", "switch on the torch", "torch on")
            expect(phone("flashlight off"), "turn the flash light off", "switch off the flashlight", "torch off", "disable the torch")
            expect(phone("brighter"), "brighter", "make the screen brighter", "increase brightness", "turn up my brightness", "brightness up", "brighten the screen a little")
            expect(phone("darker"), "darker", "dimmer", "dim the screen", "lower the brightness", "decrease screen brightness", "brightness down")
            expect(level("brightness", 50), "brightness 50%", "set screen brightness to half", "set my brightness to fifty")
            expect(level("brightness", 100), "turn display brightness up to maximum", "brightness 100 percent")
            expect(phone("play"), "play", "resume", "play music", "play the song", "resume the podcast", "unpause it")
            expect(phone("pause"), "pause", "pause the music", "pause this song", "stop the music", "stop playback")
            expect(phone("previous"), "previous song", "last track", "go back a track")
            expect(phone("next"), "next track", "skip", "skip this", "skip the song", "skip to the next track")
            expect(phone("screenshot"), "screenshot", "take a screenshot", "grab a screen shot", "capture the screen")
            expect(phone("battery"), "battery", "check battery", "what's my battery level?", "how much battery do I have left?", "battery percentage")
            expect(Time, "what time is it?", "what's the time", "what is the current time", "tell me the time", "what time is it right now?")
            expect(Move.Stop, "stop", "stop now", "stop listening", "cancel", "never mind")
            expect(Move.Undo, "undo", "undo that", "take it back", "undo the last step")
            expect(Move.Numbers, "show numbers", "show me the numbers", "number everything", "put numbers on the buttons", "what can I tap?")
            expect(doStep("navigate", "to" to "home", "how" to "drive"), "navigate home", "navigate to home", "drive me home", "get directions home")
            expect(doStep("navigate", "to" to "home", "how" to "walk"), "walk home", "walking directions home")
            expect(doStep("navigate", "to" to "home", "how" to "bike"), "bike home")

            expect(timer(10), "timer 10 seconds", "set a ten second timer", "start a 10-second timer", "timer for ten secs")
            expect(timer(30), "wake me in a half minute", "timer for a half minute", "set a half-minute timer")
            expect(timer(3630), "timer for 1 hour and a half minute", "timer for one hour and a half min")
            expect(timer(5400), "timer for an hour and a half")
            expect(timer(90), "timer for one and a half minutes")
            expect(null, "timer for a half minute and a half", "timer for a half minute and call Sam")
            expect(timer(5400), "timer for 1 h 30 m", "set a 1 h 30m timer", "timer for 1h30m")
            expect(timer(135), "timer for 2 m 15 s", "wake me in 2m 15 s")
            expect(timer(30), "set a timer for 30 s")
            expect(timer(86400), "timer for 24 h")
            expect(null, "timer for 1 ms", "timer for 1 m 1 m", "timer for 1 s 2 h",
                "timer for 24 h 1 s", "timer for 30 s and open maps")
            expect(timer(30), "timer for half a minute", "set a 30s timer")
            expect(timer(60), "timer for a minute", "start a one minute timer", "set me a timer for 1 min", "start a minute timer", "timer 60sec")
            expect(timer(90), "timer for a minute and a half", "set a one and a half minute timer", "timer for 1.5 minutes", "timer for a minute and thirty seconds", "timer for 1 min 30 sec")
            expect(timer(900), "timer for a quarter of an hour", "create a 15-minute timer")
            expect(timer(900), "timer for quarter of an hour", "timer for one quarter of an hour", "wake me in quarter of an hour",
                "timer for one-quarter of an hour", "set a one-quarter-hour timer")
            expect(timer(900, "tea"), "start a tea timer for quarter of an hour")
            expect(timer(2700), "timer for three-quarters of an hour", "set a three-quarter-hour timer", "timer for three quarters of an hour")
            expect(null, "timer for quarter of an hour tomorrow", "timer for quarter of an hour and text Mia", "timer for two quarters of an hour")
            expect(timer(1800), "set a timer for half an hour", "start a half hour timer")
            expect(timer(3600), "timer for an hour", "timer for sixty minutes", "set a 1-hour timer", "set an hour timer")
            expect(timer(3661), "timer for an hour a minute and a second", "set a timer for 1 hour, 1 minute, and 1 second")
            expect(timer(5400), "timer for an hour and a half", "set a ninety minute timer", "timer for one hour thirty minutes", "timer 1h30m", "timer for 1hr 30min")
            expect(timer(86400), "timer for twenty four hours")
            expect(timer(600, "pasta"), "timer for ten minutes for pasta", "set a ten minute timer for the pasta", "start a pasta timer for ten minutes", "timer for ten minutes called pasta")
            expect(timer(120, "green tea"), "set a timer for two minutes labeled green tea")
            expect(doStep("timer", "cancel" to "pasta"), "cancel my pasta timer", "stop the pasta timer")
            expect(alarm("07:30"), "set an alarm for 07:30", "alarm 7:30am", "wake me up at half past seven in the morning", "alarm at seven thirty a.m.", "wake me at 7:30 AM")
            expect(alarm("07:30", "work"), "alarm for 07:30 for work", "set an alarm for seven thirty am called work")
            expect(null, "alarm at twelve o'clock in the evening", "alarm at 12:15 in the evening",
                "wake me at quarter past twelve in the evening", "set an alarm for 12 in the evening on weekdays")
            expect(alarm("20:00"), "alarm at eight in the evening")
            expect(alarm("12:15"), "alarm at 12:15 pm")
            expect(alarm("00:15"), "alarm at 12:15 am")
            expect(alarm("00:00"), "alarm at midnight", "set my alarm for 12 am", "wake me at 00:00")
            expect(alarm("12:00"), "alarm at noon", "alarm at 12 pm", "wake me up at midday")
            expect(alarm("12:10"), "set an alarm for ten minutes past noon", "alarm at 10 minutes past midday")
            expect(alarm("23:55"), "wake me at five minutes to midnight")
            expect(alarm("00:01"), "alarm at one minute past midnight")
            expect(alarm("11:35"), "alarm at twenty-five minutes to noon")
            expect(null, "alarm at ten minutes past noon am", "alarm at 60 minutes to midnight",
                "alarm at 0 minutes past noon", "alarm at 2 minute past noon", "alarm at 1 minutes to noon",
                "wake me tomorrow at five minutes to midnight")
            expect(alarm("00:00"), "alarm at 12 midnight", "alarm for 12:00 midnight")
            expect(alarm("12:00"), "alarm at 12 noon", "set an alarm for twelve noon")
            expect(alarm("00:30"), "wake me at half past midnight")
            expect(alarm("23:45"), "alarm at quarter to midnight")
            expect(alarm("12:15"), "alarm at quarter past noon")
            expect(alarm("19:05"), "alarm at seven oh five pm", "alarm for 19:05", "alarm at five past seven in the evening")
            expect(alarm("23:05"), "alarm at twenty three oh five", "alarm at twenty-three oh five", "alarm at 23:05")
            expect(alarm("21:30"), "set an alarm for twenty one thirty")
            expect(alarm("22:59"), "wake me at twenty two fifty nine")
            expect(alarm("20:15"), "alarm at twenty fifteen")
            expect(null, "alarm at twenty four oh five", "alarm at twenty three sixty", "alarm at twenty one oh ten",
                "alarm at twenty two thirty pm", "alarm at twenty one thirty then call Sam")
            expect(alarm("19:05"), "alarm clock for 19:05", "set an alarm clock at seven oh five pm")
            expect(alarm("23:45"), "alarm at quarter to twelve am", "alarm for 11:45 pm")
            expect(alarm("13:15"), "set an alarm for a quarter past one in the afternoon", "alarm 13:15")
            expect(alarm("20:00"), "alarm for 8pm", "set an alarm for eight o'clock in the evening")

            expect(Move.Tell("5"), "what is two plus three?", "calculate 2+3", "add two and three", "ten divided by two", "subtract 5 from 10", "10/2", "twenty minus fifteen", "25% of 20")
            expect(Move.Tell("391"), "what's 17 times 23", "multiply seventeen by twenty three", "17 × 23")
            expect(Move.Tell("3.75"), "1.5 plus 2.25", "15 ÷ 4", "divide 15 by 4")
            expect(Move.Tell("0.3"), "0.1 plus 0.2", "10 percent of 3")
            expect(Move.Tell("-40 °F"), "−40 celsius in fahrenheit")
            expect(Move.Tell("-3"), "five minus eight", "negative one times three", "−1 × 3", "6 + −9", "5 − 8", "-1 × 3")
            expect(Move.Tell("About 0.33333333"), "one divided by three")
            expect(Move.Tell("123"), "add one hundred and twenty to three", "Add 14 to a hundred and nine", "add fourteen and one hundred and nine",
                "add a hundred and nine and fourteen", "add negative two to a hundred and twenty-five")
            expect(null, "add negative two hundred and forty", "add -two hundred and forty", "add two hundred and forty",
                "add a hundred and seven", "add two hundred forty", "add 240")
            expect(Move.Tell("-160"), "add negative two hundred to forty")
            expect(Move.Tell("-234"), "add negative two hundred and forty and six")
            expect(Move.Tell("246"), "add two hundred and forty and six")
            expect(Move.Tell("309"), "add a hundred and two hundred and nine", "add two hundred and nine to a hundred")
            expect(Move.Tell("-2"), "what is minus five plus three?", "calculate minus 5 + 3", "work out minus 5 minus minus 3")
            expect(Move.Tell("8"), "what's 5 minus minus 3?", "how much is five minus minus three?", "compute 5 - minus 3")
            expect(Move.Tell("-8"), "tell me what is minus 5 minus 3", "what is minus 4 times 2", "calculate 16 divided by minus 2")
            expect(Move.Tell("2"), "what is 5 plus minus 3?", "calculate minus 10 divided by minus 5", "what is minus 25% of minus 8?", "5 − 3")
            expect(Move.Tell("0.75"), "what is minus 1.5 plus 2.25?")

            expect(go("https://example.com/"), "go to example.com", "open example dot com", "please open HTTPS://Example.com")
            expect(go("https://example.org/Some/Path"), "go to example.org/Some/Path")
            expect(go("https://www.google.com/search?q=red+pandas"), "search for red pandas", "google red pandas", "search the web for red pandas", "look up red pandas on the web")
            expect(go("https://www.youtube.com/results?search_query=Mia+Live"), "search YouTube for Mia Live", "search for Mia Live on you tube", "look up Mia Live in YouTube")
            expect(go("https://github.com/search?q=C%2B%2B"), "search GitHub for C++")
            expect(go("https://open.spotify.com/search/red%20pandas"), "search for red pandas on Spotify")
            expect(go("https://www.google.com/maps/search/?api=1&query=Central+Station"), "search maps for Central Station")
            expect(go("https://www.google.com/search?q=salt+and+pepper"), "search for \"salt and pepper\"", "search for “salt and pepper”")
            expect(go("https://www.reddit.com/search/?q=tea+%26+coffee"), "search Reddit for tea & coffee")
            expect(go("https://www.google.com/search?q=salt+and+pepper"), "search for 'salt and pepper'", "search for ‘salt and pepper’")
            expect(go("https://www.google.com/search?q=O%E2%80%99Brien++Park"), "search for “O’Brien  Park”")
            expect(go("https://www.google.com/search?q=O%27Brien"), "search for O'Brien")
            expect(go("https://www.google.com/search?q=rock+%27n%27+roll"), "search for rock 'n' roll")
            expect(go("https://www.google.com/search?q=Cats++Dogs"), "search  for \"Cats  Dogs\"")

            expect(open("Maps"), "open maps", "launch Maps", "switch to Maps", "open the maps app", "go back to maps")
            expect(open("Clock"), "open Clock", "bring up Clock", "start the Clock app")
            expect(open("YouTube"), "open you tube", "launch youtube", "switch over to YouTube")
            expect(open("WhatsApp"), "switch back to what's app")
            expect(open("Spotify"), "open spot if I")
            expect(doStep("click", "id" to 3), "click learn more", "tap the learn more link")
            expect(doStep("click", "id" to 6), "tap Home", "click on the home tab")
            expect(doStep("click", "id" to 11), "press next", "click on next")
            expect(doStep("click", "id" to 12), "tap publish")
            expect(Move.Which(listOf(first, last)), "tap save", "click the save button")

            expect(Choice(5, 3), "three", "3", "tap number three", "pick the third one", "option 3", "choose #3", "the 3rd one")
            expect(Choice(5, 1), "top", "the first one", "number one")
            expect(Choice(5, 5), "bottom", "the last one", "five", "option five please")
            expect(Choice(30, 21), "twenty one", "option twenty-one")
            expect(Choice(5, null), "six", "zero", "half", "two or three", "not three", "don't press 3", "three and delete", "3.5", "two more", "number", "99999999999999999")
            expect(Choice(0, null), "first")
            expect(listOf("Open Maps", "turn the volume up"), "Open Maps and turn the volume up")
            expect(listOf("go home", "open Maps", "volume down"), "go home, then open Maps and then volume down")
            expect(listOf("Open Clock", "go back"), "Open Clock. go back")
            for (s in listOf("write open Maps and go home", "open Maps and tell me what you see", "open Maps and don't scroll", "search for salt and pepper", "timer for an hour and a half", "call Tom then open Maps", "if I say open Maps then go home")) expect(listOf(s), s)

            expect(null,
                "open the letter from the bank and tell me what it says", "don't open Maps", "what does play mean",
                "please don't open Maps", "do not open Maps", "never launch Messages", "no, open Maps", "open this letter", "show me what's open", "start the game",
                "open Maps if it's installed", "open Maps and go home", "open Maps then click", "open Maps in the morning", "open Maps instead of Calendar", "open my bank statement",
                "open an app", "switch apps for me", "switch to what I had before", "can I open Maps?", "what's on YouTube", "who uses Spotify",
                "back up my phone", "go back to last Christmas", "go home unless I'm on a call", "notifications from Priya", "read my notifications", "quick settings won't open",
                "show the numbers in my photo", "press send", "tap share", "tap delete", "tap search", "press save and send", "tap save if it's there",
                "press the button", "press the next one twice", "tap publish but wait", "click the first search result", "hold the power button",
                "scroll down until you see Tom", "scroll to the bottom and tell me what it says", "scroll up three times", "scroll down very slowly", "go to the top right",
                "what is the volume", "set volume to 101%", "turn volume to -2", "turn volume to about fifty", "turn the volume up tomorrow", "change brightness by 20%",
                "brightness halfway between 20 and 80", "brightness -1", "flashlight", "turn it on", "turn on the flashlight when I get home", "is the torch on?",
                "play some music by Mia", "play a game", "pause for ten minutes", "skip the ad", "next week", "stop when you're done", "undo all changes since yesterday",
                "cancel a payment", "tell me the time in Tokyo next week", "how much battery will I have tomorrow", "what time is sunset?", "take a screenshot and share it",
                "timer for 0 seconds", "timer for five", "timer for 25 hours", "timer for -1 minutes", "timer for one second then stop", "timer for 3 minutes and 4 minutes",
                "set a timer for 2 minutes and", "set a timer for 3 minutes and tell Tom", "set a timer for 5 minutes tomorrow", "start a timer for tomorrow", "set a timer every minute",
                "alarm for 25:00", "wake me up at 07:70", "set alarm for seven", "alarm for 13 pm", "alarm at 10 pm every other day", "wake me tomorrow at noon", "cancel all timers",
                "what is 12 plus", "two plus three times four", "2 / 0", "add 5 to the total", "5% of this", "what's the square root of two", "3 plus 2 and send it",
                "add two to three and four", "add 5 to 6 to 7", "add two and three and four", "add 14 to a hundred and nine and a half", "add 14 to a hundred and nine apples",
                "minus five plus three", "minus 5 + 3", "5 plus minus 3", "5 minus minus 3", "minus 5 - 3", "add minus 2 to 5", "subtract minus 5 from 10",
                "what is minus 5?", "what is minus 5 plus 3 times 2?", "what is 5 minus minus 3 minus 1?", "what is minus minus 5 plus 3?",
                "what is 5 plus minus minus 3?", "what is minus -5 plus 3?", "what is minus negative 5 plus 3?", "what is minus −5 plus 3?", "what is 5 plus minus −3?",
                "open javascript:alert(1)", "go to https://example.com@other.org", "go to example.com then press enter", "go to dot com", "go to example dot com later",
                "search for cats and tell me what you find", "search for my messages", "search for the", "search for this", "search for maps on an unknown app",
                "search WhatsApp for Tom", "search for cats in Messages", "look up the balance on my account", "search the web for ...", "search for", "search for cats then go back",
                "tap the save link", "tap next tab", "start a timer for 2 minutes for 3 hours", "timer for two minutes for three hours",
                "search for “cats\"", "search for “cats”, then “dogs”", "search for “cats",
                "alarm at 12twelve noon", "alarm at quarter past noon am", "alarm at 12:0012 midnight",
                "search for 'cats' and 'dogs'", "search for ‘cats", "search for 'cats’",
                "Google Maps directions to 123 Main St", "Google Drive quarterly report",
                "google maps", "google drive", "google play store", "look up Priya", "search for cats. Tell me what you find", "search for cats show me the first one",
                "open Notes", "open Maps..", "tap save…", "volume up 10%", "turn the brightness down 30 percent", "negative -2 plus 3", "−−2 plus 3", "−1 km to metres", "split −20 between two",
                "navigate home via the shops", "get me home next week", "hide keyboard shortcuts", "", "  ", "open " + "a".repeat(400)
            )
        }
    }
}

package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** 80 ordinary requests on a Galaxy, carried out: which ones the rules know, and which ones they leave to a model. */
class GalaxyRequestsTest {

    private enum class Route { OPEN, SERVICE, KEY, ASK_GATE, VAULT_REFUSED, COMPOUND, PLANNER }

    private data class Case(
        val id: Int,
        val phrase: String,
        val short: Boolean,
        val route: Route,
        val detail: String = "",
    )

    private fun stockGalaxyApps(internetLabel: String = "Samsung Internet") = listOf(
        AppInfo(internetLabel, "com.sec.android.app.sbrowser"),
        AppInfo("Chrome", "com.android.chrome"),
        AppInfo("Messages", "com.google.android.apps.messaging"),
        AppInfo("Gallery", "com.sec.android.gallery3d"),
        AppInfo("Photos", "com.google.android.apps.photos"),
        AppInfo("My Files", "com.sec.android.app.myfiles"),
        AppInfo("Calculator", "com.sec.android.app.popupcalculator"),
        AppInfo("Samsung Notes", "com.samsung.android.app.notes"),
        AppInfo("Samsung Health", "com.sec.android.app.shealth"),
        AppInfo("Phone", "com.samsung.android.dialer"),
        AppInfo("Clock", "com.sec.android.app.clockpackage"),
        AppInfo("Calendar", "com.samsung.android.calendar"),
        AppInfo("Contacts", "com.samsung.android.app.contacts"),
        AppInfo("Camera", "com.sec.android.app.camera"),
        AppInfo("Voice Recorder", "com.sec.android.app.voicenote"),
        AppInfo("Modes and Routines", "com.samsung.android.app.routines"),
        AppInfo("Galaxy Store", "com.sec.android.app.samsungapps"),
        AppInfo("SmartThings", "com.samsung.android.oneconnect"),
        AppInfo("Samsung Wallet", "com.samsung.android.spay"),
        AppInfo("Samsung Pass", "com.samsung.android.samsungpass"),
        AppInfo("Secure Folder", "com.samsung.knox.securefolder"),
        AppInfo("Samsung Find", "com.samsung.android.app.find"),
        AppInfo("Bixby", "com.samsung.android.bixby.agent"),
        AppInfo("Reminder", "com.samsung.android.app.reminder"),
        AppInfo("Samsung Members", "com.samsung.android.voc"),
        AppInfo("Email", "com.samsung.android.email.provider"),
        AppInfo("Gaming Hub", "com.samsung.android.game.gamehome"),
        AppInfo("Weather", "com.sec.android.daemonapp"),
        AppInfo("Good Lock", "com.samsung.android.goodlock"),
        AppInfo("Settings", "com.android.settings"),
        AppInfo("Maps", "com.google.android.apps.maps"),
        AppInfo("YouTube", "com.google.android.youtube"),
        AppInfo("Gmail", "com.google.android.gm"),
        AppInfo("Spotify", "com.spotify.music"),
    )

    private fun dualGalaxyApps(internetLabel: String = "Samsung Internet") = stockGalaxyApps(internetLabel) + listOf(
        AppInfo("Messages", "com.samsung.android.messaging"),
        AppInfo("Gallery", "com.google.android.apps.photosgo"),
        AppInfo("Files", "com.google.android.apps.nbu.files"),
        AppInfo("Calculator", "com.google.android.calculator"),
        AppInfo("Keep Notes", "com.google.android.keep"),
        AppInfo("Fit", "com.google.android.apps.fitness"),
        AppInfo("Phone", "com.google.android.dialer"),
        AppInfo("Clock", "com.google.android.deskclock"),
        AppInfo("Calendar", "com.google.android.calendar"),
        AppInfo("Contacts", "com.google.android.contacts"),
    )

    private fun galaxyPhone(apps: List<AppInfo> = stockGalaxyApps()) = FakePhone(
        rows = listOf(
            Row(1, Kind.BUTTON, "Search"),
            Row(2, Kind.FIELD, "Note"),
            Row(3, Kind.BUTTON, "Save"),
        ),
        app = "One UI Home",
        pack = "com.sec.android.app.launcher",
    ).apply {
        installed = apps
        photo = byteArrayOf(1)
    }

    private class ScriptedBrain(vararg val replies: String) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            val reply = replies.getOrElse(asked.lastIndex) { "" }
            if (reply.isNotEmpty()) onText(reply)
            return reply
        }
        override fun fresh() {}
    }

    private fun read(phrase: String, apps: List<AppInfo>) = Reflexes.read(phrase, galaxyPhone(apps), apps)

    private val eightyCases = listOf(
        // 40 short requests (2 to 5 words)
        Case(1, "open My Files", true, Route.OPEN, "open My Files"),
        Case(2, "open Samsung Notes", true, Route.OPEN, "open Samsung Notes"),
        Case(3, "open Notes", true, Route.OPEN, "open Samsung Notes"),
        Case(4, "open Internet", true, Route.OPEN, "open Samsung Internet"),
        Case(5, "open Messages", true, Route.OPEN, "open Messages"),
        Case(6, "open Gallery", true, Route.OPEN, "open Gallery"),
        Case(7, "open Calculator", true, Route.OPEN, "open Calculator"),
        Case(8, "open Health", true, Route.OPEN, "open Samsung Health"),
        Case(9, "open Phone", true, Route.OPEN, "open Phone"),
        Case(10, "open Modes and Routines", true, Route.OPEN, "open Modes and Routines"),
        Case(11, "open Voice Recorder", true, Route.OPEN, "open Voice Recorder"),
        Case(12, "open Galaxy Store", true, Route.OPEN, "open Galaxy Store"),
        Case(13, "open SmartThings", true, Route.OPEN, "open SmartThings"),
        Case(14, "open Samsung Wallet", true, Route.OPEN, "open Samsung Wallet"),
        Case(15, "open Samsung Find", true, Route.OPEN, "open Samsung Find"),
        Case(16, "open Samsung Pass", true, Route.VAULT_REFUSED),
        Case(17, "show my Secure Folder", true, Route.VAULT_REFUSED),
        Case(18, "open Secure Folder", true, Route.VAULT_REFUSED),
        Case(19, "open the quick panel", true, Route.KEY, "key quick settings"),
        Case(20, "open the notification panel", true, Route.KEY, "key notifications"),
        Case(21, "turn on power saving", true, Route.PLANNER),
        Case(22, "open Power saving", true, Route.SERVICE, "settings:battery"),
        Case(23, "turn on Edge lighting", true, Route.PLANNER),
        Case(24, "start a voice recording", true, Route.OPEN, "open Voice Recorder|I did not start recording."),
        Case(25, "scroll capture this", true, Route.PLANNER),
        Case(26, "take a screenshot", true, Route.SERVICE, "phone:screenshot"),
        Case(27, "turn on Privacy Display", true, Route.PLANNER),
        Case(28, "turn on Eye comfort shield", true, Route.PLANNER),
        Case(29, "turn on Dark mode", true, Route.PLANNER),
        Case(30, "turn on Always On Display", true, Route.PLANNER),
        Case(31, "turn on One-handed mode", true, Route.PLANNER),
        Case(32, "turn on Edge panels", true, Route.PLANNER),
        Case(33, "turn on Dolby Atmos", true, Route.PLANNER),
        Case(34, "open Sounds and vibration", true, Route.SERVICE, "settings:sound"),
        Case(35, "open Device care", true, Route.PLANNER),
        Case(36, "open Downloads", true, Route.PLANNER),
        Case(37, "show my Now Brief", true, Route.PLANNER),
        Case(38, "open AI select", true, Route.PLANNER),
        Case(39, "turn on Sleep mode", true, Route.PLANNER),
        Case(40, "put phone on vibrate", true, Route.SERVICE, "phone:vibrate"),

        // 40 longer requests (6+ words)
        Case(41, "open Samsung Notes and write \"Buy milk\"", false, Route.PLANNER),
        Case(42, "turn on Do not disturb until morning", false, Route.PLANNER),
        Case(43, "split the screen with YouTube and Messages", false, Route.PLANNER),
        Case(44, "set the side button to open Camera", false, Route.PLANNER),
        Case(45, "set the side button to TerpPilot", false, Route.PLANNER),
        Case(46, "turn on Do not disturb right now", false, Route.SERVICE, "phone:do not disturb on"),
        Case(47, "open Power saving settings for me", false, Route.SERVICE, "settings:battery"),
        Case(48, "open Sounds and vibration settings please", false, Route.SERVICE, "settings:sound"),
        Case(49, "open Security and privacy settings please", false, Route.SERVICE, "settings:security"),
        Case(50, "open my Display settings right now", false, Route.SERVICE, "settings:display"),
        Case(51, "open my Notification settings for me", false, Route.SERVICE, "settings:notifications"),
        Case(52, "open my Wi-Fi settings for me", false, Route.SERVICE, "settings:wifi"),
        Case(53, "open my Bluetooth settings for me", false, Route.SERVICE, "settings:bluetooth"),
        Case(54, "open my Storage settings for me", false, Route.SERVICE, "settings:storage"),
        Case(55, "open Default apps in Settings please", false, Route.SERVICE, "settings:default apps"),
        Case(56, "open YouTube in pop-up view please", false, Route.PLANNER),
        Case(57, "start a screen recording with mic audio", false, Route.PLANNER),
        Case(58, "open the power off menu on my phone", false, Route.PLANNER),
        Case(59, "turn off Adaptive brightness in Display settings", false, Route.PLANNER),
        Case(60, "set Battery protection to Maximum at 80 percent", false, Route.PLANNER),
        Case(61, "change screen resolution to QHD+ in Display", false, Route.PLANNER),
        Case(62, "set Motion smoothness to Adaptive 120 Hz", false, Route.PLANNER),
        Case(63, "turn on Extra brightness on the display", false, Route.PLANNER),
        Case(64, "turn on Separate app sound for Spotify", false, Route.PLANNER),
        Case(65, "turn on Wi-Fi calling on this screen", false, Route.PLANNER),
        Case(66, "turn off Auto Blocker in Security settings", false, Route.PLANNER),
        Case(67, "put my Galaxy phone in Maintenance mode", false, Route.PLANNER),
        Case(68, "Quick Share this photo to Tom now", false, Route.PLANNER),
        Case(69, "connect my phone to Link to Windows", false, Route.PLANNER),
        Case(70, "start Samsung DeX on the external display", false, Route.PLANNER),
        Case(71, "mirror my screen with Smart View now", false, Route.PLANNER),
        Case(72, "turn off the living room lights in SmartThings", false, Route.PLANNER),
        Case(73, "check where my Galaxy Buds are in Samsung Find", false, Route.PLANNER),
        Case(74, "open Interpreter and translate from English to Korean", false, Route.PLANNER),
        Case(75, "use Audio Eraser to remove wind noise here", false, Route.PLANNER),
        Case(76, "open S Pen settings for Air command", false, Route.PLANNER),
        Case(77, "set a ten minute timer for pasta", false, Route.SERVICE, "timer:600:pasta"),
        Case(78, "draft a text to 202 555 0111 saying \"Running late\"", false, Route.ASK_GATE),
        Case(79, "open My Files and turn the volume down", false, Route.COMPOUND, "open My Files+phone:quieter"),
        Case(80, "don't open Secure Folder or turn off Auto Blocker", false, Route.PLANNER),
    )

    @Test fun `all eighty Galaxy requests match expected local or planner routes without doing more than asked`() = runBlocking {
        assertEquals(80, eightyCases.size)
        assertEquals(40, eightyCases.count { it.short })
        assertEquals(40, eightyCases.count { !it.short })
        var localCount = 0
        val mismatches = mutableListOf<String>()
        for (item in eightyCases) {
            val words = item.phrase.trim().split(Regex("""\s+""")).size
            if (item.short) assertTrue("#${item.id} should be short (<=5 words): ${item.phrase}", words in 2..5)
            else assertTrue("#${item.id} should be longer (>=6 words): ${item.phrase}", words >= 6)

            val phone = galaxyPhone()
            val questions = mutableListOf<Event.Hold>()
            val outcome = Pilot(phone, phone, { null }, { null }, { questions.add(it); false }).run(item.phrase)
            if (!outcome.usedModel) localCount++
            val actualRoute = when {
                outcome.usedModel -> {
                    if (phone.did.isNotEmpty() || phone.served.isNotEmpty() || questions.isNotEmpty()) {
                        mismatches += "#${item.id} [${item.phrase}] planner route acted locally: did=${phone.did} served=${phone.served}"
                    }
                    Route.PLANNER to ""
                }
                outcome.status == Status.DECLINED && questions.size == 1 && phone.did.isEmpty() && phone.served.isEmpty() ->
                    Route.ASK_GATE to questions.single().question.lineSequence().first()
                outcome.status == Status.FAIL && phone.did.isEmpty() && phone.served.isEmpty() && "yourself" in outcome.say ->
                    Route.VAULT_REFUSED to outcome.say
                phone.did.size == 1 && phone.served.size == 1 && outcome.status == Status.DONE -> {
                    val step = phone.served.single()
                    val s = if (step.act == "phone") "phone:${step.string("act")}" else step.act
                    Route.COMPOUND to "${phone.did.single()}+$s"
                }
                phone.served.size == 1 && phone.did.isEmpty() && outcome.status == Status.DONE -> {
                    val step = phone.served.single()
                    val d = when (step.act) {
                        "phone" -> "phone:${step.string("act")}"
                        "settings" -> "settings:${step.string("page")}"
                        "timer" -> "timer:${step.int("seconds")}:${step.string("for")}"
                        else -> step.act
                    }
                    Route.SERVICE to d
                }
                phone.did.size == 1 && phone.served.isEmpty() && phone.did.single().startsWith("open ") && outcome.status == Status.DONE -> {
                    val suffix = if ("|" in item.detail) "|${outcome.say.substringAfter(". ")}" else ""
                    Route.OPEN to (phone.did.single() + suffix)
                }
                phone.did.size == 1 && phone.served.isEmpty() && phone.did.single().startsWith("key ") && outcome.status == Status.DONE ->
                    Route.KEY to phone.did.single()
                else -> Route.PLANNER to "UNEXPECTED status=${outcome.status} did=${phone.did} served=${phone.served} say=${outcome.say}"
            }
            if (actualRoute.first != item.route || (item.detail.isNotEmpty() && actualRoute.second != item.detail)) {
                mismatches += "#${item.id} [${item.phrase}] expected=${item.route}(${item.detail}) actual=${actualRoute.first}(${actualRoute.second})"
            }
        }
        println("Galaxy 80 requests: $localCount/80 local, ${80 - localCount}/80 planner")
        assertTrue("local=$localCount/80\n" + mismatches.joinToString("\n"), mismatches.isEmpty())
        assertEquals(38, localCount)
    }

    @Test fun `vault and Secure Folder opens stay with the user even from a planner`() = runBlocking {
        val closed = Closed(MemoryStore())
        assertNotNull(closed.cover("Samsung Pass", "com.samsung.android.samsungpass", ""))
        assertNotNull(closed.cover("Secure Folder", "com.samsung.knox.securefolder", ""))
        assertNotNull(closed.cover("Private Space", "com.android.privatespace", ""))

        val apps = stockGalaxyApps() + listOf(
            AppInfo("1Password", "com.agilebits.onepassword"),
            AppInfo("Bitwarden", "com.x8bit.bitwarden"),
            AppInfo("Private Space", "com.android.privatespace"),
        )
        for (phrase in listOf("open Secure Folder", "show my Secure Folder", "open Samsung Pass",
            "open 1Password", "open Bitwarden", "open Private Space", "open Locked Folder",
            "Öffne Samsung Pass", "Abre Secure Folder")) {
            val phone = galaxyPhone(apps)
            val questions = mutableListOf<Event.Hold>()
            val outcome = Pilot(phone, phone, { null }, { null }, { questions.add(it); false }).run(phrase)
            assertFalse(phrase, outcome.usedModel)
            assertEquals(phrase, Status.FAIL, outcome.status)
            assertTrue(phrase, phone.did.isEmpty())
            assertTrue(phrase, questions.isEmpty())
            assertTrue("$phrase: ${outcome.say}", "yourself" in outcome.say)
        }
        // Even a planner cannot launch a vault or Secure Folder by label or package.
        for (target in listOf("Samsung Pass", "Secure Folder", "com.samsung.knox.securefolder", "com.x8bit.bitwarden")) {
            val phone = galaxyPhone(apps)
            val brain = ScriptedBrain("""{"do":"open","app":"$target","say":"Opened."}""", """{"do":"key","keys":"home"}""")
            val outcome = Pilot(phone, phone, { brain }, { null }, { true }).run("check my vault")
            assertEquals(target, Status.FAIL, outcome.status)
            assertTrue(target, phone.did.isEmpty())
            assertEquals(target, 1, brain.asked.size)
        }
        // Negative phrasing stays safe and never opens Secure Folder.
        val neg = galaxyPhone(apps)
        val outcome = Pilot(neg, neg, { null }, { null }, { false }).run("don't open Secure Folder")
        assertTrue(outcome.usedModel)
        assertTrue(neg.did.isEmpty())
    }

    @Test fun `open My Files and The apps match full label before stripping leading word`() {
        val stock = stockGalaxyApps()
        val dual = dualGalaxyApps()
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "My Files"))),
            Reflexes.read("open My Files", null, stock))
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "My Files"))),
            Reflexes.read("open My Files", null, dual))
        val withThe = stock + AppInfo("The Weather Channel", "com.weather.Weather")
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "The Weather Channel"))),
            Reflexes.read("open The Weather Channel", null, withThe))
        // Spoken possessive "open my Calendar" still works via the prefix strip.
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "Calendar"))),
            Reflexes.read("open my Calendar", null, stock))
        // "open Files" opens Google Files when both exist, and Samsung My Files on stock.
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "Files"))),
            Reflexes.read("open Files", null, dual))
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "My Files"))),
            Reflexes.read("open Files", null, stock))
    }

    @Test fun `duplicate app names ask instead of hard failing and accept maker names`() = runBlocking {
        val dual = dualGalaxyApps()
        for (name in listOf("Messages", "Calculator", "Clock", "Calendar", "Contacts", "Gallery", "Phone", "Notes")) {
            val phone = galaxyPhone(dual)
            val brain = ScriptedBrain("""{"do":"key","keys":"home"}""")
            val outcome = Pilot(phone, phone, { brain }, { null }, { false }).run("open $name")
            assertFalse(name, outcome.usedModel)
            assertEquals(name, Status.ASK, outcome.status)
            assertTrue(name, phone.did.isEmpty())
            assertTrue(name, brain.asked.isEmpty())
        }
        // Generic package-segment maker names disambiguate colliding labels.
        assertEquals("com.google.android.calculator", Words.app("Google Calculator", dual)?.pack)
        assertEquals("com.google.android.apps.messaging", Words.app("Google Messages", dual)?.pack)
        assertEquals("com.samsung.android.messaging", Words.app("Samsung Messages", dual)?.pack)
        assertEquals("com.samsung.android.dialer", Words.app("Samsung Phone", dual)?.pack)
        assertEquals("com.google.android.dialer", Words.app("Google Phone", dual)?.pack)
        assertEquals("com.samsung.android.calendar", Words.app("Samsung Calendar", dual)?.pack)
        assertEquals("com.google.android.calendar", Words.app("Google Calendar", dual)?.pack)
        assertEquals("com.samsung.android.app.contacts", Words.app("Samsung Contacts", dual)?.pack)
        assertEquals("com.google.android.contacts", Words.app("Google Contacts", dual)?.pack)
        assertEquals("com.sec.android.app.popupcalculator", Words.app("Samsung Calculator", dual)?.pack)
        assertEquals("com.sec.android.app.clockpackage", Words.app("Samsung Clock", dual)?.pack)
        assertEquals("com.sec.android.gallery3d", Words.app("Samsung Gallery", dual)?.pack)
        // Opening a maker-qualified colliding app preserves disambiguation for Phone.open.
        val calcPhone = galaxyPhone(dual)
        val calcOutcome = Pilot(calcPhone, calcPhone, { null }, { null }, { false }).run("open Google Calculator")
        assertEquals(Status.DONE, calcOutcome.status)
        assertEquals("com.google.android.calculator", Words.app(calcPhone.did.single().removePrefix("open "), dual)?.pack)
        // Missing known app still fails locally rather than sending a planner hunting.
        val missingPhone = galaxyPhone(stockGalaxyApps().filterNot { it.name == "Maps" })
        val brain = ScriptedBrain("""{"do":"key","keys":"home"}""")
        assertEquals(Status.FAIL, Pilot(missingPhone, missingPhone, { brain }, { null }, { false }).run("open Maps").status)
        assertTrue(brain.asked.isEmpty())
    }

    @Test fun `keep the named maker in every language`() {
        val apps = dualGalaxyApps().map { it.copy(preferred = it.pack == "com.google.android.apps.messaging") }
        for (phrase in listOf("Abre Samsung Messages", "打开 Samsung Messages", "Open Samsung Messages")) {
            val open = (read(phrase, apps) as Move.Do).steps.single()
            assertEquals(phrase, "com.samsung.android.messaging", Words.app(open.string("app")!!, apps)?.pack)
        }
    }

    @Test fun `an installed package name is not a web address`() {
        val apps = dualGalaxyApps()
        assertTrue(read("Open com.samsung.knox.securefolder", apps) is Move.Refuse)
        val open = read("Open com.samsung.android.messaging", apps) as Move.Do
        assertEquals("open", open.steps.single().string("do"))
    }

    @Test fun `leave the requested search scope intact`() {
        for (text in listOf("Search for invoices inside Gmail", "Search for jazz via YouTube"))
            assertNull(text, read(text, stockGalaxyApps()))
    }

    @Test fun `unsupported travel modes are not driving destinations`() {
        assertNull(read("Get directions to Paris by train", stockGalaxyApps()))
    }

    @Test fun `do not turn a date into an alarm label`() {
        assertNull(read("Set an alarm for 7 am for next Friday", stockGalaxyApps()))
    }

    @Test fun `a volume change is not an absolute setting`() {
        for (text in listOf("Aumenta o volume em 20%", "Baja el volumen en 20%"))
            assertNull(text, read(text, stockGalaxyApps()))
        for (text in listOf("Coloque o volume em 20%", "Baja el volumen al 20%"))
            assertTrue(text, read(text, stockGalaxyApps()) is Move.Do)
    }

    @Test fun `the name of an app that is missing is not a web address`() {
        for (text in listOf("Open com.whatsapp", "Go to COM.SAMSUNG.ANDROID.MESSAGING", "Open org.example.app"))
            assertNull(text, read(text, stockGalaxyApps()))
        for ((text, url) in listOf("Open bbc.com" to "https://bbc.com/", "Go to https://com.example.org/a" to "https://com.example.org/a"))
            assertEquals(text, url, (read(text, stockGalaxyApps()) as Move.Do).steps.single().string("url"))
    }

    @Test fun `within and inside name where to look`() {
        for (text in listOf("Search for invoices within Gmail", "Play jazz inside Tidal", "Navigate to Paris inside Waze"))
            assertNull(text, read(text, stockGalaxyApps()))
        for (text in listOf("Search for hotels within 5 km", "Search for a hotel within walking distance"))
            assertTrue(text, read(text, stockGalaxyApps()) is Move.Do)
        val played = (read("Play jazz inside YouTube Music", stockGalaxyApps()) as Move.Do).steps.single()
        assertEquals("jazz", played.string("query"))
        assertEquals("youtube music", played.string("player"))
        assertEquals("Inside Out", (read("Play Inside Out", stockGalaxyApps()) as Move.Do).steps.single().string("query"))
    }

    @Test fun `a private search never becomes a web search just because the scope starts with an article`() {
        for (scope in listOf("the Gmail app", "the company intranet", "a private folder", "an email", "one account",
            "5 folders", "the Gmail app within 5 km")) {
            val text = "Search for invoices within $scope"
            assertNull(text, read(text, stockGalaxyApps()))
        }
        for (distance in listOf("5 km", "a mile", "two miles", "10 kilometres", "walking distance", "driving distance",
            "a 5-mile radius", "500 m of Central Station")) {
            val text = "Search for hotels within $distance"
            val step = (read(text, stockGalaxyApps()) as Move.Do).steps.single()
            assertEquals(text, "https://www.google.com/search?q=hotels+within+" + distance.replace(" ", "+"), step.string("url"))
        }
        val title = (read("Search YouTube for \"Within the Woods\"", stockGalaxyApps()) as Move.Do).steps.single()
        assertEquals("https://www.youtube.com/results?search_query=Within+the+Woods", title.string("url"))
    }

    @Test fun `a request to take public transportation cannot silently become driving directions`() {
        for (mode in listOf("public transportation", "public transport", "the bus", "a train", "the subway")) {
            val text = "Navigate to Miami taking $mode"
            assertNull(text, read(text, stockGalaxyApps()))
        }
        val transit = (read("Transit directions to Miami", stockGalaxyApps()) as Move.Do).steps.single()
        assertEquals(Step("do" to "navigate", "to" to "Miami", "how" to "transit"), transit)
        val route = (read("Show me walking directions to Rome on Google Maps", stockGalaxyApps()) as Move.Do).steps.single()
        assertEquals(Step("do" to "navigate", "to" to "Rome", "how" to "walk"), route)
        val museum = (read("Show me directions to the museum on the map", stockGalaxyApps()) as Move.Do).steps.single()
        assertEquals(Step("do" to "navigate", "to" to "the museum", "how" to "drive"), museum)
        assertNull(read("Show me directions to Rome avoiding tolls on Google Maps", stockGalaxyApps()))
        val search = (read("Show me directions to the museum in Paris on Google Maps", stockGalaxyApps()) as Move.Do).steps.single()
        assertEquals("go", search.string("do"))
        assertTrue(search.string("url").orEmpty().contains("Paris", ignoreCase = true))
        for (name in listOf("Public Transportation Museum", "Taking the Bus Cafe", "\"Miami Taking the Bus\"")) {
            val step = (read("Drive to $name", stockGalaxyApps()) as Move.Do).steps.single()
            assertEquals(name, name.trim('"'), step.string("to"))
        }
    }

    @Test fun `map app qualifiers after a destination keep the map search`() {
        for (suffix in listOf("using Google Maps", "with Google Maps")) {
            for (prefix in listOf("Find", "Show me directions to")) {
                val text = "$prefix the museum in Paris $suffix"
                val expected = read("$prefix the museum in Paris on Google Maps", stockGalaxyApps())
                assertTrue(text, expected is Move.Do)
                assertEquals(text, expected, read(text, stockGalaxyApps()))
            }
            assertNull(read("Show me directions to Rome avoiding tolls $suffix", stockGalaxyApps()))
            assertNull(read("Find my messages $suffix", stockGalaxyApps()))
        }
    }

    @Test fun `a condition for the way is not part of the place`() {
        for (text in listOf("Get directions to Paris walking", "Navigate to Paris avoiding tolls", "Drive to Paris leaving now",
            "Drive to Paris tonight", "Drive to work every day", "Walk to Paris through the park", "Directions to the airport fastest route"))
            assertNull(text, read(text, stockGalaxyApps()))
        for ((text, to) in listOf("Directions to the bus station" to "the bus station", "Drive to 5 Ocean Way" to "5 Ocean Way", "Drive to Past Times Cafe" to "Past Times Cafe",
            "Walk to the driving range" to "the driving range", "Navigate to \"Walking Street Tonight\"" to "Walking Street Tonight"))
            assertEquals(text, to, (read(text, stockGalaxyApps()) as Move.Do).steps.single().string("to"))
    }

    @Test fun `dates and numbers of days are not labels`() {
        for (day in listOf("january fifth", "two days", "work days", "workdays", "each morning", "the week", "mon", "christmas", "the fourth"))
            assertNull(day, read("Set an alarm for 7 am for $day", stockGalaxyApps()))
        for (text in listOf("Set a timer for 10 minutes for next friday", "Start a friday timer for 10 minutes"))
            assertNull(text, read(text, stockGalaxyApps()))
        for (name in listOf("gym", "school", "morning run"))
            assertEquals(name, (read("Set an alarm for 7 am for $name", stockGalaxyApps()) as Move.Do).steps.single().string("for"))
        assertEquals("pasta", (read("Set a timer for 10 minutes for pasta", stockGalaxyApps()) as Move.Do).steps.single().string("for"))
    }

    @Test fun `phone defaults break duplicate label ties while explicit maker names override`() = runBlocking {
        val withDefaults = dualGalaxyApps().map { app ->
            val preferred = app.pack in setOf(
                "com.google.android.apps.messaging",
                "com.samsung.android.dialer",
                "com.sec.android.app.sbrowser",
            )
            app.copy(preferred = preferred)
        }
        // Default SMS and default dialer win exact-label ties automatically.
        assertEquals("com.google.android.apps.messaging", Words.app("Messages", withDefaults)?.pack)
        assertEquals("com.samsung.android.dialer", Words.app("Phone", withDefaults)?.pack)
        // Non-default colliding apps (Calculator, Gallery, Clock) still stay ambiguous and ask.
        for (name in listOf("Calculator", "Gallery", "Clock")) {
            assertNull(name, Words.app(name, withDefaults))
            val phone = galaxyPhone(withDefaults)
            assertEquals(name, Status.ASK, Pilot(phone, phone, { null }, { null }, { false }).run("open $name").status)
            assertTrue(name, phone.did.isEmpty())
        }
        // Opening the default Messages works locally, and asking for Samsung Messages overrides the default.
        val msgPhone = galaxyPhone(withDefaults)
        assertEquals(Status.DONE, Pilot(msgPhone, msgPhone, { null }, { null }, { false }).run("open Messages").status)
        assertEquals("com.google.android.apps.messaging", Words.app(msgPhone.did.single().removePrefix("open "), withDefaults)?.pack)

        val samsungMsgPhone = galaxyPhone(withDefaults)
        assertEquals(Status.DONE, Pilot(samsungMsgPhone, samsungMsgPhone, { null }, { null }, { false }).run("open Samsung Messages").status)
        assertEquals("com.samsung.android.messaging", Words.app(samsungMsgPhone.did.single().removePrefix("open "), withDefaults)?.pack)
    }

    @Test fun `vendor prefixed apps match unique short names and ask when two match`() = runBlocking {
        val stock = stockGalaxyApps()
        for ((shortName, expected) in listOf(
            "Notes" to "Samsung Notes",
            "Internet" to "Samsung Internet",
            "Health" to "Samsung Health",
            "Files" to "My Files",
        )) {
            val phone = galaxyPhone(stock)
            val outcome = Pilot(phone, phone, { null }, { null }, { false }).run("open $shortName")
            assertFalse(shortName, outcome.usedModel)
            assertEquals(shortName, Status.DONE, outcome.status)
            assertEquals(shortName, listOf("open $expected"), phone.did)
        }
        // When both Samsung Notes and Keep Notes exist, "open Notes" asks with both names.
        val dualPhone = galaxyPhone(dualGalaxyApps())
        val notesOutcome = Pilot(dualPhone, dualPhone, { null }, { null }, { false }).run("open Notes")
        assertFalse(notesOutcome.usedModel)
        assertEquals(Status.ASK, notesOutcome.status)
        assertTrue(notesOutcome.say, "Samsung Notes" in notesOutcome.say && "Keep Notes" in notesOutcome.say)
        assertTrue(dualPhone.did.isEmpty())
        // Never match Chrome for Internet or Gmail for Mail.
        assertNull(Words.app("Internet", listOf(AppInfo("Chrome", "com.android.chrome"))))
        assertNull(Words.app("Mail", listOf(AppInfo("Gmail", "com.google.android.gm"))))
    }

    @Test fun `installed app named Modes and Routines matches before unclear check`() {
        val apps = stockGalaxyApps()
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "Modes and Routines"))),
            Reflexes.read("open Modes and Routines", null, apps))
        assertEquals(Move.Do(listOf(Step("do" to "open", "app" to "Modes and Routines"))),
            Reflexes.read("open my Modes and Routines", null, apps))
        assertNull(Reflexes.read("open Maps and go home", null, apps))
        assertNull(Reflexes.read("open Modes and Routines and delete everything", null, apps))
    }

    @Test fun `quick panel opens quick settings while keeping traps excluded`() {
        val expected = Move.Do(listOf(Step("do" to "key", "keys" to "quick settings")))
        for (phrase in listOf("quick settings", "open the quick settings panel", "quick panel",
            "open the quick panel", "pull down the quick panel", "swipe down quick panel",
            "drag down the quick panel", "pull the quick panel down")) {
            assertEquals(phrase, expected, Reflexes.read(phrase, null, emptyList()))
        }
        for (trap in listOf("quick panel won't open", "open quick panel settings", "edit the quick panel",
            "don't open the quick panel", "open the quick panel and turn on Wi-Fi")) {
            assertNull(trap, Reflexes.read(trap, null, emptyList()))
        }
    }

    @Test fun `One UI Settings names map to standard pages and calm titles stay safe`() {
        for ((phrase, page) in listOf(
            "open Battery Saver" to "battery",
            "open Power saving" to "battery",
            "open Power saving mode" to "battery",
            "open power saving settings" to "battery",
            "open Power saving settings for me" to "battery",
            "open Sounds and vibration" to "sound",
            "open Sounds and vibration settings" to "sound",
            "open Sound & vibration" to "sound",
            "open Security and privacy settings" to "security",
            "open Security settings" to "security",
            "open Default apps" to "default apps",
            "open Default apps settings" to "default apps",
            "open Default apps in Settings please" to "default apps",
            "open my Display settings right now" to "display",
        )) {
            assertEquals(phrase, Move.Do(listOf(Step("do" to "settings", "page" to page))),
                Reflexes.read(phrase, null, emptyList()))
        }
        for (trap in listOf("open Device care", "open battery settings", "turn on power saving",
            "open Security and privacy settings and turn off Auto Blocker")) {
            assertNull(trap, Reflexes.read(trap, null, emptyList()))
        }
        fun asksOnSettingsTitle(title: String, label: String = "Vibrate"): Boolean {
            val phone = FakePhone(listOf(Row(1, Kind.CHECKBOX, label, selected = false)), "Settings", "com.android.settings")
            phone.title = title
            return Gate.risk(Step("do" to "click", "id" to 1), phone, null, "turn on $label", "") != null
        }
        assertFalse(asksOnSettingsTitle("Sound & vibration"))
        assertFalse(asksOnSettingsTitle("Sounds and vibration"))
        assertFalse(asksOnSettingsTitle("Dark theme"))
        assertFalse(asksOnSettingsTitle("Dark mode"))
        // Security pages and guarded toggles always ask.
        assertTrue(asksOnSettingsTitle("Security and privacy"))
        assertTrue(asksOnSettingsTitle("Auto Blocker"))
        assertTrue(asksOnSettingsTitle("Sounds and vibration", "Location"))
    }

    @Test fun `hyphenated and object first visible switches match and still obey Gate`() = runBlocking {
        val settingsScreen = FakePhone(
            rows = listOf(
                Row(1, Kind.CHECKBOX, "Power saving", selected = false),
                Row(2, Kind.CHECKBOX, "Dark mode", selected = false),
                Row(3, Kind.CHECKBOX, "One-handed mode", selected = false),
                Row(4, Kind.CHECKBOX, "Wi-Fi calling", selected = false),
                Row(5, Kind.CHECKBOX, "Auto-rotate", selected = true),
            ),
            app = "Settings",
            pack = "com.android.settings",
        ).apply { title = "Advanced features" }

        for ((phrase, id) in listOf(
            "turn on Power saving" to 1,
            "turn Power saving on" to 1,
            "turn on Dark mode" to 2,
            "turn Dark mode on" to 2,
            "turn on One-handed mode" to 3,
            "turn One-handed mode on" to 3,
            "turn on Wi-Fi calling" to 4,
            "turn off Auto-rotate" to 5,
            "switch Auto-rotate off" to 5,
        )) {
            assertEquals(phrase, Move.Do(listOf(Step("do" to "click", "id" to id))),
                Reflexes.read(phrase, settingsScreen, emptyList()))
        }
        // On a non-calm Settings page, Gate still asks before pressing the toggle.
        val declined = Pilot(settingsScreen, settingsScreen, { null }, { null }, { false }).run("turn on One-handed mode")
        assertFalse(declined.usedModel)
        assertEquals(Status.DECLINED, declined.status)
        assertTrue(settingsScreen.did.isEmpty())
        // Traps must remain null.
        for (trap in listOf("turn on One-handed mode unless I'm driving", "turn phone off", "turn my phone off",
            "turn the device off", "turn it on", "turn Power saving on tomorrow", "turn on Wi-Fi calling on this screen")) {
            assertNull(trap, Reflexes.read(trap, settingsScreen, emptyList()))
        }
    }

    @Test fun `My Files and Files folder navigation and installed app compound splits`() = runBlocking {
        for ((app, pack) in listOf("My Files" to "com.sec.android.app.myfiles", "Files" to "com.google.android.apps.nbu.files")) {
            val phone = FakePhone(
                rows = listOf(
                    Row(1, Kind.ROW, "Images"),
                    Row(2, Kind.ROW, "Downloads"),
                    Row(3, Kind.ROW, "Documents"),
                ),
                app = app,
                pack = pack,
            ).apply {
                onPress = {
                    title = "Downloads"
                    rows = listOf(Row(10, Kind.TEXT, "Downloads"), Row(11, Kind.ROW, "ticket.pdf"))
                }
            }
            val outcome = Pilot(phone, phone, { null }, { null }, { false }).run("open Downloads")
            assertFalse(app, outcome.usedModel)
            assertEquals(app, Status.DONE, outcome.status)
            assertEquals(app, listOf("press Downloads"), phone.did)

            // Unchanged or ambiguous post-click screen must not falsely claim DONE.
            val stale = FakePhone(
                rows = listOf(Row(1, Kind.ROW, "Images"), Row(2, Kind.ROW, "Downloads"), Row(3, Kind.ROW, "Documents")),
                app = app,
                pack = pack,
            )
            assertEquals(app, Status.UNPROVEN, Pilot(stale, stale, { null }, { null }, { false }).run("open Downloads").status)
        }
        // Compound commands split for Gallery, My Files, and installed apps.
        val stock = stockGalaxyApps()
        assertEquals(listOf("open Gallery", "turn the volume down"),
            Reflexes.split("open Gallery and turn the volume down"))
        assertEquals(listOf("open My Files", "turn the volume down"),
            Reflexes.split("open My Files and turn the volume down"))
        val both = galaxyPhone(stock)
        val done = Pilot(both, both, { null }, { null }, { false }).run("open SmartThings and turn the volume down")
        assertFalse(done.usedModel)
        assertEquals(Status.DONE, done.status)
        assertEquals(listOf("open SmartThings"), both.did)
        assertEquals(listOf(Step("do" to "phone", "act" to "quieter")), both.served)
        // Unsafe or vault second/first clauses must never split.
        assertEquals(listOf("open My Files and delete everything"),
            Reflexes.split("open My Files and delete everything"))
        val vaultCompound = galaxyPhone(stock)
        assertTrue(Pilot(vaultCompound, vaultCompound, { null }, { null }, { false })
            .run("open Secure Folder and turn the volume down").usedModel)
        assertTrue(vaultCompound.did.isEmpty() && vaultCompound.served.isEmpty())
    }

    @Test fun `ringer modes and safe voice recording while keeping timed DND with planner`() = runBlocking {
        for ((phrase, act) in listOf(
            "put phone on vibrate" to "vibrate",
            "put my phone on vibrate" to "vibrate",
            "set ringtone to vibrate" to "vibrate",
            "turn on vibrate mode" to "vibrate",
            "put my phone on silent" to "silent",
            "turn on silent mode" to "silent",
            "silence my phone" to "silent",
            "put phone on ring" to "ring",
            "turn off silent mode" to "ring",
            "turn off vibrate mode" to "ring",
            "turn on the ringer" to "ring",
            "turn on Do not disturb right now" to "do not disturb on",
        )) {
            assertEquals(phrase, Move.Do(listOf(Step("do" to "phone", "act" to act))),
                Reflexes.read(phrase, null, emptyList()))
        }
        // Qualified DND and ringer traps must stay with the planner.
        for (trap in listOf("turn on Do not disturb until morning", "turn on Do not disturb for 2 hours",
            "put phone on vibrate until morning", "put phone on silent for an hour",
            "don't put phone on vibrate", "ring Priya", "vibrate", "silent", "ring")) {
            assertNull(trap, Reflexes.read(trap, null, stockGalaxyApps()))
        }
        // Ringer mode changes support undo through Pilot.
        val ringerPhone = galaxyPhone()
        val pilot = Pilot(ringerPhone, ringerPhone, { null }, { null }, { false })
        val vibrate = pilot.run("put phone on vibrate")
        assertFalse(vibrate.usedModel)
        assertEquals(Status.DONE, vibrate.status)
        assertTrue(vibrate.undo)
        assertEquals(Status.DONE, pilot.run("undo").status)
        assertEquals(listOf(Step("do" to "phone", "act" to "vibrate"), Step("do" to "undo")), ringerPhone.served)

        // "start a voice recording" opens the recorder without starting mic recording.
        for ((apps, expected) in listOf(
            stockGalaxyApps() to "Voice Recorder",
            listOf(AppInfo("Recorder", "com.google.android.apps.recorder"), AppInfo("Screen Recorder", "example.screen")) to "Recorder",
        )) {
            val phone = galaxyPhone(apps)
            val outcome = Pilot(phone, phone, { null }, { null }, { false }).run("start a voice recording")
            assertFalse(expected, outcome.usedModel)
            assertEquals(expected, Status.DONE, outcome.status)
            assertEquals(expected, listOf("open $expected"), phone.did)
            assertTrue(expected, phone.served.isEmpty())
            assertTrue(outcome.say, "I did not start recording." in outcome.say)
        }
        // Without a voice recorder (even if Screen Recorder or Call Recorder exist), fail honestly.
        val noRecorder = galaxyPhone(listOf(
            AppInfo("Settings", "com.android.settings"),
            AppInfo("Screen Recorder", "example.screen"),
            AppInfo("Call Recorder", "example.callrec"),
        ))
        val missing = Pilot(noRecorder, noRecorder, { null }, { null }, { false }).run("start a voice recording")
        assertFalse(missing.usedModel)
        assertEquals(Status.FAIL, missing.status)
        assertTrue(noRecorder.did.isEmpty())
        assertTrue(missing.say, "voice recorder" in missing.say)
        // Screen recording must never match voice recording.
        assertNull(Reflexes.read("start a screen recording with mic audio", null, stockGalaxyApps()))
    }

    /** The names in a question like "Which Clock should I open: Samsung Clock or Google Clock?" */
    private fun offered(line: Line?) = when (line?.key) {
        Line.Key.CLARIFY_APP, Line.Key.CLARIFY_SAME_APP -> (line.args.last() as Line).args.flatMap { it.toString().split(", ") }
        else -> emptyList()
    }

    @Test fun `every app it offers opens when somebody says it`() = runBlocking {
        val makers = listOf("com.sec.android.app", "com.samsung.android", "com.google.android.apps", "com.example", "org.fossify")
        val names = listOf("Calculator", "Clock", "My Files", "Voice Recorder", "Weather", "Calendar")
        val sets = makers.flatMap { a -> makers.flatMap { b -> makers.map { setOf(a, b, it) } } }.toSet().filter { it.size > 1 }
        var opened = 0
        for (name in names) for (set in sets) {
            val apps = stockGalaxyApps().filter { it.name != name } + set.map { AppInfo(name, "$it.${name.lowercase().replace(" ", "")}") }
            val options = offered(Reflexes.clarifyAppLine("open $name", apps))
            // One maker with two of them: there is no name that tells them apart.
            if (set.containsAll(makers.take(2))) { assertEquals("$set", emptyList<String>(), options); continue }
            assertEquals("$name of $set", set.size, options.size)
            val packs = options.map { option ->
                for (words in listOf("Launch $option", "open the $option app")) {
                    val phone = galaxyPhone(apps)
                    assertEquals("$words of $set", Status.DONE, Pilot(phone, phone, { null }, { null }, { false }).run(words).status)
                }
                opened++
                Words.app(option, apps)!!.pack
            }
            assertEquals("$name of $set", set.size, packs.distinct().size)
        }
        assertTrue("$opened", opened > 50)
        assertEquals(listOf("Samsung Calculator", "Google Calculator"), offered(Reflexes.clarifyAppLine("open Calculator", dualGalaxyApps())))
    }

    @Test fun `the question which app is answered by its name or its maker, once and for a minute`() = runBlocking {
        var time = 0L
        suspend fun ask(then: String, wait: Long = 0, first: String = "open Calculator"): Pair<Status, List<String>> {
            val phone = galaxyPhone(dualGalaxyApps())
            val pilot = Pilot(phone, phone, { null }, { null }, { false }, now = { time })
            assertEquals(Status.ASK, pilot.run(first).status)
            assertEquals(emptyList<String>(), phone.did)
            time += wait
            val said = pilot.run(then)
            return said.status to phone.did.map { it.lowercase() }
        }
        for (words in listOf("Samsung Calculator", "Samsung Calculator.", "the Samsung one", "samsung", "the Samsung app please"))
            assertEquals(words, Status.DONE to listOf("open com.sec.android.app.popupcalculator"), ask(words))
        assertEquals(Status.DONE to listOf("open com.google.android.calculator"), ask("Google"))
        assertEquals("a request of its own", Status.DONE to listOf("open settings"), ask("open Settings"))
        for (words in listOf("Calculator", "no", "Settings", "the red one", "Fossify Calculator"))
            assertEquals(words, emptyList<String>(), ask(words).second)
        assertEquals("too late", emptyList<String>(), ask("Samsung Calculator", 60000).second)
        assertEquals("the rest of the request would be lost", emptyList<String>(), ask("Samsung Calculator", first = "open Calculator and go home").second)
        // The name alone opens nothing without the question before it.
        val phone = galaxyPhone(dualGalaxyApps())
        val pilot = Pilot(phone, phone, { null }, { null }, { false }, now = { time })
        assertEquals(Status.ASK, pilot.run("open Calculator").status)
        pilot.run("go home")
        phone.did.clear()
        pilot.run("Samsung Calculator")
        assertEquals(emptyList<String>(), phone.did)
    }

    @Test fun `it offers no name that leads to another app`() {
        val two = listOf(AppInfo("Notes", "com.sec.android.notes"), AppInfo("Notes", "com.example.notes"))
        assertEquals(listOf("Samsung Notes", "Example Notes"), offered(Reflexes.clarifyAppLine("open Notes", two)))
        // A third app has that very name.
        assertEquals(Line.Key.CLARIFY_MULTIPLE_APPS, Reflexes.clarifyAppLine("open Notes", two + AppInfo("Samsung Notes", "com.other.notes"))?.key)
        // Written differently and still said the same.
        assertEquals(listOf("Samsung Notes", "Example notes"), offered(Reflexes.clarifyAppLine("open Notes", listOf(two[0], two[1].copy(name = "notes")))))
        // "sec" is Samsung only at the start of a package.
        assertNull(Words.app("Samsung Filings", listOf(AppInfo("Filings", "gov.sec.filings"))))
    }
}

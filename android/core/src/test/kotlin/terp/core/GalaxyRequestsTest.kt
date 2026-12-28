package terp.core

import org.junit.Assert.*
import org.junit.Test

/** 80 ordinary requests on a Galaxy: which ones the rules know, and which ones they leave alone. */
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

    private fun open(name: String) = Move.Do(listOf(Step("do" to "open", "app" to name)))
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

    private fun detail(step: Step) = when (step.act) {
        "open" -> "open ${step.string("app")}"
        "key" -> "key ${step.string("keys")}"
        "phone" -> "phone:${step.string("act")}"
        "settings" -> "settings:${step.string("page")}"
        "timer" -> "timer:${step.int("seconds")}:${step.string("for")}"
        else -> step.act
    }

    private fun route(phrase: String): Pair<Route, String> {
        val apps = stockGalaxyApps()
        val moves = Reflexes.split(phrase, apps).map { read(it, apps) ?: return Route.PLANNER to "" }
        (moves.singleOrNull() as? Move.Refuse)?.let { return Route.VAULT_REFUSED to it.words }
        val steps = moves.flatMap { (it as Move.Do).steps }
        val said = (moves.first() as Move.Do).said
        return when {
            steps.any { Gate.risk(it, galaxyPhone(apps), spoken = phrase) != null } -> Route.ASK_GATE
            steps.size > 1 -> Route.COMPOUND
            steps.single().act == "open" -> Route.OPEN
            steps.single().act == "key" -> Route.KEY
            else -> Route.SERVICE
        } to steps.joinToString("+", transform = ::detail) + if (said.isEmpty()) "" else "|" + said.substringAfter(". ")
    }

    @Test fun `all eighty requests are known or left alone as expected`() {
        assertEquals(80, eightyCases.size)
        val mismatches = mutableListOf<String>()
        for (item in eightyCases) {
            val words = item.phrase.split(" ").size
            assertEquals("#${item.id} ${item.phrase}", item.short, words in 2..5)
            val (route, detail) = route(item.phrase)
            if (route != item.route || item.detail.isNotEmpty() && detail != item.detail || route == Route.VAULT_REFUSED && "yourself" !in detail)
                mismatches += "#${item.id} [${item.phrase}] expected=${item.route}(${item.detail}) actual=$route($detail)"
        }
        assertTrue(mismatches.joinToString("\n"), mismatches.isEmpty())
        assertEquals(38, eightyCases.count { it.route != Route.PLANNER })
    }

    @Test fun `password managers and locked places stay with the user`() {
        val apps = stockGalaxyApps() + listOf(
            AppInfo("1Password", "com.agilebits.onepassword"),
            AppInfo("Bitwarden", "com.x8bit.bitwarden"),
            AppInfo("Private Space", "com.android.privatespace"),
        )
        for (phrase in listOf("open Secure Folder", "show my Secure Folder", "open Samsung Pass",
            "open 1Password", "open Bitwarden", "open Private Space", "open Locked Folder")) {
            val move = read(phrase, apps)
            assertTrue("$phrase: $move", move is Move.Refuse && "yourself" in move.words)
        }
        assertNull(read("don't open Secure Folder", apps))
        // In other languages the sentence only gives the step. Whoever carries out a step asks this first, whoever wrote it.
        for (phrase in listOf("Öffne Samsung Pass", "Abre Secure Folder"))
            assertNotNull(phrase, Words.vault((read(phrase, apps) as Move.Do).steps.single().string("app")!!, apps))
        for (target in listOf("Samsung Pass", "Secure Folder", "com.samsung.knox.securefolder", "com.x8bit.bitwarden"))
            assertNotNull(target, Words.vault(target, apps))
        assertNull(Words.vault("Maps", apps))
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

    @Test fun `duplicate app names ask instead of hard failing and accept maker names`() {
        val dual = dualGalaxyApps()
        for (name in listOf("Messages", "Calculator", "Clock", "Calendar", "Contacts", "Gallery", "Phone", "Notes")) {
            assertNull(name, read("open $name", dual))
            assertNotNull(name, Reflexes.clarifyApp("open $name", dual))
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
        // The step keeps the maker, so that the phone opens the right one of the two.
        val step = (read("open Google Calculator", dual) as Move.Do).steps.single()
        assertEquals("com.google.android.calculator", Words.app(step.string("app")!!, dual)?.pack)
        // A known app that is missing is not looked for in the launcher.
        assertNull(read("open Maps", stockGalaxyApps().filterNot { it.name == "Maps" }))
        assertTrue(Reflexes.launchOnly("open Maps"))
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

    @Test fun `phone defaults break duplicate label ties while explicit maker names override`() {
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
            assertNull(name, read("open $name", withDefaults))
            assertNotNull(name, Reflexes.clarifyApp("open $name", withDefaults))
        }
        // Opening the default Messages works locally, and asking for Samsung Messages overrides the default.
        for ((phrase, pack) in listOf("open Messages" to "com.google.android.apps.messaging", "open Samsung Messages" to "com.samsung.android.messaging")) {
            val step = (read(phrase, withDefaults) as Move.Do).steps.single()
            assertEquals(phrase, pack, Words.app(step.string("app")!!, withDefaults)?.pack)
        }
    }

    @Test fun `vendor prefixed apps match unique short names and ask when two match`() {
        val stock = stockGalaxyApps()
        for ((shortName, expected) in listOf(
            "Notes" to "Samsung Notes",
            "Internet" to "Samsung Internet",
            "Health" to "Samsung Health",
            "Files" to "My Files",
        )) {
            assertEquals(shortName, open(expected), read("open $shortName", stock))
        }
        // When both Samsung Notes and Keep Notes exist, "open Notes" asks with both names.
        assertNull(read("open Notes", dualGalaxyApps()))
        val question = Reflexes.clarifyApp("open Notes", dualGalaxyApps())!!
        assertTrue(question, "Samsung Notes" in question && "Keep Notes" in question)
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

    @Test fun `hyphenated and object first visible switches match and still obey Gate`() {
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
        assertNotNull(Gate.risk(Step("do" to "click", "id" to 3), settingsScreen, spoken = "turn on One-handed mode"))
        // Traps must remain null.
        for (trap in listOf("turn on One-handed mode unless I'm driving", "turn phone off", "turn my phone off",
            "turn the device off", "turn it on", "turn Power saving on tomorrow", "turn on Wi-Fi calling on this screen")) {
            assertNull(trap, Reflexes.read(trap, settingsScreen, emptyList()))
        }
    }

    @Test fun `two requests in one sentence split only when both are complete`() {
        val stock = stockGalaxyApps()
        assertEquals(listOf("open Gallery", "turn the volume down"),
            Reflexes.split("open Gallery and turn the volume down"))
        assertEquals(listOf("open My Files", "turn the volume down"),
            Reflexes.split("open My Files and turn the volume down"))
        assertEquals(listOf("open SmartThings", "turn the volume down"),
            Reflexes.split("open SmartThings and turn the volume down", stock))
        // Unsafe or vault second/first clauses must never split.
        assertEquals(listOf("open My Files and delete everything"),
            Reflexes.split("open My Files and delete everything"))
        val vault = "open Secure Folder and turn the volume down"
        assertEquals(listOf(vault), Reflexes.split(vault, stock))
    }

    @Test fun `ringer modes and safe voice recording while timed DND is left alone`() {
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
        // With a time or a condition it is more than a short request.
        for (trap in listOf("turn on Do not disturb until morning", "turn on Do not disturb for 2 hours",
            "put phone on vibrate until morning", "put phone on silent for an hour",
            "don't put phone on vibrate", "ring Priya", "vibrate", "silent", "ring")) {
            assertNull(trap, Reflexes.read(trap, null, stockGalaxyApps()))
        }
        // "start a voice recording" opens the recorder without starting mic recording.
        for ((apps, expected) in listOf(
            stockGalaxyApps() to "Voice Recorder",
            listOf(AppInfo("Recorder", "com.google.android.apps.recorder"), AppInfo("Screen Recorder", "example.screen")) to "Recorder",
        )) {
            val move = read("start a voice recording", apps) as Move.Do
            assertEquals(expected, open(expected).steps, move.steps)
            assertTrue(move.said, "I did not start recording." in move.said)
        }
        // Without a voice recorder (even if Screen Recorder or Call Recorder exist), fail honestly.
        val missing = read("start a voice recording", listOf(
            AppInfo("Settings", "com.android.settings"),
            AppInfo("Screen Recorder", "example.screen"),
            AppInfo("Call Recorder", "example.callrec"),
        )) as Move.Refuse
        assertTrue(missing.words, "voice recorder" in missing.words)
        // Screen recording must never match voice recording.
        assertNull(Reflexes.read("start a screen recording with mic audio", null, stockGalaxyApps()))
    }
}

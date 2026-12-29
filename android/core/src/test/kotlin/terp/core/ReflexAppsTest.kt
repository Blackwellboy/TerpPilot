package terp.core

import org.junit.Assert.*
import org.junit.Test

class ReflexAppsTest {
    private fun read(phrase: String) = (Reflexes.read(phrase, null, emptyList()) as? Move.Do)?.steps?.single()
    private fun app(kind: String, vararg fields: Pair<String, String>) =
        Step("do" to "app", "kind" to kind, *fields)

    @Test fun `play a title without stealing the existing play button`() {
        assertEquals(Step("do" to "phone", "act" to "play"), read("play music"))
        assertEquals(app("play", "query" to "Daft Punk", "player" to ""), read("Play Daft Punk"))
        for (via in listOf("on", "via", "through", "using", "in", "with", "from")) {
            assertEquals(app("play", "query" to "jazz", "player" to "spotify"), read("play jazz $via Spotify"))
            assertTrue(Reflexes.read("play jazz $via Unknown", null, emptyList()) is Move.Tell)
        }
        assertEquals(app("play", "query" to "Here and Now", "player" to "youtube music"),
            read("please play \"Here and Now\" on YouTube Music"))
        assertEquals(app("play", "query" to "One More Time by Daft Punk", "player" to ""),
            read("play One More Time by Daft Punk"))
    }

    @Test fun quotedSearchInside() {
        assertEquals(Step("do" to "go", "url" to "https://open.spotify.com/search/Don%E2%80%99t%20Stop"),
            read("search inside Spotify for ‘Don’t Stop’"))
        assertEquals(Step("do" to "go", "url" to "https://www.youtube.com/results?search_query=Tea++and+Coffee"),
            read("search inside YouTube for 'Tea  and Coffee'"))
        assertEquals(Step("do" to "go", "url" to "https://open.spotify.com/search/Jazz"),
            read("hey  terp, search inside Spotify for 'Jazz'"))
        assertEquals(Step("do" to "go", "url" to "https://open.spotify.com/search/Don%E2%80%99t%20Stop"),
            read("hey  terp, search inside Spotify for ‘Don’t Stop’"))
        for (bad in listOf("search inside Spotify for 'Jazz’", "search inside Spotify for ‘Jazz'",
            "search inside Spotify for ‘Jazz’ then open Maps", "search inside YouTube for ‘   ’")) {
            assertNull(bad, read(bad))
        }
    }

    @Test fun `keep each search on the requested destination and encode the query once`() {
        val urls = listOf(
            Triple("Search YouTube for C++", "YouTube", "https://www.youtube.com/results?search_query=C%2B%2B"),
            Triple("search inside YouTube for jazz", "YouTube", "https://www.youtube.com/results?search_query=jazz"),
            Triple("search the Play Store for tea & coffee", "Play Store", "https://play.google.com/store/search?c=apps&q=tea+%26+coffee"),
            Triple("find Central Station in Maps", "Maps", "https://www.google.com/maps/search/?api=1&query=Central+Station"),
            Triple("show me Paris on the map", "Maps", "https://www.google.com/maps/search/?api=1&query=Paris"),
            Triple("search Maps for Paris", "Maps", "https://www.google.com/maps/search/?api=1&query=Paris"),
            Triple("search the browser for Mia", null, "https://www.google.com/search?q=Mia"),
            Triple("look up C++ in my browser", null, "https://www.google.com/search?q=C%2B%2B"),
            Triple("open bbc dot co dot uk", null, "https://bbc.co.uk/")
        )
        for ((request, name, url) in urls) {
            assertEquals(request, Step("do" to "go", "url" to url), read(request))
            assertEquals(request, name, ReflexApps.searchApp(url))
        }
        assertNull(ReflexApps.searchApp("https://www.youtube.com.example.org/results?search_query=test"))
    }

    @Test fun walkingDirectionsHome() {
        val home = Step("do" to "navigate", "to" to "home", "how" to "walk")
        for (phrase in listOf("show me walking directions home", "walking directions home on Google Maps",
            "Get me walking directions home using Maps", "give me walking directions home", "walk home")) {
            assertEquals(phrase, home, read(phrase))
        }
        assertEquals(Step("do" to "navigate", "to" to "Home Park", "how" to "walk"),
            read("Show me walking directions to Home Park"))
        for (phrase in listOf("walking directions home tomorrow", "walking directions home and text Sam",
            "walking directions home via the station", "walking directions home by tram")) {
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
        }
    }

    @Test fun `use the existing directions form without starting navigation`() {
        for ((words, how) in listOf("directions" to "drive", "navigate" to "drive", "walk" to "walk",
                "cycling directions" to "bike", "show me transit directions" to "transit")) {
            assertEquals(Step("do" to "navigate", "to" to "Central Station", "how" to how),
                read("$words to Central Station using Maps"))
        }
    }

    @Test fun `cycle means bike even with a map suffix or a quoted place`() {
        fun bike(place: String) = Step("do" to "navigate", "to" to place, "how" to "bike")
        assertEquals(bike("Central Station"), read("Cycle to Central Station using Maps"))
        assertEquals(bike("home"), read("cycle home"))
        assertEquals(bike("The Park and Ride"), read("cycle to “The Park and Ride”"))
        assertEquals(bike("Central Station"), read("bike to Central Station"))
        for (request in listOf("cycle to Central Station tomorrow", "cycle to Central Station via the park",
                "cycle to Central Station and call home", "do not cycle home")) assertNull(request, read(request))
    }

    @Test fun cycleCanMeanSwitchingControlsInsteadOfDirections() {
        for (target in listOf("Settings", "display settings", "dark mode", "the home screen", "the previous tab",
                "timers", "a five minute timer", "30 seconds", "ten minutes", "7 am", "Wi-Fi", "50% brightness",
                "the alarm clock", "flashlight", "dark theme", "vibrate", "volume up", "volume 50", "50%", "fifty percent", "the home button",
                "display", "the battery saver", "font size", "notification shade", "about phone", "dnd", "turn volume up", "brightness level", "privacy", "screen timeout", "zoom"))
            assertNull(target, read("cycle to $target"))
        for ((phrase, place) in listOf("cycle to Settings Plaza" to "Settings Plaza", "cycle to Timers Cafe" to "Timers Cafe",
                "cycle to “Dark Mode”" to "Dark Mode", "cycle to Settings using Maps" to "Settings",
                "cycle to Camden Lock" to "Camden Lock", "cycle to The Clock Tower" to "The Clock Tower", "cycle to Theme Park" to "Theme Park",
                "cycle to Plymouth Sound" to "Plymouth Sound", "cycle to Big Yellow Storage" to "Big Yellow Storage", "cycle to Memory Lane" to "Memory Lane"))
            assertEquals(phrase, Step("do" to "navigate", "to" to place, "how" to "bike"), read(phrase))
        assertEquals(Step("do" to "timer", "seconds" to 300, "for" to "cycling"), read("set a timer for 5 minutes for cycling"))
    }

    @Test fun `camera and clock only open their screens`() {
        for ((phrase, kind) in listOf("take a photo" to "photo", "take a picture" to "photo",
                "record a video" to "video", "take a video" to "video", "show my timers" to "timers",
                "show me the alarms" to "alarms", "open the stopwatch" to "stopwatch")) {
            assertEquals(phrase, app(kind), read(phrase))
        }
    }

    @Test fun `show the exact details before opening a draft or a contact`() {
        val email = app("email", "to" to "Mia+news@example.org", "subject" to "Tea & coffee",
            "text" to "Tom,  see you at 5!")
        assertEquals(email, read("Write an e-mail to Mia+news@example.org with subject \"Tea & coffee\" and text \"Tom,  see you at 5!\""))
        for (detail in listOf("to", "subject", "text")) assertTrue(ReflexApps.question(email)!!.contains(email.string(detail)!!))
        assertEquals(app("email", "to" to "tom@example.org", "subject" to "Trip", "text" to "See you soon"),
            read("draft an email to tom@example.org subject Trip body See you soon"))
        assertEquals(app("contact"), read("add a contact"))
        assertNull(ReflexApps.question(app("contact")))
        val contact = app("contact", "name" to "Mia", "number" to "+12025550111")
        assertEquals(contact, read("add a new contact Mia with phone number +12025550111"))
        assertTrue(ReflexApps.question(contact)!!.contains("+12025550111"))
    }

    @Test fun `do not guess destinations or run a second request`() {
        for (phrase in listOf("don't play jazz", "play jazz then call Mia", "play a game", "play it later",
            "play jazz through Unknown then go back", "play music on Spotify and open Maps", "play jazz without Spotify",
            "what does play Daft Punk mean", "play \"Daft\" \"Punk\"", "record a video and send it",
            "take a photo in five seconds", "start the stopwatch", "reset the stopwatch", "cancel all alarms",
            "show the timers then cancel them", "navigate to it", "get directions to Paris using Waze",
            "directions to Paris then call Mia", "show me that on a map", "search my browser for this",
            "add a contact and call", "add a contact from this page", "add a contact Mia and save",
            "send email to mia@example.org subject Test text Hello", "email to mia@example.org subject Hello",
            "draft an email to mia@example.org?bcc=tom@example.org subject Test body Hello",
            "email mia@example.org subject Test body Hello and send", "email mia@example.org subject Test body \"x\" and send",
            "email mia@example.org subject Test body \"x\u202ey\"")) {
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
        }
    }
}

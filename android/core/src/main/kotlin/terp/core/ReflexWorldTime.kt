package terp.core

import java.text.Normalizer
import java.time.ZoneId
import java.time.ZonedDateTime

/** Named places only. Many countries have several clocks, even when the mainland has just one. */
internal object ReflexWorldTime {
    private val zones = buildMap {
        fun cities(continent: String, names: String) {
            for (city in names.split(' ')) put(city.replace('_', ' ').lowercase(), "$continent/$city")
        }
        cities("Europe", "Amsterdam Athens Belgrade Berlin Brussels Bucharest Budapest Copenhagen Dublin Helsinki Istanbul Lisbon London Madrid Moscow Oslo Paris Prague Rome Stockholm Vienna Warsaw Zurich")
        cities("Asia", "Bangkok Colombo Dhaka Dubai Hong_Kong Jakarta Jerusalem Karachi Kathmandu Kolkata Kuala_Lumpur Manila Riyadh Seoul Shanghai Singapore Taipei Tehran Tokyo")
        cities("America", "Anchorage Bogota Chicago Denver Edmonton Halifax Lima Los_Angeles Mexico_City New_York Phoenix Santiago Sao_Paulo Toronto Vancouver Winnipeg")
        cities("Australia", "Adelaide Brisbane Darwin Hobart Melbourne Perth Sydney")
        cities("Pacific", "Auckland Honolulu")
        cities("Africa", "Cairo Casablanca Johannesburg Lagos Nairobi")
        put("utc", "UTC")
        put("gmt", "GMT")
        fun aliases(zone: String, names: String) {
            for (name in names.split('|')) put(name, zone)
        }
        aliases("Asia/Shanghai", "beijing|china|shenzhen|guangzhou")
        aliases("Asia/Kolkata", "india|mumbai|delhi|new delhi|bengaluru|bangalore|chennai|hyderabad")
        aliases("Asia/Tokyo", "japan|osaka|kyoto")
        aliases("Asia/Seoul", "south korea")
        aliases("Asia/Bangkok", "thailand")
        aliases("Asia/Dubai", "uae|the uae|united arab emirates|the united arab emirates|abu dhabi")
        aliases("Asia/Manila", "philippines|the philippines")
        aliases("Asia/Karachi", "pakistan")
        aliases("Asia/Kathmandu", "nepal")
        aliases("Asia/Taipei", "taiwan")
        aliases("Asia/Colombo", "sri lanka")
        aliases("Asia/Ho_Chi_Minh", "hanoi|vietnam|ho chi minh city")
        aliases("Asia/Riyadh", "saudi arabia")
        aliases("Asia/Dhaka", "bangladesh")
        aliases("Europe/London", "uk|the uk|united kingdom|the united kingdom|england|scotland|wales|edinburgh|manchester|glasgow")
        aliases("Europe/Dublin", "ireland")
        aliases("Europe/Berlin", "germany|munich|frankfurt|hamburg")
        aliases("Europe/Rome", "italy|milan")
        aliases("Europe/Zurich", "switzerland|geneva")
        aliases("Europe/Istanbul", "turkey")
        aliases("Europe/Vienna", "austria")
        aliases("Europe/Stockholm", "sweden")
        aliases("Europe/Oslo", "norway")
        aliases("Europe/Warsaw", "poland")
        aliases("Europe/Athens", "greece")
        aliases("Europe/Brussels", "belgium")
        aliases("Europe/Madrid", "barcelona")
        aliases("Atlantic/Reykjavik", "iceland|reykjavik")
        aliases("Africa/Cairo", "egypt")
        aliases("Africa/Nairobi", "kenya")
        aliases("Africa/Lagos", "nigeria")
        aliases("Africa/Johannesburg", "cape town")
        aliases("Australia/Sydney", "canberra|wollongong")
        aliases("Australia/Melbourne", "geelong")
        aliases("Australia/Brisbane", "gold coast|cairns")
        aliases("Australia/Broken_Hill", "broken hill")
        aliases("Australia/Darwin", "alice springs")
        aliases("Australia/Perth", "fremantle")
        aliases("Pacific/Auckland", "wellington|christchurch|dunedin")
        aliases("Pacific/Chatham", "chatham islands|the chatham islands")
        aliases("America/New_York", "new york city|nyc|miami|boston|atlanta|washington dc|philadelphia")
        aliases("America/Los_Angeles", "san francisco|seattle|las vegas|san diego")
        aliases("America/Chicago", "houston|dallas")
        aliases("America/Toronto", "montreal|ottawa")
        aliases("America/Argentina/Buenos_Aires", "buenos aires|argentina")
        aliases("America/Sao_Paulo", "são paulo|rio de janeiro")
    }
    private val ambiguous = (
        "america|us|usa|the us|the usa|united states|the united states|australia|canada|russia|brazil|mexico|new zealand|indonesia|spain|portugal|france|chile|" +
            "denmark|netherlands|the netherlands|south africa|ecuador|georgia|springfield|washington|portland|cambridge|kansas city|birmingham|victoria|kingston"
        ).split('|').toSet()
    private val initials = Regex("""(?<!\S)(?:[a-z]\.){1,2}[a-z]\.?$""")
    private val question = Regex(
        "(?:(?:tell me )?what time is it|(?:tell me|do you know) what time it is|(?:(?:what's|what is|tell me|give me|show me) the )?(?:local |current )?time)" +
            "(?: right now| now)? in (.+?)(?: right now| now)?|(.+?) time(?: right now| now)?"
    )

    private val names = mapOf("tokio" to "tokyo", "tóquio" to "tokyo", "londres" to "london", "londra" to "london", "parís" to "paris", "parigi" to "paris",
        "berlín" to "berlin", "berlim" to "berlin", "berlino" to "berlin", "nueva york" to "new york", "nova york" to "new york",
        "rom" to "rome", "roma" to "rome", "lisboa" to "lisbon",
        "wien" to "vienna", "münchen" to "munich", "zürich" to "zurich", "brüssel" to "brussels",
        "lissabon" to "lisbon", "athen" to "athens", "moskau" to "moscow", "singapur" to "singapore")

    fun local(place: String): Move.Tell? = answer(place, names[place] ?: place, ZonedDateTime.now())

    fun read(s: String, now: ZonedDateTime? = null): Move.Tell? {
        val (a, b) = question.matchEntire(Normalizer.normalize(s, Normalizer.Form.NFC))?.destructured ?: return null
        val place = initials.replace(a + b) { it.value.replace(".", "") }
            .let { if (it == "washington, dc") "washington dc" else it }
        if (place in ambiguous) return Move.Tell(Line(Line.Key.WHICH_CITY))
        return answer(place, place, now ?: ZonedDateTime.now())
    }

    private fun answer(place: String, key: String, now: ZonedDateTime): Move.Tell? {
        val id = zones[key] ?: return null
        val zone = runCatching { ZoneId.of(id) }.getOrNull() ?: return null
        val there = now.withZoneSameInstant(zone)
        val name = place.split(' ').joinToString(" ") {
            when (it) {
                "utc", "gmt", "uk", "uae", "nyc", "dc" -> it.uppercase()
                "the", "de" -> it
                else -> it.replaceFirstChar(Char::uppercase)
            }
        }
        val time = Line.Time(there.toLocalTime())
        return Move.Tell(if (there.toLocalDate() == now.toLocalDate()) Line(Line.Key.TIME_IN, time, name) else Line(Line.Key.TIME_IN_DAY, time, name, Line.Day(there.dayOfWeek)))
    }
}

"""First the table against the IANA data, where Python finds it (not on Windows), then what is said, with a clock that stands still and a user in Berlin or New York."""
import datetime as dt
import json
import sys
import time
import zoneinfo
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
places, Real, HOUR, UTC = a.module.places if hasattr(a.module, "places") else sys.modules["addon_worldclock.places"], a.module.Place, 3600, dt.timezone.utc

# ---- every city against the real thing
ZONES = """UTC: UTC|America/New_York: Eastern Time, New York, Washington DC, Boston, Philadelphia, Miami, Atlanta, Orlando, Tampa, Charlotte, Pittsburgh, Cleveland, Portland Maine|America/Detroit: Detroit
America/Chicago: Central Time, Chicago, Houston, Dallas, Austin, San Antonio, New Orleans, Minneapolis, Nashville, Memphis, Milwaukee, Kansas City, Birmingham Alabama|America/Denver: Mountain Time, Denver, Salt Lake City, Albuquerque
America/Phoenix: Phoenix|America/Los_Angeles: Pacific Time, Los Angeles, San Francisco, Seattle, San Diego, Las Vegas, Sacramento, Portland Oregon, San Jose California|America/Anchorage: Anchorage|Pacific/Honolulu: Honolulu
America/St_Johns: St John's|America/Halifax: Halifax|America/Toronto: Toronto, Montreal, Ottawa, Quebec City|America/Winnipeg: Winnipeg|America/Edmonton: Calgary, Edmonton|America/Regina: Regina|America/Vancouver: Vancouver
America/Mexico_City: Mexico City, Guadalajara|America/Monterrey: Monterrey|America/Cancun: Cancun|America/Tijuana: Tijuana|America/Guatemala: Guatemala City|America/Costa_Rica: San Jose Costa Rica|America/Panama: Panama City Panama
America/Jamaica: Kingston Jamaica|America/Santo_Domingo: Santo Domingo|America/Puerto_Rico: San Juan|America/Bogota: Bogota, Medellin|America/Lima: Lima|America/Guayaquil: Quito, Guayaquil|America/Caracas: Caracas|America/La_Paz: La Paz
America/Santiago: Santiago|America/Asuncion: Asuncion|America/Sao_Paulo: Sao Paulo, Rio de Janeiro, Brasilia|America/Argentina/Buenos_Aires: Buenos Aires|America/Montevideo: Montevideo|Atlantic/Reykjavik: Reykjavik
Europe/London: London, Manchester, Liverpool, Birmingham England, Edinburgh, Glasgow, Cardiff, Belfast|Europe/Dublin: Dublin|Europe/Lisbon: Lisbon, Porto|Europe/Madrid: Madrid, Barcelona|Europe/Paris: Paris, Lyon, Marseille
Europe/Berlin: Berlin, Munich, Hamburg, Frankfurt, Cologne|Europe/Amsterdam: Amsterdam, Rotterdam|Europe/Brussels: Brussels|Europe/Luxembourg: Luxembourg City|Europe/Zurich: Zurich, Geneva|Europe/Vienna: Vienna|Europe/Rome: Rome, Milan
Europe/Malta: Valletta|Europe/Copenhagen: Copenhagen|Europe/Oslo: Oslo|Europe/Stockholm: Stockholm|Europe/Warsaw: Warsaw, Krakow|Europe/Prague: Prague|Europe/Bratislava: Bratislava|Europe/Budapest: Budapest|Europe/Ljubljana: Ljubljana
Europe/Zagreb: Zagreb|Europe/Belgrade: Belgrade|Europe/Helsinki: Helsinki|Europe/Tallinn: Tallinn|Europe/Riga: Riga|Europe/Vilnius: Vilnius|Europe/Athens: Athens|Asia/Nicosia: Nicosia|Europe/Sofia: Sofia|Europe/Bucharest: Bucharest
Europe/Chisinau: Chisinau|Europe/Kiev: Kyiv|Europe/Minsk: Minsk|Europe/Moscow: Moscow, St Petersburg Russia|Asia/Yekaterinburg: Yekaterinburg|Asia/Novosibirsk: Novosibirsk|Asia/Vladivostok: Vladivostok|Europe/Istanbul: Istanbul, Ankara
Africa/Casablanca: Casablanca, Marrakesh, Rabat|Africa/Algiers: Algiers|Africa/Tunis: Tunis|Africa/Cairo: Cairo|Africa/Dakar: Dakar|Africa/Accra: Accra|Africa/Lagos: Lagos, Abuja|Africa/Nairobi: Nairobi|Africa/Kampala: Kampala
Africa/Addis_Ababa: Addis Ababa|Africa/Harare: Harare|Africa/Johannesburg: Johannesburg, Cape Town, Durban|Asia/Jerusalem: Tel Aviv, Jerusalem|Asia/Beirut: Beirut|Asia/Amman: Amman|Asia/Damascus: Damascus|Asia/Baghdad: Baghdad
Asia/Kuwait: Kuwait City|Asia/Riyadh: Riyadh, Jeddah|Asia/Qatar: Doha|Asia/Tehran: Tehran|Asia/Dubai: Dubai, Abu Dhabi|Asia/Baku: Baku|Asia/Yerevan: Yerevan|Asia/Tbilisi: Tbilisi|Asia/Kabul: Kabul|Asia/Karachi: Karachi, Lahore, Islamabad
Asia/Tashkent: Tashkent|Asia/Almaty: Almaty, Astana|Asia/Kolkata: Delhi, Mumbai, Bangalore, Chennai, Kolkata, Hyderabad, Pune|Asia/Colombo: Colombo|Asia/Kathmandu: Kathmandu|Asia/Dhaka: Dhaka|Asia/Yangon: Yangon
Asia/Bangkok: Bangkok, Phuket|Asia/Ho_Chi_Minh: Ho Chi Minh City, Hanoi|Asia/Phnom_Penh: Phnom Penh|Asia/Jakarta: Jakarta|Asia/Makassar: Bali|Asia/Shanghai: Beijing, Shanghai, Shenzhen, Guangzhou|Asia/Hong_Kong: Hong Kong
Asia/Taipei: Taipei|Asia/Singapore: Singapore|Asia/Kuala_Lumpur: Kuala Lumpur|Asia/Manila: Manila|Asia/Tokyo: Tokyo, Osaka, Kyoto|Asia/Seoul: Seoul, Busan|Australia/Perth: Perth|Australia/Darwin: Darwin|Australia/Adelaide: Adelaide
Australia/Brisbane: Brisbane|Australia/Sydney: Sydney|Australia/Melbourne: Melbourne, Canberra|Australia/Hobart: Hobart|Pacific/Auckland: Auckland, Wellington, Christchurch|Pacific/Fiji: Suva"""
# Places that gave up changing their clocks, or moved: the table has only what holds since. The hours are what IANA data from before that change says for January 2028.
SINCE = {"America/Vancouver": ("2026-03-08 10", -8), "America/Edmonton": ("2026-03-08 09", -7), "America/Winnipeg": ("2026-03-08 08", -6), "Africa/Casablanca": ("2026-09-20 01", 1),
         "America/Asuncion": ("2024-10-06 04", None), "Asia/Almaty": ("2024-02-29 18", None)}
table = {name: zone for part in ZONES.replace("\n", "|").split("|") for zone, names in [part.split(": ")] for name in names.split(", ")}
assert table.keys() == places.CITIES.keys(), f"not compared: {sorted(table.keys() ^ places.CITIES.keys())}"
START, END = dt.datetime(2024, 1, 1), dt.datetime(2031, 1, 1)


def turns(offset):
    """The hours at which that clock changes, found by looking: once a day, then hour by hour."""
    out, t = [], START
    while t < END:
        n = t + dt.timedelta(1)
        if offset(t) != offset(n):
            out += [t + dt.timedelta(hours=k) for k in range(24) if offset(t + dt.timedelta(hours=k)) != offset(t + dt.timedelta(hours=k + 1))]
        t = n
    return out


def compare():
    looked, left, seen = 0, [], {}
    for city, key in table.items():
        try:
            zone = zoneinfo.ZoneInfo(key)
        except zoneinfo.ZoneInfoNotFoundError:  # some systems leave out the names that are only another word for a zone, such as Europe/Kiev
            left.append(city)
            continue
        real = lambda t: zone.utcoffset(t.replace(tzinfo=UTC).astimezone(zone)) // dt.timedelta(minutes=1)
        mine = lambda t: places.ahead(city, t)
        first, old = SINCE.get(key, ("2024-01-01 00", None))
        if old is not None and real(dt.datetime(2028, 1, 15)) == 60 * old:
            left.append(city)
            continue
        since = dt.datetime.strptime(first, "%Y-%m-%d %H")
        both = (key, places.CITIES[city])
        if both not in seen:                    # the same rule against the same zone gives the same answer
            days = [START + dt.timedelta(hours=12 * n) for n in range(2 * (END - START).days)]
            near = [t + dt.timedelta(hours=h, minutes=m) for t in turns(real) + turns(mine) for h in range(-49, 50) for m in (0, 59)]
            wrong = next((t for t in days + near if since <= t < END and real(t) != mine(t)), None)
            seen[both] = len(days) + len(near)
            assert wrong is None, f"{city} at {wrong} UTC: {mine(wrong)} minutes in the table, {real(wrong)} in {key}"
            looked += seen[both]
    if left:
        print(f"SKIP {', '.join(left)}: the time zone data here does not have them, or is older than their last change")
    print(f"{len(table) - len(left)} cities hold against the IANA data, {looked} moments")


try:
    zoneinfo.ZoneInfo("Europe/London")
except zoneinfo.ZoneInfoNotFoundError:
    print("SKIP the table was not compared: there is no IANA data here. That happens on Linux")
else:
    compare()

# A few by hand, so that Windows sees the rules at work too: the hour before and the hour itself.
for city, utc, minutes in (("London", "2027-03-28 00:59", 0), ("London", "2027-03-28 01:00", 60), ("New York", "2027-11-07 05:59", -240), ("New York", "2027-11-07 06:00", -300), ("Sydney", "2027-04-03 15:59", 660),
                           ("Sydney", "2027-04-03 16:00", 600), ("Santiago", "2027-09-05 04:00", -180), ("Kathmandu", "2027-07-01 00:00", 345), ("Sydney", "2027-12-31 23:00", 660), ("Vancouver", "2027-01-01 00:00", -420)):
    assert places.ahead(city, dt.datetime.fromisoformat(utc)) == minutes, (city, utc)


# ---- what is said. The user sits in a city of the table, so the PC's own zone does not matter
class At(Real):
    home = "Berlin"

    def at(self, stamp):
        return super().at(stamp) if self.city else Real(At.home).at(stamp)

    def moments(self, wall):
        return super().moments(wall) if self.city else Real(At.home).moments(wall)


def noon(utc, home="Berlin"):
    """From now on it is this moment, and the user is there."""
    stamp = dt.datetime.fromisoformat(utc).replace(tzinfo=UTC).timestamp()
    a.real.now, At.home = lambda: stamp, home


def says(want, **step):
    got = a.serve(dict(step, do="worldclock"), None)
    assert got == want, f"\n{step}\n  gave {got}\n  want {want}"


def fails(part, **step):
    try:
        got = a.serve(dict(step, do="worldclock"), None)
    except RuntimeError as e:
        assert part in str(e) and "mistake" not in str(e), f"{step}: {e}"
    else:
        raise SystemExit(f"{step} should not have worked, and gave: {got}")


here = Real()                                   # first the PC's own zone, whatever it is
stamp = time.time() // 60 * 60
assert here.at(stamp) == dt.datetime.fromtimestamp(stamp) and stamp in here.moments(here.at(stamp))
a.module.Place = At

noon("2026-12-29 22:00")                        # Tuesday, 11 at night in Berlin
says("It is 7 in the morning tomorrow in Tokyo.", act="now", **{"in": ["Tokyo"]})
says("It is 7 in the morning tomorrow in Tokyo, 10 at night in London and 5 in the afternoon in New York.", **{"in": ["Japan", "london, england", "NYC", "Tokyo"]})
says("It is 3:45 in the morning tomorrow in Kathmandu.", **{"in": "Nepal"})
says("It is 7 in the evening in Sao Paulo.", **{"in": ["São Paulo"]})
noon("2026-12-29 02:00", "Los Angeles")
says("It is 3 in the morning tomorrow in Berlin.", **{"in": ["Berlin"]})
noon("2026-12-29 05:00", "New York")            # midnight there
says("It is midnight in Miami and 7 in the evening yesterday in Honolulu.", **{"in": ["Miami", "Hawaii"]})
noon("2026-12-28 23:00", "New York")
says("It is midnight, when tomorrow begins in Paris.", **{"in": ["Paris"]})

noon("2026-12-29 12:00")
says("When it is 3 in the afternoon in New York, it is 9 at night here.", act="when", at="15:00", there="New York")
says("When it is 9 at night here, it is 5 in the morning the next day in Tokyo.", act="when", at="9 pm", there="here", **{"in": ["Tokyo"]})
says("When it is 8 in the morning in Sydney, it is 10 at night the day before here.", act="when", at="08:00", there="Sydney")
says("When it is 6 in the evening in New York, it is midnight, when the next day begins here.", act="when", at="18:00", there="New York")
says("When it is 3 in the afternoon on Tuesday, March 16, 2027 in New York, it is 8 in the evening here.", act="when", at="15:00", there="New York", on="2027-03-16")       # the two weeks in which only America has changed
noon("2027-03-14 02:00")                        # that night the clocks go forward in New York
fails("does not happen there that day", act="when", at="02:30", there="New York", on="2027-03-14")
noon("2027-03-27 20:00")                        # and in Berlin: at two it is three
fails("the clocks are set forward here tomorrow", act="when", at="02:30", there="here", **{"in": ["Tokyo"]})
noon("2027-10-30 20:00")
says("When it is 2:30 in the morning here, it is 8:30 in the evening the day before in New York. The clocks are set back there that night, so that time comes twice: the second time it is 9:30 at night the day before in New York.",
     act="when", at="02:30", there="here", **{"in": ["New York"]})
noon("2026-12-29 12:00")
for at in ("25:00", "3 quarters", "", "24:00", None, "13 pm", ["15:00"]):
    fails("it needs a time", act="when", at=at, there="London")
fails("already over", act="when", at="15:00", there="London", on="2026-12-01")
fails("not a date", act="when", at="15:00", there="London", on="tomorrow")
fails("two years", act="when", at="15:00", there="London", on="9999-12-31")

# ---- a city it does not have, and one that two places share
for city in ("Springfield", "Atlantis", "Paris Texas", "Paris, Texas", "Havana", "Tokio Hotel", "xx" * 400, "東京", 7, {"a": 1}):
    fails("I have no" if isinstance(city, str) else "it needs", **{"in": [city]})
fails("Portland Oregon or Portland Maine", **{"in": ["Portland"]})
fails("Chicago", **{"in": ["US"]})
fails("more than one time", **{"in": ["Australia"]})
fails("it needs one to 10", **{"in": []})
fails("it needs one to 10", **{"in": ["Rome"] * 11})
fails("cannot dance", act="dance")

# ---- too late to call? Berlin, one in the afternoon
says("It is 11 at night in Sydney, so it is rather late to call Sam. From 10 at night here it is 8 in the morning there.", act="call", who="Sam", there="Sydney")
says("It is noon in London, so it is neither too early nor too late to call Sam.", act="call", who="Sam", there="London")
says("It is 7 in the morning in New York, so it is rather early to call. From 2 in the afternoon here it is 8 in the morning there.", act="call", there="New York")
says("It is 4 in the morning in Los Angeles, so it is rather late to call Sam. From 5 in the afternoon here it is 8 in the morning there.", act="call", who="Sam", there="LA")
noon("2026-12-29 22:30")
says("It is 9:30 in the morning tomorrow in Sydney, so it is neither too early nor too late to call Sam.", act="call", who="Sam", there="Sydney")
says("It is 10:30 at night in London, so it is rather late to call Sam. From 9 in the morning tomorrow here it is 8 in the morning there.", act="call", who="Sam", there="London")
says("It is 11:30 at night in Rome, so it is rather late to call Ana. Better after 8 in the morning tomorrow.", act="call", who="Ana", there="Rome")            # the same clock here and there
fails("I do not know where Sam is", act="call", who="Sam")
fails("say who", act="call")

# ---- people
noon("2026-12-29 12:00")
file = a.real.file
says("Nobody is kept yet.", act="who")
says("Kept: Sam is in Sydney.", act="keep", who="Sam", there="sydney")
assert json.loads(file.read_text("utf-8")) == {"Sam": "Sydney"} and not host.asked, "keeping somebody new needs no yes"
says("I have Sam in Sydney already.", act="keep", who="sam", there="Sydney")
says("It is 11 at night for Sam in Sydney.", **{"in": ["Sam"]})
assert "rather late to call Sam." in a.serve(dict(act="call", who="sam"), None) and "Sam" in a.around() and "Sydney" not in a.around()
says("Left as it was: Sam is in Sydney.", act="keep", who="Sam", there="Rome")
says("Still kept.", act="drop", who="Sam")
assert len(host.asked) == 2 and json.loads(file.read_text("utf-8")) == {"Sam": "Sydney"}, "it changed something after a no"
host.yes = True
says("Kept: Sam is in Rome.", act="keep", who="Sam", there="Rome")
says("Kept: Sydney is in Paris.", act="keep", who="Sydney", there="Paris")          # somebody who is called like a city
assert "in Paris" in a.serve(dict(act="call", who="Sydney"), None) and "in Sydney." in a.serve({"in": ["Sydney"]}, None)
says("Forgotten where Sam is.", act="drop", who="SAM")
fails("not kept where Sam", act="drop", who="Sam")
fails("I have no Nowhere", act="keep", who="Ana", there="Nowhere")
fails("nothing to keep", act="keep", who="me", there="Rome")
fails("say the city", act="keep", who="Ana", there="here")
fails("it needs a city", act="keep", who="Ana")
for who in ("x" * 41, "a\u202eb", "a\x00b"):
    fails("not a name", act="keep", who=who, there="Rome")
says("Kept: Ana is in Lima.", act="keep", who="Ana\nMaria"[:3], there="Lima")
assert json.loads(file.read_text("utf-8")) == {"Sydney": "Paris", "Ana": "Lima"} and not list(host.data.rglob("*.new"))

again = a.module.Addon(a.real.host)                    # after the next start
assert again.people == {"Sydney": "Paris", "Ana": "Lima"}
for half in ('{"Sydney": "Par', "", "[1, 2]", '{"Ana": 5}', "\udcff"):
    raw = half.encode("utf-8", "surrogateescape")
    file.write_bytes(raw)                       # cut off half way
    torn = a.module.Addon(a.real.host)
    assert torn.serve({"in": ["Rome"]}, None).startswith("It is"), "a broken list keeps it from telling the time"
    for step in (dict(act="keep", who="Bo", there="Rome"), dict(act="who"), dict(act="drop", who="Ana"), dict(act="call", who="Ana")):
        try:
            raise SystemExit(f"{step} worked with a broken list: {torn.serve(step, None)}")
        except RuntimeError as e:
            assert "cannot be read" in str(e), e
    assert file.read_bytes() == raw, "a broken list was written over"
file.write_text('{"Bo": "Gotham"}', "utf-8")
try:
    raise SystemExit(a.module.Addon(a.real.host).serve({"in": ["Bo"]}, None))
except RuntimeError as e:
    assert "not in my table" in str(e)

# ---- a time that suits all
noon("2026-12-29 12:00")                        # Tuesday, one in the afternoon in Berlin
meet = lambda *some, **more: dict(act="meet", **{"in": list(some)}, **more)
says("Today from 3 to 5 in the afternoon here. That is 2 to 4 in the afternoon in London and 9 to 11 in the morning in New York.", **meet("London", "here", "New York", between=["9:00", "17:00"]))
says("No 30 minutes lie within those hours for everybody. The closest is tomorrow at 9:45 in the morning here, which is 8:45 in the morning in London and 4:45 in the afternoon in Singapore.", **meet("here", "London", "Singapore"))
says("Tomorrow from 9 in the morning to noon here. That is 5 in the afternoon to 8 in the evening in Tokyo.", **meet("here", "Tokyo", between=["09:00", "20:00"]))
says("Today from 6 in the evening to midnight here. That is noon to 6 in the evening in New York.", **meet("here", "New York", between=["12:00", "24:00"], minutes=60))
says("Today from 10 at night to midnight here. That is 8 to 10 in the morning the next day in Sydney.", **meet("here", "Sydney", between=["8:00", "24:00"], on="2026-12-29", minutes=120))
noon("2027-01-01 17:00")                        # Friday evening: Monday comes next, unless they want the weekend
assert a.serve(meet("here", "London"), None).startswith("On Monday from 10 in the morning to 5 in the afternoon here.")
assert a.serve(meet("here", "London", weekend=True), None).startswith("Tomorrow from 10 ")
assert a.serve(meet("here", "London", on="2027-01-03"), None).startswith("On Sunday from 10 ")
fails("at least two", **meet("London"))
fails("at least two", **meet("London", "England"))
fails("within one day", **meet("London", "Rome", between=["22:00", "02:00"]))
fails("long enough", **meet("London", "Rome", between=["09:00", "09:20"]))
for between in (["9"], "9 to 5", ["x", "y"], 5):
    fails("it needs hours", **meet("London", "Rome", between=between))
for minutes in ("long", 1, 10 ** 9, True, float("nan")):
    fails("a length in minutes", **meet("London", "Rome", minutes=minutes))
fails("already over", **meet("London", "Rome", on="2026-12-30"))
noon("2027-01-01 22:50")
fails("no 30 minutes left that day", **meet("here", "Rome", on="2027-01-01", between=["00:00", "24:00"]))
for x in range(0, 24 * 7, 5):                   # whatever it finds has to be true: every place is looked at again, by hand
    noon((dt.datetime(2027, 3, 10) + dt.timedelta(hours=x)).isoformat())
    kept = []
    a.module.Addon.told_window, was = staticmethod(lambda some, start, end, today: kept.append((some, start, end)) or "ok"), a.module.Addon.told_window
    a.serve(meet("here", "New York", "London"), None)
    a.module.Addon.told_window = staticmethod(was)
    for some, start, end in kept:
        assert start >= a.real.now()
        for p in some:
            s, e = p.at(start), p.at(end)
            assert s.weekday() < 5 and s.date() == e.date() and 9 * 60 <= s.hour * 60 + s.minute < e.hour * 60 + e.minute <= 17 * 60, (p.said, s, e)
    assert kept, "nothing between New York, London and Berlin"

# ---- sentences, as they arrive: small letters, no commas
a.real.know({"Sam": "Sydney"})
now = lambda *some: dict(do="worldclock", act="now", **{"in": list(some)})
when = lambda at, there, *some: dict(do="worldclock", act="when", at=at, there=there, **{"in": list(some)})
call = lambda who, **more: dict(do="worldclock", act="call", who=who, **more)
MINE = {"what time is it in tokyo": now("tokyo"), "what's the time in new york right now": now("new york"), "what time is it in tokyo london and new york": now("tokyo", "london", "new york"), "what time is it for sam": now("sam"),
        "what time is it in são paulo": now("são paulo"), "what time is it in washington d c": now("washington d c"), "tell me what time it is in los angeles": now("los angeles"), "what time is it in sydney australia": now("sydney australia"),
        "when it's 3 pm in new york what time is it here": when("15:00", "new york", "here"), "when it is 3 30 p m in são paulo what time is it here": when("15:30", "são paulo", "here"),
        "if it's 15 00 in berlin what time is it in d c": when("15:00", "berlin", "d c"), "when it's noon here what time is it in tokyo": when("12:00", "here", "tokyo"), "what time is 3pm new york time here": when("15:00", "new york", "here"),
        "is it too late to call sam in sydney": call("Sam", there="sydney"), "is it too late to call sam": call("Sam"), "is it too early to call my sister in london": call("your sister", there="london"),
        "find a time that is within 9 to 5 for me london and singapore": dict(do="worldclock", act="meet", between=["09:00", "17:00"], **{"in": ["here", "london", "singapore"]}),
        "is it too late to call back my sister in the uk": call("your sister", there="the uk"), "is it too late to call sam back": call("Sam"),
        "what time is it in the philippines": now("the philippines"), "what time is it in the uk and india": now("the uk", "india"), "what time is it in singapore hong kong and perth": now("singapore", "hong kong", "perth"),
        "what's 3 pm eastern time in london": when("15:00", "eastern", "london"), "when it's noon in new york what time is it": dict(when("12:00", "new york", "here"), more=True),
        "find a slot between 11 and 1 for me and london": dict(do="worldclock", act="meet", between=["11:00", "13:00"], **{"in": ["here", "london"]}),
        "find a time between ten am and four pm for sam and me": dict(do="worldclock", act="meet", between=["10:00", "16:00"], **{"in": ["sam", "here"]})}
for text, want in MINE.items():
    assert a.quick(text, None) == want, f"{text}\n  gave {a.quick(text, None)}\n  want {want}"
    a.serve(want, None)
for text in ("what time is it", "what time is it now", "what time is it here", "what time is it for me", "what time is it in the game", "what time is it in portland", "what time is it in atlantis", "what time is it in tokyo and atlantis",
             "what time is it in tokyo tomorrow", "what time is the call in london", "what time is my flight to tokyo", "what time does the shop in london open", "what time is sunset in tokyo", "when it's 3 in new york what time is it here",
             "when it's 3 pm in new york remind me to call sam", "what time is 3 pm in new york", "is it too late to call ana", "is it too late to order pizza in rome", "is it too late to cancel", "call sam in sydney", "wake me at 7 in the morning",
             "find a time for me and sam", "find a time between 8 and 10 for me and london", "find a time within 9 to 5 for me and atlantis",
             "what time is it in perth scotland", "what time is it in dublin california", "what time is it in dublin california and london", "what time is it in rome new york", "what time is it in tokyo and",             # one place, or not all said yet
             "is it too late to call in sick in paris", "is it too late to call it a day in paris", "is it too late to call sam tomorrow in paris", "is it too late to call for a taxi in rome",
             "find a time between 5 and 4 for me and london", "find a time between 10 pm and 4 pm for me and london", "when it's 3 pm here what time is it", "find the time in this video", "what is the time limit in tokyo", "sam is in sydney", "set a timer in london", "",
             "what time is it in " + "tokyo " * 40, "what time is it in and"):
    assert a.quick(text, None) is None, f"it took a sentence that is not its own: {text!r} as {a.quick(text, None)}"
a.real.know({f"person {n}": "Rome" for n in range(500)})
start = time.perf_counter()
for _ in range(50):
    a.quick("what time is it in tokyo london new york rome and " + "person 499 " * 5 + "x", None)
assert (time.perf_counter() - start) / 50 < .005, "too slow with many people"
assert not host.aloud and not host.steps
print("ok")

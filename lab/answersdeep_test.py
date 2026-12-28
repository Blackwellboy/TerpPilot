"""The weather and the music, asked over and over with made-up answers of the service and made-up pages: what is said agrees with the numbers it came from.

Forecasts are drawn by lot, for towns from twelve hours behind to fourteen ahead, on both halves of the earth, with holes in them, in both kinds of units. For every question
the test works out by itself which hours are meant and what the lowest, the highest and the wettest of them is, and reads the answer against that.
The music: whose name is meant and where, what on a page is a song, which tab is taken, and what happens when one player has nothing.
No network, no model, no window, no sound, no clock: the moment is fixed, and whatever would ask outside is replaced first.

    python lab/answersdeep_test.py
"""
from here import LAB, ROOT, SCRATCH
import contextlib, datetime as dt, random, re, shutil, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, reflex, tongue, tunes, undo, weather
good, R, D, H = [], random.Random(20261225), dt.timedelta(1), dt.timedelta(hours=1)
TOP = Path(tempfile.mkdtemp(prefix="answersdeep-"))
WEEK = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def check(what, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", what, "" if ok else f"| {seen!r}"[:600], flush=True)


def no_network(*a, **k): raise AssertionError("the test must not ask outside")
weather.ask = no_network; tongue.code = "en"; weather.parts.stays = lambda *a: False


class Clock:
    """time, standing still. at: the moment, in Greenwich."""
    at = dt.datetime(2026, 12, 23, 12, 10)
    def time(self): return (self.at - dt.datetime(1970, 1, 1)).total_seconds()
    def __getattr__(self, name): return getattr(time, name)
clock = weather.time = Clock()
UNIT = dict(f=False, miles=False, noon=True); weather.units = lambda: UNIT
ROME = dict(name="Rome", full="Rome, Italy", lat=41.89, lon=12.51)


def moment(*local, shift=0): clock.at = dt.datetime(*local) - dt.timedelta(seconds=shift)


def forecast(shift=0, warm=10.0, feels=None, chance=0, code=2, wind=5.0, now=None, rise="T06:00", down="T18:00"):
    """Fourteen days from midnight in that town. Each of them is a number, or gives one for an hour."""
    first = (clock.at + dt.timedelta(seconds=shift)).replace(hour=0, minute=0, second=0); hours = [first + n * H for n in range(336)]
    row = lambda x: [x(h) if callable(x) else x for h in hours]
    days = [(first + n * D).date().isoformat() for n in range(14)]
    return dict(utc_offset_seconds=shift, current=dict(dict(temperature_2m=10.0, apparent_temperature=10.0, weather_code=2, wind_speed_10m=5.0), **(now or {})),
                hourly=dict(time=[h.isoformat()[:16] for h in hours], temperature_2m=row(warm), apparent_temperature=row(warm if feels is None else feels), precipitation_probability=row(chance), weather_code=row(code), wind_speed_10m=row(wind)),
                daily=dict(sunrise=[d + rise for d in days], sunset=[d + down for d in days]))


def say(got, day="", about="", **unit): return weather.Sky(got, ROME, dict(UNIT, **unit)).say(day, about)


def refused(f, *a, kind=weather.Trouble, **k):
    try: return False, f(*a, **k)
    except Exception as e: return isinstance(e, kind), repr(e)


# ---- which hours are meant -------------------------------------------------------
def spans():
    nows = [dt.datetime(2026, 1, 1) + dt.timedelta(minutes=R.randrange(3 * 525600)) for _ in range(90)] + [dt.datetime(*x) for x in ((2026, 12, 31, 23, 59), (2027, 1, 1, 0, 0), (2028, 2, 28, 23, 30), (2028, 2, 29, 0, 0), (2027, 2, 28, 5, 0), (2026, 12, 27, 23, 59), (2026, 12, 28, 0, 0), (2026, 12, 26, 9, 0))]
    wrong = {k: [] for k in ("names", "next", "parts", "days", "ends", "iso", "over")}
    hits = lambda got, a, b: (got.since, got.until) == (a, b)
    for now in nows:
        day, hour = dt.datetime.combine(now.date(), dt.time()), now.replace(minute=0)
        for i, name in enumerate(WEEK):
            at = next(day + n * D for n in range(7) if (day + n * D).weekday() == i); got = weather.span("on " + name, now)
            if not hits(got, max(at, hour), at + D) or got.label != ("today" if at == day else name): wrong["names"].append((now, name, got))
            monday = next(day + n * D for n in range(1, 8) if (day + n * D).weekday() == 0); got = weather.span("next " + name.lower(), now); at = monday + i * D       # that day in the week that begins next
            if not hits(got, at, at + D) or not got.label.startswith(name) or (" the " in got.label) != (at - day >= 7 * D) or " the " in got.label and re.search(r"the (\d+)", got.label)[1] != str(at.day): wrong["next"].append((now, name, got))
        for part, (a, b) in dict(morning=(6, 12), afternoon=(12, 18), evening=(18, 24), night=(20, 30)).items():
            got = weather.span("tomorrow " + part, now)
            if not hits(got, day + D + a * H, day + D + b * H) or got.label != "tomorrow " + part: wrong["parts"].append((now, part, got))
            if part != "night":
                over = refused(weather.span, "this " + part, now); ended = day + b * H <= now
                if over[0] != ended or not ended and not hits(over[1], max(hour, day + a * H), day + b * H): wrong["over"].append((now, part, over))
        for said, n in (("the next 5 days", 5), ("next two days", 2), ("next three days", 3), ("the coming seven days", 7), ("next few days", 3), ("this week", 7), ("next 99 days", 14), ("next 0 days", 1), ("next ten days", 10)):
            got = weather.span(said, now)
            if not hits(got, hour, day + n * D) or not got.days or got.label != f"the next {n} days": wrong["days"].append((now, said, got))
        got = weather.span("over the weekend", now); sat = next(day + n * D for n in range(-1, 6) if (day + n * D).weekday() == 5)
        if not hits(got, max(sat, hour), sat + 2 * D) or not got.days: wrong["ends"].append((now, got))
        got = weather.span("next week", now)
        if got.since.weekday() or not day < got.since <= day + 7 * D or got.until != got.since + 7 * D: wrong["ends"].append((now, got))
        n = R.randrange(14); got = weather.span((day + n * D).date().isoformat(), now)
        if not hits(got, max(day + n * D, hour), day + (n + 1) * D) or not refused(weather.span, (day - D).date().isoformat(), now)[0]: wrong["iso"].append((now, n, got))
        got = weather.span("tonight", now)
        if not hits(got, *((hour, day + 6 * H) if now.hour < 5 else (max(hour, day + 18 * H), day + 30 * H))): wrong["ends"].append((now, got))
    for k, text in dict(names="a day of the week is the coming one, or today", next="next Friday is that of the week after this one, with its date when it is a week or more away", parts="tomorrow morning, afternoon, evening and night", over="this morning is over when it is over, and not before",
                        days="the next so many days, never more than the forecast has", ends="the weekend, next week and tonight, also in the small hours", iso="a date the brain gives, and none that is past").items():
        check(f"{text}, at {len(nows)} moments", not wrong[k], wrong[k][:2])
    now = dt.datetime(2026, 12, 1, 9); labels = {n: weather.span((now + n * D).date().isoformat(), now).label for n in (7, 10, 11, 12, 13)}
    check("the 8th, 11th, 12th, 13th and 14th are said as people do", labels == {7: "Tuesday the 8th", 10: "Friday the 11th", 11: "Saturday the 12th", 12: "Sunday the 13th", 13: "Monday the 14th"} and [weather.nth(n) for n in (1, 2, 3, 21, 22, 23, 31)] == ["1st", "2nd", "3rd", "21st", "22nd", "23rd", "31st"], labels)
    odd = [x for x in ("someday", "2026-02-30", "tomorrow noon", "12", "yesterday", "明日", "x" * 5000) if not refused(weather.span, x, now)[0]]; check("a day that is none is refused in plain words", not odd, odd)


# ---- the numbers ------------------------------------------------------------------
def told():
    """Hundreds of forecasts with holes, and every answer read against the numbers."""
    wrong, asked, holes = {k: [] for k in ("range", "rain", "wind", "coat", "days", "clean")}, 0, 0
    for n in range(90):
        shift = R.choice([-43200, -34200, -18000, -12600, 0, 3600, 19800, 20700, 34200, 45900, 50400]); clock.at = dt.datetime(2026, 1, 1) + dt.timedelta(minutes=R.randrange(525600)); now = clock.at + dt.timedelta(seconds=shift)
        base = R.choice([-40, -12, 0, 3, 18, 41]); f, miles = R.random() < .5, R.random() < .5; hole = lambda v, p=.12: None if R.random() < p else v
        got = forecast(shift, warm=lambda h: hole(base + R.uniform(-6, 6)), feels=lambda h: hole(base + R.uniform(-12, 6)), chance=lambda h: hole(R.choice([0, 0, 0, 5, 10, 20, 40, 50, 70, 100])), code=lambda h: hole(R.choice([0, 1, 2, 3, 45, 48, 51, 61, 63, 71, 75, 80, 85, 95, 99])), wind=lambda h: hole(R.uniform(0, 90)))
        for name in list(got["hourly"]):                    # an hour that is missing altogether
            got["hourly"][name] = [v for i, v in enumerate(got["hourly"][name]) if i % 29 != n % 29]
        h = got["hourly"]; holes += h["temperature_2m"].count(None)
        rows = [(dt.datetime.fromisoformat(t), w, w if fe is None else fe, c if c is not None else 70 if (k or 0) > 50 else 0, k or 0, v or 0) for t, w, fe, c, k, v in zip(h["time"], h["temperature_2m"], h["apparent_temperature"], h["precipitation_probability"], h["weather_code"], h["wind_speed_10m"]) if w is not None]
        deg = lambda x: round(x * 9 / 5 + 32 if f else x); minus = lambda text: [int(b) * (-1 if a else 1) for a, b in re.findall(r"(minus )?(\d+)", text)]
        midnight = dt.datetime.combine(now.date(), dt.time())
        for day, a, b in (("tomorrow", 24, 48), ("tomorrow evening", 42, 48), ("tomorrow night", 44, 54), ((now + 5 * D).date().isoformat(), 120, 144)):
            hours = [r for r in rows if midnight + a * H <= r[0] < midnight + b * H]; up = [r for r in hours if 7 <= r[0].hour < 22] or hours
            if not hours: continue
            ask = lambda about: say(got, day, about, f=f, miles=miles); lo, hi = deg(min(r[1] for r in hours)), deg(max(r[1] for r in hours)); asked += 4
            text = ask("warm"); wrong["range"] += [(day, text, lo, hi)] * (minus(re.search(r": (.*) degrees?\.$", text)[1]) != ([lo] if lo == hi else [lo, hi]))
            text, low = ask("coat"), min(r[2] for r in up); wants = "Yes, a warm one" if low < 7 else "Yes, a light one" if low < 16 else "No, you will"; wrong["coat"] += [(day, text, low)] * (not text.startswith(wants) or minus(re.search(r"feels like (.*?) degree", text)[1]) != [deg(low)])
            text, top = ask("wind"), max(r[5] for r in up); wrong["wind"] += [(day, text, top)] * (f"up to {round(top / 1.609) if miles else round(top)} {'miles' if miles else 'kilometers'} an hour" not in text or ("Very windy" in text) != (top >= 50))
            top = max(r[3] for r in up); top = top if top >= 25 else max(r[3] for r in hours); text = ask("rain")
            wrong["rain"] += [(day, text, top)] * (text.split()[0] != ("Yes," if top >= 60 else "Maybe:" if top >= 30 else "No,") or 30 <= top < 60 and f"{top} percent" not in text)
            wrong["clean"] += [t for t in (text, ask(""), ask("snow"), ask("umbrella")) if re.search(r"None|nan|  |\d\.\d|-\d|\{|\}", t) or "Rome" not in t or not t.endswith(".")]
        days = [(midnight + i * D, [r for r in rows if max(now.replace(minute=0, second=0), midnight + i * D) <= r[0] < midnight + (i + 1) * D]) for i in range(5)]
        likely = [("today" if d == midnight else WEEK[d.weekday()]) for d, hs in days if hs and (lambda up: max(r[3] for r in (up if up and max(r[3] for r in up) >= 25 else hs)))([r for r in hs if 7 <= r[0].hour < 22]) >= 60]
        text = say(got, "the next 5 days", "rain"); part = text.split("is likely ")[-1].split(", and possible")[0] if "is likely" in text else ""; wrong["days"] += [(text, likely)] * (re.findall(r"today|\w+day", part) != likely)
    for k, text in dict(range="how warm: from the lowest to the highest of just those hours", coat="a coat: by what it feels like while people are up", wind="wind: the strongest, in his units", rain="rain: yes, maybe or no, by the likeliest hour", days="rain over five days names just the days it is likely on", clean="no hole in the data is heard").items():
        check(f"{text} ({asked} questions, {holes} holes)", not wrong[k], wrong[k][:2])


def edges():
    moment(2026, 12, 23, 12, 10); deg = lambda *c, f=False: weather.Sky(forecast(), ROME, dict(UNIT, f=f)).deg(*c)
    got = [deg(1), deg(-1), deg(0), deg(-.4), deg(2, 1.9), deg(-5, 3), deg(-40, f=True), deg(-40), deg(0, 100, f=True), deg(-18.3, f=True)]
    check("one degree, minus, zero, and forty below in both", got == ["1 degree", "minus 1 degree", "0 degrees", "0 degrees", "2 degrees", "minus 5 to 3 degrees", "minus 40 degrees", "minus 40 degrees", "32 to 212 degrees", "minus 1 degree"], got)
    wet = lambda c, code=61: say(forecast(chance=c, code=code), "tomorrow", "rain").split(" in Rome")[0]
    got = [wet(c) for c in (0, 24, 29, 30, 59, 60, 100)] + [wet(80, 73)]
    check("where no, maybe and yes begin", [g.split()[0] for g in got] == ["No,", "No,", "Maybe:", "Maybe:", "Yes,", "Yes,", "Yes,", "Yes,"] and "30 percent" in got[3] and got[7] == "Yes, snow is likely", got)
    got = [say(forecast(chance=lambda h: 90 if h.hour == n else 0, code=61), "tomorrow", "rain") for n in (3, 7, 12, 18, 20)]
    check("and in which part of that day it comes", [g.rpartition(", ")[2] for g in got] == ["during the night.", "in the morning.", "in the afternoon.", "in the evening.", "in the evening."], got)
    got = say(forecast(chance=lambda h: {3: 90, 15: 40}.get(h.hour, 0), code=61), "tomorrow", "rain"); check("rain while he sleeps does not hide what is by day", "40 percent" in got and "afternoon" in got, got)
    snow = forecast(chance=lambda h: 80 if h.hour < 12 else 70, code=lambda h: 61 if h.hour < 12 else 73)
    got = say(snow, "tomorrow", "snow"), say(snow, "tomorrow", "rain"), say(forecast(chance=100, code=61), "tomorrow", "snow"); check("rain is no snow, and the snow behind it is found", "snow is likely" in got[0] and "afternoon" in got[0] and "rain is likely" in got[1] and got[2].startswith("No, no snow in sight"), got)
    got = [say(forecast(now=dict(weather_code=c)), "", a) for c, a in ((61, "umbrella"), (73, "snow"), (61, "snow"), (55, "rain"), (95, "rain"))]
    check("what falls right now goes first", got[:2] == ["Yes, take one: it is raining in Rome right now.", "Yes, it is snowing in Rome right now."] and got[2].startswith("No, no snow") and "drizzling" in got[3] and "stormy" in got[4], got)
    got = [say(forecast(now=dict(temperature_2m=10.0, apparent_temperature=x)), "now") for x in (6.0, 6.1, 14.0, 13.9)]; check("what it feels like is told from four degrees on", ["feels" in g for g in got] == [True, False, True, False], got)
    got = say(forecast(warm=lambda h: 19 if h.hour == 15 else 8 if h.hour == 23 else 10, chance=lambda h: 90 if h.hour == 16 else 0, code=61), "today"), say(forecast(warm=lambda h: 4 if h.hour == 23 else 10 if h.hour > 11 else 30), "today")
    check("later today: warmer with rain, colder and dry, and no word of this morning's heat", got == ("It is 10 degrees and partly cloudy in Rome. It gets up to 19 degrees later, with rain likely around 4 pm.", "It is 10 degrees and partly cloudy in Rome. It goes down to 4 degrees later and stays dry."), got)
    got = [say(forecast(feels=x), "tomorrow", "coat").split(".")[0] for x in (6.9, 7.0, 15.9, 16.0)]; check("where a warm coat, a light one and none begin", got == ["Yes, a warm one", "Yes, a light one", "Yes, a light one", "No, you will be fine without"], got)
    gray = say(forecast(code=lambda h: 61 if h.hour % 2 else 63, chance=0), "tomorrow"); check("a day of nothing but rain codes, and yet no rain, is gray", ", gray and dry" in gray, gray)
    night = say(forecast(code=lambda h: 3 if 7 <= h.hour < 22 else 0), "tomorrow"); check("the sky is told as it is by day", ", cloudy and dry" in night, night)
    far = refused(say, forecast(), "2027-01-06"); check("the fifteenth day is refused, the fourteenth is told", far[0] and say(forecast(), "2027-01-05"), far)
    a, b = say(forecast(chance=lambda h: 90 if h.day != 25 else 0, code=73), "next 6 days"), say(forecast(chance=lambda h: 90 if h.day in (24, 26) else 0, code=lambda h: 73 if h.day == 26 else 61), "next 6 days")
    check("a week in a sentence: nearly every day, or on which", "Snow is likely nearly every day." in a and "Rain is likely on Thursday and Saturday." in b and "No day with much rain." in say(forecast(), "next 6 days"), (a, b))
    got = [weather.listed(x) for x in (["a"], ["a", "b"], ["a", "b", "c"])]; check("days are listed as people do", got == ["a", "a and b", "a, b and c"], got)


def elsewhere():
    """The town's own clock counts, not his. The sun there, too."""
    where = {"Auckland": 46800, "Kathmandu": 20700, "Adelaide": 37800, "Honolulu": -36000, "St John's": -12600}; moment(2026, 12, 31, 11, 30); got = {}
    for name, shift in where.items():
        local = clock.at + dt.timedelta(seconds=shift); sky = weather.Sky(forecast(shift, chance=lambda h: 90 if h == local.replace(minute=0) + 2 * H else 0, code=61), ROME, UNIT)
        at = (local + 2 * H).hour; got[name] = sky.now() == local, sky.say("the next 2 days", "rain").count("today") == ((local + 2 * H).date() == local.date()), f"{at % 12 or 12} {'am' if at < 12 else 'pm'}" in sky.say("today", "rain") or (local + 2 * H).date() != local.date()
    check("rain in two hours is in two hours there, whatever the time is here", all(all(x) for x in got.values()), got)
    got = say(forecast(46800, warm=lambda h: 25 if h.date() == dt.date(2027, 1, 1) else 1), "today"); check("New Year's Day has begun in Auckland while it is still December here", "up to 25 degrees" in got, got)
    south = forecast(39600, warm=lambda h: 31 if 10 < h.hour < 20 else 22, rise="T05:46", down="T20:07"); got = say(south, "tomorrow", "sunrise"), say(south, "tomorrow", "sunset", noon=False), say(south, "tomorrow", "coat")
    check("December in Sydney: sun until eight, and no coat", got[0] == "The sun rises at 5:46 am tomorrow in Rome." and "sets at 20:07 tomorrow" in got[1] and got[2].startswith("No, you will be fine without"), got)
    exact = [say(forecast(rise="T12:00", down="T13:00"), "tomorrow", a) for a in ("sunrise", "sunset")]; check("a sun that rises at noon", "at 12 pm " in exact[0] and "at 1 pm " in exact[1], exact)
    moment(2026, 6, 21, 12, 0); polar = forecast(); polar["daily"] = dict(sunrise=[f"2026-06-{21 + n}T00:00" for n in range(9)], sunset=[f"2026-06-{22 + n:02}T00:00" for n in range(9)])
    dark = forecast(rise="T00:00", down="T00:00"); got = [refused(say, g, d, a) for g in (polar, dark) for a in ("sunrise", "sunset") for d in ("today", "tomorrow")]
    check("midnight sun and polar night: no time is made up", all(g[0] and "does not rise and set" in g[1] for g in got), got); check("the rest is told there as everywhere", "10 degrees" in say(polar, "today") and "10 degrees" in say(dark, "tomorrow"))


# ---- the service, and his town -------------------------------------------------------
def fresh(answers, kept=ROME):
    """answers: what the service sends, for a forecast or by the name that is asked for."""
    asked = []; h = Fake(data=Path(tempfile.mkdtemp(dir=TOP)), said="", asked="", log=lambda *a, **k: None, approve=lambda *a: False, terppilot=Fake(report="", goal="")); w = weather.Weather(h); w.asked = asked
    w.get = lambda url, **what: asked.append(what) or (answers.get(what["name"].casefold(), {}) if "name" in what else answers["sky"])
    if kept: w.keep(town=kept)
    return w


def tell(w, text):
    w.host.said, step = text, w.quick(reflex.plain(text), None)
    return None if step is None else w.serve(step, None)


def broken():
    moment(2026, 12, 23, 12, 10); shapes = {"nothing": {}, "a list": [], "null": None, "words": "x", "an error": dict(error=True, reason="x")}
    for part in ("hourly", "current", "daily", "utc_offset_seconds"):
        shapes["no " + part] = {k: v for k, v in forecast().items() if k != part}; part == "utc_offset_seconds" or shapes.update({part + " is null": dict(forecast(), **{part: None})})
    for part, names in (("hourly", ("time", "temperature_2m", "apparent_temperature", "precipitation_probability", "weather_code", "wind_speed_10m")), ("current", ("temperature_2m", "apparent_temperature", "weather_code", "wind_speed_10m")), ("daily", ("sunrise", "sunset"))):
        for name in names: got = forecast(); del got[part][name]; shapes[f"no {part} {name}"] = got
    got = forecast(); got["hourly"]["time"][5] = "soon"; shapes["an hour that is none"] = got; wrong = []
    for name, got in shapes.items():
        w = fresh(dict(sky=got)); a, b = refused(w.serve, dict(do="weather"), None), refused(tell, w, "What's the weather?", kind=pilot.Unsure)
        if not (a[0] and "cannot read" in a[1] and b[0]) or w.skies or w.credit: wrong.append((name, a, b, w.skies))
    check(f"{len(shapes)} answers that are none: said in plain words, not kept, and his own words go to the brain", not wrong, wrong[:2])
    short = forecast(); short["hourly"]["wind_speed_10m"] = short["hourly"]["wind_speed_10m"][:40]; w = fresh(dict(sky=short)); check("a row that ends early: what is whole is told, the rest is not made up", "10 degrees" in tell(w, "What's the weather tomorrow?") and refused(tell, w, "What's the weather on Saturday?", kind=pilot.Unsure)[0])
    w = fresh(dict(sky=forecast())); tell(w, "What's the weather?"); clock.at += dt.timedelta(minutes=14); tell(w, "Will it rain tomorrow?"); one = len(w.asked); clock.at += dt.timedelta(minutes=2); tell(w, "Will it rain tomorrow?"); check("a forecast is good for a quarter of an hour", (one, len(w.asked)) == (1, 2), (one, len(w.asked)))


def town(name, part="Lazio", country="Italy", code="IT", people=1000, lat=1.234567, kind="PPL", **more): return dict(name=name, admin1=part, country=country, country_code=code, population=people, latitude=lat, longitude=-lat, feature_code=kind, **more)


def towns():
    us = lambda name, part, people, lat=2.0: town(name, part, "United States", "US", people, lat); book = {
        "paris": [town("Paris", "Ile-de-France", "France", "FR", 2138551, 48.853), us("Paris", "Texas", 24839, 33.66)], "springfield": [us("Springfield", "Missouri", 169176, 37.21), us("Springfield", "Massachusetts", 155929, 42.1), us("Springfield", "Illinois", 114394, 39.8)],
        "san jose": [us("San Jose", "California", 1026908, 37.34), town("San José", "San José", "Costa Rica", "CR", 335007, 9.93)], "nowhere": [town("Nowhere", None, None, None, None)], "munchen": [town("Munich", "Bavaria", "Germany", "DE", 1260391, 48.14)], "perth": [town("Perth", "Scotland", "United Kingdom", "GB", 47180, 56.4), town("Perth", "Western Australia", "Australia", "AU", 2141834, -31.95)],
        "singapore": [town("Singapore", None, "Singapore", "SG", 3547809, 1.29, "PPLC"), town("Singapore", None, "Singapore", "SG", 1, 1.3, "PCLI")], "chad": [town("Chad", None, "Chad", "TD", 9000000, 15, "PCLI")], "java": [town("Java", "X", "Georgia", "GE", 1500), town("Java", "Y", "Indonesia", "ID", 150000000, -7, "ISL")],
        "los angeles": [us("Los Angeles", "California", 3820914, 34.05)], "washington": [us("Washington", "District of Columbia", 689545, 38.9)], "10115": [town("Berlin", "Berlin", "Germany", "DE", 3426354, 52.52)], "great": [town("Greater Noida", "UP", "India", "IN", 700000)], "airport": [town("Airport", kind="AIRP")]}
    w = fresh({k: dict(results=v) for k, v in book.items()}); find = lambda name: (lambda x: (x["full"], x["lat"], x["rare"]))(w.find(name)); wrong = []
    for name, want in {"Paris": ("Paris, France", 48.85, False), "Paris, Texas": ("Paris, Texas", 33.66, True), "paris texas": ("Paris, Texas", 33.66, True), "Paris, USA": ("Paris, Texas", 33.66, True), "Springfield": ("Springfield, Missouri", 37.21, True), "springfield illinois": ("Springfield, Illinois", 39.8, True), "San José": None, "san jose": ("San Jose, California", 37.34, False),
                       "Nowhere": ("Nowhere", 1.23, True), "munchen": ("Munich, Germany", 48.14, False), "Perth": ("Perth, Western Australia", -31.95, False), "Perth, UK": ("Perth, Scotland", 56.4, True), "Singapore": ("Singapore", 1.29, False), "LA": ("Los Angeles, California", 34.05, False), "D.C.": ("Washington, District of Columbia", 38.9, False), "10115": ("Berlin, Germany", 52.52, False)}.items():
        got = refused(find, name)[1]; wrong += [(name, got)] * (want is not None and got != want)
    check("which town is meant, by its size, by what stands behind it, and by its other names", not wrong, wrong)
    got = {n: refused(w.find, n) for n in ("Chad", "Java", "Texas", "Great", "Airport", "Paris, Mars", "Qwxyz", "")}; check("a country, an island, a state, an airport, and what only begins like it, are no towns", all(g[0] for g in got.values()) and "country" in got["Chad"][1] and "island" in got["Java"][1] and "state" in got["Texas"][1], got)
    n = len(w.asked); w.find("PARIS"), w.find("paris"); check("the same town is not asked for twice", len(w.asked) == n, w.asked[n:]); check("and what stands behind a comma never goes out", not any("," in a["name"] or "mars" in a["name"].casefold() for a in w.asked), w.asked)
    moment(2026, 12, 23, 12, 10); w = fresh({"sky": forecast(), "perth": dict(results=book["perth"]), "paris": dict(results=book["paris"])}); first = tell(w, "Will it rain in Perth tomorrow?"); clock.at += dt.timedelta(seconds=44); more = tell(w, "and on Friday?"); then = tell(w, "what about in Paris?"); clock.at += dt.timedelta(seconds=46); late = w.quick("and tomorrow", None)
    check("and on Friday? is still about rain in Perth, and then in Paris, for three quarters of a minute", "Perth tomorrow" in first and more == "No, it should stay dry in Perth on Friday." and then == "No, it should stay dry in Paris on Friday." and late is None, (first, more, then, late))
    w = fresh({"sky": forecast(), "paris": dict(results=book["paris"])}, None); tell(w, "Will it snow tomorrow?"); clock.at += dt.timedelta(seconds=91); check("a town said a minute and a half after it asked is no answer to that", w.quick("paris", None) is None); tell(w, "Will it snow tomorrow?"); got = tell(w, "I live in Paris"); check("before that it is, and it is kept", got == "No, no snow in sight in Paris, France tomorrow." and w.town() == "Paris, France", got)


def questions():
    asks = [("what's the weather", ""), ("how's the weather", ""), ("will it rain", "rain"), ("is it going to rain", "rain"), ("do i need an umbrella", "umbrella"), ("should i take my umbrella", "umbrella"), ("will it snow", "snow"), ("do i need a warm jacket", "coat"), ("should i wear a coat", "coat"), ("how cold will it be", "warm"), ("how hot is it going to get", "warm"), ("what's the temperature", "warm"), ("how windy will it be", "wind"), ("when is sunset", "sunset"), ("what time is sunrise", "sunrise"), ("will it be sunny", "")]
    days = ["today", "tomorrow", "tonight", "this afternoon", "tomorrow morning", "on friday", "next monday", "on sunday evening", "this weekend", "next week", "the next three days"]; places = ["", "rome", "são paulo", "new york", "zürich", "東京", "the hague", "frankfurt am main", "newport news", "90210"]
    w, wrong, n = fresh({}), [], 0
    for ask, about in asks:
        for day in days:
            for place in places:
                for text in {f"{ask} {day}" + (f" in {place}" if place else ""), ask + (f" in {place}" if place else "") + f" {day}"}:
                    n += 1; got = w.quick(text, None) or {}
                    if (got.get("about", ""), got.get("place", ""), got.get("day", "")) != (about, place, day): wrong.append((text, got))
    check(f"{n} questions: what about, where and when, in either order", not wrong, wrong[:4])
    left = [t for ask, _ in asks for tail in ("in my game", "in this photo", "and open youtube", "in london and paris", "today or tomorrow", "at 5 pm", "yesterday", "in it", "if i go out", "on mars tomorrow please delete it") if (t := f"{ask} {tail}") and w.quick(t, None)]; check("with a word more than it knows, it is left to the brain", not left, left[:5])


# ---- the music --------------------------------------------------------------------------
def wishes():
    who = "adele|daft punk|the beatles|björk|simon and garfunkel|jay z|sigur rós|宇多田ヒカル|blink 182|ac dc|motörhead|queen".split("|"); on = {"": "", " on spotify": "spotify", " on youtube": "youtube", " on you tube": "youtube", " on youtube music": "youtube music", " in the spotify app": "spotify", " en spotify": "spotify"}
    n, wrong = 0, []
    for a in who:
        for tail, where in on.items():
            for text, what, some in ((f"play something by {a}", a, True), (f"play a song by {a}", a, False), (f"play some music by {a}", a, True), (f"put on some songs by {a}", a, True), (f"play music from {a}", a, False), (f"play hello by {a}", f"hello by {a}", False), (f"play the album blue by {a}", f"the album blue by {a}", False)):
                n += 1; got = tunes.wish(text + tail) or {}
                if (got.get("what"), got.get("on", ""), got.get("some", False)) != (what, where, some): wrong.append((text + tail, got))
            if where:
                got = tunes.wish(f"play {a}{tail}"); n += 1; wrong += [(a, tail, got)] * (got != dict(what=a, on=where))
    check(f"{n} ways to ask: who, where, and one song or many", not wrong, wrong[:4])
    kinds = "jazz|lo fi|hip hop|techno|bossa nova|k pop|classic rock|smooth jazz|deep house|heavy metal|mozart|drum and bass".split("|"); wrong = [(t, g) for k in kinds for t, want in ((f"play {k}", k), (f"play some {k}", k), (f"put some {k} on", k), (f"throw on some good {k}", k), (f"play a bit of {k}", k), (f"play {k} radio", f"{k} radio"), (f"play {k} for studying", f"{k} for studying")) if (g := tunes.wish(t) or {}).get("what") != want]
    check("kinds of music need no player to be named", not wrong, wrong[:4])
    same = [tunes.wish(t) for t in ("play some r b", "play r n b", "play some r&b on spotify")]; check("R&B, however it was written down", [s and s["what"] for s in same] == ["r&b", "r&b", "r&b"], same)
    left = [t for a in ("chess", "the last video", "my voice message", "a game", "it", "some poker with friends", "this", "the next episode", "the recording") for t in (f"play {a}", f"play {a} on spotify") if tunes.wish(t)] + [t for t in ("play", "", "play on spotify", "play the", "play hello", "put on my shoes", "play " + "very " * 12 + "loud music", "pause", "play\0", "display some jazz") if tunes.wish(t)]; check("what is no music, or not surely, is left alone", not left, left)
    ok = tunes.like("Blue in Green", "blue in green - Miles Davis") and tunes.like("A B", "a") and not tunes.like("Blue", "Bluebird") and not tunes.like("Bluebird", "Blue") and not tunes.like("", "x") and not tunes.like(None, None) and not tunes.like("one two", "one three"); check("the same song by another name: whole words only", ok)


def row(role, label, value="", at=(500, 0, 600, 20), **more): return dict(dict(role=role, label=label, value=value, at=at, enabled=True), **more)


class Page:
    def __init__(self, body, url=""): self.body, self.url, self.at, self.tabs, self.turned = body, url, dict(window_id=5), [1], 0
    def steady(self): return self
    def wheel(self, way): self.turned += 1


def maker():
    """The part of the program that plays, with nothing real behind it."""
    did, now = [], {}; note = []; undo.note = lambda host, kind, text, back, *a, **k: note.append(back)
    tunes.pc.playing = lambda: dict(now); tunes.pc.media = lambda act: did.append(act) or now.update(playing=act == "play")
    h = Fake(asked="", log=lambda *a, **k: None, approve=lambda what, *a: did.append(what) or True, desktop=Fake(windows=lambda: [], has=lambda n: False), terppilot=Fake(check=lambda: None, halted=False, spoken="", carries=lambda *a: False, past=Fake(last=1)))
    return tunes.Tunes(h), did, now, note


def pages_():
    t, *_ = maker(); T = lambda label, role="Hyperlink": t.title(row(role, label))
    got = [T("So What 9 minutes, 22 seconds"), T("Mix 1 hour, 2 minutes, 3 seconds"), T("Live · 1:02:03"), T("99 Problems"), T("  Two   spaces  "), T("Play Blue in Green by Miles Davis", "Button"), T("Kind of Blue abspielen", "Button"), T("Écouter La Mer", "Button")]
    check("a title without its length or the word on its button", got == ["So What", "Mix", "Live", "99 Problems", "Two spaces", "Blue in Green by Miles Davis", "Kind of Blue", "La Mer"], got)
    yt = "https://www.youtube.com/"; v = lambda n, label, y, kind="watch?v=": row("Hyperlink", label, yt + kind + f"vid{n:05}", (300, y, 700, y + 90))
    body = [v(1, "Advert", 100), row("Text", "Sponsored", at=(300, 100, 360, 190)), v(2, "", 400), v(2, "Jazz one 3 minutes", 400), v(3, "Short", 600, "shorts/"), v(4, "Jazz two 4 minutes", 800), row("Hyperlink", "About", yt + "about", (300, 900, 400, 920)), row("Button", "Play all", at=(300, 950, 400, 970))]
    p = Page(body, yt + "results?search_query=jazz"); got = [t.title(r) for r in t.songs(p, "youtube")]; check("YouTube: no advert, no short, each video once and by its name", got == ["Jazz one", "Jazz two"], got)
    got = [(lambda r: r and t.title(r))(t.first(p, "youtube", had, 0)) for had in ([], ["Jazz one"], ["Jazz two"], ["Jazz one", "Jazz two"])]; check("something else is the next he has not had, and nothing when he had them all", got == ["Jazz one", "Jazz two", "Jazz one", None], got)
    sp = [row("Button", "Play My Library Mix", at=(20, 200, 60, 240)), row("Hyperlink", "All", "https://open.spotify.com/search/jazz", (400, 60, 440, 80)), row("Hyperlink", "Playlists", "https://open.spotify.com/search/jazz/playlists", (450, 60, 520, 80)), row("Button", "Play Jazz Classics", at=(420, 200, 460, 240)), row("Button", "Play Gray One", at=(420, 300, 460, 340), enabled=False), row("Button", "Play", at=(420, 400, 460, 440)), row("Button", "Pause", at=(420, 400, 460, 440)), row("Button", "Coffee Jazz abspielen", at=(420, 500, 460, 540)), row("Text", "Play Jazz Text")]
    got = [t.title(r) for r in t.songs(Page(sp), "spotify")]; check("Spotify: what can be started, and nothing from his own library beside it", got == ["Jazz Classics", "Coffee Jazz"], got)
    check("without the row of filters nothing is taken for his library", "My Library Mix" in [t.title(r) for r in t.songs(Page([r for r in sp if r["role"] != "Hyperlink"]), "spotify")])
    t, did, now, note = maker(); p.sounding = lambda: False; p.tap = lambda *at: did.append(at); p.at["window_id"] = tunes.pages.u.GetDesktopWindow(); t.host.terppilot.aim = lambda r, page: (r["at"][0], r["at"][1]); t.plays = lambda *a: now.update(title="Jazz", playing=True) or True; went = []
    play = lambda had: t.start("youtube", lambda address: went.append(address) or p, "r&b / soul", False, had, Fake(last=(5, 1), up=None)); play([]); one = t.last.had, t.where; play(t.last.had); two = t.last.had, t.where; t.first = lambda *a: None; none = refused(play, t.last.had, kind=tunes.Miss)
    check("one after the other is pressed, named and remembered, and his words survive the address", (one, two) == ((["Jazz one"], "Jazz one on YouTube"), (["Jazz one", "Jazz two"], "Jazz two on YouTube")) and did == [(300, 400), "pause", (300, 800)] and went[0].endswith("search_query=r%26b%20%2F%20soul") and none[0] and "nothing else for" in none[1] and len(note) == 2, (one, two, did, went, none))
    names = {"spotify": ("Spotify", "Spotify - Web Player: Music for everyone", "Blue | Spotify", "Jazz | Spotify Playlist"), "youtube": ("YouTube", "(3) Cats - YouTube", "Cats - YouTube"), "youtube music": ("YouTube Music", "Blue - YouTube Music")}
    got = {label: [k for k, p in tunes.PLACES.items() if p.tab.search(label)] for k in names for label in names[k]}; none = [x for x in ("How Spotify pays artists", "YouTube Music review - The News", "Why YouTube", "Notes") if any(p.tab.search(x) for p in tunes.PLACES.values())]
    check("a tab belongs to one player, and an article about it to none", all(got[label] == [k] for k in names for label in names[k]) and not none, (got, none))


def tabs():
    t, *_ = maker(); T = lambda n, label, loud=False: dict(id=n, label=label, selected=False, el=Fake(CachedName="loud" if loud else "")); had, real = (tunes.pages.tabs, tunes.pages.makes_sound), t.browsers
    t.browsers = lambda: [dict(window_id=1), dict(window_id=2)]; tunes.pages.makes_sound = lambda tab: tab.CachedName == "loud"; there = {1: [T(1, "Mail"), T(2, "Cats - YouTube"), T(3, "Song - YouTube Music")], 2: [T(4, "YouTube"), T(5, "Dogs - YouTube", True)]}; tunes.pages.tabs = lambda w: there[w]
    try:
        pick = lambda name: (lambda f: f and (f[0]["window_id"], f[1]["id"]))(t.tab(name)); one = pick("youtube"), pick("youtube music"), pick("spotify"); there[2][1]["el"].CachedName = ""; two = pick("youtube"); t.last = Fake(on="youtube", tab=(2, 4)); three = pick("youtube"), pick("youtube music")
        t.last = Fake(on="youtube", tab=(1, 1)); four = pick("youtube"); t.last = Fake(on="youtube", tab=(1, 99)); five = pick("youtube")
    finally: tunes.pages.tabs, tunes.pages.makes_sound = had
    check("the tab: one that sounds, else the first, but before both the one it played in", (one, two, three, four, five) == (((2, 5), (1, 3), None), (1, 2), ((2, 4), (1, 3)), (1, 1), (1, 2)), (one, two, three, four, five))
    t, *_ = maker(); t.tab = lambda name: name in open_ and (1, 2); order = lambda on: [n for n, _ in t.places(on, None)]; out = []
    for open_, app, on in (((), False, ""), (("youtube music",), False, ""), (("spotify", "youtube"), True, ""), ((), True, "spotify"), ((), False, "youtube music"), ((), True, "youtube")):
        t.host.desktop.windows = lambda app=app: [dict(window_id=9, app_name="Spotify.exe")] * app; out.append(order(on))
    check("where: what is open, Spotify first and YouTube last, and only what he named", out == [["youtube"], ["youtube music", "youtube"], ["spotify", "spotify", "youtube"], ["spotify", "spotify"], ["youtube music"], ["youtube"]], out)


def serving():
    real, lit = tunes.Spot, tunes.native.lit; backs = []; tunes.Spot = lambda desk, quit: Fake(back=lambda: backs.append(1), tabs={}); tunes.native.lit = contextlib.nullcontext
    try:
        t, did, now, note = maker(); tried, empty = [], {"spotify"}; t.places = lambda on, spot: [(n, None) for n in ([on] if on else ["spotify", "youtube"])]
        def start(name, get, what, some, had, spot):
            tried.append((name, what, some, list(had)))
            if name in empty: raise tunes.Miss(f"{name} has nothing")
            t.last, t.where = Fake(what=what, on=name, some=some, had=[*had, f"song {len(had)}"], at=time.time(), job=1, song="song", name="song"), "song"
        t.start = start; go = lambda **s: refused(t.serve, dict(do="play", **s), None, kind=tunes.Trouble)
        go(what="jazz", some=True); check("where one player has nothing, the next is tried", [x[0] for x in tried] == ["spotify", "youtube"] and t.last.on == "youtube", tried); tried.clear()
        go(other=True); go(other=True); check("something else: the same wish, the same player, and all he had is left out", tried == [("youtube", "jazz", True, ["song 0"]), ("youtube", "jazz", True, ["song 0", "song 1"])], tried); tried.clear()
        got = go(what="blues", on="Spotify"); check("what he names is the only one tried, and he hears why it failed", got[0] and "spotify has nothing" in got[1] and [x[0] for x in tried] == ["spotify"], (got, tried)); tried.clear()
        now.update(title="song", playing=False); did.clear(); go(what=""); check("play music: what he stopped goes on, with nothing searched", did == ["play"] and not tried and now["playing"], (did, tried))
        now.update(title="another", playing=False); did.clear(); go(what=""); check("but not what somebody else had stopped: then it is his last wish again", tried and tried[0][1:3] == ("jazz", True) and "play" not in did, (tried, did)); tried.clear()
        t.last = None; go(what="", on="tidal"); check("with nothing before it: music, and an unknown player is none", tried[0][:3] == ("spotify", "music", True) and len(tried) == 2, tried); tried.clear()
        go(what="  a \n b " + "x" * 300); check("a long wish is cut and made one line", len(tried[0][1]) == 120 and tried[0][1].startswith("a b x"), tried[0][1]); check("every time he is brought back to where he was", len(backs) == 7, len(backs))
        now.update(title="song", playing=False); tried.clear(); did.clear(); go(what="", on="spotify"); check("play music on Spotify leaves the paused YouTube song alone", tried == [("spotify", "music", True, [])] and not did and not now["playing"], (tried, did))
        t.host.terppilot.carries = lambda *a: True; t.host.approve = lambda what, *a: did.append(what) or False; tried.clear(); did.clear(); got = refused(t.serve, dict(do="play", what="secret words", on="youtube"), None, kind=tunes.No); check("words he never said are looked for only with his yes", got[0] and not tried and did == ['Look for "secret words" on YouTube'], (got, tried, did))
        now.update(title="song", playing=True); did.clear(); t.end("song"); a = list(did); b = refused(t.end, "song", kind=undo.Gone); now.update(title="other", playing=True); c = refused(t.end, "song", kind=undo.Left); check("undo stops that song, once, and never another", a == ["pause"] == did and b[0] and c[0], (did, b, c))
    finally: tunes.Spot, tunes.native.lit = real, lit


try:
    for part in (spans, told, edges, elsewhere, broken, towns, questions, wishes, pages_, tabs, serving):
        try: part()
        except Exception as e:
            import traceback; traceback.print_exc(); check(part.__name__, False, repr(e))
finally: shutil.rmtree(TOP, True)
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))

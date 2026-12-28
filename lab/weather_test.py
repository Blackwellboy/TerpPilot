"""The weather and today's date. No model, no microphone, and a stand-in for the weather service on this PC.

    python lab/weather_test.py          what he may say, what is told, what goes out, and what is kept
    python lab/weather_test.py pictures     only which thinker gets a picture and which answers can be drawn
    python lab/weather_test.py research     only web capability, progress, failure and Stop with stand-in models
    python lab/weather_test.py live     asks the real service about London twenty times, and says how long that took and how often it did not answer
"""
import datetime, json, statistics, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
from urllib.parse import parse_qs, urlsplit
LAB = Path(__file__).resolve().parent
SRC = LAB.parent / "src" if (LAB.parent / "src").is_dir() else LAB.parent; sys.path[:0] = [str(SRC), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
import app, host as hosts, pilot, parts, privacy, reflex, tongue, weather
good = bad = 0
REAL = weather.FORECAST, weather.TOWNS
HOME = Path(tempfile.mkdtemp(prefix="weather-test-"))


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


# ---- the service, on this PC -------------------------------------------------
NOON = datetime.datetime(2026, 12, 23, 12, 10)          # a Wednesday
place = lambda name, part, country, code, people, lat, lon, kind="PPL": dict(name=name, admin1=part, country=country, country_code=code, population=people, latitude=lat, longitude=lon, feature_code=kind)
PLACES = [place("London", "England", "United Kingdom", "GB", 8961989, 51.50853, -0.12574, "PPLC"), place("London", "Ontario", "Canada", "CA", 422324, 42.98339, -81.23304), place("Paris", "Ile-de-France", "France", "FR", 2138551, 48.85341, 2.3488, "PPLC"),
          place("Bathinda", "Punjab", "India", "IN", 285788, 30.2, 74.9), place("Bath", "England", "United Kingdom", "GB", 101557, 51.38, -2.36), place("Rio Branco", "Acre", "Brazil", "BR", 419452, -9.97, -67.8), place("Rio de Janeiro", "Rio de Janeiro", "Brazil", "BR", 6747815, -22.9, -43.2),
          place("Bali", "West Bengal", "India", "IN", 296973, 22.6, 88.3), place("Bali", "Bali", "Indonesia", "ID", 4225384, -8.5, 115.0, "ISL"), place("Florida", "Florida", "Uruguay", "UY", 36471, -34.1, -56.2),
          place("Oslo", "Oslo", "Norway", "NO", 580000, 59.91273, 10.74609, "PPLC"), place("New York", "New York", "United States", "US", 8804190, 40.71427, -74.00597), place("Spain", None, "Spain", "ES", 46723749, 40.0, -4.0, "PCLI")]
asked, mode, gate = [], dict(how="well"), threading.Event()


def came():
    """The question that nobody waited for is with the service, once; only now is it let go. One that came in later would count as asked by the test after this one."""
    end = time.monotonic() + 20
    while not asked and time.monotonic() < end: time.sleep(.01)
    gate.set(); return len(asked) == 1


def forecast():
    """Dry and mild today, rain on Thursday afternoon, snow on Saturday."""
    hours = [NOON.replace(hour=0, minute=0) + datetime.timedelta(hours=n) for n in range(24 * 14)]
    kind = lambda t: (70, 61) if t.day == 24 and 13 <= t.hour < 17 else (80, 73) if t.day == 26 else (5, 2)
    warm = [10 - t.day % 23 + (4 if 11 <= t.hour < 17 else 0) for t in hours]
    days = sorted({t.date().isoformat() for t in hours})
    return dict(utc_offset_seconds=0, current=dict(time=NOON.isoformat()[:16], temperature_2m=12.2, apparent_temperature=6.0, weather_code=2, wind_speed_10m=20.0),
                hourly=dict(time=[t.isoformat()[:16] for t in hours], temperature_2m=warm, apparent_temperature=[None if t.day == 30 else w - 3 for t, w in zip(hours, warm)], precipitation_probability=[kind(t)[0] for t in hours],
                            weather_code=[kind(t)[1] for t in hours], wind_speed_10m=[30.0] * len(hours)), daily=dict(sunrise=[d + "T08:05" for d in days], sunset=[d + "T15:54" for d in days]))


class Service(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path); q = {k: v[0] for k, v in parse_qs(url.query).items()}
        how = mode["how"]       # a delayed request must not inherit the next case
        asked.append(dict(path=url.path, q=q, agent=self.headers["User-Agent"]))
        if how == "hangs": gate.wait(30)
        if url.path == "/towns":
            body = dict(results=[p for p in PLACES if p["name"].casefold().startswith(q["name"].casefold())]) if how != "empty" else {}
        else:
            body = {} if how == "empty" else forecast()
        try:
            self.send_response(500 if how == "broken" else 200); self.end_headers()
            self.wfile.write(b"<html>sign in to this wifi</html>" if how == "wifi" else json.dumps(body).encode())
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            # Only the two deliberately stalled requests outlive their clients.
            if how != "hangs":
                raise

    def log_message(self, *a): pass


class Clock:
    """time, with the clock of the test."""
    at = (NOON - datetime.datetime(1970, 1, 1)).total_seconds()
    def time(self): return self.at
    def __getattr__(self, name): return getattr(time, name)


def fresh(kept=None, stays=False, yes=True, unit=dict(f=False, miles=False, noon=True)):
    home = Path(tempfile.mkdtemp(dir=HOME)); asked.clear(); mode["how"] = "well"
    if kept:
        (home / "weather.json").write_text(json.dumps(kept), "utf-8")
    h = Fake(data=home, said="", questions=[], models=[], terppilot=Fake(report="", goal=""), log=lambda *a, **k: None)
    h.approve = lambda what, item="": h.questions.append((what, item)) or yes
    h.brain = lambda role: h.models.append(role) or Fake(ask=lambda text: dict(final="En Londres: 12 grados."))
    weather.units, weather.parts.stays = lambda: unit, lambda *a: stays
    return weather.Weather(h)


LONDON = dict(town=dict(name="London", full="London, England", lat=51.51, lon=-0.13), knows=True, at=1.0)


def tell(w, text):
    w.host.said, w.host.terppilot.goal = text, text
    step = w.quick(reflex.plain(text), None)
    return None if step is None else w.serve(step, None)


# ---- what he may say -----------------------------------------------------------
SAID = [("What's the weather?", "", "", ""), ("What's the weather like today?", "today", "", ""), ("How's the weather outside?", "", "", ""), ("What's the weather tomorrow?", "tomorrow", "", ""), ("What will the weather be like on Friday?", "on friday", "", ""),
        ("Will it rain today?", "today", "", "rain"), ("Is it going to rain tomorrow?", "tomorrow", "", "rain"), ("Is it raining?", "now", "", "rain"), ("Will it rain this afternoon?", "this afternoon", "", "rain"), ("Do I need an umbrella?", "", "", "umbrella"),
        ("Should I take an umbrella tomorrow?", "tomorrow", "", "umbrella"), ("Do I need a coat tonight?", "tonight", "", "coat"), ("Should I wear a jacket today?", "today", "", "coat"), ("How cold is it outside?", "", "", "warm"), ("How warm will it be tomorrow?", "tomorrow", "", "warm"),
        ("What's the temperature outside?", "", "", "warm"), ("Will it snow this weekend?", "this weekend", "", "snow"), ("What's the weather this weekend?", "this weekend", "", ""), ("What's the forecast for the weekend?", "for the weekend", "", ""), ("What's the forecast for next week?", "for next week", "", ""),
        ("What's the weather in Paris?", "", "paris", ""), ("What's the weather in Paris tomorrow?", "tomorrow", "paris", ""), ("What's the weather tomorrow in New York?", "tomorrow", "new york", ""), ("Will it rain in Oslo on Saturday?", "on saturday", "oslo", "rain"), ("How cold is it in Oslo?", "", "oslo", "warm"),
        ("Is it windy in Oslo?", "", "oslo", "wind"), ("When is sunset?", "", "", "sunset"), ("What time is sunrise tomorrow?", "tomorrow", "", "sunrise"), ("Tell me the weather for tomorrow", "for tomorrow", "", ""), ("What's it like outside?", "", "", ""), ("Is it cold outside?", "", "", "warm"),
        ("Will it be sunny tomorrow?", "tomorrow", "", ""), ("Can you tell me the weather tonight?", "tonight", "", ""), ("What's the weather in London, Ontario?", "", "london ontario", "")]
NOT = ["What do you think about the weather up there?", "weather", "forecast", "temperature", "Open the weather app", "Search YouTube for weather", "How hot is it", "How hot is my graphics card?", "Is it ready tomorrow?", "What's the weather in the game?", "What's the temperature of the CPU?",
       "Write a poem about the rain", "What's the sales forecast for next week?", "Do I need a coat in this photo?", "Is it warm", "Why is the weather so bad?", "Will it rain when I get to work?", "What was the weather yesterday?", "Send Tom the weather for tomorrow", "Paris", "tomorrow", "What about tomorrow?"]


def words_():
    w = fresh(LONDON); worst = 0
    for text, day, town, about in SAID:
        at = time.perf_counter(); step = w.quick(reflex.plain(text), None); worst = max(worst, 1000 * (time.perf_counter() - at))
        check(text, step and (step.get("day", ""), step.get("place", ""), step.get("about", "")) == (day, town, about) and step["aloud"], step)
    check(f"understood within 50 ms each, the slowest of {len(SAID)}", worst < 50, worst); print(f"   the slowest took {worst:.2f} ms")
    for text in NOT:
        check(f"the brain's: {text}", w.quick(reflex.plain(text), None) is None, w.quick(reflex.plain(text), None))
    long = "is it " + "going to be " * 3000 + "x"; at = time.perf_counter(); w.quick(long, None)
    check("a very long text holds nothing up", time.perf_counter() - at < 1, time.perf_counter() - at)


def days():
    day = lambda text: weather.span(text, NOON)
    d = lambda n, h=0: datetime.datetime(2026, 12, n, h)
    for text, label, since, until in [("tomorrow", "tomorrow", d(24), d(25)), ("on friday", "Friday", d(25), d(26)), ("wednesday", "today", d(23, 12), d(24)), ("next friday", "Friday the 1st", datetime.datetime(2027, 1, 1), datetime.datetime(2027, 1, 2)), ("tonight", "tonight", d(23, 18), d(24, 6)),
                                      ("this weekend", "this weekend", d(26), d(28)), ("tomorrow morning", "tomorrow morning", d(24, 6), d(24, 12)), ("2026-12-26", "Saturday", d(26), d(27)), ("this evening", "this evening", d(23, 18), d(24)), ("next week", "next week", d(28), datetime.datetime(2027, 1, 4))]:
        got = day(text); check(f"{text} is {label}", got[:3] == (label, since, until), got)
    for text, n in (("for the next eight days", 8), ("next twelve days", 12), ("next 9 days", 9), ("next few days", 3)):
        got = day(text); check(f"{text}: as many as he said", got.label == f"the next {n} days" and got.until == d(23) + datetime.timedelta(days=n), got)
    for text in ("this morning", "2026-12-01", "someday", "2026-13-45"):
        try: check(f"no answer for {text}", False, day(text))
        except weather.Trouble as e: check(f"no answer for {text}", True); print("  ", e)


def told():
    w = fresh(LONDON)
    for text, wants in [("What's the weather?", "It is 12 degrees and partly cloudy in London, but it feels like 6 degrees."), ("Will it rain tomorrow?", "Yes, rain is likely in London tomorrow, in the afternoon."), ("Will it rain today?", "No, it should stay dry in London today."),
                        ("Do I need an umbrella tomorrow?", "Yes, take one: rain is likely in London tomorrow, in the afternoon."), ("Will it snow on Saturday?", "Yes, snow is likely in London on Saturday"), ("Will it snow tomorrow?", "No, no snow in sight in London tomorrow."), ("When is sunset?", "The sun sets at 3:54 pm today in London."),
                        ("What's the weather this weekend?", "Saturday 7 to 11 degrees, snow likely; Sunday 6 to 10 degrees, partly cloudy and dry."), ("Do I need a coat tomorrow?", "Yes, a warm one."), ("How windy is it tomorrow?", "Quite windy in London tomorrow, up to 30 kilometers an hour."),
                        ("What's the weather next Wednesday?", "On Wednesday the 30th in London: 3 to 7 degrees")]:
        got = tell(w, text); check(text, got and wants in got, got)
    got = forecast(); h = got["hourly"]; h["precipitation_probability"] = [80 if t[8:10] in ("24", "31") else 5 for t in h["time"]]; ten = [weather.Sky(got, LONDON["town"], dict(f=False, miles=False, noon=True)).say("next 10 days", x) for x in ("", "rain")]
    got["current"]["apparent_temperature"] = None; sky = weather.Sky(got, LONDON["town"], dict(f=False, miles=False, noon=True))
    check("no felt temperature: he still hears today's weather and whether to take a coat", "12 degrees and partly cloudy in London." in sky.say("today") and "Yes," in sky.say("today", "coat"))
    check("in ten days there are two Thursdays, and he hears which is which", all("Thursday and Thursday the 31st" in x for x in ten), ten)
    check("one forecast served them all", len(asked) == 1 and not w.host.models, asked)
    check("all that went out: a position to about a kilometer, and no word of his", set(asked[0]["q"]) == {"latitude", "longitude", "timezone", "forecast_days", "current", "hourly", "daily"} and asked[0]["q"]["latitude"] == "51.51" and asked[0]["agent"] == "TerpPilot", asked)
    check("and tomorrow?", "tomorrow" in (tell(w, "And tomorrow?") or "").casefold()); got = tell(w, "What about in Paris?"); check("what about in Paris?", got and "Tomorrow in Paris" in got, got)
    got = tell(w, "And in Oslo on Friday?"); check("and in Oslo on Friday? The town may come first", got and "On Friday in Oslo" in got, got)
    odd = [t for t in ("in Chrome", "in full screen", "in five minutes", "in Spanish", "for John", "for me") if w.quick(reflex.plain(t), None)]; check("what may be about something else goes to nobody", not odd, odd)
    w.noted("open youtube", dict(steps=[dict(do="go")])); check("after something else, 'tomorrow' is no weather any more", w.quick("tomorrow", None) is None)
    us = fresh(LONDON, unit=dict(f=True, miles=True, noon=False)); check("Fahrenheit, miles and 24 hours, as Windows is set", "54 degrees" in tell(us, "What's the weather?") and "19 miles" in tell(us, "How windy is it tomorrow?") and "15:54" in tell(us, "When is sunset?"))
    got = tell(us, "What's the temperature in degrees Celsius?"); check("Celsius when asked, then back to Fahrenheit", "12 degrees" in got and "54 degrees" in tell(us, "What's the weather?"), got)
    w = fresh(LONDON); got = tell(w, "What's the weather in Fahrenheit?"); check("Fahrenheit for this question and the next day", "54 degrees" in got and "48 to 55 degrees" in tell(w, "And tomorrow?") and len(asked) == 1, got)
    got = tell(fresh(LONDON), "What's the weather in London, Ontario?"); check("London, Ontario is not London, England, and it says so", "London, Ontario" in got and asked[-1]["q"]["latitude"] == "42.98", (got, asked))
    for said, full in (("Bath", "Bath, England"), ("Rio", "Rio de Janeiro, Brazil"), ("Bali", "island"), ("Florida", "state")):
        try: got = fresh().find(said)["full"]
        except weather.Trouble as e: got = str(e)
        check(f"{said}: not a namesake the service has as well", full in got, got)
    got = tell(fresh(LONDON), "What's the weather in London, Ontario?")
    check("only the name of the town went out", [a["q"]["name"] for a in asked if a["path"] == "/towns"] == ["london ontario", "london"], asked)


def town():
    w = fresh(); got = tell(w, "Do I need an umbrella tomorrow?")
    check("without a town it asks, and nothing goes out", got.startswith("Which town are you in?") and not asked, (got, asked))
    check("an order in between is no town", w.quick("open youtube", None) is None and w.quick("stop", None) is None and w.quick("yes", None) is None)
    talk = [t for t in ("Go back", "Louder", "New tab", "Whatever", "Good morning", "One second", "In five minutes", "I don't know", "Hello", "Who cares?", "None of your business", "I won't tell you", "How are you?", "Is that safe?", "Where are my files?", "Never mind", "Thank you", "Note to self", "Buy milk", "Shopping list, milk", "Read notes", "Pick up milk", "Get my notes", "Pay rent", "Dentist at eight", "Dentist 8 am") if w.quick(reflex.plain(t), None)]
    check("nor is anything else he may say then, so it is not sent out", not talk, talk)
    check("towns are", all(w.quick(reflex.plain(t), None) for t in ("Bath", "San Francisco", "I'm in New York", "near Oslo", "It's Portland, Maine")))
    got = tell(w, "I'm in London"); check("the answer is about what he asked", got == "Yes, take one: rain is likely in London, England tomorrow, in the afternoon.", got)
    check("kept on this PC, with nothing else in it", set(w.kept()["town"]) <= {"name", "full", "lat", "lon", "rare"} and w.town() == "London, England", w.kept())
    again = weather.Weather(w.host); got = tell(again, "What's the weather?"); check("never asked again, also after a restart", "London" in got and "Which" not in got, got)
    check("another town for one question changes nothing", "Paris" in tell(again, "What's the weather in Paris?") and again.town() == "London, England")
    tell(again, "Change my town to Oslo"); check("change my town to Oslo", again.town() == "Oslo, Norway", again.town())
    tell(again, "Forget my town"); check("forget my town", again.town() == "" and "Oslo" not in again.path.read_text("utf-8"))
    w = fresh(); tell(w, "When is sunset?"); tell(w, "Forget my town"); check("forgetting ends the question about his town", w.quick("london", None) is None and not asked)
    for text in ("", "{", "[]", '{"town": "London"}', '{"town": {"name": 1}, "at": "x"}'):
        again.path.write_text(text, "utf-8"); check(f"a damaged file ({text[:12]!r}) means that it asks again", "Which town" in tell(again, "What's the weather?"))
    w = fresh(LONDON); w.lately(5.0); check("what is older than what he wants forgotten stays", w.path.exists()); check("forgotten with the rest", w.lately(0.5) and not w.path.exists())
    w = fresh(LONDON); real, privacy_ok = Path.unlink, None
    try:
        Path.unlink = lambda self, **k: (_ for _ in ()).throw(PermissionError("held")); privacy_ok = w.lately(0) is False
    finally: Path.unlink = real
    check("a file that another program holds is not said to be gone", privacy_ok)


def outside():
    w = fresh(stays=True); got = tell(w, "What's the weather?"); check("all on this PC: he hears who is asked, before anything goes out", "Open-Meteo, a service outside this PC" in got and not asked, got)
    tell(w, "London"); check("his town was the answer to that, so there is no second question", asked and not w.host.questions and w.kept()["knows"], w.host.questions)
    w = fresh(stays=True, yes=False); got = tell(w, "What's the weather in Paris?"); check("with a no nothing goes out", got == "Okay, I asked nobody." and len(w.host.questions) == 1 and not asked, (got, asked))
    w = fresh(stays=True); tell(w, "What's the weather in Paris?"); tell(w, "What's the weather in Oslo?"); check("said once, not every time", len(w.host.questions) == 1, w.host.questions)
    w = fresh(dict(LONDON, knows=False), stays=True)
    try: got = w.sky(w.kept()["town"])
    except weather.Trouble as e: got = str(e)
    check("a town from before he had everything on this PC: his summary of the day asks nobody", "outside" in str(got) and not asked, got)
    tell(w, "What's the weather?"); check("and he is asked once", len(w.host.questions) == 1 and w.kept()["knows"] and w.sky(w.kept()["town"]).say("today"), w.host.questions)
    w = fresh(); tell(w, "What's the weather?"); tell(w, "London"); check("with a brain elsewhere he was not told, so that is not written down", not w.kept()["knows"], w.kept())
    w = fresh(LONDON, yes=False); w.host.said = "What does this page say?"
    got = w.serve(dict(do="weather", place="my password is tiger77"), None); check("a town he never named needs his yes, and is not sent without", got == "Okay, I asked nobody." and "tiger77" in str(w.host.questions) and not asked, (got, asked))
    w.serve(dict(do="weather", place="Paris, tiger77"), None); check("what stands behind the comma never goes out", "tiger77" not in json.dumps(asked), asked)
    for how in ("broken", "wifi", "empty"):
        w = fresh(LONDON); mode["how"] = how
        try: got = tell(w, "What's the weather?")
        except pilot.Unsure as e: got = e
        check(f"service {how}: the brain takes it, as before", isinstance(got, pilot.Unsure), got)
        n = len(asked)
        try: w.serve(dict(do="weather"), None); got = None
        except weather.Trouble as e: got = e
        check(f"service {how}: the planner hears it in plain words", got and "weather service" in str(got), got); how == "empty" or check("and it is not waited for twice", len(asked) == n, asked)
    w = fresh(LONDON); mode["how"], w.host.terppilot.check, start = "hangs", lambda: time.perf_counter() - start > .2 and (_ for _ in ()).throw(pilot.Halt()), time.perf_counter()
    try: got = tell(w, "What's the weather?")
    except pilot.Halt as e: got = e
    check("his stop does not wait for the service", isinstance(got, pilot.Halt) and time.perf_counter() - start < 1, (got, time.perf_counter() - start)); check("and it was asked", came(), asked)
    gate.clear(); w = fresh(LONDON); mode["how"], weather.WAIT, old, start = "hangs", .3, weather.WAIT, time.perf_counter()
    try: got = tell(w, "What's the weather?")
    except pilot.Unsure as e: got = e
    finally: weather.WAIT = old
    check("a service that hangs is given up in time", isinstance(got, pilot.Unsure) and time.perf_counter() - start < 1, (got, time.perf_counter() - start)); check("that one was asked as well", came(), asked); mode["how"] = "well"
    w = fresh(); tell(w, "What's the weather?"); check("no credit where nothing was looked up", not w.credit); tell(w, "London"); check("and one where it was", w.credit == w.BY)
    w = fresh(LONDON, yes=False); w.serve(dict(do="weather", place="k4 9x"), None); check("short bits of something need his yes as well", len(w.host.questions) == 1 and not asked, w.host.questions)
    for text in ("What's the weather in Spain?", "What's the weather in Minecraft?"):
        try: got = tell(fresh(LONDON), text)
        except pilot.Unsure as e: got = e
        check(f"{text} is the brain's", isinstance(got, pilot.Unsure), got)
    here = lambda **more: dict(parts.now(), addons=more)
    check("off in the settings: not there at all, so nothing can go out", "weather" in parts.addons(hosts.ADDONS, here()) and "weather" not in parts.addons(hosts.ADDONS, here(leave_out=["weather"])))
    here = lambda **more: dict(brain=dict(use="local", address="http://127.0.0.1:1234/v1", model="m"), thinker=dict(use="same", address="", model="m"), voice=dict(use="local"), addons=more); on, off = here(), here(leave_out=["weather"])
    check("'what leaves this PC?' names it while it is on, and only then", all("Open-Meteo.com" in say(on) and "Open-Meteo" not in say(off) for say in (privacy.leaves, parts.leaves)), [say(x) for say in (privacy.leaves, parts.leaves) for x in (on, off)])
    tongue.code, before = "es", tongue.code
    try: w = fresh(LONDON); check("told in his language", tell(w, "What's the weather?") == "En Londres: 12 grados.")
    finally: tongue.code = before


# ---- through the real thing ------------------------------------------------------
class Brain:
    long, name = 10 ** 9, "stand-in"
    def __init__(self, *steps): self.steps, self.asked = list(steps), []
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); on_text(json.dumps(self.steps.pop(0) if self.steps else dict(do="answer", say="from the brain")) + "\n"); return dict(final="", text="")
    def drop(self): pass
    def gone(self): return False


def real(said, w, *steps):
    brain = Brain(*steps); L = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), brain, lambda *a: False)
    window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe", blind=False)
    h, went = w.host, []; h.terppilot, h.said, h.addons, h.push, h.say = L, said, dict(weather=w), lambda **k: None, lambda *a, **k: None
    h.owner = lambda do: w if do == "weather" else None; h.quick = lambda text, win: hosts.Host.quick(h, text, win); h.private = lambda: None; h.draw = Fake(touch=lambda *a, **k: None, untouch=lambda: None); h.shell = lambda *a, **k: None
    L.host = h
    desk = Fake(describe=lambda w: "", current=lambda: window, go=lambda url, *a: went.append(url) or window, open=lambda a: went.append(a) or window, has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None)
    return L.run(said, window, 4, desk, []), brain, went


def path():
    r, brain, _ = real("What's the weather tomorrow?", fresh(LONDON)); check("a request: told, with no model", r["status"] == "done" and "Tomorrow in London" in r["say"] and r["calls"] == 0 and not brain.asked, r)
    check("the step says that it is to be told aloud", any(s.get("do") == "weather" and s.get("aloud") for s in r["steps"]), r["steps"])
    r, brain, _ = real("What do you think about the weather up there?", fresh(LONDON)); check("an opinion stays with the brain, and nobody else is asked", brain.asked and not asked, r)
    r, brain, _ = real("Should I cycle to work on Saturday?", fresh(LONDON), dict(do="weather", day="saturday"), dict(do="done")); check("the planner's own step is told as well", "On Saturday in London" in r["say"], r)
    w = fresh(LONDON); mode["how"] = "broken"; r, brain, _ = real("What's the weather?", w); check("service away: asked once, and then the request reaches the brain", brain.asked and len(asked) == 1, (r, asked))
    r, brain, went = real("Open YouTube and what's the weather", fresh(LONDON)); check("something else first: the brain gets the rest, and nothing is done twice", len(went) == 1 and brain.asked, (r, went))
    r, brain, _ = real("What's the weather and open YouTube", fresh(LONDON)); check("with more in it than the weather, all of it is the brain's, as before", brain.asked and not asked, r)


def thinking():
    for needs in ("nothing", "window", "picture", "web"):
        s = app.Session.__new__(app.Session); heard = []
        brain = Fake(runs=dict(use="chatgpt"), gone=lambda: False, ask=lambda text, flow=None, picture=None: heard.append(text) or dict(final="Fine.", search="completed"))
        s.search_setup = lambda: dict(brain=brain.runs)
        s.push, s.speak = lambda **k: None, lambda *a: None
        s.searcher, s.thinker, s.pictures, s.mode, s.alone = (brain if needs == "web" else None), brain, 0, "", False
        s.host = Fake(addons=dict(weather=Fake(town=lambda: "Oslo, Norway"))); s.terppilot = Fake(window=Fake(at=dict(window_id=1), describe=lambda: "A window."))
        s.notes, s.draws, s.picture = Fake(fit=lambda *a: []), lambda q: False, lambda: "practice picture"
        s.thought(brain, "Is the bakery open?", [], needs)
        check(f"it knows today's date ({needs})", time.strftime("%A, %B %d, %Y") in heard[0].split("\n")[0], heard)
        check(f"his town goes {'along' if needs == 'web' else 'nowhere'} ({needs})", ("Oslo" in heard[0]) == (needs == "web"), heard)


def research():
    """No provider, spare, browser or real setup. Exercise the decision before the question leaves the session."""
    from unittest.mock import patch
    goal = "Use web search to explain how to reset the Windows print queue."
    spooler = "Use web search to explain how to stop the Windows print spooler"
    for question in (goal, spooler, "Look up on the web how to stop a service on Windows?",
                     "Use web search to explain how to mute Discord", "Use web search to explain how to stop the spooler",
                     "Use web search to explain how to switch to the next tab",
                     "Use web search to explain how to apply for college next year",
                     "Use web search to explain how to finally fix Bluetooth audio delay",
                     "Use web search to explain how to stop the Windows Update service",
                     "Use web search to explain how to fix audio dropouts after volume changes",
                     "Use web search to explain how to schedule a disk check for the next restart",
                     "Use web search to explain how to queue a scan on the next reboot please",
                     "Use web search to explain how to fix flickering after brightness changes",
                     "Use web search to explain how to fix uneven backlighting while brightness around one corner keeps dropping",
                     "Use web search to explain how to fix uneven backlighting while brightness around 2 corners keeps dropping",
                     "Use web search to explain how to fix flickering while brightness around 20 percent fluctuates",
                     "Use web search to explain how to prevent eye strain while brightness around 50 percent in the evening still feels too bright",
                     "Use web search to explain how to fix sound while volume at 20 percent at night keeps dropping",
                     "Use web search to explain how to fix sound while volume around 30 tonight seems too quiet",
                     "Use web search to explain how to fix sound while volume 30 at eight thirty still cuts out",
                     "Use web search to explain how to fix dimming while brightness around 50 tonight for ten minutes keeps fluctuating",
                     "Use web search to explain how to fix sound while volume 30 at noon in VLC keeps dropping",
                     "Use web search to explain how to fix sound while volume 30 for ten minutes or so keeps dropping",
                     "Use web search to explain how to fix sound while volume 30 for at least ten minutes straight still drops",
                     "Use web search to explain how to fix sound while volume 30 for ten minutes total keeps dropping",
                     "Use web search to explain how to fix dimming while brightness around 50 for ten minutes at most still hurts",
                     "Use web search to explain how to fix flickering while brightness 50 at noon on monitor two fluctuates",
                     "Use web search to explain how to reduce glare while brightness around 40 at noon still hurts",
                     "Use web search to explain how to fix sound while volume around 20 percent in VLC keeps dropping",
                     "Use web search to explain how to fix audio cutouts followed by volume at 100 percent after resuming playback",
                     "Use web search to explain how to read the next volume one chapter at a time",
                     "Use web search to explain how to fix power cuts followed by brightness at 90 percent after reboot",
                     "Use web search to explain how to restore audio after restart",
                     "Use web search to explain how to save work before shutdown",
                     "Use web search to explain how to fix crackling while volume around one speaker keeps dropping",
                     "Use web search to explain how to fix crackling while volume around twenty-five channels fluctuates",
                     "Use web search to explain how to fix flickering after brightness up button presses",
                     "Use web search to explain how to fix flickering while brightness down button is pressed",
                     "Use web search to explain how to fix flickering while brightness up button is held down by a case",
                     "Use web search to explain how to fix flickering after brightness up button presses ten times",
                     "Use web search to explain how to fix crackling after volume down arrow presses",
                     "Use web search to explain how to increase brightness",
                     "Use web search to explain how to turn volume all the way down",
                     "Look up on the web how to place a window next to another",
                     "Use web search to learn how to stop a nosebleed.", "Look up on the web how to make a paper plane?",
                     "hey terp pilot can you use web uh search to explain how to update Windows please"):
        check("standalone search question: " + question, app.words.web_question(question))
    check("the how-to question is not itself a Stop", not app.words.is_stop(spooler) and app.words.called_off(spooler) is None)
    check("a real Stop still cancels", app.words.is_stop("Stop now") and app.words.called_off("Stop now") == "")
    for topic in ("stop the spooler", "reset the Windows print queue"):
        for tail in ("next mute Discord", "then mute Discord", "next restart Chrome", "afterwards mute Discord",
                     "followed by mute Discord", "finally mute Discord", "please mute Discord", "now switch tabs",
                     "next send a message", "after volume up", "next volume fifty", "next restart",
                     "next reboot", "before restart Chrome", "after reboot my PC",
                     "next increase brightness", "next decrease brightness", "next brighten the monitor",
                     "next brightness up ten", "next volume all the way down", "next volume all the way up",
                     "next volume down thirty five", "next brightness down thirty five", "next brightness to 120",
                     "next volume 30 percent in VLC", "next brightness to 50 percent in five minutes from now",
                     "next brightness to 50 percent tonight", "next volume to 30 tomorrow morning",
                     "followed by volume 25 at noon", "next brightness to 20 percent by midnight",
                     "next volume 30 next Friday", "next brightness to 45 percent daily",
                     "next volume 30 tomorrow at noon", "next brightness to 40 percent in the evening",
                     "next volume 30 at eight thirty", "next brightness to 50 tonight for ten minutes",
                     "next volume 30 for ten minutes or so", "next brightness 50 for ten minutes at most",
                     "next volume 30 for at least ten minutes straight", "next volume 30 for at most ten minutes total",
                     "next volume 30 for at least ten minutes longer", "next volume 30 for ten minutes without interruption",
                     "while volume 30 for ten minutes straight",
                     "next volume 30 for at least ten minutes in VLC", "next volume 30 at noon for at most five minutes",
                     "next volume 30 at noon in VLC", "next volume 30 tomorrow at eight thirty pm in Spotify",
                     "next volume 30 at eight thirty p m in VLC for ten minutes",
                     "next volume 30 at eight thirty in Windows Media Player",
                     "next brightness to 40 by eight fifteen", "next brightness 50 tomorrow morning at seven for ten minutes",
                     "next brightness to 50 at noon on monitor two", "next volume 30 every day at nine",
                     "next brightness 40 for two days", "next volume 30 tonight for two days",
                     "please volume 20 today", "finally brightness to 60 in three days", "next volume 20 next morning",
                     "followed by volume at 100 percent in VLC", "next brightness to 50 percent after five minutes",
                     "finally volume twenty five in my music player", "afterwards brightness forty for the other display",
                     "while brightness to 45 per cent in ten minutes from now",
                     "after brightness up thirty five", "after volume down by 120", "after volume up a lot",
                     "after brightness down by about ten percent", "before brightness up by around thirty-five",
                     "while brightness down by just a little", "after brightness up about ten",
                     "after brightness to around twenty", "before volume down by roughly ten percent",
                     "while brightness around one", "while brightness around 20 percent",
                     "after brightness approximately thirty-five percent", "before volume about twenty five percent",
                     "while brightness down around thirty five points", "after volume up thirty-five",
                     "after brightness up one notch", "before volume down five more points",
                     "while brightness to 45 per cent in ten minutes", "before volume around 60 or so",
                     "after brightness around one hundred twenty", "while volume roughly 120",
                     "after brightness around sixty percent on monitor two", "before volume 30 for ten minutes",
                     "after brightness around 20 percent mute Discord", "after volume down ten brightness to forty",
                     "after brightness up send a message",
                     "next skip ahead ten seconds", "next take a screenshot"):
            mixed = f"Use web search to explain how to {topic} {tail}"
            check("leave a second instruction to the planner: " + mixed, not app.words.web_question(mixed))
    for topic in ("stop", "stop now", "stop the search", "stop the web lookup", "stop the current task", "stop the service stop",
                  "stop the spooler mute Discord", "stop the service actually wait", "stop the service cancel", "stop the service then restart", "stop the service and print",
                  "stop the service without going online", "stop the service using my notes", "stop the service from this screen",
                  "stop the service with credentials", "stop the private service", "stop the service sk-" + "test" * 4):
        check("keep an ambiguous or private stop out of web search: " + topic, not app.words.web_question("Use web search to explain how to " + topic))
    for other in ("Look up how to reset the Windows print queue", "Search my Work vault for Roadmap 42",
                  "Don't " + goal, "Type " + goal, '"' + goal + '"', "Use web search to explain how to",
                  "Use web search to explain how to fix crackling after volume down key presses",
                  "Use web search to explain how to fix flickering after brightness up key presses",
                  *(goal[:-1] + tail for tail in (" without using the internet", " and do it", " then send a message",
                                                  " using my notes", " from this screen", ", no, stop", " in Documents/Work"))):
        check("not a standalone search question: " + other, not app.words.web_question(other))
    answer = "Open the printer queue in Settings."

    def run(use="chatgpt", *, needs="web", result=answer, state="", maker="", receipt="provider", history=None):
        s = app.Session.__new__(app.Session)
        events, requests = [], []
        setup = dict(brain=dict(use=use, maker=maker))
        s.limited, s.searcher, s.pictures, s.alone = state == "offline", None, 0, False
        s.host, s.draws = Fake(), lambda _: False
        s.terppilot = Fake(halted=False, gone=lambda: False, window=Fake(describe=lambda: "private-window"), came=["private-result"])
        s.notes = Fake(fit=lambda *a: events.append("notes") or ['private-note'])
        s.push = lambda **k: events.append("web" if k["web"] else "thinking")
        def speak(cue):
            events.append("look" if cue in app.LOOK else "ponder")
            if state == "switched":
                setup["brain"] = dict(use="claude")
        s.speak = speak
        s.spare = Fake(gave_up=lambda *a: events.append("spare"))
        s.standin = Fake(offer=lambda *a: events.append("stand-in"))
        s.thinker = Fake(gone=lambda: False, ask=lambda *a, **k: events.append("thinker") or dict(final="General steps."))

        def read(host, addon, *a, **k):
            events.append(addon)
            if state == "changed":
                setup["brain"] = dict(use="claude")
            return "private-context" if addon in ("skills", "gamefeed", "reader") else ""

        def ask(text, heard, picture):
            events.append("asked")
            requests.append((text, picture))
            if state == "stop":
                s.terppilot.halted = True
            if isinstance(result, Exception):
                raise result
            if state == "late switch":
                setup["brain"] = dict(use="claude")
            proof = ("completed" if use == "chatgpt" else "hits") if receipt == "provider" else receipt
            return dict(final=result, search=proof) if proof is not None else dict(final=result)

        def make(role, system, web, setup):
            events.append((role, web, setup["brain"]["use"]))
            if state == "unavailable":
                raise RuntimeError("private-account")
            return Fake(runs=setup["brain"], gone=lambda: False, ask=ask, kill=lambda: events.append("retired"))

        if state == "stale":
            s.searcher = Fake(runs=dict(use="claude"), gone=lambda: False, ask=ask, kill=lambda: events.append("retired"))
        if state == "warming":
            s.warming = Fake(join=lambda _: setattr(s.terppilot, "halted", True), is_alive=lambda: not s.terppilot.halted)
        with patch.object(app.parts, "now", return_value=setup), patch.object(app.spare, "setup", return_value=None), \
                patch.object(app.brains, "make", make), patch.object(app.gaming, "playing", return_value=state == 'gaming'), \
                patch.object(app.door, "ask", read), patch.object(app.tongue, "note", return_value=""):
            try:
                say = s.think(goal if needs == "web" else "Give me general steps without a search", history or [("me", "Earlier context")], needs)
                if history:
                    prior = history + [("user", goal), ("assistant", say)]
                    if state in ("voice", "handoff", "intervening"):
                        import queue
                        s.latest, s.recent = (goal, 100), prior
                        if state == "intervening":
                            s.recent.append(("user", "private intervening request"))
                        s.epoch, s.head, s.jobs = 1, None, queue.Queue()
                        with patch.object(app.threading, "Timer"):
                            s.ahead("And for Windows eleven too", 103)
                        _, follow, talk, _ = s.jobs.get_nowait()
                        assert talk[-2][0] == "note" and talk[-1] == ("user", follow)
                        if state == "handoff":
                            talk[-2:] = reversed(talk[-2:])
                        say = s.think(follow, talk, needs)
                    else:
                        say = s.think("And tomorrow?", prior, needs)
                return "answer", say, events, requests
            except app.NoSearch as e:
                return "fail", str(e), events, requests

    private = [("user", "Search for Canary in my notes"), ("assistant", "Which notebook?"),
               ("user", "Project Orchid"), ("assistant", "Found Orchid")]
    status, say, events, requests = run(history=private)
    check("web handoff leaves a private search and its clarification behind",
          len(requests) == 2 and all("Canary" not in text and "Orchid" not in text for text, _ in requests), status)
    check("a web follow-up retains the previous web question and answer",
          len(requests) == 2 and all(x in requests[-1][0] for x in (goal, answer, "And tomorrow?")), status)
    for state in ("voice", "handoff", "intervening"):
        status, say, events, requests = run(history=private, state=state)
        check("web continuation after a pause: " + state,
              len(requests) == 2 and "And for Windows eleven too" in requests[-1][0]
              and all((x in requests[-1][0]) == (state != "intervening") for x in (goal, answer))
              and not any(x in requests[-1][0] for x in ("Orchid", "Canary", "goes on after", "private intervening")), status)
    for use, maker in (("local", ""), ("local", "anthropic"), ("api", "openai")):
        status, say, events, requests = run(use, maker=maker)
        check("no search capability: no cue, private context or fallback " + use + maker,
              status == "fail" and "can't search the web" in say and "without a search" in say and not events and not requests, (say, events))
    status, say, events, _ = run("local", needs="nothing")
    check("explicit general help still uses the ordinary thinker", (status, say) == ("answer", "General steps.")
          and events[:2] == ["thinking", "ponder"] and events[-1] == "thinker", events)
    for use, maker in (("chatgpt", ""), ("claude", ""), ("api", "anthropic")):
        status, say, events, requests = run(use, maker=maker)
        check("only the chosen search model gets the request " + use, (status, say) == ("answer", answer)
              and events[0] == ("brain", True, use) and events[-3:] == ["web", "look", "asked"] and len(requests) == 1
              and goal in requests[0][0] and "Earlier context" not in requests[0][0] and "private-" not in requests[0][0] and requests[0][1] is None, events)
        for proof in (None, "none", "hits" if use == "chatgpt" else "completed"):
            status, say, events, requests = run(use, maker=maker, receipt=proof)
            check(f"{use} needs proof of its own search ({proof})", status == "fail" and "web" in say
                  and answer not in say and len(requests) == 1 and events[-1] == "asked", (say, events))
    status, say, events, requests = run(state="gaming")
    check("a web request doesn't pull in game details, project skills, notes or the screen", say == answer
          and not {"notes", "skills", "reader", "gamefeed"}.intersection(events) and "private-" not in requests[0][0], events)
    status, say, events, requests = run(state="late switch")
    check("discard an answer after the selected model has changed", status == "fail" and "model changed" in say
          and len(requests) == 1 and events[-2:] == ["asked", "retired"], (say, events))
    for state in ("offline", "unavailable", "stale", "changed"):
        status, say, events, requests = run(state=state)
        check("no lookup cue or disclosure before a ready destination: " + state,
              status == "fail" and "private-" not in say and not requests and not {"web", "look", "thinker", "spare", "stand-in"}.intersection(events)
              and ("retired" in events) == (state in ("stale", "changed")), (say, events))
    status, say, events, requests = run(state="switched")
    check("a model change during the cue cancels the request", status == "fail" and events[-2:] == ["look", "retired"] and not requests, events)
    for result in ("", "NO_SEARCH", "NO_SEARCH: private-response", RuntimeError("private-account"), app.brains.Refused("private-policy")):
        status, say, events, requests = run(result=result)
        check("no invented answer or fallback after a failed lookup", status == "fail" and "web" in say and "private-" not in say
              and len(requests) == 1 and events[-1] == "asked", (say, events))
    for state in ("warming", "stop"):
        _, say, events, requests = run(state=state)
        check("Stop suppresses the lookup or its answer: " + state, not say and len(requests) == int(state == "stop")
              and ("look" in events) == (state == "stop"), events)


def pictures():
    """The thinker and the planner can be different. Only a usable answer goes on to the drawing model."""
    from unittest.mock import patch
    goal = "Look at this picture and draw me how it works"
    def run(needs="picture", *, sees=False, game=False, window=True, capture="practice picture", answer="Two teams.", stop="", switched=False, question=goal):
        s = app.Session.__new__(app.Session)
        events = []
        s.host, s.notes = Fake(addons={"draw": True}), Fake(fit=lambda *a: "")
        s.pictures, s.searcher, s.alone = 0, None, False
        s.push, s.speak = lambda **k: None, lambda *a: None
        w = Fake(at=dict(window_id=1), describe=lambda: "Two teams.") if window else None
        s.terppilot = Fake(window=w, brain=Fake(sees=not sees), halted=False, gone=lambda: False,
                           serve=lambda step, w: events.append(("draw", step["diagram"])))
        def ask(text, heard, picture):
            events.append(("asked", picture))
            if isinstance(answer, Exception):
                raise answer
            s.terppilot.halted = stop == "answer"
            return dict(final=answer)
        def read(host, addon, *a, **k):
            if addon == "reader":
                events.append("read")
                s.terppilot.halted = stop == "reader"
                if switched:
                    s.terppilot.window = Fake(at=dict(window_id=2))
            return ""
        s.thinker = Fake(sees=sees, ask=ask, gone=lambda: False)
        s.picture = lambda: events.append("capture") or capture
        with patch.object(app.gaming, "playing", return_value=game), patch.object(app.gaming, "closed", return_value=app.gaming.GAME if game else None), \
                patch.object(app.door, "ask", read):
            try:
                r = s.drawn(question, dict(status="answer", say=s.think(question, [], needs)))
                return r["say"] if question != goal else r["status"], events
            except (app.NoPicture, app.brains.Refused) as e:
                return str(e), events

    for needs, game in (("picture", False), ("window", True)):
        why, events = run(needs, game=game, answer="I cannot see pictures.")
        check(f"text-only thinker, {needs}: no reading, capture, question or drawing", "Hard questions" in why and not events, (why, events))
    why, events = run(sees=True, window=False)
    check("without a window no picture is invented", "front" in why and not events, (why, events))
    why, events = run(sees=True, capture=None)
    check("an empty capture reaches no model", "capture" in why and events == ["read", "capture"], (why, events))
    why, events = run(sees=True, switched=True)
    check("the next window is not captured after a slow read", "capture" in why and events == ["read"], (why, events))
    for answer, why in (("  ", "fail"), ("NO_PICTURE", "clearer"), (app.brains.Refused("no"), "turned")):
        status, events = run(sees=True, answer=answer)
        check("no drawing from a missing answer or refusal", why in status and events == ["read", "capture", ("asked", "practice picture")], (status, events))
    draw = ("draw", goal + "\nWhat it has to show: Two teams.")
    check("a text-only thinker can still use window text", run("window") == ("done", ["read", ("asked", None), draw]))
    check("a thinker with vision can draw even if the planner only reads text", run(sees=True) == ("done", ["read", "capture", ("asked", "practice picture"), draw]))
    check("a game still uses only a picture", run("window", sees=True, game=True) == ("done", ["capture", ("asked", "practice picture"), draw]))
    check("Stop while reading prevents capture", run(sees=True, stop="reader") == ("stopped", ["read"]))
    check("Stop during the answer prevents drawing", run(sees=True, stop="answer") == ("stopped", ["read", "capture", ("asked", "practice picture")]))
    for answer in ("I cannot see the picture you attached", "Sorry, I can’t view images. Please describe it.",
                   "I don't have access to the uploaded screenshot.", "NO_PICTURE: it is too dark."):
        status, events = run(sees=True, answer=answer)
        check("the thinker reports no picture: " + answer, "clearer" in status and events == ["read", "capture", ("asked", "practice picture")], events)
    for caption in ("I cannot see the price, but the blue bar is twice as high.", "The caption reads 'I cannot see the picture'.",
                    "I can't see the image clearly, but two teams are visible."):
        status, events = run(sees=True, answer=caption)
        check("a useful caption is still drawn", status == "done" and events[-1][1].endswith(caption), events)
    answer = "I cannot see the picture you attached."
    check("ordinary answers stay as written", run(sees=True, question="What is in this photo?", answer=answer)[0] == answer)
    check("a text-only lesson about image access is still drawn", run("window", answer=answer)[0] == "done")

    for end in ("error", "halted", "gone", "error after Stop", "halt", "done"):
        s = app.Session.__new__(app.Session)
        reports, steps = [], []
        def serve(step, window):
            reports.append(s.covered_up(step, None))
            s.terppilot.halted = end in ("halted", "error after Stop")
            s.terppilot.gone = lambda: end == "gone"
            if end.startswith("error"):
                raise RuntimeError("private-exception")
            if end == "halt":
                raise app.Halt()
            steps.append(dict(step, ms=1))
        s.terppilot = Fake(window=None, halted=False, serve=serve)
        s.host, s.log = Fake(addons={"draw": True}), lambda *a, **k: reports.append((a, k))
        result = s.drawn(goal, dict(status="answer", say="private-caption", steps=steps))
        check("drawing ends with " + end, result["status"] == {"error": "fail", "done": "done"}.get(end, "stopped")
              and "private-" not in str((result, reports)) and ("on your screen" in result["say"]) == (end == "done"))


def live():
    weather.FORECAST, weather.TOWNS = REAL; took, home_, away = [], [], 0
    for _ in range(10):
        w = weather.Weather(Fake(data=Path(tempfile.mkdtemp(dir=HOME)), said="", terppilot=Fake(goal="", report=""), log=lambda *a, **k: print("  ", k.get("text")), approve=lambda *a: True))
        for text, times in (("Change my town to London", took), ("What's the weather?", home_)):
            w.skies = {}; at = time.perf_counter()
            try: got = tell(w, text)
            except pilot.Unsure: away += 1; continue
            times.append(1000 * (time.perf_counter() - at)); time.sleep(.5)
    for name, times in (("a town for the first time", took), ("his own town", home_)):
        print(f"   {name}, {len(times)} answers: {min(times):.0f} to {max(times):.0f} ms, the middle one {statistics.median(times):.0f} ms")
    print("  ", got); print(f"   no answer within {weather.WAIT} s: {away} of 20")
    check("London under 1.5 s", max(took + home_) < 1500, took + home_)


if sys.argv[1:] == ["live"]:
    live()
elif sys.argv[1:] == ["pictures"]:
    pictures()
elif sys.argv[1:] == ["research"]:
    research()
else:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Service); threading.Thread(target=server.serve_forever, daemon=True).start()
    weather.TOWNS, weather.FORECAST = (f"http://127.0.0.1:{server.server_port}/{x}" for x in ("towns", "forecast"))
    weather.time = Clock()
    for part in (words_, days, told, town, outside, path, thinking, research, pictures):
        print(f"-- {part.__name__.strip('_')}"); part()
    server.shutdown()
print(f"{good} passed, {bad} failed"); sys.exit(bool(bad))

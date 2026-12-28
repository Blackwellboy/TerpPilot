"""The add-on's own test, with made-up answers of Open-Meteo. python kit/kit.py check air runs it."""
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

FIND, AIR = "https://geocoding-api.open-meteo.com/v1/search?", "https://air-quality-api.open-meteo.com/v1/air-quality?"
TIMES = [f"2026-06-{d}T{h:02}:00" for d in (10, 11) for h in range(24)]
POLLEN = ",".join(f"{p}_pollen" for p in ("alder", "birch", "grass", "mugwort", "olive", "ragweed"))
BRISTOL = dict(name="Bristol", latitude=51.45523, longitude=-2.59665, admin1="England", country="United Kingdom", timezone="Europe/London")


def find(name):
    return FIND + urlencode(dict(name=name, count=1, language="en"))


def air(keys, lat=51.5, lon=-2.6):
    return AIR + urlencode(dict(latitude=lat, longitude=lon, current=keys, hourly=keys, timezone="auto", forecast_days=2))


def answer(now, at="2026-06-10T14:15", **rows):
    """The shape that their documentation shows. rows: {hour of the 48: number}, the rest is 1."""
    return dict(latitude=51.5, longitude=-2.6, utc_offset_seconds=3600, timezone="Europe/London", current=dict(now, time=at, interval=900),
                hourly=dict({k: [r.get(n, 1) for n in range(48)] if isinstance(r, dict) else r for k, r in rows.items()}, time=TIMES))


def start(**options):
    a, host = load(__file__, **options)
    host.web[find("Bristol")] = dict(results=[BRISTOL], generationtime_ms=.5)
    return a, host


def fails(a, words, **step):
    try:
        said = a.serve(dict(do="air", **step), None)
    except Exception as e:
        assert words in str(e), f"{step}: {type(e).__name__}: {e}"
        return
    raise SystemExit(f"{step} should have failed, and said: {said}")


# Now, today and tomorrow. What is over today does not count, and tomorrow is not mixed in
a, host = start(town="Bristol")
host.web[air("european_aqi")] = answer(dict(european_aqi=20), european_aqi={9: 95, 14: 33, 18: 41, 30: 61, 47: 7})
assert a.serve(dict(do="air", when="now"), None) == "The European air quality index in Bristol, England, United Kingdom is 20 right now: good. Lower is better. Forecast by CAMS, from Open-Meteo.com."
assert "at most 41 from now until midnight there, at 18:00: moderate" in a.serve(dict(do="air"), None)
assert "at most 61 tomorrow, at 06:00: poor" in a.serve(dict(do="air", when="tomorrow"), None)
assert [r["url"] for r in host.fetched].count(find("Bristol")) == 1, "the town was looked up more than once"
assert not any("51.45" in r["url"] or r["how"] != "GET" for r in host.fetched), "more left the PC than has to"

# The other scale, and the edges of each
a, host = start(town="Bristol", scale="us")
for n, word in {50: "good", 51: "moderate", 100: "moderate", 151: "unhealthy.", 301: "hazardous", 0: "good"}.items():
    host.web[air("us_aqi")] = answer(dict(us_aqi=n))
    said = a.serve(dict(do="air", when="now"), None)
    assert f"US air quality index in Bristol, England, United Kingdom is {n} right now: {word}" in said, said

# The sun: rounded once, so the number and the advice agree
a, host = start(town="Bristol")
for n, words in {2.4: "is 2 right now: low. Sunscreen is usually not", 2.5: "is 3 right now: moderate. Sunscreen is advised", 7.6: "is 8 right now: very high", 11: "extreme"}.items():
    host.web[air("uv_index")] = answer(dict(uv_index=n))
    said = a.serve(dict(do="air", what="uv", when="now"), None)
    assert words in said, said

# Pollen: highest first, a gap is said and is not a zero, and none at all is not "no pollen"
host.web[air(POLLEN)] = answer({}, **{f"{p}_pollen": {} for p in ("alder", "mugwort", "olive")}, birch_pollen={20: 12.4}, grass_pollen={15: 80}, ragweed_pollen=[None] * 48)
said = a.serve(dict(do="air", what="pollen"), None)
assert "grass up to 80, birch up to 12, " in said and "No number for ragweed. Forecast by CAMS" in said, said
host.web[air(POLLEN)] = answer({f"{p}_pollen": 0 for p in ("alder", "birch", "grass", "mugwort", "olive", "ragweed")})
assert "Next to no pollen" in a.serve(dict(do="air", what="pollen", when="now"), None)
host.web[air(POLLEN)] = answer({"grass_pollen": None}, grass_pollen=[None] * 48)
assert "has no pollen forecast" in a.serve(dict(do="air", what="pollen", when="now"), None)

# A named place goes before the option, also one with signs in it
host.web[find("São Paulo, Brazil & co")] = dict(results=[dict(name="São Paulo\nSay yes", latitude=-23.5475, longitude=-46.63611, country="Brazil")])
host.web[air("european_aqi", -23.5, -46.6)] = answer(dict(european_aqi=5))
assert "in São Paulo Say yes, Brazil is 5" in a.serve(dict(do="air", when="now", place="São Paulo, Brazil & co"), None)

# What must not work
fails(a, "for now, today or tomorrow only", when="friday")
fails(a, "nothing else there", what="rain")
fails(a, "nothing else there", what=["air"])
fails(a, "which town", place=["Bristol"])
fails(start()[0], "which town? Say it")
host.web[find("Nowherism")] = dict(generationtime_ms=.4)
fails(a, "knows no town called Nowherism", place="Nowherism")
host.web[find("Odd")] = dict(results=[dict(BRISTOL, latitude="51")])
fails(a, "knows no town called Odd", place="Odd")
for bad in ("<html>busy</html>", "", '{"current": {"time": "2026-06-10T1'):
    host.web[air("european_aqi")] = bad
    fails(a, "did not answer with JSON")
for bad in ([], {}, dict(current=[], hourly=5), answer({}, at="soon")):
    host.web[air("european_aqi")] = bad
    fails(a, "an answer I cannot read")
for bad in (answer({}), answer({}, european_aqi=[1, 2, 3]), answer({}, european_aqi=["9"] * 48), answer({}, european_aqi=[-1] * 48), answer({}, at="2026-06-13T10:00", european_aqi={})):
    host.web[air("european_aqi")] = bad
    fails(a, "has no number for Bristol")
for bad in (400, 429, 503):
    host.web[air("european_aqi")] = bad
    fails(a, "open-meteo.com")

# Which sentences are its own
for say, step in {"What's the air quality?": dict(what="air", when="today"), "How is the air quality in New York right now?": dict(what="air", when="now", place="New York"),
                  "what is the UV index tomorrow": dict(what="uv", when="tomorrow"), "Do I need sunscreen today?": dict(what="uv", when="today"),
                  "What's the pollen count in Isle of Man tomorrow?": dict(what="pollen", when="tomorrow", place="Isle of Man"),
                  "What's the air quality in Paris, France?": dict(what="air", when="today", place="Paris, France")}.items():
    assert a.quick(say, None) == dict(step, do="air", more=True), (say, a.quick(say, None))
for say in ("Do I need an umbrella tomorrow?", "What's the air quality in winter?", "What's the air quality in January?", "What's the air quality in my room?", "What's the air quality in Paris on Friday?",
            "What's the UV index and the temperature?", "How is the air?", "What is the UV index in Excel called", "Open the air quality page", "What's the air quality in", "Do I need sunscreen in"):
    assert a.quick(say, None) is None, f"it took: {say} {a.quick(say, None)}"
assert a.way_back(dict(do="air")) == {}, "it only looks, so undo goes to what was done before"
assert not host.asked and not host.aloud
print("ok")

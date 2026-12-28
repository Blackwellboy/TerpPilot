"""How the air is, how strong the sun is, and which pollen flies. A forecast, from Open-Meteo."""
import math
import re

FIND = "https://geocoding-api.open-meteo.com/v1/search"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"
BY = " Forecast by CAMS, from Open-Meteo.com."      # its licence, CC BY 4.0, wants this beside the answer
POLLEN = ("alder", "birch", "grass", "mugwort", "olive", "ragweed")
# Up to and including which number, and what the service calls it
EUROPEAN = ((20, "good"), (40, "fair"), (60, "moderate"), (80, "poor"), (100, "very poor"), (math.inf, "extremely poor"))
US = ((50, "good"), (100, "moderate"), (150, "unhealthy for sensitive groups"), (200, "unhealthy"), (300, "very unhealthy"), (math.inf, "hazardous"))
UV = ((2, "low"), (5, "moderate"), (7, "high"), (10, "very high"), (math.inf, "extreme"))    # the World Health Organization's

# A place that quick is sure of: each word with a capital, as speech recognition writes names, or a small word between two
NAME = r"[^\W\d_a-z][\w'’.-]*"
PLACE = rf"{NAME}(?:,? (?:(?:of|on|upon|de|del|la|le|sur|am|an der) )?{NAME}){{0,4}}"
ASKED = re.compile(r"(?i:(?:please |hey )?(?:(?:what is|what's|whats|how is|how's|hows) the (?:(?P<air>air quality|air quality index|air outside)|(?P<uv>uv index|uv)|(?P<pollen>pollen count|pollen))"
                   r"|(?P<screen>do i need (?:sunscreen|sun cream)|will i need (?:sunscreen|sun cream))))"
                   rf"(?: (?i:in|for) (?P<place>{PLACE}?))?(?: (?i:(?P<day>right now|now|today|tomorrow)))?(?i: please)?[?.!]?")
TIMES = {"now", "today", "tomorrow", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december",
         "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "spring", "summer", "autumn", "fall", "winter", "right", "please"}


def level(value, scale):
    return next(name for top, name in scale if value <= top)


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def line(x):
    """A name from the service, as one short line."""
    return " ".join("".join(c if c.isprintable() else " " for c in x).split())[:60] if isinstance(x, str) else ""


class Addon:
    DO = {"air"}
    WHOLE = True                        # a town keeps its capitals and its last word
    PROMPT = """
    You can look up air quality, UV index (sunscreen) and pollen. Not weather, rain or temperature:
    {"do":"air","what":"air","when":"now","place":"Lisbon"}
    what: air, uv or pollen. when: now, today or tomorrow, no other day. Leave place out when the user names none; never guess it. A country may follow: "Paris, France".
    The answer is told to the user by itself.
    """

    def __init__(self, host):
        self.host = host
        self.found = {}                 # towns looked up since the start

    def serve(self, step, window):
        what, when = step.get("what") or "air", step.get("when") or "today"
        if what not in ("air", "uv", "pollen"):
            raise ValueError("I can look up air quality, the UV index or pollen, nothing else there")
        if when not in ("now", "today", "tomorrow"):
            raise ValueError("I can look that up for now, today or tomorrow only")
        asked = step.get("place") or self.host.options["town"]
        if not isinstance(asked, str) or not line(asked):
            raise ValueError("which town? Say it with the question, or set town for this add-on in data/setup.toml")
        name, at = self.where(line(asked))
        us = self.host.options["scale"] == "us"
        keys = ["us_aqi" if us else "european_aqi"] if what == "air" else ["uv_index"] if what == "uv" else [f"{p}_pollen" for p in POLLEN]
        most = self.most(at, keys, when)
        day = {"now": "right now", "today": "from now until midnight there", "tomorrow": "tomorrow"}[when]
        if not most:
            if what == "pollen":
                return f"Open-Meteo has no pollen forecast for {name} {day}. It covers Europe only, and only in the season."
            raise RuntimeError(f"Open-Meteo has no number for {name} {day}")
        if what == "pollen":
            flies = sorted(((v, k) for k, (v, _) in most.items() if v >= .5), reverse=True)
            if not flies:
                return f"Next to no pollen in {name} {day}" + self.gaps(most, keys) + BY
            return f"Pollen in {name} {day}, in grains per cubic metre: " + ", ".join(f"{k.split('_')[0]} {'' if when == 'now' else 'up to '}{v:.0f}" for v, k in flies) + self.gaps(most, keys) + BY
        value, hour = most[keys[0]]
        value = math.floor(value + .5)
        much = f"{value} right now" if when == "now" else f"at most {value} {day}, at {hour}"
        if what == "air":
            return f"The {'US' if us else 'European'} air quality index in {name} is {much}: {level(value, US if us else EUROPEAN)}. Lower is better." + BY
        return f"The UV index in {name} is {much}: {level(value, UV)}. Sunscreen is {'advised' if value >= 3 else 'usually not needed'}." + BY

    def gaps(self, most, keys):
        """The end of what is said about pollen: which kinds had no number."""
        without = [k.split("_")[0] for k in keys if k not in most]
        return f". No number for {', '.join(without)}." if without else "."

    def where(self, asked):
        """The first town of that name, which is the one the service thinks is meant, and where it is."""
        if asked.casefold() not in self.found:
            got = self.ask(FIND, {"name": asked, "count": 1, "language": "en"}).get("results") or []
            town = got[0] if isinstance(got, list) and got and isinstance(got[0], dict) else {}
            lat, lon = town.get("latitude"), town.get("longitude")
            if not line(town.get("name")) or not number(lat) or not number(lon) or abs(lat) > 90 or abs(lon) > 180:
                raise RuntimeError(f"Open-Meteo knows no town called {asked}")
            parts = [line(town.get(k)) for k in ("name", "admin1", "country")]
            # About 11 km is as fine as the forecast is, so no more than that is sent
            self.found[asked.casefold()] = ", ".join(dict.fromkeys(p for p in parts if p)), (round(lat, 1), round(lon, 1))
        return self.found[asked.casefold()]

    def most(self, at, keys, when):
        """{key: (highest number, its hour)} for that time. A key without any number is not in it."""
        got = self.ask(AIR, {"latitude": at[0], "longitude": at[1], "current": ",".join(keys), "hourly": ",".join(keys), "timezone": "auto", "forecast_days": 2})
        now, hours = got.get("current"), got.get("hourly")
        times = hours.get("time") if isinstance(hours, dict) else None
        here = now.get("time") if isinstance(now, dict) else None
        if not isinstance(here, str) or not isinstance(times, list) or not all(isinstance(t, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", t) for t in [here, *times]):
            raise RuntimeError("Open-Meteo gave an answer I cannot read")
        if when == "now":
            return {k: (now[k], here[11:]) for k in keys if number(now.get(k)) and now[k] >= 0}
        days = sorted({t[:10] for t in times})
        day = here[:10] if when == "today" else next((d for d in days if d > here[:10]), "")
        out = {}
        for k in keys:
            row = hours.get(k)
            if not isinstance(row, list) or len(row) != len(times):
                continue
            some = [(v, t[11:]) for v, t in zip(row, times) if t[:10] == day and t[:13] >= here[:13] and number(v) and v >= 0]
            if some:
                out[k] = max(some, key=lambda x: x[0])
        return out

    def ask(self, url, query):
        got = self.host.fetch(url, query=query).json()      # says itself what is wrong when it is no JSON
        if not isinstance(got, dict):
            raise RuntimeError("Open-Meteo gave an answer I cannot read")
        return got

    def quick(self, text, window):
        m = ASKED.fullmatch(text.strip())
        if not m or m["place"] and TIMES & set(re.findall(r"\w+", m["place"].lower())):
            return None
        what = "air" if m["air"] else "pollen" if m["pollen"] else "uv"
        step = dict(do="air", what=what, when=(m["day"] or "today").lower().replace("right ", ""), more=True)      # "in Paris" or "tomorrow" can follow
        return dict(step, place=m["place"]) if m["place"] else step

    def way_back(self, step):
        """It only looks, so "undo that" is about what was done before it."""
        return {}

    def told(self, step):
        return {"uv": "Looked up the UV index", "pollen": "Looked up the pollen"}.get(step.get("what"), "Looked up the air quality")

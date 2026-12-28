"""The weather, in about half a second and without a model: "do I need an umbrella this afternoon?", "how cold is it in Oslo tomorrow?"

It comes from Open-Meteo.com: no key, no account, free for uses that are not commercial (https://open-meteo.com/en/terms), its data under
CC BY 4.0 (https://open-meteo.com/en/licence). It gets the name of a town or its position, and only when he asks. His own town is asked for
once and stays in data/weather.json. With every part on this PC he hears that this asks somebody outside before it happens for the first time.
"""
import datetime
import http.client
import json
import re
import threading
import time
import unicodedata
import urllib.request
import winreg
from collections import Counter, namedtuple
from pathlib import Path
from urllib.parse import urlencode

import helper
import parts
import pc
import reflex
import tongue
import words
from pilot import Unsure
from pc import Trouble

FORECAST, TOWNS = "https://api.open-meteo.com/v1/forecast", "https://geocoding-api.open-meteo.com/v1/search"
FRESH, AGAIN, WAIT, OPEN, GOES_ON = 900, 60, 4, 90, 45         # seconds: an answer is kept, a silent service is left alone, it may take, his town is waited for, "and tomorrow?" is about the weather
AHEAD = 14                                  # days it can see
WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()
PARTS = dict(morning=(6, 12), afternoon=(12, 18), evening=(18, 24), night=(20, 30))
SKY = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy"}
SNOW = {71, 73, 75, 77, 85, 86}

# ---- what he says ----------------------------------------------------------
_DAY, _PART = rf"(?:(?:on|for|next|this|coming) )*+(?:{'|'.join(WEEK)})", "(?:morning|afternoon|evening|night)"
DAY = re.compile(rf"\b(?:right now|now|currently|at the moment|(?:for )?tonight|(?:for )?(?:this|tomorrow|today|{_DAY}) {_PART}|(?:for )?(?:today|tomorrow)|later(?: on)?(?: today)?|{_DAY}|"
                 r"(?:(?:over|on|at|for|this|the|next|coming) )*+weekend|(?:(?:over|for|in|this|the|next|coming|all) )*+week|(?:(?:over|for|in|the) )*+(?:next|coming) (?:few |couple of |\w+ )?days)\b")
_BE = r"(?: (?:is|be|been|like|look|looks|looking|going to|gonna|will|doing|still|get|getting|supposed to|likely to|it|there|any|a chance of|some|start|expected|too|very|really|to))*"
_ASK = r"(?:(?:tell me|give me|check|get me|look up|do you know|let me know) )?(?:(?:what's|what is|whats|what|how's|how is|hows|how|what will|how will|what does|how does|if|whether) )?(?:the )?"
_CARRY = r"(?:do|will|would|should|shall) i (?:(?:have to|need to|want to|need|want|take|bring|wear|carry|pack|grab|be wearing|better) )+(?:(?:a|an|my|the|some|any) )?(?:(?:warm|light|winter|thick|big) )?"
RULES = [(re.compile(rule), about, alone) for rule, about, alone in (        # alone: it is enough by itself. The others want a day or "outside" as well: "how hot is it" may be his graphics card
    (rf"{_ASK}(?:weather forecast|weather report|weather|forecast){_BE}", "", True),
    (rf"(?:what's|what is|what will|how's|how is) it{_BE} like", "", False),
    (rf"(?:is it|will it|does it look like|is there|will there be|is|any|what's the chance of|what are the chances of|when will it|when is it going to){_BE} (?:rain|raining|rainy|pouring|drizzling|showers)(?: (?:coming|expected))?", "rain", True),
    (rf"{_CARRY}(?:umbrella|rain ?coat|rain jacket)(?: with me)?", "umbrella", True),
    (rf"(?:is it|will it|does it look like|is there|will there be|any|when will it|when is it going to){_BE} (?:snow|snowing)(?: (?:coming|expected))?", "snow", True),
    (rf"{_CARRY}(?:coat|jacket|sweater|hoodie|jumper)(?: with me)?", "coat", True),
    (rf"{_ASK}(?:temperature|temp){_BE}", "warm", True),
    (rf"how (?:warm|hot|cold|chilly) (?:is|will|does|it){_BE}|(?:is it|will it){_BE} (?:warm|hot|cold|freezing|chilly)", "warm", False),
    (rf"(?:is it|will it){_BE} (?:nice|sunny|cloudy|foggy|dry)", "", False),
    (rf"how windy (?:is|will|does|it){_BE}|(?:is it|will it){_BE} windy", "wind", True),
    (r"(?:when's|when is|what time is|when does|what time does) (?:the )?(?:sun rise|sun come up|sunrise)", "sunrise", True),
    (r"(?:when's|when is|what time is|when does|what time does) (?:the )?(?:sun set|sun go down|sunset)", "sunset", True))]
ABOUT = re.compile(r"weather|forecast|\brain|pouring|drizzl|shower|umbrella|snow|coat|jacket|sweater|hoodie|jumper|temp|windy|\bsun|\bit\b.*\b(?:like|warm|hot|cold|freezing|chilly|nice|cloudy|foggy|dry)\b|\bhow (?:warm|hot|cold|chilly)")
IN = re.compile(r"(?P<said>.+?) (?:(?:over|down|up|out) )?(?:in|for|at|near|around) (?P<town>.+)")
HERE = {"here", "town", "my town", "our town", "my city", "my area", "the city", "this area", "my place"}
NOWHERE = re.compile(r"(?:the(?! hague\b)|this|that|these|those|my|your|his|her|our|their|a|an|it|general|space|which|what|here|there|me|us|him|them|great(?= ?$)|something|somewhere)\b|.*\b(?:and|or|but|then|if|when|because|please|sorry|not|no|wait|actually|i mean|(?:make|scratch) that)\b|\d(?!\d{4}$)")          # five digits are a ZIP code, "5 pm" is no place
SET = re.compile(r"(?:(?:change|set|switch) (?:my |the )?(?:weather )?(?:home ?town|town|city)(?: for the weather)? to|my (?:home ?town|town|city)(?: for the weather)? is(?: now)?) (.+)|use (.+) for the weather")
DROP = re.compile(r"forget (?:my|which|what) (?:home ?town|town|city)(?: (?:i live in|i'm in|it is))?")
REPLY = re.compile(r"(?:(?:it's|it is|i'm in|i am in|i live in|we're in|we live in|in|use|try|near|my (?:town|city) is) )?(.+)")
TALK = re.compile(r"(?:i|i'm|i'd|i'll|we|you|he|she|they|who|why|how|what|when|where|is|are|am|do|does|did|can|could|would|will|should|not|no|none|nothing|nobody|hello|hi|hey|please|let|tell|say|ask|guess|just|maybe|same|any|anywhere|everywhere|whatever|really|wow|cool|new tab|faster|slower|nice one|bye|one second|one moment|second|top|bottom|next|of course|sounds|call|timer|buy|get|pick up|pay|read (?:notes|my)|notes?|(?:shopping|grocery|packing|to do) list|.*\b(?:at \w+|\d+ ?[ap]m)|good (?:question|morning|evening|night|idea|point|one))\b")          # no town begins like that, so it is not sent to anybody
MORE = re.compile(r"(?:(?:and|or|what about|how about) )*(?:(?P<by>in|for) (?P<town>.+?) )?")          # with the day taken out
THING = re.compile(r".*\b(?:seconds?|minutes?|hours?|days?|screen|tab|window|mode|browser|chrome|edge|firefox|word|excel|outlook|spotify|discord|youtube|caps|bold|private|english|" + "|".join(t["english"].casefold() for t in tongue.ALL.values()) + r")")
STATES = set("alabama alaska arizona arkansas california colorado connecticut delaware florida hawaii idaho illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri montana nebraska nevada ohio oklahoma oregon pennsylvania tennessee texas utah vermont virginia wisconsin wyoming".split()) | {"new hampshire", "new jersey", "new mexico", "north carolina", "north dakota", "rhode island", "south carolina", "south dakota", "west virginia"}          # the service does not know them, only hamlets of that name
SHORT = {"la": "Los Angeles", "l a": "Los Angeles", "sf": "San Francisco", "dc": "Washington", "d c": "Washington", "philly": "Philadelphia", "vegas": "Las Vegas"}

Span = namedtuple("Span", "label since until days", defaults=(False,))       # days: told one by one
Hour = namedtuple("Hour", "at warm feels chance code wind")


class Quick(dict):
    """A step that his own words were, exactly. One that a model wrote is never this."""


def fold(text):
    return " ".join(re.findall(r"\w+", "".join(c for c in unicodedata.normalize("NFD", str(text or "").casefold()) if not unicodedata.combining(c))))


def ask(url, **what):
    """One request, with nothing in it but this."""
    with urllib.request.build_opener(parts.through()).open(urllib.request.Request(url + "?" + urlencode(what), headers={"User-Agent": "TerpPilot"}), timeout=WAIT) as r:
        return json.loads(r.read(2_000_000))


def units():
    """How Windows is set here: does he count in Fahrenheit, in miles, and the hours up to twelve?"""
    def one(name):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
                return str(winreg.QueryValueEx(key, name)[0])
        except OSError:
            return ""
    where = one("LocaleName")[-3:]
    return dict(f=one("iMeasure") == "1" and where == "-US", miles=where in ("-US", "-GB"), noon=one("iTime") != "1")


def nth(n):
    return f"{n}{'th' if 10 < n < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def listed(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def span(day, now):
    """Which hours he means. now: what the clock says in that town."""
    said = " ".join(re.sub(r"[^\w-]+", " ", str(day or "")).casefold().split())
    said = re.sub(r"^(this|next) coming ", r"\1 ", re.sub(r"^(?:(?:on|for|over|at|in|the|coming) )+", "", said))
    midnight, hour, one = now.replace(hour=0, minute=0, second=0, microsecond=0), now.replace(minute=0, second=0, microsecond=0), datetime.timedelta(days=1)
    if said in ("now", "right now", "currently", "moment"):
        return Span("now", hour, midnight + one)
    if said in ("", "today") or said.startswith("later"):
        return Span("later today" if said else "today", hour, midnight + one) if said != "today" else Span("today", hour, midnight + one)
    if said == "next week":
        monday = midnight + one * (7 - now.weekday())
        return Span(said, monday, monday + 7 * one, True)
    if m := re.fullmatch(r"(?:this |all )?week|(?:next )?(?:(\w+) |couple of )?days", said):
        n = 7 if "week" in said else int(m[1]) if (m[1] or "").isdigit() else m[1] and reflex.number(m[1]) or 3
        n = min(max(n, 1), AHEAD)
        return Span(f"the next {n} days", hour, midnight + one * n, True)
    if said in ("weekend", "this weekend", "next weekend"):
        sunday = midnight + one * (6 - now.weekday() + 7 * (said == "next weekend"))
        return Span(said if " " in said else "this weekend", max(hour, sunday - one), sunday + one, True)
    if said in ("tonight", "this night", "today night"):
        return Span("tonight", hour, midnight + one / 4) if now.hour < 5 else Span("tonight", max(hour, midnight + one * .75), midnight + one * 1.25)
    base, part = said.rsplit(" ", 1) if " " in said and said.split()[-1] in PARTS else (said, "")
    name = base.split()[-1]
    if base in ("this", "today"):
        ahead = 0
    elif base == "tomorrow":
        ahead = 1
    elif name in WEEK:                          # "next friday" is the one of the week after this one
        ahead = 7 - now.weekday() + WEEK.index(name) if base.startswith("next ") else (WEEK.index(name) - now.weekday()) % 7
    else:
        try:
            ahead = (datetime.date.fromisoformat(base) - now.date()).days
        except ValueError:
            raise Trouble(f"I do not know which day {str(day)[:40]!r} is")
    at, (a, b) = midnight + one * ahead, PARTS.get(part, (0, 24))
    label = ("this" if part else "today") if not ahead else "tomorrow" if ahead == 1 and name not in WEEK else at.strftime("%A") + ("" if ahead < 7 else f" the {nth(at.day)}")
    label = f"{label} {part}".strip()
    if at + one * b / 24 <= now:
        raise Trouble(f"{label if ahead >= 0 else str(day)[:40]} is over already")
    return Span(label, max(hour, at + one * a / 24), at + one * b / 24)


def up(hours):
    """Those when people are up, if there are any."""
    return [h for h in hours if 7 <= h.at.hour < 22] or hours


class Sky:
    """One forecast, and what can be said about it. Everything it holds is in Celsius and kilometers."""

    def __init__(self, got, town, unit):
        self.town, self.unit, self.shift = town, unit, got["utc_offset_seconds"]
        h, cur, day = got["hourly"], got["current"], got["daily"]
        self.hours = [Hour(datetime.datetime.fromisoformat(at), warm, warm if feels is None else feels, chance if chance is not None else 70 if (code or 0) > 50 else 0, code or 0, wind or 0)
                      for at, warm, feels, chance, code, wind in zip(h["time"], h["temperature_2m"], h["apparent_temperature"], h["precipitation_probability"], h["weather_code"], h["wind_speed_10m"]) if warm is not None]
        warm, feels = cur["temperature_2m"], cur["apparent_temperature"]
        self.cur = Hour(None, warm, warm if feels is None else feels, 0, cur["weather_code"], cur["wind_speed_10m"])
        self.sun = {rise[:10]: dict(sunrise=rise, sunset=down) for rise, down in zip(day["sunrise"], day["sunset"])}

    def now(self):
        return datetime.datetime.fromtimestamp(time.time() + self.shift, datetime.timezone.utc).replace(tzinfo=None)

    # ---- how numbers are said
    def deg(self, *c):
        """9 degrees, or 7 to 12 degrees."""
        n = list(dict.fromkeys(round(x * 1.8 + 32 if self.unit["f"] else x) for x in c))
        return " to ".join(str(x) if x >= 0 else f"minus {-x}" for x in n) + (" degree" if n in ([1], [-1]) else " degrees")

    def fast(self, kmh):
        return f"{round(kmh / 1.609)} miles an hour" if self.unit["miles"] else f"{round(kmh)} kilometers an hour"

    def clock(self, at):
        return f"{at.hour % 12 or 12}{f':{at.minute:02}' if at.minute else ''} {'am' if at.hour < 12 else 'pm'}" if self.unit["noon"] else at.strftime("%H:%M")

    # ---- what the hours come to
    @staticmethod
    def called(code):
        return SKY.get(code) or ("snowing" if code in SNOW else "stormy" if code >= 95 else "drizzling" if code < 60 else "raining")

    @staticmethod
    def about(hours):
        """The sky most of the time, by day if there is any day in it. Rain is told apart."""
        dry = Counter(SKY[h.code] for h in up(hours) if h.code in SKY)
        return dry.most_common(1)[0][0] if 2 * sum(dry.values()) >= len(up(hours)) else "gray"

    @staticmethod
    def wet(hours, snow=False):
        """How likely it is, in steps of ten, and the hour it is most likely in. By night only counts when the day is dry. snow: only that."""
        for some in (up(hours), hours):
            top = max((h for h in some if h.code in SNOW or not snow), key=lambda h: h.chance, default=None)
            if top and top.chance >= 25:
                break
        return (int(round(top.chance, -1)), top) if top else (0, None)

    def when(self, top):
        """Around which hour today, in which part of a day further off."""
        if top.at.date() == self.now().date():
            return "right now" if top.at <= self.now() else f"around {self.clock(top.at)}"
        return "during the night" if top.at.hour < 6 else "in the " + next(p for p, (a, b) in PARTS.items() if a <= top.at.hour < b)

    def rain(self, hours, when=True, alone=False):
        """"rain likely around 3 pm", "a 40 percent chance of rain in the evening", or "" when it stays dry. alone: as a sentence."""
        chance, top = self.wet(hours)
        if chance < 30:
            return ""
        what, when = "snow" if top.code in SNOW else "rain", " " + self.when(top) if when else ""
        if chance >= 60:
            return f"{what.capitalize()} is likely{when}." if alone else f"{what} likely{when}"
        return f"There is a {chance} percent chance of {what}{when}." if alone else f"a {chance} percent chance of {what}{when}"

    def say(self, day="", about="", full=False):
        """One or two sentences. full: with the state or the country, because there is more than one town of that name, or he has only just named it."""
        now, there = self.now(), " in " + self.town["full" if full else "name"]
        to = span(day, now)
        hours = [h for h in self.hours if to.since <= h.at < to.until]
        if not hours:
            raise Trouble(f"the forecast only goes {AHEAD} days ahead")
        if to.days:
            return self.each(hours, to.label, there, about)
        cur, label, today, part = self.cur, to.label, to.since <= now, to.label.split()[-1] in (*PARTS, "tonight")
        on = "right now" if label == "now" else ("on " if label.split()[0].casefold() in WEEK else "") + label
        lead = on[0].upper() + on[1:] + there
        if about in ("sunrise", "sunset"):
            at = datetime.datetime.fromisoformat(self.sun[to.since.date().isoformat()][about])
            if at.date() != to.since.date() or at.hour == at.minute == 0:         # so far north that it does not
                raise Trouble("the sun does not rise and set there that day")
            return f"The sun {'sets' if about == 'sunset' else 'rises'} at {self.clock(at)} {'today' if label == 'now' else on}{there}."
        if about in ("rain", "snow", "umbrella"):
            snow, take = about == "snow", "take one: " if about == "umbrella" else ""
            if today and (cur.code in SNOW if snow else cur.code > 50):
                return f"Yes, {take}it is {self.called(cur.code)}{there} right now."
            if label == "now":
                return f"No, it is not {'snowing' if snow else 'raining'}{there} right now. {'' if snow else self.rain(hours, alone=True)}".strip()
            chance, top = self.wet(hours, snow)
            if chance < 30:
                return f"No, {'no snow in sight' if snow else 'it should stay dry'}{there} {on}."
            what = "snow" if top.code in SNOW else "rain"
            return (f"Yes, {take}{what} is likely" if chance >= 60 else f"Maybe: there is a {chance} percent chance of {what}") + f"{there} {on}{'' if part and not today else ', ' + self.when(top)}."
        out = up(hours)
        if about == "coat":
            low = min([h.feels for h in out] + [cur.feels] * today)
            return f"{'Yes, a warm one' if low < 7 else 'Yes, a light one' if low < 16 else 'No, you will be fine without'}. It feels like {self.deg(low)} at the coldest{there} {on}."
        if about == "wind":
            top = cur.wind if label == "now" else max(h.wind for h in out)
            return f"{'Hardly any wind' if top < 12 else 'A light wind' if top < 29 else 'Quite windy' if top < 50 else 'Very windy'}{there} {on}, up to {self.fast(top)}."
        low, high, wet = min(h.warm for h in hours), max(h.warm for h in hours), self.rain(hours, not part or today)
        if label in ("now", "today"):
            feels = f", but it feels like {self.deg(cur.feels)}" if abs(cur.feels - cur.warm) >= 4 else ""
            line = f"It is {self.deg(cur.warm)}{'' if about == 'warm' else ' and ' + self.called(cur.code)}{there}{feels}."
            goes = "" if label == "now" else f"It gets up to {self.deg(high)} later" if high >= cur.warm + 2 else f"It goes down to {self.deg(low)} later" if low <= cur.warm - 3 else ""
            if about == "warm" or label == "now":
                return f"{line} {goes}." if goes else line
            return line + (f" {goes}, with {wet}." if goes and wet else f" {goes} and stays dry." if goes else " " + self.rain(hours, alone=True) if wet else " It stays dry.")
        return f"{lead}: {self.deg(low, high)}." if about == "warm" else f"{lead}: {self.deg(low, high)}, {self.about(hours)}{', with ' + wet if wet else ' and dry'}."

    def each(self, hours, label, there, about):
        """Several days: one by one if they are few, else from the coldest to the warmest, and the days with rain."""
        days = {}
        for h in hours:
            days.setdefault(h.at.date(), []).append(h)
        called = lambda d: d.strftime("%A") + (f" the {nth(d.day)}" if (d - min(days)).days > 6 else "")         # in ten days there are two Fridays
        name = lambda d: "today" if d == self.now().date() else called(d)
        both = lambda hs: self.deg(min(h.warm for h in hs), max(h.warm for h in hs))
        lead = f"{label[0].upper()}{label[1:]}{there}: "
        if about in ("rain", "snow", "umbrella"):
            chances = {d: self.wet(hs, about == "snow")[0] for d, hs in days.items()}
            sure, may = [name(d) for d in days if chances[d] >= 60], [name(d) for d in days if 30 <= chances[d] < 60]
            what = "snow" if about == "snow" else "rain"
            return f"{lead}{f'{what} is likely ' + listed(sure) + (', and possible ' + listed(may) if may else '') if sure else f'{what} is possible ' + listed(may) if may else f'no {what} in sight'}."
        if len(days) <= 3:
            out = []
            for d, hs in days.items():
                chance, top = self.wet(hs)
                out.append(f"{name(d)} {both(hs)}, " + (("snow" if top.code in SNOW else "rain") + (" likely" if chance >= 60 else " possible") if chance >= 30 else self.about(hs) + " and dry"))
            return lead + "; ".join(out) + "."
        likely = [d for d, hs in days.items() if self.wet(hs)[0] >= 60]
        what = "Snow" if likely and all(self.wet(days[d])[1].code in SNOW for d in likely) else "Rain"
        return f"{lead}{both(hours)}. " + (f"{what} is likely {'nearly every day' if len(likely) > len(days) - 2 else 'on ' + listed([called(d) for d in likely])}." if likely else "No day with much rain.")


class Weather:
    DO = {"weather"}
    PROMPT = '''
    {"do":"weather","day":"saturday","place":"Rome"}  the forecast. Give only the day and town they named
    '''
    BY = "Weather data by Open-Meteo.com"        # its licence wants this beside the answer

    def __init__(self, host):
        self.host, self.path = host, Path(host.data) / "weather.json"
        self.found, self.skies, self.silent = {}, {}, 0.0        # towns by what he called them, forecasts by position, when nobody answered
        self.credit = ""                        # what the last answer owes its source
        self.want = self.last = None            # what waits for "Which town are you in?", and what "and tomorrow?" is about, each with its time

    # ---- what is kept: his town, and that he knows about the service
    def kept(self):
        try:
            got = json.loads(self.path.read_text("utf-8"))
            town = got.get("town")
            return dict(town=town if isinstance(town, dict) and {"name", "full", "lat", "lon"} <= set(town) else None, knows=got.get("knows") is True, at=float(got.get("at") or 0))
        except (OSError, ValueError, AttributeError, TypeError):
            return dict(town=None, knows=False, at=0.0)

    def keep(self, **new):
        pc.keep(self.path, json.dumps({**self.kept(), "at": time.time(), **new}, ensure_ascii=False, indent=1))

    def town(self):
        """His town, for a question to the web: "near me" and "tonight" mean something then."""
        return (self.kept()["town"] or {}).get("full", "")

    def lately(self, since):
        """He wants everything from then on forgotten. False when another program holds the file."""
        self.found, self.skies, self.want, self.last = {}, {}, None, None
        try:
            if self.kept()["at"] >= since:
                self.path.unlink(missing_ok=True)
        except OSError:
            return False
        return True

    # ---- without a model
    def quick(self, text, window):
        text = re.sub(rf"\b(today|tomorrow|tonight|weekend|week|{'|'.join(WEEK)})'s\b", r"\1", text)
        if (m := SET.fullmatch(text)) and self.place(m[1] or m[2]):
            return Quick(do="weather", town=m[1] or m[2], aloud=True)
        if DROP.fullmatch(text):
            return Quick(do="weather", town="", aloud=True)
        if ABOUT.search(text) and (step := self.meant(text)) is not None:
            return Quick(step, do="weather", aloud=True)
        now = time.time()
        if self.want and now - self.want[0] < OPEN and not (any(rule.fullmatch(text) for rule, *_ in reflex.FIXED) or words.has_order(text) or words.is_stop(text) or words.only_answer(text)):
            m = REPLY.fullmatch(text)
            return Quick(self.want[1], do="weather", town=m[1], aloud=True) if m and len(m[1].split()) < 5 and self.place(m[1]) and not TALK.match(m[1]) else None
        if self.last and now - self.last[0] < GOES_ON and len(days := DAY.findall(text)) < 2:
            m = MORE.fullmatch((" ".join(DAY.sub(" ", text).split()) + " ").lstrip())
            if m and (days or m["by"] == "in") and (not m["town"] or self.place(m["town"])):         # "for John" is no town
                return Quick(self.last[1], **{k: v for k, v in dict(day=days[0] if days else "", place=m["town"]).items() if v}, do="weather", aloud=True)
        return None

    @staticmethod
    def place(name):
        """Could this be the name of a town? Whether it is one the service knows."""
        return len(name) < 50 and len(name.split()) < 6 and not NOWHERE.match(name) and not DAY.search(name) and not THING.fullmatch(name) and not words.trails(name)

    def meant(self, text):
        """The day, the town and what about it. Nothing unless every word of it is understood."""
        unit = re.search(r" in (?:degrees )?(celsius|fahrenheit)\b", text)
        if unit:
            text = text[:unit.start()] + text[unit.end():]
        days = DAY.findall(text)
        if len(days) > 1:
            return None
        rest, outside = re.subn(r" (?:outside|out there|outdoors)\b", "", " ".join(DAY.sub(" ", text).split()))
        m = IN.fullmatch(rest)
        for said, town in [(rest, None)] + ([(m["said"], m["town"])] if m else []):
            for rule, about, alone in RULES:
                if rule.fullmatch(said):
                    if about == "warm" and town and rest.endswith(" in here") and not outside:         # "the temperature in here" is that of the room
                        return None
                    town = None if town in HERE else town
                    more = days or outside or town and about != ""
                    if town and not self.place(town) or not alone and not more or not more and not town and re.match(r"(?:the )?(?:weather|forecast|temp)", said):       # "weather" alone is a button on many pages
                        return None
                    if town and "weather" not in said and re.search(r"forecast for ", rest):           # "the forecast for Tesla" may be about money
                        return None
                    if not days and re.match(r"is it (?:still )?(?:raining|pouring|drizzling|snowing)", said):
                        days = ["now"]
                    return {k: v for k, v in dict(day=days[0] if days else "", place=town, about=about, unit=unit and unit[1]).items() if v}
        return None

    # ---- the answer
    def serve(self, step, window):
        his, self.credit = isinstance(step, Quick), ""
        if his and len(tongue.parts(getattr(self.host.terppilot, "goal", "") or "")) > 1:
            raise Unsure("there is more to it than the weather")         # the brain does the whole of it, as before
        try:
            text = self.answer(step, his)
        except Trouble as e:
            if his:
                raise Unsure(str(e))            # then the brain takes it, as it did before there was this
            raise
        if tongue.code != "en":
            try:
                numbers = lambda t: sorted(re.findall(r"\d+", t))
                text = helper.ask(self.host, f"Say this to the user in {tongue.ALL[tongue.code]['english']}, with the same numbers and nothing else: {text}", lambda new: new and numbers(new) == numbers(text))["final"].strip() or text
            except Exception as e:              # better in English than not at all
                self.host.log("note", text=f"weather: {e!r}"[:200])
        if not his:                             # that is told, and not what the brain expected
            self.host.terppilot.report = " ".join(x for x in (self.host.terppilot.report, text) if x)
        return text

    def answer(self, step, his):
        if his and step.get("town") == "":
            self.keep(town=None)
            self.want = self.last = None
            return "Okay, I forgot your town."
        kept, want = self.kept(), {k: str(step[k]) for k in ("day", "about", "unit") if step.get(k)}
        name = " ".join(str(step.get("town") or step.get("place") or "").split())[:60]
        waits = bool(self.want and time.time() - self.want[0] < OPEN)
        home = bool(name) and (bool(his and step.get("town")) or not his and waits)
        if not name and not kept["town"]:
            self.want = time.time(), want
            return ("The weather comes from Open-Meteo, a service outside this PC. It gets the town and nothing else. " if parts.stays() and not kept["knows"] else "") + "Which town are you in? I keep it for next time."
        if not self.may(name, his, kept["knows"] or home and waits):
            return "Okay, I asked nobody."
        town = self.find(name) if name else kept["town"]
        if home:
            self.keep(town=town, knows=kept["knows"] or parts.stays())
            self.want = None
        sky = self.sky(town)
        if want.get("unit") in ("celsius", "fahrenheit"):
            sky.unit = dict(sky.unit, f=want["unit"] == "fahrenheit")
        text = sky.say(want.get("day"), want.get("about"), full=home or town.get("rare") and bool(name))
        self.last = time.time(), dict(want, **(dict(place=name) if name and not home else {}))
        return text

    def may(self, name, his, knows):
        """A name he did not say himself goes out only with his yes, because a page can want that, too. With every part on this PC so does the very first one."""
        front, heard = name.partition(",")[0], fold(self.host.said)         # the rest never goes out
        if not his and (words.strange(front, self.host.said)[0] or any(len(w) < 3 and w not in heard for w in fold(front).split())):
            yes = self.host.approve(f'Look up the weather in "{front}"', "That name goes to Open-Meteo.com")
        else:
            yes = knows or not parts.stays() or self.host.approve("Ask Open-Meteo.com for the weather", "A service outside this PC. It gets the town and nothing else")
        if yes and parts.stays() and not knows:
            self.keep(knows=True)
        return yes

    # ---- the service
    def get(self, url, **what):
        if time.time() - self.silent < AGAIN:
            raise Trouble("the weather service does not answer")
        got = []

        def fetch():
            try:
                got.append(ask(url, **what))
            except Exception as e:
                got.append(e)
        end, check = time.monotonic() + WAIT, getattr(self.host.terppilot, "check", int)
        threading.Thread(target=fetch, daemon=True).start()         # looking up an address has no time limit of its own, and his stop must not wait for it
        while not got and time.monotonic() < end:
            check()
            time.sleep(.01)
        try:
            if not got or isinstance(got[0], Exception):
                raise got[0] if got else TimeoutError("too slow")
            return got[0]
        except (OSError, ValueError, http.client.HTTPException) as e:      # no internet, too slow, or an answer that is none
            self.silent = time.time()
            self.host.log("note", text=f"weather: {e!r}"[:200])
            raise Trouble(parts.unsealed(e, "the weather service").rstrip(".") or "the weather service does not answer")

    def find(self, name):
        """The town of that name. The service knows names only, so what stands behind one is compared here: "London, Ontario", "Portland Maine"."""
        name = SHORT.get(fold(name), name)
        key = tongue.code, fold(name)
        if key in self.found:
            return self.found[key]
        if key[1] in STATES:
            raise Trouble(f"{name} is a whole state, so say which town")
        front, comma, back = name.partition(",")
        said = front.split()
        tries = [(front, fold(back))] + [(" ".join(said[:n]), fold(" ".join(said[n:]))) for n in range(len(said) - 1, max(len(said) - 3, 0), -1) if not comma]
        for first, where in tries:
            for lang in dict.fromkeys((tongue.code, "en")):
                there = self.get(TOWNS, name=first, count=30, language=lang).get("results") or []
                if there and not where and str(there[0].get("feature_code")).startswith("PCL") and fold(there[0]["name"]) == fold(first):
                    raise Trouble(f"{there[0]['name']} is a whole country, so say which town")
                many = lambda x: x.get("population") or 0
                hits = [x for x in there if str(x.get("feature_code")).startswith("PPL") and (not where or self.lies(x, where)) and self.named(x, first, many(x))]
                if hits:
                    most = max(hits, key=many)
                    x = most if many(most) > 5 * many(hits[0]) else hits[0]          # "Rio" is not Rio Branco
                    big = many(x)
                    if not where and any(y.get("feature_code") == "ISL" and fold(y["name"]) == fold(first) and many(y) > big for y in there):         # there is a town called Bali, but in India
                        raise Trouble(f"{first} is a whole island, so say which town")
                    part = x.get("admin1") if x.get("country_code") in ("US", "CA", "AU", "GB") else x.get("country")
                    self.found[key] = dict(name=x["name"], full=", ".join(dict.fromkeys(p for p in (x["name"], part) if p)), lat=round(x["latitude"], 2), lon=round(x["longitude"], 2),
                                           rare=bool(where) or big < 300_000 or any(fold(y["name"]) == fold(x["name"]) and many(y) > big / 3 for y in hits if y is not x))
                    return self.found[key]
        raise Trouble(f"I do not know a town called {name}")

    @staticmethod
    def named(x, said, people):
        """It also sends what only begins like that: Bathinda for "Bath", Greater Noida for "great". "Frankfurt am Main" and a big town with another name for it, like Munich for "Munchen", are what he means."""
        name, said = fold(x["name"]), fold(said)
        return name == said or said.isdigit() or name.startswith(said + " ") and people > 20_000 or not name.startswith(said) and people > 100_000

    @staticmethod
    def lies(x, where):
        """Is it in the state or country he said behind its name?"""
        where = {"uk": "united kingdom", "usa": "united states", "america": "united states", "d c": "district of columbia", "dc": "district of columbia"}.get(where, where)
        return where in {fold(x.get(k)) for k in ("admin1", "admin2", "country", "country_code")}

    def sky(self, town):
        """His summary of the day comes here as well, and never says where it asks."""
        if parts.stays() and not self.kept()["knows"]:
            raise Trouble("he does not know yet that the weather comes from outside this PC")
        at, now = (town["lat"], town["lon"]), time.time()
        self.skies = {k: v for k, v in self.skies.items() if now - v[0] < FRESH}
        if at not in self.skies:
            self.skies[at] = now, self.get(FORECAST, latitude=at[0], longitude=at[1], timezone="auto", forecast_days=AHEAD, current="temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
                                           hourly="temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m", daily="sunrise,sunset")
        try:
            sky, self.credit = Sky(self.skies[at][1], town, units()), self.BY
            return sky
        except (KeyError, TypeError, ValueError) as e:
            del self.skies[at]
            self.host.log("note", text=f"weather: {e!r}"[:200])
            raise Trouble("the weather service sent something I cannot read")

    def noted(self, goal, r):
        """A request is finished. If it was about something else, a word alone means no town and no day any more."""
        if not any(s.get("do") == "weather" for s in r.get("steps") or []):
            self.want = self.last = None

    def told(self, step):
        return self.credit or ("Forgot your town" if step.get("town") == "" else "Nothing was looked up")

    def around(self):
        return ""

    def stop(self):
        """Nothing of it goes on by itself."""

    def close(self):
        pass

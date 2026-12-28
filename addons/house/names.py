"""What Home Assistant knows of, which of it the user means, and what its state is called.

Names and states were written by other people and other programs. They are cut to one short line and never followed.
"""
import re
import unicodedata

ID = re.compile(r"([a-z0-9_]{1,60})\.([a-z0-9_]{1,200})")
FILL = {"the", "my", "our", "a", "an", "in", "of", "at", "all", "every", "please"}
# Where people are and what cameras see: only told when the user says exactly that name, never in a list or as a hint.
SECRET = {"person", "device_tracker", "camera", "image", "zone", "calendar", "todo", "proximity"}
TRACE = re.compile(r"geocoded|location|latitude|longitude|b?ssid|wi-?fi connection")
# Only ever read. A plug can drive a door as well, so its name counts too, unless it is the light at the door.
DOORS = {"lock", "cover", "valve", "alarm_control_panel", "siren"}
DOOR = re.compile(r"\b(?:un|dead|door)?lock|\b(?:front|back|side|garage)?doors?\b|\bgates?\b|garage|alarm|siren|valve|shutter|\bblinds?\b|opener|\bt[oü]r\b|haust[uü]r|t[uü]r[oö]ffner|\b(?:hof|garten|garagen|einfahrts|roll|schiebe)?tor\b|schloss|\bporte\b|portail|puerta")
# A code for the alarm or a password that somebody keeps there. It is never told, whoever asks
KEPT = re.compile(r"passw|passcode|passphrase|kennwort|\bpin\b|token|secret|\b(?:alarm|door|lock|entry|access|gate|garage|user|guest|security|master) ?codes?\b|\b(?:api|private) key\b")
CLASSES = dict(door=("open", "closed"), garage_door=("open", "closed"), window=("open", "closed"), opening=("open", "closed"), lock=("unlocked", "locked"),
               motion=("sees motion", "sees no motion"), occupancy=("occupied", "not occupied"), presence=("there", "not there"), moisture=("wet", "dry"),
               smoke=("reports smoke", "reports no smoke"), gas=("reports gas", "reports no gas"), carbon_monoxide=("reports carbon monoxide", "reports no carbon monoxide"),
               battery=("low", "not low"), battery_charging=("charging", "not charging"), connectivity=("connected", "not connected"), problem=("reports a problem", "reports no problem"),
               safety=("unsafe", "safe"), heat=("hot", "not hot"), cold=("cold", "not cold"), plug=("plugged in", "unplugged"), running=("running", "not running"),
               vibration=("shaking", "still"), sound=("hears something", "hears nothing"), tamper=("reports tampering", "reports no tampering"), update=("has an update", "is up to date"))
# What people call a thing, though it is not in its name: "bedroom light" for a lamp called Bedroom.
CALLED = {"light": "light lamp", "switch": "switch plug", "fan": "fan", "lock": "lock", "climate": "thermostat heating temperature", "outlet": "outlet plug socket", "temperature": "temperature",
          "humidity": "humidity", "garage": "garage door", "garage_door": "garage door", "door": "door", "gate": "gate", "window": "window", "blind": "blind", "shade": "shade", "curtain": "curtain", "shutter": "shutter"}


def clean(text, most=60):
    """One short line without anything that is not shown."""
    text = "".join(" " if unicodedata.category(x)[0] in "CZ" else x for x in str(text)[:500])
    text = " ".join(text.replace('"', "'").split())
    return text if len(text) <= most else text[:most - 1].rstrip() + "…"


def normal(word):
    """Lights and light are the same word."""
    word = unicodedata.normalize("NFKC", str(word or "")).casefold().strip()
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def bare(name):
    """The words of a name that count."""
    text = re.sub(r"['’]s\b", "", unicodedata.normalize("NFKC", str(name or "")).casefold())
    return {normal(w) for w in re.split(r"[\W_]+", text) if w and w not in FILL}


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e9


class Thing:
    """One entity, as /api/states tells it."""

    def __init__(self, id, state, more):
        self.id, self.state, self.more = id, state, more
        self.domain, _, short = id.partition(".")
        name = more.get("friendly_name")
        self.name = clean(name) if isinstance(name, str) and bare(name) else short.replace("_", " ")[:60]       # the id only without a name: a lamp that moved often keeps the id of its old room
        self.group = more.get("entity_id") if isinstance(more.get("entity_id"), list) else []
        self.sort = more.get("device_class") if isinstance(more.get("device_class"), str) else ""
        self.words = bare(self.name)
        self.call = set(" ".join(CALLED.get(x, "") for x in (self.domain, self.sort)).split())
        both = f"{self.name} {short.replace('_', ' ')}".casefold()
        self.secret = self.domain in SECRET or bool(TRACE.search(both))
        self.guarded = self.domain in DOORS or self.domain == "switch" and bool(DOOR.search(both)) and not re.search(r"\b(?:lights?|lamps?)\b", self.name.casefold())
        self.kept = self.domain in ("sensor", "text", "input_text", "input_number", "number") and (more.get("mode") == "password" or bool(KEPT.search(both)))
        self.lost, self.guessed = state in ("unavailable", "unknown"), more.get("assumed_state") is True
        self.dims = more.get("supported_color_modes") != ["onoff"]
        self.kind = self.which()
        self.word = self.state_word()

    def which(self):
        """light, switch, fan, door, window, lock, temperature, humidity, or nothing."""
        if self.domain in ("light", "switch", "fan", "lock"):
            return self.domain
        if self.domain in ("binary_sensor", "cover"):
            return dict(door="door", garage_door="door", garage="door", gate="door", window="window", lock="lock").get(self.sort, "")
        if self.domain == "sensor" and self.sort in ("temperature", "humidity"):
            return self.sort
        return "temperature" if self.domain == "climate" and number(self.more.get("current_temperature")) else ""

    def state_word(self):
        if self.lost:
            return ""
        if self.domain == "binary_sensor" and self.state in ("on", "off"):
            return CLASSES.get(self.sort, ("on", "off"))[self.state == "off"]
        return clean(self.state.replace("_", " ") if self.domain != "sensor" else self.state)

    @property
    def bright(self):
        b = self.more.get("brightness")
        return round(b * 100 / 255) if number(b) and self.state == "on" else None

    def says(self):
        """What comes after its name."""
        if self.lost:
            return "cannot be reached right now" if self.state == "unavailable" else "has not said anything yet"
        if self.kept:
            return "holds a code or a password, so I do not say it"
        if self.domain in ("person", "device_tracker"):
            return dict(home="is at home", not_home="is away").get(self.state, f"is at {self.word}")
        if self.domain == "climate":
            now, goal = self.more.get("current_temperature"), self.more.get("temperature")
            return (f"measures {now} degrees, " if number(now) else "") + (f"is set to {goal} degrees, " if number(goal) else "") + f"mode {self.word}"
        if self.domain == "sensor" and isinstance(self.more.get("unit_of_measurement"), str):
            return f"is {self.word} {clean(self.more['unit_of_measurement'], 12)}"
        if self.bright is not None:
            return f"is on, at {self.bright} percent"
        at = self.more.get("current_position")
        text = self.word if re.match(r"(?:sees|reports|hears|has|is) ", self.word) and self.domain == "binary_sensor" else f"is {self.word}"
        return text + (f", at {at} percent" if self.domain == "cover" and self.state == "open" and number(at) and at < 100 else "")

    def took(self, act, to=None):
        """Is it as it was asked for? A bulb rounds a little."""
        return self.state == "on" and self.bright is not None and abs(self.bright - to) <= 2 if act == "dim" else self.state == act

    def tier(self, name):
        """How well it fits: 0 is its name, 1 its name and what kind of thing it is, 2 one with more in its name. None: not at all."""
        want = bare(name)
        if not want:
            return None
        if want == self.words or str(name).strip() == self.id:
            return 0
        if self.secret:
            return None
        if want - self.call == self.words:         # not the other way round: the living room is more than its lamp
            return 1
        return 2 if want <= self.words | self.call else None


def things(got):
    """What of the answer can be used. An id that is none would end up in an address."""
    found = [Thing(x["entity_id"], x["state"], x["attributes"] if isinstance(x.get("attributes"), dict) else {}) for x in got
             if isinstance(x, dict) and isinstance(x.get("entity_id"), str) and ID.fullmatch(x["entity_id"]) and isinstance(x.get("state"), str)]
    held, more = {x.id for x in found if x.guarded}, True
    while more:                                 # a group of plugs with the garage opener in it opens the garage, and so does a group with that group in it
        more = [x for x in found if not x.guarded and any(isinstance(i, str) and (i in held or i.partition(".")[0] in DOORS) for i in x.group)]
        for x in more:
            x.guarded = True
            held.add(x.id)
    return found


def pick(found, name):
    """Those that fit best, all equally well."""
    rated = [(x.tier(name), x) for x in found]
    best = min((t for t, _ in rated if t is not None), default=None)
    return [x for t, x in rated if t == best] if best is not None else []


def listed(found):
    """Without the groups whose lamps are all in the list themselves, or they would count twice."""
    ids = {x.id for x in found if not x.group}
    return [x for x in found if not (x.group and all(isinstance(i, str) and i in ids for i in x.group))]

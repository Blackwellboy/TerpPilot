"""Lights, heating, blinds, doors and locks through the user's own Home Assistant. house.py talks to it; this finds what is meant, asks, and reads back.

What needs no yes stands in FREE. Everything else is asked about, so a kind of device that nobody thought of is asked about too.
What things are called there is only data: it is compared with what the user said, and told."""
import re
import threading
import time
import unicodedata

from .house import Slow, House

# What each word may work, and how it is said.
MAIN = {"light", "switch", "fan", "climate", "media_player", "humidifier", "siren", "remote", "water_heater"}
RUNS = dict(scene="scene.turn_on", script="script.turn_on", automation="automation.trigger", button="button.press", input_button="input_button.press")
ON = {**{d: f"{d}.turn_on" for d in (*MAIN, "input_boolean")}}
WORK = dict(
    on=ON, off={d: s.replace("turn_on", "turn_off") for d, s in ON.items()}, dim=dict(light="light.turn_on"),
    temperature=dict(climate="climate.set_temperature"), position=dict(cover="cover.set_cover_position"),
    open=dict(cover="cover.open_cover", valve="valve.open_valve"), close=dict(cover="cover.close_cover", valve="valve.close_valve"), halt=dict(cover="cover.stop_cover"),
    lock=dict(lock="lock.lock"), unlock=dict(lock="lock.unlock"), run=RUNS,
    disarm=dict(alarm_control_panel="alarm_control_panel.alarm_disarm"), arm_home=dict(alarm_control_panel="alarm_control_panel.alarm_arm_home"), arm_away=dict(alarm_control_panel="alarm_control_panel.alarm_arm_away"))
ORDER = dict(on="Turn on", off="Turn off", dim="Dim", temperature="Set the temperature of", position="Move", open="Open", close="Close", halt="Stop", lock="Lock", unlock="Unlock", run="Run", disarm="Disarm", arm_home="Arm for home", arm_away="Arm for away")
# Nobody is asked about these. A switch is not among them: nobody knows what hangs on it. A cover only when it says it hangs in front of a window.
HANGS = {"blind", "curtain", "shade", "shutter", "awning"}
# Many a garage door calls itself a shutter, so one that is named like a door is asked about whatever it says it is.
DOORS = re.compile(r"garage|door|gate|puerta|porte|portail|porton|cancell|cochera|(?:tor|tur|tuer)e?$")
FREE = {(d, act) for d, acts in dict(light="on off dim", fan="on off", climate="temperature", lock="lock", cover="halt").items() for act in acts.split()}

# The words for a kind of thing, which need not stand in its name.
KINDS = dict(light="light lamp licht lampe luz lampara lumiere lampe luce lampada", switch="switch plug outlet socket", climate="heating heater heat thermostat radiator temperature climate heizung termostato calefaccion chauffage",
             lock="lock", fan="fan", scene="scene", script="script", automation="automation", valve="valve", alarm_control_panel="alarm", cover="cover")
KINDS = {k: set(v.split()) for k, v in KINDS.items()}
SHAPES = dict(blind="blind shade roller", shade="shade blind roller", shutter="shutter roller blind", curtain="curtain drape", awning="awning", garage="garage door", garage_door="garage door", door="door", gate="gate", window="window")
SHAPES = {k: set(v.split()) for k, v in SHAPES.items()}
KIND = set().union(*KINDS.values(), *SHAPES.values())
SMALL = set("the a an my our in of at on please this that der die das im in el la los las en le les il".split())
EVERY = {"all", "every", "both"}
OPENS = {"door", "window", "garage_door", "opening"}
GONE = {"unavailable", "unknown"}


def raw(text):
    """The words that count, in small letters and without accents."""
    flat = "".join(c for c in unicodedata.normalize("NFKD", str(text).casefold()) if not unicodedata.combining(c))
    return [w for w in re.findall(r"\w+", flat.replace("'s ", " ").replace("_", " ")) if w not in SMALL]


def one(word):
    return "switch" if word == "switches" else word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def several(words):
    return any(one(w) != w and one(w) in KIND for w in words)


def clean(text):
    """A name from there, with nothing in it that could pass for the question around it."""
    return " ".join(re.sub(r"[^\w\s'.,&+()-]", " ", str(text)).split())[:50]


class Thing:
    def __init__(self, s, room=""):
        self.id, self.state, self.has = s["entity_id"], str(s.get("state")), s["attributes"]
        self.domain, self.shape, self.room = self.id.split(".")[0], clean(self.has.get("device_class") or ""), clean(room)
        self.name = clean(self.has.get("friendly_name") or "") or self.id.split(".")[1].replace("_", " ")
        self.parts = []                         # of a group: what is in it. None is one that nothing is known about
        self.raw = raw(self.name)
        self.words, self.kind = {one(w) for w in self.raw}, KINDS.get(self.domain, set()) | SHAPES.get(self.shape, set())
        self.place = {one(w) for w in raw(room)}

    def full(self):
        return self.name + (f" in {self.room}" if self.room and not self.place <= self.words else "")

    def free(self, act):
        return self.alone(act) and all(p and p.alone(act) for p in self.parts)

    def alone(self, act):
        if self.domain == "cover" and act != "halt" and any(DOORS.search(w) for w in (*self.raw, *raw(self.room), *raw(self.id.split(".")[1]))):
            return False
        return (self.domain, act) in FREE or self.domain == "cover" and self.shape in HANGS and act in ("open", "close", "position")

    def says(self):
        """How it is, in words."""
        x, d, unit = self.state, self.domain, self.has.get("unit_of_measurement")
        if x in GONE:
            return "cannot be reached, so I do not know" if x == "unavailable" else "does not say how it is"
        if d == "binary_sensor":
            x = ("open" if x == "on" else "closed") if self.shape in OPENS else ("unlocked" if x == "on" else "locked") if self.shape == "lock" else f"{self.shape.replace('_', ' ')}: {'yes' if x == 'on' else 'no'}" if self.shape else x
        elif d == "climate":
            now, to = self.has.get("current_temperature"), self.has.get("temperature")
            x = ("off" if x == "off" else f"on ({x})") + (f", set to {number(to)}" if number(to) else "") + (f", {number(now)} degrees now" if number(now) else "")
        elif d == "light" and x == "on" and percent(self) is not None:
            x = f"on at {percent(self)} percent"
        elif d == "cover" and x == "open" and isinstance(self.has.get("current_position"), int) and self.has["current_position"] < 100:
            x = f"{self.has['current_position']} percent open"
        elif d in RUNS:
            return "is there"
        elif unit:
            x += f" {str(unit)[:12]}"
        x = " ".join(x.replace("_", " ").split())[:80]
        return x if d == "binary_sensor" and ":" in x else f"is {x}"


def number(x):
    return f"{x:g}" if isinstance(x, (int, float)) and not isinstance(x, bool) else ""


def percent(t):
    b = t.has.get("brightness")
    return max(1, round(b / 2.55)) if isinstance(b, (int, float)) and b > 0 else None


def listed(names, most=6, last="or"):
    names = list(dict.fromkeys(names))
    more = len(names) - most
    if more > 0:
        return ", ".join(names[:most]) + f" and {more} more"
    return f" {last} ".join(x for x in (", ".join(names[:-1]), names[-1]) if x)


class Which(RuntimeError):
    def __init__(self, name, things):
        super().__init__(f"there is more than one that could be {' '.join(name.split())[:50]!r}. Which one: {listed(t.full() for t in things)}?")
        self.ids = {t.id for t in things}


def find(things, name, all=False):
    """The things that are meant. Several only when several were asked for; otherwise Which says between what."""
    said = raw(name)
    all, said = all or bool(EVERY & set(said)), [w for w in said if w not in EVERY]
    want = {one(w) for w in said}
    if not want:
        raise RuntimeError("say which thing in your home you mean")
    exact = [t for t in things if t.raw == said]
    if len(exact) == 1 and not (all and several(said)):
        return exact
    room = [t for t in things if t.place and want & t.kind and want - t.kind == t.place]
    if room and (all or several(said)) and len({t.domain for t in room}) == 1:
        return room
    if exact:
        raise Which(name, exact)
    fits = [t for t in things if t.words == want] if not several(said) else []
    fits = fits if len(fits) == 1 else [t for t in things if want <= t.words | t.kind | t.place]
    if not fits:
        near = [t.full() for t in things if want & (t.words | t.place) - KIND] or [t.full() for t in things if want & (t.words | t.kind)]
        raise RuntimeError(f"nothing in your Home Assistant that I could use for this is called {' '.join(name.split())[:50]!r}" + (f". There is {listed(near, last='and')}" if near else ""))
    if len(fits) == 1 or all and len({t.domain for t in fits}) == 1:
        return fits
    raise Which(name, fits)


def reached(was, now, act, to):
    """Is it as it should be? "moving": on its way. None: not, or not yet."""
    x, h = now.state, now.has
    if act == "run":
        new = (x, h.get("last_triggered")) != (was.state, was.has.get("last_triggered"))
        return "there" if new and x != "unavailable" else None
    if act == "dim":
        return "there" if x == "on" and isinstance(h.get("brightness"), (int, float)) and abs(h["brightness"] - 2.55 * to) <= 4 else None
    if act == "temperature":
        return "there" if isinstance(h.get("temperature"), (int, float)) and abs(h["temperature"] - to) <= .5 else None
    if act == "position":
        if isinstance(h.get("current_position"), (int, float)) and abs(h["current_position"] - to) <= 3:
            return "there"
        return "moving" if x in ("opening", "closing") else None
    if act == "halt":
        return "there" if x not in ("opening", "closing", *GONE) else None
    if act == "open" and x == "open" and isinstance(p := h.get("current_position"), (int, float)) and p < 95:      # "open" is said from the first gap on
        return "moving" if isinstance(q := was.has.get("current_position"), (int, float)) and p > q else None
    if act == "on":
        return "there" if x not in ("off", *GONE) else None
    good, going = dict(off=("off", ""), open=("open", "opening"), close=("closed", "closing"), lock=("locked", "locking"), unlock=("unlocked open", "unlocking opening"), disarm=("disarmed", "disarming"),
                       arm_home=("armed_home", "arming pending"), arm_away=("armed_away", "arming pending"))[act]
    return "there" if x in good.split() else "moving" if x in going.split() else None


class Addon:
    DO = {"home"}
    PROMPT = """
    {"do":"home","act":"look","name":"garage door"}      how something in the user's home is. The user is told by itself
    {"do":"home","act":"off","name":"office lights"}     on, off, open, close, halt (a blind or door that moves), lock, unlock, run (a scene or script), disarm, arm_home, arm_away
    {"do":"home","act":"temperature","name":"bedroom","to":20}   also "dim" for a light and "position" for a blind, "to" in percent
    For lights, heating, blinds, doors, locks, sensors and scenes in the house, never for this PC: its own screen, sound and windows are not in there.
    "name" is what the user said, with the room and the kind, in their words. Only add "all":true if they said all.
    When it answers that there is more than one, end with ask and give the names. Never pick one yourself. Use the full name they choose.
    One step for each thing. End with done and no expect: it is read back for you.
    """

    def __init__(self, host):
        self.host, self.house = host, House(host.data)
        self.halted, self.known, self.held = threading.Event(), [], ("", set(), 0)
        self.patience = 6                       # seconds for a device to do it

    # ---- finding
    def things(self):
        rooms = self.house.rooms()
        self.known = [Thing(s, rooms.get(s["entity_id"], "")) for s in self.house.states()]
        there = {t.id: t for t in self.known}
        for t in self.known:
            t.parts = self.inside(t, there)
        return self.known

    def inside(self, t, there):
        """What a group works in the end, also through groups in it."""
        got, seen, left = [], {t.id}, [t]
        while left:
            ids = left.pop().has.get("entity_id")
            for id in ids if isinstance(ids, list) else []:
                if str(id) not in seen:
                    seen.add(str(id))
                    p = there.get(str(id))
                    got.append(p)
                    left += [p] if p else []
        return got

    def meant(self, act, name, all):
        there, work = self.things(), WORK[act]
        those = [t for t in there if t.domain in work]
        if act not in ("on", "off"):
            return find(those, name, all)
        try:                                    # "turn on movie night" can be a scene, but only when no lamp is called that
            return find([t for t in those if t.domain in MAIN], name, all)
        except Which:
            raise
        except RuntimeError:
            more = [t for t in there if t.domain == "input_boolean" or act == "on" and t.domain in ("scene", "script")]
            try:
                return find(more, name, all)
            except Which:
                raise
            except RuntimeError:
                pass
            raise

    # ---- doing
    def serve(self, step, window):
        act, name = str(step.get("act") or "look"), str(step.get("name") or "")
        if act == "look":
            return self.look(name, step.get("all") is True)
        if act not in WORK:
            raise RuntimeError(f"your home cannot {act[:20]!r}")
        self.halted.clear()
        said = self.host.said
        to = self.amount(act, step.get("to"))
        try:
            those = self.meant(act, name, step.get("all") is True)
        except Which as e:
            self.hold(said, e.ids)
            raise
        if act in ("on", "off") and those[0].domain in ("scene", "script"):
            act = "run"
        if self.holds(said) & {t.id for t in those}:       # not the planner's to pick, and a no stays a no
            raise RuntimeError("that was asked already and is open or was refused, so nothing more was done. It waits for what you say next")
        gone = [t for t in those if t.state == "unavailable"]
        those = [t for t in those if t not in gone]
        if not those:
            raise RuntimeError(f"{listed([t.name for t in gone], last='and')} cannot be reached by Home Assistant right now")
        self.able(those, act, to)
        ask = [t for t in those if not t.free(act)]
        if ask and act != "run" and all(reached(t, t, act, to) == "there" and not t.has.get("assumed_state") for t in those):
            return self.report(those, gone, act, already=True)
        if ask and not self.agreed(those, act, to):
            self.hold(said, {t.id for t in those})
            return "Left as it was."
        if self.halted.is_set():
            raise RuntimeError("stopped before anything was changed")
        self.order(those, act, to)
        return self.report(self.back(those, act, to), gone, act)

    def hold(self, said, ids):
        self.held = said, ids | self.holds(said), time.monotonic()

    def holds(self, said):
        """What waits for the user's next words. The same words again a minute later are new ones."""
        return self.held[1] if self.held[0] == said and time.monotonic() - self.held[2] < 60 else set()

    def amount(self, act, to):
        if act not in ("dim", "temperature", "position"):
            return None
        try:
            to = float(to)
        except (TypeError, ValueError):
            to = float("nan")
        if not (-50 <= to <= 250 if act == "temperature" else 0 <= to <= 100):
            raise RuntimeError("say how many degrees" if act == "temperature" else "say how much, from 0 to 100 percent")
        return to

    def able(self, those, act, to):
        """What can be known not to work before anybody is asked."""
        for t in those:
            if act in ("unlock", "lock", "disarm", "arm_home", "arm_away") and t.has.get("code_format") and not (act.startswith("arm") and t.has.get("code_arm_required") is False):
                raise RuntimeError(f"{t.name} wants a code, and I do not take codes. Do that in Home Assistant itself")
            low, high = t.has.get("min_temp"), t.has.get("max_temp")
            if act == "temperature" and number(low) and number(high) and not low <= to <= high:
                raise RuntimeError(f"{t.name} can only be set from {number(low)} to {number(high)} degrees")

    def agreed(self, those, act, to):
        what = f"{ORDER[act]} {', '.join(self.card(t, act) for t in those)}" + (f" to {to:g}{' degrees' if act == 'temperature' else ' percent'}" if to is not None else "") + ", in Home Assistant"
        if len(what) > 200:
            raise RuntimeError(f"those are {len(those)} at once, too many to ask about in one question. Name fewer")
        return self.host.approve(what, those[0].name)

    def card(self, t, act):
        """Its name was given by somebody, so what it is stands beside it."""
        return f'"{t.full()}" ({(t.shape or t.domain).replace("_", " ")}{self.group(t, act)})'

    def group(self, t, act):
        parts = sorted(t.parts, key=lambda p: bool(p and p.alone(act)))        # what the question is about comes first
        return " group with " + listed([p.name if p else "something unknown" for p in parts], 4, "and") if parts else ""

    def order(self, those, act, to):
        off = act == "dim" and to < 1
        more = dict(brightness_pct=round(to)) if act == "dim" and not off else dict(temperature=to) if act == "temperature" else dict(position=round(to)) if act == "position" else {}
        for d in dict.fromkeys(t.domain for t in those):
            try:
                self.house.do("light.turn_off" if off else WORK[act][d], [t.id for t in those if t.domain == d], **more)
            except Slow:
                pass                            # the order is there; what came of it is read back

    def back(self, those, act, to):
        """Looks until every one is as it should be. Gives [(thing as it is now, how far it got)]."""
        if act == "dim" and to < 1:
            act = "off"
        end, left, out = time.monotonic() + self.patience, list(those), {}
        while left:
            for was in list(left):
                try:
                    s = self.house.state(was.id)
                except RuntimeError as e:
                    raise RuntimeError(f"the order went out, but how {was.name} is now could not be read: {e}") from None
                now = Thing({**s, "entity_id": was.id, "attributes": s.get("attributes") or {}}, was.room)
                out[was.id] = now, reached(was, now, act, to)
                if out[was.id][1] == "there":
                    left.remove(was)
            if time.monotonic() > end or left and self.halted.wait(.3):
                break
        return [out[t.id] for t in those]

    def report(self, got, gone, act, already=False):
        if already:
            return f"Nothing to do: {listed([f'{t.name} {t.says()}' for t in got], last='and')}."
        bad = [t for t, how in got if not how]
        text = ""
        if len(got) > len(bad):
            for what in ("there", "moving"):
                some = [t for t, how in got if how == what]
                if some and act == "run":
                    text += f"Home Assistant ran {listed([t.name for t in some], last='and')}. "
                elif len(some) > 3 and len({t.says() for t in some}) == 1:
                    text += f"{len(some)} are {some[0].says().removeprefix('is ')}: {listed([t.name for t in some], last='and')}. "
                else:
                    text += "".join(f"{t.name} {t.says()}{', still on its way' if what == 'moving' else ''}. " for t in some)
            if act == "temperature":
                text += "".join(f"{t.name} is switched off, so it does not heat. " for t, how in got if how and t.state == "off")
            if any(how and t.has.get("assumed_state") for t, how in got):
                text += "Home Assistant only assumes that: the device does not report back. "
        if act == "run" and bad:
            text += f"Home Assistant does not show that it ran {listed([t.name for t in bad], last='and')}. "
        elif bad:
            text += "It did not take: " + ", ".join(f"{t.name} {t.says()}" for t in bad[:6]) + ". "
        if gone:
            text += f"{listed([t.name for t in gone], last='and')} cannot be reached. "
        if bad or gone:
            raise RuntimeError(text.strip().rstrip("."))
        return text.strip()

    # ---- looking
    def look(self, name, all):
        there, words = self.things(), raw(name)
        try:
            got = find(there, name, all)
        except Which as e:                      # looking changes nothing, so a few are simply told
            got = [t for t in there if t.id in e.ids]
        many = all or several(words) or bool(EVERY & set(words))
        if len(got) > (3 if many else 5):
            if not many:
                raise Which(name, got)
            on = [t for t in got if t.says().startswith(("is on", "is open", "is unlocked", "is opening"))]
            dark = [t for t in got if t.state in GONE]
            return f"Of {len(got)}, {len(on) or 'none'} {'is' if len(on) == 1 else 'are'} on or open" + (f": {listed([t.name for t in on], 12, 'and')}" if on else "") + "." + (f" {len(dark)} cannot be read." if dark else "")
        return " ".join(f"{t.full()} {t.says()}." for t in got)

    def quick(self, text, window):
        """Only what is certain: lights by name, once it has seen what is there."""
        if not self.known:
            return None
        m = re.fullmatch(r"(?:turn|switch) (on|off) (?:the |my )?([\w' -]{2,40}?)|(?:turn|switch) (?:the |my )?([\w' -]{2,40}?) (on|off)", text)
        name = m and (m[2] or m[3])
        if not m or not KINDS["light"] & {one(w) for w in raw(name)}:
            return None
        act = m[1] or m[4]
        try:
            got = find([t for t in self.known if t.domain in MAIN], name)
        except RuntimeError:
            return None
        return dict(do="home", act=act, name=name) if all(t.domain == "light" for t in got) else None

    def way_back(self, step):
        """A look changes nothing, so "undo that" is about what was done before it."""
        return {} if str(step.get("act") or "look") == "look" else None

    def told(self, step):
        act = str(step.get("act") or "look")
        name = str(step.get("name") or "your home")[:40]
        return f"Looked at {name}" if act not in WORK else f"{ORDER[act]}: {name}"

    def stop(self):
        self.halted.set()

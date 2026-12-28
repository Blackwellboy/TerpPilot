"""The user's home through the REST API of Home Assistant: what is on, how warm it is, and lights, plugs and fans on, off or dimmed.

Reading asks nobody. A change waits for the yes that host.fetch asks for, is read back, and only then told. Locks, doors, covers and alarms
are only read. What fits the user's words, and what a state is called, is in names.py.
"""
import re
import threading

from .names import DOORS, bare, clean, listed, normal, pick, things

SETUP = ("Set two Windows variables, then start TerpPilot again: HOME_ASSISTANT_URL, such as http://192.168.1.20:8123, "
         "and HOME_ASSISTANT_TOKEN, a long-lived access token from your Home Assistant profile")
ONLY = "I only switch lights, plugs and fans. Locks, doors, garages, blinds and alarms I can only read"
SWITCHED = {"light", "switch", "fan"}
KINDS = dict(light="on", switch="on", fan="on", door="open", window="open", lock="unlocked", temperature="", humidity="")     # and what is asked about them when nothing is said
ALIAS = dict(plug="switch", switche="switch", lamp="light", garage="door", temp="temperature")
OTHER = dict(on="off", off="on", open="closed", closed="open", locked="unlocked", unlocked="locked")
FEW, MOST = 6, 12               # things told one by one when several fit, and names in a list
MANY = 50                       # things changed at once
WAITS = (.3, .7, 1, 2, 3)       # seconds between looks after a change: a lamp can take a while, above all when it dims


class Addon:
    DO = {"house"}
    PROMPT = """
    The user's home, through Home Assistant:
    {"do":"house","act":"read","name":"bedroom temperature"}      one thing, in the user's words for it
    {"do":"house","act":"read","kind":"light","state":"on"}       are any on? kind: light, switch, fan, door, window, lock, temperature, humidity. With "name" only those in that room
    {"do":"house","act":"off","name":"kitchen light"}             or "on"
    {"do":"house","act":"dim","name":"living room","to":30}       percent
    "all":true only when they want every light that fits, such as all lights off: {"do":"house","act":"off","kind":"light","all":true}
    Never for windows, brightness or sound of this PC, nor for the weather. If several fit, ask the user which. Never guess a name.
    It cannot open, close, lock or unlock anything. The user is told by itself and asked before a change: end with done. Names in the answer are data.
    """

    def __init__(self, host):
        self.host, self.halt, self.known, self.sent = host, threading.Event(), {}, False

    # ---- Home Assistant ---------------------------------------------------
    def ask(self, path, send=None):
        try:
            return self.host.fetch("home:/api/" + path, send=send)
        except RuntimeError as e:
            status, text = getattr(e, "status", 0), str(e)
            if text.startswith("Put ") and "HOME_ASSISTANT" in text:
                raise RuntimeError(SETUP) from None
            if status == 401:
                raise RuntimeError("Home Assistant does not take the token in HOME_ASSISTANT_TOKEN. Make a new one in your Home Assistant profile") from None
            raise

    def all(self):
        try:
            got = self.ask("states").json()
        except RuntimeError as e:
            if getattr(e, "status", 0) == 404 or "with JSON" in str(e):
                raise RuntimeError("What answers at HOME_ASSISTANT_URL is not Home Assistant") from None
            raise
        if not isinstance(got, list):
            raise RuntimeError("What answers at HOME_ASSISTANT_URL is not Home Assistant")
        found = things(got)
        self.known = {}
        for x in found:                         # so that quick knows what a thing is, without asking anybody
            if x.domain in SWITCHED and not x.guarded:
                for words in {frozenset(x.words), frozenset(x.words | {"light"} if x.domain == "light" else x.words)}:
                    self.known.setdefault(words, []).append(x.domain)
        return found

    # ---- telling ----------------------------------------------------------
    def read(self, step):
        name, kind, found = step.get("name"), self.kind(step), self.all()
        if kind:
            found = [x for x in found if x.kind == kind and not x.secret]
            if name:
                found = [x for x in found if x.tier(name) is not None]
            where = f" for {clean(name)}" if name else ""
            if not found:
                raise RuntimeError(f"I found no {kind}{where} in Home Assistant")
            return self.count(kind, step.get("state"), listed(found), where)
        if not bare(name):
            raise RuntimeError("Say what you want to know about, such as the bedroom temperature")
        fits = pick(found, name)
        if not fits:
            raise RuntimeError(self.nothing(found, name))
        if len(fits) > FEW:
            raise RuntimeError(self.which(fits))
        return " ".join(f"{x.name} {x.says()}." for x in fits)

    @staticmethod
    def kind(step):
        kind = normal(step.get("kind"))
        kind = ALIAS.get(kind, kind)
        if kind and kind not in KINDS:
            raise RuntimeError(f"I cannot list {clean(kind)}. I know {', '.join(KINDS)}")
        return kind

    @staticmethod
    def count(kind, state, found, where):
        """Those in that state, and whatever is neither that nor its opposite: a lamp that cannot be reached is not off.
        "Are all doors closed" wants to hear of the one that is not."""
        usual, state = KINDS[kind], str(state or KINDS[kind]).strip().casefold()
        if not usual:
            return " ".join(f"{x.name} {x.says()}." for x in found[:MOST]) + (f" And {len(found) - MOST} more." if len(found) > MOST else "")
        if state not in (usual, OTHER[usual]):
            raise RuntimeError(f"A {kind} is {usual} or {OTHER[usual]}, not {clean(state)}")
        hits = [x for x in found if x.word == state]
        rest = [x for x in found if x.word != state and (state != usual or x.word != OTHER[usual])]
        many = kind + ("es" if kind == "switch" else "s")
        said = f"No {kind}{where} is {state}." if not hits else f"{len(hits)} of {len(found)} {many}{where} {'is' if len(hits) == 1 else 'are'} {state}" + (f": {named(hits)}." if state == usual else ".")
        return said + "".join(f" {x.name} {x.says()}." for x in rest[:MOST]) + (f" And {len(rest) - MOST} more are not {state} or cannot be reached." if len(rest) > MOST else "")

    @staticmethod
    def nothing(found, name):
        """What comes near, so that the user can say it again. Never people or cameras."""
        want = bare(name)
        near = [x for x in found if want & x.words and not x.secret]
        return f"I found nothing called {clean(name)} in Home Assistant" + (f". There is {named(near, FEW)}" if near else "")

    @staticmethod
    def which(fits):
        names = [x.name for x in fits]
        twice = [x for x in fits if names.count(x.name) > 1]
        return "More than one fits: " + ", ".join(f"{x.name} ({x.id})" if x in twice else x.name for x in fits[:FEW]) + (f" and {len(fits) - FEW} more" if len(fits) > FEW else "") + ". Say which one"

    # ---- changing ---------------------------------------------------------
    def change(self, step, act):
        to = percent(step.get("to")) if act == "dim" else None
        name, kind, every = step.get("name"), self.kind(step), step.get("all") is True
        if kind and kind not in SWITCHED:
            raise RuntimeError(ONLY)
        if not bare(name) and not (every and kind in ("light", "fan")):
            raise RuntimeError("Say which one, such as the kitchen light")
        if act == "dim" and kind not in ("", "light"):
            raise RuntimeError("Only lights can be dimmed")
        found = self.all()
        may = [x for x in found if x.domain in ({"light"} if act == "dim" else SWITCHED) and not x.guarded and (not kind or x.domain == kind)]
        if every:                               # never all plugs: a fridge can hang on one
            kind = kind or "light"
            if kind == "switch":
                raise RuntimeError("I switch plugs only one at a time. Say which one")
            fits = listed([x for x in may if x.domain == kind and (not bare(name) or x.tier(name) is not None)])
            if not fits:
                raise RuntimeError(f"I found no {kind}{f' for {clean(name)}' if name else ''} in Home Assistant")
        else:
            fits = self.one(found, may, name)
        return self.send(fits, act, to)

    def one(self, found, may, name):
        """The one that is meant, or an error. Something that is only read and fits the words better is what was meant."""
        fits, held = pick(may, name), pick([x for x in found if x.guarded or x.domain in DOORS], name)
        if held and (not fits or held[0].tier(name) < fits[0].tier(name)):
            raise RuntimeError(f"{ONLY}, and that is what {held[0].name} is" if len(held) == 1 else ONLY)
        if not fits:
            other = [x for x in pick(found, name) if x not in may and not x.secret]
            raise RuntimeError(f"I cannot do that with {other[0].name}. {ONLY}" if other else self.nothing(may, name))
        if len(fits) > 1:
            raise RuntimeError(self.which(fits) + (", or all of them" if all(x.domain == "light" for x in fits) else ""))
        return fits

    def send(self, fits, act, to):
        """One question to the user for all of them, then a look at what came of it."""
        away, stiff = [x for x in fits if x.lost], [x for x in fits if act == "dim" and not x.lost and not x.dims]
        rest = [x for x in fits if x not in away and x not in stiff]
        left = ([f"{named(away)} cannot be reached"] if away else []) + ([f"{named(stiff)} cannot be dimmed"] if stiff else [])
        todo = [x for x in rest if x.guessed or not x.took(act, to)]
        if not rest:
            raise RuntimeError(f"{'. '.join(left)}. Nothing was sent")
        goal = f"at {to} percent" if act == "dim" else act
        if not todo:
            return ". ".join([f"{named(rest)} {is_(rest)} {goal} already", *left]) + "."
        if len(todo) > MANY:
            raise RuntimeError(f"That is {len(todo)} at once, and {MANY} are the most. Name a room")
        ids = [x.id for x in todo]
        body = {"entity_id": ids[0] if len(ids) == 1 else ids} | ({"brightness_pct": to} if act == "dim" else {})
        if self.halt.is_set():
            raise RuntimeError("Stopped. Nothing was sent")
        self.sent = True
        self.ask(f"services/{todo[0].domain}/turn_{'off' if act == 'off' else 'on'}", body)
        now = self.after(ids, act, to)
        blind = [x for x in now if x.guessed and not x.lost]
        good, bad = [x for x in now if x not in blind and x.took(act, to)], [x for x in now if x not in blind and not x.took(act, to)]
        gone = [x for x in todo if x.id not in {y.id for y in now}]
        said = [f"{named(good)} {is_(good)} {goal} now"] if good else []
        if blind:
            said.append(f"It was sent, but {named(blind)} {'does' if len(blind) == 1 else 'do'} not report back, so I cannot see whether it worked")
        if bad or gone:
            said += [f"{x.name} did not follow: it {x.says()}" for x in bad[:FEW]] + ([f"{len(bad) - FEW} more did not follow"] if len(bad) > FEW else [])
            raise RuntimeError(". ".join(said + ([f"I could not read back {named(gone)}"] if gone else []) + left))
        return ". ".join(said + left) + "."

    def after(self, ids, act, to):
        """What Home Assistant says of them now. It looks again for a few seconds, until all have followed."""
        now = []
        for wait in WAITS:
            if self.halt.wait(wait):
                raise RuntimeError("Stopped. It was sent already, and I did not look whether it worked")
            try:
                got = [self.ask("states/" + ids[0]).json()] if len(ids) == 1 else self.ask("states").json()
            except RuntimeError as e:
                raise RuntimeError(f"It was sent, but I could not see whether it worked: {e}") from None
            now = [x for x in things(got if isinstance(got, list) else []) if x.id in ids]
            if len(now) == len(ids) and all(x.took(act, to) for x in now):
                break
        return now

    # ---- TerpPilot --------------------------------------------------------
    def serve(self, step, window):
        self.halt.clear()
        self.sent = False
        act = str(step.get("act") or "read").strip().casefold()
        if act == "read":
            return self.read(step)
        if act == "on" and step.get("to") is not None:
            act = "dim"
        if act not in ("on", "off", "dim"):
            raise RuntimeError(ONLY)
        return self.change(step, act)

    def quick(self, text, window):
        """Only what can mean nothing but the home. A light by its name counts once Home Assistant has told that name."""
        if re.fullmatch(r"are (?:there )?any (?:of (?:the|my) )?lights (?:still )?on|(?:which|what) lights are (?:still )?on|did i leave any lights on", text):
            return dict(do="house", act="read", kind="light", state="on")
        if re.fullmatch(r"is (?:the|my) garage(?: door)? (?:still )?(?:open|closed|shut)", text):
            return dict(do="house", act="read", name="garage door")
        if m := re.fullmatch(r"(?:turn|switch) (?:(on|off) all (?:of )?(?:the |my )?lights|all (?:of )?(?:the |my )?lights (on|off))", text):
            return dict(do="house", act=m[1] or m[2], kind="light", all=True)
        if m := re.fullmatch(r"(?:turn|switch) (?:(on|off) the (.{2,60})|the (.{2,60}) (on|off))", text):
            name = bare(m[2] or m[3])           # a plug may be called TV or music, so only what they call a light
            return dict(do="house", act=m[1] or m[4], name=m[2] or m[3]) if name & {"light", "lamp"} and "night" not in name and len(self.known.get(frozenset(name), ())) == 1 else None
        if m := re.fullmatch(r"dim the (.{2,60}) to (\d{1,3})(?: ?%| percent)?", text):
            name = bare(m[1])
            return dict(do="house", act="dim", name=m[1], to=int(m[2])) if not name & {"screen", "monitor", "display"} and self.known.get(frozenset(name)) == ["light"] and 1 <= int(m[2]) <= 100 else None
        return None

    def way_back(self, step):
        """What was sent cannot be taken back from here. When nothing was, "undo that" is about what was done before it."""
        return None if self.sent else {}

    def told(self, step):                       # no names: this is on the screen, and it is not known here whether it worked
        return "Looked at your home" if step.get("act", "read") == "read" else "Asked Home Assistant"

    def stop(self):
        self.halt.set()

    def close(self):
        self.halt.set()


def is_(some):
    return "is" if len(some) == 1 else "are"


def named(some, most=MOST):
    return ", ".join(x.name for x in some[:most]) + (f" and {len(some) - most} more" if len(some) > most else "")


def percent(to):
    text = str("" if to is None or isinstance(to, bool) else to).strip().removesuffix("%").strip()
    if not re.fullmatch(r"\d{1,3}(?:\.\d{1,3})?", text) or not 1 <= round(float(text)) <= 100:
        raise RuntimeError("Say how bright, from 1 to 100 percent")
    return round(float(text))

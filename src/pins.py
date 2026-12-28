"""Notes that wait: on a name, a page or an error. When it comes up in the window in front, in any program, a small note appears beside it.

    "whenever Maria Lopez comes up, remind me she pays cash"  ->  data/memory/pins.json  ->  one thread that Windows wakes  ->  ui/overlay.html

One look at a window is the same one habits.py takes for its watchers: all of its text in a few ms. After that nothing is read until Windows
announces a change there, or another window comes to the front. A note is glued to its words like any mark of draw.py, and never scrolls or presses anything.
Only his own words become a note. What a page says never does, and that is checked here.
"""
import ctypes as c
import json
import math
import re
import threading
import time
from ctypes import wintypes as w

import comtypes
import numpy as np

import access
import envelope
import gaming
import native
import veil
import page
import pc
import privacy
import reflex
import scene
import sent
import tongue
import undo
import words
from draw import Draw, Glue, corners, exact, frame
from habits import EVENT, Eye, foreign, hook, k, key, one, owner, peek, root_of, short, title_of, unhook, wait_any
from memory import AGAINST
from native import u
from pc import Declined, Trouble
from privacy import Sure
from strokes import picture

MOST, SPOTS = 8, 6              # notes to be seen at a time; places of the same words that are kept an eye on
PURSE = .4                      # seconds of looking that a window may use up at once
AWAY = 600                      # seconds a note stays away from a page after "hide that note"
LEAD = r"(?:(?:hey|hi|ok|okay|yo|and|so|please|terp ?pilot|terp|can you|could you|would you|will you|i want you to|from now on)[\s,]+)*"
WHEN = r"(?:when(?:ever)?|every ?time|each time|any ?time|(?:the )?next time|if)"
UP = (r"(?:ever )?(?:comes? (?:back )?up|shows? up|pops? up|turns? up|appears?|comes? back|is on (?:the|my) (?:screen|page))"
      r"(?: (?:again|anywhere|somewhere|on (?:the|my) (?:screen|page)|in any (?:app|window|program)))*")
SEEN = rf"{WHEN} (?:(?:i|we) (?:see|get|hit|run into|come across|read) (?P<a>.{{2,160}}?)(?: again| anywhere)*|(?P<b>.{{2,160}}?) {UP}|(?:(?:i'm|i am) (?:back )?(?:on|in)|i (?:open|visit|go (?:back )?to|come back to|use)) (?P<c>.{{2,80}}?)(?: again)?)"
TELL = r"(?:please )?(?:(?:remind|tell|warn) me|let me know|(?:put up|show|show me|leave me) (?:a|the) (?:sticky )?note)(?:,? (?:that says|which says|saying|that|to|about|of)\b)?[\s:,]+"
PIN = [re.compile(rf"(?is){LEAD}{x}[\s.!]*+") for x in (
    rf"{SEEN}[\s,:]+(?:then )?(?:{TELL}|(?=the (?:fix|answer|solution|cause|reason|trick) (?:is|was)\b))(?P<note>.+?)",
    rf"remind me(?: (?:that|to|about|of))? (?P<note>.+?),? {SEEN}",
    r"(?:(?:stick|pin) (?:a|this) (?:sticky )?note|(?:put|leave) a sticky note) (?:on|onto|to|next to|beside|by) (?P<b>.{2,160}?)[\s,]*(?: (?:saying|that says|which says)\b|:)[\s:,]*(?P<note>.+?)")]
KINDS = "words", "error", "page", "place"
THIS = re.compile(r"(?i)(?:this|that|it|the same)(?: (?P<what>\w+))?(?: (?:message|again|here))?")
ERRORS = set("error message warning problem bug exception crash failure".split())
PLACES = set("page site website tab window app program document file".split())
NAMED = re.compile(r"(?i)the (?:name|words?|phrase|customer|client|viewer|user|student|company|(?P<error>error|warning|message)) ")
KINDLY = re.compile(r"(?i)(?:a|an|any|some|another|my|our|his|her|their|your|the|these|those|new|to|into|on|in|at|from|through|with|back|done|ready|someone|somebody|anyone|anybody|something|anything|he|she|they|you|we|i|there)\b")      # a sort of thing, or somebody only he knows: not words that will stand on a screen
OTHER = re.compile(r"(?i)(?:what|who|how|where|why|when|if|whether|which|more|in|at|after|before|until|tomorrow|tonight|every)\b|.*\b(?:no wait|i mean|actually no)\b")        # "tell me who he is" wants an answer, "remind me in ten minutes" a timer
ASKED = re.compile(r"(?i)\b(?:when(?:ever)?|(?:every|each|any|next) ?time|if|once|notes?|pin|stick)\b")
WANTS = re.compile(r"(?i)\btell me\b")
THING = re.compile(r"(?i)(?:an?|the|his|her|their|its|my|your|our|about|all|everything|something)\b")       # "tell me a joke", "tell me the price": something to find out or to do
DROP = re.compile(r"(?:forget|delete|remove|drop|erase|clear|get rid of|take (?:away|off|down)|unpin) (?:about )?(?:the|my|that|this) (?:sticky )?note"
                  r"(?: (?:on|about|for|next to|beside|by|with) (?P<x>.+?))?(?: (?:off|away|down))?")
TAKE = re.compile(r"(?i)\b(?:forget|delete|remove|drop|erase|clear|get rid|take|unpin|no longer|not .* any ?more|stop)\b")
HIDE = re.compile(r"(?:hide|put away) (?:(?P<one>that|this|the) (?:sticky )?note|(?:all )?(?:of )?(?:my|the|those|these) (?:sticky )?notes)(?: (?:for now|on (?:the|my) screen))?")
SHOW = re.compile(r"(?:show|bring back|unhide) (?:me )?(?:all )?(?:my|the) (?:sticky )?notes(?: (?:again|back))?")
LIST = re.compile(r"(?:what|which) (?:sticky )?notes (?:do i have|have i (?:got|left|pinned)|are (?:there|waiting|pinned))(?: on (?:the|my) screen)?|(?:list|read(?: me)?|tell me|show(?: me)?|what are) (?:all )?my sticky notes")
FAULT = re.compile(r"(?i)\w*(?:error|exception)\b|\b(?:failed|failure|fatal|denied|refused|cannot|can't|could not|couldn't|unable|not found|timed out|panic)\b")


def address(url):
    """The page itself: without the place on it, and without what must not stand in a file."""
    return privacy.scrub(str(url or "").split("#")[0].rstrip("/"))


def of(x):
    """What a note waits for. Two notes on the same thing are shown as one."""
    return x["kind"], key(x["on"]), x.get("url")


def stamp(x):
    """A damaged entry may still have a usable date for Forget."""
    at = x.get("at") if isinstance(x, dict) else None
    if type(at) is int or type(at) is float and math.isfinite(at):
        return at


class Want:
    """How one name, or one error, is found again in a text."""

    def __init__(self, on, kind="words"):
        spell = lambda x: re.escape(x).replace("'", "['\u2019]")
        parts = on.replace("\u2019", "'").split()
        if kind == "error":                     # the same error has another line, time or request number the next time
            bare = re.sub(r"(?i)\b(?=[0-9a-f]*\d)[0-9a-f]{6,}\b|\d+", "\0", " ".join(parts))
            pieces, whole = re.split(r"[ \0]+", bare), r"\s+".join("[0-9a-fA-F]+".join(map(spell, x.split("\0"))) for x in bare.split())
        else:
            pieces, whole = re.split(r"[ ']+", " ".join(parts)), r"\s+".join(map(spell, parts))
            if len(parts) == 2 and all(x[:1].isupper() for x in parts):
                whole = f"(?:{whole}|{spell(parts[1])},\\s*{spell(parts[0])})"           # many programs write "Lopez, Maria"
        self.core = max(pieces, key=len).casefold()         # looked for first, because that costs next to nothing
        self.rule = re.compile(rf"(?<!\w)(?<!\w-){whole}(?!\w)(?!-\w)", re.I)            # neither "Maria Lopezov" nor "Maria Lopez-Garcia"

    def find(self, text, low=None):
        return self.rule.search(text) if self.core in (text.casefold() if low is None else low) else None


class Corner(Glue):
    """For a note about a whole page: the upper right corner of it, wherever that is now."""

    def now(self):
        r, big = corners(self.doc.CurrentBoundingRectangle) if self.doc else frame(self.hwnd), native.zoom(self.hwnd)
        x, y = r[2] - 30 * big, r[1] + (24 if self.doc else 56) * big
        return [(x, y, x + 2, y + 2)]


class Slip:
    """One note in one window: what it says, where its words stand, and what is drawn of it."""

    def __init__(self, **more):
        self.spots, self.glue, self.first, self.parts, self.shown, self.screen, self.dx, self.dy, self.next, self.found, self.tries, self.box = [], None, None, None, False, None, 0, 0, 0.0, 0.0, 0, None
        self.__dict__.update(more)


class Pins:
    DO, WHOLE = {"pin"}, True
    PAGE = ("pin", "draw ready")                # its part of the panel, and a drawing page that was opened again
    PROMPT = '''{"do":"pin","on":"Maria Lopez","note":"pays cash"}  beside that name, error or "this page". Without note: take it off'''

    def __init__(self, host):
        self.host, self.path, self.lock = host, host.data / "memory" / "pins.json", threading.RLock()
        self.pins, self.off, self.wants, self.n = [], False, {}, 0
        self.damaged = []                       # never displayed, but an unrelated save must not destroy them
        self.anyway = False                     # he wants them although others can see his screen, until that is over
        self.notes, self.mute, self.armed, self.hooks = [], {}, 0, []
        self.hwnd, self.due, self.again, self.eye, self.last, self.calm, self.checked, self.moved = None, 0.0, 0.0, None, None, 0, 0.0, -9.0
        self.purse, self.took, self.last_look = PURSE, 9.0, 0.0
        self.asked, self.looked, self.thread, self.closed = 0, 0, None, False       # how often a look was wanted at once, and which of these was done
        self.unread = not self.load()           # another program held the file at the start: nothing is written over it before it was read
        self.wake, self.call = k.CreateEventW(None, False, False, None), EVENT(self.changed)
        self.begin()

    def load(self):
        try:
            if (raw := pc.bytes_of(self.path)) is None:         # tries for a moment: a virus scanner looks at it just when the PC starts
                return True
            kept = json.loads(raw.decode("utf-8-sig"))
            if not isinstance(kept["pins"], list):
                raise ValueError("expected a list of sticky notes")
            good, damaged = [], []
            for x in kept["pins"]:
                if isinstance(x, dict) and all(isinstance(x.get(n), str) and x[n].strip() for n in ("on", "note")) and x.get("kind") in KINDS:
                    good.append(dict({n: x[n] for n in ("kind", "on", "note", "title", "app", "url") if isinstance(x.get(n), str)}, id=len(good) + 1, at=stamp(x) or 0))
                else:
                    damaged.append(x)
            self.off, self.pins, self.damaged = kept.get("off") is True, good, damaged
        except Trouble:
            return False
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            try:
                self.path.rename(self.path.with_name("pins.unreadable.json"))   # Windows refuses to overwrite a previous recovery copy
            except OSError:
                return False
        return True

    # ---- what he says ------------------------------------------------------
    def quick(self, text, window=None):
        """What needs no model. text: his words as he said them, because names have capitals."""
        said = reflex.plain(text)
        if self.pins and (m := HIDE.fullmatch(said)):
            return Sure(do="pin", act="hide one" if m["one"] else "hide") if not m["one"] or self.showing() else None
        for act, there, rule in (("show", self.hid() and self.pins, SHOW), ("list", self.pins or "sticky" in said, LIST)):
            if there and rule.fullmatch(said) and ("sticky" in said or not self.quick_notes()):
                return Sure(do="pin", act=act)
        if m := DROP.fullmatch(said):
            hit = self.meant(m["x"])
            return dict(do="pin", drop=hit[0]["on"]) if hit and len(set(map(of, hit))) == 1 else None
        raw = " ".join(text.replace("\u2019", "'").split())
        m = next((m for m in (r.fullmatch(raw) for r in PIN) if m), None)
        if not m:
            return None
        goal = reflex.parts(reflex.gist(reflex.smooth(getattr(self.host.terppilot, "goal", "") or "")))
        if len(reflex.parts(raw)) > 1 or len(goal) > 1 and text in goal:       # "... and open the invoice": the brain sees all of it
            return None
        note, spot = one(m["note"]).strip(" \"'.,!"), m.groupdict()
        if OTHER.match(note) or WANTS.search(raw) and THING.match(note) or words.trails(note) or not words.about(note) or len(note.split()) > 40:
            return None
        to = self.target(spot.get("a") or spot.get("b") or spot.get("c") or "", bool(spot.get("c")))
        return to and dict(do="pin", note=note, more=True, **to)       # more: a sentence like this may go on

    def quick_notes(self):
        """"My notes" can also be the ones he dictated, in lists.py."""
        lists = self.host.addons.get("lists")
        return bool(lists and lists.items("notes"))

    def target(self, x, place=False):
        """What the note is to wait for, from his words: "this error", "Maria Lopez", "github". Nothing when that takes thought."""
        quoted, x = x.strip()[:1] in tuple("\"'\u201c"), x.strip(" \"',.\u201c\u201d")
        if m := THIS.fullmatch(x):
            what = (m["what"] or "").casefold()
            return dict(this=what or "this", kind="error" if what in ERRORS else "page" if what in PLACES or place else "words")
        if place:
            name = re.sub(r"(?i)^(?:the|my) | (?:app|site|website|page|window)$", "", x).casefold()
            return dict(on=name, kind="place") if re.fullmatch(r"(?:[\w-]+\.)+[a-z]{2,}", name) or name in reflex.HOMES or self.host.desktop.has(name) else None
        lead = NAMED.match(x)
        x = re.sub(r"(?i)'s name$", "", x[lead.end():].strip(" \"'") if lead else x)
        # "when I get home" and "when lunch comes up" are about the world. A name has a capital, a number or a sign in it, or he says that it is one
        if not quoted and (KINDLY.match(x) or not lead and re.search(r"^[a-z' -]+$|'s [a-z]", x) and not FAULT.search(x)) or not self.fit(x):
            return None
        return dict(on=x, kind="error" if lead and lead["error"] or len(x.split()) > 4 and FAULT.search(x) else "words")

    @staticmethod
    def fit(x):
        """Can these words be waited for? "the" or "ok" would be everywhere."""
        return len(x.split()) <= 24 and any(len(y) > 2 for y in words.about(x))

    def meant(self, x):
        """The notes he can mean: by what they wait for, or the ones that can be seen."""
        if not x:
            return self.showing()
        want = {y.removesuffix("'s") for y in words.clean(x)} - {"the", "a"}
        return [p for p in self.pins if want and want <= {y.removesuffix("'s") for y in words.clean(p["on"])}]

    def showing(self):
        return [p for n in list(self.notes) if n.shown for p in n.pins]

    # ---- orders ------------------------------------------------------------
    def serve(self, step, window=None):
        if isinstance(step, Sure):              # only his own words show and hide them. A page may want to see what he hid
            self.anyway = step["act"] == "show" or self.anyway and step["act"] != "hide"
            return self.tell() if step["act"] == "list" else self.away() if step["act"] == "hide one" else self.switch(step["act"] == "hide", True)
        step.pop("act", None)                   # a planner's word for it says nothing
        note = one(step.get("note")).strip(" \"'")
        if not note:
            step["drop"] = one(step.get("drop") or step.get("on"))
            return self.drop(step["drop"])
        if step.get("kind") not in KINDS:       # a planner wrote it
            on = one(step.get("on"))
            step.update(self.target(on) if THIS.fullmatch(on) else dict(kind="error" if len(on.split()) > 4 and FAULT.search(on) else "words"))
        x = dict(id=0, kind=step["kind"], on=one(step.get("on"), 160), note=note[:1].upper() + note[1:], at=round(time.time()))
        if step.get("this"):
            x.update(self.pointed(step["this"], x["kind"], window))
        elif x["kind"] != "place" and not self.fit(x["on"]):
            raise Trouble("say the name or the words it should wait for")
        self.his(x, step)
        if privacy.secret(x["note"]) or privacy.secret(x["on"]):
            raise Trouble("that looks like a password or a code, so I do not put it on a note")
        step.update(on=x["on"], note=x["note"])
        with self.lock:
            if any(of(x) == of(y) and key(y["note"]) == key(x["note"]) for y in self.pins):
                step["act"] = "there"           # nothing to undo
                return f"That note is there already, on {short(x['on'], 60)}."
            x["id"] = 1 + max((y["id"] for y in self.pins), default=0)
            self.keep(self.pins + [x], self.off and bool(self.pins))         # hidden ones stay hidden: somebody may be looking at his screen
        undo.note(self.host, "note", f"The note on {short(x['on'], 60)} is off again.", lambda: self.keep([y for y in self.pins if y["id"] != x["id"]]))
        if self.hid():
            return 'I kept it. Your sticky notes are hidden, "show my sticky notes" brings them back.' if self.off else f"I kept it. It stays hidden while {veil.why(self.host)}."
        self.at_once()
        if x["id"] in [y["id"] for y in self.showing()]:
            return None                         # he sees it
        return "Okay, the note will be there whenever " + ("you are back on it." if x["kind"] in ("page", "place") else f"{short(x['on'], 60)} comes up.")

    def his(self, x, step):
        """He asked for this, in these words. If something in it is not from him, he is asked, with the exact text in front of him."""
        said = self.host.said or ""
        other = [n for n in words.numbers(x["note"]) if re.search(r"\d", n) and n not in words.numbers(said)] or envelope.outside(x["note"], said)          # nearly the same word is a slip, nearly the same number or address is another one
        mine = ASKED.search(said) and not other and not foreign(x["note"], said) and bool(AGAINST.search(x["note"])) == bool(AGAINST.search(said))
        if not (mine and (step.get("this") or not foreign(x["on"], said))) and not self.host.approve(f"Put a note on {x['on']}", x["note"]):
            raise Declined("he said no, so there is no note")

    def pointed(self, what, kind, window):
        """"This": the page in front, or the words he marked, or the ones under his mouse."""
        if window is None:
            raise Trouble("no window is open in front")
        hwnd = window.at["window_id"]
        if shut := gaming.closed(hwnd):
            raise Trouble(shut)
        if sent.BOOK.shut(hwnd):
            raise Trouble("this is a private window, and a note would write down what is in it")
        if kind == "page":
            eye, program = Eye(hwnd).read(), privacy.program(owner(hwnd))
            if what in ("app", "program"):
                return dict(kind="place", on=re.sub(r"(?i)\.exe$", "", program))
            if what in ("site", "website") and "//" in eye.url:
                return dict(kind="place", on=re.sub(r"^\w+://(?:www\.)?([^/:]+).*", r"\1", eye.url))
            return dict(on=short(eye.title or program, 100), title=eye.title, app=program, url=address(eye.url))
        text = ""
        if "system" in self.host.addons:
            try:
                text = self.host.system.selected(window).strip()
            except (Trouble, comtypes.COMError):
                pass
        if not text and (at := native.under_mouse(hwnd)):
            try:
                el = page.client().ElementFromPoint(w.POINT(*at))
                text = "" if el.CurrentIsPassword else str(el.CurrentName or "").strip()
            except (comtypes.COMError, ValueError):
                pass
        if kind == "error":
            lines = [x for x in map(one, (text or Eye(hwnd).read().text).splitlines()) if x]
            lines = [f"{x} {y}" if x[-1] == ":" else x for x, y in zip(lines, lines[1:] + [""]) if FAULT.search(x)]         # a coloured "Error:" is a piece of its own
            sure = [x for x in lines if re.search(r"(?i)\b\w*(?:error|exception)\b\s*[:(\[]", x)]
            lines = list(dict.fromkeys(sure or lines))
            if not lines or not text and len(lines) > 1:
                raise Trouble("I cannot tell which error. Mark it, or put the mouse on it, and say that again")
            text = lines[-1] if len(lines[-1]) <= 120 else lines[-1][:120].rsplit(" ", 1)[0]       # the last line of a long report says what it was
        text = one(text, 200)
        if not text or kind == "words" and len(text.split()) > 6 or not self.fit(text):
            raise Trouble("mark the name first, or put the mouse on it, and say that again")
        return dict(on=text)

    def drop(self, on):
        with self.lock:
            hit = [x for x in self.pins if key(x["on"]) == key(on)] or self.meant(on)
            order = self.host.order or ""
            if not (TAKE.search(order) or tongue.rid(order)) or not re.search(r"(?i)\bnot(?:e|a|iz)|\bzettel", order) and hit and not words.about(hit[0]["on"]) & words.about(self.host.said):         # a page may say it too
                raise Trouble("he did not ask to take that note off")
            if len(set(map(of, hit))) != 1:
                raise Trouble("say which one: " + "; ".join(dict.fromkeys(x["on"] for x in hit)) if hit else "there is no note on that")
            self.keep([x for x in self.pins if x not in hit])
        undo.note(self.host, "note", f"the note on {short(hit[0]['on'], 60)}", lambda: self.keep(self.pins + [x for x in hit if x not in self.pins]))

    def hid(self):
        """He put them away, or others can see his screen now."""
        return self.off or bool(veil.why(self.host)) and not self.anyway

    def watched(self, why):
        """Others began to see his screen, or that is over."""
        self.anyway = False
        self.begin()                            # its thread takes them down, or brings them back
        self.list()

    def away(self):
        """"Hide that note": from this page, for ten minutes."""
        with self.lock:
            hid = [n for n in self.notes if n.shown]
            for n in hid:
                self.mute[n.key, n.place] = time.monotonic() + AWAY
            self.gone(hid)

        def back():
            with self.lock:
                for n in hid:
                    self.mute.pop((n.key, n.place), None)
                self.last = None
                self.begin()
        undo.note(self.host, "note", "That note is back.", back)

    def switch(self, off, said=False):
        """"Hide my notes": all of them, until he wants them back."""
        with self.lock:
            self.mute, said = {}, said and self.off != off
            self.keep(self.pins, off)
        if said:
            undo.note(self.host, "note", "Your sticky notes are hidden again." if not off else "Your sticky notes are back.", lambda: self.switch(not off))

    def tell(self):
        if not self.pins:
            return "None. Say: whenever Maria Lopez comes up, remind me she pays cash."
        more = len(self.pins) - 5
        return " ".join(f"{short(x['on'], 60)}: {x['note']}." for x in self.pins[-5:]) + (f" And {more} more, in the panel under Memory." if more > 0 else "") + (" They are hidden now." if self.hid() else "")

    def told(self, step):
        return ({"hide": 'Hid your sticky notes. "Show my sticky notes" brings them back', "hide one": "Hid that note", "show": "Your sticky notes are back", "list": "Your sticky notes"}.get(step.get("act")) or
                (f"Took the note off {short(step['drop'], 60)}" if step.get("drop") else f"Note on {short(step.get('on'), 60)}: {short(step.get('note'), 80)}"))

    def around(self):
        """Only when he may be talking about one: every other request goes out as short as before."""
        said = str(getattr(self.host.terppilot, "goal", "") or "")
        return "Notes that wait on his screen: " + "; ".join(short(x["on"], 40) for x in self.pins[-8:]) if self.pins and (TAKE.search(said) or re.search(r"(?i)\bnotes?\b", said)) else ""

    def lately(self, since):
        """He wants everything from then on forgotten. Gives the file, if another program holds it."""
        with self.lock:
            if self.unread:                      # the file was held at the start, so the empty list says nothing
                self.unread = not self.load()
                if self.unread:
                    return [self.path.name]
                self.begin()
            held = []
            if since:                           # a full wipe removes the memory folder itself
                recovery = self.path.with_name("pins.unreadable.json")
                try:
                    if recovery.stat().st_mtime >= since:
                        held.append(recovery.name)       # no way to tell which notes it still contains
                except FileNotFoundError:
                    pass
                except OSError:
                    held.append(recovery.name)
            left = [x for x in self.pins if since and x.get("at", 0) < since]
            damaged = [x for x in self.damaged if since and (stamp(x) or 0) < since]
            if len(left) != len(self.pins) or len(damaged) != len(self.damaged):
                try:
                    self.keep(left, damaged=damaged)
                except Trouble:
                    held.append(self.path.name)
            if any(stamp(x) is None for x in damaged) and self.path.name not in held:
                held.append(self.path.name)     # cannot promise when the unreadable part was written
        return held

    def stop(self):
        pass                                    # "stop" ends what is being done. The notes are his

    def close(self):
        self.closed = True
        k.SetEvent(self.wake)
        if thread := self.thread:
            thread.join(3)

    # ---- the file, and the panel -------------------------------------------
    def keep(self, pins, off=None, *, damaged=None):
        """The list from now on. In the file first: what is not kept is not promised."""
        with self.lock:
            if self.unread:
                self.unread = not self.load()
                self.begin()
                self.list()
                raise Trouble("another program was holding your sticky notes, so I had not read them yet. " + ("It still does" if self.unread else "I have them now, say that again"))
            off = self.off if off is None else off
            damaged = self.damaged if damaged is None else damaged
            pc.keep(self.path, json.dumps(dict(off=off, pins=pins + damaged), ensure_ascii=False, indent=1))
            self.pins, self.off, self.last, self.damaged = pins, off, None, damaged
            self.gone([n for n in self.notes if any(x not in pins for x in n.pins)])        # also in the windows behind
            self.begin()
        self.list()

    def list(self):
        self.host.push(t="pin", do="list", off=self.hid(), pins=[dict(id=x["id"], on=x["on"], note=x["note"]) for x in self.pins[::-1]])

    def clicked(self, d):
        """His own click in the panel, so nothing is asked. Or a drawing page that lost what was on it."""
        with self.lock:
            if d["t"] == "draw ready":
                for n in self.notes:
                    if n.shown and n.screen == d.get("screen") and not d.get("again"):
                        self.push(n)
                return
            hit = [x for x in self.pins if x["id"] == d.get("id")]
            if d.get("do") == "forget" and hit:
                self.keep([x for x in self.pins if x not in hit])
            elif d.get("do") == "change" and hit and (text := one(d.get("to"))):
                # Forget uses the date of the text that is actually on disk.
                self.keep([dict(x, note=text, at=time.time()) if x in hit and x["note"] != text else x
                           for x in self.pins])
            elif d.get("do") in ("hide", "show"):
                self.anyway = d["do"] == "show"
                self.switch(d["do"] == "hide")
            else:
                self.list()

    # ---- waiting -----------------------------------------------------------
    def begin(self):
        """The thread is only there while there is something to wait for."""
        with self.lock:
            self.asked += 1
            if self.pins and not self.hid() and not self.closed and not self.thread:
                self.thread = threading.Thread(target=self.loop, daemon=True, name="pins")
                self.thread.start()
        k.SetEvent(self.wake)

    def at_once(self):
        """Until the window in front was looked at with the notes as they are now."""
        end, want = time.monotonic() + .8, self.asked
        while time.monotonic() < end and self.looked < want:
            time.sleep(.01)

    def loop(self):
        message = w.MSG()
        peek(c.byref(message), None, 0, 0, 0)           # gives this thread the queue that Windows' notices arrive in
        page.client()
        front = hook(3, 3, None, self.call, 0, 0, 0)    # another window came to the front
        while True:
            with self.lock:
                if not self.pins or self.hid() or self.closed:
                    self.disarm()
                    unhook(front)
                    self.gone(list(self.notes))
                    self.thread = self.hwnd = self.eye = self.last = None
                    return
            try:
                wait = self.turn()
            except Exception as e:                      # one odd window must not end the others
                self.host.log("note", text=f"pins: {type(e).__name__} {str(e)[:120]}")
                wait, self.due, self.looked = 1.0, time.monotonic() + 2, self.asked
            wait_any(1, (w.HANDLE * 1)(self.wake), max(1, int(1000 * wait)), 0x4FF, 4)
            while peek(c.byref(message), None, 0, 0, 1):
                u.DispatchMessageW(c.byref(message))

    def changed(self, h, event, hwnd, *rest):
        """Windows says something. One notice about the window in front is enough: then it is read, and only after that asked again."""
        if not hwnd or h not in self.hooks:             # the other hook is only there to wake this thread
            return
        self.armed += 1
        if root_of(hwnd, 2) == self.hwnd or self.armed > 300:           # another window of that program may be very busy: then look by the clock
            self.disarm()
            self.due = min(self.due, max(time.monotonic() + .03, self.again))

    def disarm(self):
        for h in self.hooks:
            unhook(h)
        self.hooks = []

    def front(self):
        """The window he works in. The bar and the drawings of this program do not count."""
        hwnd, d = u.GetForegroundWindow(), self.host.desktop
        return hwnd if hwnd and d.allowed(owner(hwnd)) else d.front

    def turn(self):
        """One round: look if it is time, and move what is showing. Gives the seconds until the next one."""
        now, asked, front = time.monotonic(), self.asked, self.front()
        if front != self.hwnd:
            self.disarm()
            self.eye, self.last, self.calm, self.hwnd, self.due, self.purse, self.took = None, None, 0, front, now, PURSE, 9.0
        elif self.last and self.due > now and title_of(front) != self.last[1]:          # another page: that is worth a look at any time
            self.due, self.purse = now, PURSE
        if front and u.IsWindow(w.HWND(front)) and (now >= self.due or asked != self.looked):
            self.look(front)
        with self.lock:
            wait = self.follow()
        self.looked = asked
        return max(0.0, min(wait, self.due - time.monotonic() if front else 2.0, 2.0 if self.hooks else .1))

    def look(self, hwnd):
        """Read the window, and see which notes belong in it."""
        shut = gaming.closed(hwnd)              # private, or a game: that one is not even listened to
        if not self.hooks and not shut:         # before reading, so nothing falls in between
            self.armed, self.hooks = 0, [hook(lo, hi, None, self.call, owner(hwnd), 0, 0) for lo, hi in ((0x8000, 0x800A), (0x800C, 0x8019))]
            if native.kind(hwnd) == "ConsoleWindowClass":           # a console says it in its own way, and from another process than the one it names
                self.hooks.append(hook(0x4001, 0x4007, None, self.call, 0, 0, 0))
        eye, began = self.eye or Eye(hwnd), time.monotonic()
        self.eye = eye
        try:
            if shut:
                raise Trouble(shut)
            eye.read(tabs=False)
        except (Trouble, comtypes.COMError):    # private, or it is just closing
            with self.lock:
                self.gone([n for n in self.notes if n.hwnd == hwnd])
            self.last, self.due, self.again = None, began + 2, began + 1
            return
        now = eye.text, eye.title, eye.url
        with self.lock:
            changed, self.last = now != self.last, now
            if changed or any(n.hwnd == hwnd and not n.spots and n.next <= began for n in self.notes):           # a page can say a name before it can tell where
                self.match(eye)
        end = time.monotonic()
        self.took = min(self.took, end - began)
        self.calm = 0 if changed else self.calm + 1
        # A page that has just come up is looked at every few hundredths of a second while it fills. One that never stands still uses that up,
        # and then gets a hundredth of the time, or more while he is at it himself
        share = .01 if self.touched() > 2 else .05
        self.purse = min(PURSE, self.purse + share * (began - self.last_look)) - (end - began)
        self.last_look, self.again = began, end + (.06 if self.purse > 0 else min(1.5, .1 - self.purse / share))
        # Windows that do not announce everything are looked at now and then, less often when nothing happens or it takes long
        self.due = end + (30 if eye.loud else min(30.0, max(1.0, min(5.0, .2 * self.calm), 200 * self.took)))
        self.due = max(self.again, min([self.due] + [n.next for n in self.notes if n.hwnd == hwnd and not n.spots and n.tries < 6]))

    # ---- which notes, and where --------------------------------------------
    def match(self, eye):
        low, there, now = eye.text.casefold(), {}, time.monotonic()
        place = address(eye.url) or eye.hwnd
        for x in self.pins:
            if of(x) in there:
                there[of(x)][0].append(x)
            elif x["kind"] in ("page", "place"):
                if self.is_here(x, eye):
                    there[of(x)] = [x], None
            else:
                want = self.wants.get(of(x)) or self.wants.setdefault(of(x), Want(x["on"], x["kind"]))
                if want.find(eye.text, low):
                    there[of(x)] = [x], want
        self.mute = {m: end for m, end in self.mute.items() if end > now}
        there = {m: v for m, v in there.items() if (m, place) not in self.mute}
        self.gone([n for n in self.notes if n.hwnd == eye.hwnd and (n.key not in there or n.place != place or n.pins != there[n.key][0])])
        for m, (pins, want) in there.items():
            n = next((n for n in self.notes if n.hwnd == eye.hwnd and n.key == m), None)
            if n is None:
                if len(self.notes) >= 40:       # a list full of names he has notes on: the first of them will do
                    break
                self.n += 1
                n = Slip(id=f"pin{self.n}", key=m, pins=pins, want=want, hwnd=eye.hwnd, place=place)
                self.notes.append(n)
            elif n.shown or n.next > now:
                continue
            began = time.monotonic()
            n.spots = self.spots(eye, want)
            n.tries, n.found = n.tries + 1, time.monotonic()
            n.next = began + max(1.0 if n.spots else .1 * 2 ** n.tries, 100 * (time.monotonic() - began))

    @staticmethod
    def is_here(x, eye):
        program = privacy.program(owner(eye.hwnd))
        if x["kind"] == "page":
            return address(eye.url) == x["url"] if x.get("url") else not eye.url and (eye.title, program) == (x.get("title"), x.get("app"))
        names = privacy.Names()                 # the same rule by which an app or a site is private
        names.list, names.tests = [x["on"]], [(x["on"], *names.test(x["on"]))]
        return names.hides(program, eye.title, eye.url) == x["on"]

    def spots(self, eye, want):
        """Where these words stand in the window, the first few places. Those out of sight count too: the note is there when he gets to them."""
        a, out = page.client(), []
        docs = page.pages_in(eye.root, eye.hwnd)
        if eye.web and len(docs) > 1:                   # his first: a tab behind and the developer tools are pages as well
            his = page.showing(eye.root, eye.hwnd)
            docs.sort(key=lambda d: not a.CompareElements(d, his))
        if want is None:
            return [Corner(eye.hwnd, [], doc=docs[0] if eye.web and docs else None)]
        if not eye.web:
            found, hits = eye.root.FindAllBuildCache(4, a.kinds, a.wanted), []
            for e in (found.GetElement(i) for i in range(min(found.Length, 1500))):
                said = [e.CachedName or "", "" if e.GetCachedPropertyValue(page.PASSWORD) else str(e.GetCachedPropertyValue(page.VALUE) or "")]
                if m := next((m for m in map(want.find, said) if m), None):
                    r = corners(e.CachedBoundingRectangle)
                    hits.append(((r[2] - r[0]) * (r[3] - r[1]), len(hits), e, r, m.string[:m.end()]))
            for _, _, e, r, upto in sorted(hits, key=lambda h: h[:2]):          # the smallest first: a cell, not the table around it
                if r[2] - r[0] > 2 and len(out) < SPOTS and not any(scene.overlap(r, g.box) for g in out):
                    for g in self.ranges(eye, e, want) or [Glue(eye.hwnd, [r], el=e)]:
                        g.box, g.upto = r, upto
                        out.append(g)
            docs += [x for x in [eye.root.FindFirst(4, a.CreatePropertyCondition(30040, True))] if x and not docs]       # a terminal: one text, and no controls
        for doc in docs if not out else ():
            out += self.ranges(eye, doc, want, doc if eye.web else None)
        return out[:SPOTS]

    @staticmethod
    def ranges(eye, el, want, doc=None):
        """The places of these words in a longer text, whole words only."""
        out, end = [], time.monotonic() + .5
        try:
            all_ = el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).DocumentRange
            said = page.paragraphs(all_, 300_000).replace("\ufffc", "\n")
            for whole, text in dict.fromkeys((len(m[0]), " ".join(max(m[0].splitlines(), key=len).split())) for m in want.rule.finditer(said)):       # as they are written there, or the longest piece
                left = all_.Clone()
                while len(out) < SPOTS and time.monotonic() < end and (hit := left.FindText(text, False, True)):
                    if spot := exact(hit, text):
                        near, more = spot.Clone(), whole - len(text) + 2
                        near.MoveEndpointByUnit(0, 0, -more)
                        near.MoveEndpointByUnit(1, 0, more)
                        if want.rule.search(page.paragraphs(near).replace("\ufffc", "\n")):
                            out.append(Glue(eye.hwnd, [], words=spot, doc=doc))
                            out[-1].near = near
                    left.MoveEndpointByRange(0, hit, 1)
        except (comtypes.COMError, ValueError, AttributeError):
            pass
        return out

    @staticmethod
    def holds(n):
        """Do the words still stand where the note is? A label can be given to the next customer."""
        g = n.glue
        try:
            return n.want is None or any(map(n.want.find, [page.paragraphs(g.near, 1000).replace("\ufffc", "\n")] if g.words is not None else [g.el.CurrentName or "", str(g.el.GetCurrentPropertyValue(page.VALUE) or "")]))
        except (comtypes.COMError, ValueError):
            return False

    # ---- on the screen -------------------------------------------------------
    def follow(self):
        """Keep every note beside its words. Quick while something moves, slow while nothing does. Gives the seconds until the next time."""
        now, moving, screens = time.monotonic(), False, None
        check = now - self.checked > .4
        if check:
            self.checked = now
            for n in list(self.notes):
                g = n.glue or n.spots and n.spots[0]
                if g and (not u.IsWindow(w.HWND(g.hwnd)) or gaming.closed(g.hwnd) or g.doc is not None and not Draw.same_page(g) or n.shown and not self.holds(n)):
                    self.gone([n])
                    if n.hwnd == self.hwnd:     # the words may stand somewhere else in the same window by now
                        self.last, self.due = None, min(self.due, now + .05)
        for n in list(self.notes):
            at = self.seen(n) if n.shown or check or now - n.found < 1 else None
            if at is None or self.boarded(n) or self.behind(n):
                if n.shown:
                    n.shown = False
                    self.host.push(t="draw", op="move", screen=n.screen, moves=[[n.id, n.dx, n.dy, False]])
                continue
            g, rects = at
            if n.parts and g is n.glue and len(rects) == len(n.first) and all(abs(a[2] - a[0] - b[2] + b[0]) < 3 and abs(a[3] - a[1] - b[3] + b[1]) < 3 for a, b in zip(rects, n.first)):
                dx, dy = round(rects[0][0] - n.first[0][0], 1), round(rects[0][1] - n.first[0][1], 1)
                if (dx, dy, True) == (n.dx, n.dy, n.shown):
                    continue
                a, b, x, y = n.box
                if a + dx >= 0 and b + dy >= 0 and x + dx <= n.at["w"] and y + dy <= n.at["h"]:
                    moving, n.dx, n.dy, n.shown = True, dx, dy, True
                    self.host.push(t="draw", op="move", screen=n.screen, moves=[[n.id, dx, dy, True]])
                    continue
            if n.shown or sum(o.shown for o in self.notes) < MOST:
                screens = screens or self.host.screens()
                moving = True
                self.put(n, g, rects, screens)
        self.moved = now if moving else self.moved
        if not self.notes:
            return 9.0
        active = self.touched() < 1.5           # without that, hardly anything scrolls
        if any(now - n.found < 1 and not n.shown for n in self.notes):      # the words are there, and may be painted any moment
            return .05
        return .012 if now - self.moved < .4 else (.05 if active else .25) if any(n.shown for n in self.notes) else (.4 if active else 1.0)

    @staticmethod
    def seen(n):
        """The first place of its words that can be seen now, the one it is at before the others."""
        for g in ([n.glue] if n.glue else []) + [g for g in n.spots if g is not n.glue]:
            try:
                rects = g.now()
                if g.seen(rects):
                    if g.el is not None:        # a row of a list is as wide as the list. The note belongs behind the words in it
                        l, t, r, b = rects[0]
                        rects = [(l, t, min(r, l + scene.wide(g.upto, 12.5 * native.zoom(g.hwnd), 400) + 4), b)]
                    return g, rects
            except (comtypes.COMError, ValueError):
                pass

    @staticmethod
    def touched():
        """Seconds since he last moved the mouse or pressed a key."""
        last = (w.DWORD * 2)(8)                 # its own size, and the tick of the last input
        u.GetLastInputInfo(c.byref(last))
        return ((k.GetTickCount() - last[1]) & 0xFFFFFFFF) / 1000

    def boarded(self, n):
        """A diagram or a lesson lies over everything there."""
        d = self.host.addons.get("draw")
        return bool(d) and any(m["k"] == "board" and m["screen"] == n.screen for m in list(d.made))

    def behind(self, n):
        """Would a note of a window further back lie over the one he works in?"""
        if n.hwnd == self.hwnd or not self.hwnd:
            return False
        x, y = (n.at["x"] + n.dx, n.at["y"] + n.dy) if n.box else (0, 0)
        return not n.box or scene.overlap((n.box[0] + x, n.box[1] + y, n.box[2] + x, n.box[3] + y), frame(self.hwnd))

    def put(self, n, g, rects, screens):
        x, y = (rects[0][0] + rects[0][2]) / 2, (rects[0][1] + rects[0][3]) / 2
        at = next((s for s in screens if s["x"] <= x < s["x"] + s["w"] and s["y"] <= y < s["y"] + s["h"]), screens[0])
        if n.screen not in (None, at["id"]):
            self.host.push(t="draw", op="gone", screen=n.screen, ids=[n.id])
        others = [(a + o.dx, b + o.dy, x + o.dx, y + o.dy) for o in self.notes if o is not n and o.shown and o.screen == at["id"] for a, b, x, y in [o.box]]
        n.parts, n.box = slip([(l - at["x"], t - at["y"], r - at["x"], b - at["y"]) for l, t, r, b in rects], [p["note"] for p in n.pins], at, g.hwnd, others)
        n.screen, n.at, n.glue, n.first, n.dx, n.dy, n.shown = at["id"], at, g, rects, 0, 0, True
        self.push(n)

    def push(self, n):
        self.host.shell("show-overlay", screen=n.screen)
        self.host.push(t="draw", op="add", screen=n.screen, seq=0, groups=[dict(id=n.id, parts=n.parts, dx=n.dx, dy=n.dy, show=True, under=False, bare=True, at=0)])

    def gone(self, notes):
        for n in notes:
            self.notes.remove(n)
            n.shown = False
            if n.parts:
                self.host.push(t="draw", op="gone", screen=n.screen, ids=[n.id])


# ---- what it looks like --------------------------------------------------------
def slip(rects, notes, at, hwnd, others=()):
    """A thin line under the words, and a small note where the window is empty: (parts, box of the note). In the pixels of that monitor."""
    pen = scene.Scene(dict(screen=(0, 0, at["w"], at["h"])), at["scale"], large=access.large())
    e, size = pen.e, 14 * pen.e
    rows = [r for text in notes for r in scene.wrap(text, size, 270 * e, 500)]
    if len(rows) > 6:
        rows[5:] = [rows[5].rstrip(" .,") + "..."]
    wide, high = max(scene.wide(r, size, 500) for r in rows) + 29 * e, len(rows) * size * 1.24 + 13 * e
    x, y = room(rects[0], wide, high, at, hwnd, others, e)
    line = [[(l, b + 1.5 * e), (r, b + 1.5 * e)] for l, _, r, b in rects[:3] if r - l > 4]          # a whole page has no words to underline
    bar = [(x + 8 * e, y + 7 * e), (x + 10.5 * e, y + 7 * e), (x + 10.5 * e, y + high - 7 * e), (x + 8 * e, y + high - 7 * e)]
    return ([pen.ink(line, "lime", 1.8, 160, still=True, thin=True)] * bool(line) + [pen.chip(x + wide / 2, y + high / 2, wide / 2, high / 2, 0), pen.fill(bar, "lime", 1, 160)] +
            pen.text(x + 18 * e, y + high / 2, rows, size, at="start", t=0, weight=500)), (x, y, x + wide, y + high)


def room(r, wide, high, at, hwnd, others, e):
    """Where the note covers the least and is still near: behind the words, under or over them, or before them."""
    f = frame(hwnd)
    l, t, right, b = max(0, f[0] - at["x"]), max(0, f[1] - at["y"]), min(at["w"], f[2] - at["x"]), min(at["h"], f[3] - at["y"])
    if right - l < wide or b - t < high:        # a window smaller than the note
        l, t, right, b = 0, 0, at["w"], at["h"]
    busy, ox, oy = None, 0, 0
    try:
        image, (cx, cy) = picture(hwnd)
        if (big := native.stretch(hwnd)) > 1.01:            # a window that Windows blows up gives its picture as it was before
            image = image[(np.arange(image.shape[0]) / big).astype(int)][:, (np.arange(image.shape[1]) / big).astype(int)]
        x0, y0 = int(max(0, r[0] + at["x"] - cx - 420 * e)), int(max(0, r[1] + at["y"] - cy - 220 * e))
        part = image[y0:max(0, int(r[3] + at["y"] - cy + 220 * e)), x0:max(0, int(r[2] + at["x"] - cx + 760 * e))].astype(np.int16)
        edges = np.zeros(part.shape[:2], bool)
        edges[:, 1:] = (np.abs(np.diff(part, axis=1)) > 14).any(2)
        edges[1:] |= (np.abs(np.diff(part, axis=0)) > 14).any(2)
        if edges.any():                         # otherwise Windows gives no picture of it
            busy, ox, oy = edges, cx + x0 - at["x"], cy + y0 - at["y"]
    except (Trouble, ValueError, OSError):
        pass

    def cost(p):
        x, y = p
        bad = math.hypot(.25 * max(0, r[0] - x - wide, x - r[2]), 5 * max(0, r[1] - y - high, y - r[3])) / e        # on the same line it is clear whose note it is
        bad += 3000 * (x < l or y < t or x + wide > right or y + high > b) + 1500 * any(scene.overlap((x, y, x + wide, y + high), o) for o in others)
        if busy is not None:
            some = busy[max(0, int(y - oy)):max(0, int(y + high - oy)), max(0, int(x - ox)):max(0, int(x + wide - ox))]
            bad += 1400 * float(some.mean()) if some.size else 400
        return bad
    mid, g = (r[1] + r[3] - high) / 2, 10 * e
    tries = [(r[2] + g + 20 * e * i, mid) for i in range(16)] + [(r[0] - g - wide - 20 * e * i, mid) for i in range(8)]
    tries += [(r[0] + 40 * e * i, y) for d in (5, 16, 30, 50, 75, 100) for y in (r[3] + d * e, r[1] - d * e - high) for i in range(-3, 7)]
    x, y = min(tries, key=cost)
    return max(0, min(x, at["w"] - wide)), max(0, min(y, at["h"] - high))

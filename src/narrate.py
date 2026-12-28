"""What it said, what it did and what is in front of him, told again on request. All of it is known here already, so no model is asked.

"Say that again", "go on" after he cut in, "what did you just do", "what is on the screen", "where is the cursor". And for whoever does not
look at the screen: with "Say every step out loud" on, each step is said when it is done, and a question that waits for his yes is read in full.
Without that, a long job says now and then which step is finished.
"""
import json
import re
import threading
import time
from collections import deque

import access
import gaming
import pc
import privacy
import receipts
import reflex
import sent
import silent
import tongue
import when
import words
from pilot import CAPTION, Private

AFTER, STEADY, LOOKS = (15, 30, 60), 2, .25        # seconds of quiet before a long job says how far it is: the first time, the second and the last; how old its last step has to be, or the result would have to wait for these words; how often that is looked at
KEEPS = 180                 # seconds in which "go on" means what he cut off
NOW = r"(?: (?:right now|(?<! just )now|please|thanks|thank you|terp ?pilot|terp|again|for me|exactly|bro|man))*"
AGAIN = re.compile(r"(?:say|repeat) (?:that|it) (?:again|once more|one more time)|repeat (?:that|yourself|what you (?:just )?said|(?:the|your) (?:last )?(?:answer|sentence|question))|say again|come again|pardon(?: me)?|"
                   r"what (?:did you|was it you) (?:just )?(?:say|said)(?: again| just now)?|what was that(?: again)?|i (?:didn't|did not|couldn't) (?:quite )?(?:catch|hear) (?:that|you|it|what you said)|"
                   r"read (?:me )?(?:the|your) last (?:answer|message)(?: again)?")
BARE = r"go on|continue|carry on|keep going"
ON = re.compile(rf"{BARE}|keep talking|go on with (?:that|it|what you were saying)|finish (?:that|what you were saying|your (?:sentence|answer))|(?:what was|tell me|say|give me|and) the rest(?: of (?:it|that|your answer))?|"
                r"what were you (?:saying|going to say|about to say)|(?:so )?you were saying|where were we|what was the last part")
DID = re.compile(r"what (?:did you|have you) (?:just )?(?:do|done|change|changed)(?: just now| there| last)?|what was the last thing (?:that )?you did|what just happened")
BEFORE = re.compile(r"(?:and )?(?:what (?:did you do|was) )?before that")
CLOCK = re.compile(r"what time is it|(?:what's|what is) the time|(?P<day>what day is (?:it|today)|(?:what's|what is) (?:the date|today's date|the date today|today)|what date is it)(?: today)?")
SCREEN = re.compile(r"(?:tell me |read me )?what(?:'s| is) (?:open )?on (?:the|my|this) screen|describe (?:the|my|this) (?:screen|window)|(?:what|which) window (?:is this|am i in)")
FOCUS = re.compile(r"where(?:'s| is) (?:the|my) (?:focus|cursor|caret|keyboard)|what(?:'s| is) (?:focused|in focus)|what has (?:the )?(?:focus|keyboard)|(?:what|which) (?:box|field|control) am i in|where am i typing")
LOUD, STEP = r"(?: (?:out loud|aloud))*", r"(?: (?:step|thing|move)s?(?: (?:that )?you (?:do|take|make))?)"
START = re.compile(rf"(?!read (?:every|each) \w+$)(?:say|speak|announce|read|tell me){LOUD} (?:every|each){STEP}{LOUD}")       # "read each step": that is the recipe on the screen
END = re.compile(rf"(?:stop|quit|don't|do not|no more) (?:say|saying|speak|speaking|announce|announcing|read|reading|telling me|tell me){LOUD} (?:every|each|the|your|all the){STEP}{LOUD}")
KINDS = dict(Edit="box", ComboBox="list", Button="button", Hyperlink="link", CheckBox="check box", RadioButton="option", TabItem="tab", ListItem="row", DataItem="row", TreeItem="row", MenuItem="menu item", Slider="slider", Document="text")
OWN = ("Button", "SplitButton", "MenuItem", "CheckBox", "RadioButton", "Edit", "ComboBox")        # a tab may take its name from a file or folder, just as a row can
USES = ("Edit", "ComboBox", "Button", "SplitButton", "CheckBox", "RadioButton", "TabItem", "Hyperlink")          # in this order they are told


def short(text, most):
    text = words.shown(text)
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(".,;: ") + " and so on"


def small(text):
    """In the middle of a sentence: "clicked Save"."""
    return text[:1].lower() + text[1:]


def stop(text):
    return text if text[-1:] in tuple(".!?\u2026") else text + "."


class Narrate:
    DO, PROMPT, WHOLE = {"narrate"}, "", True       # WHOLE: "what is on the screen" is only "what is" once the usual endings are gone

    def __init__(self, host):
        self.host, self.done, self.steps = host, deque(maxlen=12), []      # done: the last requests that did something; steps: of the one that is running
        self.back, self.asked = 0, 0.0          # how many requests ago he is asking about, and when he did
        self.waiting, self.said, self.busy_, self.lock, self.quiet = [], deque(maxlen=8), False, threading.Lock(), 0.0       # steps still to be said, and what was
        self.long = None                        # how far the job is that is running, see keep_up()

    def on(self):
        """The switch in the settings."""
        try:
            return json.loads((self.host.data / "settings.json").read_text("utf-8-sig")).get("steps") is True
        except (OSError, ValueError, AttributeError):
            return False

    # ---- his words --------------------------------------------------------
    @staticmethod
    def plain(text, ends=NOW):
        return re.sub(ends + "$", "", reflex.START.sub("", " ".join(words.clean(tongue.en(text))) + " ").strip()) if text else ""

    def again(self, text):
        return bool(AGAIN.fullmatch(self.plain(text, NOW.replace("again|", ""))))       # here "again" is part of it

    def rest(self, text):
        """What he has not heard yet, if these words ask for that."""
        s, said = self.host.s, self.plain(text)
        r = s.rest
        if not r or not ON.fullmatch(said) or time.time() - r["at"] > KEEPS:
            return ""
        return "" if s.saying != r["after"] and re.fullmatch(BARE, said) else r["text"]       # something else was said since, "Want me to open it?" or "Stopped.": then a bare "go on" is about that

    def quick(self, text, window):
        s, said, act = self.host.s, self.plain(text), lambda act, **more: dict(do="narrate", act=act, aloud=True, **more)
        if getattr(s.terppilot, "guest", None):    # another program asks. What was said and done here is between the two of us
            return None
        if START.fullmatch(said) or END.fullmatch(said):
            return act("steps", on=bool(START.fullmatch(said)))
        if tongue.code == "en":                 # the answers to these are put together here, in English. In another language the brain gives them
            if SCREEN.fullmatch(said) or FOCUS.fullmatch(said):
                return act("focus" if FOCUS.fullmatch(said) else "screen") if self.reads(window) else None
            if m := CLOCK.fullmatch(said):
                return act("clock", **(dict(day=True) if m["day"] else {}))
            if step := receipts.quick(said):
                return act("asked", **step)
            if DID.fullmatch(said) and (said != "what just happened" or self.done and time.time() - self.done[-1]["at"] < 60):         # else it is about the video
                return act("did")
            if BEFORE.fullmatch(said) and time.time() - self.asked < 40:
                return act("did", before=True)
        if s.state == "live" and s.voice.kind == "chatgpt" or self.host.busy():     # that voice says these itself, and a guide or a reading has an "again" of its own
            return None
        if self.again(text) and s.lastly:
            return act("again")
        if self.rest(text) and not (re.fullmatch(BARE, said) and any(self.plain(r.get("label") or "") == said for r in (getattr(window, "rows", None) or {}).values())):        # a button with that name
            return act("on")

    @staticmethod
    def reads(window):
        """Is there anything to read in it? In a game nothing is read, and some programs only show a picture: then the brain looks at that."""
        if window is None or getattr(window, "hasty", False):
            return True
        if gaming.closed(window.at["window_id"]) == gaming.GAME:
            return False
        try:
            getattr(window, "recent", window.read)()
        except Private:
            return True                         # serve() says so
        return not window.blind

    def serve(self, step, window):
        s, act = self.host.s, step.get("act")
        if getattr(s.terppilot, "guest", None) or act not in ("again", "on", "steps", "did", "asked", "screen", "focus", "clock"):
            raise RuntimeError("Only the user can ask for that.")
        if act in ("again", "on"):
            text = s.lastly if act == "again" else s.rest["text"] if s.rest else "That was all."
            s.rest = s.rest if act == "again" else None
            if s.secret(text, 1e9):             # his notifications: no log may have them the second time either
                self.host.private()
                s.secrets = [*s.secrets, (time.time(), set(words.clean(text)))][-4:]
            return text
        if act == "steps":
            if getattr(self.host, "by_phone", False):
                raise RuntimeError("that is switched at the PC")
            self.host.push(t="say steps", on=step["on"])
            if self.on() != step["on"]:
                raise RuntimeError("the setting could not be written")
            return "Okay, I say every step." if step["on"] else "Okay, I only tell you what came of it."
        if act == "clock":
            return time.strftime("It is %A, %B ") + f"{time.localtime().tm_mday}." if step.get("day") else f"It's {when.clock(time.time())}."
        if act == "asked":                      # the logs have it once. What he hears of it is not written down a second time
            text = receipts.told(s.logs, step.get("answers"), step.get("span"))
            self.host.private()
            s.secrets = [*s.secrets, (time.time(), set(words.clean(text)))][-4:]
            return text
        if act == "did":
            return self.did(step.get("before"))
        if window is None:
            return "No window is open in front."
        try:
            getattr(window, "recent", window.read)()
        except Private:
            return "The window in front is one you keep private, so I do not read it."
        return self.focus(window) if act == "focus" else self.screen(window)

    def told(self, step):
        return dict(again="Said it again", on="Went on", did="Told you what I did", asked="Told you what you said yes and no to", clock="Told you the time", screen="Told you what is there", focus="Told you where the keyboard is").get(step["act"], "Steps out loud: " + ("on" if step.get("on") else "off"))

    # ---- what it did ------------------------------------------------------
    def stepped(self, text, ok, sure=None):
        """A step is done. More about both in app.py: this is what the bar shows. sure: the step and its name, and nothing while nobody knows yet what came of it."""
        s = self.host.s
        if getattr(s.terppilot, "guest", None):        # another program's
            return
        # These steps can outlive the private request. "What did you do?"
        # is a new call, and the speech queue can run after it starts.
        private = getattr(s, "hush", False)
        self.steps.append((privacy.GONE if private else text, ok))
        self.further(sure)
        if private:
            return
        if self.on() and s.state == "live" and not s.mode and (tongue.code == "en" or tongue.say(text) != text) and text not in ("Said it again", "Went on", "Looked at your notifications") and not text.startswith(("Told you ", "Steps out loud")):
            with self.lock:
                self.waiting.append((text, ok))
                begins, self.busy_ = not self.busy_, True
            if begins:
                threading.Thread(target=self.talk, daemon=True).start()

    def noted(self, goal, r):
        steps, self.steps, self.long = self.steps, [], None
        if steps and not any(x.get("do") == "narrate" for x in r.get("steps") or []):
            self.done.append(dict(at=time.time(), goal=goal, steps=steps, status=r["status"], say="" if self.host.s.hush else r.get("say") or ""))
            self.back = 0

    def did(self, before=False):
        self.back, self.asked = self.back + 1 if before else 0, time.time()
        if self.back >= len(self.done):
            return "Nothing before that." if self.done else "I have not done anything yet."
        d = self.done[-1 - self.back]
        n, last = len(d["steps"]), [stop(short(tongue.say(t), 90) + ("" if ok else ", which did not work")) for t, ok in d["steps"][-3:]]
        end = "Then you stopped it." if d["status"] == "stopped" else "" if d["say"].startswith("Done: ") else stop(short(d["say"], 110)) if d["say"] else ""
        return f"You asked: \u201c{short(d['goal'], 90)}\u201d. {f'That took {n} steps. The last three: ' if n > 3 else ''}{' '.join(last)} {end}".strip()

    def forget(self, since):
        self.done = deque((d for d in self.done if d["at"] < since), maxlen=12)
        self.steps, self.waiting = [], []
        self.said.clear()
        if self.long:
            self.long.update(last="", now="", n=0)

    # ---- what is there ----------------------------------------------------
    def focus(self, window):
        r = next((r for r in window.rows.values() if r.get("focused")), None)
        if r is None:
            return "Nothing in this window has the keyboard."
        kind, name = KINDS.get(r["role"], "part"), short(r.get("label") or r.get("hint") or "", 50)
        has = f"The keyboard is in the {name} {kind}." if name else f"The keyboard is in a {kind} without a name."
        if r.get("is_password") or any(privacy.BOX.search(words.shown(r.get(k))) for k in ("label", "hint")):       # a long name may say what it is only at the end
            return has + " What is in it I do not read out."
        value = short(r.get("value") or "", 100) if r["role"] in ("Edit", "ComboBox") else ""
        return has + (f" It says: {stop(value)}" if value else " It is empty." if r["role"] == "Edit" else "")

    def screen(self, window):
        """The app, the title, what it asks, where the keyboard is, how it begins, and six things to use."""
        app, title = re.sub(r"(?i)\.exe$", "", window.app or "").capitalize(), short(window.title, 70)
        out = [f"{app}: {title}." if app and app.casefold() not in title.casefold() else f"{title or app or 'A window without a name'}."]
        if window.blind:
            return out[0] + " I cannot read what is in it. Ask what am I looking at, and I look at its picture."
        if getattr(window, "asks", ""):
            out.append(f"It asks: {stop(short(window.asks, 130))}")
        if any(r.get("focused") for r in window.rows.values()):
            out.append(self.focus(window))
        first = next((t for t in window.labels if len(words.clean(t)) > 3), "")
        if first and not getattr(window, "asks", ""):
            out.append(f"It begins: {stop(short(re.split(r'(?<=[.!?]) ', words.shown(first))[0], 110))}")
        names = []
        spare = getattr(window, "spare", lambda r: False) if not hasattr(window, "tap") else lambda r: False
        for role in USES:
            names += [short(r["label"], 28) for r in window.rows.values() if r["role"] == role and r.get("label") and r.get("enabled") is not False and r["label"] not in CAPTION and not spare(r) and r not in (getattr(window, "tabs", None) or ())]
        names = list(dict.fromkeys(names))
        some = names[:6]
        while sum(len(x.split()) for x in some) > 18:           # nobody keeps a longer list in his head
            some.pop()
        if some:
            more = len(names) - len(some)
            out.append(f"You can use: {', '.join(some)}{f', and {more} more' if more else ''}.")
        return " ".join(out)

    # ---- every step out loud ----------------------------------------------
    def talk(self):
        """Steps are quicker than words. What has piled up while it talks is said in one go, so it never falls behind."""
        s = self.host.s
        while True:
            with self.lock:
                if not self.waiting or s.state != "live":
                    self.waiting, self.busy_ = [], False
                    return
            if s.speaking or s.pending or time.perf_counter() < self.quiet:
                time.sleep(.03)
            else:
                self.catch_up()

    def catch_up(self):
        """Says what is still to be said about the steps, before anything else is."""
        if not self.waiting or not self.lock.acquire(timeout=.3):
            return
        try:
            some, self.waiting = self.waiting, []
            s = self.host.s
            if not some or s.mode or s.terppilot.halted or getattr(s, "aside", bool)():       # the last: it began by itself, and he is in a video call
                return
            n, last = len(some), [small(short(tongue.say(t), 50)) + ("" if ok else ", which did not work") for t, ok in some[-2:]]
            text = f"{n} steps, the last two: " * (n > 2) + ", ".join(last) + "."
            text = text[:1].upper() + text[1:]
            self.said.append(text)
            self.quiet = time.perf_counter() + (.8 if s.alone else 2)        # until it has begun
            s.log("tell", text=text)
            (s.give if access.reads() else s.voice.say)("[read] " + text)
        except RuntimeError as e:
            self.host.log("note", text=str(e))
        finally:
            self.lock.release()

    # ---- a long job -------------------------------------------------------
    def further(self, sure):
        job = getattr(self.host.s, "job", None)
        if job is None:
            return
        begins = self.long is None or self.long["job"] is not job
        if begins:
            self.long = dict(job=job, n=0, last="", said="")
        self.long.update(at=time.perf_counter(), now="")
        if sure:
            self.long.update(n=self.long["n"] + 1, last="" if getattr(self.host.s, "hush", False) else self.brief(*sure))
        if begins:
            threading.Thread(target=self.keep_up, args=(self.long,), daemon=True).start()

    def named(self, name, row=None, own=False):
        """The name, if it may be said without being asked for: he said it himself, or it is a short one of the program's own. What stands in a page, a mail or a title can be private, or meant to be read out to him."""
        name, window = words.shown(name), getattr(self.host.s.terppilot, "window", None)
        said, his = words.clean(name), set(words.clean(getattr(self.host.s, "active", None) or ""))
        own = own or bool(row) and row.get("role") in OWN and not hasattr(window, "tap") and not row.get("is_password")
        return name if said and (set(said) <= his or own and len(said) <= 3 and len(name) <= 30 and not re.search(r"[/\\@\d]", name)) else ""

    def brief(self, step, name):
        """A finished step in a few words that others may hear. Nothing for the parts: "Noted: ..." has his words in it, and "Making a lesson" is not finished. Those are only counted."""
        do, rows = step.get("do"), getattr(getattr(self.host.s.terppilot, "window", None), "rows", None) or {}
        row = rows.get(step.get("id")) or {}
        kind = "something" if row.get("role") not in KINDS else f"a{'n' * (KINDS[row['role']][0] in 'aeiou')} {KINDS[row['role']]}"
        if do == "set":
            return "erased it" if name == "erase" else "searched" if name.startswith("results for ") else f"filled in {self.named(name, row) or 'a box'}"
        if do == "click":
            return f"clicked {self.named(name, row) or kind}"
        if do == "open":
            return f"opened {self.named(step.get('app') or name, own=True) or 'it'}"
        if do == "scroll":
            return "" if step.get("on") else "scrolled"
        if do == "key":
            return f"pressed {step.get('keys')}"
        return dict(type="typed it in", menu="chose from a menu", point="clicked something", go="opened a page", tab="switched to another tab", window="switched to another window", undo="put it back").get(do, "")

    def begun(self, step, name):
        """This has begun and is not done yet: "opening Discord"."""
        if self.long and not getattr(self.host.s, "hush", False):
            do = step.get("do")
            what = dict(set="searching", tab="switching to another tab", window="switching to another window", go="opening a page").get(do) or f"opening {self.named(name, own=do == 'open') or 'it'}"
            self.long.update(now=what, rounds=self.rounds())

    def rounds(self):
        """How often the brain was asked. Once more than when a step began: that step is over, whatever came of it."""
        return len(getattr(self.host.s.terppilot, "clock", None) or ())

    def keep_up(self, mine):
        """Nobody has said anything for a while and the work goes on: then he hears what is finished. Three times at most, each time later, and never the same twice."""
        s, told, idle = self.host.s, 0, 0
        quiet = s.asked[1]
        while told < len(AFTER) and idle < 40:
            time.sleep(LOOKS)
            if self.long is not mine or s.job is not mine["job"]:
                return
            idle = 0 if s.active else idle + 1              # with the live voice it can begin before anybody knows that it is a request
            now, quiet = time.perf_counter(), max(quiet, s.stilled, s.wrote)
            if self.taken(s):
                quiet = now
            elif s.active and now - quiet >= AFTER[told] and now - mine["at"] >= STEADY and (text := self.so_far(mine)) and text != mine["said"]:
                quiet = now
                if self.on():                   # he hears every step
                    return
                if not self.host.busy() and not pc.others(self.host) and self.volunteer(text):         # not into a guide or a reading, and not into his stream or call
                    mine["said"], told = text, told + 1

    def taken(self, s):
        """Is somebody talking, does a question wait, or did he want it quiet?"""
        blind = getattr(s.ears, "model", None) is None and s.heard_from and s.ear is None           # only the window hears that he talks
        return bool(s.state != "live" or s.mode or silent.on or s.speaking or s.pending or s.pondering or s.away or s.trying or s.ears.talking or blind or s.piece[0] or s.dictation.on or s.ringing
                    or s.terppilot.halted or s.voice.kind == "none" or time.time() < self.host.shown or time.perf_counter() < self.quiet)

    def so_far(self, mine):
        """Only what is known: the last step that is finished, and what has begun. Of a private window, and in another language, just how many."""
        s, last, n = self.host.s, mine["last"], mine["n"]
        if not n:
            return ""
        if tongue.code != "en" or not last or s.hush or sent.BOOK.here() or s.secret(last, 1e9) or privacy.names.hides(both := f"{last} {mine['now']}", both):
            return tongue.say("Still on it, one step is done." if n == 1 else f"Still on it, {n} steps are done.")
        now = mine["now"] if mine["now"] and mine["rounds"] == self.rounds() else ""
        return f"Still on it. Last finished: {stop(small(short(last, 50)))}" + (f" Now {stop(small(short(now, 50)))}" if now else "")

    def volunteer(self, text):
        s = self.host.s
        if not s.asking.acquire(blocking=False):            # a question is on its way to him
            return False
        try:
            if self.taken(s) or not s.active:
                return False
            self.said.append(text)
            self.quiet = time.perf_counter() + (.8 if s.alone else 2)
            s.log("tell", text=text)
            (s.give if access.reads() else s.voice.say)("[read] " + text)       # word for word: in its own words the live voice could make "clicked Send" into "it is sent"
            return True
        except RuntimeError as e:
            self.host.log("note", text=str(e))
            return False
        finally:
            s.asking.release()

    def without(self, text):
        """What was said, without the steps: they would push the talk itself out of what the brain is told."""
        for line in self.said:
            text = text.replace(line, "")
        return " ".join(text.split())

    def result(self, say):
        """What came of something he could see. The step has named it already."""
        return "Done." if say.startswith("Done: ") else "" if say == "Read out your notifications." else say

    def around(self):
        return ""

    def stop(self):
        self.waiting = []

    def close(self):
        self.stop()
        self.long = None

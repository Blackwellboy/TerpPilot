"""Started without its model: on a train, or before the model server at home is up. What needs no model works at once, the rest is answered honestly, and the brain joins by itself.

    Absent    sits where the planner will be. It never reads or asks anything, it only says that nobody is there
    Limited   looks every few seconds whether the model answers, brings the real planner, and says so on the bar

Nothing here goes to another service than the one he chose: it knocks at that one's door, as line.py does.
"""
import threading
import time

import accounts
import brain as brains
import choices
import line
import parts
import spare

LOOK, MOST = 4, 60                 # seconds between two looks; and at most, once something answered there and it was still no use
ANYWAY = 20                        # seconds in which a button lets him try all the same: longer, and Talk would be gone for that
GLANCE = 1.5                       # so long a request waits to hear whether it has come back this very moment


def home(m):
    """What his own model server on this PC is called, or nothing if this model is somewhere else."""
    if m["use"] != "local" or not parts.at_home(m):
        return ""
    _, host, port = parts.where(m)
    return choices.SERVERS.get(f"http://127.0.0.1:{port}/v1") or f"The model server on port {port}"


def start_server(name):
    """The server is unreachable. We have no evidence against the selected model."""
    if name == "Ollama":
        return "Start Ollama from the Windows Start menu"
    if name == "LM Studio":
        return "Start the server in LM Studio's Developer tab"
    return f"Start {'the server' if name.startswith('The ') else name} or check the port in Settings under Brain"


def place(role, s=None):
    """Where this part is asked, as parts.reaches() lists it."""
    s = s or parts.now()
    return (parts.VOICE if s["voice"]["use"] == "chatgpt" else None) if role == "voice" else parts.where(s[role])


def unless(gone, role, build):
    """Builds this part, but not where it is known already that nothing answers: finding that out once more takes seconds."""
    def built():
        if (at := place(role, spare.setup(role))) in gone:
            raise line.Away(at)
        return build()
    return built


def later(who, how, gone):
    """Can this sign-in only be done once the connection is back? Then the start does not wait for it."""
    return how in ("out", "key", "metered", "unverified") and (parts.VOICE if who == "chatgpt" else parts.where(dict(use=who))) in gone


def spares(s, role):
    """Is there a second model, see spare.py, that can stand in for this part now?"""
    if spare.setup(role):
        return True
    return bool(s.spare.could(role, line.Away(place(role)))) and line.reaches(*parts.where(parts.now()["spare"])[1:])


def lacks(s, gone):
    """The planner is there, and another part is not. One line for him."""
    if not gone or getattr(s, "limited", None):
        return ""
    waits = place("thinker") in gone and not spares(s, "thinker")
    out = ["hard questions have to wait"] * waits + ["the live voice does too" if waits else "there is no live voice yet, but you can type"] * (place("voice") in gone)
    return f"{home(parts.now()['thinker']) or place('thinker')[0] if waits else place('voice')[0]} does not answer, so {' and '.join(out)}" if out else ""


class Absent(brains.Warm):
    """Nobody is there. Session.mend hears of it at once and asks Limited what to do."""
    long, cut = brains.LONG, 0

    def __init__(self, limited):
        self.limited = limited

    def ask(self, text, on_text=None, picture=None):
        raise brains.Down("There is no model yet.")

    def gone(self):
        return False

    def kill(self):
        """There is no program behind it that could be ended."""

    close = kill


class Limited:
    """The time until the planner is there."""

    def __init__(self, session):
        self.s, self.brain, self.mine = session, Absent(self), None         # mine: his own TerpPilot. Another program's can stand in its place for a while
        self.over, self.nudge, self.back, self.news = threading.Event(), threading.Event(), threading.Event(), threading.Condition()
        self.coming, self.looks, self.failed = False, 0, 0      # is the planner starting; how often it was looked; how often something answered and it was still no use
        self.vain = 0.0                 # until when a spare that did not work is not tried again: each time says so on the bar
        self.offered = None             # the button to try anyway, while it is on the bar
        self.why = self.fix = ""        # what is wrong besides the connection, and whose sign-in would help

    def begin(self):
        self.mine = self.s.terppilot
        threading.Thread(target=self.watch, daemon=True, name="offline").start()

    # ---- what he is told --------------------------------------------------
    def text(self):
        """The answer to a request that needs the model."""
        m = parts.now()["brain"]
        if self.why:
            return f"{self.why} Until then only short commands work."
        if name := home(m):
            return f"{name} does not answer, so only short commands work now. {start_server(name)}. I reconnect automatically."
        if m["use"] == "local":
            return f"I cannot reach {parts.where(m)[0]}, so only short commands work now. Start the server on that PC and check its address in Settings under Brain."
        return f"I cannot reach {parts.where(m)[0]}, so only short commands work now. The rest works again by itself once it is back."

    def card(self):
        """What the bar shows meanwhile."""
        m = parts.now()["brain"]
        own = home(m)
        if self.why:
            sub = "Only short commands work until then"
        elif own:
            sub = "Short commands work. " + start_server(own)
        elif m["use"] == "local":
            sub = "Short commands work. Check the server on the other PC"
        else:
            sub = "Short commands work. Hotel Wi-Fi? Sign in to it" if self.offered else "Short commands work, the rest when it is back"
        return dict(t="limited", on=True, text=self.why.rstrip(".") or (f"{own} does not answer" if own else f"No connection to {parts.where(m)[0]}"), sub=sub, fix=self.fix or ("anyway" if self.offered else ""))

    def offer(self):
        """He asked, and nothing answers for a while now. What is looked at from here is not all there is, such as a way out of a company's network: he may know better."""
        def over():
            self.offered = None
            if not self.over.is_set() and self.absent():
                self.s.push(**self.card())
        if self.offered or self.why or self.looks < 3 or line.blind or home(parts.now()["brain"]):
            return
        self.offered = threading.Timer(ANYWAY, over)
        self.offered.daemon = True
        self.offered.start()
        self.s.push(**self.card())

    # ---- bringing it back -------------------------------------------------
    def absent(self):
        return self.mine.brain is self.brain

    def set(self, **now):
        with self.news:
            self.__dict__.update(now)
            self.news.notify_all()

    def watch(self):
        while not self.over.is_set() and self.absent():
            self.nudge.clear()                  # before the look: who asks from now on gets another one
            usual, joined = line.reaches(*place("brain")[1:]), False
            there = usual or time.monotonic() >= self.vain and spares(self.s, "brain")
            self.set(coming=there)
            if not there and self.why:          # it was there and is gone again: what was wrong with it is no longer what is wrong
                self.trouble("", "")
            if there and not self.over.is_set():
                try:
                    joined = self.join(usual)
                except Exception as e:          # it has to go on looking whatever happens
                    self.trouble("", "", e)
            self.set(coming=False, looks=self.looks + 1, failed=0 if joined or not there else self.failed + 1)
            if joined:
                break
            self.nudge.wait(LOOK if self.fix else min(MOST, LOOK * max(1, self.failed)))
        if not self.over.is_set():
            self.done()

    def join(self, usual=True):
        """Something answers there, or if not usual, where the spare is. Starts the real planner and puts it in its place. Gives whether that is settled."""
        s, setup, addons = self.s, parts.now(), self.s.host.addons
        who = setup["brain"]["use"]
        if usual and who in accounts.NAMES and (how := accounts.required(who)) not in ("in", "unknown"):
            head, _, click = accounts.words(who, how)
            return self.trouble(head + ".", who if click else "")
        try:
            fresh = s.new_brain() if time.monotonic() < self.vain else s.spare.first(unless(() if usual else (place("brain"),), "brain", s.new_brain))
        except Exception as e:
            if s.spare.bad > time.monotonic() > self.vain:
                self.vain = time.monotonic() + spare.MOST
            return self.trouble("" if isinstance(e, line.Away) and str(e) == str(line.Away(place("brain"))) else brains.plainly(e), "", e)          # a hotel's sign-in or a wrong clock has words of its own
        with self.mine.busy:
            late = parts.now() is not setup or s.host.addons is not addons          # he chose something else on the settings page meanwhile
            mine = not self.over.is_set() and not late and self.absent()
            if mine:
                self.mine.brain, s.goals, self.mine.sent = fresh, 0, 0
        if not mine:
            fresh.close()
        return mine or not self.absent()

    def trouble(self, why, fix, e=None):
        """It answers, and still does not work. He is told once what it is."""
        if e:
            self.s.log("note", text=f"no brain yet: {e!r}"[:300])
        new = (why, fix) != (self.why, self.fix)
        self.why, self.fix = why, fix
        if new:
            self.s.push(**self.card())
        return False

    def done(self):
        """The planner is there, or he picked another one. What else could not start is tried now."""
        s, mine, stands = self.s, parts.now()["brain"], spare.setup("brain")
        name = parts.where(stands["brain"] if stands else mine)[0]
        s.limited = None
        s.push(t="limited", on=False, text="Your spare model has taken over" if stands else "Everything works again", sub=f"Until {parts.called(mine['model'])} works again" if stands else "", fix="")
        s.log("note", text=f"the brain is there: {name}")
        self.back.set()
        for what, do in (("searcher", lambda: s.searcher or s.warm_search()), ("thinker", self.thinker), ("voice", self.voice)):
            try:
                do()
            except Exception as e:              # each of them is tried again when it is needed
                s.log("note", text=f"no {what} yet: {e!r}"[:200])

    def thinker(self):
        s, setup = self.s, parts.now()
        new = None if s.thinker else s.new_thinker()
        if new and (s.thinker or parts.now() is not setup or self.over.is_set() or s.spare.closed.is_set()):       # a request was faster, he chose another one, or the program was closed: close() does not know this one any more
            new.close()
        elif new:
            s.thinker = new

    def voice(self):
        """The live voice, so that his first call need not wait for it."""
        s = self.s
        with s.door:
            if place("voice") and s.state != "live" and getattr(s.voice, "p", 1) is None:
                s.voice.connect()

    # ---- a request that needs it ------------------------------------------
    def follow(self, stopped):
        """The planner that can go on with a request, if it is there by now. Else what he is told, at once: his next short command must not stand in line behind this one."""
        if not self.failed:
            seen, end, told = self.looks, time.monotonic() + GLANCE, False
            self.nudge.set()
            with self.news:
                while self.absent() and not stopped() and not self.over.is_set() and (self.coming or self.looks == seen and time.monotonic() < end):
                    if self.coming and not told and time.monotonic() > end:
                        self.s.push(t="step", text="The model is just starting", ok=True)
                        told = True
                    self.news.wait(.05)
        self.nudge.set()
        if stopped():
            return None
        if self.absent():
            self.offer()
            raise brains.Down(self.text())
        return self.mine.brain

    def keeps(self, job, wait):
        """Something he had planned, due while nobody can do it: it runs as soon as somebody can, for so many seconds. Once, and nothing of it has run yet."""
        back = job[3]
        if back.held is not None:
            return False
        with back.mutex:                        # as if its turn had not come: whoever gives it up ends nothing else with it
            back.begun, back.held = False, True

        def hold():
            self.back.wait(wait)
            back.held = False
            if not self.over.is_set():
                self.s.jobs.put(job)
        threading.Thread(target=hold, daemon=True).start()
        self.s.push(t="result", status="error", text="That was planned for now and needs the model. I do it if that is back within ten minutes.", ms=0)
        return True

    def close(self):
        self.over.set()
        self.nudge.set()
        self.back.set()

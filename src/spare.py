"""A second model for when the first one is away. He names it himself, as [spare] in data/setup.toml; without that part nothing in here ever does anything.

When the planner or the one that thinks cannot be reached, or its limit is used up, the spare takes that place, the request goes on with it, and the bar says so once.
It is started only then, because a model at home needs a lot of memory. The usual one is looked for now and then, gets its place back between two requests, and the
spare is closed. A question that a model turned down is never put to the spare, and neither is anything he has stopped.
"""
import re
import threading
import time

import brain as brains
import line
import meter
import parts

LOOK, TRY, MOST = 30, 120, 1800         # seconds until the usual one is looked for: when it was away, when its limit was reached and nobody knows until when, and at most, as each vain look doubles it
RECHECK = 6 * 3600                      # a limit can end before its time: he bought more, or the service was generous
FULL = 99                               # percent of a plan from which it is that one that stopped it
REST = 60                               # seconds in which a spare that did not work is left alone
LIMIT = re.compile(r"(?i)you(?:'ve| have) (?:hit|reached) your|(?:you're|your org is) out of|out of (?:extra )?usage|usage ?limit|(?:hour|weekly|daily|session|rate|opus|sonnet) limit reached|credit balance|no credit left|plan is used up|says that is too much")
OUT, USED = {}, set()                   # role -> Out, for the roles that the spare has right now; to whom it sent something since the start


class Out:
    """The usual model for one role, while the spare stands in for it."""

    def __init__(self, role, e, kind):
        s = parts.now()
        self.role, self.e, self.kind, self.usual, self.spare = role, e, kind, s[role], s["spare"]
        self.wait, self.at, self.anew = (LOOK if kind == "away" else TRY), None, -REST        # anew: when the spare was last given another conversation, because it broke off

    def holds(self):
        """Not any more once he chose something else on the settings page: that is in its place already."""
        s = parts.now()
        return s[self.role] == self.usual and s.get("spare") == self.spare

    def plan(self):
        """When to look again."""
        now, again = time.time(), again_at(self.usual) if self.kind == "limit" else 0
        self.at = min(again + 5, now + RECHECK) if again else now + self.wait
        self.wait = min(MOST, 2 * self.wait)


def setup(role):
    """The parts in force while the spare has this role, or nothing when all is as usual."""
    held = {r: o for r, o in list(OUT.items()) if o.holds()}
    if role not in held:
        return None
    # A retry cannot enable pictures. Keep the restriction per role and the spare unchanged for gave_up().
    text_only = frozenset(r for r, o in held.items() if not o.usual.get("sees", True))
    return {**parts.now(), **{r: o.spare for r, o in held.items()}, "_text_only": text_only}


def why(e):
    """"away", "limit", or nothing: then another model would not help, or must not be asked."""
    x = e
    while x is not None:
        if isinstance(x, brains.Refused):       # also one that came in just as the line went dead
            return ""
        x = x.__cause__
    return "away" if isinstance(e, line.Away) else "limit" if LIMIT.search(str(e)) else ""


def broke(e):
    """Did it stop in the middle, while the model itself is there?"""
    return isinstance(e, line.Broke) or isinstance(e.__cause__, line.Broke)


def again_at(m):
    """When the plan behind this model starts again, if the service said so. A limit for one kind of model counts only for that kind."""
    who = dict(claude="Claude", chatgpt="ChatGPT").get(m["use"])
    mine = lambda what: ", " not in what or what.split(", ", 1)[1].casefold() in m["model"].casefold()
    return max((p["again"] for p in meter.book.current() if p["who"] == who and p["used"] >= FULL and mine(p["what"])), default=0)


def hand(session):
    """The work thread has this while it does a request. The usual one gets its place back only between two: in the middle of one it would not know the goal."""
    return session.__dict__.setdefault("in_hand", threading.RLock())


def between(session):
    """The work thread is done with a request, also when it fell over in the middle of it."""
    try:
        hand(session).release()
    except RuntimeError:                    # it had none
        pass


class Spare:
    def __init__(self, session):
        self.s, self.lock, self.closed, self.bad, self.watching = session, threading.RLock(), threading.Event(), 0.0, False
        self.mine, self.news = None, ""         # his own TerpPilot, as another program's can stand in its place for a while; what there was to tell before the bar was ready
        OUT.clear()

    # ---- the spare takes over -----------------------------------------------
    def could(self, role, e):
        """Is there one that may help against this?"""
        m, was, kind = parts.now().get("spare"), parts.now()[role], why(e)
        same = m and (parts.where(m) == parts.where(was) if kind == "away" else all(m.get(k) == was.get(k) for k in ("use", "model", "address", "key")))
        return kind if m and not same and time.monotonic() >= self.bad else ""

    def takes(self, role, e, failed=0, stopped=lambda: False):
        """The usual model for this role broke off with e. Says whether the spare has its place from now on. failed: how often it did for this request."""
        kind = self.could(role, e)
        if not kind or stopped():
            return False
        if setup(role):                         # already, and this was a conversation from before that
            return True
        if kind == "away" and not failed and e.back(.5, stopped):          # it was only a moment
            return False
        m = parts.now()["spare"]
        if not line.reaches(*parts.where(m)[1:]) or stopped():
            return False
        with self.lock:
            first = not any(o.holds() for o in OUT.values())
            OUT[role] = Out(role, e, kind)
            USED.add(parts.goes(m))
            leaves = parts.goes(m) and not parts.goes(parts.now()[role])
            if not self.watching:
                self.watching = True
                threading.Thread(target=self.watch, daemon=True, name="spare").start()
        self.clear(role)
        if first or leaves:                     # that something leaves this PC now is told for each of the two, since the other one gets something else
            self.tell(e, role, m)
        return True

    def tell(self, e, role, m):
        """Who thinks now, in one sentence, and where his words go if they stayed here before."""
        to = parts.goes(m)
        text = f"{brains.plainly(e)} Until it works again, {parts.told()['spare']}, takes over." + (f" {'Hard questions, and what they are about, go' if role == 'thinker' else 'What you ask and what stands in your windows goes'} to {to} meanwhile." if to and not parts.goes(parts.now()[role]) else "")
        self.s.log("away", why=text)
        if getattr(self.s, "terppilot", None):
            self.s.push(t="step", text=text, ok=False)
            threading.Thread(target=self.s.speak, args=(text,), daemon=True).start()
        else:                                   # it is only starting, and "ready" would wipe it off the bar. app.py shows it right after that
            self.news = f"{self.news} {text}".strip()

    def first(self, build):
        """The first planner of the day. A plan that is used up by then does not keep the program shut."""
        try:
            return build()
        except Exception as e:
            if not self.takes("brain", e, 1):
                raise
            try:
                return build()
            except Exception as x:
                self.fails("brain", x)
            raise

    def planner(self, e, failed, old, same):
        """One that goes on with the request that broke off with e, nothing if the spare is no help, False if he said stop. It is told what is done already, like every new planner."""
        s = self.s
        stopped = lambda: s.terppilot.halted
        if not self.takes("brain", e, failed, stopped):
            return None
        try:
            fresh = self.start(s.new_brain, stopped)
        except Exception as x:
            self.fails("brain", x)
            return None
        if fresh is None:
            self.leaves("brain")
            return False
        old.kill()
        s.goals, s.terppilot.sent = 0, 0
        if not same():                          # a model at home can take a minute to load
            s.terppilot.brain = fresh
            raise brains.Down("That window shows another page by now, so I stopped. Ask me again if you still want it.")
        return fresh

    def start(self, build, stopped):
        """Builds it, and does not keep a stop waiting for that."""
        got, wrong, late = [], [], threading.Event()

        def go():
            try:
                got.append(build())
                if late.is_set():
                    got[0].close()
            except Exception as e:
                wrong.append(e)
        t = threading.Thread(target=go, daemon=True)
        end, self.s.away = time.monotonic() + (300 if parts.now()["spare"]["use"] == "local" else 60), True        # as long as at a start. away: this time is not held against a request
        t.start()
        try:
            while t.is_alive() and not stopped() and time.monotonic() < end:
                t.join(.05)
        finally:
            self.s.away = False
        if t.is_alive() or stopped():
            late.set()
            if not t.is_alive() and got:
                got[0].close()
            if not stopped():
                raise brains.Down("It took too long to start.")
            return None
        if wrong:
            raise wrong[0]
        return got[0]

    # ---- it does not work either ----------------------------------------------
    def gave_up(self, role, e, brain=None):
        """What to go by after e. If it was the spare that is away as well, that is what the usual one had. brain: the one that broke off; without it, whichever could not be started."""
        if not parts.now().get("spare") or not (getattr(brain, "runs", None) == parts.now()["spare"] if brain else setup(role)):
            return e
        if isinstance(e, brains.Refused) or brain and not why(e):
            return e
        o = OUT.get(role)
        if brain and not (o and o.holds()):     # it failed before, and this is only what was left of its conversation. Nobody waits for the spare: the usual one may be there
            brain.kill()
            return line.Away(parts.where(parts.now()[role]))
        if brain and broke(e) and time.monotonic() - o.anew > REST and line.reaches(*parts.where(parts.now()["spare"])[1:]):      # it is there, and only this answer broke off, or its talk grew too long: takes() gives it another one
            o.anew = time.monotonic()
            return e
        o = self.fails(role, e)
        brain and brain.kill()
        if o is None or o.kind == "away":
            return o.e if o else e
        raise brains.Down(f"{brains.plainly(o.e)} Your spare model does not work either: {brains.plainly(e)}") from e

    def fails(self, role, e):
        self.bad = time.monotonic() + REST
        self.s.log("note", text=f"the spare does not work: {e!r}"[:300])
        self.s.push(t="note", text=f"Your spare model does not work: {brains.plainly(e)}")
        return self.leaves(role)

    def leaves(self, role):
        with self.lock:
            o = OUT.pop(role, None)
        self.clear(role)
        return o

    def thinks(self, role, e, failed):
        """The same for a hard question. That changes nothing on the screen, so it is simply put again."""
        return self.takes(role, e, failed, lambda: self.s.terppilot.halted or self.s.terppilot.gone())

    # ---- the usual one comes back -----------------------------------------------
    def watch(self):
        while not self.closed.wait(1):
            for role, o in list(OUT.items()):
                if not o.holds():
                    with self.lock:
                        if OUT.get(role) is o:
                            del OUT[role]
                elif o.at is None:              # only now: the service tells when its limit ends right after it said no
                    o.plan()
                elif time.time() >= o.at:
                    self.look(role, o)
            with self.lock:
                if not OUT:
                    self.watching = False
                    return

    def look(self, role, o):
        """Is it there again? One real answer from it is the proof."""
        s, now = self.s, parts.now()
        if not line.reaches(*parts.where(o.usual)[1:]):
            return o.plan()
        fresh = None
        try:
            fresh = (s.new_brain if role == "brain" else s.new_thinker)(now)
            if role == "thinker" and isinstance(fresh, brains.Web) and not fresh.slow:        # with a key it starts without asking anything. One at home would lose the planner's rules over it
                fresh.ask("Warm up. Reply with the word ok only.")
        except Exception as e:
            fresh and fresh.close()
            o.e, o.kind = (e, why(e)) if why(e) else (o.e, o.kind)
            return o.plan()
        if self.back(role, o, fresh) and not OUT:
            s.push(t="note", text=f"{parts.called(o.usual['model'])} works again and takes over from your spare")

    def back(self, role, o, fresh):
        s, mine = self.s, self.mine or self.s.terppilot
        while not hand(s).acquire(timeout=.5):     # a request is on its way. It is finished with the one that knows it
            if self.closed.is_set() or OUT.get(role) is not o:
                fresh.close()
                return False
        try:
            with mine.busy if role == "brain" else self.lock, self.lock:           # busy: what was called off may still be running to its end
                if fits := OUT.get(role) is o and o.holds() and not self.closed.is_set():
                    del OUT[role]
                    if role == "brain":
                        old, mine.brain, s.goals, mine.sent = mine.brain, fresh, 0, 0
                    else:
                        old, s.thinker = s.thinker, fresh
        finally:
            hand(s).release()
        if not fits:
            fresh.close()
            return False
        self.clear(role, True)
        old and old.close()
        return True

    def clear(self, role, back=False):
        """The other conversations for this role are begun anew when they are needed, with whoever has it then."""
        s = self.s
        if role == "brain":
            looker, s.searcher = getattr(s, "searcher", None), None
            looker and looker.kill()
            if getattr(s, "outside", None):
                s.outside.goals = 99            # that is how it is told to make its planner anew
        elif not back:
            thinker, s.thinker = getattr(s, "thinker", None), None
            thinker and thinker.kill()
        for m in getattr(getattr(s, "host", None), "minds", {}).values():
            if m.role == role:
                threading.Thread(target=empty, args=(m,), daemon=True).start()

    def close(self):
        self.closed.set()


def empty(mind):
    with mind.lock:                             # what it is answering is finished first
        real, mind.real = mind.real, None
    if real:
        real.close()

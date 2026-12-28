"""The one door to the parts (add-ons). Whatever the program wants of a part goes through here.

Parts are written by many people, and one day one of them is broken: it raises an error, gives something that makes no sense, or never comes back.
Then it costs its own answer and nothing else. The next part is asked, the caller goes on with the answer it named for that case, and the user is told once
which part it is. Where a yes of his depends on the answer, the caller names the one that asks him.

Nobody can end a function that does not come back. One can only stop waiting for it, so a part answers on a thread of its own ("hand").
That costs about 0.2 ms for one part and 0.6 ms for a round of 45 (lab/broken_test.py speed).
"""
import ctypes
import inspect
import operator
import threading
import time

WAIT, LOST, START, END = 2.0, 8.0, 30.0, 15.0       # seconds: for a short question; until one that has not come back counts as broken, a step after Stop as well; to begin with; to close
SLIPS = (AttributeError, LookupError, NameError, TypeError, ArithmeticError, AssertionError, UnicodeError)        # a mistake in the code, never a sentence for the user
NO = object()                            # no answer, where None is one
FREE, LOCK = [], threading.Lock()        # hands with nothing to do
ASKING = threading.local()               # who: the add-on whose step this thread is doing, see extras.py. A hand asks him in that name as well


class Hand(threading.Thread):
    """Asks parts for somebody who does not want to wait for ever."""

    def __init__(self):
        super().__init__(daemon=True, name="part")
        self.turn, self.job, self.by, self.at, self.left = threading.Semaphore(0), None, None, "", False      # by: whom it stands in for; at: the part it is asking; left: nobody waits for it any more
        self.start()

    def run(self):
        ctypes.WinDLL("ole32").CoInitializeEx(None, 0)      # like every other thread that asks Windows' own parts, see page.py
        while True:
            self.turn.acquire()
            self.job()
            self.job, self.by, self.at = None, None, ""
            with LOCK:
                if self.left or len(FREE) > 7:
                    return
                FREE.append(self)


def me():
    """The thread that this is done for: who asks "is this the worker?" does not mean the hand."""
    return [*above()][-1]


def above():
    """This thread, the one it stands in for, and so on up."""
    t = threading.current_thread()
    while t:
        yield t
        t = getattr(t, "by", None)


def left():
    """Is this a part that nobody waits for any more? What it was asked for is over, so it may not press, ask or say anything now."""
    return any(getattr(t, "left", False) for t in above())


class Lane:
    """An RLock that a hand may pass while the one it stands in for holds it: that one waits for the hand, so nothing else can happen in there."""

    def __init__(self):
        self.lock, self.owner, self.how = threading.RLock(), None, threading.local()

    def __enter__(self):
        through = threading.current_thread() is not self.owner and self.owner in above() and not left()
        if not through:
            self.lock.acquire()
            self.owner, self.how.n = threading.current_thread(), getattr(self.how, "n", 0) + 1
        self.how.through = [*getattr(self.how, "through", ()), through]

    def __exit__(self, *_):
        if not self.how.through.pop():
            self.how.n -= 1
            if not self.how.n:
                self.owner = None
            self.lock.release()


class Round:
    """Some calls, one after the other, on one hand: [(name, what, function, key)]. When one does not come back, the others go on without it.
    out: since when nobody waits any more for those that are not back yet, {key: time}."""

    def __init__(self, calls, out, enough=None):
        self.calls, self.out, self.enough, self.got = list(calls), out, enough, []        # got: [(name, what, answer, error)]
        self.lock, self.done, self.now, self.since = threading.Lock(), threading.Event(), None, 0.0
        self.who = getattr(ASKING, "who", "")
        with LOCK:
            hand = FREE.pop() if FREE else None
        self.hand = hand or Hand()
        self.hand.by, self.hand.job = threading.current_thread(), self.run
        self.hand.turn.release()

    def run(self):
        hand, ASKING.who = threading.current_thread(), self.who
        while self.calls:                       # nobody else touches them before the hand is left
            with self.lock:
                self.now, self.since = self.calls.pop(0), time.perf_counter()
            name, what, f, key = self.now
            hand.at = name
            answer = error = None
            try:
                answer = f()
            except Exception as e:
                error = e
            except BaseException as e:          # one may even try to end the program
                error = AssertionError(repr(e))
            with self.lock:
                self.now = None
                if hand.left:
                    self.out.pop(key, None)
                    return
                self.got.append((name, what, answer, error))
            if not error and self.enough and self.enough(answer):
                break
        self.done.set()

    def wait(self, wait):
        """Until all are through, or one takes longer than that. Then that one is left alone, and this is given. The calls behind it are still in self.calls."""
        while not self.done.wait(max(.001, self.since + wait - time.perf_counter()) if self.since else max(.001, wait)):
            with self.lock:
                if self.now and time.perf_counter() - self.since >= wait:
                    self.hand.left = True
                    self.out[self.now[3]] = time.perf_counter()
                    return self.now
        return None


def text(x):
    return isinstance(x, str)


def put_by(host, what, kind):
    """Something the door keeps for this host. Most hosts in the tests are not built by __init__."""
    return host.__dict__.setdefault(what, kind()) if hasattr(host, "__dict__") else kind()


def sound(f, given, right):
    """The call. An answer of the wrong kind is a mistake like any other."""
    def go():
        answer = f(*given)
        if right and not right(answer):
            raise TypeError(f"gave {answer!r}"[:80])
        return answer
    return go


def away(out, key, wait):
    """Is this one still out from the last time? One that is only slow is given the rest of its time, one that hangs costs that once."""
    while key in out and time.perf_counter() - out.get(key, 0) < wait:
        time.sleep(.005)
    return key in out


def each(host, what, *given, own=None, wait=None, enough=None, right=None, also=lambda name, part: True, first=()):
    """Asks every part that has a function of this name, in their order. Gives [(name, answer)] of those that had one, up to the first that is enough.
    own: gives what this part is asked with, where that is not the same for all. first: the names of those that are asked before the others, in this order."""
    out, rest, answers, wait = put_by(host, "out", dict), [], [], WAIT if wait is None else wait
    # A quick match is optional. If its last probe already timed out, don't
    # wait for it again on the user's next sentence. A finished probe removes
    # its own entry and the next call can use that add-on as usual.
    retry_wait = 0 if what == "quick" else wait
    for name, part in sorted(host.addons.items(), key=lambda x: first.index(x[0]) if x[0] in first else len(first)) if first else list(host.addons.items()):
        if also(name, part) and callable(f := getattr(part, what, None)) and not away(out, (id(part), what), retry_wait):
            rest.append((name, what, sound(f, own(part) if own else given, right), (id(part), what)))
    busy = {getattr(t, "at", "") for t in above()}
    while rest:
        n = next((i for i, x in enumerate(rest) if x[0] in busy), len(rest))
        if n:
            r = Round(rest[:n], out, enough)
            lost, rest[:n] = r.wait(wait), r.calls
            got = r.got
        else:                                   # a part that is asked in the middle of its own work: on this same thread, which may hold its locks
            lost, got = None, [now(*rest.pop(0))]
        for name, _, answer, e in got:
            if e:
                stumbled(host, name, what, e)
            else:
                fine(host, name, what)
                answers.append((name, answer))
        if lost:
            missing(host, *lost)
        elif enough and answers and enough(answers[-1][1]):
            break
    return answers


def now(name, what, f, key):
    try:
        return name, what, f(), None
    except Exception as e:
        return name, what, None, e


def ask(host, name, what, *given, part=None, named=None, other=None, broke=NO, wait=None, right=None, lets=()):
    """What this one part says, or has under that name ("notes.all": of what it has there). other: when there is no such part. broke: when it is there and gives no answer.
    lets: errors that are an answer to the caller. part: the part itself, for one that is not among the add-ons."""
    addons, broke, wait = getattr(host, "addons", None), other if broke is NO else broke, WAIT if wait is None else wait
    part = part or getattr(host, name, None) or (addons or {}).get(name)
    if part is None:
        return other
    out, key = put_by(host, "out", dict), (id(part), what)
    if away(out, key, wait):
        return broke

    def look():
        f = operator.attrgetter(what)(part)
        return f(*given, **(named or {})) if callable(f) else f
    call = name, what, sound(look, (), right), key
    if any(getattr(t, "at", "") == name for t in above()):
        _, _, answer, e = now(*call)
    else:
        r = Round([call], out)
        if r.wait(wait):
            missing(host, *call)
            return broke
        _, _, answer, e = r.got[0]
    if e is None:
        fine(host, name, what)
        return answer
    if isinstance(e, lets):
        raise e
    stumbled(host, name, what, e)
    return broke


def told(host, step):
    """A step of a part in its own words. None if it belongs to no part."""
    part = host and host.owner(step["do"])
    name = next((n for n, a in (getattr(host, "addons", None) or {}).items() if a is part), step["do"])
    if part is None:
        return None
    said = ask(host, name, "told", step, part=part, right=text)
    return title(host, name) if said is None else said


def build(name, make):
    """A new part. One that does not get ready is left out. Should it be there later all the same, it is closed again."""
    def go():
        part = make()
        left() and hasattr(part, "close") and part.close()
        return part
    r = Round([(name, "start", go, None)], {})
    if r.wait(START):
        raise TimeoutError(f"it was not ready after {START:g} seconds")
    _, _, part, e = r.got[0]
    if e:
        raise e
    return part


class Lost(Exception):
    """A step that did not end after Stop. Nobody waits for it any more."""


class Lacks(KeyError):
    """The step was written without something it needs. That is no mistake in the part."""

    def __str__(self):
        return f'the step needs "{self.args[0]}", and that was left out'


class Given(dict):
    """A step as the brain wrote it, which can leave out anything."""

    def __missing__(self, key):
        raise Lacks(key)


def step(host, part, step, window, halted):
    """One step of a part. It takes as long as it takes. After his stop the part has a few seconds to end; then nobody waits for it any more, and his next request gets its turn."""
    name = next((n for n, a in (getattr(host, "addons", None) or {}).items() if a is part), step["do"])
    r, end = Round([(name, "serve", lambda: part.serve(step, window), (id(part), "serve"))], {}), 0
    while not r.done.wait(.1):
        end = (end or time.perf_counter() + LOST) if halted() else 0
        if end and time.perf_counter() > end and r.wait(0):
            log(host, f"{name}.serve: did not end after Stop")
            tell(host, name, "does not answer")
            raise Lost()
    _, _, answer, e = r.got[0]
    if isinstance(e, SLIPS) and not isinstance(e, Lacks):
        stumbled(host, name, "serve", e)
        raise RuntimeError(f"{title(host, name)} broke off in the middle because of a mistake in it. Part of it may be done, so look before trying it another way") from e
    if e is not None:
        raise e
    return answer


# ---- what is said about it ------------------------------------------------------
def title(host, name):
    try:
        return host.title(name)
    except Exception:
        return name


def stumbled(host, name, what, e):
    """A part raised an error where nobody expects one. A mistake in it is told at once. What can also come from outside, from a program that is just closing, only when it happens three times in a row. Says whether he was told now."""
    log(host, f"{name}.{what}: {e!r}")
    slips = put_by(host, "slips", dict)
    slips[name, what] = slips.get((name, what), 0) + 1
    if isinstance(e, SLIPS) or slips[name, what] > 2:
        return tell(host, name, "has a fault")


def fine(host, name, what):
    put_by(host, "slips", dict).pop((name, what), None)


def missing(host, name, what, f, key):
    """It did not come back in time. That can be a busy PC as well, so he is told only when it is still out after a while."""
    log(host, f"{name}.{what}: no answer yet")
    out = put_by(host, "out", dict)
    since = out.get(key)
    t = threading.Timer(LOST, lambda: since and out.get(key) == since and tell(host, name, "does not answer"))
    t.daemon = True
    t.start()


def log(host, text):
    try:
        host.log("note", text=text[:200])
    except Exception:           # no log is no reason to stop
        pass


def tell(host, name, how):
    """Once for each part, until TerpPilot starts again."""
    if not hasattr(host, "broken"):
        return
    told = put_by(host, "told", set)
    # A late timer and a failing call can report the same part together.
    with put_by(host, "_told_lock", threading.Lock):
        if name in told:
            return
        told.add(name)
    host.broken(name, how)
    return True


# ---- does it fit ----------------------------------------------------------------
MUST = "DO", "PROMPT", "serve", "quick", "told"           # without these it cannot be asked for anything
CALLS = dict(serve=2, quick=2, told=1, around=0, stop=0, close=0, busy=0, doing=1, heard=1, noted=2, signed=0, clicked=1)      # what the host calls on every part that has it, and with how many things


def misfits(part, whole=True):
    """What is wrong with a part, or with its class, before anybody asks it anything: [(name, what)]. Every name that the host calls has to be a function there, or not be there.
    whole: also whether it takes what it is given. That takes longer to find out, so lab/check.py does it and not every start."""
    bad, own = [], isinstance(part, type)
    for name in MUST:
        if not hasattr(part, name):
            bad.append((name, "is missing"))
    if hasattr(part, "DO") and not (isinstance(part.DO, (set, frozenset, list, tuple, dict)) and all(isinstance(x, str) for x in part.DO)):
        bad.append(("DO", "is no list of names"))
    if hasattr(part, "PROMPT") and not isinstance(part.PROMPT, str) and not (own and isinstance(part.PROMPT, property)):
        bad.append(("PROMPT", "is no text"))
    if not isinstance(getattr(part, "PAGE", ()), (set, frozenset, list, tuple, dict)):
        bad.append(("PAGE", "is no list of names"))
    for name, n in CALLS.items():
        if not hasattr(part, name):
            continue
        f = getattr(part, name)
        try:
            given = n + (own and not isinstance(inspect.getattr_static(part, name), (staticmethod, classmethod))) if whole else 0
            fits = callable(f) and (not whole or bool(inspect.signature(f).bind(*[None] * given)))
        except (TypeError, ValueError):
            fits = False
        if not fits:
            bad.append((name, f"is no function that takes {n} thing{'s' * (n != 1)}" if callable(f) else "is no function"))
    return bad

"""When his Claude or ChatGPT plan is used up in the middle of a request: another brain he has already set up, if he says yes.

He is asked once for each limit. After a yes the same request goes on, told which steps have run, and so does everything after it. When the plan starts again, TerpPilot goes back to it.
Nothing here is written to a file: the choice in setup.toml stays as it is, and a new start begins with that one.
"""
import datetime as dt
import json
import os
import re
import threading
import time

import accounts
import brain as brains
import line
import meter
import parts
import when

# Only what the two programs say about the plan itself. "Too many requests", an overloaded service, a full conversation and a key without credit are something else
CLAUDE = re.compile(r"(?i)(?:claude exited:)?\s*(?:claude (?:ai )?usage limit reached|you['\u2019]ve (?:hit|reached) your (?!(?:[\w.-]+ ){0,3}(?:rate|context|spend|spending|requests?|tokens?|output) )(?:[\w.-]+ ){0,3}limit\b|"
                    r"you['\u2019]re out of (?:extra )?usage\b|(?:5-hour|weekly|session|usage|opus|sonnet|fable) limit reached)")
CHATGPT = re.compile(r"(?i)\busage_?limit_?(?:exceeded|reached)\b|you['\u2019]ve hit your usage limit")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
BACK = re.compile(rf"(?i)(?:resets|try again)(?: at| on)? (?:({'|'.join(MONTHS)})[a-z]* (\d{{1,2}})(?:st|nd|rd|th)?(?:,? \d{{4}})?,?(?: at)? )?(\d{{1,2}})(?::(\d\d))? ?([ap])m\b")
UNKNOWN, AGAIN, QUIET = 3600, 600, 600         # seconds: until it looks whether the plan is back when nobody said when; between two looks; until it may ask again when nobody answered


def used_up(e, use):
    """Does this error say that the plan is used up? Anything else is an ordinary error and is treated as one."""
    if isinstance(e, (brains.Refused, line.Down, parts.Wrong)):
        return False
    return bool(CLAUDE.match(str(e)) if use == "claude" else CHATGPT.search(str(e)) if use == "chatgpt" else None)


def until(e, use, now=None):
    """When the plan starts again, or 0 if nobody says it."""
    now, who = now or time.time(), accounts.NAMES[use]
    if (at := meter.book.ends.get(who, 0)) > now:
        return at
    if m := re.search(r"\|(\d{10})\b", str(e)):
        return int(m[1])
    if m := BACK.search(str(e)):
        try:
            t = dt.datetime.fromtimestamp(now)
            at = t.replace(hour=int(m[3]) % 12 + 12 * (m[5].lower() == "p"), minute=int(m[4] or 0), second=0, microsecond=0)
            if m[1]:
                at = at.replace(month=MONTHS.index(m[1].lower()) + 1, day=int(m[2]))
                at = at.replace(year=at.year + (at < t - dt.timedelta(days=30)))
            elif at < t - dt.timedelta(minutes=10):
                at += dt.timedelta(days=1)
            return at.timestamp()
        except ValueError:
            pass
    return max([p["again"] for p in meter.book.current() if p["who"] == who and p["used"] >= 100], default=0)


def name(m):
    """What he calls it."""
    if m["use"] in accounts.NAMES:
        return f"your {accounts.NAMES[m['use']]} plan"
    if m["use"] == "api":
        return f"your key for {parts.where(m)[1]}"
    return "your model in Ollama's cloud" if parts.cloud(m) else "your own model" if parts.at_home(m) else "your model on another PC"


def rank(m):
    """At home first, a key that costs money last."""
    return 4 if m["use"] == "api" else 2 if m["use"] in accounts.NAMES else 3 if parts.cloud(m) else 0 if parts.at_home(m) else 1


def known(setup):
    """The brains he has set up: those he once chose on the settings page, the one that thinks, and the two plans."""
    try:
        had = json.loads(parts.FILE.with_name("choices.json").read_text("utf-8")).values()
    except (OSError, ValueError, AttributeError):
        had = ()
    out = []
    for m in (*had, setup["thinker"], dict(use="claude"), dict(use="chatgpt")):
        try:
            m = parts.mind(dict(m), 0, parts.FILE)
            # This offer explicitly promises a subscription, even for a
            # previously configured CLI. Recheck it whenever a process starts.
            if m["use"] == "claude":
                m["plan_only"] = True
        except (parts.Wrong, LookupError, TypeError, AttributeError, ValueError):
            continue
        if m["use"] in parts.BRAINS and not any(m["use"] == x["use"] and (m["use"] in accounts.NAMES or parts.where(m) == parts.where(x)) for x in out):
            out.append(m)
    return sorted(out, key=rank)


def answers(m):
    """Could it be used right now? Nothing of his goes there to find that out."""
    try:
        if m["use"] == "claude":
            return accounts.claude_plan() == "in"
        if m["use"] in accounts.NAMES:
            return accounts.state(m["use"]) == "in"
        if m["use"] == "api":
            return bool(os.environ.get(m["key"])) and line.reaches(*parts.where(m)[1:])
        import choices
        have = choices.models(m["address"]) or []
        return m["model"] in have or m["model"] + ":latest" in have or len(have) == 1        # a server with one model often takes any name for it
    except Exception:
        return False


def pictures(setup, use, m):
    """Only roles on the exhausted plan move. Each keeps its own restriction."""
    return {r: setup[r]["sees"] is True and m["sees"] is True
            for r in ("brain", "thinker") if setup[r]["use"] == use}


class Spare:
    """The brain that stands in, for one session."""

    def __init__(self, session):
        self.s, self.home, self.full, self.quiet = session, None, {}, {}       # home: his own choice while another one stands in; full: plan -> when it starts again; quiet: plan -> until when he is not asked about it
        self.over = threading.Event()

    def question(self, use, at, m):
        """(what, the line under it, how it is said)."""
        plan = accounts.NAMES[use]
        first = f"Your {plan} plan is used up" + (f" until {when.clock(at)}" if at else " for now")
        more, to = [], parts.goes(m)
        if to and to != parts.goes(dict(use=use)):
            content = "the text or a picture" if any(pictures(parts.now(), use, m).values()) else "the text"
            more.append(f"Until the {plan} plan is back, what you ask, {content} of the window it is about, and what I remember about you go to {to}.")
        if m["use"] == "api":
            more.append("Every question costs money on that key.")
        return f"Go on with {name(m)}", " ".join([first + ".", *more]), " ".join([first + ".", *more, f"Go on with {name(m)}?"])

    def offer(self, e, role="brain"):
        """This request met the end of a plan. Another planner that can go on with it, True if only the thinking goes elsewhere, or nothing: then it ends as it always did."""
        s, now = self.s, parts.now()
        use = now[role]["use"]
        if not used_up(e, use) or s.terppilot.guest:
            return None
        at, now_s = until(e, use), time.time()
        # The service can still refuse a request just after its stated reset.
        # Recheck it later, without advertising an expiry already in the past.
        self.full[use] = at if at > now_s else now_s + (AGAIN if at else UNKNOWN)
        if self.quiet.get(use, 0) > now_s:
            return None
        m = next((m for m in known(now) if m["use"] != use and self.full.get(m["use"], 0) < time.time() and answers(m)), None)
        if m is None or s.terppilot.halted or parts.now() is not now:
            return None
        m = dict(m)
        previous = {r: dict(now[r]) for r in ("brain", "thinker")}
        route = parts.redirected(m)

        def current():
            return (parts.now() is now and all(now[r] == old for r, old in previous.items())
                    and parts.redirected(m) == route and not self.over.is_set()
                    and not s.terppilot.halted and not s.terppilot.guest)

        what, item, ask = self.question(use, at if at > time.time() else 0, m)
        yes = s.wanted(what, item, ask=ask, once=True)
        if s.terppilot.halted:
            return None
        if yes is not True:
            # Only a real, still-future reset can end a refusal early. The
            # retry timer above runs independently of time spent on the card.
            answered = time.time()
            if yes is False:
                self.quiet[use] = at if at > answered else answered + (QUIET if at else UNKNOWN)
            else:
                self.quiet[use] = answered + QUIET
            return None
        if not current():
            return None
        try:
            return self.take(use, m, now, current)
        except Exception as no:
            self.quiet[use] = time.time() + QUIET
            s.log("note", text=f"no stand-in: {no!r}"[:300])
            raise brains.Down(f"Your {accounts.NAMES[use]} plan is used up, and {name(m)} did not start. {brains.plainly(no)}") from no

    def take(self, use, m, was, current):
        mine = {r: dict(m if r == "brain" else parts.thinks({}, m, parts.FILE), sees=sees)
                for r, sees in pictures(was, use, m).items()}
        new = {**was, **mine, "away": [*was.get("away", ()), use]}           # its agents are still there, and still ask Claude
        planner = self.s.new_brain(new) if "brain" in mine else None
        if not current():
            if planner:
                planner.close()
            return None
        if self.home is None:
            self.home = {r: was[r] for r in ("brain", "thinker")} | dict(of=use)
            threading.Thread(target=self.back, args=(self.home,), daemon=True, name="fallback").start()
        self.use(new)
        self.s.push(t="step", text=f"Going on with {name(m)}", ok=True)
        return planner or True

    def use(self, new):
        """In force from here on. The planner itself is put in by whoever calls."""
        import choices
        s, was = self.s, parts.now()
        parts.NOW = new
        gone, s.searcher = [s.searcher], None
        if new["thinker"] != was["thinker"]:
            gone, s.thinker = [*gone, s.thinker], None         # started again when it is needed
        s.outside.goals = 99                    # as in choices.py
        for do, x in [(choices.empty, m) for m in s.host.minds.values()] + [(lambda b: b.close(), b) for b in gone if b]:
            threading.Thread(target=do, args=(x,), daemon=True).start()
        s.introduce()

    def keep(self, new, was, said):
        """He changed something else on the settings page while another one stands in: that one stays. was, said: the file before and after."""
        same = all(was.get(r) == said.get(r) for r in ("brain", "thinker")) and was != said
        return {**new, **{r: parts.now()[r] for r in ("brain", "thinker", "away")}} if self.home and same else new

    def chosen(self, was, said):
        """He chose a brain himself, and that holds."""
        if was == said or any(was.get(r) != said.get(r) for r in ("brain", "thinker")):
            self.home = None

    def back(self, home):
        """Waits for the plan, tries it with a question of our own, and only then goes back to it, between two requests."""
        s, at = self.s, self.full[home["of"]] + 30
        free = lambda: not (s.terppilot.guest or s.active or s.pending or s.head or s.trying) and s.jobs.empty()
        while self.home is home and not self.over.wait(min(1, max(.05, at - time.time()))):
            if time.time() < at or not free():
                continue
            now, fresh, mine = parts.now(), None, s.terppilot
            new = {k: v for k, v in now.items() if k != "away"} | {r: home[r] for r in ("brain", "thinker")}
            try:
                fresh = s.new_brain(new)
                if home["brain"]["use"] != home["of"]:          # the plan does only the thinking, so that is what has to answer
                    s.new_thinker(new).close()
            except Exception as e:
                at = max(until(e, home["of"]) + 30 if used_up(e, home["of"]) else 0, time.time() + AGAIN)
                fresh and fresh.close()
                s.log("note", text=f"not back yet: {e!r}"[:300])
                continue
            with mine.busy:
                ok = s.terppilot is mine and self.home is home and parts.now() is now and free() and not self.over.is_set()
                if ok:
                    old, mine.brain, s.goals, mine.sent = mine.brain, fresh, 0, 0
                    self.home = None
                    self.full.pop(home["of"], None)
                    self.quiet.pop(home["of"], None)
                    self.use(new)
            (old if ok else fresh).close()
            if ok:
                s.log("note", text="back to the plan")
                s.push(t="note", text=f"Your {accounts.NAMES[home['of']]} plan is back, and I use it again")

    def close(self):
        self.over.set()

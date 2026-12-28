"""All add-ons at once: those in addons/, the examples in kit/ and TerpPilot's own parts, loaded in several orders. Each of them was tested alone; here is what they do to one another.
No model, no window, no sound and no clipboard. No part begins to watch or listen: what they start of threads and programs while they load is held back.

    python lab/addon_together_test.py          the checks. What cannot start here is named, never left out in silence
    python lab/addon_together_test.py who      and which add-on takes which sentence, in which state

On a Mac or Linux kit/nowindows.py stands in for Windows, and some parts of its own do not start there. Then nothing is known about their sentences, and it says so.
"""
from here import ROOT, SCRATCH
import html, importlib, io, os, random, re, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
TOP = Path(ROOT).parent; os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.mkdtemp(prefix="together-", dir=SCRATCH)) / "setup.toml")          # never the user's own
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8"); sys.path.append(str(TOP / "kit")); import nowindows         # noqa: F401  on a Mac or Linux it stands in for Windows
import page, door, extras, host, kit, parts, pilot, reflex, undo, words         # page: before anything else loads comtypes. kit: so that its examples are found as well
import pc, pulse, system
BUDGET = 5200          # words that all the add-ons together may add to what the planner reads with every request. Nobody needs them all: one has about 100, see `python kit/kit.py check NAME`
ONE, ALL = 3.0, 6.0    # ms: what one add-on, and all of them together, may need for a sentence in the middle. The kit allows one 2 ms on a quiet PC; this one may be busy
ASIDE = dict(reckon="convert and worldclock", repo="git", home="house")          # two add-ons for one job: whoever wants the first leaves these off, so they are not on together here either
THEIRS = dict(sums={"convert"})                 # and one of TerpPilot's own parts that gives the same answer as an add-on. It may have it first
OWN = dict(host.ADDONS); NAMES = sorted({p.parent.name for place in (TOP / "addons", kit.EXAMPLES) for p in place.glob("*/addon.toml")} - set(ASIDE)); good = bad = 0; WHO = "who" in sys.argv


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}"[:1500], flush=True)


# ---- the stand-ins ---------------------------------------------------------------
class Quiet:
    """Takes every call and does nothing."""
    def __init__(s, *a, **k): pass
    def __getattr__(s, n):
        if n.startswith("__"): raise AttributeError(n)
        return lambda *a, **k: None


class Gone(Quiet):
    """A program that has ended already and said nothing."""
    returncode, pid, stdin, stdout, stderr = 1, 0, io.StringIO(), io.StringIO(), io.StringIO()
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def communicate(s, *a, **k): return "", ""
    def poll(s): return 1
    wait = lambda s, *a, **k: 1


class Clip(Quiet):
    past, now, lock = [], ("nothing", 0), threading.RLock()
    def look(s): return "nothing", ""


class Desktop(Quiet):
    page, seen, apps, front, numbers = None, {}, {}, None, {}
    def current(s, *a): return s.page
    def describe(s, w=None): return ""
    def windows(s): return []
    def has(s, n): return n in ("discord", "calculator", "obs", "chrome", "spotify")


class Window:
    """A shop in the browser, for the add-on that reads what shows there."""
    app, title, url, text, blind, canvas = "chrome.exe", "Laptops - Shop - Google Chrome", "https://shop.example/", "Aero 14 999 dollars", False, None; term = None
    at, painted, tabs, menus, labels, options = dict(window_id=7, pid=7), {}, [], {}, {}, {}
    rows = {1: dict(id=1, role="Text", label="Aero 14 999 dollars", value="", at=(0, 0, 9, 9), enabled=True)}
    def read(s, *a): return s
    look = recent = read
    def describe(s): return s.text


said, notes = [], []
def session():
    s = Quiet(); h = Fake(real=False, state="", active="", pending=None, worker=None, mode="", speaking=False, playing=False, trying=False, alone=False, wanted={}, recent=[], secrets=[], hush=False, asking=threading.RLock(), wake=None, goals=0, lastly="", rest=None, line=s, voice=s, ears=Fake(talking=False, model=None, sure=None), dictation=Fake(on=False),
             push=lambda **m: notes.append(m), log=lambda kind, **m: notes.append(dict(m, kind=kind)), approve=lambda *a, **k: False, speak=lambda text, *a: said.append(text), hands=s, desktop=Desktop(), data=Path(tempfile.mkdtemp(prefix="data-", dir=SCRATCH)), timers=Fake(list=[], ringing=[]), bell=lambda *a: None, ask_again=lambda *a: False, heed=lambda *a: None)
    h.terppilot = pilot.TerpPilot(s, None, h.approve, lambda kind, **f: f and None); h.terppilot.desktop = h.desktop
    return h


START, POPEN = threading.Thread.start, subprocess.Popen
class Held:
    """While this is on, nothing that a part starts begins: no thread but the hands of door.py, and no program."""
    def __enter__(s): threading.Thread.start = lambda t: START(t) if isinstance(t, door.Hand) else None; subprocess.Popen = Gone
    def __exit__(s, *a): threading.Thread.start, subprocess.Popen = START, POPEN


pulse.Boxes, system.Clip, system.Sound, system.Power, system.Display = Quiet, Clip, Quiet, Quiet, Quiet; os.startfile = lambda *a, **k: None; pc.playing, pc.volume = lambda: {}, lambda: None
HOME = Path(tempfile.mkdtemp(prefix="home-", dir=SCRATCH)); system.places = lambda: {n: [HOME] for n in ("downloads", "desktop", "documents", "pictures", "music", "videos")}          # never the folders of whoever runs this


def together(order, own=None):
    """The real host with TerpPilot's own parts and then these add-ons, loaded the way the app does it."""
    s = session(); h = host.Host(s); s.host = s.terppilot.host = h
    if own: h.addons.update(own.addons); h.failed.update(own.failed)
    setup = parts.read("none"); setup["addons"] = dict(use=[] if own else list(OWN), leave_out=list(OWN) if own else [], extra=order)
    with Held(): h.fill(h.addons, [] if own else OWN, setup)
    return s, h


# ---- what people say --------------------------------------------------------------
os.environ.setdefault("APPDATA", str(HOME)); key = lambda t: " ".join(re.findall(r"[\w'$]+", t.lower().replace("\u2019", "'")))
def documents():
    """What stands in quotes in the two pages that tell people what to say."""
    for name in ("COMMANDS.md", "FIRST.md"):
        text = re.sub(r"(?s)```.*?```|<[^>]*>|`[^`\n]*`", "", (TOP / "docs" / name).read_text("utf-8-sig"))
        text = "\n".join(x for x in text.splitlines() if "add-on" not in x)          # what it says there is for the add-on that it names
        yield from (html.unescape(x).strip() for x in re.findall(r'["\u201c]([^"\u201c\u201d\n]+)["\u201d]', text))


# Sentences for somebody else, or for nobody: talk in the room, orders for a window, questions for the planner. Many of them are close to what an add-on listens for.
MINE = """give sam a call|for sam|sam is next to me|tell sam that i am late|sam got a new car|alex has two cats|who is next in line|what's next on my list|next slide|next page|next chapter|next question|next week works for me|whose birthday is next|whose jacket is this|who won the match last night
what's the score of the lakers game|the score on this page is wrong|set the font size to 20|put 20 in the box|add 5 rows to the table|add five to the total|take five minutes|take a point off my license|remove the last point from the list|remove two points from this slide|what's the point|good point|that's a point for later|point at the button|who is ahead in the polls
first to finish wins a prize|play to the end|play that again|play a new game|start a new game of solitaire|stop counting sheep|i am running late|run this command|run a virus scan|i ran into alex|i ran out of milk|i ran the numbers|my laptop is running hot|is the server running|what is running right now|stop running that script|the water is boiling
water the plants|remind me to water the plants|the water bill is due|i need water|order a bottle of water|how much water is in a watermelon|how much water should i drink|i drank the coffee already|track my package|track this flight|track changes in this document|turn on track changes|keep track of time|stop tracking me|stop tracking my location|undo the last change
undo the water colour|undo my last mail|i read the news|i read your message|i wrote to alex yesterday|how many times did they call|how often does the bus go|how many days until christmas|how many days in a row did it rain|i spent the day in bed|i spent two hours on this|i spent the weekend with alex|i paid attention|i paid the bill|how much does this cost|how much did it rain
how much time did i spend on this|how much is left|how much is it|what was my last message|show me my last order|delete the last one|delete the last row|remove the last line|that was wrong|that was fast|that was 15 not 50|it was monday not tuesday|make that five not fifteen|make it 20|no make it two|i meant the other one|i meant friday|i said tuesday|in total|so far so good
how long is this video|how long is the meeting|how long do i have left|how much time is left|how far is boston|how far is it to the station|how many people live in tokyo|how many ounces of gold did they find|how tall is the eiffel tower|how heavy is an elephant|what is the weather in tokyo|what time is it|what time is my meeting|what time does the shop close|what time is dinner|what is the time
is it too late to order food|is it too early for lunch|when is it lunch time|when it is done tell me|find a time for the meeting|find a time to call sam|call sam in sydney|convert this to pdf|convert the file to mp3|translate this to french|change the units to metric|put this in a folder|what is this in german|turn this into a table|round the corners|round this up|another round of drinks
start the first round|skip this song|skip the intro|skip to the next chapter|go on a diet|take a break|give me a break|breathe|hold your breath|start the workout playlist|find a workout video|set the timer for forty seconds|three rounds of golf|eight times eight|forty seconds left|focus on the search box|focus the window|focus on this paragraph|what is the focus of this text
turn on focus assist|start a timer|how much battery do i have left|which branch of the bank is open|what branch is that|open the branch page|what did i change|what did i miss|what did i do yesterday|what did i write yesterday|do i have anything today|do i have new mail|commit to it|push the button|push it to the left|what changed|save my work|which of my files are new
which one is better|which one is the cheapest flight|what is the average height of a man|what is the average|add up|add these to the cart|add the numbers to the sheet|how many of these are there|how many of these are red|how many are left|total|the total is wrong|sum it up|what is the most expensive car in the world|what did i copy last|copy my history|clear my history|show me my history|history of rome
what movie is this|what is this|who is this|who wrote this|who is singing tonight|what are they playing tonight|pause for a moment|pause the download|resume the upload|pause my subscription|resume where we left off|shuffle the cards|jump to the second row|go back two pages|go forward one slide|go back ten rows|come here|come back later|come back to this page tomorrow|follow this account|follow them back|follow the link
wait here|stay on this page|guard|higher|a bit higher|to the left|left|over there|not there|right there|there|here|how is it going|how are you doing|bigger|wider|longer|the second one|the last one|the first|it was the first|second|alex|sam|kim|me|my turn|your turn|turn it over|okay|sure|thanks a lot|keep going|carry on|go on|continue|start over|again|that's it|done|one|two|five|ten points|twenty""".replace("\n", "|").split("|")
SHORT = ["stop", "undo that", "yes", "no", "never mind", "pause", "next"]

manifests = {n: extras.manifest(extras.find(n)) for n in NAMES}
TRIES = [(n, t["say"], t["do"]) for n, m in manifests.items() for t in m["try"]]
FORDOC = list(dict.fromkeys(documents())); sys.path[:0] = [str(TOP / "lab" / x) for x in ("practice", "practice2")]; import tasks, tasks2
JOBS = [x for t in [*tasks.TASKS, *tasks2.TASKS] for x in (t["goal"], *t.get("then", ()))]          # what is said in the jobs of bench.py
FOREIGN = list(dict.fromkeys(FORDOC + kit.ORDINARY + JOBS + MINE))

# ---- 1. do they fit together --------------------------------------------------------
began = time.perf_counter(); S, H = together(NAMES); mine = {n: a for n, a in H.addons.items() if not isinstance(a, extras.Extra)}; OWNER = {n: a for n, a in H.addons.items() if isinstance(a, extras.Extra)}
missing = [n for n in parts.addons(OWN, dict(parts.read("none"), addons=dict(use=list(OWN)))) if n not in mine]; unasked = [n for n in OWN if n not in mine and n not in missing]
print(f"{len(mine)} of TerpPilot's own {len(OWN)} parts started" + (f". NOT here, so nothing is known about their sentences ({len(missing)}): " + "; ".join(f"{n}: {H.failed.get(n, 'no reason given')[:90]}" for n in missing) if missing else "") + (f". Only there when something is set up: {', '.join(unasked)}" if unasked else ""))
check("enough of them to say something", len(mine) > 49, H.failed)
check(f"all {len(NAMES)} add-ons load beside them", sorted(OWNER) == NAMES, {n: H.failed.get(n) for n in NAMES if n not in OWNER})
ORDERS = [NAMES, NAMES[::-1]] + [random.Random(n).sample(NAMES, len(NAMES)) for n in (1, 2)]; hosts = [(S, H)] + [together(o, Fake(addons=mine, failed={})) for o in ORDERS[1:]]
check(f"in {len(ORDERS)} orders", all([n for n, a in h.addons.items() if isinstance(a, extras.Extra)] == o and not h.failed.keys() & set(NAMES) for (_, h), o in zip(hosts, ORDERS)), [h.failed for _, h in hosts])
classes = {n: getattr(importlib.import_module(n), c) for n, c in OWN.items()}; steps = {}
for d in pilot.ACTIONS | pilot.MOVES | pilot.HOST | {"look", "done", "ask", "fail", "more"}: steps.setdefault(d, []).append("the planner")
for n, a in [*classes.items(), *OWNER.items()]: [steps.setdefault(d, []).append(n) for d in a.DO]
check("no step has two owners, also none of a part that did not start here", not (two := {d: n for d, n in steps.items() if len(n) > 1 and set(n) & set(NAMES)}), two)
pages = {d: n for n, c in classes.items() for p in [getattr(c, "PAGE", ())] if isinstance(p, (set, frozenset, tuple, list, dict)) for d in p}
check("no add-on has the name of a message, of a part, or of a step that is not its own", not (same := [n for n in NAMES if n in extras.heard() or n in pages or n in OWN or set(steps.get(n, [n])) - {n}]), same)
check("each step that a PROMPT shows is its own", not (odd := {n: s for n, a in OWNER.items() if (s := set(re.findall(r'"do":"(\w+)"', a.PROMPT)) - a.DO)}), odd)
told = {n: len(a.PROMPT.split()) for n, a in OWNER.items()}; total = sum(told.values())
check(f"together they add at most {BUDGET} words to the planner: {total} ({', '.join(f'{n} {k}' for n, k in sorted(told.items(), key=lambda x: -x[1]))})", total <= BUDGET)
prompts = [h.prompt() for _, h in hosts]; check("and in every order the planner is told the same, each once", all(p.count(a.PROMPT) == 1 for p in prompts for a in OWNER.values()) and len({len(p) for p in prompts}) == 1)

# ---- the states -----------------------------------------------------------------------
class Any(dict):
    def __missing__(s, what): return s["*"]


class Took(BaseException):
    """What a sentence came to, before any of it is done."""


def real(h, name): return h.addons[name].real
def plays(h): return real(h, "score").serve(dict(do="score", act="start", players=["Sam", "Alex", "me"]), None), real(h, "score").serve(dict(do="score", act="add", who="Sam", n=2), None)
def sets(h): return real(h, "rounds").serve(dict(do="rounds", act="start", rounds=8, work=300, rest=60), None)
def held(h): return sets(h), real(h, "rounds").serve(dict(do="rounds", act="pause"), None)
def tracks(h): return [real(h, "streaks").serve(dict(do="streaks", act=act, name=n), None) for n in ("running", "water") for act in ("start", "done")]
def spends(h): return [real(h, "spending").serve(dict(do="spending", act="add", amount=x, currency="dollars", what=w), None) for x, w in (("50", "lunch"), ("12.50", "water"))]
def focuses(h): f = real(h, "focus"); f.end, f.what, f.long = time.time() + 1500, "the report", 1500.0          # set by hand: its step would switch the notifications of this PC off
def builds(h): m = real(h, "mate"); m.link = Fake(there=True, goal=dict(do="build", what="wall"), state={}, send=lambda *a, **k: None, leave=lambda *a, **k: None); m.at = m.built = time.monotonic()
def everything(h): return [f(h) for f in (plays, sets, tracks, spends, focuses, builds)]
def over(h):
    """Nothing is going on in any of them any more."""
    real(h, "score").g = None; real(h, "score").before = []; real(h, "rounds").over(); s = real(h, "streaks"); s.known, s.past = {}, []; p = real(h, "spending"); p.last, p.at = None, 0; f = real(h, "focus"); f.end, f.what, f.long = 0.0, "", 0.0
    m = real(h, "mate"); m.link, m.at, m.built = LINK.setdefault(id(h), m.link), -10 ** 6, -10 ** 6
    for name in ("score", "streaks", "spending"): [x.unlink() for x in (h.data / "addons-data" / name).rglob("*") if x.is_file()] if (h.data / "addons-data" / name).is_dir() else None


LINK = {id(h): real(h, "mate").link for _, h in hosts}
STATES = dict(quiet=lambda h: None, game=plays, rounds=sets, held=held, habits=tracks, spending=spends, focus=focuses, building=builds, everything=everything)
# What people also say at other times, and what an add-on may take while it has something going on: {state: {add-on: sentences}}. TerpPilot's own parts are asked before it
DURING = dict(game=dict(score="what's the score|undo that|for sam|my turn"), rounds=dict(rounds="pause|how many are left"), held=dict(rounds="go on|keep going|carry on|continue|how many are left"),
              building=dict(mate="shorter|longer|higher|a bit higher|wider|to the left|over there|right there|not there|come here|wait here|how is it going|how are you doing"))
DURING["everything"] = {n: "|".join(x[n] for x in (DURING["game"], DURING["rounds"], DURING["building"]) if n in x) for n in ("score", "rounds", "mate")}


def takers(h, text, window=None):
    """Every add-on that would take these words, not only the first."""
    out = {}
    smooth = reflex.smooth(text); plainly = reflex.plain(smooth)
    for n in NAMES:
        a = h.addons[n]; a.late = 0
        if step := a.quick(smooth if a.WHOLE else plainly, window): out[n] = step
    return out


def goes(s, h, text):
    """Where it goes when nothing waits for a yes, in the order of the app: "stop" first (app.py), then the undo list, the parts and add-ons, and the short commands (pilot.py). Real code but for the end, where something would be done."""
    if words.is_stop(text): return "stop"
    L = s.terppilot; L.window = None; L.spoken = L.order = L.goal = text
    def took(step, *a, **k): raise Took(step)
    L.serve = L.act = took; L.services, L.first = Any({"*": took}), 0; L.later = lambda hit, *a: took(dict(do=hit.kind, value=hit.value))
    L.emit = lambda kind, **f: took(f["step"]) if kind == "doing" else None
    for a in h.addons.values(): setattr(a, "late", 0) if isinstance(a, extras.Extra) else None
    try: r = L.reflex(text, time.perf_counter(), h.desktop)
    except Took as e: step = e.args[0]; return next((n for n in NAMES if step["do"] in h.addons[n].DO), step["do"])
    return r and r["status"] or None


# ---- 2. whose sentence is it -----------------------------------------------------------------
print(f"\n{len(TRIES)} sentences of their own, {len(FORDOC)} from the documents, {len(kit.ORDINARY)} of the kit, {len(JOBS)} from the {len(tasks.TASKS) + len(tasks2.TASKS)} jobs of bench.py and {len(MINE)} more")
first = {}          # which part of TerpPilot's own is certain about it. That does not depend on what an add-on is doing
broken = set()
for text in dict.fromkeys(FOREIGN + [t for _, t, _ in TRIES] + SHORT):
    smooth = reflex.smooth(text); plainly = reflex.plain(smooth); H.asked = S.terppilot.goal = S.terppilot.spoken = S.terppilot.order = smooth
    for n, a in mine.items():
        try: step = a.quick(smooth if getattr(a, "WHOLE", False) else plainly, None)
        except Exception as e: broken.add(f"{n} ({e!r:.90})"); continue
        if step: first[text] = n; break
if broken: print("These parts of its own had no answer for some sentences here:", ", ".join(sorted(broken)))
for state, begin in STATES.items():
    over(H); begin(H); both, wrong, stolen, lost, seen = [], [], [], [], {}
    for window in (None, Window()):
        for owner, text, do in TRIES:
            got = takers(H, text, window)
            if len(got) > 1: both.append((text, got))
            if do and set(got) - {owner}: wrong.append((text, got))
            if not do and owner in got: wrong.append((text, got))
            if do and got and text in first and owner not in THEIRS.get(first[text], ()): lost.append((text, first[text]))
        for text in FOREIGN:
            if got := takers(H, text, window):
                seen[text] = {n: {k: v for k, v in step.items() if k != "do"} for n, step in got.items()}
                if len(got) > 1: both.append((text, got))
                for n in got:
                    if key(text) not in DURING.get(state, {}).get(n, "").split("|") and n not in THEIRS.get(first.get(text), ()): stolen.append((text, n, got[n], f"{first[text]} has it first" if text in first else ""))
    if WHO: print(f"  {state}:", *(f"\n     {t!r}: {g}" for t, g in seen.items()))
    check(f"{state}: no two are certain about the same sentence", not both, both); check(f"{state}: a sentence of one goes to no other", not wrong, wrong)
    check(f"{state}: nobody else's sentence is taken", not stolen, stolen); check(f"{state}: TerpPilot's own parts leave them theirs", not lost, lost)
over(H)
# With everything going on at once, each still gets its own
EVERY = dict(score="a point for alex|sam got five|give me two points|that was for alex|take that point back|whose turn is it|stop keeping score", rounds="pause|skip this round|how many rounds are left|stop the rounds|start a tabata", streaks="i went running|i drank two glasses of water|how much water did i drink today|how is my running streak|stop tracking water|take back the running",
             spending="i spent 12 dollars on lunch|that was 15 not 12.50|undo the last expense|how much did i spend on food this month", focus="how much focus time is left|stop focusing|start a pomodoro", mate="come back|follow me|a bit higher", convert="how many ounces is 250 grams|convert 2.5 miles to km", worldclock="what time is it in tokyo", player="pause spotify|what song is this|go back 30 seconds in spotify", git="which branch am i on", clips="what have i copied today")
for (s, h), order in zip(hosts, ORDERS):
    over(h); everything(h); off = {(t, n, w) for n, some in EVERY.items() for t in some.split("|") if (w := goes(s, h, t)) != n and n not in THEIRS.get(w, ())}
    check(f"everything at once, {order[0]} asked first: each gets its own", not off, off)

# ---- 3. the short words --------------------------------------------------------------------------
print()
def ask(h): real(h, "score").open = dict(step=dict(act="add", n=5), names=["Sam", "Alex"], since=time.monotonic(), n=1)
def asking(h): return plays(h), ask(h)
def undone(s): s.terppilot.past.begin(); s.terppilot.past.add("sound", "the volume", back=lambda: None, do="sys")
table = {}
for state, begin in dict(STATES, asking=asking).items():
    for s, h in hosts: s.terppilot.past = undo.Past(); over(h); begin(h)
    went = {x: {goes(s, h, x) for s, h in hosts} for x in SHORT}; [undone(s) for s, _ in hosts]; went["undo that, with something on the list"] = {goes(s, h, "undo that") for s, h in hosts}; table[state] = went
    if WHO: print(f"  {state}:", went)

LIST = "undo that, with something on the list"
def where(word, usual, **but): off = {st: w for st, went in table.items() if (w := {x if x in ("stop", "undo", *NAMES) else None for x in went[word]}) != {but.get(st, usual)}}; check(f"\"{word}\" goes to {usual or 'TerpPilot and to no add-on'}" + (f", and to {', '.join(f'{b} in {a}' for a, b in but.items())}" if but else ""), not off, off)
where("stop", "stop"); where("never mind", "stop"); where("undo that", None, game="score", asking="score", everything="score"); where(LIST, "undo")
where("yes", None); where("no", None); where("next", None); where("pause", None, rounds="rounds", everything="rounds")          # held: it is paused already, so the word is for the music
check("while a question waits, yes is a yes, no and undo that are a no, never mind ends it, and pause and next are no answer", [words.verdict(x) for x in ("yes", "no", "undo that", "pause", "next")] == [True, False, False, None, None] and words.is_stop("never mind") and not words.is_stop("pause"), [words.verdict(x) for x in SHORT])
s, h = hosts[0]; over(h); asking(h); check("a name after \"Sam or Alex?\" is the answer, and a yes is none", goes(s, h, "alex") == "score" and goes(s, h, "the second") == "score" and goes(s, h, "yes") is None)
for word in ("stop", "stop it", "cancel", "never mind", "yes", "no", "yeah do it", "no thanks", "next"):
    for _, h in hosts: over(h); everything(h); ask(h)
    check(f"no add-on takes \"{word}\", whatever goes on", not (got := [takers(h, word) for _, h in hosts if takers(h, word)]), got)

halts = []
def alive(h): f = real(h, "focus"); return dict(rounds=bool(real(h, "rounds").parts), score=real(h, "score").on(), focus=f.end > time.time(), habits=set(real(h, "streaks").known) == {"running", "water"})
for (s, h), order in zip(hosts, ORDERS):
    over(h); everything(h); real(h, "mate").link.send = lambda what, *a, **k: halts.append(what); beside = extras.those(h, "busy")
    check(f"{order[0]} first: what \"stop\" would end is the rounds and the teammate", {a.name for a in beside} == {"rounds", "mate"}, beside)
    h.stop(spare=beside); check("  with a job on the PC it is the job that is meant: they go on", all(alive(h).values()) and not halts, (alive(h), halts))
    h.stop(); check("  without one they end, and the game, the focus time and the habits stay", alive(h) == dict(rounds=False, score=True, focus=True, habits=True) and halts == ["halt"], (alive(h), halts)); halts.clear()

# "Take that back": the last habit and the last point both answer to it, when TerpPilot's own list is empty
def back(h): return set(takers(h, "take that back"))
over(H); everything(H); print("LEFT when TerpPilot's own list is empty, a point and a habit that were both counted within two minutes: \"take that back\" goes to the one that stands first in the settings. It says what it took back" if back(H) == {"score", "streaks"} else f"\"take that back\" goes to {back(H)}")
real(H, "streaks").past[-1]["at"] -= 180; check("a habit counted three minutes ago leaves \"take that back\" to the game", back(H) == {"score"}, back(H))
over(H); everything(H); real(H, "score").changed -= 180; check("and a point of three minutes ago leaves it to the habit", back(H) == {"streaks"}, back(H)); over(H)

# "Undo that" when several did something one after the other: here their steps are really done, on files of their own
def talk(*lines):
    """Says these, one request each, with a yes to every question. Gives what is told, and the rest of the list."""
    s, h = together(NAMES, Fake(addons=mine, failed={})); L = s.terppilot; L.window, h.approve = None, lambda *a, **k: True; out = []
    for x in lines:
        L.past.begin(); L.told, L.steps, L.halted, L.first = [], [], False, 0; L.goal = L.spoken = L.order = x if isinstance(x, str) else ""
        if isinstance(x, dict): L.serve(x, None); out.append(" ".join(L.told)); continue
        r = L.reflex(x, time.perf_counter(), h.desktop); out.append((r or {}).get("say") or "")
    [a.close() for n, a in h.addons.items() if n in ("rounds", "focus")]; return out, L.past.done


GAME = dict(do="score", act="start", players=["Sam", "Alex"])
w, _ = talk(dict(GAME), "a point for alex", dict(do="streaks", act="start", name="running"), "i went running", "i spent 12 dollars on lunch", "take that back", "undo that", "undo that", "undo that")
check("four of them one after the other: they go back the newest first, whoever did them", "0 expenses" in w[5] and "Running stands at 0" in w[6] and "do not track running" in w[7] and "Alex 0" in w[8], w)
w, _ = talk(dict(GAME), "a point for alex", "i spent 12 dollars on lunch", "a point for sam", "undo the last two"); check("the last two, of two add-ons, go back together, and the one before stays", "Sam 0, Alex 1" in w[4] and "0 expenses" in w[4], w)
w, _ = talk(dict(GAME), "a point for alex", "i spent 12 dollars on lunch", "undo the last expense", "undo that"); check("one that was taken back by its own name comes back", "Removed" in w[3] and "1 expense is noted" in w[4], w)
LOOKS = ["how many ounces is 250 grams", "what time is it in tokyo", "what's the score", "how much have i spent today", dict(do="streaks", act="show")]
w, done_ = talk(dict(GAME), "a point for alex", *LOOKS, "undo that"); check(f"{len(LOOKS)} of them only looked at something since: \"undo that\" is still about the point", all(w[2:-1]) and "Alex 0" in w[-1], w)
w, _ = talk(dict(GAME), "a point for alex", dict(do="worldclock", act="keep", who="Sam", there="Sydney"), "undo that"); check("but one that wrote something down and cannot take it back says so, and the point stays", "cannot be taken back" in w[-1], w)

def meanwhile():
    """A job on the PC, and a point given while it runs, the way app.py does that."""
    s, h = together(NAMES, Fake(addons=mine, failed={})); L = s.terppilot; L.window, L.halted, L.first, L.told, L.steps, went = None, False, 0, [], [], []; L.serve(dict(GAME), None)
    L.past.begin(); L.past.add("sound", "the volume", back=lambda: went.append("the volume")); step = dict(do="score", act="add", who="Alex", n=1); h.addons["score"].serve(step, None); undo.beside(L, h.addons["score"], step)
    L.past.add("sound", "the brightness", back=lambda: went.append("the brightness"))
    for _ in range(2): L.past.begin(); L.told = []; L.serve(dict(do="undo"), None); went.append(L.past.report[1])
    return went


w = meanwhile(); check("a point given while a job runs is what \"undo that\" is about first, and then the whole job", "Alex 0" in w[0] and w[1:3] == ["the brightness", "the volume"], w)

# ---- 4. one that is broken --------------------------------------------------------------------------------
print()
BROKEN = Path(tempfile.mkdtemp(prefix="broken-", dir=SCRATCH)); (BROKEN / "faulty").mkdir(); extras.PLACES += (BROKEN,)
(BROKEN / "faulty" / "addon.toml").write_text('name="faulty"\nabout="Breaks"\nauthor="x"\nversion="1"\nmay=[]\n', "utf-8")
(BROKEN / "faulty" / "addon.py").write_text("""import time
WAY, AT, ASKED = "", "", []
def bad(at, fine):
    if at != AT: return fine
    ASKED.append(at)
    if WAY == "raises": return {}["n"]
    if WAY == "fails": raise RuntimeError("somebody else's program is gone")
    if WAY == "ends": raise SystemExit(1)
    if WAY == "nonsense": return {"do": "score", "act": "end"}
    if WAY == "number": return 5
    if WAY == "slow": time.sleep(.02)
    if WAY == "hangs": time.sleep(1)
    return fine
class Addon:
    DO, PROMPT = {"faulty"}, '{"do":"faulty"}  breaks'
    def __init__(self, host): self.host = host
    def quick(self, text, window): return bad("quick", None)
    def serve(self, step, window): return bad("serve", "Fine.")
    def around(self): return bad("around", "")
    def busy(self): return bad("busy", False)
    def there(self): return bad("there", False)
    def told(self, step): return bad("told", "Faulty")
    def stop(self): return bad("stop", None)
    def close(self): return bad("close", None)
""", "utf-8")
WAIT, END, door.WAIT, door.END = door.WAIT, door.END, .35, .5          # the app waits longer; nothing else about it is different
SAMPLES = dict(score="a point for alex", rounds="how many rounds are left", streaks="i went running", spending="i spent 12 dollars on lunch", focus="how much focus time is left", convert="how many ounces is 250 grams", worldclock="what time is it in tokyo", player="pause spotify", git="which branch am i on", mate="come back")
def owner(h, text, name):
    for a in h.addons.values(): a.late = 0 if a.name != "faulty" else a.late          # a busy PC is no fault of theirs
    step = h.quick(text, None); return step and next((n for n, a in h.addons.items() if step["do"] in a.DO), step["do"])
s, h = together(["faulty", *NAMES], Fake(addons={}, failed={})); LINK[id(h)] = real(h, "mate").link; check("a broken one stands before all others", list(h.addons) == ["faulty", *NAMES], h.failed); f = h.addons["faulty"]; G = vars(f.module) if hasattr(f, "module") else extras.fence.inside(sys.modules[type(f.real).__module__])
sound = h.prompt()
for way in ("raises", "fails", "ends", "nonsense", "number", "slow", "hangs"):
    for a in h.addons.values(): isinstance(a, extras.Extra) and extras.off(a.lent, 0)         # "close" below ended them all. Here they begin again
    off, f.late = [], 0; vars(h).pop("out", None); vars(h).pop("slips", None); G.update(WAY="", AT=""); over(h); everything(h); halts.clear(); real(h, "mate").link.send = lambda what, *a, **k: halts.append(what)
    fine = h.around(); told_ = {n: h.addons[n].told(dict(do=n)) for n in NAMES}
    for at in ("quick", "around", "busy", "there", "told", "serve", "stop", "close"):
        f.late = 0; G.update(WAY=way, AT=at); t = time.perf_counter()
        if at == "quick": off += [(at, n, got) for n, text in SAMPLES.items() if (got := owner(h, text, n)) != n]
        if at == "around": off += [(at, line) for line in fine.splitlines() if line[:10] not in h.around()]
        if at in ("busy", "there"):          # what the app asks at every stop
            began_ = time.perf_counter(); got = {a.name for a in extras.those(h, at)}
            if time.perf_counter() - began_ > .8 or got - {"faulty"} != ({"rounds", "mate"} if at == "busy" else {a.name for a in h.addons.values() if a is not f and a.there()}): off.append((at, got, time.perf_counter() - began_))
        if at == "busy": off += [(at, "not busy")] * (not h.busy())
        if at == "told": off += [(at, n) for n in NAMES if door.told(h, dict(do=n)) != told_[n]]; door.told(h, dict(do="faulty"))
        if at == "serve":
            try: door.step(h, f, dict(do="faulty"), None, lambda: False)
            except Exception as e: off += [(at, repr(e))] * (type(e) is not RuntimeError)
            back_ = door.step(h, h.addons["convert"], dict(do="convert", what="250 g", to="ounces"), None, lambda: False); off += [(at, back_)] * ("8.8" not in back_)
        if at == "stop": h.stop(); off += [(at, alive(h), halts)] * (alive(h) != dict(rounds=False, score=True, focus=True, habits=True) or halts != ["halt"])
        if at == "close": sets(h); door.each(h, "close", wait=door.END); off += [(at, "the rounds went on")] * bool(real(h, "rounds").parts)
        if time.perf_counter() - t > 8: off.append((at, "took", round(time.perf_counter() - t, 1)))
        off += [(at, "was never asked")] * (at not in G["ASKED"]); G["ASKED"].clear()
    check(f"one that {dict(nonsense='answers for somebody else', number='gives a number everywhere', slow='takes 20 ms', hangs='does not come back in time', ends='tries to end the program').get(way, way)} disturbs no other, in any of the 8 things it is asked", not off and h.prompt() == sound, off)
vars(h).pop("out", None); G.update(WAY="hangs", AT="stop"); twin = extras.Extra.__new__(extras.Extra); vars(twin).update(vars(f)); h.addons["twin"] = twin; t = time.perf_counter(); h.stop(); t = time.perf_counter() - t; del h.addons["twin"]
G["ASKED"].clear()
check(f"two whose stop does not come back hold his stop up for less than a second: {t:.2f}", t < 1, t)
G.update(WAY="slow", AT="quick"); f.late = 0
for _ in range(9): h.quick("hello there", None)
check("one that is slow every time is not asked any more, and the others are", len(G["ASKED"]) == 4 and owner(h, SAMPLES["convert"], "convert") == "convert", len(G["ASKED"]))
G.update(WAY="", AT=""); over(h); door.WAIT, door.END = WAIT, END

# ---- 5. how long it takes ----------------------------------------------------------------------------------
print(); over(H); everything(H); each, whole = {n: [] for n in NAMES}, []
for text in FOREIGN:
    smooth, sums = reflex.smooth(text), 0; plainly = reflex.plain(smooth)
    for n in NAMES:
        best = 9e9
        for _ in range(3): t = time.perf_counter(); OWNER[n].real.quick(smooth if OWNER[n].WHOLE else plainly, None); best = min(best, 1000 * (time.perf_counter() - t))          # the best of three: the PC does other things as well
        each[n].append(best); sums += best
    whole.append(sums)
most = {n: max(x) for n, x in each.items()}; slow = max(most, key=most.get)
check(f"no add-on needs more than {ONE:g} ms for any of {len(FOREIGN)} sentences: {slow} needs the most, {most[slow]:.2f}", most[slow] < ONE, most)
check(f"and all {len(NAMES)} together not more than {ALL:g} ms: {statistics.median(whole):.2f} in the middle, {max(whole):.2f} at most", max(whole) < ALL)
took = []
for text in FOREIGN[::10]: H.asked = ""; t = time.perf_counter(); H.quick(text, None); took.append(1000 * (time.perf_counter() - t))
check(f"with all {len(H.addons)} parts and the way through door.py: {statistics.median(took):.1f} ms in the middle", statistics.median(took) < 60, max(took))
cost = {}
for n in NAMES:
    t = time.perf_counter(); s, h = together([n], Fake(addons=mine, failed={})); cost[n] = 1000 * (time.perf_counter() - t)
t = time.perf_counter(); together(NAMES, Fake(addons=mine, failed={})); t = 1000 * (time.perf_counter() - t); slow = max(cost, key=cost.get)
plain_, more_ = len(host.instructions(mine)), len(host.instructions(H.addons))
check(f"switching all {len(NAMES)} on makes the start {t:.0f} ms longer, {slow} the most with {cost[slow]:.0f}", t < 160 * len(NAMES), cost)
print(f"     and what the planner reads with every request grows from {plain_} to {more_} letters, by {100 * (more_ - plain_) / plain_:.0f} percent")
for _, h in hosts: over(h)
print(f"\n{good} hold, {bad} do not")

sys.stdout.flush(); os._exit(bad > 0)

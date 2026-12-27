"""Nobody waits for a rule: whatever he says, however long he rambles, the rules that read it are done in no time. No window, no model.

    python lab/ramble_test.py              the functions that read spoken text, and what was slow once: a few seconds
    python lab/ramble_test.py patterns     looks for slow patterns in all of src, a few minutes. It only lists them: what it says about a page or a file is no speech

A pattern that can split the same words in two ways takes twice as long with every further one, and then nothing answers any more, not even to "stop".
Each part runs in a process of its own, which is ended if it hangs: a pattern cannot be interrupted from the inside.
"""
import importlib, inspect, json, queue, random, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
SRC = Path(__file__).resolve().parents[1] / "src"
sys.path[:0] = [str(SRC)]; sys.stdout.reconfigure(encoding="utf-8")
LONG, LIMIT = 3000, .4          # letters, and seconds of work. It aims at 50 ms; a busy PC gets some slack, and what goes wrong here takes minutes
MODULES = "words tongue reflex when lists dictate digits pins weather count".split()
FIRST = {"text", "said", "goal", "heard", "first", "want", "line", "phrase"}
GIVEN = dict(said="open the browser", what="open the browser", then="open the browser", second="and play it", whole="open the browser", name="shopping", n=3, seen="", own=(), ordinary=lambda w: False,
             label={"open"}, need={"open"}, rows=[], tabs=[], page=None, look=lambda: [], recent={}, desktop=None, alarm=True, text="open the browser", got=["open", "the"])
STORY = ("um so basically what I was thinking is that you know we could maybe um go over to the browser and then find that thing I was looking at yesterday which was about the um the kitchen lights "
         "and then after that open the email from Sarah and tell her that I'll be there at half past seven or maybe eight no wait actually make it seven thirty and also turn the music down a bit because I can't hear myself think ")
CLAUSES = "Okay, so, uh, can you please, like, scroll down a bit and, um, click on the, the, the second one, no, the third one, and then, you know, write in the box that I don't want it any more, thanks, and stop the video. "
ESTORY = "pues mira yo estaba pensando que ayer fui al mercado y compré unas manzanas y luego vino mi hermano y me dijo que tenía hambre y que no quería cocinar y entonces nos fuimos a comer y a pasear un rato y "
UNITS = ["um ", "um, ", "no ", "no no wait ", "stop. ", "stop, ", "okay ", "please ", "can you ", "and ", "and then ", "for ", "the ", "a ", "7 ", "twenty ", "5 minutes and ", "! ", "!", ". ", ", ", "... ", "\u2026 ", "\"", "' ", "don't ", "word ", "aa-", "7.", "x y ", "  ", "\n",
         "there is already a tab open ", "some more ", "a little bit more ", "scroll it down a bit more ", "right now ", "thank you ", "turn it up and ", "set a timer for ten minutes and ", "the first of ", "remind me to ", "scratch that. ", "new line ", "quote ", "in the tab ", "yes no ", "please dear ", "thank you dear ", "by the way ", "aa.aa "]
TEXTS = [(u * LONG)[:LONG] for u in UNITS] + [f"{a}{(u * LONG)[:LONG - 40]}{b}" for a, u, b in (("scroll down", " some more", " x"), ("open it", " there is already a tab open", " x"), ("", "no ", "write it instead"), ("add milk", " please", " x"), ("my printer is not working", " right now", " x"), ("yes", " ! ", "x"), ("cancel", " . ", "x"))] + \
        [f(t) for t in (STORY, CLAUSES) for f in (str, str.upper, lambda t: t * 3, lambda t: (t * 20)[:LONG], lambda t: re.sub(r"\W+", "", t * 20)[:LONG], lambda t: re.sub(r"[^\w']+", " ", t * 20)[:LONG])]


def functions():
    """All that take his words as they are. same_start() takes them one by one, and has no pattern in it."""
    for m in MODULES:
        for name, f in vars(importlib.import_module(m)).items():
            if inspect.isfunction(f) and f.__module__ == m and name.isidentifier():
                first, *more = inspect.signature(f).parameters.values() or [None]
                more = [p.name for p in more if p.default is p.empty and p.kind is p.POSITIONAL_OR_KEYWORD]
                if name != "same_start" and first is not None and first.name in FIRST and all(p in GIVEN for p in more):
                    yield f"{m}.{name}", f, {p: GIVEN[p] for p in more}
    import fixit
    yield "fixit.SAID", lambda text: [rule.fullmatch(text) for _, rule in fixit.SAID], {}


def took(f, text, enough=LIMIT):
    """The better of two, because something else may have come in between."""
    best = 99.
    for _ in range(2):
        t = time.process_time()
        try: f(text)
        except (ValueError, TypeError, AttributeError, KeyError, IndexError, StopIteration): pass          # what it says to nonsense is for the other tests
        best = min(best, time.process_time() - t)
        if best < enough: break
    return best


def part(which):
    """Runs in a process of its own. It says what it is about to do, so that the other one knows where it hung."""
    say = lambda *x: print(json.dumps(x), flush=True)
    import tongue
    if which != "en":
        tongue.use(which)
    texts = TEXTS if which == "en" else [(t * 20)[:LONG] for t in (ESTORY, "y ", "no ", ". ", ", ", "por favor ")] + [f"{a} {(b + ' ') * 40}!" for a, b in (("recuérdame", "cero uno"), ("no", "y luego"), ("", "me puedes"), ("despiértame", "mañana a las siete y media"))]
    for name, f, more in functions():
        say("at", name)
        tries = texts + ["turn it up and " * 400, "turn it up and " * 400 + "search for cats"] if which == "en" and name == "tongue.parts" else texts       # reading the whole rest after every "and" used to take four times as long at twice the length
        slow, text = max((took(lambda t: f(t, **more), t), t) for t in tries)
        say("took", f"{name} ({which})", slow, text[:40])


# ---- looking for new ones ------------------------------------------------------
def sample(seq, rnd):
    """Something that this parsed pattern takes, roughly."""
    from re import _constants as C
    out = []
    for op, x in seq:
        if op is C.LITERAL: out.append(chr(x))
        elif op in (C.NOT_LITERAL, C.ANY): out.append("a ")
        elif op is C.IN:
            sets = [chr(v) if k is C.LITERAL else chr(v[0]) if k is C.RANGE else {C.CATEGORY_DIGIT: "7", C.CATEGORY_SPACE: " ", C.CATEGORY_NOT_WORD: " "}.get(v, "a") for k, v in x if k is not C.NEGATE]
            out.append(rnd.choice(sets) if x[0][0] is not C.NEGATE else next((c for c in rnd.sample("a7, x", 5) if c not in sets and not (c.isalnum() and "a" in sets)), "-"))
        elif op is C.BRANCH: out.append(sample(rnd.choice(x[1]), rnd))
        elif op is C.SUBPATTERN: out.append(sample(x[3], rnd))
        elif op in (C.MAX_REPEAT, C.MIN_REPEAT, C.POSSESSIVE_REPEAT): out += [sample(x[2], rnd) for _ in range(max(x[0], rnd.randint(0, 1)))]
    return "".join(out)


def pumps(seq, before, rnd):
    """Every place where a pattern may go round: what stands before it, and one turn."""
    from re import _constants as C
    for n, (op, x) in enumerate(seq):
        head = before + sample(seq[:n], rnd)
        if op in (C.MAX_REPEAT, C.MIN_REPEAT, C.POSSESSIVE_REPEAT):
            if x[1] > 5:
                yield from ((head, sample(x[2], rnd) * k) for k in (1, 1, 2))
            yield from pumps(x[2], head, rnd)
        for inner in x[1] if op is C.BRANCH else [x[3]] if op is C.SUBPATTERN else [x[1]] if op in (C.ASSERT, C.ASSERT_NOT) else []:
            yield from pumps(inner, head, rnd)


def patterns(share, begin):
    """Every fourth pattern from this one on."""
    from re import _parser
    seen = {}
    def add(x, where, deep=0):
        if isinstance(x, re.Pattern) and isinstance(x.pattern, str): seen.setdefault((x.pattern, x.flags), where)
        elif deep < 3 and isinstance(x, (list, tuple, set, dict)):
            for y in x.values() if isinstance(x, dict) else x: add(y, where, deep + 1)
    for p in sorted(SRC.glob("*.py")):
        try: found = vars(importlib.import_module(p.stem))
        except Exception as e: print(json.dumps(("left out", p.stem, str(e)[:80]))); continue
        for name, x in list(found.items()): add(x, f"{p.stem}.{name}")
    for n, ((pattern, flags), where) in enumerate(sorted(seen.items())):
        if n % 4 != share or n < begin: continue
        rnd, rule = random.Random(n), re.compile(pattern, flags)
        texts = TEXTS + [t for head, turn in list(pumps(_parser.parse(pattern, flags & ~re.U), "", rnd))[:150] if turn for t in [(head + turn * LONG)[:LONG], (head + turn * LONG)[:LONG] + "\0", ((head + turn + " ") * LONG)[:LONG]]]
        for how in ("fullmatch", "search"):
            print(json.dumps(("at", f"{where} {how} {pattern[:100]}", n)), flush=True)
            top = (0, "")
            for t in texts:
                top = max(top, (took(getattr(rule, how), t, .05), t))
                if top[0] > .2: break
            print(json.dumps(("took", f"{where} {how} {pattern[:100]}", top[0], top[1][:40])), flush=True)


def child(*args, wait):
    p = subprocess.Popen([sys.executable, __file__, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    try: out, hung = p.communicate(timeout=wait)[0], False
    except subprocess.TimeoutExpired: p.kill(); out, hung = p.communicate()[0], True
    rows = [json.loads(x) for x in out.splitlines() if x.startswith("[")]
    return rows, f"hangs in {rows[-1][1] if rows else 'the start'}" if hung else "" if not p.returncode else out[-600:]


def look(share):
    """One share of the patterns. One that takes ten seconds is ended, and the next begins behind it."""
    begin, slow = 0, []
    while begin is not None:
        p = subprocess.Popen([sys.executable, __file__, "share", str(share), str(begin)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace")
        lines, at, begin = queue.Queue(), None, None
        threading.Thread(target=lambda p=p, lines=lines: ([lines.put(x) for x in p.stdout], lines.put(None)), daemon=True).start()
        while True:
            try: line = lines.get(timeout=10 if at else 90)
            except queue.Empty:
                p.kill()
                if at: slow.append((99., at[1], "")); begin = at[2] + 1
                break
            if line is None: break
            if not line.startswith("["): continue
            row = json.loads(line)
            if row[0] == "at": at = row
            elif row[0] == "took" and row[2] > .05: slow.append((row[2], row[1], row[3]))
            elif row[0] == "left out": print(*row, flush=True)
    return slow


def main():
    bad, good = [], 0
    for which in ("en", "es"):
        rows, wrong = child("part", which, wait=80)
        took_ = [r for r in rows if r[0] == "took"]
        for _, name, s, text in took_:
            good += s < LIMIT
            if s >= LIMIT: bad.append(name); print(f"FAIL {name} works {s * 1000:.0f} ms on {text!r}...", flush=True)
        if wrong or len(took_) < 60: bad.append(which); print("FAIL", which, wrong or f"only {len(took_)} functions were found", flush=True)
        for _, name, s, text in sorted(took_, key=lambda r: -r[2])[:3]: print(f"     {name}: {s * 1000:.0f} ms on {text!r}...")
    print(f"PASS {good} functions are quick with everything" if not bad else f"FAIL {len(bad)}: {', '.join(bad)}")
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1:2] == ["part"]: part(sys.argv[2])
    elif sys.argv[1:2] == ["share"]: patterns(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1:] == ["patterns"]:
        with ThreadPoolExecutor(4) as pool:
            for took_, what, text in sorted((x for slow in pool.map(look, range(4)) for x in slow), reverse=True): print(f"{took_ * 1000:6.0f} ms  {what}  on {text!r}..." if took_ < 99 else f"   hangs  {what}")
    else: sys.exit(main())

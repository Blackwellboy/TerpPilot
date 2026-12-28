"""How long does it take to look at what he said? Many rules allow the same small words again and again: "okay okay so well ...". If one of these words fits a rule in two ways, then each repetition doubles
the time, and 25 of them stop everything for minutes. Speech recognition writes such lines when it hears nothing, "thank you thank you thank you ...". So every rule of every module, and what the
languages have, gets such lines here. No voice, no window.
  python lab/longtalk_test.py"""
import importlib, re, sys, time
from pathlib import Path

LAB = Path(__file__).resolve().parent
ROOT = next(p for p in (LAB.parent / "src", LAB.parent) if (p / "words.py").is_file())
sys.path[:0] = [str(ROOT)]
sys.stdout.reconfigure(encoding="utf-8")
import tongue
import words

SMALL = """no|nah|nope|wait|okay|ok|oh|um|uh|uhh|umm|hmm|mm|mhm|hey|terp|terp pilot|terppilot|actually|sorry|hold on|you know what|i mean|please|just|ah|uhm|er|erm|ugh|oops|whoops|whoa|yo|well|right|alright|all right|man|bro|
dude|god|my god|gosh|yeah no|hang on|hold up|yeah|yes|yep|can you|you can|could you|you|stop|stop it|stop that|cancel|cancel it|never mind|forget it|now|right now|and|then|but|so|that's not it|that's wrong|wrong one|not that|
the other one|i meant the red one|to anna|don't|do not|don't save it|send it|why not|no problem|sure|go ahead|thanks|thank you|i said|scratch that|drop it|for a second|doing that|here|already|the|a|anna|friday|like|too|for me|
a b|1|12|1,|10:30|a.b|a@b|x|very|the the|every day|on monday|at five|https://a.b/|a\\b\\|(a)|--|'|"|   |.,|a-b""".replace("\n", "").split("|")
LONG = .05          # seconds. What is all right takes less than one thousandth
bad, rules = [], 0


def slow(ask, units, gaps):
    """The first of these words with which it takes too long, said 24 times."""
    for unit in units:
        for gap in gaps:
            for times in (14, 24):
                text, best = (unit + gap) * times + "\x01", 9
                for _ in range(3):              # a busy PC: only what is slow each time counts
                    began = time.perf_counter()
                    ask(text)
                    best = min(best, time.perf_counter() - began)
                    if best < LONG:
                        break
                else:
                    return f"{unit + gap!r}, {times} times: {best:.2f} s"


def look(name, ask, units, gaps=(" ",)):
    if found := slow(ask, units, gaps):
        bad.append(name)
        print("FAIL", name, found, flush=True)


def inside(thing):
    """The rules in a list or a table, also one level down."""
    for x in thing.values() if isinstance(thing, dict) else thing if isinstance(thing, (list, tuple)) else (thing,):
        for y in x if isinstance(x, (list, tuple)) else (x,):
            if isinstance(y, (re.Pattern, tongue.Late)) and isinstance(y.pattern, str):
                yield y


began = time.time()
for path in sorted(ROOT.glob("*.py")) if not sys.argv[1:] or "rules" in sys.argv else ():
    text = path.read_text(encoding="utf-8")
    if "re.compile(" not in text or path.stem in ("setup", "terppilot"):
        continue
    try:
        module = importlib.import_module(path.stem)
    except ImportError as e:                    # a part that is not installed here
        print("not looked at:", path.name, str(e)[:80])
        continue
    for name, thing in list(vars(module).items()):
        for n, rule in enumerate(inside(thing)):
            rules += 1
            look(f"{path.name} {name}" + f" {n + 1}" * (n > 0), rule.search, SMALL, (" ", ""))
print(rules, "rules at the top of the modules,", round(time.time() - began), "s", flush=True)
if rules < 1000 and (not sys.argv[1:] or "rules" in sys.argv):
    bad.append("too few rules found")

ASK = [getattr(words, x) for x in ("is_stop called_off stops_all verdict instead only_answer is_complaint is_nod is_um has_order corrects is_goodbye mode settles asks_back").split() if hasattr(words, x)]
ONLY = sys.argv[1:]         # languages, and "rules" for the modules: the whole of it takes minutes
for code in (c for c in ("en", *tongue.ALL) if not ONLY or c in ONLY):
    tongue.code = code
    own = tongue.ALL.get(code, {})
    units = SMALL[:60] if code == "en" else sorted({x for k in ("no", "stop", "yes", "please", "sounds", "calls", "agrees", "instead", "amid") for p in own.get(k, ()) for x in tongue.spread(tongue.tidy(p)) if "{" not in x and "..." not in x})
    if code != "en":
        for name, rule in vars(tongue.known(code)).items():
            if isinstance(rule, re.Pattern):
                look(f"{code} {name}", rule.search, units)
                look(f"{code} {name}, from end to end", rule.fullmatch, units)
    if code in tongue.FILES:            # each of its own rules was tried with every word above, and the code that asks them is the same for all: a part of the words is enough here
        units = units[::9]
    for ask in ASK:
        look(f"{code} words.{ask.__name__}()", ask, units, (" ", ", "))
    look(f"{code} words.goes_on()", lambda text: words.goes_on("put 5 in", text), units, (" ", ", "))
print(round(time.time() - began), "s in all")
print("FAILED: " + ", ".join(bad) if bad else "all good")
sys.exit(bool(bad))

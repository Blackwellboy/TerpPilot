"""Ordinary speech has to come through dictation the way it was said. lab/plaintalk.txt has over a thousand everyday sentences, full of words that are commands elsewhere: comma, line, no, mark, first, May.

    python lab/plaintalk_test.py                 all of it: no wrong change, the same when read twice, steady while it grows, and fast
    python lab/plaintalk_test.py new             only what the rules change and lab/plaintalk_right.txt does not know, as lines for that file
    python lab/plaintalk_test.py mine FILE       the same rules over any other text, to look for more: each change with the words around it

A new rule that is meant to change one of the sentences: put that change into lab/plaintalk_right.txt. A wrong change: mend the rule. A sentence that went wrong elsewhere: add it to lab/plaintalk.txt.
"""
from here import LAB, ROOT
import collections, difflib, re, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate
from dictate import written
bad, n = [], 0
STEADY, STEADY_ORDERS, FAR = 3, 30, 4             # far changes in 1000 readings that are still fine, and how many words from the end is far


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


def bare(text):
    """As a listener without marks and capitals writes it."""
    return " ".join(re.sub(r"(?<!\w)[^\w\s]+|[^\w\s]+(?!\w)", " ", text).split()).lower()


def changes(was, now):
    """Each place that changed: (what stood there, what stands there now, the words around it). A line break counts as a word."""
    a, b = (re.findall(r"\n|[^\s]+", t) for t in (was, now)); out = []
    for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal": out.append((" ".join(a[i:j]), " ".join(b[k:m]).replace("\n", "\\n"), " ".join(a[max(0, i - 3):j + 2])))
    return out


def right():
    out = collections.defaultdict(list)
    for line in Path(LAB, "plaintalk_right.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            around, _, change = line.rpartition("::"); was, _, now = change.partition("=>"); out[was.strip().casefold(), now.strip().casefold()].append(around.strip().casefold())
    return out


def wrong(texts):
    """The changes nobody has called right, each once. A capital alone is one as well ("march => march")."""
    known, seen, out = right(), set(), []
    for text in texts:
        now = written(text).replace("\u2060", "")          # a mark without width that keeps a word a word; it never reaches a box
        for was, new, around in changes(text, now) if now != text else ():
            key = was.casefold(), new.casefold()
            if any(a in text.casefold() for a in known.get(key, ())) or (was, new, around) in seen: continue
            seen.add((was, new, around)); out.append((text, now, was, new, around))
    return out


LINES = [line for line in Path(LAB, "plaintalk.txt").read_text(encoding="utf-8").splitlines() if line.strip()]
MARKED = [line for line in LINES if not line[0].islower()]
TALK = [" ".join(MARKED[i:i + 4]) for i in range(0, len(MARKED), 4)]            # four in a row, as somebody goes on speaking: a rule may reach back into the sentence before
ALL = list(dict.fromkeys(LINES + [bare(line) for line in LINES if len(line.split()) > 2] + TALK))


def plain():
    check("enough to go by", len(LINES) > 1200); found = wrong(ALL)
    for text, now, was, new, around in found: print(f"  [{was}] => [{new}]   in: {text if len(text) < 200 else '... ' + around + ' ...'}")
    check(f"plain talk stays as it was said, or changes as lab/plaintalk_right.txt has it ({len(ALL)} texts)", len(found), 0)
    twice = [(text, once, again) for text in ALL if (once := written(text)) != (again := written(once))]
    for text, once, again in twice[:20]: print("  read twice:", repr(once), "=>", repr(again))
    check("read again it stays the same", len(twice), 0)


def jumps(texts):
    """Every text word by word: (readings, how often a word that stood there changed, how often one far from the end did, those far ones)."""
    words = near = 0; far = []
    for text in texts:
        said, shown = text.split(), []
        for k in range(1, len(said) + 1):
            now = written(" ".join(said[:k])).split(); same = next((i for i, (x, y) in enumerate(zip(shown, now)) if x != y), min(len(shown), len(now)))
            words += 1; near += same < len(shown)
            if same < len(shown) - FAR: far.append(f"{' '.join(shown[max(0, same - 1):])}  =>  {' '.join(now[max(0, same - 1):])}")
            shown = now
    return words, near, far


def grows():
    """A word that stands there and changes when the voice is far beyond it makes somebody look back."""
    import dictate_test as D
    said = list(D.WRITTEN)
    for name, texts, most in (("plain talk", TALK[::4] + LINES[1::9], STEADY), ("talk full of commands and corrections", [" ".join(said[i:i + 3]) for i in range(0, len(said), 3)], STEADY_ORDERS)):
        words, near, far = jumps(texts); each = 1000 * len(far) / words
        for line in far[:12]: print("  jumps:", line)
        print(f"while {name} grows: in {words} readings a word that stood there changed {near} times, {len(far)} of them more than {FAR} words from the end"); check(f"{name}: words that stand there stay there (fewer than {most} far changes in 1000 readings)", each < most)


NASTY = dict(um="um ", um_comma="um, ", commas=",", comma_blank=", ", numbers="12 ", numbers_said="one hundred twenty ", teens="seventeen ", digits="1", quotes="quote ", marks='" ', open_quote='say "', capitals="Anna ", capital="A", letters="a", no_stop="word after word and ",
             the="the ", the_comma="the, ", no="no, ", take_back="Tuesday, no, make that ", sorry="Monday, sorry, ", fives="5, no, ", scratch="Go on. Scratch that. ", caps="all caps ", caps_on="all caps on the ", paren="open paren ", in_quotes=", in quotes, ", said="said word called ", line="new line ", bullet="bullet point ",
             question="question mark ", comma="comma ", colon="colon, ", mean="Anna. I mean Bob. ", mix="one, no, two and three, ", wait="wait no ", dash="- ", dots=" . ", slash="slash ", dot="dot ", at="at ", first="first ", heading="heading ", number="number ", point="point ", like="like, ", you_know="you know, ",
             list_="Next item. ", literal="literal ", percent="5 percent ", dates="May 3 ", emoji="emoji ", newlines="\n", blanks=" ", he_said='He said "no. ')


def fast():
    """written() runs at each reading, a few times in a second. These limits are far above what a slow PC needs: they are here for a pattern that runs wild."""
    def took(text, **more):
        best = 9e9
        for _ in range(3):          # the time this program had, not the time that went by: other tests run beside this one. Windows counts it in steps of 16 ms, so for a short one the clock is better
            start, mine = time.perf_counter(), time.process_time(); written(text, **more); wall = 1000 * (time.perf_counter() - start); best = min(best, wall if wall < 300 else 1000 * (time.process_time() - mine))
            if best < 60 or best > 300: break
        return best
    talk = " ".join(MARKED); written(talk[:500]); print("time for ordinary talk:", ", ".join(f"{size} letters {took(talk[3000:3000 + size]):.1f} ms" for size in (50, 200, 500, 1000, 2000)))
    check("500 letters", took(talk[3000:3500]) < 60); check("2000 letters", took(talk[3000:5000]) < 250)
    own = [("", a + b + c + d) for a in "Bdkml" for b in ("ar", "el", "ino", "ust") for c in ("t", "ph", "nd", "sk", "v") for d in ("a", "ix", "or", "ey", "on")]
    check(f"500 letters and {len(own)} words of their own", took(talk[3000:3500], own=own) < 250)
    slow = [(took((bit * 2000)[:2000]), name, 2000) for name, bit in NASTY.items()]; slow += [(took((NASTY[name] * 5000)[:5000]), name, 5000) for ms, name, _ in slow if ms > 100]; slow.sort(reverse=True)          # one that is quick with 2000 letters cannot run wild with 5000
    print("the slowest nonsense:", ", ".join(f"{name} {size} letters {ms:.0f} ms" for ms, name, size in slow[:4]))
    check("no pattern runs wild", [x for x in slow if x[0] > (1500 if x[2] == 2000 else 8000)], [])


if __name__ == "__main__":
    if sys.argv[1:2] == ["new"]:
        for text, now, was, new, around in wrong(ALL): print(f"{around.casefold()} :: {was.casefold()} => {new.casefold()}")
        sys.exit()
    if sys.argv[1:2] == ["mine"]:
        texts = re.split(r"\n\s*\n|(?<=[.!?])\s+(?=[A-Z])", Path(sys.argv[2]).read_text(encoding="utf-8", errors="replace"))
        for text, now, was, new, around in wrong([" ".join(t.split()) for t in texts if 10 < len(t) < 2000]): print(f"[{was}] => [{new}]   {around}")
        sys.exit()
    start = time.perf_counter(); plain(); grows(); fast(); check("no rule broke on the way, which dictation would only write into its log", dictate.slips, set()); print(f"{n - len(bad)} of {n}" + ("   FAILED: " + ", ".join(bad) if bad else ""), f"after {time.perf_counter() - start:.0f} s"); sys.exit(bool(bad))

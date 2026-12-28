"""How often does it ask, about what, and how fast is the yes? From records that are there already; nothing is started and nothing is sent.

    python lab/questions.py FILE-OR-FOLDER ...      results of lab/bench.py (.json) and the logs of calls (.jsonl)

It reads only what it is given, and prints no word of a request, only the questions themselves.
"""
import json, sys
from collections import Counter
from pathlib import Path
from statistics import median
TOP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOP / "src" if (TOP / "src").is_dir() else TOP)]; sys.stdout.reconfigure(encoding="utf-8")
import effects


def bench(path):
    """Each task of the public test: how many requests, and what was asked meanwhile. needless: the task itself needs no yes."""
    for t in json.loads(path.read_text("utf-8")).get("results", []):
        yield dict(requests=len(t.get("turns", [])), asked=t.get("asked", []), needless=t.get("needless", 0), ms=[], quick=0)


def calls(path):
    """The log of a call. A question without a request before it comes from work in the background."""
    now = dict(requests=0, asked=[], needless=0, ms=[], quick=0)
    for line in path.read_text("utf-8", "replace").split("\n"):
        try: m = json.loads(line)
        except ValueError: continue                 # the last line of a call that broke off
        kind = m.get("kind")
        if kind == "hold" and "item" in m: now["asked"].append(str(m.get("what")))        # the planner writes one down as well, without an item
        elif kind == "quick": now["quick"] += 1
        elif kind == "answer" and m.get("yes") and isinstance(m.get("ms"), (int, float)): now["ms"].append(m["ms"])
        elif kind == "result":
            now["requests"] = 1; yield now
            now = dict(requests=0, asked=[], needless=0, ms=[], quick=0)
    yield now


def count(paths):
    jobs = []
    for p in map(Path, paths):
        for f in sorted(x for x in p.rglob("*") if x.suffix in (".json", ".jsonl")) if p.is_dir() else [p]:
            try: jobs += (calls if f.suffix == ".jsonl" else bench)(f)
            except (OSError, ValueError, AttributeError): print(f"not a record: {f.name}")
    asked = [x for j in jobs for x in j["asked"]]
    return dict(requests=sum(j["requests"] for j in jobs), questions=len(asked), needless=sum(j["needless"] for j in jobs), again=sum(len(j["asked"]) - len(set(j["asked"])) for j in jobs), quick=sum(j["quick"] for j in jobs),
                ms=[x for j in jobs for x in j["ms"]], about=Counter(effects.card(x, {}, [])["does"] or "Something else" for x in asked), what=Counter(asked))


if __name__ == "__main__":
    if not sys.argv[1:]: sys.exit(__doc__)
    r = count(sys.argv[1:])
    print(f"{r['requests']} requests, {r['questions']} questions: {100 * r['questions'] / max(1, r['requests']):.0f} for every 100 requests\n{r['needless']} where the test wants none, {r['again']} the same as one before in the same job, {r['quick']} asked once more because the yes was too quick")
    if r["ms"]: print(f"a yes took {median(r['ms']) / 1000:.1f} s in the middle of {len(r['ms'])}")
    for title in ("about", "what"): print("", *(f"{n:4d}  {x[:150]}" for x, n in r[title].most_common(30)), sep="\n")

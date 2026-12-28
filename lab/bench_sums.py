"""The sums behind the tables of lab/bench.py, and what makes its records checkable. docs/BENCHMARK.md says in plain words what they mean.

    python lab/bench_sums.py open FILE              what is in the second set, or in a record of it. Whoever has read it must not improve TerpPilot with it
    python lab/bench_sums.py pack JOBS.json FILE    makes such a set out of a list of jobs
"""
import base64, ctypes, hashlib, json, locale, math, platform, re, statistics as st, subprocess, sys, textwrap, zlib
from pathlib import Path
TOP = Path(__file__).resolve().parents[1]; SRC = TOP / "src" if (TOP / "src").is_dir() else TOP
plain = lambda x: json.dumps(json.loads(json.dumps(x)), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")       # the same for the same content, however a file is laid out


def filed(model): return re.sub(r"[^a-z0-9.-]+", "-", model.lower())         # in the name of a record: no Windows file name takes the ":" of qwen3.8:27b or the "/" of maker/model
def first(kind):
    """The model when none was named: the one that plans on that plan."""
    import parts
    return parts.MODELS.get(dict(codex="chatgpt").get(kind, kind), parts.MODELS["claude"])[0]


# ---- how much a number says -----------------------------------------------
def span(shares, runs=1):
    """From the share of its runs in which each job went right: where the share for jobs like these lies, 95 times out of 100 (Wilson's range).
    Three runs of 48 jobs are not 144 jobs: how much more they say than one run depends on how alike they went."""
    n = len(shares); p = sum(shares) / n; apart = sum((x - p) ** 2 for x in shares) / n; z = 1.96
    n = min(n * runs, n * p * (1 - p) / apart) if apart > 1e-12 else n * runs if 0 < p < 1 else n
    middle, half = p + z * z / (2 * n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5
    return max(0, (middle - half) / (1 + z * z / n)), min(1, (middle + half) / (1 + z * z / n))


def luck(a, b, runs_a=1, runs_b=1):
    """How often a gap this big or bigger comes up when both are equally good, from how many runs of each job went right for one and for the other.
    Then every job that went differently could as well have gone the other way round, and all those ways are counted. With one run each this is McNemar's exact test."""
    gaps = [x * runs_b - y * runs_a for x, y in zip(a, b, strict=True) if x * runs_b != y * runs_a]; ways = {0: 1}
    for g in gaps:
        more = {}
        for total, n in ways.items():
            for t in (total + g, total - g): more[t] = more.get(t, 0) + n
        ways = more
    return sum(n for t, n in ways.items() if abs(t) >= abs(sum(gaps))) / 2 ** len(gaps)


def fair(chances):
    """The same chances, made larger for how many comparisons there are: among twenty, one looks real by luck alone (Holm's way)."""
    out, most = [0] * len(chances), 0
    for place, i in enumerate(sorted(range(len(chances)), key=chances.__getitem__)): most = out[i] = max(most, min(1, (len(chances) - place) * chances[i]))
    return out


# ---- what a job cost ------------------------------------------------------
COUNTS = ("steps", "calls", "input", "output", "cached")          # cached is a part of input. None: not known, and that is never written as 0
counted = lambda n: type(n) is int and n >= 0


def tokens(asked):
    """What these questions to a model took, as the service itself said. asked: from meter.py, see Listener. One question that nobody knows about, and the whole is not known."""
    out = dict(calls=len(asked), input=0, output=0, cached=0)
    for e in asked:
        read, cached, wrote = (sum(x) for x in zip(*e["tokens"])) if e["tokens"] else (0, 0, 0)
        for k, n in (("input", read), ("output", 0 if e.get("begun") else wrote), ("cached", cached if read else None)):       # begun: Claude says at the start what it read, and what it wrote only at the end
            out[k] = None if out[k] is None or n is None or k != "cached" and n <= 0 else out[k] + n         # nothing read, or nothing written: that is a service that does not say
    if not out["cached"] and any(e["by"] not in ("Claude", "ChatGPT") for e in asked): out["cached"] = None          # from other services it is 0 as well when they do not say
    return out


class Listener:
    """Hears of every question to a model, from the book in meter.py that counts them all."""
    def __init__(self, book):
        self.asked, self.warm, self.heard, self.vain = [], None, False, 0; turn, spent = book.turn, book.spent
        def turns(by): e = turn(by); self.asked.append(e); return e
        def spends(e, *n, more=True):
            if e is not None and e["by"] == "Claude": e["begun"] = more
            return spent(e, *n, more=more)
        book.turn, book.spent = turns, spends
    def begin(self): self.asked, self.warm = [], None
    def ready(self): self.warm, self.asked = self.asked, []           # what came until now only got the model ready
    def wait(self, clock, sleep, longest=2):
        """ChatGPT tells the number a moment after its answer. A service that never tells it is waited for twice, and then no more."""
        end = clock() + (longest if self.heard or self.vain < 2 else 0)
        while (missing := not all(e["tokens"] for e in self.asked)) and clock() < end: sleep(.05)
        self.heard, self.vain = self.heard or any(e["tokens"] for e in self.asked), self.vain + missing
    def cost(self, steps=None):
        """steps, model calls and tokens of this job, and beside them what getting the model ready took. Told once, so that a job that never began does not get the numbers of the one before."""
        if self.warm is None: return None
        warm, asked = self.warm, list(self.asked); self.begin(); none = dict.fromkeys(COUNTS[1:])
        return dict(steps=steps, **(tokens(asked) if warm else none), **(dict(warm_up=tokens(warm)) if warm else {}))        # no question to get it ready: this is no model that is counted


def steps_of(turns):
    """How many steps were carried out. None where the assistant does not tell its steps."""
    return sum(len(t["steps"]) for t in turns) if turns and all(isinstance(t, dict) and isinstance(t.get("steps"), list) for t in turns) else None


def cost_of(x):
    """What a record says that this job cost. In one from before this was written down, the steps are there and the rest is not known. Nonsense counts as not known too."""
    c = x.get("cost"); return {k: c[k] if counted(c.get(k)) else None for k in COUNTS} if isinstance(c, dict) else dict(dict.fromkeys(COUNTS), steps=steps_of(x.get("turns") or []))


def cost_wrong(x):
    """What cannot be true about it."""
    if (c := x.get("cost")) is None: return ""
    if not isinstance(c, dict) or any(c.get(k) is not None and not counted(c[k]) for k in COUNTS): return "what it cost is not in numbers"
    if c.get("steps") not in (None, n := steps_of(x.get("turns") or [])): return f"says {c['steps']} steps, and {n} are written down"
    return "more tokens from the cache than were read" if None not in (c.get("cached"), c.get("input")) and c["cached"] > c["input"] else ""


def price_of(text):
    """price=IN,OUT: what a million tokens read and a million written cost."""
    try: got = tuple(float(x) for x in text.split(","))
    except ValueError: got = ()
    if len(got) != 2 or not all(math.isfinite(x) and x >= 0 for x in got): sys.exit("price= needs two numbers, for a million tokens read and a million written: price=2,10 or price=0.5,1.5")
    return got


def cost_table(rows, price=None):
    """rows: (letter, name, jobs) for each assistant. The lines of the table, or none when nobody asked for a price and no record says what a job cost."""
    if price is None and not any("cost" in x for _, _, jobs in rows for x in jobs): return []
    out = ["| | Assistant | Steps | Model calls | Tokens read | Of those from a cache | Tokens written | Tokens for each job that came out right |" + " Price for each job that came out right |" * bool(price), "|---|---|---|---|---|---|---|---|" + "---|" * bool(price)]
    for letter, name, jobs in rows:
        cost, right = [cost_of(x) for x in jobs], sum(x["ok"] for x in jobs)
        def mid(k): got = [c[k] for c in cost if c[k] is not None]; return "not known" if not got else f"{st.median(got):,.1f}".removesuffix(".0") + f" (known for {len(got)} of {len(cost)} jobs)" * (len(got) < len(cost))
        def each(of, show):          # everything that was spent, also on the jobs that went wrong, shared out among those that went right
            got = [of(c["input"], c["output"]) for c in cost if None not in (c["input"], c["output"])]
            return "not known" if not got else "none was right" if not right else "at least " * (len(got) < len(cost)) + show(sum(got) / right)
        out.append(f"| {letter} | {name} | " + " | ".join([*(mid(k) for k in ("steps", "calls", "input", "cached", "output")), each(lambda i, o: i + o, lambda n: f"{n:,.0f}"), *([each(lambda i, o: (i * price[0] + o * price[1]) / 1e6, lambda n: f"{n:.4g}" if n < 1 else f"{n:,.2f}")] if price else [])]) + " |")
    return out + ([f"\nThe price is worked out with {price[0]:g} for a million tokens read and {price[1]:g} for a million written, as given" + ", the same for every row" * (len(rows) > 1) + ". Tokens from a cache count as any others, so a real bill can differ."] if price else [])


# ---- what a record says about itself --------------------------------------
def checksum(record): return hashlib.sha256(plain({k: v for k, v in record.items() if k != "sha256" and (k != "results" or "packed" not in record)})).hexdigest()


def made_with():
    """Which TerpPilot this is, and on what kind of PC. No names and no folders: records are public."""
    code = hashlib.sha256()
    for p in sorted(SRC.glob("*.py")) + sorted((TOP / "lab").glob("bench*.py")): code.update(p.name.encode() + b"\0" + p.read_bytes().replace(b"\r", b""))
    def git(*a): r = subprocess.run(["git", "-C", str(TOP), *a], capture_output=True, encoding="utf-8", creationflags=0x08000000); return r.stdout.strip() if not r.returncode else None
    try: commit = git("rev-parse", "HEAD") if (TOP / ".git").exists() else None; changed = bool(git("status", "--porcelain", "--untracked-files=no")) if commit else None
    except OSError: commit = changed = None
    u = ctypes.windll.user32; u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))          # or Windows tells a smaller screen than there is
    return dict(version=(TOP / "VERSION").read_text("utf-8").strip(), program=code.hexdigest()[:12], **(dict(commit=commit, changed_since=changed) if commit else {}),
                pc=dict(windows=platform.version(), language=locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "?"), screen=[u.GetSystemMetrics(0), u.GetSystemMetrics(1)], scale=round(u.GetDpiForSystem() / .96), python=platform.python_version()))


# ---- jobs that nobody should see by accident ------------------------------
# Packed, not locked: a search through the code, or a look at a failed run, does not show them, and anybody can open them on purpose. There is no program in it, only text.
def pack(x): return base64.b64encode(zlib.compress(plain(x), 9)).decode()
def unpack(text): return json.loads(zlib.decompress(base64.b64decode(text)))
def packed(path): return unpack(Path(path).read_text("utf-8").partition("\n\n")[2])
HEAD = """The second set of jobs for lab/bench.py. They are packed so that nobody reads them by accident while improving TerpPilot.
python lab/bench_sums.py open lab/second.txt shows them. Whoever has read them should not tune TerpPilot any more, and then a new set is due.
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); args = sys.argv[1:]
    if args[:1] == ["open"] and len(args) == 2:
        text = Path(args[1]).read_text("utf-8"); print(json.dumps(unpack(json.loads(text)["packed"]) if text.startswith("{") else packed(args[1]), indent=1, ensure_ascii=False))
    elif args[:1] == ["pack"] and len(args) == 3: Path(args[2]).write_text(HEAD + "\n" + "\n".join(textwrap.wrap(pack(json.loads(Path(args[1]).read_text("utf-8"))), 150)) + "\n", "utf-8")
    else: sys.exit(__doc__)

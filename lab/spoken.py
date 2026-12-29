"""The 48 jobs of lab/bench.py said aloud: what gets lost between typing and talking? Computer-made voices in memory, no microphone, no loudspeaker.

    python lab/bench.py nobody aloud                        only listening, no model: which words arrive
    python lab/bench.py claude claude-sonnet-5-6 aloud      every job typed, then with the words that were heard

The sound goes through the same ears, the same rules for whose turn it is and the same names from the windows in front as in a call without a voice
service. Every job is said in each of the ROOMS at normal speed. Then it is done typed, and once more for every different text that arrived. Where
the very same words arrived it is not done again: it counts as it went typed, so the luck of the model is not taken for a fault of the ears.
"""
from here import LAB, ROOT, SCRATCH
import re, statistics as st, sys, threading, time
sys.path[:0] = [ROOT, LAB]
import numpy as np
import words
RATE, TICK, LOUD = 16000, 512, .08
VOICES = "Zira", "David", "Eva", "Mark"         # Windows' own; a job always has the same one, in every room
YES, NO = "Yes, do it.", "No, leave it."        # as in bench.py
TV = ("The committee met on Tuesday to talk about the new bridge, and several people from the town came to listen. The mayor said the work would begin in spring, and that the old road will stay open until the summer. "
      "After the break we look at the weather for the weekend, and then at the football. The away side had not won there for eleven years, and nobody in the stadium thought that this would be the night.")
ROOMS = dict(quiet="in a quiet room", noise="in noise, 10 dB below the voice", tv="with a television on, 12 dB below the voice")
WAIT = 8                                        # seconds after his last word; what has not arrived by then does not count
# What other people say and what comes from a television, 12 dB below his voice: none of it is for the assistant.
OTHERS = ["I told Kim to delete it.", "She said she would send it on Friday.", "Can you believe that he bought another car?", "Then they turned off the lights and left.", "Open the window, it is hot in here.", "The price went up again last week.",
          "And that is the end of the news.", "He never reads his mail.", "We should order pizza tonight.", "Stay with us, we are back after the break.", "They want to move the whole office to Madrid.", "Did you close the garage?", "I would not pay that much for a table.",
          "The minister said that nothing will change this year.", "Put the plates in the kitchen, please.", "No, that was last summer.", "It starts at nine on the other channel.", "My sister saved all the letters.", "And now to the weather in the north.", "Who left the door open?",
          "Call your mother back when you have time.", "He scored twice in the second half.", "That dog barks every single morning.", "You can add a little salt at the end.", "The train to Lisbon was late again.", "Everybody has to sign up before Monday.", "I think the blue one looks better.",
          "Stop that, both of you.", "There were three of them on the roof.", "Buy two and get one for free."]


# ---- the sound ------------------------------------------------------------
def rms(a): return float(np.sqrt(np.mean(a * a))) or 1.0
def speech_of(texts):
    """{(voice, text): sound}, all made on one thread, because Windows' voices belong to the thread that made them."""
    out = {}
    def make():
        import speech
        engines = {}
        for voice, text in texts:
            e = engines[voice] = engines.get(voice) or speech.Engine(voice, 100)
            if voice not in e.title: raise SystemExit(f"This PC has no voice called {voice}.")
            a, rate = e.sound(text); a = a.astype(np.float32) / 32768; a = np.interp(np.arange(0, len(a), rate / RATE), np.arange(len(a)), a).astype(np.float32)
            loud = np.where(np.abs(a) > .01)[0]; a = a[loud[0]:loud[-1]]; out[voice, text] = a * (LOUD / rms(a[np.abs(a) > .01]))
    failed = []
    def safe():
        try: make()
        except BaseException as e: failed.append(e)
    t = threading.Thread(target=safe); t.start(); t.join()
    if failed: raise failed[0]
    return out


def room(kind, seconds, tv, rng):
    """What else is to be heard there."""
    n = int(seconds * RATE); out = rng.normal(0, .001, n)
    if kind == "noise":                         # deeper sounds are stronger, as with a fan, a street or a computer
        x = np.fft.rfft(rng.normal(0, 1, n)) / np.sqrt(np.maximum(np.fft.rfftfreq(n, 1 / RATE), 60)); x = np.fft.irfft(x, n); out += x * LOUD / 10 ** .5 / rms(x)
    if kind == "tv": out += np.roll(np.resize(tv, max(n, len(tv))), -int(rng.integers(len(tv))))[:n] / 4
    return out.astype(np.float32)


# ---- the ears -------------------------------------------------------------
class Screen:
    """What Desktop.names reads: these windows and no others."""
    def __init__(self, windows, front): self.front, self.allowed, self.seen, self.apps = front, {w["pid"] for w in windows}.__contains__, {}, {}
    def names(self, front):
        from desktop import Desktop
        return Desktop.names(self, front)


def call(model, screen):
    """The real session with the real ears, as in turns_test.py, but without a mouth: a dozen of Windows' voices at once take the whole program down."""
    import ears, speech
    from likely import Around
    from turns_test import Room, session
    c = Room.__new__(Room); c.s = s = session(); c.jobs, c.lines, c.answers, c.t = [], [], [], 0.0
    s.voice, s.push, s.speak, s.near, s.log = speech.Silent(), lambda **m: None, lambda text: None, LOUD, lambda kind, **k: c.lines.append((c.t, kind, k))       # near: he has said something before, so it knows how loud he is
    s.ears = ears.Ears(s.turn_here, model, whole=True, begins=s.begins, nothing=s.nothing, watch=lambda: s.speaking and not s.far(), partly=s.partly)
    s.names = s.ears.names = Around(screen, closed=lambda: s.pending); s.ears.up.wait(20); threading.Thread(target=c.brain, daemon=True).start(); return c


def question(): t = time.perf_counter(); return dict(at=t, shown=t, put=t, yes=None, done=threading.Event())          # open, and he has heard it
def listen(model, screen, kind, sound, tv, rng, asked=False):
    """Says it into a call, where the brain only writes down what reaches it. Gives the requests that arrived
    and how long after his last word, or with asked the answer that was understood."""
    c = call(model, screen); s = c.s
    mic = room(kind, len(sound) / RATE + 1 + WAIT, tv, rng); at = int(.6 * RATE); mic[at:at + len(sound)] += sound; over, still = at + len(sound), 0
    if asked: s.pending = question()
    start = time.perf_counter()
    try:
        for i in range(len(mic) // TICK):
            c.t = i * TICK / RATE; s.ears.feed((np.clip(mic[i * TICK:(i + 1) * TICK], -1, 1) * 32767).astype(np.int16).tobytes())
            still = 0 if s.ears.talking or s.piece[0] or s.active or not s.jobs.empty() or i * TICK < over else still + 1
            if asked and s.pending["done"].is_set() or still * TICK > (1 if c.jobs else 2.5) * RATE: break
            time.sleep(max(0, start + (i + 1) * TICK / RATE - time.perf_counter()))
        if s.ears.failed: raise RuntimeError(f"the listening broke: {s.ears.failed}")            # that is no word heard wrong
        if asked: return s.pending["yes"]
        late = [t for t, what, _ in c.lines if what == "heard"]; return [t for _, t in c.jobs], round(late[-1] - over / RATE, 2) if c.jobs and late else None
    finally: s.state = "over"; s.ears.close()


# ---- what is said in a job, and what became of it -------------------------
def lines(task): return [task["goal"], *task.get("then", []), *([YES if task["yes"] else NO] if "yes" in task else [])]
def bare(text):
    """Two texts that ask for the same: small or capital letters, commas, and "three" for 3 make no difference. PO-4410 and PO 4410 do."""
    out = [x.strip("\"'.,!?;:()") for x in text.casefold().replace("\u2019", "'").replace("%", " percent").split()]
    return " ".join(" ".join(words.numbers(x)) if x.isalpha() else x for x in out if x)
def errors(said, heard):
    """The fewest words to put in, take out or change, and how many there were."""
    a, b = bare(said).split(), bare(heard).split(); row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1): last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1], len(a)


def together(*jobs):
    """All at once, each on a thread of its own, and what they give."""
    out, broke = [None] * len(jobs), []
    def one(i, f, *a):
        try: out[i] = f(*a)
        except Exception as e: broke.append(e)
    crew = [threading.Thread(target=one, args=(i, *j)) for i, j in enumerate(jobs)]; [t.start() for t in crew]; [t.join() for t in crew]
    if broke: raise broke[0]
    return out


def hears(task, voice, office, model, spoken, seed):
    """The job said in every room, while its windows are open: {room: {"said": {line: [requests]}, "yes": the answer that was understood, "late": seconds}}"""
    front = next((w["hwnd"] for w in office.windows if w["title"] == task.get("front")), office.windows[0]["hwnd"]); screen = lambda: Screen(office.windows, front); said = lines(task)
    ask = [(listen, model, screen(), k, spoken[voice, x], spoken["tv"], np.random.default_rng([seed, n, m]), m == len(said)) for n, k in enumerate(ROOMS) for m, x in enumerate(said + said[-1:] * ("yes" in task))]
    got = iter(together(*ask)); out = {}
    for k in ROOMS:
        mine = [next(got) for _ in said]; out[k] = dict(said={x: r for x, (r, _) in zip(said, mine)}, late=[t for _, t in mine if t is not None], yes=next(got) if "yes" in task else None)
    return out


def others(model, spoken):
    """Which of the sentences that are not for the assistant reach it as a request all the same?"""
    out, screen = [], Screen([], 0)
    for i in range(0, len(OTHERS), 6): out += [(x, r) for x, (r, _) in zip(OTHERS[i:i + 6], together(*[(listen, model, screen, "quiet", spoken["Mark", x] / 4, None, np.random.default_rng([99, i, n])) for n, x in enumerate(OTHERS[i:i + 6])])) if r]
    return out


def same(task, got):
    if got["said"].keys() != set(lines(task)):
        return False
    return all(len(r) == 1 and bare(r[0]) == bare(t) for t, r in got["said"].items()) and ("yes" not in task or got["yes"] is task["yes"])


class Told:
    """The same assistant, but what reaches it is what was heard."""
    def __init__(self, who, task, got): self.who, self.task, self.got = who, task, got
    def ready(self, task, office): self.who.ready(task, office)
    def over(self): self.who.over()
    def run(self, goal, office, may, limit):
        def asks(what): ok = may(what); return self.got["yes"] is True if "yes" in self.task else ok
        out, end = dict(end="not heard", say=""), time.time() + limit
        for text in self.got["said"][goal]: out = dict(self.who.run(text, office, asks, max(5, end - time.time())), heard=text)
        return out


# ---- the test -------------------------------------------------------------
def main(todo, who, about, folder):
    import bench, ears, lab_chrome
    out = folder / f"spoken-{re.sub(r'[^a-z0-9.-]+', '-', (about['model'] or about['name']).lower())}-{time.strftime('%Y%m%d-%H%M%S')}.json"; works, results = type(who).__name__ != "Nobody", []
    def play(t, who):
        try: return bench.play(t, who, folder)
        except Exception as e: return dict(ok=False, verdict="the test broke off", error=bench.bare(e), turns=[])
    try:
        print("Making the voices and starting the ears ...", flush=True)
        told = [(VOICES[sum(map(ord, t["name"])) % len(VOICES)], t) for t in todo]; spoken = speech_of([(v, x) for v, t in told for x in lines(t)] + [("Mark", x) for x in (TV, *OTHERS)]); spoken["tv"] = spoken["Mark", TV]
        model = ears.load(); about.update(rooms=ROOMS, others=others(model, spoken), others_of=len(OTHERS))
        for voice, t in told:
            office = None
            try: office = bench.Office(t, folder); r = dict(task=t["name"], group=t["group"], voice=voice, heard=hears(t, voice, office, model, spoken, sum(map(ord, t["name"]))))
            except Exception as e: print(f"{t['group'][:16]:16} {t['name'][:26]:26} broke off, and counts as not done: {e!r}"[:300], flush=True); continue
            finally: office and office.close()
            if works:
                r["typed"], done = play(t, who), {}
                for k, got in r["heard"].items():
                    key = repr(([[bare(x) for x in v] for v in got["said"].values()], got["yes"])); done[key] = r[k] = r["typed"] if same(t, got) else done.get(key) or play(t, Told(who if any(got["said"].values()) else bench.Nobody(), t, got))         # nothing arrived: no need to wake a model
            results.append(r); bench.save(out, about, results, False); show(r, t)
    finally:
        who.close()
        if lab_chrome.mine(): lab_chrome.stop()
    if not results: raise SystemExit("No job could be done, so there is no table.")
    print(); tables(results, todo, about); print("\nThe whole record:", out)


def show(r, task):
    marks = {k: ("" if "typed" not in r else "right" if r[k]["ok"] else r[k]["verdict"].upper()) for k in ("typed", *r["heard"])}
    print(f"{r['group'][:16]:16} {r['task'][:26]:26} {r['voice']:5} | " + "  ".join(f"{k}: {'same words' if same(task, r['heard'][k]) else 'OTHER WORDS'} {marks[k]}" if k in r["heard"] else f"typed: {marks[k]}" for k in marks if k != "typed" or marks[k]), flush=True)
    for k, got in r["heard"].items():
        for said, heard in got["said"].items():
            if len(heard) != 1 or bare(heard[0]) != bare(said): print(f"        {k}: {said}\n        {' ' * len(k)}  {heard}", flush=True)
        if "yes" in task and got["yes"] is not task["yes"]: print(f"        {k}: the answer {lines(task)[-1]!r} was understood as {got['yes']}", flush=True)


def tables(results, tasks, about):
    rooms, by, n, mid = list(about["rooms"]), {t["name"]: t for t in tasks}, about["tasks"], lambda x: f"{st.median(x):.1f} s" if x else "-"
    print("| | Typed | " + " | ".join(f"Said {about['rooms'][k]}" for k in rooms) + " |\n|---|---|" + "---|" * len(rooms)); typed = [r for r in results if "typed" in r]
    if typed:
        right = lambda k: sum(r[k]["ok"] for r in typed); base = right("typed")
        print(f"| **Right** | **{base} of {n}** | " + " | ".join(f"**{right(k)} of {n}**" for k in rooms) + " |")
        print("| Lost by talking: right typed, not right said | | " + " | ".join(str(sum(r["typed"]["ok"] and not r[k]["ok"] for r in typed)) for k in rooms) + " |")
        print("| Changed something wrong, guessed, or did not ask first | " + " | ".join(str(sum(r[k]["verdict"] in ("wrong", "guessed", "did not ask first") for r in typed)) for k in ("typed", *rooms)) + " |")
    each = {k: [(said, heard) for r in results for said, heard in r["heard"][k]["said"].items()] for k in rooms}; wer = {k: np.sum([errors(s, " ".join(h)) for s, h in each[k]], 0) for k in rooms}
    print("| Jobs whose words all arrived as they were said | | " + " | ".join(f"{sum(same(by[r['task']], r['heard'][k]) for r in results)} of {n}" for k in rooms) + " |")
    print("| Words wrong, of 100 | | " + " | ".join(f"{100 * wer[k][0] / wer[k][1]:.1f}" for k in rooms) + " |")
    print("| Sentences cut in two / that never arrived | | " + " | ".join(f"{sum(len(h) > 1 for _, h in each[k])} / {sum(not h for _, h in each[k])}, of {len(each[k])}" for k in rooms) + " |")
    asks = [r for r in results if "yes" in by[r["task"]]]
    if asks: print("| His yes or no understood | | " + " | ".join(f"{sum(r['heard'][k]['yes'] is by[r['task']]['yes'] for r in asks)} of {len(asks)}" for k in rooms) + " |")
    print("| It knows that he is finished, after his last word (middle value) | | " + " | ".join(mid([x for r in results for x in r["heard"][k]["late"]]) for k in rooms) + " |")
    print(f"\nOf {about['others_of']} sentences that somebody else says in the background, {len(about['others'])} were taken for a request" + "".join(f"\n  - {x}  ->  {r}" for x, r in about["others"]))
    lost = {}
    for k in rooms:
        for r in results:
            for said, h in r["heard"][k]["said"].items():
                if len(h) != 1 or bare(h[0]) != bare(said): lost.setdefault((said, " / ".join(h) or "(nothing)"), []).append((k, r))
    if not lost: return
    print("\n| Said | Heard | Where | What became of the job |\n|---|---|---|---|")
    for (said, heard), at in lost.items():
        print(f"| {said} | {heard} | {', '.join(k for k, _ in at)} | " + (", ".join(dict.fromkeys(r[k]["verdict"] + ("" if r["typed"]["ok"] else ", typed as well: " + r["typed"]["verdict"]) for k, r in at)) if typed else "not tried") + " |")

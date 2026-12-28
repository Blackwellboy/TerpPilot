"""Where the time goes between his last word and the first thing he sees: 30 everyday requests, spoken by a computer voice.

    python lab/aside.py lab/timeline.py claude [names or numbers] [times=2] [save=FILE] [-v]
    python lab/aside.py lab/timeline.py local MODEL ADDRESS [effort=none] ...
    python lab/timeline.py table FILE [FILE ...]          the middle and the worst of every part. "c-before-*.json" puts all of those together

Real are this PC's ears, the session, the planner, the model, the local voice and the page in the test Chrome. The sound goes straight into the ears at normal speed and
its last sample is the moment everything is counted from. The page itself writes down when it changed. No microphone, no loudspeaker. Nothing is sent: every question gets a no.
"""
from here import LAB, ROOT, SCRATCH
import base64, functools, http.server, io, json, os, queue, re, shutil, statistics as st, sys, tempfile, threading, time, wave
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
RATE, TICK = 16000, 512
# what he says, the mail that is open then, and what the page has to look like afterwards (for a question: what the answer has to have in it)
ASK = [
 ("Open the settings.", -1, "S.view=='settings'"), ("Go to my drafts.", -1, "S.view=='drafts'"), ("Show me the orders.", -1, "S.view=='orders'"), ("Open the mail from Grace Hopper.", -1, "S.open==0"),
 ("Open the one about the meeting.", -1, "S.open==1"), ("Can you open the holiday photos?", -1, "S.open==3"),
 ("Archive this one.", 1, "S.archived"), ("Press check mail.", -1, "S.fresh==1"), ("Star this mail.", 0, "S.star"), ("Press the next song button.", -1, "S.next"), ("Turn on the dark look in the settings.", -1, "S.dark"), ("Scroll down.", -1, "scrollY>100"),
 ("Set the quantity to five.", -1, "S.qty==5"), ("Put Ada Lovelace in as the customer.", -1, "S.who=='Ada Lovelace'"), ("Set the priority to high.", -1, "S.pri=='High'"), ("Check the gift wrap box.", -1, "S.gift"),
 ("Write fragile in the notes.", -1, "/^fragile/i.test(S.notes)"), ("Make it three lamps for Maya, and it is urgent.", -1, "S.qty==3&&/maya/i.test(S.who)&&/High|Urgent/.test(S.pri)"), ("Search for the invoice.", -1, "/invoice/i.test(S.find)"),
 ("What is the total of this invoice?", 0, "412"), ("Who wrote about the standing mats?", -1, "priya"), ("How many mails are unread?", -1, "two|2"), ("When does Theo want to meet?", 1, "thursday"), ("What does Priya need?", 2, "mats"),
 ("Press play.", -1, "S.play"), ("Play the next song.", -1, "S.next"), ("Start the music on this page.", -1, "S.play||S.next"),
 ("Reply that I will be there at three.", 1, "/three|3/.test(S.text)"), ("Write a short reply that says thank you.", 3, "/thank/i.test(S.text)"), ("The third one is my favourite too, write her that.", 3, "/third|favou?rite/i.test(S.text)")]
PARTS = [("heard", "end of the sentence heard, words written"), ("ready", "until the planner has it"), ("read", "window read, question put"), ("word", "the model's first word"), ("step", "first step written out"),
         ("sure", "waiting for certain that he is done"), ("begun", "from step to doing it"), ("done", "doing it"), ("seen", "until it shows"), ("all", "ALL: last word to the first thing he sees")]


def table(files):
    for f in files:
        some = sorted(Path(f).parent.glob(Path(f).name)); runs = [json.loads(p.read_text("utf-8")) for p in some]; rows = [r for run in runs for r in run["rows"]]
        if len(runs) > 1: print(f"\n==== {f}: {len(runs)} runs, processor at {min(r['cpu'] for r in runs):.0f} to {max(r['cpu'] for r in runs):.0f} percent")
        for way, some in (("with the model", [r for r in rows if r["calls"]]), ("without it", [r for r in rows if not r["calls"]])):
            if not some: continue
            print(f"\n{Path(f).stem.replace('*', '')}: {len(some)} requests {way}, {sum(r['ok'] for r in some)} right, {sum(r['calls'] for r in some)} questions to the model, {sum(r['lost'] for r in some)} of them given up")
            for key, name in PARTS:
                v = [r[key] for r in some if r.get(key) is not None]
                if v: print(f"  {name:45} middle {st.median(v):5.0f}   worst {max(v):5.0f} ms   ({len(v)})")


def main():
    args = [a for a in sys.argv[1:] if a != "-v"]
    if args[0] == "table": return table(args[1:])
    kind, args = args[0], args[1:]; opts = dict(a.split("=", 1) for a in args if "=" in a and not a.startswith("http")); args = [a for a in args if "=" not in a or a.startswith("http")]
    mind = f'use = "{kind}"\n'
    if kind == "local": mind += f'model = "{args.pop(0)}"\naddress = "{args.pop(0)}"\n' + (f'effort = "{opts["effort"]}"\n' if "effort" in opts else "")
    out = Path(SCRATCH); out.mkdir(parents=True, exist_ok=True); home = Path(tempfile.mkdtemp(prefix="timeline-", dir=out))
    (home / "setup.toml").write_text(f'[brain]\n{mind}[voice]\nuse = "local"\n[addons]\nleave_out = ["agents"]\n', "utf-8"); os.environ["TERPPILOT_SETUP"] = str(home / "setup.toml")
    import numpy as np, psutil
    import app, lab_chrome as lc, pilot, page as pages_, sent, speech, steps
    from hands import Hands
    now, T = time.perf_counter, {}
    wall = time.time() - now()

    # ---- what is written down, and nothing changed by it
    def mark(name, first=True):
        if (name not in T or not first) and "result" not in T: T[name] = now()
    def before(cls, name, key):
        was = getattr(cls, name)
        def f(*a, **k): mark(key); return was(*a, **k)
        setattr(cls, name, f)
    before(app.Session, "takes_turn", "heard"); before(pilot.TerpPilot, "run", "run"); before(pilot.TerpPilot, "act", "act")
    spans = []
    def span(cls, name):
        was = getattr(cls, name)
        def f(*a, **k):
            t = now()
            try: return was(*a, **k)
            finally: spans.append((t, now(), name if cls is not pages_.Page else "page." + name, threading.current_thread().name[:12]))
        setattr(cls, name, f)
    import across, desktop, fresh, memory, servers, skills
    if "-v" in sys.argv:
        for cls, names in ((desktop.Desktop, "current describe at known"), (pilot.TerpPilot, "little pointed reflex"), (memory.Memory, "recall knows"), (across.Across, "beside more"), (servers.Servers, "fitting"), (skills.Skills, "guide"), (fresh.Fresh, "recent"), (pages_.Page, "read describe glance"),
                           (app.Session, "around moded turn_over"), (app.words, "settles")):
            for name in names.split():
                if hasattr(cls, name): span(cls, name)
    if "prof" in opts:
        import cProfile, pstats
        for cls, name in ((app.Session, "takes_turn"), (pilot.TerpPilot, "reflex"), (pilot.TerpPilot, "little"), (app.Session, "turn_over")):
            def wrapped(was, name):
                def f(*a, **k):
                    p = cProfile.Profile()
                    try: return p.runcall(was, *a, **k)
                    finally:
                        text = io.StringIO(); pstats.Stats(p, stream=text).sort_stats("cumulative").print_stats(34); print(f"\n#### {name}", text.getvalue()[:6500], flush=True)
                return f
            setattr(cls, name, wrapped(getattr(cls, name), name))
    add = steps.Steps.add
    def added(s, text):
        got = add(s, text)
        if got and "heard" in T: mark("step")
        return got
    steps.Steps.add = added
    over = app.Head.over
    def ended(h, text):
        r = over(h, text)
        if r and text: mark("sure", False)
        return r
    app.Head.over = ended

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)), directory=str(HERE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    h = Hands("timeline"); h.call("set_agent_cursor_enabled", enabled=False); pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{server.server_port}/timeline.html")
    box, wavs = [], queue.Queue()

    def push(**m):
        if m["t"] == "speak" and m.get("wav"):
            if next((x[1] for x in list(s.voice.saying) if x[0] == m["n"]), "") not in app.FILL: mark("say")          # "On it." is no answer
            wavs.put(m)
        elif m["t"] == "speak" and m.get("stop"):
            while not wavs.empty(): wavs.get()
        elif m["t"] == "result": T["result"] = now(); box.append(m)
        elif m["t"] in ("hold", "note", "failed"): box.append(m)
    app.Session.new_thinker = lambda s, setup=None: None; app.Session.search_brain = lambda s: None         # not needed here, and each would cost a question
    s = app.Session(push, only={pid}, logs=home / "data" / "calls"); s.desktop.front = hwnd; s.desktop.look = lambda: None
    if odd := [n for n, m in list(sys.modules.items()) if (f := getattr(m, "__file__", None)) and (HERE.parent / Path(f).name).is_file() and n == Path(f).stem and HERE.parent not in Path(f).resolve().parents]: sys.exit(f"not from this copy: {odd}")
    s.terppilot.services.update(pc=lambda *a: "", timer=lambda *a: "")         # nothing of this PC itself
    seen = {}; s.log = (lambda was: lambda kind, **f: (seen.setdefault(kind, []).append(f), was(kind, **f)))(s.log)

    def voice():                                # stands for the loudspeaker: says when each sentence was played
        while True:
            m = wavs.get()
            with wave.open(io.BytesIO(base64.b64decode(m["wav"]))) as f: long = f.getnframes() / f.getframerate()
            s.voice.spoke(m["n"], False); time.sleep(min(long, .4)); s.voice.spoke(m["n"], True)
    threading.Thread(target=voice, daemon=True).start()
    lines, rng = [], np.random.default_rng(3)

    def mic():
        start, i = now(), 0
        while True:
            a = np.zeros(TICK, np.float32)
            if lines:
                a[:len(lines[0][:TICK])] = lines[0][:TICK]; lines[0] = lines[0][TICK:]
                if not len(lines[0]): lines.pop(); T["quiet"] = now()
            s.ears.feed((np.clip(a + rng.normal(0, .001, TICK), -1, 1) * 32767).astype(np.int16).tobytes())
            i += 1; time.sleep(max(0, start + i * TICK / RATE - now()))
    clips = {}

    def record():
        engine = speech.Engine("Zira")
        for text, *_ in ASK:
            with wave.open(io.BytesIO(engine.wav(text))) as f: a, rate = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768, f.getframerate()
            a = np.interp(np.arange(0, len(a), rate / RATE), np.arange(len(a)), a).astype(np.float32); loud = np.where(np.abs(a) > .01)[0]; a = a[loud[0]:loud[-1]]
            clips[text] = a * (.08 / np.sqrt(np.mean(a[np.abs(a) > .01] ** 2)))
    r = threading.Thread(target=record); r.start(); r.join()            # Windows' voices belong to one thread
    tab = lc.Tab(next(p for p in lc.pages() if "timeline.html" in p["url"])["webSocketDebuggerUrl"]); rows = []
    only = [int(a) for a in args if a.isdigit()] or range(len(ASK)); psutil.cpu_percent()
    try:
        s.open("", None); threading.Thread(target=mic, daemon=True).start(); time.sleep(3)
        for rep in range(int(opts.get("times", 1))):
            for n in only:
                text, opened, want = ASK[n]; tab.js(f"reset({opened})"); time.sleep(2.2); s.recent, s.latest, s.outcome = [], None, None
                T.clear(); spans.clear(); box.clear(); seen.clear(); sent.BOOK.list.clear(); a = clips[text].copy(); lines.append(a)
                end = now() + 40
                while now() < end and "result" not in T:
                    if s.pending and not s.pending["done"].is_set() and s.pending.get("put"): T["card"] = T.get("card") or now(); s.answer(False, "click")
                    time.sleep(.01)
                time.sleep(.5); page = tab.js(f"[S,T.find(t=>t>{1000 * (wall + T.get('quiet', 0) - .2)})||0]") or [{}, 0]; r = next((m for m in box if m["t"] == "result"), {}); calls = [c for q in sent.BOOK.list for c in q.calls]
                ok = bool(re.search(want, r.get("text", ""), re.I) if want.islower() or want.isdigit() or "|" in want and "S." not in want else tab.js("!!(" + want + ")"))
                shown = page[1] / 1000 - wall if page[1] else None; q = T.get("quiet", 0); calls = [c for c in calls if "He has just begun" not in c.text]; good = [c for c in calls if not c.dropped] or calls; c = good[0] if good else None
                first = min((x for x in (shown, T.get("say") if not shown else None, T.get("card")) if x), default=T.get("result")); at = [q, T.get("heard")]
                row = dict(text=text, way=r.get("status"), ok=ok, say=r.get("text", "")[:120], calls=len(calls), lost=sum(c.dropped for c in calls), all=first and round(1000 * (first - q)), result=T.get("result") and round(1000 * (T["result"] - q)))
                ms = lambda b, a: round(1000 * (b - a)) if a and b else None
                row.update(heard=ms(T.get("heard"), q)); began = max(T.get("run") or 0, T.get("heard") or 0) or None        # a model at home begins before he has said it
                row.update(ready=ms(began, T.get("heard")))
                if c:
                    step = T.get("step") or c.end; go = max(step, T.get("sure") or 0); do = T.get("act") or go
                    row.update(read=ms(c.at, began), word=ms(c.first, c.at), step=ms(step, c.first), sure=ms(go, step), begun=ms(do, go), chars=len(c.text), out="".join(c.out)[:200])
                    if T.get("act"): row.update(done=ms(shown, do) if shown else None)
                    row["seen"] = ms(first, do) if not T.get("act") else None
                else: row.update(sure=ms(T.get("sure") or began, began), seen=ms(first, T.get("sure") or began))
                rows.append(row); print(f"{'ok ' if ok else 'BAD'} {text:50}", " ".join(f"{k} {row[k]}" for k, _ in PARTS if row.get(k) is not None), f"| {row['calls']} calls", "" if ok else f"| {row['way']} {row['say']!r} {row.get('out')!r}", flush=True)
                if "-v" in sys.argv: print("     ", row.get("out"), [k["text"] for k in seen.get("here", [])], [(k, v) for k, v in seen.items() if k in ("note", "repair")]); print("     ", *(f"{name} {1000 * (a - q):.0f}+{1000 * (b - a):.0f} {who}" for a, b, name, who in sorted(spans) if q - 1.5 < a < q + 4 and (b - a > .01)), sep="  ")
                end = now() + 8
                while now() < end and (s.active or s.voice.saying or s.jobs.qsize()): time.sleep(.05)
    finally:
        f = Path(opts.get("save") or out / f"timeline-{kind}-{int(time.time())}.json"); f.write_text(json.dumps(dict(cpu=psutil.cpu_percent(), rows=rows), indent=1), "utf-8")
        s.state = "over"; s.close(); h.close(); lc.stop(); shutil.rmtree(home, ignore_errors=True)
        table([f]) if rows else None; print("CPU", json.loads(f.read_text("utf-8"))["cpu"], "%", f); sys.stdout.flush(); os._exit(0)


main()

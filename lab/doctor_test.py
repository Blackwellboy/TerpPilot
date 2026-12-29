"""The health check's own reasoning: which of its lines to begin with, and what it makes of what Windows says. Nothing of this PC is looked at.

    python lab/doctor_test.py [first ...]
"""
import re, socket, sys, tempfile, threading, time, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import configure
import doctor as d
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def line(name, fix="", needed=True):
    return dict(name=name, ok=not fix, needed=needed, seen="", fix=fix)


def first():
    """The one thing to do."""
    sign, again = line("Signed in to Claude", "Click Sign in on TerpPilot's bar, as soon as it runs"), d.AGAIN + ". It offers to install it"
    check("nothing wrong: nothing to do, and how to start", d.first([line("Windows")]) is None and "start.cmd" in d.last_words([line("Windows")]))
    check("  advice alone is no reason to hold him up", d.first([line("Window", "x", needed=False)]) is None)
    one = d.first([line("Cua Driver", again), sign, line("Claude Code", d.AGAIN), line("Speech", d.AGAIN + ". It gets the speech models")])
    check("one repair that mends three is said once, and before the sign-in", one["name"] == "Cua Driver" and one["also"] == ["Claude Code", "Speech"], one)
    one = d.first([line("Cua Driver", again), sign, line(d.ROOTS[-1], "Start the program it belongs to")])
    check("a dead proxy comes before what cannot be fetched through it", one["name"] == d.ROOTS[-1], one)
    one = d.first([line("Speech", d.AGAIN + " -Gpu off. Then the processor does the hearing"), line("Cua Driver", again)])
    check("another way to run it is not the same repair", one["name"] == "Cua Driver" and not one["also"], one)
    text = d.last_words([line("Windows"), sign])
    check("only the sign-in: said so, how to start it, and nothing to check again", d.first([line("Windows"), sign])["fix"] == sign["fix"] and "All that is left" in text and "start.cmd" in text and "again" not in text and "start.cmd" not in d.last_words([sign], True), text)
    out = []; d.print = lambda text, **k: out.append(text); d.SHORT = False; d.rows.clear()
    try: d.show(dict(sign, seen="not yet")); d.show(line("Cua Driver", again)); d.show(line("Window", again, needed=False))
    finally: del d.print
    check("  in the list it is his turn and no fault; for a program it is needed and not there, as before", [x.split()[0] for x in out] == ["NEXT", "FIX", "NOTE"] and "start.cmd" not in out[0] and not d.rows[0]["ok"] and d.rows[0]["needed"], out)
    check("it runs: closed first, or the repair refuses", d.first([line("Cua Driver", again)], True)["fix"].startswith("Close TerpPilot") and not d.first([sign], True)["fix"].startswith("Close"))
    text = d.last_words([line("Cua Driver", again), sign, line("Claude Code", again)])
    check("the words at the end: what, how, and how many are left", "for: Cua Driver, Claude Code" in text and again in text and "1 more waits" in text, text)


def rows(do, *a):
    d.rows.clear(); do(*a)
    return d.rows[:]


class Swap:
    """Something else in the place of a name, for a moment."""
    def __init__(self, on, **to): self.on, self.to = on, to
    def __enter__(self): self.had = {k: getattr(self.on, k) for k in self.to}; [setattr(self.on, k, v) for k, v in self.to.items()]
    def __exit__(self, *a): [setattr(self.on, k, v) for k, v in self.had.items()]


def patience():
    """The local setup probe needs both the SDK read and the stream clock to allow a slow first answer."""
    import brain, httpx, openai
    from unittest.mock import patch
    local = dict(use="local", model="terppilot-qwen3-0.6b", address="http://127.0.0.1:11434/v1", effort="", sees=False, context=32768)
    clock = types.SimpleNamespace(perf_counter=lambda: now[0], monotonic=time.monotonic)
    now, limits = [1.], []
    def reply(request):
        limits.append((request.extensions["timeout"]["connect"], request.extensions["timeout"]["read"]))
        elapsed, word = next(answers)
        now[0] += elapsed
        chunk = '{"choices":[{"index":0,"delta":{"content":"' + word + '"},"finish_reason":"stop"}]}'
        return httpx.Response(200, text="data: " + chunk + "\n\ndata: [DONE]\n\n", headers={"Content-Type": "text/event-stream"})
    def offline(**options):
        return httpx.Client(transport=httpx.MockTransport(reply), **options)
    with (Swap(openai, DefaultHttpxClient=offline), Swap(configure, models=lambda *a: [local["model"]]),
          Swap(brain, time=clock), Swap(brain.busy, awake=lambda *a: None, let_go=lambda *a: None),
          Swap(brain.line, reaches=lambda *a, **k: True), patch.object(d, "SHORT", True, create=True),
          patch.object(d, "ARGS", types.SimpleNamespace(patience=720), create=True)):
        for seconds, delay, word, ok, why in ((720, 311, "MANGO", True, "first answer 311.0 s"),
                                               (720, 311, "wrong", False, "unexpected answer on turn 2"),
                                               (720, 721, "MANGO", False, "too long to answer"),
                                               (180, 1, "MANGO", True, "first answer 1.0 s")):
            limits.clear()
            answers = iter(((delay, "MANGO"), (1, word)))
            d.ARGS.patience = seconds
            result = rows(d.mind, "brain", local, False)[2]
            check(f"local health, {seconds} s budget, first {delay} s, second {word}",
                  result["ok"] == ok and why in result["seen"] and limits == [(5, max(300, seconds))] * (1 if delay > seconds else 2),
                  (result, limits))
        model = brain.make("brain", "normal", setup={"brain": local})
        try:
            check("ordinary local questions still have five minutes", model.most == model.client.timeout.read == 300)
        finally:
            model.close()


def unseen():
    """What a call or the start would trip over later."""
    d.SHORT = True
    room = lambda gb: Swap(d.shutil, disk_usage=lambda at: types.SimpleNamespace(free=gb * 2 ** 30))
    with room(.1): full = rows(d.disk)          # one line for each drive: his files may lie on another one than Windows
    with room(1): little = rows(d.disk)
    with room(50): some = rows(d.disk)
    check("a full disk stops it, little room is advice, plenty is not worth a line", full and len(full) == len(little) and all(x["needed"] and "0.1 GB" in x["seen"] for x in full) and not any(x["needed"] for x in little) and not some, (full, little, some))
    check("Claude Code from before it had a sign-in to ask for", [d.too_old(x) for x in ("2.1.40 (Claude Code)", "1.0.120 (Claude Code)", "2.1.41 (Claude Code)", "2.2.0", "3.0.1 (Claude Code)", "", "error: x", None)] == ["2.1.40", "1.0.120"] + [""] * 6)
    import accounts
    for said, want in ("2.0.30 (Claude Code)", ["Claude Code"]), ("2.1.358 (Claude Code)", ["Claude Code", "Signed in to Claude"]):
        with Swap(accounts, program=lambda who: "claude", state=lambda who: "out", billed=lambda: False), Swap(d.subprocess, run=lambda *a, said=said, **k: types.SimpleNamespace(stdout=said)):
            r = rows(d.signed_in, "claude")
        check(f"  {said}: {'not asked for a sign-in that it cannot do' if len(want) == 1 else 'asked as before'}", [x["name"] for x in r] == want and (len(want) > 1 or "claude update" in r[0]["fix"] and "2.0.30" in r[0]["seen"]), r)
    seen = []
    for how in "in", "out", "key", "unknown":
        with Swap(accounts, program=lambda who: "codex", state=lambda who, how=how: how): seen.append([(x["ok"], x["seen"]) for x in rows(d.signed_in, "chatgpt")][-1])
    check("  signed in, not yet, with a key that costs, and one that does not say", seen[:2] == [(True, ""), (False, "not yet")] and not seen[2][0] and "costs" in seen[2][1] and seen[3][0], seen)
    check("half a speech model is said in words, anything else as it is", all("only a part" in d.unheard(x) for x in ("RuntimeError(\"RuntimeError: Unable to open file 'model.bin' in model 'x'\")", "To enable repo look-ups and downloads online, pass 'local_files_only=False' as input.")) and d.unheard("CUDA out of memory") == "CUDA out of memory")
    check("muted, or turned down to nothing", [d.silent(*x) for x in ((.8, 1), (0, 0), (.004, 0), (.02, 0))] == ["it is muted"] + ["its volume is at zero"] * 2 + [""])
    check("the microphone's switches as each Windows calls them", "Let desktop apps" in d.allow_it(26100) and "Allow desktop apps" in d.allow_it(19045) and "Privacy, Microphone" in d.allow_it(19045))
    with socket.create_server(("127.0.0.1", 0)) as other:
        port = other.getsockname()[1]
        check("a port that another program has, and one that is free again", not d.is_free(port) and not d.ours(port))
    check("  now it is", d.is_free(port))
    cases = (("nothing in the way", [], None, "", [True]), ("the first key taken: which one it is now", [], None, "L", [True]), ("both keys taken: advice", [], None, "LJ", [False]),
             ("every port taken", [47615, 48615, 38615], None, "", [False, True]), ("the first port taken: it goes to another one", [47615], None, "", [True]), ("it runs: its own port and keys are no trouble", [48615], 48615, "LJ", [True]))
    for name, full, its, taken, want in cases:
        with Swap(d, is_free=lambda p: p not in full, ours=lambda p: p == its, is_taken=lambda k: k in taken):
            r = rows(d.running)
        check(name, [x["ok"] for x in r] == want and (taken != "L" or "Ctrl+Alt+J" in r[0]["seen"]) and (r[0]["name"] == "TerpPilot is running") == bool(its), r)
    import parts
    knocked = []; s = parts.read("none"); had = {k: d.os.environ.pop(k, None) for k in ("HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy")}
    def knock(at, wait): knocked.append(at); return types.SimpleNamespace(close=lambda: None)
    try:
        gone = []
        for around in "", "localhost,.anthropic.com,chatgpt.com": d.os.environ.update(HTTPS_PROXY="http://127.0.0.1:9", NO_PROXY=around); gone += [x["needed"] for x in rows(d.the_way, s)]
        check("a dead proxy that Claude Code goes around is only advice", gone == [True, False], gone)
        with Swap(d.socket, create_connection=knock):
            for way in "https://proxy.example", "http://proxy.example", "proxy.example:3128": d.os.environ["HTTPS_PROXY"] = way; rows(d.the_way, s)
    finally: [d.os.environ.pop(k, None) for k in had]; d.os.environ.update({k: v for k, v in had.items() if v})
    check("a proxy without a port: the usual one for its kind", [p for _, p in knocked] == [443, 80, 3128], knocked)
    ways = {k: d.os.environ.pop(k, None) for k in ("HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy")}
    def only(use, voice="none", **m): one = parts.read("none"); one["brain"] = one["thinker"] = dict(use=use, model="m", **m); one["voice"]["use"] = voice; return one
    try:
        d.os.environ["HTTPS_PROXY"] = "http://127.0.0.1:9"; gone = [[x["needed"] for x in rows(d.the_way, one)] for one in (only("chatgpt"), only("local", "chatgpt", address="http://127.0.0.1:1/v1"), only("api", key="K"), only("local", address="http://127.0.0.1:1/v1"))]
        d.os.environ["NO_PROXY"] = "chatgpt.com"; gone.append([x["needed"] for x in rows(d.the_way, only("chatgpt"))])
        check("a dead proxy stops ChatGPT too, also when it is only the voice, and a service with a key; nothing at home", gone == [[True], [True], [True], [], [False]], gone)
        del d.os.environ["HTTPS_PROXY"], d.os.environ["NO_PROXY"]; import contextlib, winreg; asked, web = [], d.urllib.request; here = hasattr(web, "getproxies_registry")
        if not here: web.getproxies_registry = dict          # only Windows' Python has it
        def shut(at, wait): asked.append(at[0]); raise OSError
        class Open(contextlib.nullcontext): Close = lambda self: None
        with Swap(winreg, OpenKey=lambda *a: Open(), QueryValueEx=lambda *a: ("http://pac.example/x.pac", 1)), Swap(d.urllib.request, getproxies_registry=dict), Swap(d.socket, create_connection=shut), Swap(parts, way_out=lambda *a: {}): r = rows(d.the_way, only("chatgpt"))
        check("  a script for the proxy: asked whether ChatGPT is reached, not Claude", asked == ["chatgpt.com"] and [x["needed"] for x in r] == [False] and "Claude" not in r[0]["fix"], (asked, r))
        if not here: del web.getproxies_registry
    finally: [d.os.environ.pop(k, None) for k in ways]; d.os.environ.update({k: v for k, v in ways.items() if v})
    def slowly(model, gb, share=None, at="http://127.0.0.1:11434/v1"):
        def ps(url, *a, **k):
            if share is None: raise OSError
            return dict(models=[dict(name=model + ":latest", size=100, size_vram=share)])
        with Swap(configure, card=lambda: gb, get=ps): return d.quicker(dict(use="local", model=model, address=at))
    big, small = configure.BEST[0][1], configure.BEST[1][1]
    texts = [slowly(*x) for x in (("other:70b", 24), ("other:70b", 24, 40), (big, 24, 100), ("terppilot-" + small.replace(":", "-"), 12, 100), (big, 12), (small, 0), ("other:14b", 8))]
    check("a slow model: first whether it is on the graphics card", all("100% GPU" in x and x.index("100% GPU") < x.index("install.cmd") for x in texts) and "Only 40%" in texts[1] and "close games" not in texts[2].lower() and "ollama" not in slowly("m", 24, at="http://127.0.0.1:8080/v1"), texts)
    check("  a smaller one only for him who has a bigger one than the guide names for his card", ["choose a smaller" in x for x in texts] == [True, True, False, False, True, False, False] and all("Claude or ChatGPT plan" in x for x in texts), texts)
    with Swap(configure, models=lambda *a: None):
        r = [rows(d.mind, "brain", dict(use="local", model="m", address=at), False)[0] for at in ("http://127.0.0.1:11434/v1", "http://127.0.0.1:1234/v1", "http://127.0.0.1:8080/v1", "http://tower:11434/v1")]
    check("no model server: how to start the one he has, and on which PC", [w in x["fix"] for w, x in zip(("type Ollama", "Open LM Studio", "Start the program that your model runs in.", "on that PC"), r)] == [True] * 4 and all(x["seen"] for x in r), r)
    import brain; d.ARGS = types.SimpleNamespace(patience=5); short = types.SimpleNamespace(ask=lambda text: dict(final="No idea", total=9), close=lambda: None); r = []
    for model, port in ("m", 11434), ("terppilot-m", 11434), ("m", 8080):
        with Swap(configure, models=lambda *a, model=model: [model]), Swap(brain, make=lambda *a, **k: short): r.append(rows(d.mind, "brain", dict(use="local", model=model, address=f"http://127.0.0.1:{port}/v1"), False)[2])
    check("it did not see the start of the question: Ollama gets a copy with room, one that has it gets another model", [w in x["fix"] for w, x in zip(("the same model again", "another model", "32,768 tokens"), r)] == [True] * 3 and not any(x["ok"] for x in r), r)
    def down(*a, **k): raise brain.Down("Ollama is busy with something else. Ask me again in a minute.")
    with Swap(configure, models=lambda *a: ["m"]), Swap(brain, make=down): r = rows(d.mind, "brain", dict(use="local", model="m", address="http://127.0.0.1:11434/v1"), False)[2]
    check("  what it says itself comes first", "busy" in r["seen"] and r["fix"].startswith("Do what it says there") and "lines above" not in r["fix"], r)
    slow = socket.create_server(("127.0.0.1", 0))
    def later(): c, _ = slow.accept(); c.recv(4000); time.sleep(3); c.sendall(b'HTTP/1.0 200 OK\r\n\r\n{"data": [{"id": "other"}]}'); c.close()
    threading.Thread(target=later, daemon=True).start()
    r = rows(d.mind, "brain", dict(use="local", model="m", address=f"http://127.0.0.1:{slow.getsockname()[1]}/v1"), False)
    check("a model server that is busy for three seconds is not called gone", [x["ok"] for x in r] == [True, False] and "other" in r[1]["fix"], r)
    app = (Path(d.HERE) / "app.py").read_text("utf-8")
    check("  the ports and keys are the ones that the app takes", re.search(r'or 47615\), \(48615, 38615\)', app) and '"L", "J", talk' in app)
    import hands, stage
    with tempfile.TemporaryDirectory() as home:
        gone = Path(home) / "cua-driver/bin/cua-driver.exe"
        with Swap(hands, DRIVER=gone): never = rows(d.hands)[0]; d.os.environ["TERPPILOT_HANDLESS"] = "1"; left = rows(d.hands)[0]; del d.os.environ["TERPPILOT_HANDLESS"]; gone.parent.mkdir(parents=True); taken = rows(d.hands)[0]
        check("he said no to Cua Driver at setup: it is advice, and setup can end with Ready", not left["ok"] and not left["needed"] and "left out" in left["seen"] and never["needed"], (left, never))
        import parts
        his = parts.read("none"); his["brain"].update(use="api", maker="openai", key="WORK_KEY", address="https://llm.acme.example:8443/v1")
        with Swap(parts, read=lambda *a, **k: his): said = d.clean("Brain: llm.acme.example cannot be reached. OpenRouter at https://openrouter.ai/api/v1 can")
        check("a company's own address is not in the report", "acme" not in said and "openrouter.ai" in said, said)
        check("Cua Driver's folder without it: somebody took it away, and nobody is told to switch protection off", "security software" not in never["fix"] and "security software" in taken["fix"] and "leave the protection on" in taken["fix"] and taken["fix"].startswith(d.AGAIN), (never, taken))
        edge = Path(home) / "Microsoft/Edge/Application/msedge.exe"; edge.parent.mkdir(parents=True)
        with Swap(stage, ELECTRON=Path(home) / "none"), Swap(d, os=types.SimpleNamespace(environ={"ProgramFiles": home})): neither = rows(d.window)[0]; edge.touch(); one = rows(d.window)[0]
        check("no window: advice while Edge can stand in, and needed without it", neither["needed"] and not one["needed"] and not one["ok"], (neither, one))
    d.SHORT = False


def together():
    """The slow ones wait side by side, and are read in the order they always had."""
    import parts
    slow, order, fell = .4, [], []
    def one(name, fix=""):
        def do(*a): order.append(name); time.sleep(slow); d.row(name + (f" {a[0]}" if a and isinstance(a[0], str) else ""), not fix, "", fix)
        return do
    names = ["Windows", "Python", "Settings", "hands", "sign chatgpt", "sign claude", "ears"]
    def run(brain="claude"):
        s = parts.read("none"); s["voice"]["use"] = "chatgpt"; s["brain"]["use"] = s["thinker"]["use"] = brain; out = []; d.rows.clear(); order.clear()
        with Swap(d, ARGS=types.SimpleNamespace(report=False, json=True, ask=False), OUT=sys.stdout, disk=lambda: None, packages=lambda: True, hands=one("hands"), signed_in=one("sign"), ears=one("ears"), window=lambda: None, running=lambda: False, its_parts=lambda s: None,
                  rights=lambda: None, the_way=lambda s: None, mind=lambda *a: order.append("mind"), microphone=lambda s: None, sound=lambda s: None), Swap(parts, now=lambda: s, told=lambda s: dict(brain="b", voice="v")), Swap(d.os, _exit=out.append), Swap(d, print=lambda *a, **k: None):
            t = time.perf_counter(); d.main(); return time.perf_counter() - t
    d.SHORT = True; d.ARGS = d.OUT = d.print = None; had = getattr(sys, "getwindowsversion", None); sys.getwindowsversion = lambda: types.SimpleNamespace(build=26100)
    try:
        took = run(); seen = [r["name"] for r in d.rows]
        check("four that wait: as long as one, and in the usual order", took < 3 * slow and [n for n in names if n in seen] == seen and len(seen) == 7, (took, seen))
        run("local"); check("  a model on this PC is asked before the ears take the card", order.index("mind") < order.index("ears"), order)
    finally:
        del d.print; sys.getwindowsversion = had
        if had is None: del sys.getwindowsversion
    there = d.beside(lambda: 1 / 0)
    try: there()
    except ZeroDivisionError: fell.append(1)
    check("  one that breaks says so, and is not taken for fine", fell == [1])


def hearing():
    """The speech probe gets just the language. No model, file or microphone is used."""
    from unittest.mock import patch
    import planes, tongue
    settings, calls = {}, []

    def load(use, device, other=False):
        calls.append((use, device, other, tongue.code))
        return types.SimpleNamespace(model=types.SimpleNamespace(device="cpu"))

    def probe(args, **kw):
        out = []
        fake = dict(ears=types.SimpleNamespace(load=load), os=types.SimpleNamespace(_exit=lambda n: None))
        with patch.dict(sys.modules, fake), patch.object(sys, "path", sys.path[:]), patch.object(sys, "argv", ["-c", *args[4:]]):
            exec(args[3], dict(print=lambda value, **kw: out.append(value)))
        return types.SimpleNamespace(returncode=0, stdout=out[-1])

    setup = dict(ears=dict(use="auto", device="cpu"), voice=dict(use="local"))
    with patch.object(planes, "settings", lambda: settings), patch.object(d, "SHORT", True, create=True):
        for language, other, code in (("zh", True, "zh"), ("any", True, "en"), ("en", False, "en"), ("unknown", False, "en")):
            settings["language"] = language
            calls.clear()
            with patch.object(tongue, "code", "en"), patch.object(tongue, "pick", "en"), patch.object(d.subprocess, "run", probe):
                got = rows(d.ears, setup)
            check(f"{language}: the speech check loads the same model as a call", calls == [("auto", "cpu", other, code)] and got[0]["ok"], (calls, got))
        settings["language"] = "zh"
        failure = types.SimpleNamespace(returncode=1, stderr="Traceback\nRuntimeError: the speech model for other languages is not on this PC")
        with patch.object(d.subprocess, "run", lambda *a, **k: failure):
            got = rows(d.ears, setup)[0]
            check("missing Chinese speech model: give the multilingual install command", not got["ok"] and got["needed"] and "--languages" in got["fix"], got)
            failure.stderr = "Traceback\nRuntimeError: CUDA out of memory"
            got = rows(d.ears, setup)[0]
            check("another failure does not ask for a language pack", not got["ok"] and "--languages" not in got["fix"], got)


def leaves():
    """Every speech model that setup can bring is one that remove.cmd finds."""
    script = (Path(d.__file__).parent / "remove.ps1").read_text("utf-8-sig"); names = {n: "whisper-" + n.removeprefix("distil-") + "'" for n in configure.WEIGHT}
    check("remove.cmd knows every speech model that setup brings", len(names) > 5 and all(x in script for x in names.values()), [n for n, x in names.items() if x not in script])


if __name__ == "__main__":
    want = sys.argv[1:]
    for part in (first, unseen, patience, together, hearing, leaves):
        if not want or part.__name__ in want:
            part()
    print(f"\n{good} of {good + bad}")
    sys.exit(bool(bad))

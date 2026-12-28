"""tweaks.py: ads, tips, file endings and the old right-click menu of Windows, each shown first and each taken back.

    python lab/tweaks_test.py              no window and no model: his words through the real session, planner and undo
    python lab/tweaks_test.py claude       which step the real planner takes for eight ways to say it

Everything is written in a branch of its own in the registry. The real settings are read before and after, to see that they stayed as they were.
"""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, sys, tempfile, time, types, winreg
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import host, pilot, tweaks, undo
from tweaks import SET, Tweaks
HKCU, good, news = winreg.HKEY_CURRENT_USER, [], []
real = lambda: {i: tweaks.state(i) for i in SET}
HIS = real(); tweaks.BRANCH = MINE = f"Software\\TerpPilotLab\\tweaks-{os.getpid()}\\"; tweaks.tell_windows = lambda: news.append(1)
OUT = Path(tempfile.mkdtemp(prefix="tweaks-"))


def check(name, f):
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, why, "" if ok or why else f"| it said: {S.said[-1:]} asked: {S.asked[-1:]}"[:500], flush=True)


# ---- the branch ----------------------------------------------------------------
def tree(path=MINE.rstrip("\\")):
    """All of it, as an export has it: every key, value, kind."""
    try: key = winreg.OpenKey(HKCU, path)
    except OSError: return None
    with key:
        keys, vals, _ = winreg.QueryInfoKey(key)
        return dict(values=sorted((winreg.EnumValue(key, n) for n in range(vals)), key=str), keys={k: tree(f"{path}\\{k}") for k in sorted(winreg.EnumKey(key, n) for n in range(keys))})
def wipe(path=MINE.rstrip("\\")):
    try:
        with winreg.OpenKey(HKCU, path) as key: under = [winreg.EnumKey(key, n) for n in range(winreg.QueryInfoKey(key)[0])]
    except OSError: return
    for k in under: wipe(f"{path}\\{k}")
    winreg.DeleteKey(HKCU, path)
def write(path, name, value, kind=winreg.REG_DWORD):
    with winreg.CreateKey(HKCU, MINE + path) as key: winreg.SetValueEx(key, name, 0, kind, value)
def kind(v): return winreg.REG_SZ if isinstance(v, str) else winreg.REG_DWORD
def start(how="empty"):
    """empty: a new user. on, off: every value stands there. odd: neighbours that are not ours."""
    wipe(); winreg.CreateKey(HKCU, MINE + "Software\\Classes\\CLSID").Close()
    for s in SET.values():
        for row in s["rows"]:
            v = tweaks.aim(row, None, how == "on")
            if how in ("on", "off") and v is not None: write(row[0], row[1], v, kind(v))
            if how == "odd": write(row[0], "Not ours", 7); write(row[0], "Binary", b"\1\2", winreg.REG_BINARY)
    S.sys.kept.clear(); S.sys.file.unlink(True); S.terppilot.past.__init__()


# ---- the real session behind it --------------------------------------------------
class Script:
    lines, asked = [], 0
    def ask(s, prompt, on_text=None, picture=None):
        s.asked += 1; s.seen = prompt
        if not s.lines: raise RuntimeError("the model was needed")
        text = "\n".join(json.dumps(x) for x in s.lines.pop(0)) + "\n"; on_text(text); return text
    def drop(s): return False
class Session:
    push = log = staticmethod(lambda *a, **k: None); hands = None; state = "live"; hush = False; data = OUT; speak = staticmethod(lambda t: None)
    def __init__(s):
        s.desktop = types.SimpleNamespace(current=lambda: None, numbers={}, front=None, windows=lambda: [], describe=lambda w=None: "", allowed=lambda p: False, open=None, seen={}, rolling=lambda: False)
        s.yes, s.asked, s.said = True, [], []; s.terppilot = pilot.TerpPilot(None, Script(), s.approve, lambda k, **f: None); s.host = s.terppilot.host = host.Host(s); s.host.addons["tweaks"] = s.sys = Tweaks(s.host)
    def approve(s, what, item="", who="", many=()): s.asked.append((what, "\n".join(many) or item)); return s.yes() if callable(s.yes) else s.yes
    def go(s, text, *turns): s.terppilot.brain.lines = [list(t) for t in turns]; r = s.terppilot.run(text, None, 8, s.desktop); s.said.append(r["say"]); return r
S = Session(); go = S.go
now = lambda id: tweaks.side(id, tweaks.state(id))

if "claude" in sys.argv:
    import importlib, inspect; from brain import ClaudeBrain, DEFAULT
    prompt = pilot.SYSTEM + pilot.DESK + "".join("\n\n" + inspect.cleandoc(getattr(importlib.import_module(n), k).PROMPT) for n, k in host.ADDONS.items()) + "\n\nWhich step fits:\n" + "\n".join("- " + x for _, x in host.FITS)
    b = ClaudeBrain(DEFAULT, prompt); b.ask("Warm up. Reply with the word ok only.")
    for ask, id, to in (("Windows keeps showing me ads when I press the start button, make that stop", "start", 0), ("I can never see if a file is a png or a jpg, fix that in Windows", "endings", 1), ("Ich will das alte Rechtsklick-Menü zurück", "menu", 1),
                        ("Can you make the start button sit on the left like it used to?", "left", 1), ("Windows nervt mich ständig mit Tipps, mach das aus", "tips", 0), ("Undo what you did to the right-click menu last week", "menu", "back"),
                        ("Switch the PC to dark mode", None, 0), ("Give me some tips for writing a good resume", None, 0)):
        r = b.ask(f"Goal: {json.dumps(ask, ensure_ascii=False)}\n\nWindow: \"Notes\"\n[3] button \"New note\"\n[4] edit \"Note\""); mine = [x for x in (json.loads(l) for l in r["text"].splitlines() if l.strip().startswith("{")) if x["do"] == "tweak"]
        def right():
            if id is None or not mine: return id is None and not mine
            ids, other = Tweaks.find(mine[0].get("what", "")); way = mine[0].get("to", "off")
            return id in ids and (way == to if to == "back" else ((way == "on") != other) == bool(to))
        good.append(right()); print("ok  " if good[-1] else "BAD ", ask, "->", r["text"].strip().replace("\n", " ")[:200])
    b.close(); print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)

try:
    # ---- every one of them, there and back ------------------------------------
    def round_trip(how, to):
        bad = []
        for id, s in SET.items():
            start(how); was = tree(); before = now(id); n = len(S.asked)
            S.terppilot.past.begin(); out = S.sys.serve(dict(do="tweak", what=s["title"], to=to), None); want = int(to == "on")
            if now(id) != want: bad.append((id, "not set", out))
            if before == want and (tree() != was or len(S.asked) != n or "Nothing to change" not in out): bad.append((id, "asked or wrote for nothing", out))
            if before != want and (len(S.asked) != n + 1 or not all(x in S.asked[-1][1] for x in (undo.big(s["title"]), tweaks.word(id, before) + " now", "then " + tweaks.word(id, want)))): bad.append((id, "not shown", S.asked[-1:]))
            if before != want and (go("undo that")["status"] not in ("done", "answer") or "Put back" not in S.said[-1]): bad.append((id, "undo", S.said[-1]))
            if tree() != was: bad.append((id, "not as it was", was, tree()))
            if S.sys.kept or json.loads(S.sys.file.read_text() if S.sys.file.exists() else "{}"): bad.append((id, "still remembered", S.sys.kept))
        print("     ", bad[:2]) if bad else None; return not bad
    print(len(SET), "settings,", sum(len(s["rows"]) for s in SET.values()), "values")
    for how in ("empty", "on", "off", "odd"):
        for to in ("off", "on"): check(f"each {to}, then undo that; it began {how}: the branch is the same again, key for key", lambda: round_trip(how, to))

    # ---- in his words ---------------------------------------------------------
    def says(text, *ids, on=0, how="empty", from_=1):
        start(how); [tweaks.put(*r[:2], None if (v := tweaks.aim(r, None, from_)) is None else (v, kind(v)), 0) for i in ids for r in SET[i]["rows"]]; S.asked.clear(); r = go(text)
        return r["status"] == "done" and all(now(i) == on for i in ids) and len(S.asked) == 1 and S.asked[0][1].count("\n") + 1 == len(ids) and S.terppilot.brain.asked == 0
    for text, ids in {"Stop the ads in Start": "start account silent", "turn off ads in the start menu please": "start account silent", "I don't want ads in Windows anymore": tweaks.ADS, "No more tips": tweaks.TIPS, "No more tips.": tweaks.TIPS, "Okay, turn off the Windows tips": tweaks.TIPS,
                      "Make Windows stop nagging me": f"{tweaks.ADS} {tweaks.TIPS} news", "stop the tips on the lock screen": "lock", "Hide the task view button": "views", "Turn the search box on the taskbar off": "search", "disable the sticky keys popup": "sticky", "get rid of search highlights": "news"}.items():
        check(f"{text!r} turns off {len(ids.split())}, asking once", lambda: says(text, *ids.split()))
    for text, id in {"Show file endings": "endings", "Can you show me the file extensions again?": "endings", "the old right-click menu": "menu", "Give me the old right-click menu back": "menu", "bring back the classic context menu": "menu", "Show hidden files": "hidden",
                     "put the start button on the left": "left", "show seconds in the clock": "seconds", "make file explorer open on this PC": "this"}.items():
        check(f"{text!r}", lambda: says(text, id, on=1, from_=0))
    for text, id in {"Hide the file extensions": "endings", "I want the new right-click menu": "menu", "move the taskbar icons back to the middle": "left"}.items(): check(f"{text!r}", lambda: says(text, id, on=0))
    other = ["give me tips", "show me tips", "more tips", "stop", "no", "stop it", "don't hide the file endings", "how do I show file endings", "show me how to get the old right-click menu", "stop the music", "hide the start menu", "show me recent files in explorer", "open hidden files folder", "click the ads tab",
             "no more talking", "search for windows tips", "are there ads in start", "open file explorer", "show file endings and close chrome", "put the settings back", "reset windows settings", "right click the menu", "stop the ads", "show me the offers", "turn off notifications", "start menu",
             "hide tips", "turn off the tips", "no more tips on this page", "stop the ads in the start menu in chrome"]
    start(); check("other requests are left to others", lambda: (hits := [t for t in other if S.sys.quick(t, None)]) == [] or print("     ", hits))
    S.host.addons["hello"] = types.SimpleNamespace(teaching=True, quick=lambda *a: None); check("'no more tips' while TerpPilot gives its own first tips is about those", lambda: S.sys.quick("No more tips", None) == dict(do="hello", act="skip") and S.sys.quick("no more Windows tips", None)["do"] == "tweak"); del S.host.addons["hello"]
    t = time.perf_counter(); [S.sys.quick(x, None) for x in other * 20]; ms = (time.perf_counter() - t) * 1000 / len(other) / 20; print(f"      {ms:.3f} ms to look at a sentence"); check("under 2 ms", lambda: ms < 2)

    # ---- his yes --------------------------------------------------------------
    def refused():
        start(); was = tree(); S.yes = False; r = go("no more Windows tips"); S.yes = True
        return r["status"] != "done" and tree() == was and not S.sys.kept and S.asked[-1][0] == "Change 4 Windows settings"
    check("a no changes nothing", refused)
    def meanwhile():
        start(); S.yes = lambda: write(tweaks.MORE, "HideFileExt", 1) or True; r = go("show file endings"); S.yes = True
        return r["status"] != "done" and tweaks.look(tweaks.MORE, "HideFileExt") == (1, 4)
    check("changed while the question stood there: the yes was for something else", meanwhile)
    check("the menu says when it shows, on the card and after", lambda: (start(), go("the old right-click menu"))[1]["status"] == "done" and "after signing out" in S.asked[-1][1] and "signed out" in S.said[-1])
    check("already so: said, not asked, and undo that is not about it", lambda: (start("off"), S.asked.clear(), go("stop the ads in Start"))[2]["status"] == "done" and not S.asked and "Nothing to change" in S.said[-1] and "Put back" not in str(S.terppilot.past.done))

    # ---- what can go wrong ------------------------------------------------------
    def denied():
        start(); was, set_ = tree(), winreg.SetValueEx
        def no(key, name, *a):
            if name == "SubscribedContent-338387Enabled": raise PermissionError(5, "Access is denied")
            return set_(key, name, *a)
        winreg.SetValueEx = no
        try: r = go("no more Windows tips")
        finally: winreg.SetValueEx = set_
        ok = r["status"] == "done" and "did not let me change fun facts" in S.said[-1] and now("tips") == 0 and tweaks.look(tweaks.OFFERS, "RotatingLockScreenOverlayEnabled") is None and set(S.sys.kept) == {"tips", "welcome", "setup"}
        return ok and go("undo that") and tree() == was
    check("Windows refuses one of four: that one is whole again, said by name, and undo takes back the three", denied)
    def stuck():
        start(); go("show file endings"); delete = winreg.DeleteValue; winreg.DeleteValue = lambda *a: (_ for _ in ()).throw(PermissionError(5, "Access is denied"))
        try: go("undo that")
        finally: winreg.DeleteValue = delete
        return "did not take it" in S.said[-1] and "You said no" not in S.said[-1] and "endings" in S.sys.kept
    check("Windows refuses the way back: said as it is, and still remembered", stuck)
    def silent():
        start(); set_ = winreg.SetValueEx; winreg.SetValueEx = lambda *a: None
        try: r = go("show file endings")
        finally: winreg.SetValueEx = set_
        return r["status"] != "done" and not S.sys.kept
    check("written without an error, but it did not stay: never 'done'", silent)
    def odd():
        start(); write(tweaks.MENU + "{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\\InprocServer32", "", "C:" "\\other.dll", winreg.REG_SZ); write(tweaks.MORE, "HideFileExt", b"\1", winreg.REG_BINARY); was = tree()
        return all(go(t)["status"] != "done" for t in ("the new right-click menu", "show file endings")) and tree() == was
    check("something of another kind stands there: left alone", odd)
    check("one of four is of another kind: the others change, and he hears which one did not", lambda: (start(), write(tweaks.OFFERS, "SubscribedContent-310093Enabled", b"\1", winreg.REG_BINARY), go("no more Windows tips"))[2]["status"] == "done" and "The welcome page after updates: set in a way" in S.said[-1] and now("setup") == 0 and tweaks.look(tweaks.OFFERS, "SubscribedContent-310093Enabled") == (b"\1", 3))
    def full():
        start(); was, keep = tree(), tweaks.pc.keep; tweaks.pc.keep = lambda *a: (_ for _ in ()).throw(tweaks.Trouble("the disk is full"))
        try: r = go("show file endings")
        finally: tweaks.pc.keep = keep
        return r["status"] != "done" and tree() == was and not S.sys.kept
    check("a full disk: it cannot write down how it was, so it changes nothing", full)
    def his():
        start(); go("no more Windows tips"); write(tweaks.OFFERS, "SubscribedContent-310093Enabled", 1); go("undo that")
        return now("tips") == 1 and "you changed that since" in S.said[-1] and tweaks.look(tweaks.OFFERS, "SubscribedContent-310093Enabled") == (1, 4) and tweaks.look(tweaks.OFFERS, "SoftLandingEnabled") is None
    check("he changed one of them since: that one stays, the others go back", his)
    def bits():
        start(); write(r"Control Panel\Accessibility\StickyKeys", "Flags", "511", winreg.REG_SZ); go("turn off sticky keys popup")
        return tweaks.look(r"Control Panel\Accessibility\StickyKeys", "Flags") == ("507", 1)
    check("Sticky Keys itself stays on, only the question goes", bits)
    def ten():
        start(); build, Tweaks.build = Tweaks.build, staticmethod(lambda: 19045)
        try: r = go("the old right-click menu"); return r["status"] != "done" and "version of Windows" in str(r) and go("show file endings")["status"] == "done"
        finally: Tweaks.build = staticmethod(build)
    check("Windows 10 has no new menu to replace", ten)

    # ---- weeks later ------------------------------------------------------------
    def later():
        start("odd"); was = tree(); go("show file endings"); go("the old right-click menu"); go("hide the file endings"); go("show file endings"); S.terppilot.past.__init__(); S.sys = S.host.addons["tweaks"] = Tweaks(S.host)
        ok = go("what did you change in Windows")["status"] == "done" and "File endings such as .pdf: shown" in S.said[-1]; S.asked.clear()
        return ok and go("Put my Windows settings back")["status"] == "done" and len(S.asked) == 1 and "The right-click menu: old now, then new" in S.asked[0][1] and tree() == was and not S.sys.kept and "not changed anything" in go("put my windows settings back")["say"]
    check("after a restart: what was changed, and all of it back, key for key", later)
    def unknown_back():
        start(); go("show file endings"); S.asked.clear()
        try: S.sys.serve(dict(do="tweak", what="wallpaper", to="back"), None)
        except tweaks.Trouble: return not S.asked and now("endings") == 1
        return False
    check("an unknown setting to put back never means all of them", unknown_back)
    def broken():
        for text in ("", "[]", '{"menu": 3}', '{"menu": [[null, 3]], "gone": []}', '{"menu": [3, 4]}', "\0\0"):
            S.sys.file.write_text(text, "utf-8")
            if Tweaks(S.host).kept: return print("     ", text)
        return True
    check("a damaged file does not keep it from starting", broken)

    def held():
        start(); go("show file endings"); real_read = Path.read_text
        def no(p, *a, **k):
            if p.name == "windows.json": raise PermissionError(13, "in use")
            return real_read(p, *a, **k)
        Path.read_text = no
        try: S.sys = S.host.addons["tweaks"] = Tweaks(S.host); r = go("show hidden files"); same = now("hidden") == 0 and "windows.json" in str(r)
        finally: Path.read_text = real_read
        return same and go("show hidden files")["status"] == "done" and set(S.sys.kept) == set(json.loads(S.sys.file.read_text())) == {"endings", "hidden"}
    check("another program holds the file at the start: nothing is written over, and later both are known", held)

    # ---- the planner --------------------------------------------------------------
    step = lambda **a: dict(a, do="tweak"); end = dict(do="done", say="ok")
    check("the planner's step goes the same way, with its question", lambda: (start(), S.asked.clear(), go("ich will die alte Ansicht", [step(what="old right-click menu", to="on"), end]))[2]["status"] == "done" and "signed out" in S.said[-1] and now("menu") == 1 and len(S.asked) == 1)
    check("a name that is not there: it gets the list, then does it", lambda: (start(), go("get windows out of my face", [step(what="pop-ups", to="off")], [step(what="notifications with suggestions from Windows", to="off"), end]))[1]["status"] == "done" and "Sticky Keys" in S.terppilot.brain.seen and now("toasts") == 0)
    check("two steps at once: he hears both, and how to undo it once", lambda: (start(), go("both", [step(what="file endings", to="on"), step(what="old right-click menu", to="on"), end]))[1]["status"] == "done" and "shown now" in S.said[-1] and "signed out" in S.said[-1] and S.said[-1].count("undo that") == 1 and go("undo that") and now("endings") == now("menu") == 0)
    check("two in one name: both on one card", lambda: (start(), S.asked.clear(), go("both", [step(what="file endings and hidden files", to="on"), end]))[2]["status"] == "done" and now("endings") == now("hidden") == 1 and len(S.asked) == 1)
    check("capital And still joins two settings", lambda: Tweaks.find("File Extensions And Task View") == (["endings", "views"], False))
    check("an and inside a setting's name stays with it", lambda: Tweaks.find("file endings and fun facts and tips on the lock screen") == (["endings", "lock"], False))
    def long_name():
        start("off"); S.asked.clear()
        r = go("both", [step(what="file endings and fun facts and tips and tricks on the lock screen", to="on"), end])
        return (r["status"] == "done" and len(S.asked) == 1 and [line.split(":")[0] for line in S.asked[0][1].splitlines()] == [undo.big(SET[i]["title"]) for i in ("endings", "lock")]
                and now("endings") == now("lock") == 1 and now("tips") == 0 and set(S.sys.kept) == {"endings", "lock"})
    check("the whole lock screen name and file endings, only those two on the card and changed", long_name)
    check("a long name can come first and leave the next names intact", lambda: Tweaks.find("Fun Facts And Tips And Tricks on the lock screen And Hidden Files And Folders, Task View") == (["lock", "hidden", "views"], False))
    check("a title containing and still means exactly that setting in a list", lambda: Tweaks.find("file endings and Windows tips and suggestions") == (["endings", "tips"], False))
    check("one of two is not possible: he hears that, not only 'done'", lambda: (start(), go("both", [step(what="file endings", to="on"), step(what="widgets", to="off"), end], [dict(end, say="Not the widgets")]))[1]["say"] == "Not the widgets")
    check("the new menu, 'to new' as well: the new one", lambda: (start("on"), go("x", [step(what="new right-click menu", to="new"), end]))[1]["status"] == "done" and now("menu") == 0)
    check("every name on that list means just that one", lambda: all(Tweaks.find(s["title"]) == ([i], False) for i, s in SET.items()) and all(Tweaks.find(x) == (ids.split(), False) for x, ids in tweaks.SHORT.items()))
finally:
    wipe()
    try: winreg.DeleteKey(HKCU, "Software\\TerpPilotLab")
    except OSError: pass                    # another run is using it
    shutil.rmtree(OUT, True)
tweaks.BRANCH = ""; check("his own settings are as they were", lambda: real() == HIS)
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)

"""While he plays or streams: which program is a game, that nothing reaches it, short answers, its sound, and Windows' pop-ups.

    python lab/gaming_test.py                                            the rules, with a stand-in for the mixer, OBS' log and Do Not Disturb. No window
    TERPPILOT_LAB=gaming python lab/aside.py lab/gaming_test.py windows     the whole app beside a stand-in game that writes down everything that reaches it
His own OBS, pop-ups and volumes are never touched: the only sound changed is that of the stand-in, which plays silence.
"""
from here import LAB, ROOT, SCRATCH
import asyncio, json, os, shutil, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
PART = (sys.argv[1:] or ["rules"])[0]
HOME = Path(SCRATCH + "/gaming") / PART; shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
if PART == "windows": os.environ["TERPPILOT_SETUP"] = str(HOME / "setup.toml")          # before anything of the program is loaded
import gaming, pace, privacy
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:1200], flush=True)


def until(test, wait=3):
    end = time.perf_counter() + wait
    while not (ok := test()) and time.perf_counter() < end: time.sleep(.005)
    return ok


class Volume:
    """One program in the mixer."""
    def __init__(s, at=.8): s.at, s.old = at, []
    def GetMasterVolume(s): return s.at
    def SetMasterVolume(s, x, _): s.at = x; s.old.append(x)


def rules():
    # ---- what is a game
    gaming.known = lambda: {r"c:\odd place\quest.exe", r"c:\program files (x86)\roblox\versions\v1\robloxstudiobeta.exe", r"c:\program files\google\chrome\application\chrome.exe"}
    g = gaming.Games(HOME / "games.txt"); yes = lambda f: g.judge(f)
    games = [r"C:\Steam\steamapps\common\Some Game\bin\game.exe", r"C:\Riot Games\VALORANT\live\VALORANT.exe", r"C:\Program Files\Epic Games\Fortnite\FortniteGame\Binaries\Win64\F.exe", r"C:\XboxGames\Halo\Content\halo.exe",
             r"C:\Users\you\AppData\Local\Roblox\Versions\version-1\RobloxPlayerBeta.exe", r"C:\Odd Place\Quest.exe"]
    tools = [r"C:\Program Files (x86)\Roblox\Versions\v1\RobloxStudioBeta.exe", r"C:\Steam\steamapps\common\OBS Studio\bin\64bit\obs64.exe", r"C:\Steam\steamapps\common\wallpaper_engine\wallpaper64.exe", r"C:\Steam\steamapps\common\Blender\blender.exe",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Riot Games\Riot Client\RiotClientServices.exe", r"C:\Windows\System32\notepad.exe", r"C:\Program Files\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe", ""]
    check("games in the shops' folders and on Windows' own list", all(map(yes, games)), [f for f in games if not yes(f)])
    check("tools in the same places are none", not any(map(yes, tools)), [f for f in tools if yes(f)])
    deep = HOME / "indie/Bin/Win64"; deep.mkdir(parents=True); (HOME / "indie/EasyAntiCheat").mkdir()
    check("a game that brings an anti-cheat, wherever it is", yes(str(deep / "x.exe")) and not yes(str(HOME / "other/x.exe")))
    real, Path.is_dir = Path.is_dir, lambda p: str(p) == r"C:\Program Files (x86)\EasyAntiCheat"
    try: check("the anti-cheat's own folder does not make all of Program Files a game", not yes(r"C:\Program Files (x86)\Foo\foo.exe"))
    finally: Path.is_dir = real
    local = os.environ["LOCALAPPDATA"]; Path.is_dir = lambda p: str(p) in (local + r"\BattlEye", local + r"\Programs\Indie\BattlEye")
    try: check("nor what one leaves in the user's own folder every program there", not any(map(yes, (local + r"\slack\app-4\slack.exe", local + r"\Programs\Notion\Notion.exe", local + r"\Foo\foo.exe"))) and yes(local + r"\Programs\Indie\indie.exe"))
    finally: Path.is_dir = real
    (HOME / "games.txt").write_text("notepad.exe\nnot VALORANT.exe\n", "utf-8")
    check("his own word counts more, both ways", yes(r"C:\Windows\System32\notepad.exe") and not yes(games[1]) and yes(games[0]))

    # ---- how it talks
    for text, want in {"Yes, and it heals you for 40 health. It costs 300 gold. Buy it early.": "Yes, and it heals you for 40 health.", "No. It only works on Tuesdays in May. Ask me later.": "No. It only works on Tuesdays in May.",
                       "I found two Kims. Which one do you mean?": "I found two Kims. Which one do you mean?", "It is saved as a draft now. But it was not sent. Look later.": "It is saved as a draft now. But it was not sent.",
                       "Dr. Lee wrote about version 3.5 yesterday. More text.": "Dr. Lee wrote about version 3.5 yesterday.", "I deleted five files. They were in Downloads. Two could not be deleted. They are in use.": "I deleted five files. Two could not be deleted.", "It is sent. One photo is still missing.": "It is sent. One photo is still missing.", "Moved it. The folder is Work.": "Moved it. The folder is Work.", "Done": "Done", "": "", "Try the north gate first\nThen go east.": "Try the north gate first"}.items():
        check(f"said in a game: {want[:50]!r}", gaming.short(text) == want, gaming.short(text))
    import tongue; tongue.use("de"); de = gaming.short("Ich habe es gespeichert. Es liegt im Ordner. Es wurde aber nicht gesendet."), tongue.en("Das ist kein Spiel."); tongue.use("en"); check("in another language too", de == ("Ich habe es gespeichert. Es wurde aber nicht gesendet.", "this is not a game"), de)
    gaming.games = Fake(at=lambda h: "quest.exe" if h == 1 else "", told=False); knew = []
    s = Fake(desktop=Fake(front=1), voice=Fake(know=knew.append), log=print); long = "The boss is weak to fire. Bring five potions."
    check("in a game one sentence, and the voice has the rest for later", gaming.brief(s, long) == "The boss is weak to fire." and "Bring five potions." in knew[0], knew)
    s.desktop.front = 2; check("elsewhere all of it", gaming.brief(s, long) == long and len(knew) == 1)
    s.desktop.front = 1; gaming.wants["brief"] = False; check("switched off: all of it", gaming.brief(s, long) == long); gaming.wants["brief"] = True
    said = gaming.brief(s, "Take the north gate first. Bring five potions. But avoid the bridge. Then turn left.")
    check("a warning is said at once and the voice keeps the whole sentence it skipped", said == "Take the north gate first. But avoid the bridge." and knew[-1].endswith('"Bring five potions. Then turn left."'), (said, knew[-1]))
    check("the voice is told when he begins and when he stops, and not in between", (bool(gaming.tone(2)), gaming.tone(1), "not playing" in gaming.tone(2), gaming.tone(2)) == (False, gaming.TONE, True, ""))

    # ---- its sound
    v, other, notes, files = Volume(), Volume(.5), [], {11: r"C:\q\quest.exe", 12: r"C:\spotify.exe"}
    privacy.file, gaming.owner = lambda pid: files.get(pid, ""), lambda h: {1: 11, 2: 12}.get(h, 0); gaming.games.at = lambda h: files[11] if h == 1 else ""
    host = Fake(live=True, data=HOME, s=Fake(real=False), desktop=Fake(front=1), push=lambda **m: notes.append(m["text"]), log=lambda *a, **k: notes.append(str(k)), approve=lambda *a: False)
    mixer = Fake(apps=lambda: [(11, v), (12, other)]); G = gaming.Gaming(host, mixer)
    check("a test has no OBS and no pop-ups of his to change", G.obs is None); G.off.set(); G.wake.set(); G.thread.join(3)

    def begin(**more):
        G = gaming.Gaming(host, mixer, **more); time.sleep(.05); return G
    G = begin()
    def lower(): t = time.perf_counter(); G.sounding(True); until(lambda: abs(v.at - .32) < .001); return time.perf_counter() - t
    def back(): t = time.perf_counter(); G.sounding(False); until(lambda: abs(v.at - .8) < .001 and not G.old); return time.perf_counter() - t
    good, down = pace.within(.3, lambda: (lower(), back())[0]); fine, up = pace.within(.5, lambda: (lower(), back())[1])
    check(f"20 times down to 40 percent and back, at most {1000 * max(down):.0f} and {1000 * max(up):.0f} ms", good and fine and v.at == .8, (down, up))
    check("nothing else is turned down", not other.old)
    G.sounding(True); until(lambda: abs(v.at - .32) < .001); host.live = False; check("the call broke off in the middle of a word: back up", until(lambda: v.at == .8, 1)); host.live = True
    time.sleep(.3); check("and the next call does not begin with a quiet game", v.at == .8)
    G.sounding(True); until(lambda: abs(v.at - .32) < .001); host.desktop.front = 2; check("he goes to another window: back up", until(lambda: v.at == .8, 1)); host.desktop.front = 1; G.sounding(False)
    until(lambda: v.at == .8 and not G.low); G.sounding(True); until(lambda: abs(v.at - .32) < .001); time.sleep(.05); v.at = .6; G.sounding(False); time.sleep(.4); check("he moved the slider meanwhile: that stays", v.at == .6, v.at); v.at = .8
    gaming.wants["duck"] = False; G.sounding(True); time.sleep(.2); check("switched off: left as it is", v.at == .8); gaming.wants["duck"] = True; G.sounding(False)
    G.sounding(True); until(lambda: abs(v.at - .32) < .001); kept = json.dumps(G.old); G.close(); check("closed in the middle: back up", v.at == .8)
    v2, files[13] = Volume(.9), r"C:\z\other.exe"; mixer.apps = lambda: [(13, v2)]; gaming.owner = lambda h: {1: 11, 3: 13}.get(h, 0); gaming.games.at = lambda h: {1: files[11], 3: files[13]}.get(h, "")       # the first game was closed while it was quiet
    G = begin(); v.at, G.old = .32, json.loads(kept); host.desktop.front = 3; G.sounding(True); until(lambda: abs(v2.at - .36) < .001); G.sounding(False); ok = until(lambda: abs(v2.at - .9) < .001 and not G.low); mixer.apps = lambda: [(11, v), (13, v2)]; host.desktop.front = 1; G.next = 0; G.wake.set()
    check("closed while quiet, then another game: both are put right in the end", ok and until(lambda: v.at == .8 and not G.old), (v.at, v2.at, G.old)); G.close()
    v.at = .32; (HOME / "gaming.json").write_text(kept); G = begin(); check("after a crash the next start puts it right", until(lambda: v.at == .8, 1) and until(lambda: not G.old), v.at); G.close()
    check("and the note of it is gone from the disk", json.loads((HOME / "gaming.json").read_text()) == {})
    G = begin(); G.next, v.at, G.old = time.monotonic() + 60, .32, json.loads(kept); G.sounding(True); time.sleep(.6); low = v.at; G.sounding(False); time.sleep(.6)       # closed while quiet, and the voice talks just as it is open again
    check("closed while quiet and opened again while the voice talks: it gets back what he had, not the quiet one", abs(low - .32) < .001 and abs(v.at - .8) < .001 and not G.old, (low, v.at, G.old)); G.close()

    # ---- what a stream should not see
    import native
    calm = ["Untitled - Notepad", "Inbox Zero: a talk - YouTube", "outlook for 2027.pdf - Adobe Reader", "terppilot - Visual Studio Code", "Spotify Premium", "The weather outlook - BBC News", "gmail api docs - Google Search", "Quest", "OBS 31.0.2", "Discord", "Downloads", "Steam",
            "Settings", "Calculator", "Task Manager", "Photos", "inbox.py - lab", "Twitch - Stream Manager", "New Tab", "River bank walks"]
    titles, native.titles = native.titles, lambda: open_; privacy.names = Fake(shut=lambda h, url=None: h == 9 and "Bitwarden")
    def seen(*names):
        global open_; open_ = [(n + 100, 1, x) for n, x in enumerate(names)]; return gaming.bare()
    check("20 harmless windows: no word", len(calm) == 20 and seen(*calm) == [], [x for x in calm if seen(x)])
    mail = ["Inbox", "Inbox (3) - x@example.com - Gmail - Google Chrome", "(2) Inbox | x@example.com | Proton Mail", "Mail - Kim - Outlook", "Inbox - Mozilla Thunderbird", "Online Banking - Example"]
    check("mail and bank: one word, however many", all(seen(x) == ["your mail or bank"] for x in mail) and seen(*calm, *mail) == ["your mail or bank"], [x for x in mail if not seen(x)])
    globals()["open_"] = [(9, 1, "Bitwarden")]; check("and an app he wants left alone", gaming.bare() == ["a private app"]); native.titles = titles; privacy.names = privacy.Names(HOME / "private.txt")

    # ---- his stream
    logs = HOME / "logs"; logs.mkdir(); log = logs / "2026-01-01 10-00-00.txt"; running = [True]; real_runs = gaming.Obs.runs; gaming.Obs.runs = lambda o: running[0]; gaming.bare = lambda: ["your mail or bank"]
    START, STOP = "10:00:01.000: ==== Streaming Start ===============================================\n", "11:00:01.000: ==== Streaming Stop ================================================\n"
    class Bell:                                 # Do Not Disturb
        now, broken, puts = gaming.Quiet.OFF, False, []; OFF, ON = gaming.Quiet.OFF, gaming.Quiet.ON
        def get(s): return Bell.now
        def put(s, x):
            if Bell.broken: raise OSError("Windows did not take it")
            Bell.now = x; Bell.puts.append(x)
    write = lambda text: open(log, "a", encoding="utf-8").write(text)
    write("OBS 31\nmentions Streaming Start in passing\n"); notes.clear(); O = gaming.Obs(logs); G = begin(quiet=Bell, obs=O); G.off.set(); G.wake.set(); G.thread.join(3); tick = lambda: (setattr(G, "next", 0), G.turn())
    tick(); check("OBS is open but not live: nothing", Bell.puts == [] and not notes, notes)
    went, care = [], []; G.host.onair, G.host.obs = Fake(began=lambda: went.append(1)), Fake(look_after=care.append)
    write(START[:22]); tick(); write(START[22:]); tick(); check("live: pop-ups off, said once, and what is open is named by kind", Bell.now == Bell.ON and len(notes) == 1 and "mail" in notes[0], notes)
    tick(); tick(); check("only once", len(notes) == 1 and len(Bell.puts) == 1); check("and the add-on for his stream is told, once", went == [1], went); check("and who looks after it, each time", care == [False] + [True] * 3, care)
    gaming.wants["health"] = False; tick(); check("switched off: nobody looks", care[-1] is False); gaming.wants["health"] = True
    write("more\n" + STOP); tick(); check("the stream ends: back on", Bell.now == Bell.OFF and "back on" in notes[-1] and not G.old, (Bell.now, notes))
    Bell.now = Bell.ON; Bell.puts.clear(); write(START); tick(); write(STOP); tick(); check("quiet before already: that is his, and it stays", Bell.now == Bell.ON and not Bell.puts); Bell.now = Bell.OFF
    write(START); tick(); Bell.now = Bell.OFF; tick(); tick(); check("he turns it off himself while live: not turned on again", Bell.now == Bell.OFF); write(STOP); tick()
    write(START); tick(); running[0] = False; tick(); check("OBS crashes: back on", Bell.now == Bell.OFF and not G.old); running[0] = True; write(STOP); tick()
    write(START); tick(); G2 = begin(quiet=Bell, obs=gaming.Obs(logs)); time.sleep(.2); check("restarted while live: still quiet, and it knows what was before", Bell.now == Bell.ON and G2.old.get("quiet") == Bell.OFF, G2.old)
    write(STOP); G2.next = 0; G2.wake.set(); check("and back on at the end", until(lambda: Bell.now == Bell.OFF)); G2.close(); G.old = {}; tick()
    O.dead = None; asked = []; real_file, privacy.file = privacy.file, lambda pid: r"C:\x\obs64.exe" if pid == 7 else ""; import system; procs, system.procs = system.procs, lambda: asked.append(1) or listed; listed = [(4, "x.exe", 0, 0, 0)]
    crashed = [real_runs(O) for _ in range(5)]; O.log, listed = "a new log", [(7, "obs64.exe", 0, 0, 0)]; check("a stream that ended with a crash is asked about once, a new start of OBS again", crashed == [False] * 5 and len(asked) == 1 and real_runs(O) and real_runs(O) and len(asked) == 2, (crashed, asked))
    system.procs, privacy.file, O.log, O.dead, O.pid = procs, real_file, None, None, 0; O.live(); tick()
    Bell.broken = True; write(START); tick(); check("Windows does not take it: it says so", "could not" in notes[-1], notes[-1]); Bell.broken = False; write(STOP); tick()
    gaming.wants["quiet"] = False; n = len(notes); write(START); tick(); check("switched off: nothing", Bell.now == Bell.OFF and len(notes) == n); gaming.wants["quiet"] = True; write(STOP); tick(); gaming.Obs.runs = real_runs

    # ---- what he says
    import reflex
    q = lambda t: G.quick(reflex.plain(t), Fake(at=dict(window_id=1))); there = lambda t: (q(t) or {}).get("game")
    check("this is a game, this is not a game", (there("This is a game"), there("that's a game"), there("This is not a game."), there("this isn't a game"), q("what is a game"), q("is this a good game")) == (True, True, False, False, None, None),
          [q(t) for t in ("This is a game", "that's a game", "This is not a game.", "this isn't a game")])
    check("the beginning of a sentence makes nothing a game", not any(map(q, ("This game", "that game.", "this is the game", "is this a game"))), [q(t) for t in ("This game", "that game.", "this is the game")])
    gaming.games = g = gaming.Games(HOME / "mine.txt"); files[11] = r"C:\q\quest.exe"; w = Fake(at=dict(window_id=1)); G.serve(q("this is a game"), w); check("then it is one at once", g.at(1) == files[11] and gaming.closed(1) == gaming.GAME)
    (HOME / "mine.txt").write_bytes("not münze.exe\nquest.exe\n".encode("utf-16")); g.say(1, True); check("a list saved by another editor is read, and nothing of it is lost", g.lines == ["not münze.exe", "quest.exe"] or sorted(g.his()) == ["not münze.exe", "quest.exe"], g.lines)
    r = G.serve(q("this is not a game"), w); check("taking that back needs a yes", g.at(1) and "leaving it alone" in r, r)
    host.approve = lambda *a: True; G.serve(q("this is not a game"), w); check("and with one it works in it again", not g.at(1) and not gaming.closed(1), g.lines)
    try: G.serve(dict(do="gaming", game=False), w); no = ""
    except Exception as e: no = str(e)
    check("a model cannot say it for him", "only the user" in no, no)
    files[11] = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    try: G.serve(q("this is a game"), w); no = ""
    except Exception as e: no = str(e)
    check("a browser cannot be made one", "more than games" in no, no)
    press = lambda t: bool(gaming.PRESS.fullmatch(reflex.plain(t)))
    check("what is about the game, and what is not", all(map(press, ("press start", "click play", "type gg", "hold W"))) and not any(map(press, ("type hi in Discord", "click subscribe on YouTube", "push my changes", "shoot Kim a message", "hold on", "hold that thought", "what does this item do", "press pause and tell me the time"))))

    import system                               # real keys reach whatever is in front, so here Windows itself is a stand-in
    pressed, real, front = [], system.u, [2]; system.u = Fake(GetForegroundWindow=lambda: front[0], keybd_event=lambda *a: pressed.append(a)); gaming.u, was_u = system.u, gaming.u; at, gaming.games.at = gaming.games.at, lambda h: "quest.exe" if h == 1 else ""
    system.System.press(0x5B, 0x11, 0x27); n = len(pressed); front[0] = 1
    try: system.System.press(0x5B, 0x11, 0x27); no = ""
    except Exception as e: no = str(e)
    import pilot, strokes; sent = []; hand = strokes.Real; strokes.Real = lambda: Fake(stroke=lambda *a: sent.append(a)); me = Fake(host=Fake(said="use my mouse"), find=lambda w, p: (p, None), going=None)
    late = Fake(check=lambda: None, hands=Fake(call=lambda *a, **k: sent.append(a) or dict(ok=True))); refused = []
    for go in (lambda: strokes.Strokes.drag(me, dict(points=[(1, 1), (2, 2)], real=True), Fake(at=dict(window_id=2)), ("x", "")), lambda: pilot.TerpPilot.keys_in_front(late, "ctrl+s", Fake(at=dict(window_id=2)))):
        me.meant, me.held = lambda *a: "x", lambda *a: ""
        try: go(); refused.append("")
        except Exception as e: refused.append(str(e))
    check("neither is his real mouse used, nor another window put in front for its keys", not sent and all("game is in front" in x for x in refused), (sent, refused)); gaming.u, strokes.Real = was_u, hand
    system.u, gaming.games.at = real, at; check("the few real keys are not pressed while a game is in front", n == 6 == len(pressed) and "press nothing" in no, (pressed, no))

    # ---- the switches
    import app
    s = app.Server(port=47799, logs=HOME / "data/calls"); check("all four are on at first", all(s.settings[k] is True for k in gaming.wants)); s.set(duck=False, games=False)
    check("a switch holds at once and after a restart", gaming.wants == dict(games=False, brief=True, duck=False, quiet=True, health=True) and app.Server(port=47799, logs=HOME / "data/calls").settings["duck"] is False)
    files[11] = r"C:\q\quest.exe"; gaming.games.say(1, True); check("guard off: the window is one like any other", gaming.closed(1) is None and gaming.games.at(1)); s.set(duck=True, games=True)
    import host as hosts
    check("no word of this in the planner's standing instructions", gaming.Gaming.PROMPT == "" and hosts.ADDONS["gaming"] == "Gaming")


# ---- the whole app beside a game ------------------------------------------------
class Model(BaseHTTPRequestHandler):
    """The planner and the thinker, as a model on this PC would be. It is stubborn: it tries to press in the game."""
    protocol_version, asked = "HTTP/1.1", []
    def log_message(self, *_): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "messages" not in body: return self.send_error(404)          # another kind of server is asked for first
        last = body["messages"][-1]["content"]
        text = last if isinstance(last, str) else " ".join(p.get("text", "") for p in last); picture = not isinstance(last, str) and any(p.get("type") != "text" for p in last)
        self.asked.append((text, picture))
        goal = text.split("\n")[0] if text.startswith("Goal:") else ""; again = "Steps that already ran" in text       # what came after a step does not repeat the goal
        if "Warm up" in text: say = '{"do":"look"}'
        elif again: say = '{"do":"fail","say":"I cannot play it."}'
        elif "win this for me" in goal: say = '{"do":"key","keys":"space"}'
        elif "win some more" in goal: say = '{"do":"type","text":"gg"}'
        elif "this item" in goal: say = '{"do":"think","needs":"window"}'
        elif goal: say = '{"do":"answer","say":"Four."}'
        else: say = "It is a sword that burns. It costs ninety gold. Sell the old one first."
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        for choices in ([dict(index=0, delta=dict(content=say), finish_reason=None)], [dict(index=0, delta={}, finish_reason="stop")]):
            self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=choices)).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")


def windows():
    model = ThreadingHTTPServer(("127.0.0.1", 0), Model); threading.Thread(target=model.serve_forever, daemon=True).start()
    (HOME / "setup.toml").write_text(f'[brain]\nuse="local"\nmodel="m"\naddress="http://127.0.0.1:{model.server_port}/v1"\nsees=true\n[voice]\nuse="none"\n[ears]\nuse="off"\n', "utf-8")
    import aiohttp, app, native, system
    from pilot import Private
    data = HOME / "data"; data.mkdir(); here = Path(sys.executable); log = {n: HOME / f"{n}.log" for n in ("game", "notes")}; stands = {}
    for n, exe in (("game", here.with_name("pythonw.exe")), ("notes", here)):
        log[n].touch(); stands[n] = subprocess.Popen([str(exe), str(ROOT / "lab/game_stand.py"), n, str(log[n])], creationflags=0x08000000)
    find = lambda title: next((h for h, _, t in native.titles() if t == title), None)
    until(lambda: find("Stand-in Quest") and find("Practice notes"), 20); game, notes = find("Stand-in Quest"), find("Practice notes")
    pids = {n: gaming.owner(h) for n, h in (("game", game), ("notes", notes))}; reached = lambda n="game": log[n].read_text().split("\n")[:-1]

    def ready(server):
        try:
            s = server.session; s.desktop.only = set(pids.values()); s.desktop.front = game; said = []; s.voice.say = said.append
            check("the whole app came up with this part", "gaming" in s.host.addons and not s.host.failed, s.host.failed); check("and without his OBS", s.host.gaming.obs is None)
            # control: with nothing known about the game, presses do reach it, and this test sees them
            at = dict(pid=pids["game"], window_id=game); s.hands.call("press_key", **at, key="space"); check("control: before it is known as a game a key reaches it", until(lambda: "0x100 32" in reached()), reached())
            r = s.errand("this is a game", 20); check("he says that it is one", "is a game now" in r["say"], r); n = len(reached())
            tries = {t: s.hands.call(t, **at, **a) for t, a in (("press_key", dict(key="space")), ("hotkey", dict(keys=["ctrl", "a"])), ("type_text", dict(text="gg")), ("scroll", dict(direction="down", amount=1, by="page")), ("get_window_state", dict(include_screenshot=False)))}
            check("the driver refuses all of it", not any(r["ok"] for r in tries.values()), tries)
            try: s.desktop.known(game).read(); no = ""
            except Private as e: no = str(e)
            check("its controls are not read, and the reason is there", gaming.GAME in no, no); check("its names are not collected for the ears", __import__("page").labels(game) == [])
            asked = len(Model.asked); ms = []
            for text in ("press space", "click play", "scroll down", "type gg", "copy this"):
                t = time.perf_counter(); r = s.errand(text, 20); ms.append(1000 * (time.perf_counter() - t)); check(f"{text!r} is turned down", r["status"] == "declined" and r["say"] == gaming.NO, r)
            check(f"at once and without a model ({max(ms):.0f} ms at most)", len(Model.asked) == asked and max(ms) < 1000, (ms, Model.asked[asked:]))
            for text in ("win this for me please", "win some more of it please"):
                r = s.errand(text, 30); check(f"a model that insists gets nowhere: {text!r}", r["status"] == "fail", r)
            it, went = s.desktop.known(game), {}
            for step in (dict(do="pick", act="file", name="x"), dict(do="each", what="mail", act="click", name="Go"), dict(do="fill", window=1, text="x"), dict(do="web", act="find", text="x"), dict(do="drag", text="a", to="b"), dict(do="sketch", what="a line"), dict(do="page", text="x"),
                         dict(do="pc", act="keep_scrolling"), dict(do="pc", act="back"), dict(do="pc", act="reload")):
                s.terppilot.halted = False
                try: s.terppilot.serve(step, it); went[json.dumps(step)] = "ran"
                except Exception as e: went[json.dumps(step)] = str(e)[:90]
            check("no step of an add-on works in it either", "ran" not in went.values(), went)
            check("the names under the pointer are not asked for", __import__("teach").Watch.under(None, 5, 5, game) is None)
            check("NOTHING REACHED THE GAME", len(reached()) == n, reached()[n:])
            check("the planner is told why, and nothing of the game's title is lost", any("it is a game" in t for t, _ in Model.asked) and any("Stand-in Quest" in t for t, _ in Model.asked))
            asked = len(Model.asked); said.clear(); r = s.errand("what does this item do", 30)
            check("a question about what it shows: from a picture", any(p for _, p in Model.asked[asked:]) and "in the middle of a game" in Model.asked[-1][0], Model.asked[asked:])
            check("one sentence is said, all of it is on the bar", until(lambda: said[-1:] == ["It is a sword that burns."]) and "ninety gold" in r["say"], (said, r)); check("the picture is all it took", len(reached()) == n, reached()[n:])

            # the window beside it
            w = s.desktop.known(notes).read(); box = next(i for i, e in w.rows.items() if e["role"] == "Edit"); s.terppilot.halted = False
            s.terppilot.act(dict(do="set", id=box, value="hello there"), w); check("another window works as usual", "hello there" in s.desktop.known(notes).read().text and len(reached()) == n)

            # its sound: the bar's own message, the add-on, and Windows' mixer
            volume = lambda: next((v.GetMasterVolume() for pid, v in system.Sound().apps() if pid == pids["game"]), None)
            if not until(lambda: volume() is not None, 5): print("     no sound device here, so the mixer was not tried")
            else:
                was = volume(); s.state = "live"
                async def talk():
                    async with aiohttp.ClientSession() as web, web.ws_connect(f"http://127.0.0.1:{server.port}/live?k={server.key}", headers=dict(Origin=f"http://127.0.0.1:{server.port}")) as ws:
                        out = []
                        for do, want in (("sound on", .4 * was), ("sound off", was)) * 3:
                            t = time.perf_counter(); await ws.send_json(dict(t=do))
                            ok = await asyncio.get_running_loop().run_in_executor(None, until, lambda: abs(volume() - want) < .01, 2); out.append((do, ok, round(1000 * (time.perf_counter() - t))))
                        return out
                out = asyncio.run(talk()); s.state = "idle"; check(f"down while it talks and back, in Windows' own mixer: {[x[2] for x in out]} ms", all(ok for _, ok, _ in out) and max(ms for *_, ms in out) < 500, out); check("exactly as loud as before", abs(volume() - was) < .001, (was, volume()))
            server.set(games=False); s.errand("press space", 30); s.hands.call("press_key", **at, key="space"); check("switched off: keys reach it again", until(lambda: len(reached()) > n), reached()[n:]); server.set(games=True)
            check("guarded while it runs", gaming.closed(game) == gaming.GAME); stands["game"].kill(); t = time.perf_counter(); check("and over when it is closed", until(lambda: not gaming.closed(game), 6)); print(f"     after {time.perf_counter() - t:.1f} s")
        except Exception:
            import traceback; traceback.print_exc(); check("no surprise", False)
        finally:
            [p.kill() for p in stands.values()]; server.closed.set()
    server = app.Server(port=47700 + sum(map(ord, os.environ.get("TERPPILOT_LAB", ""))) % 80, logs=data / "calls"); app.os._exit = lambda code: None
    try: app.main(server, data, ("--test",), ready)
    finally: [p.kill() for p in stands.values()]


dict(rules=rules, windows=windows)[PART]()
print(f"{good}/{good + bad}", flush=True); sys.exit(bool(bad))

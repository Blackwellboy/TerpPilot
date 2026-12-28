"""tunes.py: "play some jazz" starts it behind the window he works in.

    python lab/tunes_test.py plain                              the words and the way through the app, no window
    TERPPILOT_LAB=tunes python lab/aside.py lab/tunes_test.py      the same, then practice players in the separate test browser, covered by a practice window

The pages are tunes_site.py: nothing is searched or played for real, the browser is muted, and his own player is never asked to do anything. The pages write
down themselves what was started. There is no brain: whatever needs one counts as not done.
"""
from here import LAB, ROOT, SCRATCH
import json, statistics, subprocess, sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import host, native, page, pc, reflex, tunes
from pilot import TerpPilot
good, clock = [], time.perf_counter


def check(what, ok, more=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", what, more, flush=True); return ok


# ---- his words -----------------------------------------------------------------
PLAY = {"Play some jazz.": ("jazz", ""), "Can you play some jazz on YouTube please?": ("jazz", "youtube"), "play jazz": ("jazz", ""), "Play Taylor Swift on Spotify": ("taylor swift", "spotify"), "put on something calm": ("calm music", ""),
        "put some lo-fi on": ("lo fi", ""), "put on 90s hip hop music": ("90s hip hop music", ""), "play some music": ("", ""), "play music": ("", ""), "play some music on Spotify": ("", "spotify"), "play a song by Queen": ("queen", ""),
        "play songs by the Beatles": ("the beatles", ""), "Play Bohemian Rhapsody by Queen": ("bohemian rhapsody by queen", ""), "listen to christmas music": ("christmas music", ""), "play some drum and bass on YouTube Music": ("drum and bass", "youtube music"),
        "play some R&B": ("r&b", ""), "play some Drake": ("drake", ""), "throw on some jazz": ("jazz", ""), "play me some blues": ("blues", ""), "play a playlist for work": ("a playlist for work", ""), "play on Spotify some jazz": ("jazz", "spotify"), "play Hotel California on you tube": ("hotel california", "youtube"),
        "okay play some techno": ("techno", ""), "play some video game music": None, "play some game music": ("game music", ""), "play some lofi beats to study to": ("lofi beats to study to", ""),
        "play some jazz in the background": ("jazz", ""), "play something by Queen": ("queen", ""), "play some music by Simon and Garfunkel": ("simon and garfunkel", ""), "play Spotify": ("", "spotify"), "play the music": ("", ""), "play a random song": ("", "")}
LEFT = """play it back|play it|play that again|play this|play the recording from yesterday|play my last recording|play chess with me|play a game|play some chess|play some minecraft|play fortnite|let's play a game of cards|play the first video|play the second one|play the next one
play the next song|play the video about trains|play the trailer|play the latest episode|play the voice message from Maya|play dead|play along|play against me|play the file song.mp3|play it on Spotify|play|pause the music|put on the kettle|put it on my calendar|put on hold
put some milk on the list|play the clip and tell me what it says|play some jazz when I say go|play some jazz in ten minutes|play music until I fall asleep|stop playing music|don't play music|what is playing|play around with the colors|play the sound louder|put on a timer for 5 minutes
play by ear|play the podcast|listen to me|listen to this|listen to what I say|turn some lights on|put some shoes on|put on some coffee|put on some weight|put some text on the slide|open Spotify|search for jazz on YouTube|play some of it|play my playlist|play one of the videos on youtube|play the game on YouTube|play some jazz on
play some jazz and dim the screen|put on some jazz and lower the volume to 20|play some jazz on Apple Music|play some jazz on SoundCloud|play some Seinfeld on Netflix|play something on Netflix|play some music on the TV|play some jazz in the kitchen|play some jazz on repeat
play some golf with friends|blast some emails to the team|put on something for the kids to watch|start playing some slides|play some of the music from the wedding|play some music from the folder downloads|play some mp3s from downloads|play the song|play the playlist
play something else|play some music on this page|play the music here|play some jazz in the YouTube tab""".replace("\n", "|").split("|")


def words_alone():
    past = types.SimpleNamespace(last=7); H = types.SimpleNamespace(asked="", terppilot=types.SimpleNamespace(past=past)); add = tunes.Tunes(H)
    def quick(t): H.asked = t; return add.quick(reflex.plain(t), None)          # as host.py asks it
    for t, want in PLAY.items():
        r = quick(t); got = r and (r["what"], r.get("on", "")); check(f"{t!r}", got == want, "" if got == want else f"gives {got}")
    for t in LEFT:
        r = quick(t); check(f"left alone: {t!r}", r is None, r or "")
    check("half a sentence does not start anything", quick("play some jazz")["more"] is True)
    late = lambda t, ago: setattr(add, "last", types.SimpleNamespace(at=time.time() - ago, job=6)) or bool((quick(t) or {}).get("other"))
    check("something else, right after", all(late(t, 60) for t in ("something else", "Play something else.", "play another song", "a different one", "not this one", "I don't like this song")))
    check("an hour later only what is about songs", late("play something else", 3600) and late("another song", 3600) and not late("something else", 3600) and not late("a different one", 3600))
    past.last = 8; check("he asked for something else in between: not this one is about that", not late("not this one", 20) and not late("something else", 20) and late("play something else", 20) and late("another song", 20)); past.last = 7
    check("and nothing after a day", not late("play something else", 90000)); add.last = None; check("or without music", quick("something else") is None)
    t = clock(); [quick(x) for x in [*PLAY, *LEFT] * 5]; ms = 1000 * (clock() - t) / 5 / len([*PLAY, *LEFT]); check("in no time", ms < 1, f"{ms:.3f} ms each")
    m = [tunes.PLAYS.fullmatch(x) for x in ("Play Jazz Classics", "Jazz Classics abspielen", "Lire Jazz Classics", "Reproducir Jazz Classics")]; check("the buttons in other languages", all(x and (x["a"] or x["b"]) == "Jazz Classics" for x in m))
    tab = lambda name, label: bool(tunes.PLACES[name].tab.search(label))
    check("YouTube's own page is found, also while it counts his messages in front of its name", all(tab("youtube", x) for x in ("YouTube", "(3) YouTube", "(9+) YouTube", "One - YouTube", "(3) One - YouTube")) and not any(tab("youtube", x) for x in ("YouTube Music", "(3) YouTube Music", "How to use YouTube", "Top (5) YouTube")))
    check("a bare Play or a Playlist is none", not any(tunes.PLAYS.fullmatch(x) for x in ("Play", "Playlists", "Pause", "Add to Liked Songs")))


# ---- the players -----------------------------------------------------------------
class None_:                            # the brain that nobody may need
    asked = 0
    lines = []
    def ask(s, prompt, on_text=None, picture=None):
        s.asked += 1
        if not s.lines: raise RuntimeError("the model was needed")
        text = "\n".join(json.dumps(x) for x in s.lines.pop(0)) + "\n"; on_text(text); return text
    def drop(s): return False


def with_players():
    import lab_chrome as lc, tunes_site as site
    from desk import Desk
    from desktop import Desktop
    from hands import Hands
    real = subprocess.Popen                                     # as his Chrome is: it goes to sleep when it is covered
    class Popen(real):
        def __init__(s, a, *x, **k): super().__init__([y for y in a if "Occlusion" not in str(y)] + ["--enable-features=CalculateNativeWinOcclusion"] if isinstance(a, list) and "chrome" in str(a[0]) else a, *x, **k)
    visit, there, slow = page.Page.visit, [0], [0]
    def go_there(s, url, *a): visit(s, url.replace("https://", site.AT + "//"), *a); there[0] = clock() - slow[0]
    page.Page.visit = go_there; tunes.host = lambda url: (url.rpartition("//")[2].partition("/")[0]).removeprefix("www."); tunes.tail = lambda url, was=tunes.tail: was(url).rpartition("//")[2]
    if "raw" in sys.argv: tunes.Tunes.songs = lambda s, p, n: [r for r in [reflex.nth(0, p.steady().body, p.url)] if r]           # failure control: the first result as it was picked before
    up = []; lift = tunes.Spot.raised; tunes.Spot.raised = lambda s, p: up.append(1) or lift(s, p)
    if "dark" in sys.argv: import contextlib; native.lit = contextlib.nullcontext                                               # failure control: a covered browser left asleep
    h = Hands("tunestest"); h.call("set_agent_cursor_enabled", enabled=False); lc.subprocess.Popen = Popen; p, hwnd = lc.start(h, site.AT + "work"); lc.subprocess.Popen = real; D = Desk("tunes")
    # has: on a PC with Spotify the test would start his own
    d = Desktop(h, only={p.pid, D.pid}); d.watching = False; d.has = lambda name: False; time.sleep(1); work = next(x["window_id"] for x in d.windows() if x["pid"] == D.pid); say, yes, old, socks = [], [True], {}, {}

    def top():                          # a hidden desktop has no window in front as Windows counts it, so: the one that lies over the others
        out = []; native.u.EnumWindows(native.PROC(lambda h, _: out.append(h) or True if native.kind(h) != "TaskListThumbnailWnd" and h in (work, hwnd, app[0]) and not page.u.IsIconic(native.w.HWND(h)) else True), 0); return out[0] if out else None
    native.u.GetForegroundWindow = top; last, app = {}, [None]

    def js(t, x):
        if t["id"] not in socks: socks[t["id"]] = lc.Tab(t["webSocketDebuggerUrl"])
        return socks[t["id"]].js(x)
    def heard():                        # what plays, by what the pages know themselves
        out = []
        for t in lc.pages():
            if "127.0.0.1" in t["url"] and js(t, "typeof did!='undefined'&&!A.paused"): out.append((t["url"], js(t, "did[did.length-1]"), js(t, "did.join()")))
        return out
    def playing():                      # stands in for Windows: his real player is not asked
        now = heard(); last.update(title=now[0][1]) if now else None
        return dict(title=now[0][1], by="Lab", playing=True) if now else dict(old) if old else dict(last, by="Lab", playing=False) if last else {}
    def media(act):
        did.append(act)
        if old and old["playing"] == (act == "pause"): old["playing"] = act == "play"; return
        for t in lc.pages(): js(t, f"typeof A!='undefined'&&did[did.length-1]=={json.dumps(last.get('title'))}&&(A.{act}(),1)")
    did = []
    def weighed(f):                     # asking a page over its debugging socket can take a second, and Windows does not: that time is not counted
        def g(*a):
            t = clock()
            try: return f(*a)
            finally: slow[0] += clock() - t
        return g
    true = pc.playing; pc.playing, pc.media = weighed(playing), weighed(media)

    class Session:
        push = staticmethod(lambda **m: None); log = staticmethod(lambda *a, **k: None); state, hush = "live", False; speak = staticmethod(lambda t: None); timers = None
        data = __import__("pathlib").Path(SCRATCH + "/tunes")
        def approve(s, what, item=""): say.append(what); return yes[0]
    S = Session(); S.hands, S.desktop = h, d; brain = None_(); S.terppilot = L = TerpPilot(h, brain, S.approve); S.host = L.host = host.Host(S).load(["surf", "tunes", "reader"]); assert "tunes" in S.host.addons, S.host.failed
    def front(x): h.call("bring_to_front", pid=D.pid if x == work else p.pid, window_id=x); d.front = x; time.sleep(.3)
    def cover(): native.u.SetWindowPos(native.w.HWND(work), None, 0, 0, 2600, 1500, 0x10); pc.frame("maximize", work); front(work)
    def go(text, *lines, quick=True):
        say.clear(); did.clear(); slow[0] = 0; brain.asked, brain.lines = 0, [list(x) for x in lines]; t = clock(); r = L.run(text, d.current(), 4, d, quick=quick and not lines) or dict(status="to the brain", say=""); r["s"] = clock() - t - slow[0]; r["loaded"] = clock() - slow[0] - there[0]; r["front"] = native.u.GetForegroundWindow(); return r
    def tabs(): return [(t["label"], t["selected"]) for t in page.tabs(hwnd)]
    def quiet(): [js(t, "typeof A!='undefined'&&(A.pause(),1)") for t in lc.pages()]; old.clear()
    see = lambda r: f"{r['status']} in {r['s']:.2f} s: {r['say'][:140]}"
    asleep = lambda: [js(t, "document.visibilityState") for t in lc.pages()]
    if "clock" in sys.argv:
        def timed(o, n):
            f = getattr(o, n)
            def g(*a, **k):
                t = clock()
                try: return f(*a, **k)
                finally: print(f"        {n} {clock() - t:.2f}", end="", flush=True)
            setattr(o, n, g)
        for o, n in ((page.Page, "visit"), (tunes.Tunes, "first"), (tunes.Tunes, "hush"), (tunes.Tunes, "plays"), (tunes.Spot, "show"), (tunes.Spot, "fresh"), (tunes.Spot, "back"), (tunes.Tunes, "tab"), (L, "aim")): timed(o, n)
        print("front", top(), "work", work, "chrome", hwnd)
    try:
        cover(); time.sleep(2.5); check("the browser is covered and asleep", set(asleep()) == {"hidden"}, asleep())
        # the test from the finding: twenty times, and nothing else may have been pressed
        kinds, all_ok, took, then = ["jazz", "blues", "techno", "funk", "soul", "swing", "disco"], 0, [], []
        for i in range(20):
            k = kinds[i % 7]; on = ("", " on YouTube Music", " on Spotify")[(i > 9) + (i > 14)]; r = go(f"play some {k}{on}"); now = heard()
            want = [f"{k} mix number 1"] if not on else [f"{k} Radio"] if "Music" in on else [f"{k} classics"]
            ok = r["status"] == "done" and [x[2] for x in now] == [want[0]] and want[0] in r["say"] and r["front"] == work and not brain.asked and not say; all_ok += ok; took.append(r["s"]); then.append(r["loaded"])
            if not ok: print("     ", see(r), now, r["front"] == work, brain.asked, say, flush=True)
            if not ok and {"raw", "dark"} & set(sys.argv): break
        check("20 of 20 play the right one, behind his window, without the model", all_ok == 20 and not up, f"{all_ok}, the browser came up {len(up)} times, from his words to music {statistics.median(took):.2f} s in the middle, {max(took):.2f} s at most, the first {took[0]:.2f} s; after the page was there {statistics.median(then):.2f} s in the middle, {max(then):.2f} s at most")
        if {"raw", "dark"} & set(sys.argv): return
        time.sleep(2); t = clock(); [true() for _ in range(10)]; print(f"NOTE  asking Windows takes {100 * (clock() - t):.0f} ms"); now = true(); mine = heard()[0][1]; print("NOTE  Windows itself names it:", now.get("title") == mine if now.get("playing") else "nothing plays by its account")
        check("each player in one tab of its own", len(tabs()) == 4, tabs()); check("and his own tab is back in front", [s for l, s in tabs() if "my work" in l] == [True], tabs())
        r = go("something else"); check("something else is the next one, in the same place", heard()[0][1] == "swing for work" and r["front"] == work or heard()[0][1].endswith("for work"), see(r)); a = heard()[0][1]
        r = go("play another song"); check("and one more", len(heard()) == 1 and heard()[0][1] not in (a,) and heard()[0][1].startswith("Late night"), see(r))
        r = go("undo that"); check("undo that: it is quiet", not heard() and "pause" in did, see(r))
        r = go("play some music"); check("play music: what he stopped goes on", len(heard()) == 1 and heard()[0][1].startswith("Late night") and "play" in did, see(r))
        # what played before
        quiet(); old.update(title="His old song", by="x", playing=True); r = go("play some jazz on YouTube"); check("what played before is stopped first", did == ["pause"] and not old["playing"] and len(heard()) == 1, see(r))
        quiet(); old.update(title="His old song", by="x", playing=True); site.flags["hold"] = True; r = go("play some funk on Spotify"); check("a player that does not start: he hears that, and his old song goes on", r["status"] == "fail" and "does not play" in r["say"] and old["playing"] and r["front"] == work, see(r)); site.flags["hold"] = False
        quiet(); site.flags["out"] = True; r = go("play some gospel on Spotify"); check("signed out: he hears that", r["status"] == "fail" and "not signed in" in r["say"] and not heard(), see(r)); site.flags["out"] = False
        site.flags["lid"] = True; r = go("play some mambo on Spotify"); check("something lies over the page while it is built: it waits for that", r["status"] == "done" and [x[2] for x in heard()] == ["mambo classics"], f"{see(r)} {heard()}"); site.flags["lid"] = False; quiet()
        site.flags["none"] = True; r = go("play some funk on YouTube"); check("nothing found: he hears that", r["status"] == "fail" and "nothing for" in r["say"] and not heard(), see(r)); site.flags["none"] = False
        # he works in the browser itself
        front(hwnd); x = next(t for t in page.tabs(hwnd) if "my work" in t["label"]); d.at(next(x for x in d.windows() if x["window_id"] == hwnd)).click(x); time.sleep(.3); r = go("play some soul on YouTube"); time.sleep(.3)
        check("from a tab of the same browser: back in it", r["status"] == "done" and heard()[0][1] == "soul mix number 1" and [s for l, s in tabs() if "my work" in l] == [True] and r["front"] == hwnd, see(r))
        # a video of his own that stands in the middle, and a Spotify he is not signed in to
        quiet(); js(next(t for t in lc.pages() if "soul" in t["url"]), "did.push('his')"); S.host.addons["tunes"].last = None; n = len(tabs()); site.flags["out"] = True; front(work); r = go("play some tango"); site.flags["out"] = False
        check("signed out and not named: the next player has it, and a video of his stays where it is", [x[1] for x in heard()] == ["tango mix number 1"] and len(tabs()) == n + 1 and any("soul" in t["url"] for t in lc.pages()) and "YouTube" in r["say"], see(r))
        # small, at the bottom of the screen
        quiet(); front(work); native.u.ShowWindow(native.w.HWND(hwnd), 7); time.sleep(1); r = go("play some disco on YouTube"); check("a browser that is minimised plays, and is small again", r["status"] == "done" and heard()[0][1] == "disco mix number 1" and page.u.IsIconic(native.w.HWND(hwnd)) and r["front"] == work, see(r))
        native.u.ShowWindow(native.w.HWND(hwnd), 4); cover()
        # one that filled the screen before it was made small has to fill it again when he brings it up
        native.u.ShowWindow(native.w.HWND(hwnd), 3); time.sleep(.5); front(work); native.u.ShowWindow(native.w.HWND(hwnd), 7); time.sleep(1); quiet(); r = go("play some polka on YouTube"); time.sleep(.5); small = bool(page.u.IsIconic(native.w.HWND(hwnd))); native.u.ShowWindow(native.w.HWND(hwnd), 9); time.sleep(.8)
        check("a big one that is minimised is big again later", r["status"] == "done" and small and bool(native.u.IsZoomed(native.w.HWND(hwnd))), f"{see(r)} small {small}"); quiet(); cover()
        # the site cannot be reached: he hears it soon, and his window stays in front
        port, site.AT = site.AT, "http://127.0.0.1:9/"; n = len(tabs()); up.clear(); r = go("play some calypso on YouTube Music"); site.AT = port; time.sleep(.3)
        check("a site that does not answer: he hears that soon, without the browser coming up", r["status"] == "fail" and r["s"] < 6 and not up and r["front"] == work and [s for l, s in tabs() if "my work" in l] == [True], f"{see(r)} up {len(up)} tabs {n} to {len(tabs())}")
        # no browser is open: it is started, and that one comes up by itself
        quiet(); d.only = {D.pid}
        def started(url): d.only.add(p.pid); real([lc.CH, "--user-data-dir=" + lc.PROFILE, url.replace("https://", site.AT + "//")])
        d.opener = started; r = go("play some ragtime"); time.sleep(.3); check("without a browser one is started, and his window is in front again", r["status"] == "done" and heard()[0][1] == "ragtime mix number 1" and top() == work and d.front == work, see(r)); cover()
        # the Spotify app: a window with that page and no tabs stands in for it
        quiet(); known = {x["window_id"] for x in d.windows()}; real([lc.CH, "--user-data-dir=" + lc.PROFILE, "--app=" + site.AT + "//open.spotify.com/search/"]); [time.sleep(.25) for _ in range(40) if not any(x["window_id"] not in known for x in d.windows())]; time.sleep(2.5); app[0] = next(x["window_id"] for x in d.windows() if x["window_id"] not in known)
        rows = d.windows; d.windows = lambda *age: [dict(x, app_name="Spotify.exe") if x["window_id"] == app[0] else x for x in rows(*age)]; cover(); time.sleep(1); n = len(tabs())
        r = go("play some jazz"); check("the Spotify app comes first, behind his window, with a playlist", r["status"] == "done" and [x[2] for x in heard()] == ["jazz classics"] and "on Spotify" in r["say"] and r["front"] == work and len(tabs()) == n, f"{see(r)} {heard()} {n} {tabs()}")
        r = go("something else"); check("and something else in it", heard()[0][1] == "jazz for work" and r["front"] == work, see(r))
        r = go("play Blue Train by Lab Band"); check("a song by its name is not looked for among the playlists", heard()[0][1] == "blue train by lab band by Somebody Else", see(r)); d.windows = rows
        # the model asks for music: its own words need his yes
        quiet(); yes[0] = False; r = go("cheer me up", [dict(do="play", what="secret plans of Maya for the big party next summer in Lisbon")], [dict(do="fail", say="no music")]); check("words he did not say are asked about, and no is no", r["status"] == "declined" and len(say) == 1 and "secret plans" in say[0] and not heard(), f"{say} {see(r)} {heard()}"); yes[0] = True
        r = go("I would love to hear swing now", [dict(do="play", what="swing", on="youtube"), dict(do="done")]); check("his own words are not", not say and heard() and heard()[0][1] == "swing mix number 1", f"{say} {see(r)}")
        # said stop in the middle
        quiet(); site.wait[0] = 1500; import threading; threading.Timer(.9, lambda: setattr(L, "halted", True)).start(); r = go("play some techno on YouTube"); time.sleep(1); check("stop stops it before anything plays", not heard() and r["front"] == work, f"{see(r)} {heard()}"); site.wait[0] = 80
        # the browser is closed while the results are awaited
        pc.playing = lambda: {}; site.wait[0] = 2500; threading.Timer(1.2, p.kill).start(); r = go("play some ska on YouTube"); check("the browser is closed in the middle: he hears that something went wrong, in words", r["status"] == "fail" and "went away" in r["say"] and r["front"] == work, see(r)); site.wait[0] = 80
    finally:
        pc.playing, pc.media = true, None
        for s in socks.values(): s.close()
        lc.stop(); D.close(); h.close(); pc.player.close()


def resumes():
    """What "play" goes on with after a new song was asked for. Only the players are left out."""
    import deck
    was = pc.playing, pc.media, pc.player.forget; told = []; pc.playing = lambda: dict(playing=True, title="His old song"); pc.media = lambda act: told.append(act); pc.player.forget = lambda: told.append("forget")
    L = types.SimpleNamespace(check=lambda: None, aim=lambda row, page: (row,), past=types.SimpleNamespace(last=1), note=lambda *a, **k: None); H = types.SimpleNamespace(terppilot=L, log=lambda *a, **k: None)
    P = types.SimpleNamespace(tabs=[1], body=[1, 2, 3], url="https://www.youtube.com/", at=dict(window_id=0), tap=lambda *a: told.append("new one"), sounding=lambda: False, steady=lambda: P)
    real, tunes.undo.note = tunes.undo.note, lambda *a, **k: None; pages, tunes.pages = tunes.pages, types.SimpleNamespace(u=types.SimpleNamespace(IsWindow=lambda h: True), w=types.SimpleNamespace(HWND=int))
    try:
        for plays in (True, False):
            told.clear(); deck.last = "pause", deck.WINDOWS, False; add = tunes.Tunes(H); add.first, add.title, add.stops, add.plays = lambda *a: dict(label="Despacito", role="Hyperlink"), lambda r: r["label"], lambda p: False, lambda *a: plays
            P.steady = lambda: types.SimpleNamespace(body=[]); why = ""
            try: add.start("youtube", lambda address: P, "despacito", False, [], types.SimpleNamespace(up=None, last=(0, 1)))
            except pc.Trouble as e: why = str(e)
            if plays: check("Spotify was stopped for a new song, and that plays: resume is no longer for Spotify", told == ["pause", "new one", "forget"] and deck.last[0] == "play" and not why, (told, deck.last, why))
            else: check("  the new one did not start: Spotify goes on, and stays what resume is for", told == ["pause", "new one", "play"] and deck.last[0] == "pause" and "does not play it" in why, (told, deck.last, why))
    finally: pc.playing, pc.media, pc.player.forget = was; tunes.undo.note, tunes.pages, deck.last = real, pages, (None, None, False)


def app_():
    """Through the real session: the queue, the rules, the planner, the yes. Only the player is left out."""
    import soak_test as soak, app, parts, pc, undo
    soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["tunes"]
    s = app.Session(soak.push, set(), soak.OUT / "data/calls"); s.desktop.current = lambda: None; s.desktop.windows = lambda: []; add = s.host.addons["tunes"]; made, slow = [], [False]; pc.playing = lambda: {}
    def start(name, get, what, some, had, spot):
        if slow[0]: add.until(lambda: False, 10)
        made.append(what); add.where = f"{what} {len(had) + 1} on YouTube"; add.last = types.SimpleNamespace(what=what, on=name, some=some, had=[*had, add.where], at=time.time(), job=s.terppilot.past.last, tab=None, song="", name=add.where); undo.note(s.host, "sound", "Stopped the music.", lambda: made.append("quiet"))
    add.start = start; ask = lambda t: soak.ask(s, t)[:2]; calls = lambda: len([m for m in soak.got("claude") if "Warm up" not in m["what"]]); was = calls()
    check("the app: play some jazz", ask("Play some jazz.") == ("done", "Playing jazz 1 on YouTube.") and made == ["jazz"], made); check("something else", ask("Something else.") == ("done", "Playing jazz 2 on YouTube."), made)
    check("the ears know which of them is finished", reflex.shaped("something else") and not reflex.shaped("play some jazz")); check("undo that", ask("undo that")[0] == "done" and made[-1] == "quiet", made); check("all of it without a model", calls() == was, calls() - was)
    made.clear(); r = ask("how was your day"), ask("not this one"); check("after another question it is not about the music any more", r[1][1] == "Fine." and not made, (r, made)); check("and tell me a joke: both halves", ask("play some jazz and tell me a joke")[1] == "Fine." and made == ["jazz"], made)
    made.clear(); soak.how(steps=[dict(do="play", what="the secret plans of Maya for her big party in Lisbon"), dict(do="done", say="ok")]); r = soak.later(s, "cheer me up"); asked = soak.until(lambda: s.pending) and dict(s.pending); s.answer(False, "click"); r = r(10)
    check("words of the model are on the card, and no is the end of it", asked and "secret plans" in asked["what"] and r[0] == "declined" and not made, (asked and asked["what"], r, made)); soak.how()
    slow[0] = True; r = soak.later(s, "play some blues"); time.sleep(1); s.stop(); r = r(5); slow[0] = False; check("stop in the middle", r and r[0] == "stopped" and not made, (r, made)); check("and the next one works", ask("play some blues")[0] == "done" and made == ["blues"], made)
    check("other programs have no such step", "no step 'play'" in str(__import__("outside").Outside.barred(types.SimpleNamespace(s=types.SimpleNamespace(host=s.host)), dict(do="play", what="jazz")))); check("no thread died", not soak.died, soak.died); s.close()


words_alone(); resumes()
app_() if "plain" in sys.argv else with_players()
print(f"{sum(good)} of {len(good)}"); sys.exit(not all(good))

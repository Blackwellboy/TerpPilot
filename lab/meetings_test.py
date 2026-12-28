"""His video calls: which button is meant, what he can say, and what waits while others would hear it. No real call, no microphone, no sound.

    python lab/meetings_test.py                     without a window
    python lab/aside.py lab/meetings_test.py desk   practice calls in a test Chrome and in a window, with another window in front
"""
import json, os, statistics, subprocess, sys, tempfile, threading, time, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import app, hands, host, meetings, native, parts, reflex
Fake, clock, bad = types.SimpleNamespace, time.perf_counter, []
OUT = Path(tempfile.mkdtemp(prefix="meetings-", dir=os.environ.get("TERPPILOT_OUT") or None))
if not hands.DRIVER.is_file(): app.Hands = lambda *_: type("NoHands", (), dict(__getattr__=lambda s, n: lambda *a, **k: dict(ok=True, data=dict(windows=[], apps=[]), text="")))()          # a new PC (GitHub's) has no driver yet, and nothing is pressed here


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more, flush=True)
    bad.append(what) if not ok else None


def until(test, wait=4):
    end = clock() + wait
    while not (r := test()) and clock() < end: time.sleep(.02)
    return r


class Script:
    """The planner's place. asked: how often anybody turned to it."""
    long, slow, name, asked = 10 ** 9, False, "script", 0
    def __init__(self): self.lines = []
    def ask(self, text, on_text=None, picture=None):
        Script.asked += 1; out = "".join(json.dumps(x) + "\n" for x in (self.lines.pop(0) if self.lines else [dict(do="fail", say="nothing left")])); on_text and on_text(out); return out
    def warm(self, *a): return self
    def gone(self): return False
    def drop(self): return True
    def close(self): pass
    kill = close


def session(only=()):
    """The real session with the real add-ons. Only the models and the voice are stand-ins."""
    app.brains.make = host.make = lambda *a, **k: Script()
    parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["meetings", "system", "habits", "media", "workers"]
    seen, told = [], []; s = app.Session(lambda **m: seen.append(m), set(only), OUT / "data/calls"); s.seen, s.told = seen, told
    s.voice.say, s.voice.know, s.state = told.append, lambda t: None, "live"
    s.touched = []; s.host.system.sound.mic = lambda: s.touched.append(1) or 1 / 0            # his real microphone is never touched, also not by a version of this that is broken
    return s


def words_alone():
    yes = {"mic on": "Turn off microphone (ctrl + d)|Mute mic (Ctrl+Shift+M)|Mute|Mute, currently unmuted, Alt+A|Mikrofon deaktivieren (Strg + D)|Stummschalten|Desactivar micr\u00f3fono|D\u00e9sactiver le micro|Desativar microfone|Disattiva microfono|mute my microphone",
           "mic off": "Turn on microphone|Unmute mic|Unmute|Unmute, currently muted, Alt+A|Mikrofon aktivieren|Stummschaltung aufheben|Activar micr\u00f3fono|Activer le micro|Ativar microfone|Attiva microfono",
           "cam on": "Turn off camera|Turn camera off (Ctrl+Shift+O)|Stop Video, Alt+V|stop my video|Turn Off Camera|Kamera deaktivieren|Desactivar c\u00e1mara|D\u00e9sactiver la cam\u00e9ra|Desativar c\u00e2mera|Disattiva videocamera",
           "cam off": "Turn on camera|Turn camera on|Start Video|Kamera aktivieren|Activar c\u00e1mara|Activer la cam\u00e9ra|Ativar c\u00e2mera|Attiva videocamera", "hand off": "Raise hand|Raise your hand (Ctrl+Shift+K)|Hand heben|Lever la main", "hand on": "Lower hand|Baisser la main",
           "leave": "Leave call|Leave (Ctrl+Shift+H)|Leave, Alt+Q|Leave Huddle|Disconnect|Anruf verlassen|Salir de la llamada|Quitter l'appel|Quitter l\u2019appel|Sair da chamada|Abbandona chiamata", "end": "End, Alt+Q|End|Beenden", "all": "End Meeting for All|End the call|Besprechung beenden", "stay": "Just leave the call"}
    for want, names in yes.items():
        got = {n: meetings.meant(n) for n in names.split("|")}; part, _, on = want.partition(" "); wrong = {n: g for n, g in got.items() if g != (part, dict(on=True, off=False).get(on))}
        check(f"{len(got)} names of {want}", not wrong, wrong or "")
    no = "Mute all|Mute Anna's microphone|Turn off microphone for everyone|Mute tab|Mute video|Mute notifications|Unmute Anna|Leave feedback|Leave channel|Leave server|Turn off incoming video|Video settings|Stop sharing|End poll|Microphone settings|Audio settings|Raise a ticket|Ask to unmute|Mute participants".split("|")
    check(f"{len(no)} other buttons mean nothing", not (wrong := {n: g for n in no if (g := meetings.meant(n))}), wrong or "")
    check("a switch that keeps its name", meetings.meant("Mute", 1) == ("mic", False) and meetings.meant("Mute", 0) == ("mic", True) and meetings.meant("Unmute", 1) == ("mic", False) and meetings.meant("Microphone", 1) == ("mic", True) and meetings.meant("Microphone") is None)
    him = Fake(addons={}, data=OUT / "none", said="", live=False, s=Fake(mode=""), desktop=Fake(allowed=lambda p: False), push=lambda **k: None, log=lambda *a, **k: None); m = meetings.Meetings(him)
    does = {"mute me": "mute", "Mute me in Zoom": "mute zoom", "put me on mute": "mute", "mute my mic": "mute mic", "unmute me": "unmute", "unmute me please": "unmute", "take me off mute": "unmute", "turn off my camera": "camera off", "camera off": "camera off", "turn my camera on": "camera on",
            "camera back on": "camera on", "turn my video off": "camera off", "raise my hand": "raise hand", "put my hand down": "lower hand", "leave the call": "leave", "leave the zoom meeting": "leave zoom", "leave the huddle": "leave", "get me out of this meeting": "leave", "leave zoom": "leave zoom",
            "end the call for everyone": "end for all", "end the meeting": "end for all", "end the teams meeting for everybody": "end for all teams", "am i muted": "muted", "is my camera on": "seen", "turn my camera off in teams": "camera off teams"}
    got = {t: (lambda r: r and " ".join(x for x in (r["act"], r.get("app")) if x))(m.quick(reflex.plain(reflex.gist(t)), None)) for t in does}
    check(f"{len(does)} ways to say it", got == does, {t: got[t] for t in does if got[t] != does[t]} or "")
    other = "mute|unmute|mute the video|mute chrome|mute spotify|leave|leave a comment|leave the page|call mum|end|stop the video|turn off the video|start the video|raise the volume|end the recording|close the meeting notes|talk anyway|what came in|what did i miss|join my next meeting|leave it|camera|quit zoom|exit zoom".split("|")
    check(f"{len(other)} other sentences are left alone", not (wrong := {t: g for t in other if (g := m.quick(t, None))}), wrong or "")
    m.host.said, m.host.terppilot = "x", Fake(goal=""); own = lambda act, goal: (setattr(m.host.terppilot, "goal", goal), setattr(m, "yes", lambda *a: asked.append(goal)), m.his(None, act, ""))
    asked = []; [own(a, g) for a, g in (("unmute", "unmute me"), ("unmute", "take me off mute"), ("unmute", "turn my mic back on"), ("camera on", "camera on please"), ("camera on", "start my video"), ("leave", "get me out of this meeting"), ("leave", "hang up"), ("leave", "leave zoom"))]; check("his own words are enough", not asked, asked)
    ask = [("unmute", "what microphone is in this picture"), ("unmute", "don\u2019t unmute me yet"), ("camera on", "play the video"), ("camera on", "do not turn my camera on"), ("leave", "leave a comment for Bob"), ("leave", "don't leave the call")]; [own(*x) for x in ask]; check("words about something else are not", len(asked) == len(ask), asked)
    import words
    mine = [t for t in list(does) + ["don't talk during calls", "talk anyway", "what came in"] if words.mode(t) or words.is_goodbye(t) or words.is_stop(t) or words.only_answer(t)]; check("spoken, none of them is taken for a word to this program itself", not mine and m.quick("don't talk during calls", None)["act"] == "write" and words.mode("don't talk during this meeting") == "hush", mine or "")
    site = lambda u: [name for name, rule, _ in meetings.SITES if meetings.re.match(rule, u)]; real = ("https://teams.microsoft.com/v2/", "https://teams.live.com/light-meetings/launch", "https://teams.cloud.microsoft/", "https://teams.microsoft.com")
    others = ("https://teams.live.example.com/x", "https://teams.microsoft.example.com/", "https://teams.microsoft.com.example.com/", "https://teams.cloud.example.com/", "https://example.com/https://teams.microsoft.com/", "https://meet.google.com.example.com/a")
    check("a page counts as Teams by its whole address", all(site(u) == ["Teams"] for u in real) and not any(map(site, others)), {u: site(u) for u in real + others})
    found, hit = meetings.Call.found, []
    try:
        meetings.Call.found = lambda c: True
        m.windows = lambda: [(1, 17, "First", "ms-teams.exe"), (2, 17, "Small", "ms-teams.exe"), (3, 18, "Second", "ms-teams.exe")]
        m.switch = lambda call, *_: hit.append(call.hwnd)
        calls = [c.hwnd for c in m.calls()]
        m.serve(dict(act="mute"), Fake(at=dict(window_id=3))); m.serve(dict(act="mute"))
        check("two Teams processes: mute only the one in front, discounting its small window", calls == [1, 3] and hit == [3], (calls, hit))
    finally:
        meetings.Call.found = found
        del m.windows, m.switch
    teams = meetings.Call("Teams", 1, 1, False); teams.parts = dict(mic=[(True, "a", "Mute mic (Ctrl+Shift+M)"), (True, "b", "Mute mic")], leave=[(None, "x", "Leave"), (None, "y", "Leave call")]); zoom = meetings.Call("Zoom", 1, 1, False); zoom.parts = dict(mic=[(True, "a", "Mute"), (True, "b", "Mute")])
    try: zoom.row("mic"); two = False
    except meetings.pc.Trouble: two = True
    check("Teams shows its buttons twice, somebody else's in Zoom are not his", teams.row("mic")[1] == "a" and teams.row("leave")[1] == "y" and two)
    was, pressed = (meetings.press, meetings.owner), []
    try:
        meetings.owner = lambda h: 1
        meetings.press = lambda e, ready: pressed.append(e.CurrentName)
        for part, before, after in (("mic", "Mute", "Unmute"), ("cam", "Stop Video", "Start Video")):
            button = Fake(CurrentName=after, GetCurrentPropertyValue=lambda _: None)
            zoom.parts = {part: [(True, Fake(CurrentName="", GetCurrentPropertyValue=lambda _: None), before)]}
            zoom.look = lambda: Fake(row=lambda _: (True, button, before))
            m.flip(zoom, part, False)
        check("a replacement button already says Unmute or Start Video, so it is left alone", not pressed, pressed)
    finally: meetings.press, meetings.owner = was
    del m.yes
    changes(m)
    web_exits(m)
    t = clock(); [m.quick("could you please tell me what the weather will be like in the mountains", None) for _ in range(500)]; check("and that costs nothing", (each := (clock() - t) / 500 * 1000) < 2, f"{each:.3f} ms each")


def changes(m):
    """The window, the button or the user's mind can change while Windows hands back a pattern."""
    page, pressed = meetings.page, []
    was = meetings.Call.look, meetings.owner, page.address, page.tabs, meetings.undo.note
    def button(name):
        el = Fake(CurrentName=name, CurrentIsEnabled=True, GetCurrentPropertyValue=lambda _: None)
        def pattern(kind):
            if change == "rename": el.CurrentName = "End meeting for all"
            if change == "stop": m.host.terppilot.halted = True
            if change == "mute": el.CurrentName = "Unmute"
            return Fake(Invoke=lambda: pressed.append(el.CurrentName))
        el.GetCurrentPattern = lambda _: Fake(QueryInterface=pattern)
        return el
    def look(call):
        name = "Leave call" if not pressed else "Leave"
        call.parts = dict(mic=[(True, button("Mute"), "Mute")], leave=[(None, button(name), name)]) if len(pressed) < 2 else {}
        call.after = page.address(call.hwnd) if len(pressed) == 2 else ""
        if change == "gone" and pressed: call.parts = {}
        return call
    try:
        meetings.Call.look, meetings.undo.note = look, lambda *args: notes.append(args)
        meetings.owner = lambda _: 20 if change == "process" and pressed else 19
        page.address = lambda _: "https://meet.google.com/" + ("second" if change in ("url", "gone") and pressed else "first")
        page.tabs = lambda _: [dict(id=2 if change == "tab" and pressed else 1, selected=True)]
        m.windows = lambda: [(4, 19, "Meet", "chrome.exe")]
        m.host.terppilot.goal = "leave this call"
        for change in ("url", "tab", "process", "gone", "rename", "stop", "mute", "none"):
            pressed.clear()
            notes, failed, m.host.terppilot.halted = [], False, False
            step = dict(act="mute" if change == "mute" else "leave")
            try: m.serve(step)
            except meetings.pc.Trouble: failed = True
            want = ["Leave call", "Leave"] if change == "none" else [] if change in ("rename", "stop", "mute") else ["Leave call"]
            check(f"only the unchanged call can be confirmed ({change})", pressed == want and failed == (change != "none") and bool(step.get("did")) == bool(notes) == (not failed), (pressed, step, len(notes)))
        change = "stop"
        m.host.terppilot.halted = False
        m.windows = lambda: [(4, 19, "Zoom", "zoom.exe")]
        pressed.clear()
        try: m.serve(dict(act="mute"))
        except meetings.pc.Trouble: pass
        check("stop during a native button lookup", not pressed, pressed)
        change, m.host.terppilot.halted = "manual", False
        notes.clear()
        call = meetings.Call("Zoom", 4, 19, False)
        call.parts = dict(mic=[(True, button("Unmute"), "Mute")])
        call.look = lambda: call
        m.calls = lambda app: [call]
        step = dict(act="mute", did=True)
        answer = m.serve(step)
        check("he muted himself: no press, no credit and no change to undo", not pressed and "already" in answer and not step["did"] and len(notes) == 1 and notes[0][2] == "", (pressed, step, answer))
        del m.calls
    finally:
        meetings.Call.look, meetings.owner, page.address, page.tabs, meetings.undo.note = was
        m.host.terppilot.halted = False
        del m.windows


def web_exits(m):
    """A new address can be a receipt for the last press, never permission for the next one."""
    from unittest.mock import patch
    page, pressed, notes = meetings.page, [], []
    room = "https://meet.google.com/abc-defg-hij"
    zoom = "https://us02web.zoom.us/wc/123456789/join"
    teams = "https://teams.microsoft.com/v2/?meeting="
    check("Zoom can drop its query, but not change rooms", meetings.same_room(zoom + "?from=join", zoom) and not meetings.same_room(zoom, zoom.replace("123", "987")))
    check("a generic Teams route does not identify a room", not meetings.same_room(teams + "one", teams + "two"))
    def address(h):
        if not pressed or change in ("same", "empty", "tab", "stop", "two", "partial", "menu") or change == "follow" and len(pressed) == 1: return room
        if change == "room": return "https://meet.google.com/xyz-abcd-efg"
        if change == "away": return "https://example.org/abc-defg-hij"
        if change == "lookalike": return "https://meet.google.com.example.org/abc-defg-hij"
        if change == "home": return "https://meet.google.com/landing"
        return room + "?hs=122"
    def tabs(h):
        if change == "unknown": return []
        if pressed and change == "two": return [dict(id=n, selected=True) for n in (1, 2)]
        if pressed and change == "late stop": m.host.terppilot.halted = True
        return [dict(id=2 if pressed and change == "tab" else 1, selected=True)]
    def button(name, runtime=()):
        def invoke():
            pressed.append(name)
            if change == "stop": m.host.terppilot.halted = True
        pattern = Fake(QueryInterface=lambda _: Fake(Invoke=invoke))
        return Fake(CachedName=name, CurrentName=name, CachedControlType=50000, CurrentIsEnabled=True,
                    CachedIsEnabled=not (pressed and change == "disabled"), CurrentIsOffscreen=change == "hidden",
                    GetCachedPropertyValue=lambda prop: runtime if prop == page.RUNTIME else None, GetCurrentPropertyValue=lambda _: None, GetCurrentPattern=lambda _: pattern)
    def document(top, h):
        nonlocal waiting
        if not pressed: names = ["Mute", "Leave call", "Host controls" if change == "menu" else "End the call"]
        elif change in ("confirm", "follow") and len(pressed) == 1: names = ["Mute", "Just leave the call", "End"]
        elif change == "empty" or waiting: names, waiting = [], False
        elif change == "partial": names = ["Rejoin", "Leave call"]
        elif change == "duplicate": names = ["Rejoin", "Rejoin"]
        elif change == "lobby": names = ["Join now"]
        else: names = ["Rejoin"]
        if pressed and change == "lost": return None
        url = room if pressed and change == "stale" else address(h)
        rows = [button(n) for n in names]
        return Fake(GetCurrentPropertyValue=lambda _: url, FindAllBuildCache=lambda *_: Fake(Length=len(rows), GetElement=rows.__getitem__))
    api = Fake(ElementFromHandle=lambda h: h, wanted=1, pressed=1)
    host = Fake(said="leave this call", terppilot=Fake(goal="leave this call"), approve=lambda _: True)
    with patch.object(m, "host", host), patch.object(m, "windows", lambda: [(4, 19, "Meet", "chrome.exe")]), \
            patch.multiple(page, client=lambda: api, awake=document, tabs=tabs, address=address), \
            patch.object(meetings.undo, "note", lambda *args: notes.append(args)), \
            patch.multiple(meetings, owner=lambda _: 20 if pressed and change == "owner" else 19, until=lambda test, *_: test() or test()):
        for act in ("leave", "end for all"):
            for change in ("same", "query", "loading", "follow", "confirm", "menu", "room", "away", "lookalike", "home", "tab", "two", "unknown", "owner", "stale", "lost", "partial", "empty", "lobby", "disabled", "hidden", "duplicate", "stop", "late stop"):
                pressed.clear()
                notes.clear()
                waiting = change == "loading"
                host.terppilot.halted, step, failed = False, dict(act=act, did=True), False
                try: answer = m.serve(step)
                except meetings.pc.Trouble: failed = True
                if act == "end for all" and change == "menu":
                    check("only left: no claim that it ended for all", not failed and "could not confirm" in answer and pressed == ["Leave call"] and not step.get("did") and not notes, (pressed, step))
                    continue
                ok = change in ("same", "query", "loading", "follow", "menu")
                want = [] if change == "unknown" else ["Leave call" if act == "leave" else "End the call"]
                if change == "follow": want.append("Just leave the call" if act == "leave" else "End")
                check(f"{act}: {change}", pressed == want and failed != ok and bool(step.get("did")) == ok and len(notes) == int(ok), (pressed, step, len(notes)))

        # Slack can stay on the channel. No invitation elsewhere on that page proves the huddle was left.
        channel = "https://app.slack.com/client/T12345678/C12345678"
        def location(h):
            if change == "workspace only": return channel.rsplit("/", 1)[0]
            if change == "not Slack": return room
            if not pressed: return channel
            if change == "channel": return channel.replace("/C1", "/C2")
            if change == "workspace": return channel.replace("/T1", "/T2")
            if change == "query": return channel + "?view=other"
            return channel
        def huddle(top, h):
            key = () if change == "no ID" else (42, 1)
            if not pressed:
                rows = [button("Mute mic"), button("Leave huddle", key)]
            else:
                label = {"start": "Start a huddle", "generic": "Join", "prompt": "Join huddle in #other"}.get(change, "Join huddle")
                rows = [button(label, (42, 2) if change == "other button" else key)]
                if change == "stale": rows[0].CurrentName = "Leave huddle"
                if change == "duplicate": rows.append(button("Join huddle", (42, 2)))
                if change == "partial": rows.append(button("Mute mic"))
            return Fake(GetCurrentPropertyValue=lambda _: location(h), FindAllBuildCache=lambda *_: Fake(Length=len(rows), GetElement=rows.__getitem__))
        with patch.multiple(page, address=location, awake=huddle):
            for change in ("join", "start", "generic", "prompt", "other button", "no ID", "workspace only", "channel", "workspace", "query", "tab", "two", "owner", "stop", "partial", "duplicate", "disabled", "hidden", "stale", "not Slack"):
                pressed.clear()
                notes.clear()
                host.terppilot.halted, step, failed = False, dict(act="leave", did=True), False
                try: m.serve(step)
                except meetings.pc.Trouble: failed = True
                ok = change in ("join", "start")
                check(f"huddle: {change}", pressed == ["Leave huddle"] and failed != ok and bool(step.get("did")) == ok and len(notes) == int(ok), (pressed, step, len(notes)))


def afterwards():
    """What was written during his call, and what is left of it to say when that is over. The real part on a stand-in for the host."""
    import pc; told, busy = [], [("call", "Zoom")]
    him = Fake(addons={}, data=OUT / "none", said="x", live=True, s=Fake(mode=""), push=lambda **k: None, log=lambda *a, **k: None, private=lambda: None, say=lambda text, exact=False, of=None: told.append(text), quote=lambda text, secret=False: told.append(text))
    m = him.addons["meetings"] = meetings.Meetings(him); m.EVERY = .02; m.busy = lambda: busy[0]
    def over(): busy[0] = None; until(lambda: not m.waiting); time.sleep(.1); busy[0] = ("call", "Zoom"); return told[:]
    needs = [True]; asks = threading.Thread(target=pc.later, args=(him, "Scout needs your yes to go on.", lambda: needs[0]), daemon=True); asks.start(); until(lambda: m.kept); needs[0] = False; asks.join(3)
    check("an agent he stopped during his call does not need his yes any more", over() == [] and not m.kept, (told, m.kept)); told.clear()
    needs[0] = True; [m.hold(x) for x in ("Tea.", "Eggs.")]; m.hold("Scout needs your yes to go on.", still=lambda: needs[0]); over(); needs[0] = False; many = told[:]; told.clear(); m.serve(dict(act="missed"))
    check("nor once he has answered it after the call", many and many[0].startswith("Three") and "yes" not in " ".join(told) and "Tea" in " ".join(told), (many, told)); told.clear()
    answer = dict(heard=False); pc.news(him, "Scout says: it is built.", of=answer); answer["heard"] = True; check("an agent's answer that he has heard meanwhile is not told a second time", over() == [] and not m.kept, (told, m.kept)); told.clear()
    answer["heard"] = False; pc.news(him, "Scout says: it is built.", of=answer); check("one that he has not heard is", "it is built" in " ".join(over()), told); told.clear()
    [m.hold(x) for x in ("Tea.", "Eggs.")]; him.live = False; over(); told.clear(); m.serve(dict(act="missed")); check("typed without a call he reads all that came in, not only the last of it", all(x in m.outcome and x in told[-1] for x in ("Tea.", "Eggs.")) and not m.kept, (told, getattr(m, "outcome", "")))
    him.live = True; m.serve(dict(act="write")); check("and what is asked next says its own", not m.outcome); m.aloud = []
    visible = [True]; told.clear()
    show = lambda: visible[0]
    def changed():
        visible[0] = False
        return busy[0]
    m.busy = changed
    check("a hidden sender stays out of the meeting list", m.hold("Private", "secret", still=show) is None and not m.kept)
    m.busy = lambda: busy[0]
    def delayed(text, secret=False, *, before=None):
        visible[0] = False        # while waiting for an answer
        if before and before() is False:
            return False
        told.append(text)
    him.quote = delayed
    visible[0] = True
    m.hold("Private", "secret", still=show)
    check("no delayed replay after the sender was hidden", not over() and not m.kept, told)
    for live in (True, False):
        visible[0] = True; him.live = live; told.clear()
        m.kept = [["Private", "secret", None, show], ["Tea.", False, None, None]]
        m.serve(dict(act="missed"))
        check("no private text in the missed answer", "Private" not in str(told) + m.outcome, (told, m.outcome))
        if not live:
            m.serve(dict(act="missed"))
        check("an unrelated reminder is not lost", told == ["Tea."], told)
    # The answer was pending when "what came in" began but was heard before delivery.
    for live in (True, False):
        him.live = live
        told.clear()
        answer = dict(heard=False)
        def first(text, of=None):
            told.append(text)
            answer["heard"] = True
        def delayed_quote(text, secret=False, *, before=None):
            answer["heard"] = True
            if before and before() is False:
                return False
            told.append(text)
        him.say, him.quote = first, delayed_quote
        m.kept = [["Tea.", False if live else "secret", None, None], ["Already heard.", False, answer, None], ["Eggs.", False, None, None]]
        m.serve(dict(act="missed"))
        if not live:
            m.serve(dict(act="missed"))
        check(f"settled during delivery, live={live}", told == (["Tea.", "Eggs."] if live else ["Tea.\nEggs."]) and not m.kept, told)


# (what is so, how the program and Windows say it). Nobody's real programs are looked at: these rows take their place.
STATES = {"a Zoom call": dict(mic=["zoom.exe"]), "a Teams call, through its helper": dict(mic=["msedgewebview2.exe", "ms-teams.exe"]), "a Discord call": dict(mic=["discord.exe"]), "a Slack huddle": dict(mic=["slack.exe"]), "a call in Chrome": dict(mic=["chrome.exe"]), "a call in Edge": dict(mic=["msedge.exe"]),
          "a WhatsApp call": dict(mic=["whatsapp.exe"]), "Zoom, muted, with the microphone closed": dict(windows=[("zoom.exe", "Zoom Meeting", "ConfMultiTabContentWndClass")]), "live in OBS": dict(windows=[("obs64.exe", "OBS", "Qt")], obs="live"), "recording in OBS": dict(windows=[("obs64.exe", "OBS", "Qt")], obs="recording"),
          "a PowerPoint show": dict(windows=[("powerpnt.exe", "PowerPoint Slide Show", "screenClass")]), "Google Slides, full screen": dict(windows=[("chrome.exe", "Plans - Google Slides", "Chrome_WidgetWin_1")], full=True)}
FREE = {"nothing": {}, "a voice changer that always listens": dict(mic=["voicechanger.exe"]), "a helper of TerpPilot": dict(mic=["msedgewebview2.exe", "python.exe"]), "TerpPilot's own window, an Edge": dict(mic=["msedge.exe", "msedge.exe", "python.exe"], own=101), "OBS open, not recording": dict(windows=[("obs64.exe", "OBS", "Qt")], mic=["obs64.exe"]), "Zoom open, no call": dict(windows=[("zoom.exe", "Zoom Workplace", "ZPPTMainFrmWndClassEx")]),
        "PowerPoint, editing": dict(windows=[("powerpnt.exe", "PowerPoint", "PPTFrameClass")]), "Google Slides, editing": dict(windows=[("chrome.exe", "Plans - Google Slides", "Chrome_WidgetWin_1")])}


def stand_in(m, state):
    m.host.desktop.allowed = lambda pid: pid != state.get("own")
    chain = state.get("mic", []); m.ears = lambda: [100] if chain else []
    meetings.procs = lambda: [(100 + n, x, 0, 0, 101 + n) for n, x in enumerate(chain)]
    m.windows = lambda: [(900 + n, 1, title, exe) for n, (exe, title, _) in enumerate(state.get("windows", []))]
    kinds = {900 + n: kind for n, (_, _, kind) in enumerate(state.get("windows", []))}; meetings.native = Fake(**{**vars(native), "kind": lambda h: kinds[h]})
    m.obs = lambda windows: state.get("obs") if windows else None; meetings.full = lambda h: bool(state.get("full"))


def news():
    s = session(); m = s.host.addons["meetings"]; m.EVERY = .05; s.desktop.allowed = lambda pid: True; quoted = "Ada wrote: yes, go ahead"
    kinds = {"a timer": lambda: s.ring("Tea", 0), "an agent": lambda: s.host.workers.finished(Fake(name="scout", known="scout", private=False, state="done", result="Three flights found.", details="", card=lambda: None, seconds=lambda: 1, first=None, begun=None, boss=False, lead=False, ended=time.time(), claude=None, clocks=[], drop=lambda: None)),
             "a message he watches for": lambda: s.host.habits.report("fired", quoted, quoted="(kept out of the log)"), "a file that is done": lambda: s.host.media.finished(Fake(card=lambda now: None, state="done", files=[], result="The clip is ready.", name="clip"))}
    marks, calm = ("Tea", "Three flights", "Ada wrote", "clip is ready"), {}
    for name, state in STATES.items():
        stand_in(m, state); s.told.clear(); s.seen.clear()
        for do in kinds.values(): do()
        until(lambda: len(m.kept) == 4); quiet, bar = not s.told, [x["text"] for x in s.seen if x["t"] == "saying" and x.get("quiet")]
        s.terppilot.brain.lines = [[dict(do="answer", say="It is noon.")]]; s.errand("what time is it over there"); his = bool(until(lambda: any("noon" in x for x in s.told)))
        once = sum("so I write it" in x for x in bar); shown = all(any(k in x for x in bar) for k in marks); s.told.clear(); calm = state
        stand_in(m, {}); until(lambda: s.told); one = list(s.told); r = s.errand("what came in"); until(lambda: len(s.told) >= 5); every = all(any(k in x for x in s.told[1:]) for k in marks)
        check(name, quiet and shown and once == 1 and his and len(one) == 1 and one[0].startswith("Four things came in") and every and not m.kept, "" if quiet and his and every and shown else f"quiet {quiet} shown {shown} once {once} his {his} after {one} all {every}")
    works = []
    for name, state in STATES.items():
        stand_in(m, state); works += [name] if not m.busy() or s.host.busy() or s.at_work() else []
    stand_in(m, {}); check("in a call, live or presenting, nothing counts as at work for that alone", not works, works)
    check("the bell stays silent then", not [x for x in s.seen if x["t"] == "ring"] and any("Tea" in x["text"] for x in s.seen if x["t"] == "saying"))
    for name, state in FREE.items():
        stand_in(m, state); s.told.clear(); s.ring("Tea", 0); check(f"said as always: {name}", len(s.told) == 1 and not m.kept, s.told)
    stand_in(m, STATES["a call in Chrome"]); s.told.clear(); s.ring("Tea", 0); check("the planner is told", "in a call in Chrome" in s.host.around()); stand_in(m, {}); until(lambda: s.told); check("one thing is said as it is", len(s.told) == 1 and "Tea" in s.told[0] and not m.kept, s.told)
    # he may want it aloud there, and that is kept
    stand_in(m, STATES["a Discord call"]); s.ring("Tea", 0); r = s.errand("talk anyway"); s.told.clear(); s.ring("Eggs", 0); check("talk anyway", any("Eggs" in x for x in s.told), r["say"])
    stand_in(m, STATES["a Zoom call"]); s.told.clear(); s.ring("Rice", 0); check("but only in that program", not any("Rice" in x for x in s.told)); again = meetings.Meetings(s.host); check("also tomorrow", again.aloud == ["Discord"])
    stand_in(m, STATES["a Discord call"]); s.errand("don't talk during calls"); s.told.clear(); s.ring("Soup", 0); check("and not any more", not any("Soup" in x for x in s.told)); stand_in(m, {}); until(lambda: not m.waiting); s.errand("what came in")
    s.told.clear(); s.seen.clear(); m.aloud = []; stand_in(m, STATES["a Zoom call"]); r = s.errand("mute me"); check("Zoom hides its buttons: he is told, and nothing else is muted", "do not see its buttons" in r["say"], r["say"]); r = s.errand("mute my mic"); check("not even with my mic", "do not see its buttons" in r["say"] and not s.touched, r["say"])
    # a schedule: what comes of it and what it asks is written, his own request is answered
    s.told.clear(); s.terppilot.brain.lines = [[dict(do="answer", say="Rain at nine.")]]; s.host.do("what is the weather over there"); until(lambda: m.kept); check("a schedule does not talk into it", not s.told and any("Rain at nine" in x[0] for x in m.kept), (s.told, m.kept))
    s.terppilot.brain.lines = [[dict(do="answer", say="Rain at ten.")]]; s.errand("what is the weather over there"); until(lambda: s.told); check("he himself gets his answer", any("Rain at ten" in x for x in s.told), s.told); s.errand("what came in"); stand_in(m, {}); until(lambda: not m.waiting)
    s.terppilot.brain.lines = [[dict(do="answer", say="Rain at six.")]]; s.told.clear(); s.host.do("what is the weather over there"); until(lambda: s.told); check("outside a call the schedule talks as always", any("Rain at six" in x for x in s.told), s.told)
    # what is in his calendar and comes from a schedule: written before him, and in no log, now or when it is said later, also after another request
    import io
    def private(say, ask): s.terppilot.brain.lines = [[dict(do="answer", say=say)]]; ask("what is the weather over there")
    until(lambda: not m.waiting); stand_in(m, STATES["a Zoom call"]); s.told.clear(); s.seen.clear(); s.secrets, s.file, run = (), io.StringIO(), s.terppilot.run; s.terppilot.run = lambda *a, **k: (s.host.private(), run(*a, **k))[1]
    private("The oncologist is at nine.", s.host.do); until(lambda: m.kept); s.terppilot.run = run; private("It is noon.", s.errand); until(lambda: any("noon" in x for x in s.told)); stand_in(m, {}); said = until(lambda: any("oncologist" in x for x in s.told), 8); until(lambda: not m.waiting); log, s.file = s.file.getvalue(), None
    check("what is private comes from a schedule: he reads it, hears it after the call, and it is in no log", said and any("oncologist" in x.get("text", "") for x in s.seen) and "oncologist" not in log and '"held"' in log and "noon" in log, (s.told, log)); s.secrets = ()
    # what rings until he answers stands on its card without a sound; an alarm has to wake him, also when he fell asleep in a call
    stand_in(m, STATES["a Discord call"]); row = dict(at=time.time(), rang=time.time(), what="Tea", kind="reminder"); s.told.clear(); s.seen.clear(); s.timers.ringing = [row]; s.ring("Tea", 0, row); card = next((x for x in s.seen if x["t"] == "ring"), {}); s.timers.ringing = [dict(row, kind="alarm")]; loud = s.rings()["loud"]
    check("a reminder stands there silently, an alarm still rings", card.get("on") and card.get("quiet") and card["loud"] == 0 and loud > 500 and not s.told, (card, loud, s.told)); stand_in(m, {}); s.timers.ringing = [row]; check("outside a call it rings", s.rings()["loud"] > 500); s.timers.ringing = []; until(lambda: not m.waiting)
    # an agent's answer that was only written counts as heard when it is said, not before
    import pc; stand_in(m, STATES["a Discord call"]); s.told.clear(); a = dict(heard=False); heed, s.heed = s.heed, lambda said, of: of.update(heard=True); pc.news(s.host, "Scout says: it is built.", of=a); early = a["heard"]; stand_in(m, {}); until(lambda: a["heard"], 8)
    check("an agent's answer counts as heard once it is said", not early and a["heard"] and any("it is built" in x for x in s.told), (early, a, s.told)); s.heed = heed; until(lambda: not m.waiting)
    # "say every step": those of a job that started by itself are not said into his call either
    import narrate; n = narrate.Narrate(s.host); s.told.clear(); s.aside = lambda: True; n.waiting = [("Opened Notes", True)]; n.catch_up(); shut = list(s.told); s.aside = lambda: False; n.waiting = [("Opened Notes", True)]; n.catch_up(); del s.aside
    check("each step out loud, but not into his call", not shut and any("pened Notes" in x for x in s.told), (shut, s.told))
    # a message from his notifications: not into his call, and in no log, now or when it is said later
    stand_in(m, STATES["a Discord call"]); s.told.clear(); s.secrets = (); aloud = []; s.host.addons["inbox"] = Fake(tell=lambda text, found, **kw: aloud.append(text), quick=lambda *a: None, busy=lambda: False, around=lambda: "", close=lambda: None, stop=lambda: None)
    eve = 'Eve on WhatsApp: "the test results are positive"'; s.host.habits.report("news", eve, quoted="(from his notifications)", inbox=True); until(lambda: m.kept); check("somebody's message is not read into his call", m.kept and not aloud and not s.told, (m.kept, aloud, s.told))
    stand_in(m, {}); until(lambda: s.told, 8); check("it is said afterwards and stays out of the logs", any("Eve" in x for x in s.told) and s.secret(eve), (s.told, s.secrets)); until(lambda: not m.waiting)
    s.host.habits.report("news", eve, quoted="(from his notifications)", inbox=True); check("outside a call it goes its usual way", until(lambda: aloud) == [eve], aloud); del s.host.addons["inbox"]; s.secrets = ()
    s.host.addons["gaming"] = Fake(on_air=True); check("live with OBS in the tray", m.busy() == ("live", "OBS")); s.host.addons["gaming"].on_air = False; check("and off the air", m.busy() is None); del s.host.addons["gaming"]
    # work in the background that needs his yes does not ask into the call, and a yes said there is none
    stand_in(m, STATES["a Zoom call"]); s.told.clear(); s.seen.clear(); job = Fake(state="needs_you"); got = []
    import pc
    def ask(): pc.later(s.host, "Scout needs your yes to go on.", lambda: job.state == "needs_you"); got.append(s.approve("Run the script", "x.py"))
    threading.Thread(target=ask, daemon=True).start(); time.sleep(.7); check("an agent waits with its question", not s.pending and not s.told and any("needs your yes" in x.get("text", "") for x in s.seen))
    s.errand("what came in"); until(lambda: s.pending and any("run the script" in x.casefold() for x in s.told)); check("until he asks what came in", bool(s.pending) and any("run the script" in x.casefold() for x in s.told), s.told); s.answer(False, "test"); until(lambda: got); check("and his no is a no", got == [False]); stand_in(m, {}); until(lambda: not m.waiting)
    stand_in(m, STATES["a Zoom call"]); s.told.clear(); out = []; threading.Thread(target=lambda: out.append(s.approve("Open the shop", "", "Claude Code")), daemon=True).start(); until(lambda: s.pending); time.sleep(.2)
    s.on_voice("said", dict(text=s.pending["question"], final=True)); s.pending["heard"] = clock() - 2; s.pending["at"] = clock() - 9; drift = bool(s.drifted()); s.pending["anew"], s.opened, was = True, 0.0, s.opened; again = bool(s.drifted()); s.pending["anew"], s.opened = False, was; s.settled("yes", clock() + 1); check("another program's question is only on the card, and a spoken yes does not count", not again and not s.told and not out and not drift); s.answer(True, "card"); until(lambda: out); check("a click does", out == [True])
    until(lambda: not s.pending); reads, app.access.reads = app.access.reads, lambda: True; out = []; threading.Thread(target=lambda: out.append(s.approve("Open the shop", "", "Claude Code")), daemon=True).start(); until(lambda: s.pending); time.sleep(.2)
    s.settled("yes", clock() + 1); time.sleep(.1); check("the same with a screen reader: the card says it takes a click", not out and not s.told and s.pending and s.pending["card"].get("press"), (out, s.told)); s.answer(False, "card"); until(lambda: out); app.access.reads = reads
    stand_in(m, {}); s.told.clear(); m.calls = lambda app="": [Fake(app="Zoom", joined=True, tab=None)]; ended = []; s.end = lambda *a, **k: ended.append(1); s.goodbye("hang up"); time.sleep(.1); check("hang up, in a Zoom call: which one", not ended and "Zoom" in s.told[0], s.told); s.goodbye("goodbye"); until(lambda: ended); check("goodbye means this program", ended == [1])
    del m.calls; meetings.native = native; s.close()


def desk():
    import pages as lab, page
    from hands import Hands
    site = lab.Site(h := Hands("meetings")); windows = []
    meetings.SITES[:] = [(n, rf"http://127\.0\.0\.1:\d+/call\.html\?as={n.casefold()}\b", t) for n, _, t in meetings.SITES]; meetings.APPS["pwsh.exe"] = "Zoom"; meetings.APPS["powershell.exe"] = "Zoom"
    def window(name, *more):
        f = OUT / f"{name}.json"; p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(Path(__file__).with_name("call.ps1")), "-State", str(f), *more], creationflags=0x08000000); windows.append(p); until(f.exists, 25); time.sleep(.4); return p, lambda: json.loads(f.read_text("utf-8-sig"))
    notes, _ = window("notes", "-X", "60", "-Desk"); only = {site.pid, notes.pid}; s = session(only); s.desktop.only = only; asked, yes = [], [True]; m = s.host.addons["meetings"]
    s.terppilot.approve = s.approve = s.host.approve = lambda what, *a, **k: (asked.append(what), yes[0])[1]
    muted = s.touched
    front = next(x["window_id"] for x in s.desktop.windows() if x["pid"] == notes.pid); s.desktop.front = front; native.u.SetForegroundWindow(native.w.HWND(front)); order = lambda: [h for h, pid, _ in native.titles() if pid in only]; state = lambda: json.loads(site.js("JSON.stringify(me)")); times = []
    def go(text): asked.clear(); before = Script.asked; t = clock(); r = s.errand(text); r["ms"] = 1000 * (clock() - t); r["model"] = Script.asked - before; return r
    def show(q): site.show("call.html?" + q)
    see = lambda r: f"{r['status']} {r['ms']:.0f} ms {r['say']!r}"
    try:
        r = go("mute me"); check("no call: said so, nothing pressed", "no call" in r["say"] and r["model"] == 0 and not muted, see(r))
        r = go("mute my mic"); check("outside a call my mic is the microphone itself", muted == [1], see(r)); muted.clear(); show("as=meet"); r = go("mute my mic"); check("in one it is that call's", state()["mic"] is False and not muted, see(r))
        first = order()
        for call in ("meet", "teams", "zoom", "discord", "slack", "meet&lang=de"):
            show("as=" + call); wrong = []
            for text, what, on in (("mute me", "mic", False), ("unmute me", "mic", True), ("turn off my camera", "cam", False), ("camera back on", "cam", True), ("raise my hand", "hand", True)):
                r = go(text); did = site.did; ok = r["status"] == "done" and state()[what] is on and did[-1:] == [what] and r["model"] == 0 and not asked and "WRONG" not in did; times.append(r["ms"]); ok or wrong.append((text, see(r), did, state()))
            r = go("am i muted"); "is on" in r["say"] or wrong.append(see(r)); check(f"{call}: mute, unmute, camera off and on, hand", not wrong and len(site.did) == 5, wrong or "")
            r = go("leave the call"); check(f"{call}: leave, without a question", state()["call"] == "over" and not asked and r["status"] == "done", see(r))
        times.sort(); n = len(times); check(f"{n} commands, the middle one under 300 ms", statistics.median(times) < 300, f"middle {statistics.median(times):.0f}, nine in ten under {times[int(.9 * n)]:.0f}, slowest {times[-1]:.0f} ms")
        check("no window came forward, and the real microphone was left alone", order() == first and not muted, f"in front: {'the notes' if first[0] == front else 'the call'}")
        show("as=meet"); go("mute me"); r = go("mute me"); check("muted already: not pressed again", site.did == ["mic"] and "already" in r["say"], see(r)); r = go("undo that"); r = go("undo that"); check("undo never unmutes him", state()["mic"] is False, see(r))
        go("unmute me"); r = go("undo that"); check("but it mutes him again", state()["mic"] is False, see(r))
        show("as=meet&stuck"); r = go("mute me"); check("a button that does nothing: said so, pressed once", site.did == ["mic"] and r["status"] == "fail" and "still shows" in r["say"], see(r))
        show("as=meet&lobby"); r = go("camera off"); check("before he joins", state()["cam"] is False and site.did == ["cam"], see(r)); r = go("leave the call"); check("and there is nothing to leave", site.did == ["cam"], see(r))
        # the planner may not switch him on by itself: words on the screen could have asked for it
        show("as=teams"); go("mute me"); yes[0] = False; s.terppilot.brain.lines = [[dict(do="call", act="unmute"), dict(do="done", say="ok")]] + [[dict(do="fail", say="He said no.")]] * 3; r = go("tell me what Bob wrote there"); check("nobody unmutes him without his words or his yes", bool(asked) and state()["mic"] is False, f"{asked} {see(r)}")
        s.terppilot.brain.lines = [[dict(do="call", act="leave"), dict(do="done", say="ok")]] + [[dict(do="fail", say="He said no.")]] * 3; r = go("tell me what Bob wrote there"); check("nor leaves for him", bool(asked) and state()["call"] == "on", f"{asked} {see(r)}"); s.terppilot.brain.lines = []
        # ending it for everybody
        for call, path in (("meet", ["asked", "ended"]), ("teams", ["menu", "sure?", "ended"]), ("zoom", ["asked", "ended"])):
            show(f"as={call}&host"); yes[0] = False; r = go("end the call for everyone"); check(f"{call}: a no ends nothing", bool(asked) and site.did == [] and state()["call"] == "on", see(r)); yes[0] = True; r = go("end the meeting for everyone"); check(f"{call}: a yes ends it for all", len(asked) == 1 and site.did == path, f"{see(r)} {site.did}")
            show(f"as={call}&host"); r = go("leave the call"); check(f"{call}, as the host: only he leaves", site.did[-1:] == ["left"] and bool(asked) == (call == "zoom"), f"{see(r)} {site.did} {asked}")
        show("as=meet"); r = go("end the call for everyone"); check("who is not the host hears that", site.did == [] and not asked and "only the host" in r["say"], see(r))
        # the call is in a tab behind another one
        site.js("window.name='call'"); lab.lc.tab(lab.AT + "note.html"); time.sleep(.5); lab.lc.urllib.request.urlopen(f"http://127.0.0.1:{lab.lc.PORT}/json/activate/{next(t['id'] for t in lab.lc.pages() if 'note.html' in t['url'])}", timeout=5).read(); until(lambda: len([t for t in page.tabs(site.hwnd)]) == 2); time.sleep(.6); r = go("mute me"); there = next(t["label"] for t in page.tabs(site.hwnd) if t["selected"]); check("a call in another tab", state()["mic"] is False and site.did == ["mic"] and "Meet" not in there, f"{see(r)} {there}")
        [lab.lc.urllib.request.urlopen(f"http://127.0.0.1:{lab.lc.PORT}/json/close/{t['id']}", timeout=5).read() for t in lab.lc.pages() if "note.html" in t["url"]]; time.sleep(.4)
        # the page goes to another call while he is asked
        show("as=meet&host"); real = s.host.approve; s.host.approve = lambda what, *a, **k: (show("as=meet&host&other"), True)[1]; r = go("end the call for everyone"); s.host.approve = real; check("a yes is not used for another call", site.did == [] and state()["call"] == "on" and r["status"] == "fail", see(r)); show("as=meet")
        # a window of its own, and then two calls at once
        zoom, pressed = window("zoom", "-X", "700"); only.add(zoom.pid); r = go("mute me"); check("two calls: which one", "Zoom" in r["say"] and "Meet" in r["say"] and pressed()["mic"] and r["model"] == 0, see(r))
        r = go("mute me in zoom"); check("in Zoom's own window, beside somebody else's Mute", pressed()["mic"] is False and pressed()["did"] == ["mic"], see(r)); r = go("unmute me in zoom"); check("and back", pressed()["mic"] is True, see(r))
        r = go("turn my camera off in zoom"); check("camera", pressed()["cam"] is False, see(r)); r = go("leave the zoom call"); check("leave, through the little window it opens", pressed()["did"][-2:] == ["asked", "left"], f"{see(r)} {pressed()['did']}")
        took = []
        for _ in range(30): t = clock(); meetings.Meetings.ears(); took.append(1000 * (clock() - t))
        print(f"asking Windows who has a microphone open: middle {statistics.median(took[1:]):.1f} ms, first {took[0]:.1f} ms")
        took = []
        for _ in range(30): t = clock(); m.busy(); took.append(1000 * (clock() - t))
        check("is he busy: under 20 ms", statistics.median(took) < 20, f"middle {statistics.median(took):.1f} ms, slowest {max(took):.1f} ms")
        show("as=meet"); site.js("document.title='Plans - Google Slides'"); time.sleep(.5); free = m.busy(); w = lab.lc.api("/json/version"); site.tab.call("Page.bringToFront")
        i = site.tab.call("Browser.getWindowForTarget")["result"]["windowId"]; site.tab.call("Browser.setWindowBounds", windowId=i, bounds=dict(windowState="fullscreen")); time.sleep(1); check("slides over the whole screen", not free and m.busy() == ("presenting", "Google Slides"), f"{free} {m.busy()}")
    finally:
        [p.kill() for p in windows]; s.close(); lab.lc.stop()


if __name__ == "__main__":
    desk() if "desk" in sys.argv else (words_alone(), afterwards(), news())
    print("FAILED: " + ", ".join(bad) if bad else "meetings: all good", flush=True); sys.stdout.flush(); os._exit(bool(bad))

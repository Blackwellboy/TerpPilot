"""Follow this video with me: a practice page with a player that behaves like YouTube's, the order desk as his own program, and somebody who takes his time.

    TERPPILOT_LAB=follow python lab/aside.py lab/follow_test.py [-v]
    TERPPILOT_LAB=follow python lab/aside.py lab/follow_test.py real [address]      one public video and the real planner, to print: its steps, and where the first three stop

The page has its own words, an advert, a clock that stands still while its buttons are hidden, and it writes down when it played and when not. There is no model: the plan and
the guide's answers are scripts. His words, the video's player, the pointer and the noticing are the real ones. What counts is what the page and the order desk say afterwards.
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, shutil, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import follow, listen
SLOW = 3 if os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" else 1          # those machines take longer for everything
P, good, bad = time.perf_counter, 0, 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


# ---- what needs no window ---------------------------------------------------------
def fullscreen():
    from types import SimpleNamespace as Fake
    page = follow.page
    url = "https://www.youtube.com/watch?v=" + "a" * 11
    panel = lambda n: Fake(CurrentClassName="browserSidebarContainer deck-selected", GetRuntimeId=lambda: (2, n))
    doc = lambda part: Fake(CurrentClassName="", parent=part, GetCurrentPropertyValue=lambda _: url)
    original, other = doc(panel(11)), doc(panel(12))
    root = Fake(front=original)
    client = Fake(ElementFromHandle=lambda h: root, CompareElements=lambda a, b: a is b,
                  RawViewWalker=Fake(GetParentElement=lambda e: e.parent))
    window = Fake(fox=True, doc=original, at=dict(window_id=5), staying=lambda: lambda: None)
    window.still_there = lambda: page.Page.still_there(window)
    t = follow.Together.__new__(follow.Together)
    t.window, t.hwnd, t.tab, t.key, t.on = window, 5, 7, "a" * 11, True
    calls = []
    t.player = Fake(press=lambda play: calls.append(play))
    t.host = Fake(listen=Fake(seek=lambda w, at, still: still() or calls.append(at)))
    t.certain = lambda: None
    def attempts():
        calls.clear()
        for act in (lambda: t.press(True), lambda: t.jump(5), t.still):
            try: act()
            except follow.Stop: pass
        return list(calls)
    was = page.client, page.showing, page.tabs
    try:
        page.client, page.showing = lambda: client, lambda root, hwnd: root.front
        strip = []
        page.tabs = lambda h: strip
        t.origin = t.player_id()
        expected = [True, False, 5, False]
        check("Firefox fullscreen: hidden tabs, same visible holder permits play, seek and pause", attempts() == expected, calls)
        strip = [dict(id=7, selected=False)]
        check("while Firefox rebuilds its strip the holder still identifies the lesson", attempts() == expected, calls)
        strip = [dict(id=8, selected=True)]
        check("a different selected tab overrides even a still visible holder", not attempts(), calls)
        root.front = other
        strip = [dict(id=7, selected=True)]
        check("a stale selection cannot override another visible document", not attempts(), calls)
        strip = []
        check("a stale document of the same video cannot stand for the one showing", not attempts(), calls)
        window.doc = other
        check("a fresh read of another tab cannot replace the original holder", not attempts(), calls)
        root.front = window.doc = doc(panel(11))
        check("a refreshed document in the original holder still works", attempts() == expected, calls)
        root.front = window.doc = original
        t.tab = None                              # the lesson began already in fullscreen
        t.origin = t.player_id()
        check("a lesson begun in fullscreen stays on its holder", attempts() == expected, calls)
        root.front = window.doc = other
        check("a lesson begun in fullscreen does not move to a duplicate", not attempts(), calls)
        root.front = window.doc = original
        original.parent.CurrentClassName = "browserSidebarContainer"
        check("a covered holder cannot authorize a button or seek", not attempts(), calls)
        t.origin = t.player_id()
        original.parent.CurrentClassName += " deck-selected"
        check("no holder at the start: the URL alone never proves identity", not attempts(), calls)
    finally:
        page.client, page.showing, page.tabs = was


def changed_lesson():
    """The duplicate has the same title, address and length. Switch at the last possible moment."""
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    key = "a" * 11
    url = "https://www.youtube.com/watch?v=" + key
    step = '{"from":"0:01","to":"0:08","say":"Fold the paper."}\n'
    live = Fake(tab=7, url=url, events=[])
    window = Fake(at=dict(window_id=5), doc=Fake(GetCurrentPropertyValue=lambda _: url), url=url,
                  title="Origami", fox=False, open_tab=lambda: live.tab)
    def lesson():
        live.tab, live.url, live.events = 7, url, []
        t = follow.Together.__new__(follow.Together)
        t.window, t.hwnd, t.tab, t.key, t.origin = window, 5, 7, key, None
        t.on, t.planning, t.why, t.steps, t.n = True, True, "", [], 0
        t.place, t.app, t.orders, t.at, t.spoken = None, None, [], 0, []
        t.windows = lambda: {}
        t.host = Fake(log=lambda *a, **k: None, desktop=Fake(known=lambda _: None), addons={},
                      push=lambda **kw: live.events.append(kw["say"]), say=live.events.append)
        t.host.listen = Fake(captions=lambda w, n: [(0, "fold"), (20, "end")], script=lambda w, n: "fold")
        return t
    def try_it(action):
        try: return action()
        except follow.Stop: return None
    with patch.object(follow.page, "client", lambda: None), patch.object(follow.page, "address", lambda h: live.url), \
         patch.object(follow.page, "tabs", lambda h: [dict(id=live.tab, selected=True)]):
        for when in ("captions", "words", "brain", "reply", "unchanged"):
            t = lesson()
            def ask(text, feed, *, before=None):
                if when == "brain": live.tab = 8       # the model was still warming up
                if before: before()
                live.events.append("asked")
                if when == "reply": live.url = url.replace(key, "b" * 11)
                feed('{}\n' + step)
            t.host.brain = lambda name: Fake(ask=ask)
            def captions(w, n):
                if when == "captions" or when == "words" and not n: live.tab = 8
                return [(0, "fold"), (20, "end")]
            t.host.listen.captions = captions
            t.plan()
            check("plan interrupted at " + when if when != "unchanged" else "unchanged lesson gets its plan",
                  (live.events == (["asked"] if when in ("unchanged", "reply") else [])
                   and bool(t.steps) == (when == "unchanged") and bool(t.why) == (when != "unchanged")
                   and (when != "words" or not t.spoken)),
                  (live.events, t.steps, t.why, t.spoken))
        f = follow.Follow(t.host)
        f.video = t
        check("current lesson can give its step", "Fold the paper." in f.around() and "Fold the paper." in f.serve(dict(act="where"), window))
        live.tab = 8
        check("a paused lesson on the old tab cannot supply the current step",
              not f.around() and not try_it(lambda: f.serve(dict(act="where"), window)))
        t.orders = follow.deque(["next"])
        live.events.clear()
        t.told = True
        try_it(lambda: t.wait(t.steps[0]))
        check("a queued next cannot show the old step after the tab changes", not live.events, live.events)
        live.events.clear()
        live.tab = 7
        t.orders.clear()
        t.player = Fake(look=lambda fully: True, playing=False)
        def switched(_):
            if live.tab == 8: t.orders.append("next")       # no loop if it misses the change
            live.tab = 8
        with patch.object(follow, "time", Fake(perf_counter=lambda: 1, sleep=switched)), \
             patch.object(follow.page, "u", Fake(IsWindow=lambda h: True)):
            order = try_it(lambda: t.wait(t.steps[0]))
        check("a tab change while paused ends the wait before the next command",
              order is None and live.events == ["Fold the paper."], (order, live.events))
        f.host.addons = dict(listen=1)
        f.find = lambda w: w
        with patch.object(follow, "Player", lambda w: Fake(look=lambda: True)), \
             patch.object(follow, "Together", lambda host, w: w):
            for owner, tab in ((5, 7), (5, 8), (6, 7)):
                live.tab, f.video, t.on = tab, t, True
                found = Fake(at=dict(window_id=owner), url=url, open_tab=lambda: tab)
                result = f.serve({}, found)
                same = owner == 5 and tab == 7
                check(f"repeat follow on window {owner}, tab {tab}",
                      (f.video is t and result and t.on) if same else (f.video is found and not result and not t.on))
        for when in ("unchanged", "tab", "stop"):
            t = lesson()
            t.player = Fake(press=lambda play: live.events.append("play" if play else "pause"))
            t.certain = lambda: None
            box = Fake(left=0, right=200, top=0, bottom=10)
            bar = Fake(CurrentBoundingRectangle=box), Fake(CurrentMinimum=0, CurrentMaximum=20)
            def hover(*xy):
                if xy and when == "tab": live.tab = 8
                if xy and when == "stop": t.stop()
            window.hover, window.tap = hover, lambda x, y: live.events.append((live.tab, x, y))
            t.host.listen.seek = listen.Listen.seek.__get__(t.host.listen)
            t.host.listen.bar, t.host.listen.arrived = lambda w: bar, lambda *args: True
            try_it(lambda: t.jump(5))
            expected = ["pause", (7, 50, 5)] if when == "unchanged" else ["pause"]
            check("seek after hover: " + when, live.events == expected, live.events)


def plain():
    fullscreen()
    changed_lesson()
    f = follow.Follow(type("H", (), dict(addons={}))())
    act = lambda x: (f.quick(x, None) or {}).get("act")
    starts = ("follow this video with me", "follow along with this tutorial with me", "let's do this tutorial together", "go through this video with me step by step", "pause the video after each step", "walk me through this recipe step by step", "help me follow this lesson one step at a time")
    check("the ways to ask for it", all(f.quick(x, None) == dict(do="follow") for x in starts), [x for x in starts if not f.quick(x, None)])
    others = ("next", "again", "follow this channel", "watch this video", "follow the link", "summarize this video", "stop the video", "do this", "done", "play it again")
    check("and what is something else", not any(f.quick(x, None) for x in others), [x for x in others if f.quick(x, None)])
    f.host.addons = dict(listen=1); f.host.listen = type("L", (), dict(tube=lambda self, w: True))()        # a video is showing: then "follow this video" alone is enough, and "watch this video" still is not
    seen = {x: bool(f.quick(x, None)) for x in ("follow this video", "do this tutorial", "watch this video", "watch this video with me", "go through this video", "watch this video with me step by step")}
    check("only to watch it, or to go through it, is not to follow it", list(seen.values()) == [True, True, False, False, False, True], seen); f.host.addons = {}
    f.video = type("V", (), dict(on=True))()
    said = {"next": "next", "okay done": "next", "i did it": "next", "keep going": "next", "again": "again", "play that again": "again", "show me that step again": "again", "go back a step": "back", "skip this one": "skip", "which step are we on": "where",
            "how many steps are left": "where", "just let it play": "leave", "stop following the video": "end", "why": None, "do it for me": None, "open the next tab": None, "nothing happened": None, "play some music": None, "next video": None}
    check("his words on the way", all(act(x) == want for x, want in said.items()), {x: act(x) for x, want in said.items() if act(x) != want})
    replay = follow.Together.__new__(follow.Together)
    replay.at, replay.since, replay.rate, replay.spoken, replay.taken = 0, 100, 1, [(6, "next")], {0}
    replay.jump = lambda at: None
    check("a second next at the same time is his", replay.says("next", 106) is None)
    replay.obey("again", dict(a=2))
    check("when he replays the step the video says next again", replay.says("next", 106) == 0)
    worded = "Transcript\nSearch transcript\nChapter 1: Start\n0 seconds\nhello there\n8 seconds\nopen the menu\n1 minute, 5 seconds\npress save\n1 hour, 2 minutes, 3 seconds\nbye"
    check("a transcript that spells its times", listen.lines(listen.shown(worded), 0) == [[0, "hello there"], [8, "open the menu"], [65, "press save"], [3723, "bye"]], listen.shown(worded))
    check("and one that does not", listen.lines(listen.shown("0:00\nhello\n0:31\nwait\n1:05\nsave it"), 0) == [[0, "hello"], [31, "wait"], [65, "save it"]])
    t = listen.Player.times
    check("the player's clock, in other languages too", (t("0 Minutes 19 Seconds of 23 Minutes 27 Seconds"), t("1 Stunde 2 Minuten 3 Sekunden von 2 Stunden 0 Minuten 0 Sekunden"), t("Chapter 3 of 9"), t("Play (k)")) == ((19, 1407), (3723, 7200), None, None))
    T = follow.Together.__new__(follow.Together); T.steps, T.rows = [], [[0, "a"], [50, "b"]]
    for a, b, say in (("0:05", "0:15", "one"), ("0:10", "0:12", "inside the first"), ("0:14", "0:30", "two"), ("0:40", "0:35", "backwards"), ("0:45", "9:00", "to the end"), ("5:00", "6:00", "past the end"), ("x", "0:50", "no time")): T.add({"from": a, "to": b, "say": say})
    check("only steps whose times make sense", [(s["a"], s["to"], s["say"]) for s in T.steps] == [(5, 15, "one"), (15, 30, "two"), (45, 80, "to the end")], T.steps)
    from types import SimpleNamespace as Fake
    calls = []
    T.key, T.lengths, T.on, T.hwnd, T.tab, T.origin = "a" * 11, {45}, True, 5, 7, None
    T.window = Fake(doc=Fake(GetCurrentPropertyValue=lambda prop: "https://www.youtube.com/watch?v=" + "b" * 11))
    T.player = Fake(ad=False, long=45, look=lambda fully: True, press=lambda play: calls.append(play) or True)
    T.host = Fake(listen=Fake(seek=lambda w, at, still: still() or calls.append(at)))
    T.certain = lambda: None
    page = follow.page
    was = page.address, page.tabs, listen.Player.look, listen.invoke
    def try_it(act):
        try: act()
        except follow.Stop as e: return str(e)
    try:
        page.address = lambda hwnd: page.address_of(T.window.doc)
        page.tabs = lambda hwnd: [dict(id=tab, selected=True)]
        tab = T.tab
        for act in (T.go, lambda: T.jump(5), T.still): try_it(act)
        check("another video of the same length is neither played, moved nor paused", not calls, calls)
        T.window.doc.GetCurrentPropertyValue = lambda prop: "https://www.youtube.com/watch?v=" + T.key + "&t=4"
        T.go(); T.jump(5)
        check("the same video at another time is still his", calls == [True, False, 5], calls)
        tab = 8
        calls.clear()
        for act in (T.go, lambda: T.jump(5), T.still): try_it(act)
        check("the old document still answers but another tab shows the very same video", not calls, calls)
        tab = T.tab
        T.on = False
        T.still()
        check("Stop can still pause the original video", calls == [False], calls)
        calls.clear()
        T.on = True
        T.player.press = lambda play: T.stop() or True
        try_it(lambda: T.jump(6))
        check("Stop during the pause prevents the seek", not calls, calls)
        T.on, T.player = True, follow.LessonPlayer(T.window, T.check_video)
        def looked(player, fully=True):
            player.button, player.playing = object(), False
            T.stop()
            return player
        listen.Player.look, listen.invoke = looked, calls.append
        try_it(lambda: T.press(True))
        check("Stop during the button lookup prevents play", not calls, calls)
        T.on, T.at, T.player = True, 12, Fake(look=lambda fully: None, at=None)
        check("a missing clock does not reset progress to the beginning", try_it(lambda: follow.Together.certain(T)) and T.at == 12, T.at)
        T.on, T.planning, T.why, T.at, T.late = True, False, "The plan was interrupted.", 15, False
        T.host.say = lambda text: None
        T.steps, T.play_to, T.wait, T.go = T.steps[:1], lambda end: None, lambda step: None, lambda: calls.append("play")
        check("one streamed step and a broken plan: no success or automatic resume", try_it(lambda: T.lead(0)) == T.why and not calls, calls)
        T.jump = calls.append
        check("no rewind when only the steps before his place arrived", try_it(lambda: T.lead(20)) == T.why and not calls, calls)
    finally:
        page.address, page.tabs, listen.Player.look, listen.invoke = was
    T.hwnd, T.place, T.on, T.orders, T.typed, came = 5, follow.native.u.GetDesktopWindow(), True, [], True, []; was, begun = (follow.shared, getattr(follow, "habits", None) and follow.habits.by_hand), P()
    T.host = type("H", (), dict(desktop=type("D", (), dict(windows=lambda self: [dict(window_id=5)], front_of=lambda self, x: came.append(P() - begun)))()))()
    follow.shared = lambda a, b: 1.0
    if was[1]: follow.habits.by_hand = lambda hwnd: P() - begun < .6
    T.front(5); follow.shared = was[0]
    if was[1]: follow.habits.by_hand = was[1]
    check("while he is still writing, the video does not come in front of him", came and came[0] > .5, came)


plain()
if not os.environ.get("TERPPILOT_LAB"):
    print(f"{good}/{good + bad}, and the rest runs through lab/aside.py"); sys.exit(bool(bad))

# ---- the windows ------------------------------------------------------------------
import http.server
import guide, guide_test as gt, guide_words_test as gw, lab_chrome as lc, native, page
from desktop import Desktop; from hands import Hands; from listen import Listen
lines, one = gw.lines, gw.one


class Brain(gw.Brain):
    def ask(self, *args, before=None, **kwargs):
        if before: before()
        return super().ask(*args, **kwargs)
DESK = [(0, "hi and welcome, in this video we take an order with the order desk"), (5, "first press new order at the bottom left"), (10, "and the form on the right is empty now"), (13, "click customer and type Maya Chen"), (17, "then the item, that is a desk lamp"), (21, "she wants three so quantity is three"),
        (25, "tick gift wrap because it is a present"), (29, "now press print label at the bottom"), (33, "in the notes write call first"), (37, "and press save order"), (41, "that is it, thanks for watching")]
SOUP = [(0, "today we cook a tomato soup"), (3, "cut two onions into small cubes"), (18, "fry them in butter for five minutes"), (24, "add the tomatoes and a glass of water"), (30, "enjoy and see you next week")]
TUBE = """<!doctype html><meta charset=utf-8><title>__TITLE__ - YouTube</title><style>body{font:16px system-ui;margin:0 20px}#player{position:relative;width:900px;height:420px;background:#222;color:#fff}.up #bar,.up #time{opacity:1}#bar{position:absolute;left:12px;right:12px;bottom:44px;height:8px;background:#777;opacity:0}#time{opacity:0;margin-left:60px}#side{position:absolute;left:940px;top:20px;width:380px;height:460px;overflow:auto}</style>
<div id=player><div id=bar class=ytp-progress-bar role=slider tabindex=0 aria-label="Seek slider" aria-valuemin=0 aria-valuemax=__LONG__ aria-valuenow=0></div><span id=ad></span><span id=controls></span></div>
<h1>__TITLE__</h1><button>Subscribe</button><div role=tablist><button role=tab id=t1 aria-selected=true>Related</button><button role=tab id=t2 aria-selected=false aria-label="Description, keyboard shortcut (Shift + 2)">Description</button></div><div id=side><p>Other videos</p></div><h2>214 Comments</h2><p>great video, 0:12 made me laugh</p>
<script>let LONG=__LONG__;const T=__T__,Q=new URLSearchParams(location.search),$=i=>document.getElementById(i),RATE=+(Q.get('rate')||1);let at=+(Q.get('t')||'0').replace('s',''),t0=performance.now(),plays=true,up=0,ads=(Q.get('ad')||'').split(',').map(Number),ad=ads.shift(),shown=0;
const S=window.S={clicks:[],log:[]},now=()=>Math.min(ad||LONG,at+(plays?(performance.now()-t0)/1000*(ad?1:RATE):0));S.now=now;S.ad=()=>ad;S.plays=()=>plays;
const say=s=>`${Math.floor(s/60)} Minutes ${Math.floor(s%60)} Seconds`;
function draw(){$('ad').innerHTML=ad?'<button class="ytp-ad-button ytp-ad-button-link">My Ad Center</button>':'';$('controls').innerHTML='<button id=play class="ytp-play-button ytp-button"></button><button id=time class="ytp-time-contents"></button>';shown=now();label()}
function label(){$('play').setAttribute('aria-label',(plays?'Pause':'Play')+' (k)');$('time').setAttribute('aria-label',say(shown)+' of '+say(ad||LONG))}
function set(x){at=now();t0=performance.now();plays=x;S.log.push([x,at,Date.now()/1000,!!ad]);if(!x)shown=at;label()}
draw();S.log.push([true,at,Date.now()/1000,!!ad]);
$('player').onmousemove=()=>{up=performance.now();$('player').className='up'};
setInterval(()=>{if(ad&&now()>=ad){ad=ads.shift()||0;at=0;t0=performance.now();draw();if(ad){const badge=$('ad').innerHTML;$('ad').innerHTML='';setTimeout(()=>{if(ad)$('ad').innerHTML=badge},700)}return}if(!ad&&plays&&now()>=LONG)set(false);if(performance.now()-up>3000)$('player').className='';else if(plays){shown=now();label()}},100);
$('bar').onclick=e=>{const r=$('bar').getBoundingClientRect();at=LONG*(e.clientX-r.left)/r.width;t0=performance.now();shown=at;label();$('bar').setAttribute('aria-valuenow',Math.floor(at));S.log.push(['seek',at,Date.now()/1000])};
const words=a=>{const m=Math.floor(a/60),s=a%60;return(m?`${m} minute${m>1?'s':''}`+(s?', ':''):'')+(s||!m?`${s} second${s==1?'':'s'}`:'')},about='<p>All about it.</p><button id=more aria-label="...more ">...more</button>';
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.id=='play')return set(!plays);S.clicks.push(b.id);
if(b.role=='tab'){for(const x of['t1','t2'])$(x).setAttribute('aria-selected',x==b.id);$('side').innerHTML=b.id=='t1'?'<p>Other videos</p>':about+'<button id=tr>Show transcript</button>'}
if(b.id=='tr'){$('side').innerHTML='<h2>Transcript</h2><button aria-label="Transcript settings">:</button><button id=shut aria-label="Close">x</button><input aria-label="Search transcript"><h3>Chapter 1: Start</h3><div id=rows></div>';setTimeout(()=>{$('rows').innerHTML=T.map(([a,t])=>`<div role=button tabindex=0><div>${words(a)}</div><div>${t}</div></div>`).join('')},400)}
if(b.id=='shut')$('side').innerHTML=about+'<button id=tr>Show transcript</button>'});</script>"""
STEPS = [("0:05", "0:12", "Press New order.", "New order"), ("0:13", "0:17", "Type Maya Chen as the customer.", "Customer"), ("0:17", "0:21", "Type Desk lamp as the item.", "Item"), ("0:21", "0:25", "Set the quantity to 3.", "Quantity"),
         ("0:25", "0:29", "Tick Gift wrap.", "Gift wrap"), ("0:29", "0:33", "Press Print label.", "Print label"), ("0:33", "0:37", "Write Call first in the notes.", "Notes"), ("0:37", "0:41", "Press Save order.", "Save order")]


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        talk, title, long = (SOUP, "Onion soup", 34) if "onion" in s.path else (SOUP, "Tomato soup", 34) if "soup" in s.path else (DESK, "How to take an order", 45)
        body = TUBE.replace("__T__", json.dumps(talk)).replace("__TITLE__", title).replace("__LONG__", str(long)).encode()
        s.send_response(200); s.send_header("Content-Type", "text/html"); s.send_header("Content-Length", str(len(body))); s.end_headers(); s.wfile.write(body)
    def log_message(s, *a): pass


def planner(text):
    n = re.search(r'\[(\d+)\] [^\n]*"Order Desk"', text)
    if "Onion soup" in text: return lines({}, *({"from": a, "to": b, "say": s} for a, b, s in (("0:04", "0:09", "Peel the onions."), ("0:10", "0:14", "Cut them."), ("0:18", "0:59", "Fry them."))))
    if "tomato soup" in text: return lines({}, *({"from": a, "to": b, "say": s} for a, b, s in (("0:03", "0:17", "Cut two onions into small cubes."), ("0:18", "0:24", "Fry them in butter."), ("0:24", "0:30", "Add the tomatoes and a glass of water."))))
    return lines(dict(window=int(n[1])) if n else dict(app="Order Desk"), *({"from": a, "to": b, "say": s, "press": p} for a, b, s, p in STEPS))


def pointer(text):
    """The guide's brain: this one step, and the end foreseen."""
    goal = re.search(r'Goal: "([^"]*)"', text)[1]; label = next(p for *_, s, p in STEPS if s == goal); done = dict(then=dict(end="Good."))
    if label == "Print label": return lines(dict(stuck="Your order desk has no Print label button."))
    what = {"Customer": "Maya Chen", "Item": "Desk lamp", "Quantity": "3", "Notes": "Call first"}.get(label)
    aside = dict(tell="That was Duplicate, not Gift wrap.") if "something else" in text else {}
    if what and f'"{label}" = "{what}"' in text or label == "Save order" and "Saved: Maya Chen" in text: return lines(dict(end="Good."))
    return lines(dict(on=one(text, label), act="type" if what else "click", **(dict(text=what) if what else {}), say=goal, **aside), {}, done)


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=server.serve_forever, daemon=True).start(); base = f"http://127.0.0.1:{server.server_port}"
    seen = listen.video_id; listen.video_id = follow.video_id = lambda url: re.search(r"v=(\w+)", url)[1] if "/watch" in (url or "") else None       # the practice page takes YouTube's place
    real = Hands("followlab"); web = gt.Web(real, base + "/watch?v=order"); d = Desktop(real, only={web.pid}); d.front = web.hwnd
    leads = Brain(lambda text: "done"); S = gw.Session(real, d, leads); H = S.host; H.minds = dict(art=Brain(planner, .5), deep=Brain(pointer, .5), fast=Brain(pointer, .3))
    L = Listen(H); L.fetch = lambda key: []; F = follow.Follow(H)
    order = dict(H.addons, listen=L, follow=F, guide=guide.Guide(H)); H.addons.clear(); H.addons.update({k: order[k] for k in ("follow", *(x for x in order if x != "follow"))})
    js, points = web.js, lambda: [x for _, x, _ in H.draw_.points]

    def until(ok, wait=8.0):
        end = P() + wait
        while P() < end:
            if ok(): return True
            time.sleep(.02)
        return False

    def live():
        """A real page: nothing is pressed there but play, its line and what opens the transcript."""
        import host as hosts
        listen.video_id = follow.video_id = seen; H.minds = dict(art=hosts.Mind("thinker"), deep=Brain(pointer), fast=Brain(pointer))
        truth = lambda: js("(v=>[!v.paused,v.currentTime,v.duration,!!document.querySelector('.ad-showing')])(document.querySelector('video'))")
        web.go(next((x for x in sys.argv if x.startswith("http")), "https://www.youtube.com/watch?v=mMOe32zFaHU"), 6); until(lambda: (truth() or [0, 0, 0])[2], 40); time.sleep(3); print("page:", truth()); t = P(); print(S.errand("follow this video with me")["say"]); v = F.video
        until(lambda: v.steps, 60); print(f"first step after {P() - t:.1f} s"); until(lambda: not v.planning, 60); print(f"all after {P() - t:.1f} s, app {v.app!r}, {len(getattr(v, 'rows', []))} rows, {v.why} {S.said}"); [print("     ", x) for x in v.steps]
        for i in range(3):
            if i >= len(v.steps): break
            end = v.steps[v.n]["to"]; until(lambda: truth()[0] and not truth()[3], 200); n = v.n; until(lambda: (lambda x: not x[0] and not x[3] and abs(x[1] - end) < 3)(truth()), 150); at = truth()
            print(f"step {n + 1} ends at {end}, it stands at {at[1]:.1f}, clock {v.at}, player's class {[v.player.runs(x) for x in ('Play (k)', 'Pause (k)', 'Spela (k)')]}"); time.sleep(1); t = P(); S.errand("next"); until(lambda: truth()[0], 5); print(f"   on again {P() - t:.2f} s after \"next\"")
        print("while it plays:", v.player.runs("Pausa det (k)"), "| said:", S.said); S.errand("stop following the video")
    halts = lambda: [(at, t) for x, at, t, ad in js("S.log.filter(x=>x[0]!=='seek')") if not x and not ad]
    begins = lambda: [t for x, at, t, ad in js("S.log.filter(x=>x[0]!=='seek')") if x]

    desk = gt.Desk("follow"); d.only.add(desk.pid)
    try:
        if "real" in sys.argv: return live()
        # ---- with his own program ----
        until(lambda: js("!!window.S")); mine = next(x["window_id"] for x in d.windows() if x["pid"] == desk.pid); d.front = web.hwnd
        box = lambda label: next(r for r in (lambda v: (setattr(page.Known.of(mine), "woken", True), v.steady())[1])(page.Page(None, 0, mine)).body if r["label"].startswith(label) and r["role"] != "Text")["at"]

        def press(label, text=None):
            d.front = mine                              # his click brings his window up
            b = box(label); x, y = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2; h = page.u.WindowFromPoint(native.w.POINT(x, y)); page.Page(None, 0, h).tap(x, y)
            if text: time.sleep(.1); native.send(h, 0xB1, 0, -1); page.Page(None, 0, h).chars(text)
        t = P(); S.errand("follow this video with me"); check("he asks, and it answers at once", F.going() and P() - t < 1.5 * SLOW, (P() - t, S.said)); v = F.video
        check("the video stands still while it thinks", until(lambda: not js("S.plays()"), 1.5) or len(halts()) > 0, js("S.log"))
        check("its plan has eight steps", until(lambda: len(v.steps) == 8, 12), (v.steps, v.why)); check("the page is as it was", until(lambda: js("$('t1').getAttribute('aria-selected')") == "true" and js("S.clicks.join()") == "t2,tr,shut,t1", 3), js("S.clicks.join()"))
        plan = H.minds["art"].asked[0]; check("the plan got the words with their times and his windows", "[0:13] click customer" in plan and "Order Desk" in plan and "YouTube" not in plan.split("by number:")[1].split("Answer with")[0], plan[-1500:])
        late, back, ahead, slow = [], [], [], [3, 2, 4, 2, 3, 0, 6, 2]
        for i, (_, end, say, label) in enumerate(STEPS):
            end = listen.seconds(end); ok = until(lambda: not js("S.plays()") and js("S.now()") >= end - 1.3, 16); at = js("S.now()")
            if not ok: check(f"it stops after step {i + 1}", False, (at, S.said, js("S.log"))); break
            late.append(round(at - end, 2)); ahead.append(v.n)
            if label == "Print label":
                check("a button that is not in his window is said, and it waits for him", until(lambda: any("no Print label" in x for x in S.said), 5) and until(lambda: any("Say next" in x for x in S.said), 2) and not time.sleep(1) and not js("S.plays()"), S.said)
                r = S.errand("which step are we on"); check("where he is", "Step 6 of 8" in r["say"], r); t = time.time(); S.errand("next")
            else:
                shown = until(lambda: points()[-1:] == [label], 5); shown or check(f"step {i + 1} is pointed at in his window", False, (points(), S.said)); i == 1 and check("the number on it is the video's", v.host.guide.lesson.no == 2)
                end = P() + slow[i]
                while P() < end: time.sleep(.05); js("S.plays()") and check("it waits until he did it", False, js("S.log"))
                if label == "Gift wrap":
                    n = len(S.said); press("Duplicate"); check("the wrong button is noticed", until(lambda: any("not Gift wrap" in x for x in S.said[n:]), 6), S.said[n:]); check("and the video still waits", not js("S.plays()"))
                what = {"Customer": "Maya Chen", "Item": "Desk lamp", "Quantity": "3", "Notes": "Call first"}.get(label)
                if label == "Save order": d.front = web.hwnd; S.did = []; S.errand("do the rest for me")         # with the video in front
                else: press(label, what)
                if what: page.u.PostMessageW(native.w.HWND(page.u.WindowFromPoint(native.w.POINT(*[(a + b) // 2 for a, b in zip(box(label)[:2], box(label)[2:])]))), 0x100, 9, 0)
                t = time.time()
            on = until(lambda: js("S.plays()"), 8); back.append(round(begins()[-1] - t, 2) if on else None)
            if not on: check(f"the video goes on after step {i + 1}", False, (points(), S.said[-4:]))
        print("      stopped, seconds after the step's end:", late, "\n      playing again, seconds after he did it:", back)
        check("stopped within a second of the step's end, 8 of 8", len(late) == 8 and max(map(abs, late)) <= 1, late)
        check("playing again within a second after a press or a word, 3 of 3", len(back) == 8 and all(back[i] is not None and back[i] <= 1 for i in (0, 4, 5)), back)
        check("never ahead of him", ahead == list(range(8)), ahead)
        check("the last step, and it says so", until(lambda: "That was the last step." in S.said and not F.going(), 4), S.said); state = desk.state(); check("his order is right", any(o["customer"] == "Maya Chen" and o["item"] == "Desk lamp" and o["qty"] == 3 and o["gift"] and o["notes"] == "Call first" for o in state["orders"]), state)
        check("\"do the rest\" does this one step in his window, and the video's words never become a request", len(S.did) == 2 and "Save order" in S.did[1] and "Do the rest" not in S.did[1], S.did)
        check("no yes asked, no model needed", not S.held and not leads.asked, (S.held, leads.asked[-1:])); print("      said:", S.said)

        # ---- with his hands, at another speed, an advert first ----
        S.said.clear(); H.draw_.points.clear(); d.front = web.hwnd; web.go(base + "/watch?v=soup&rate=1.5&ad=5", 1); S.errand("let's do this recipe together"); v = F.video
        check("an advert first: it waits for the video itself", until(lambda: js("!S.ad()"), 9) and until(lambda: v.steps, 12), (S.said, v.why))
        check("the end of the first step, at one and a half times the speed", until(lambda: not js("S.plays()") and js("S.now()") > 15, 16) and abs(js("S.now()") - 17) <= 1.3, (js("S.now()"), js("S.log"), v.rate)); print("      at", js("S.now()"), "speed", v.rate)
        check("nothing to point at: he is told to say next", until(lambda: any("Say next" in x for x in S.said)) and not points(), S.said); time.sleep(1.5); check("and it stays there", not js("S.plays()"))
        S.errand("again"); check("again: back to where the step began", until(lambda: js("S.plays()"), 3) and js("S.now()") < 6, js("S.now()")); time.sleep(.5); was = js("S.now()"); at = lambda x: " ".join([w for t, w in v.spoken if t > x - .4][:2]); check("it knows what the video itself says at this moment, by the page's own clock", v.says(at(was), P(), .7) is not None and v.says(at(was + 12), P()) is None, (was, at(was), at(was + 12)))
        check("and it stops there again", until(lambda: not js("S.plays()") and js("S.now()") > 15, 16) and abs(js("S.now()") - 17) <= 1.3, js("S.now()"))
        check("where he is", "Step 1 of 3: Cut two onions into small cubes." in S.errand("where are we")["say"])
        time.sleep(.5); web.js("$('play').click();1"); check("he presses play himself: that is next too", until(lambda: v.n == 1, 2 * SLOW), v.n); check("and it stops after the second step", until(lambda: not js("S.plays()") and js("S.now()") > 22, 9) and abs(js("S.now()") - 24) <= 1.3, js("S.now()"))
        S.errand("go back a step"); check("a step back", until(lambda: v.n == 0 and js("S.plays()") and js("S.now()") < 7, 3), (v.n, js("S.now()")))
        S.errand("skip this one"); check("skipped", until(lambda: v.n == 1 and js("S.plays()") and 16 < js("S.now()") < 20, 3), (v.n, js("S.now()")))
        web.js("(r=>$('bar').onclick({clientX:r.left+r.width*27.6/34}))($('bar').getBoundingClientRect());1")
        check("he moves the line himself: it goes on from there", until(lambda: not js("S.plays()") and v.n == 2 and abs(js("S.now()") - 30) <= 1.3, 9), (v.n, js("S.now()"), js("S.log")))
        H.stop(); time.sleep(.5); check("stop: it is over, and the video stands still", not F.going() and not js("S.plays()") and not F.quick("next", None) and F.around() == "", js("S.plays()"))
        web.js("$('play').click();1"); time.sleep(1.5); was = js("S.now()"); L.serve(dict(do="listen", act="jump", by=-10), d.current()); check("\"back ten seconds\" while its clock stands still and it plays", abs(js("S.now()") - was + 10) < 2.5 and js("S.plays()"), (was, js("S.now()")))
        # ---- two adverts, and a moment between them when nothing says so; twice as fast, asked twice, played to the end, another video, his program gone ----
        S.said.clear(); web.go(base + "/watch?v=onion&rate=2&ad=3,5", .5); S.errand("follow this video with me"); v = F.video; r = S.errand("follow this video with me"); check("asked twice: it goes on as it was", v.on and F.video is v and "still going through" in r["say"], r); H.stop(); S.errand("follow this video with me"); v = F.video; check("stopped and asked anew while it still read: nothing is lost", v.on and until(lambda: len(v.steps) == 3, 12), (v.steps, v.why))
        check("a short first step at twice the speed is not run over", until(lambda: not js("S.plays()") and js("S.now()") > 7, 24) and not time.sleep(1.2) and v.n == 0 and abs(js("S.now()") - 9) <= 1.5 and not js("S.plays()"), (v.n, js("S.now()"), v.rate, S.said)); print("      at", js("S.now()"), "for 9")
        S.errand("next"); check("nor the second", until(lambda: not js("S.plays()") and js("S.now()") > 12, 9) and v.n == 1 and abs(js("S.now()") - 14) <= 1.5, (v.n, js("S.now()")))
        S.errand("next"); check("the last step stops before the video is over, or YouTube would go on to another one", until(lambda: v.n == 2 and not js("S.plays()") and not time.sleep(.6) and not js("S.plays()"), 14) and 31 < js("S.now()") < 33.9, (v.n, js("S.now()")))
        web.js("LONG=50;history.pushState(0,'','/watch?v=other');$('bar').onclick({clientX:0});$('play').click();1"); check("he plays another video: it lets go and says so", until(lambda: not F.going(), 5) and until(lambda: any("another video" in x for x in S.said), 2), S.said); time.sleep(1.5); check("and that one plays on", js("S.plays()"), js("S.log"))
        S.said.clear(); H.draw_.points.clear(); web.go(base + "/watch?v=order", 1); S.errand("follow this video with me"); v = F.video; until(lambda: points() == ["New order"], 25) or check("the first step is pointed at", False, (points(), S.said))
        desk.close(); check("his program is gone: said, and it waits for him", until(lambda: any("Say next" in x for x in S.said), 8) and F.going() and not js("S.plays()"), S.said); S.errand("next"); check("and next goes on without it", until(lambda: js("S.plays()"), 3) and v.n == 1, (v.n, S.said)); print("      said:", S.said); H.stop()
        # ---- what does not work is said ----
        S.said.clear(); L.known.clear(); L.panel = lambda window: []; web.go(base + "/watch?v=silent", 1); S.errand("follow this video with me"); check("a video without words: said, and it plays on", until(lambda: not F.going(), 9) and until(lambda: S.said[1:] and js("S.plays()"), 3), (S.said, js("S.log"))); print("      said:", S.said)
        web.js("document.title='News';history.replaceState(0,'','/news');1"); time.sleep(.5); r = S.errand("follow this video with me"); check("no video there: said", "no YouTube video" in str(r) + str(S.said), (r, S.said))
    except Exception:
        import traceback; traceback.print_exc(); check("ran to the end", False)
    finally:
        F.close(); H.guide.close(); d.watching = False; d.only.discard(desk.pid); desk.close()
        try:
            web.t.close()        # close the debugging socket and its client before stopping the browser
        finally:
            lc.stop(); real.close(); server.shutdown(); server.server_close()
            time.sleep(1); shutil.rmtree(lc.HOME, ignore_errors=True)
    print(f"{good}/{good + bad}"); sys.exit(bool(bad))


if __name__ == "__main__":
    main()

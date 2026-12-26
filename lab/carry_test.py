"""Real drag and drop, on the hidden desktop: a board of cards, a sortable list, a link, files onto a page, folder windows.

    python lab/aside.py lab/carry_test.py
"""
from here import LAB, ROOT, SCRATCH
import json, os, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from strokes_test import Host, check, bad, lab, run
OUT = Path(SCRATCH + "/carry"); OUT.mkdir(parents=True, exist_ok=True)
PAGE = """<!doctype html><title>Carry practice</title><style>body{font:16px sans-serif;margin:16px;display:flex;gap:16px;align-items:flex-start}.col,#up,#bin,#no{width:220px;min-height:260px;background:#e8e8f4;padding:8px}.card{background:#fff;padding:10px;margin:6px 0;border:1px solid #bbb}
#more{position:absolute;top:330px;left:16px;width:1200px;display:flex;gap:16px}#more>*{width:220px;min-height:100px;background:#eee}li{padding:10px;margin:4px;background:#dde;list-style:none;user-select:none}</style>
<div class=col id=todo role=group aria-label="To do"><div class=card draggable=true id=c1 role=button>Write the script</div><div class=card draggable=true id=c2 role=button>Film the intro</div></div>
<div class=col id=doing role=group aria-label="Doing"><p style="margin:0 0 60px">Doing</p><div class=card draggable=true id=c3 role=button>Cut the video</div></div>
<ul class=col id=sort style="margin:0"><li draggable=true role=button>Alpha<li draggable=true role=button>Bravo<li draggable=true role=button>Charlie<li draggable=true role=button>Delta</ul>
<ul class=col id=ptr style="margin:0"><li role=button>One<li role=button>Two<li role=button>Three</ul>
<div id=more><div id=up role=button aria-label="Drop files here">Drop files here</div><div id=no role=button aria-label="Takes nothing">Takes nothing</div><div id=bin role=button aria-label="Delete">Delete</div><a href="https://example.com/a" id=link>A link to carry</a><div id=links role=button aria-label="Link shelf">Link shelf</div><a href="https://example.com/bye">Unsubscribe me</a><div class=card draggable=true id=c4>Only words</div></div>
<script>window.log=[];window.got=null;const $=i=>document.getElementById(i),say=(n,e)=>log.push([n,e.isTrusted,e.dataTransfer&&e.dataTransfer.dropEffect,Math.round(performance.now())]);
document.querySelectorAll('.card').forEach(x=>{x.ondragstart=e=>{say('start',e);e.dataTransfer.setData('application/x-card',x.id);e.dataTransfer.setData('text/plain',x.textContent);e.dataTransfer.effectAllowed='move'};x.ondragend=e=>say('end',e)});
for(const z of [todo,doing,bin]){z.ondragenter=e=>say('enter',e);z.ondragleave=e=>say('leave',e);z.ondragover=e=>{e.preventDefault();e.dataTransfer.dropEffect='move'};z.ondrop=e=>{e.preventDefault();say('drop',e);got=[...e.dataTransfer.types,e.dataTransfer.getData('application/x-card')];z.append($(e.dataTransfer.getData('application/x-card')))}}
let held=null;sort.ondragstart=e=>{held=e.target;e.dataTransfer.setData('text','x')};sort.ondragover=e=>{e.preventDefault();const li=e.target.closest('li');if(!held||!li||li===held)return;const r=li.getBoundingClientRect();sort.insertBefore(held,e.clientY>r.top+r.height/2?li.nextSibling:li)};sort.ondragend=()=>held=null;
let p=null;ptr.onpointerdown=e=>{p=e.target.closest('li');ptr.setPointerCapture(e.pointerId)};ptr.onpointermove=e=>{if(!p)return;for(const li of ptr.children){if(li===p)continue;const r=li.getBoundingClientRect();if(e.clientY>r.top&&e.clientY<r.bottom)ptr.insertBefore(p,e.clientY>r.top+r.height/2?li.nextSibling:li)}};ptr.onpointerup=()=>p=null;
up.ondragover=links.ondragover=e=>e.preventDefault();up.ondrop=async e=>{e.preventDefault();say('drop',e);const l=[];for(const f of [...e.dataTransfer.files])l.push([f.name,await f.text()]);got=l;up.append(' '+l.map(x=>x[0]))};links.ondrop=e=>{e.preventDefault();got=e.dataTransfer.getData('text/uri-list');links.append(' '+got)};
addEventListener('mousemove',e=>window.after=e.buttons);</script>"""


def page():
    import http.server, lab_chrome as lc, carry, strokes
    from hands import Hands
    from native import u

    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
        def log_message(self, *a): pass
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=site.serve_forever, daemon=True).start()
    h = Hands("carry"); h.call("set_agent_cursor_enabled", enabled=False)
    H = host(); S, real = strokes.Strokes(H), []
    for name in ("move", "button"): setattr(strokes.Layer, name, staticmethod(lambda *a: real.append(a)))      # the only two ways to his mouse
    try:
        g, tab = lab(f"http://127.0.0.1:{site.server_port}/", h)
        for _ in range(60):             # a busy PC: Chrome says what is on a page when it gets to it
            if any(r["label"] == "Link shelf" for r in g.read().body): break
            time.sleep(.2)
        js = lambda x: json.loads(tab.js(f"JSON.stringify({x})") or "null")
        front, inside = u.GetForegroundWindow(), lambda box: js(f"[...{box}.children].map(x=>x.textContent)")
        clean = lambda: not carry.carried(g.at["window_id"]) and not carry.u.FindWindowW("TerpPilotCarry", None)
        times, last = [], [None]

        def drag(what, step, fits, fails=False):
            js("(log.length=0,got=null)"); H.asked = []; g.read(); r, ms, _ = run(S, dict(step, do="drag"), g); late = time.time() + 3; time.sleep(.15)
            while not fails and not fits() and time.time() < late: time.sleep(.1)      # a busy PC: the page can hear of it later than Windows
            times.append(ms); last[0] = str(r)
            check(what, bool(fits()) and bool(r) == fails and clean(), f"{ms} ms, {[x[0] for x in js('log') or []]} | {r}")
        for n in range(4):              # there and back, twice
            a, b = ("todo", "doing")[::1 if n % 2 == 0 else -1]
            drag(f"a card to the other column, {n + 1}", {"from": "Film the intro", "to": "Cut the video" if n % 2 == 0 else "Write the script"}, lambda: "Film the intro" in inside(b) and "Film the intro" not in inside(a))
        end = js("log"); check("the page saw a real one, start to end, with its own data", [x[0] for x in end][0] == "start" and [x[0] for x in end][-2:] == ["drop", "end"] and all(x[1] for x in end) and end[-1][2] == "move" and "application/x-card" in js("got"), str(js("got")))
        drag("with ctrl held", {"from": "Write the script", "to": "Doing", "hold": "ctrl"}, lambda: "Write the script" in inside("doing")); drag("and back", {"from": "Write the script", "to": "Film the intro"}, lambda: "Write the script" in inside("todo"))
        drag("a card that is nothing but words to Windows", {"from": "Only words", "to": "Cut the video"}, lambda: "Only words" in inside("doing"))
        drag("a sortable list, downwards", {"from": "Alpha", "to": "Charlie", "edge": "after"}, lambda: inside("sort") == ["Bravo", "Charlie", "Alpha", "Delta"])
        drag("and upwards", {"from": "Delta", "to": "Bravo", "edge": "before"}, lambda: inside("sort") == ["Delta", "Bravo", "Charlie", "Alpha"])
        drag("a list made with pointer events", {"from": "One", "to": "Three", "edge": "after"}, lambda: inside("ptr") == ["Two", "Three", "One"])
        check("nothing holds the button down afterwards", run(S, {"do": "drag", "act": "hover", "at": "Two"}, g) and js("window.after") == 0, str(js("window.after")))
        drag("a link", {"from": "A link to carry", "to": "Link shelf"}, lambda: "example.com/a" in (js("got") or ""))
        drag("a place that takes nothing says so, and the card stays", {"from": "Write the script", "to": "Takes nothing"}, lambda: "Write the script" in inside("todo") and js("log.at(-1)")[2] == "none", True)
        drag("onto Delete: he is asked, says no, and nothing is touched", {"from": "Write the script", "to": "Delete"}, lambda: H.asked == ["Drop that on Delete"] and not js("log"), True)
        who = []; H.terppilot.guest, H.terppilot.approve = type("Guest", (), dict(risk=lambda *a: None))(), lambda what, chosen: who.append(what)
        drag("another program wants that: it is asked in its name", {"from": "Write the script", "to": "Delete"}, lambda: who == ["Drop that on Delete"] and not H.asked and not js("log"), True); H.terppilot.guest = None
        H.yes = True; drag("he says yes, and it goes", {"from": "Write the script", "to": "Delete"}, lambda: "Write the script" in inside("bin")); H.yes = False
        # a page that is behind, as on a full PC: whoever lets go before it knows of the press has carried nothing, only clicked
        js("window.busy=e=>{const t=performance.now();while(performance.now()-t<600);},addEventListener('pointerdown',busy,true),1")
        drag("a page that is half a second behind: the card gets there all the same", {"from": "Film the intro", "to": "Doing"}, lambda: "Film the intro" in inside("doing")); drag("and back", {"from": "Film the intro", "to": "To do"}, lambda: "Film the intro" in inside("todo"))
        drag("and a list made with pointer events", {"from": "Two", "to": "One", "edge": "after"}, lambda: inside("ptr") == ["Three", "One", "Two"]); js("removeEventListener('pointerdown',busy,true),1")
        js("window.once=e=>{removeEventListener('pointerdown',once,true);const x=e.target;x.style.background='#fd0';requestAnimationFrame(()=>setTimeout(()=>{busy();x.style.background=''}))},addEventListener('pointerdown',once,true),1")
        drag("one that shows the press at once and is busy only then: the second try lands", {"from": "Film the intro", "to": "Doing"}, lambda: "Film the intro" in inside("doing")); drag("and back again", {"from": "Film the intro", "to": "To do"}, lambda: "Film the intro" in inside("todo"))
        # the browser misses the first word to let go: left like that, it would let go over whatever he points at. Firefox looks at the button itself, so there it is over without a second word
        post, told = carry.u.PostMessageW, []
        def deaf(hwnd, what, *a): told.append(what) if what == 0x202 else 0; return 1 if what == 0x202 and len(told) == 1 else post(hwnd, what, *a)
        carry.u.PostMessageW = deaf; drag("told to let go twice when it missed that", {"from": "Film the intro", "to": "Doing"}, lambda: "Film the intro" in inside("doing") and len(told) == (1 if os.environ.get("TERPPILOT_BROWSER") == "firefox" else 2) and js("log.at(-1)")[0] == "end"); carry.u.PostMessageW = post
        drag("and back once more", {"from": "Film the intro", "to": "To do"}, lambda: "Film the intro" in inside("todo"))
        S.halt = False; g.read(); timer = threading.Timer(.25, S.stop); timer.start(); drag("stop on the way leaves the card where it is", {"from": "Film the intro", "to": "Link shelf"}, lambda: "Film the intro" in inside("todo"), True)
        # stopped at the very moment the page begins: nothing may be left hanging that lands wherever he points at
        def just():
            if carry.carried(g.at["window_id"]): raise strokes.Trouble("you said stop")
        S.halt, S.going = False, just; drag("stop just as the page begins", {"from": "Film the intro", "to": "Doing"}, lambda: "Film the intro" in inside("todo") and "drop" not in [x[0] for x in js("log")], True); del S.going
        drag("a link that would be asked about, onto the tabs", {"from": "Unsubscribe me", "to": [500, 5]}, lambda: H.asked == ["Drag the link Unsubscribe me there"] and js("location.host").startswith("127."), True)
        drag("a link on a place that takes nothing does not open it", {"from": "A link to carry", "to": "Takes nothing"}, lambda: js("location.host").startswith("127."), True)

        one, two = OUT / "a note.txt", OUT / "second.txt"; one.write_text("hello from a file", "utf-8"); two.write_text("two", "utf-8")
        H.system.found = [str(one), str(two)]
        lies = carry.Trip(g.at["window_id"]); lies.set(); his = carry.Trip(lies.under, files=[str(one)]); his.set(); took = his.carry([lies.mid] * 9)      # as if he dragged a file of his own just then
        check("what he drags himself meanwhile is not taken", took is None and not lies.on() and not lies.caught); lies.end()
        H.system.found = [str(OUT / "gone.txt")]; drag("a file that is gone: said, not asked", {"file": 1, "to": "Drop files here"}, lambda: not H.asked and "not there any more" in last[0], True); H.system.found = [str(one), str(two)]
        drag("a file, and he says no: the page gets nothing", {"file": 1, "to": "Drop files here"}, lambda: len(H.asked) == 1 and "a note.txt" in H.asked[0] and "Drop files here" in H.asked[0] and js("got") is None, True); print("     asked:", H.asked)
        H.yes = True
        drag("a file onto the page, and it can be read there", {"file": 1, "to": "Drop files here"}, lambda: js("got") == [["a note.txt", "hello from a file"]])
        drag("two files", {"file": "all", "to": "Drop files here"}, lambda: sorted(js("got") or []) == [["a note.txt", "hello from a file"], ["second.txt", "two"]])
        H.terppilot.guest = object(); drag("another program may not", {"file": 1, "to": "Drop files here"}, lambda: not H.asked and js("got") is None, True); H.terppilot.guest = None
        drag("a file on a place that takes none", {"file": 1, "to": "Takes nothing"}, lambda: js("got") is None and "browser opened it" in last[0], True)
        check("his mouse was never asked for, and the window in front stayed", u.GetForegroundWindow() == front and not real)
        print("INFO ms each:", times)
    finally:
        lc.stop(); h.close(); site.shutdown()


def host():
    from types import SimpleNamespace as Fake
    import system
    import pilot
    H = type("Own", (Host,), dict(terppilot=None))(); H.asked, H.said, H.yes = [], "", False; H.terppilot = pilot.TerpPilot(None, None, lambda what, item="": H.approve(what))       # one planner that stays, because a guest is set on it
    H.approve = lambda what, item="": (H.asked.append(what), H.yes)[1]
    S = system.System.__new__(system.System); S.host, S.found, S.halt = H, [], False
    S.kept, S.home = dict(done=[]), None
    S.files = Fake(dirty=set(), where=lambda name: (_ for _ in ()).throw(system.Trouble(f"I do not know a folder {name!r}")))
    H.system = S
    return H


def mixed():
    """No drives or windows. Only the approval, transfer calls and undo receipts."""
    from types import SimpleNamespace
    from unittest.mock import patch
    import carry, strokes, system, undo
    folder, photo, paper = r"C:\reports\Taxes", r"C:\in\photo.png", r"D:\folder\paper.pdf"
    dest = lambda p: os.path.join(folder, os.path.basename(p))

    def attempt(paths, here=True, yes=True, stop=False, fail=None, folder=folder):
        result = SimpleNamespace(cards=[], calls=[], copies=[], step={}, error=None)
        files = system.System.__new__(system.System)
        hand = strokes.Strokes.__new__(strokes.Strokes)
        hand.halt, files.kept, files.home = False, dict(done=[]), None
        def approve(what, *, many, literal_lines):
            assert literal_lines
            result.cards.append((what, many))
            return yes
        hand.host = files.host = SimpleNamespace(system=files, said="drag paper to Taxes", approve=approve)
        def transfer(p, to, move, did, new, stopped):
            result.calls.append((p, to, move))
            if p == fail:
                if move:
                    did.append(["bin", to, "replacement receipt"])
                    raise strokes.Declined("replacement declined")
                raise OSError("copy failed")
            if move:
                did.append(["move", p, to])
            else:
                new[to] = "copy receipt"
            hand.halt = stop
        files.carry = transfer
        with patch.object(carry, "folders", lambda: [(1, folder, [])]), patch.object(os.path, "isdir", lambda p: p == folder), \
                patch.object(undo, "made", lambda host, paths, what, was: result.copies.append((paths, was))):
            try:
                hand.filed(paths, "Taxes", here, result.step)
            except strokes.Trouble as e:
                result.error = e
        result.history = [(x["id"], x["did"]) for x in files.kept["done"]]
        return result

    moved = [(1, [["move", photo, dest(photo)]])]
    replaced = [(1, [["bin", dest(photo), "replacement receipt"]])]
    copied = [([dest(paper)], {dest(paper): "copy receipt"})]
    for pair in ([photo, paper], [paper, photo]):
        card = [(f"Transfer to {folder} (1 to move, 1 to copy)", [f"{'Move' if p == photo else 'Copy'} {p}" for p in pair])]
        calls = [(p, dest(p), p == photo) for p in pair]
        for here in (True, False):
            r = attempt(pair, here)
            check("each file goes the way it was approved, in either order", not r.error and r.cards == card and r.calls == calls
                  and r.copies == copied and r.history == moved and r.step.get("book") == 1, r.error)
            r = attempt(pair, here, yes=False)
            check("even in Explorer a no leaves both alone", isinstance(r.error, strokes.Declined) and r.cards == card and not (r.calls or r.history or r.copies), r.calls)
        r = attempt(pair, stop=True)
        count = "1 moved, 0 copied" if pair[0] == photo else "0 moved, 1 copied"
        check("stop after the first: its receipt and nothing more", r.calls == calls[:1] and f"1 of 2 finished ({count})" in str(r.error)
              and r.history == (moved if pair[0] == photo else []) and r.copies == (copied if pair[0] == paper else []), r.error)
        r = attempt(pair, fail=pair[1])
        check("a failed second operation is not counted, even with a bin receipt", r.calls == calls and f"1 of 2 finished ({count})" in str(r.error)
              and (r.history == moved and not r.copies if pair[0] == photo else isinstance(r.error, strokes.Declined)
                   and r.history == replaced and r.copies == copied), r.error)
        r = attempt(pair, fail=pair[0])
        check("a failed first transfer counts as zero", r.calls == calls[:1] and "0 of 2 finished (0 moved, 0 copied)" in str(r.error)
              and not r.copies and r.history == (replaced if pair[0] == photo else []), r.error)
    for name, target in ((r"C:\in\Q4  2026.png", folder), ("C:\\in\\Q4\u202e2026.png", folder),
                         (photo, r"C:\work  reports\Taxes")):
        r = attempt([paper, name], folder=target)
        check("a path that would change on the card is never approved under another name",
              "exactly" in str(r.error) and not (r.cards or r.calls or r.copies or r.history), r.error)
    long = [rf"C:\in\file{i:03d}.txt" for i in range(30)]
    r = attempt([paper, *long, photo], yes=False)
    check("even the last move is on the card", isinstance(r.error, strokes.Declined) and not r.calls
          and r.cards[0][1] == [f"Copy {paper}", *[f"Move {p}" for p in long], f"Move {photo}"], r.error)
    r = attempt([paper, *[rf"C:\in\file{i:04d}.txt" for i in range(1500)]])
    check("more than the card can hold: no partial approval", "too many" in str(r.error) and not (r.cards or r.calls), r.error)
    r = attempt([paper, r"C:\in\Paper.pdf"])
    check("a copy and a move must not replace each other", "same name" in str(r.error) and not (r.cards or r.calls), r.error)


def localized():
    """From the drag to the actual approval card, stopping before speech or any transfer."""
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    import app, carry, strokes, tongue
    folder = r"C:\Data\my things"     # "{} things" is itself a translation rule
    # Both names contain sentences the program normally translates below an approval.
    photo = r"C:\in\photo.png"
    paper = r"D:\folder\Report. Until now it was Draft.pdf"
    note = r"C:\in\Notes. The copies go into Archive.txt"
    class Shown(Exception): pass
    def show(**card):
        if card["t"] == "hold":
            raise Shown(card)

    for code, header, move, copy in (
        ("de", 'Nach "{}" übertragen (2 verschieben, 1 kopieren)', "Verschieben", "Kopieren"),
        ("es", 'Transferir a "{}" (2 para mover, 1 para copiar)', "Mover", "Copiar"),
        ("fr", 'Transférer vers "{}" (2 à déplacer, 1 à copier)', "Déplacer", "Copier"),
        ("pt", 'Transferir para "{}" (2 para mover, 1 para copiar)', "Mover", "Copiar"),
        ("it", 'Trasferire in "{}" (2 da spostare, 1 da copiare)', "Spostare", "Copiare"),
    ):
        s = object.__new__(app.Session)
        s.__dict__.update(terppilot=Fake(window=None, card=None), pending=None, mode="", alone=False, state="idle",
                          worker=None, showing=threading.Lock(), asking=threading.Lock(), push=show)
        hand = object.__new__(strokes.Strokes)
        hand.host = Fake(system=None, approve=s.approve)
        with patch.object(tongue, "code", code), patch.object(tongue, "asked", False), \
                patch.object(carry, "folders", lambda: [(1, folder, [])]), patch.object(os.path, "isdir", lambda p: p == folder):
            try:
                hand.filed([photo, paper, note], "my things", False)
            except Shown as shown:
                card, question = shown.args[0], s.pending["question"]
                lines = [f"{move} {photo}", f"{copy} {paper}", f"{move} {note}"]
                check(f"{code}: exact destination, counts and operation beside every path",
                      card.get("many") and card["what"] == header.format(folder) and card["item"] == "\n".join(lines),
                      (card["what"], card["item"]))
                check(f"{code}: the spoken question keeps each path including punctuation",
                      question.startswith("; ".join(lines) + ". " + header.format(folder)) and "Should I?" not in question, question)
            else:
                check(f"{code}: the mixed transfer must show a card", False)


def between():
    """Folder windows are only acted here: a real one would open on his own desktop."""
    import carry, shutil, strokes
    shutil.rmtree(OUT / "f", True); a, b, c_ = [OUT / "f" / n for n in ("Inbox", "Taxes", "other/Taxes")]
    for d in (a, b, c_): d.mkdir(parents=True)
    for n in ("bill.pdf", "letter.txt", "photo.png"): (a / n).write_text(n)
    import app, inspect; check("the real app can be asked the way this file's host is", inspect.signature(app.Session.approve).bind(None, "Drop that on Delete"))
    H = host(); S = strokes.Strokes.__new__(strokes.Strokes); S.host, S.halt = H, False
    view = type("View", (), dict(at=dict(window_id=11), app="explorer.exe", title="Inbox", rows={1: dict(id=1, label="bill"), 2: dict(id=2, label="Taxes")}))()
    old, strokes.kind = strokes.kind, lambda hwnd: "CabinetWClass" if hwnd in (11, 12) else "Other"
    was, carry.folders = carry.folders, lambda: [(12, str(b), []), (11, str(a), [str(a / "letter.txt")])]

    def go(**step):
        try: return S.drag(dict(step, do="drag"), view)
        except strokes.Trouble as e: return str(e)
    try:
        r = go(**{"from": 1, "to": 2}); check("between folder windows without clear words: asked, and no means no", H.asked == ["Move bill.pdf to Taxes"] and (a / "bill.pdf").exists() and r, str(r))
        H.said, H.asked = "drag the bill over to taxes", []; r = go(**{"from": 1, "to": 2}); check("his words were clear", r is None and not H.asked and (b / "bill.pdf").exists() and not (a / "bill.pdf").exists(), str(r))
        r = go(file="selected", to="Taxes"); check("what is selected there", r is None and (b / "letter.txt").exists(), str(r))
        carry.folders = lambda: [(11, str(a), [str(a / "photo.png")]), (11, str(b), [str(b / "bill.pdf")])]; r = go(file="selected", to="Taxes"); check("selected in two tabs: nothing is guessed", (a / "photo.png").exists() and "more than one" in str(r), str(r))
        carry.folders = lambda: [(12, str(b), []), (11, str(a), [])]
        (a / "bill.pdf").write_text("new"); r = go(file="bill.pdf", to="Taxes"); check("one of that name is there already: asked, nothing replaced", len(H.asked) == 1 and "Replace bill.pdf" in H.asked[0] and (b / "bill.pdf").read_text() == "bill.pdf", str(r))
        H.asked = []; H.terppilot.guest = object(); r = go(file="photo", to="Taxes"); check("another program may not", (a / "photo.png").exists() and "other programs" in str(r), str(r)); H.terppilot.guest = None
        carry.folders = lambda: [(12, str(b), []), (13, str(c_), []), (11, str(a), [])]; r = go(file="photo", to="Taxes"); check("two folders of that name: nothing is guessed", (a / "photo.png").exists() and "more than one" in str(r), str(r))
        carry.folders = lambda: [(12, str(b), []), (11, str(a), [])]; view.at["window_id"] = 99; H.said, H.asked = "put the photo on taxes", []
        r = go(file="photo", to="Taxes"); check("from another app a folder window is always asked about", H.asked == ["Move photo.png to Taxes"] and (a / "photo.png").exists(), str(r))
        r = go(file="photo", to="Upload"); check("and never a folder that is not open", "no folder of that name is open" in str(r), str(r)); view.at["window_id"] = 11
        r = go(file="nothing", to="Taxes"); check("a file that is not there", "do not see" in str(r), str(r))
        # two tabs in one window, and only one of them is seen. tabs: what Windows would say
        u, look, sees = carry.pages.u, carry.shows, [str(b), []]; tabs = {11: [7, 8]}
        from types import SimpleNamespace as Fake
        carry.pages.u = Fake(FindWindowExW=lambda h, after, name, _: next((t for t in tabs.get(h.value, []) if t > (after.value if after else 0)), None)); carry.shows = lambda h, name: tuple(sees)
        carry.folders = lambda: [(11, str(a), [str(a / "photo.png")]), (11, str(b), []), (12, str(c_), [])]; view.rows = {}
        (a / "notes.txt").write_text("the good ones"); (b / "notes.txt").write_text("the old ones"); (c_ / "plan.txt").write_text("plan"); H.said, H.asked = "put the notes on taxes", []
        check("a name that is in both tabs: the one in the tab he sees", S.picked("notes", view) == [str(b / "notes.txt")], S.picked("notes", view))
        r = go(file="selected", to="Taxes"); check("what is selected in the tab behind is not what he means", (a / "photo.png").exists() and "no file is selected" in str(r), str(r))
        sees[:] = "", [str(c_ / "plan.txt")]; check("search results in front: what that entry really is", S.picked("plan", view) == [str(c_ / "plan.txt")])
        sees[:] = "", []; view.rows = {3: dict(id=3, role="ListItem", label="notes.txt")}; r = go(file="notes", to="Taxes"); check("  and if that is not certain, no other file of that name is taken", "not certain" in str(r) and (a / "notes.txt").exists() and (b / "notes.txt").exists(), str(r))
        carry.pages.u, carry.shows = u, look
    finally:
        strokes.kind, carry.folders = old, was; shutil.rmtree(OUT / "f", True)


if __name__ == "__main__":
    mixed()
    localized()
    between()
    page()
    print("FAILED: " + ", ".join(bad) if bad else "all good"); sys.exit(bool(bad))

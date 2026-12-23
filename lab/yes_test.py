"""A yes leads to the thing it was given for, however much the page moves while he thinks about it, and to nothing else.

    python lab/aside.py lab/yes_test.py
"""
from here import LAB, ROOT, SCRATCH
import http.server, json, os, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
import lab_chrome as lc, page
from hands import Hands
from pilot import TerpPilot, Stop
PAGE = """<!doctype html><title>Orders</title><style>body{font:16px sans-serif}li{padding:3px}</style>
<ul id=list></ul><section id=mail><h2 id=who>Mail to Priya Nair about the lamps</h2><button id=send onclick="did.push('sent to '+who.textContent)">Send</button> <span id=state>Nothing saved yet</span></section>
<script>did=[];names=[];n=0
// "same": the page writes other words into the lines it has. "new": it makes all lines anew. "add": it only adds one
function line(li,name){li.querySelector('span').textContent=name;li.querySelector('button').onclick=()=>did.push(name)}
function make(name){let li=document.createElement('li');li.innerHTML='<span></span> <button>Edit</button><div role=group aria-label=more><i></i><button class=d></button></div>';li.querySelectorAll('button')[1].textContent='Delete';li.querySelector('.d').onclick=()=>did.push(name);li.querySelector('span').textContent=name;return li}
function put(li,name){li.querySelector('span').textContent=name;li.querySelector('.d').onclick=()=>did.push(name)}
function show(how){let at=list.children;if(how=='new')list.replaceChildren();if(how=='add'){list.prepend(make(names[0]));return}
 names.forEach((x,i)=>at[i]?put(at[i],x):list.append(make(x)));while(at.length>names.length)at[at.length-1].remove()}
function box(name){let d=document.createElement('div');d.id='ask';d.setAttribute('role','dialog');d.innerHTML='<p id=to>To: '+name+'</p><p id=note>New mail</p><button>Post</button>';d.querySelector('button').onclick=()=>did.push(to.textContent);document.body.append(d)}
function begin(kind){for(let x of ['ask','extra'])document.getElementById(x)?.remove();document.querySelectorAll('i').forEach(x=>x.textContent='');did=[];names=['Maya','Theo','Ana'];show('new');who.textContent='Mail to Priya Nair about the lamps';state.textContent='Nothing saved yet';send.textContent='Send';if(kind=='box')box('Priya');if(kind=='alike')document.querySelectorAll('i').forEach(x=>x.textContent='Shared ')}
begin();setInterval(()=>document.title='('+(++n)+') Orders',70)</script>"""
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}"[:600], flush=True)


class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
    def log_message(self, *a): pass


class Brain:
    """Writes the click, and once it hears of a problem it gives up. So whatever is asked a second time, the program asks by itself."""
    long, short, sees, slow = 10 ** 9, False, False, False
    def __init__(self): self.step, self.told = None, []
    def ready(self, *a): pass
    def drop(self): return False
    def gone(self): return False
    def ask(self, prompt, on_text=None, *a, **k):
        self.told.append(prompt)
        for line in ([json.dumps(self.step), '{"do":"answer","say":"Done."}'] if "Problem" not in prompt else ['{"do":"answer","say":"It was not sent."}']): on_text(line + "\n")
        return dict(final="", text="")


hands = Hands("yes"); hands.call("set_agent_cursor_enabled", enabled=False)
it = TerpPilot(hands, None, None); it.steps, it.served, it.focus_ms, it.waited = [], 0, 0, 0
try:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=server.serve_forever, daemon=True).start(); port = server.server_address[1]
    p, hwnd = lc.start(hands, f"http://127.0.0.1:{port}/"); time.sleep(2)
    P = page.Page(hands, p.pid, hwnd); P.app = "chrome.exe"; time.sleep(1); P.read()
    tab = lc.Tab(next(x for x in lc.pages() if str(port) in x["url"])["webSocketDebuggerUrl"])
    did = lambda: json.loads(tab.js("JSON.stringify(did)"))

    heard = []

    def go(label, meanwhile, nth=0, yes=True, kind=""):
        """He is asked about a button, the page does something, and he answers. What was pressed, how often he was asked, and why it stopped."""
        tab.js(f"begin('{kind}')"); time.sleep(.15); asked = []; it.goal, it.typed, it.meant, it.window, it.pressed, it.warned, it.picked = "", None, None, P, None, set(), []
        id = [i for i, r in P.read().rows.items() if r["role"] == "Button" and r["label"] == label][nth]
        it.approve = lambda what, chosen: (asked.append((what, chosen)), tab.js(meanwhile), time.sleep(.12))[0] or yes
        try: it.act(dict(do="click", id=id), P); why = ""
        except (Stop, PermissionError) as e: why = str(e) or type(e).__name__
        time.sleep(.12); heard[:] = asked; return did(), len(asked), why
    times = lambda n, f: [f() for _ in range(n)]
    for name, how in (("a row is added above it", "names.unshift('Zoe');show('add')"), ("a row is added and the page writes into the lines it has", "names.unshift('Zoe');show('same')"), ("the whole list is made anew", "names.unshift('Zoe');show('new')")):
        got = times(10, lambda: go("Delete", how, 1)); check(f"{name}: one yes, one press, on the right line, 10 times", all(d == ["Theo"] and n == 1 for d, n, _ in got), got)
    for name, label, how in (("the line is gone", "Delete", "names.splice(1,1);show('same')"), ("another one stands in its place", "Delete", "names[1]='Priya';show('same')"), ("the button says something else", "Send", "send.textContent='Send to all'"),
                             ("the mail is to somebody else now", "Send", "who.textContent='Draft for the whole company list'")):
        got = times(10, lambda: go(label, how, label == "Delete")); check(f"{name}: not pressed, 10 times", all(d == [] and why for d, _, why in got), got)
    got = go("Send", "state.textContent='Draft saved'"); check("a draft that gets saved meanwhile goes out on one yes", got[0] == ["sent to Mail to Priya Nair about the lamps"] and got[1] == 1, got)
    got = go("Delete", "1", 1, kind="alike"); check("he hears which line it is about", got[0] == ["Theo"] and "Theo" in heard[0][1][0] and "Maya" not in heard[0][1][0], (got, heard))
    got = times(5, lambda: go("Delete", "names[1]='Priya';show('same')", 1, kind="alike")); check("the same word stands beside the button in every line: the line still counts, and nothing is pressed, 5 times", all(d == [] and why for d, _, why in got), got)
    got = times(5, lambda: go("Post", "to.textContent='To: the whole company'", kind="box")); check("in a dialog the mail is to somebody else now: not pressed, 5 times", all(d == [] and why for d, _, why in got), got)
    got = go("Post", "note.textContent='Draft saved'", kind="box"); check("a dialog that only says it was saved: pressed on one yes", got[0] == ["To: Priya"] and got[1] == 1, got)
    P.read(); ids = [i for i, r in P.rows.items() if r["label"] == "Delete"]; t = time.perf_counter(); [P.whose(i, False) for _ in range(10) for i in ids]; print(f"INFO which line a button stands in: {1000 * (time.perf_counter() - t) / 10 / len(ids):.1f} ms")
    got = go("Delete", "1", 1, False); check("a no is a no", got[0] == [], got)
    # The whole way, with a brain that writes one click: what he is asked, and what comes of his yes
    def run(meanwhile):
        tab.js("begin()"); time.sleep(.15); asked, brain = [], Brain(); it.brain = brain; W = P.read(); it.window, it.typed, it.meant = P, None, None
        brain.step = dict(do="click", id=next(i for i, r in W.rows.items() if r["label"] == "Send"))
        def approve(what, chosen):
            asked.append((what, bool(it.card.get("again")))); tab.js(meanwhile) if len(asked) == 1 else None; time.sleep(.12); return True
        it.approve = approve
        try: end = it.run("send the mail", window=P)
        except (Stop, PermissionError) as e: end = str(e)
        time.sleep(.1); return did(), asked, len(brain.told), end
    got = run("who.textContent='Mail to Theo Park about the lamps'"); check("it goes to somebody else now: he is asked once more, and told why, and then it is pressed once", got[0] == ["sent to Mail to Theo Park about the lamps"] and [a for _, a in got[1]] == [False, True], got)
    got = run("who.textContent='Lamps';send.textContent='Next';let b=document.createElement('button');b.textContent='Send';b.id='extra';b.onclick=()=>did.push('new one');list.after(b)"); check("the button became another one and a new one has its name: the old one is not pressed without a question", "sent to Lamps" not in got[0] and len(got[1]) == 2, got)
    got = run("send.textContent='Send to all'"); check("another button stands there: nothing is pressed, and the brain hears of it", got[0] == [] and len(got[1]) == 1 and got[2] > 1, got)
    got = run("1"); check("nothing moves: one question, one press", got[0] == ["sent to Mail to Priya Nair about the lamps"] and len(got[1]) == 1, got)
    tab.close()
finally:
    lc.stop(); hands.close() if hasattr(hands, "close") else None
print(f"{good}/{good + bad}", flush=True); os._exit(bool(bad))

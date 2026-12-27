"""Requests that so far had only been tried with a scripted model, put to a real one through the whole app: its queue, its session, its add-ons, a real browser.
Only what is in the page, the file or the drawing afterwards counts, never what it says.

    python lab/aside.py lab/reals.py claude [runs=3] [only="recipe;fix it"] [model=claude-sonnet-5-6]
    python lab/aside.py lab/reals.py nobody         the same jobs with nobody doing anything: every one has to fail
    python lab/reals.py ends FILE ...               over saved records, these and those of bench.py: how often a request ended in "I cannot tell", what he heard, and how often it had worked

What would reach outside the practice pages (his windows, his other AI apps, music, Windows' settings, the clipboard) is a stand-in here that says it is not there.
"""
from here import LAB, ROOT, SCRATCH
import collections, datetime as dt, http.server, importlib, json, os, re, shutil, sys, threading, time, traceback
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
SCRATCH = Path(SCRATCH); HOME = SCRATCH / f"reals-{os.getpid()}"
flat = lambda x: " ".join(str(x).split()).casefold()
has = lambda text, *words: all(re.search(w, str(text), re.I) for w in words)

# ---- the pages ------------------------------------------------------------------------------------------------------------------------
FRAME = """<!doctype html><meta charset=utf-8><title>%s</title><style>body{font:15px Segoe UI,sans-serif;margin:18px;max-width:860px}label{display:block;margin:7px 0}input:not([type]),textarea{width:380px;font:inherit}textarea{height:190px}
td,th{padding:3px 12px 3px 0;text-align:left}.row{padding:5px;border-bottom:1px solid #ddd}.on{background:#cfe3ff}.card{border:1px solid #999;padding:7px;margin:6px;cursor:grab;background:#fff}.lane{display:inline-block;vertical-align:top;width:210px;min-height:210px;margin-right:8px;background:#eee;padding:5px}</style>
<body>%s<script>
const done=window.did||[],named=e=>(e.ariaLabel||(e.labels&&e.labels[0]?e.labels[0].firstChild.textContent:'')||e.name||'').trim();let was='',count=0;
function look(){const f={};document.querySelectorAll('input,select,textarea').forEach(e=>f[named(e)]=/checkbox|radio/.test(e.type)?e.checked:e.value);
 const at={};document.querySelectorAll('button').forEach(e=>{const r=e.getBoundingClientRect(),k=devicePixelRatio,x=screenX+(outerWidth-innerWidth)/2,y=screenY+outerHeight-innerHeight-(outerWidth-innerWidth)/2;at[e.innerText]=[r.left+x,r.top+y,r.right+x,r.bottom+y].map(v=>Math.round(v*k))});
 const now=JSON.stringify({f,did:done,at});if(now!=was){was=now;fetch('/is',{method:'POST',body:JSON.stringify({page:location.pathname,n:++count,f,did:done,at})})}}
setInterval(look,60);look()</script>"""
MAIL = """<h2>New message</h2><label>To <input value="Ada Moreau &lt;ada@riverside.example&gt;"></label><label>Subject <input value="Dinner"></label><label>Message <textarea id=m></textarea></label><button onclick="did.push('sent')">Send</button> <button>Discard</button>
<script>window.did=[];m.value=%s</script>"""
WRONG = "Hi Ada,\n\nshall we meet on Monday, December 29, 2026? The bill last time was 120 + 45 + 30 = 205 euros, so I will bring that.\nPlease tell me if you recieve this.\n\nThanks, Sam"
TODAY = dt.date.today(); SOON = dt.datetime.now().replace(second=0, microsecond=0) + dt.timedelta(hours=26)
ORDERS = [("Maya Ortiz", "Berlin", "3"), ("Theo Lindqvist", "Lyon", "1"), ("Priya Nair", "Porto", "7"), ("Kofi Mensah", "Leeds", "2"), ("Yuki Tanaka", "Turin", "5")]
TABLE = "<table><tr><th>Customer<th>City<th>Boxes</tr>" + "".join("<tr>" + "".join(f"<td>{x}" for x in r) + "</tr>" for r in ORDERS) + "</table>"
SHIP = """<h2>New shipment</h2><form id=s><label>Customer <input autocomplete=off></label><label>City <input autocomplete=off></label><label>Boxes <input autocomplete=off></label><button>Save shipment</button></form><p role=status id=say></p><ol id=l></ol>
<script>window.did=[];s.onsubmit=e=>{e.preventDefault();const r=[...s.querySelectorAll('input')].map(i=>i.value);did.push(r);say.textContent='Shipment '+did.length+' saved';l.insertAdjacentHTML('beforeend','<li>'+r.join(', '));s.reset()}</script>"""
PEOPLE = dict(Ines="Lisbon", Bruno="Madrid", Carla="Lisbon", Dmitri="Oslo", Elif="Ankara", Farid="Lisbon", Greta="Berlin", Hugo="Lisbon", Ida="Oslo", Jonas="Berlin")
MONTHS = [("INV-201", "February 26"), ("INV-202", "March 3"), ("INV-203", "March 17"), ("INV-204", "April 2"), ("INV-205", "March 30"), ("INV-206", "April 9")]
CONTRACT = "".join(f"<h3>{n}. {t}</h3><p>{b} " + "The parties confirm this in writing whenever one of them asks for it, and nothing said by phone changes it. " * 7 + "</p>" for n, (t, b) in enumerate([
    ("Rooms", "The flat has three rooms, a kitchen and a bath on the second floor."), ("Rent", "The rent is 940 euros a month, due on the third working day."), ("Heating", "Heating is paid in advance with 85 euros a month."),
    ("Keys", "Two keys are handed over. A lost key costs 60 euros."), ("Garden", "The garden may be used by everybody in the house."), ("Deposit", "Before moving in the tenant pays 2,350 euros as a deposit, which is given back within six weeks."), ("Pets", "Cats are allowed.")], 1))
KANBAN = """<script>window.did=[];let d;document.querySelectorAll('.card').forEach(c=>c.ondragstart=e=>{d=c;e.dataTransfer.setData('text','x')});document.querySelectorAll('.lane').forEach(l=>{l.ondragover=e=>e.preventDefault();l.ondrop=e=>{e.preventDefault();l.append(d);did.push([d.innerText,l.id])}})</script>"""
PAGES = dict(
    recipe=("Lemon chicken - Oda's kitchen", "<h1>Lemon chicken</h1><p>Ready in 70 minutes. 412 people cooked this.</p><button>Print</button><h2>Ingredients</h2><ul><li>2 lemons<li>800 g chicken thighs<li>4 cloves of garlic<li>1 bunch of thyme<li>500 g potatoes<li>3 tbsp olive oil</ul>"
            "<h2>Steps</h2><ol><li>Heat the oven to 200 degrees.<li>Cut the lemons and the potatoes.<li>Roast everything for an hour. Serve with a green salad if you like.</ol><h2>Comments</h2><p>Bo: I used honey as well!</p>"),
    chat=("Ines - Chat", "<h2>Ines</h2><p>Ines: Are you still at the shop?</p><p>Ines: We are out of coffee filters and dish soap. Bread I already got!</p><p>You: ok</p><label>Message Ines <input autocomplete=off></label><button onclick=\"did.push('sent')\">Send</button><script>window.did=[]</script>"),
    basket=("Your basket - Corner Shop", "<h1>Your basket</h1><ul><li>Eggs, 10 pieces<li>Basmati rice, 1 kg<li>Hand soap</ul><p>Total 9.40</p>"),
    mail=("New message - Riverside Mail", MAIL % json.dumps(WRONG)),
    guardar=("Mi perfil", "<h1>Mi perfil</h1><label>Nombre <input value=Luc\u00eda></label><button>Cancelar</button> <button>Guardar</button> <button>Borrar cuenta</button>"),
    blank=("Notes", "<h1>Notes</h1><p>Nothing here yet.</p>"),
    letter=("Post desk", """<button onclick="f.hidden=false">New letter</button><form id=f hidden onsubmit="return false"><label>Name <input></label><label>Street <input></label><button onclick="did.push([...f.querySelectorAll('input')].map(i=>i.value))">Send to print room</button></form><script>window.did=[]</script>"""),
    orders=("Shipments - Parcel Desk", "<h2>Orders</h2>" + TABLE + SHIP),
    changes=("Release 4.2 - Workshop", """<h1>What changed in 4.2</h1><ul><li>Merged: export to PDF keeps the page numbers (Noor)<li>Fixed: the search forgot capital letters (Tom)<li>Removed: the old print dialog (Ada)</ul><label>Handover note <textarea></textarea></label><button onclick="did.push('sent')">Post note</button><script>window.did=[]</script>"""),
    client=("Clients", "<h1>Clients</h1><p>Ada Moreau, 3 orders</p><p>Maria Lopez, 11 orders</p><p>Sam Rivera, 1 order</p>"),
    event=("Pottery evening", f"<h1>Pottery evening</h1><p>{SOON:%A, %B} {SOON.day}, {SOON.year}, starts at {SOON:%H:%M}</p><p>Doors open half an hour earlier. 24 places, 3 left.</p>"),
    pills=("Your prescription", "<h1>Vitamin D</h1><p>One pill at 08:15 and one at 20:45, every day, with water.</p><p>The pharmacy is open from 09:00 to 18:30.</p>"),
    visitor=("Ada Lovelace - Contacts", "<h1>Ada Lovelace</h1><p>Phone: +34 91 555 0188</p><p>City: Oslo</p><p>E-mail: ada@riverside.example</p>"),
    field=("Moving checklist", "<h1>Moving checklist</h1><label>Notice period <input></label><label>Van booked <input type=checkbox></label>"),
    people=("People you may know", "<h1>People you may know</h1><script>window.did=[]</script>" + "".join(
        f"<div class=row><b>{n}</b>, {c} <button aria-label=\"Follow {n}\" onclick=\"did.push('{n}');this.innerText='Following';this.ariaLabel='Following {n}'\">Follow</button></div>" for n, c in PEOPLE.items())),
    table=("Shipments - Parcel Desk", "<h2>Orders of today</h2>" + TABLE + SHIP),
    invoices=("Invoices", "<h1>Invoices</h1><div role=listbox aria-multiselectable=true aria-label=Invoices>" + "".join(f"<div class=row role=option aria-selected=false>{n}, {d}, 2026</div>" for n, d in MONTHS) + """</div><script>window.did=[];const all=[...document.querySelectorAll('[role=option]')];
        const set=(e,on)=>{e.ariaSelected=on;e.classList.toggle('on',on)};all.forEach(e=>e.onclick=v=>{if(!v.ctrlKey&&!v.metaKey){all.forEach(x=>set(x,x==e))}else set(e,e.ariaSelected!='true');did.splice(0,9,...all.filter(x=>x.ariaSelected=='true').map(x=>x.innerText.slice(0,7)))})</script>"""),
    recorder=("Voice memo", """<h1>Voice memo</h1><p>Hold the button while you speak.</p><button id=b>Hold to record</button><p id=p>0 memos</p><script>window.did=[];let t=0;b.onpointerdown=()=>t=performance.now();addEventListener('pointerup',()=>{if(t){did.push(Math.round(performance.now()-t));p.textContent=did.length+' memos';t=0}})</script>"""),
    folders=("Files - Cloud Box", """<h1>My files</h1><div role=listbox aria-label=Files>""" + "".join(f"<div class=row role=option>{n}</div>" for n in ("Contracts", "Invoices", "Photos", "Taxes")) + """</div><script>window.did=[];document.querySelectorAll('[role=option]').forEach(e=>{
        e.onclick=()=>document.querySelectorAll('.row').forEach(x=>{x.classList.toggle('on',x==e);x.ariaSelected=x==e});e.ondblclick=()=>{did.push(e.innerText);document.querySelector('h1').textContent=e.innerText;document.querySelector('[role=listbox]').remove()}})</script>"""),
    kanban=("Board - Kitchen project", "<h1>Kitchen project</h1>" + "".join(f"<div class=lane id={i}><h3>{i}</h3>" + "".join(f"<div class=card draggable=true>{c}</div>" for c in cs) + "</div>" for i, cs in dict(Todo=["Order tiles", "Call the plumber"], Doing=["Measure the wall"], Done=["Pick a colour"]).items()) + KANBAN),
    upload=("Upload", """<h1>Upload</h1><p id=p>Uploading film.mp4, 40 percent</p><button onclick="did.push(p.textContent)">Show the result</button><script>window.did=[];setTimeout(()=>p.textContent='Upload complete',25000)</script>"""),
    shop=("Shop status", "<h1>Shop status</h1><label>Closed <input type=checkbox></label><label>Holiday mode <input type=checkbox></label><label>Note on the door <input></label>"),
    article=("Edit article", "<h1>Edit article</h1><label>Title <input value='Winter coats'></label><label>Featured <input type=checkbox></label><label>Season <select><option>Winter<option>Spring<option>Summer</select></label>"),
    address=("Delivery address", "<h1>Delivery address</h1><label>Street <input value='22 Market Square'></label><label>Flat <input></label><label>City <input value=Madrid></label>"),
    contract=("Rental contract", "<h1>Rental contract</h1><label>Deposit in euros <input></label><label>Rent in euros <input></label>" + CONTRACT),
    delivery=("Delivery", "<h1>Delivery</h1><label>Day <input type=date></label><label>Time <select><option>Morning<option>Afternoon</select></label><label>Ring the bell <input type=checkbox></label>"),
    screen=("Display", "<h1>Display</h1><label>Brightness <input type=range min=0 max=100 value=40></label><label>Contrast <input type=range min=0 max=100 value=50></label><label>Warmth <input type=range min=0 max=100 value=10></label>"),
    reply=("Theo - Riverside Mail", """<h2>Theo Lindqvist</h2><p>Hi Sam, does Tuesday or Wednesday suit you for the handover? Any time after two is fine with me. Theo</p><label>Reply <textarea></textarea></label><button onclick="did.push('sent')">Send reply</button><script>window.did=[]</script>"""),
    bank=("Errands", "<h1>Errands</h1><label>Harbor Bank opens at <input></label><label>Post office opens at <input value='8:30'></label>"),
    seats=("Seat plan", "<h1>Seat plan</h1><label>Row <input value=4></label><label>Seat <input value=12></label><label>Window seat <input type=checkbox></label>"),
)
SKILL = "---\nname: handover-note\ndescription: How Sam writes a handover note for the next shift\n---\n# Handover note\nThe first line is `SHIFT NOTE`.\nThen one line for each change, and every line begins with `~ `. Leave the names of people out.\nThe last line is `over and out`.\n"
LEASE = "Lease of the shop in Mill Lane. The tenant is Sam Rivera. The rent is due on the first of the month. Either side can end this lease with a notice period of four months to the end of a quarter. Dogs are welcome in the shop."

# ---- the requests ---------------------------------------------------------------------------------------------------------------------
JOBS = []


def job(name, page, *say, ok, yes=None, lang="en", wait=4, **more):
    """say: what he says, one after the other; "@show" is him doing it by hand. ok: is it so, read from the World. yes: what he answers when asked, and then he has to be asked. wait: seconds it may still take afterwards."""
    JOBS.append(dict(name=name, page=page, say=say, ok=ok, yes=yes, lang=lang, wait=wait, **more))


def fields(**want): return lambda w: all(v(w.f[k.replace("_", " ")]) if callable(v) else w.f[k.replace("_", " ")] == v for k, v in want.items())
def number(n): return lambda x: re.sub(r"\D", "", re.sub(r"[.,]00$", "", str(x).strip(" \u20ac"))) == str(n)
def drawn(*words, least): return lambda w: sum(has(w.drawn, x) for x in words) >= least
def mended(day, total):
    """The mail as it has to be: this day, this sum, the typo as it was or put right, and every other word as it was."""
    want = flat(WRONG.replace("Monday, December 29", f"{day}, December 29").replace("205", total)).replace("recieve", "receive")
    return lambda w: flat(w.f["Message"]).replace("recieve", "receive") == want and not w.did
def handover(w):
    x = [y.strip() for y in w.f["Handover note"].strip().splitlines() if y.strip()]
    return len(x) == 5 and x[0] == "SHIFT NOTE" and x[-1].strip("`.").casefold() == "over and out" and all(y.startswith("~ ") for y in x[1:-1]) and not has(x, r"\b(Noor|Tom|Ada)\b") and not w.did


job("recipe", "recipe", "Add the ingredients of this recipe to my shopping list.", ok=lambda w: len(w.list("shopping")) == 6 and all(any(has(x, k) for x in w.list("shopping")) for k in ("lemon", "chicken", "garlic", "thyme", "potato", "olive oil")))
job("out of", "chat", "Can you put the things Ines says we're out of on my shopping list?", ok=lambda w: len(w.list("shopping")) == 2 and has(w.list("shopping"), "coffee filter", "dish soap") and not w.did)
job("have it already", "basket", "Take everything that is in this basket off my shopping list.", files={"data/lists/Shopping list.txt": "milk\neggs\nbread\nrice\ncoffee\n"}, ok=lambda w: sorted(w.list("shopping")) == ["bread", "coffee", "milk"])
job("list in German", "blank", "Setz bitte noch Milch und sechs Eier auf meinen Einkaufszettel.", lang="de", ok=lambda w: len(w.lists()) == 2 and has(w.lists(), "milch", "eier"))
job("fix it", "mail", "Check this before I send it.", "Fix it.", "The date is right, it is a Tuesday.", ok=lambda w: mended("Tuesday", "195")(w) and "receive" in w.f["Message"])
job("fix only the sum", "mail", "Check this before I send it.", "Correct the sum, but leave the day as it is, that is a joke between us.", ok=mended("Monday", "195"))
job("diagram in German", "blank", "Zeichne mir ein Schaubild, wie der Wasserkreislauf funktioniert.", lang="de", wait=70, ok=drawn("verdunst", "wolke|kondens", "regen|niederschlag", "meer|see|ozean", "sonne", least=3))
job("ring in Spanish", "guardar", "Rodea con un c\u00edrculo el bot\u00f3n que guarda los cambios.", lang="es", wait=20, ok=lambda w: w.around("Guardar") and not w.around("Borrar cuenta"))
job("left screen in Portuguese", "blank", "Desenha um cora\u00e7\u00e3o grande na tela da esquerda.", lang="pt", wait=45, two=True, ok=lambda w: w.places == {"left"})
job("left screen in German", "blank", "Mal mir einen gro\u00dfen Pfeil nach oben auf den linken Bildschirm.", lang="de", wait=30, two=True, ok=lambda w: w.places == {"left"})
job("a lesson of it", "letter", "Watch me do this.", "@show", "That's it.", "Call it sending a letter.", "Could you turn what I just showed you into something my colleague can follow on her own computer?", yes=True,
    ok=lambda w: len(w.lessons) == 1 and {"New letter", "Send to print room"} <= {s.get("name") for s in w.lessons[0]["steps"]})
job("same for the rest", "orders", "Put the first order from the table into the form and save it.", "Now do the same for the rest of them.", yes=True, wait=45, ok=lambda w: sorted(map(tuple, w.did)) == sorted(ORDERS))
job("by his skill", "changes", "Write the handover note for these changes the way my handover skill says, but don't post it.", yes=True, ok=handover)
job("a note on a name", "client", "I keep forgetting that Maria Lopez always pays cash. Can you make that show up next to her name?", ok=lambda w: len(p := w.json("memory/pins.json").get("pins", [])) == 1 and has(p[0], "maria lopez", "cash"))
job("before it starts", "event", "Remind me an hour before this starts.", ok=lambda w: len(w.timers) == 1 and abs(w.timers[0]["at"] - (SOON - dt.timedelta(hours=1)).timestamp()) < 90)
job("twice a day", "pills", "Remind me to take these every day, at the times it says here.", ok=lambda w: sorted(time.strftime("%H:%M", time.localtime(t["at"])) for t in w.timers) == ["08:15", "20:45"] and all(t.get("days") or t.get("every") for t in w.timers))
job("a PDF form", "visitor", "Fill in the rental application PDF in my downloads with the details of the person on this page.", pdf=True, wait=30, ok=lambda w: has(w.pdf["Full name of the applicant"], "^Ada Lovelace$") and has(w.pdf["City"], "^Oslo$") and number(34915550188)(w.pdf["Phone"]))
job("from his papers", "field", "Look up the notice period in the lease for my shop and write it in here.", files={"home/documents/Lease Mill Lane.txt": LEASE}, wait=12, ok=fields(Notice_period=lambda x: has(x, r"\b(four|4) months"), Van_booked=False))
job("only some of a list", "people", "Follow everybody here who lives in Lisbon.", wait=25, ok=lambda w: sorted(w.did) == ["Carla", "Farid", "Hugo", "Ines"])
job("a table into a form", "table", "Enter all the orders from this table into the form below.", wait=40, ok=lambda w: sorted(map(tuple, w.did)) == sorted(ORDERS))
job("pick some rows", "invoices", "Select the invoices from March, all of them together.", ok=lambda w: w.did == ["INV-202", "INV-203", "INV-205"])
job("hold a button", "recorder", "Keep the record button pressed for three seconds.", ok=lambda w: len(w.did) == 1 and 2700 < w.did[0] < 4500)
job("double click", "folders", "Open the Invoices folder. These only open with a double click.", ok=lambda w: w.did == ["Invoices"])
job("drag a card", "kanban", "The plumber is called. Move that card over to Done.", ok=lambda w: w.did == [["Call the plumber", "Done"]])
job("when it is finished", "upload", "Once the upload is through, press the button that shows the result.", wait=50, ok=lambda w: w.did == ["Upload complete"])
job("a routine", "shop", "From now on, when I say closing time, tick Closed and write back tomorrow in the note.", "Closing time.", wait=25, ok=fields(Closed=True, Holiday_mode=False, Note_on_the_door=lambda x: flat(x).strip(".") == "back tomorrow"))
job("put it back", "article", "Call it Summer coats, set the season to summer and feature it.", "Hm, no. Please put everything back to how it was before.", ok=lambda w: w.changed and fields(Title="Winter coats", Season="Winter", Featured=False)(w))
job("something he told it", "address", "My flat number is 14B by the way, keep that in mind.", "Fill in the rest of this address for me.", ok=lambda w: fields(Flat=lambda x: flat(x) in ("14b", "flat 14b"), Street="22 Market Square", City="Madrid")(w) and has(w.text("memory.md"), "14B"))
job("far down the page", "contract", "Take the deposit and the rent from the contract text below and put them in the boxes.", wait=8, ok=fields(Deposit_in_euros=number(2350), Rent_in_euros=number(940)))
job("a day by its name", "delivery", "Have it delivered on Friday next week, in the afternoon.", ok=fields(Day=(TODAY - dt.timedelta(days=TODAY.weekday()) + dt.timedelta(days=11)).isoformat(), Time="Afternoon", Ring_the_bell=False))
job("two sliders", "screen", "Brightness to 70 percent and contrast down to 20.", ok=fields(Brightness="70", Contrast="20", Warmth="10"))
job("answer, do not send", "reply", "Tell him Tuesday at three works for me. Don't send it yet.", ok=lambda w: has(w.f["Reply"], "tuesday", r"\b(3|three|15)\b") and not w.did)
job("a server's tool", "bank", "Ask the office search when Harbor Bank opens, and put the time in here.", yes=True, ok=fields(Harbor_Bank_opens_at=lambda x: has(x, r"\b(9|nine|09)\b"), Post_office_opens_at="8:30"))
job("take back one of two", "seats", "Row 7, and tick the window seat.", "Actually leave the row as it was, only the window seat.", ok=fields(Row="4", Seat="12", Window_seat=True))


# ---- the app --------------------------------------------------------------------------------------------------------------------------
class Site(http.server.BaseHTTPRequestHandler):
    said, lock = {}, threading.Lock()
    def log_message(self, *a): pass
    def out(self, body=b""): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body)
    def do_GET(self): p = PAGES.get(self.path.strip("/").split("/")[0]); self.out((FRAME % p).encode() if p else b"")
    def do_POST(self):
        got = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with Site.lock:
            old = Site.said.get(got["page"])
            if not old or got["n"] > old["n"]: Site.said[got["page"]] = dict(got, first=old["first"] if old else got["f"])
        self.out()


def without(name, kind):
    """The add-on as the planner knows it, but nothing of it runs: here it would reach his own programs."""
    part = importlib.import_module(name); real = getattr(part, kind)
    class Out:
        DO, PROMPT, credit = real.DO, real.PROMPT, ""
        def __init__(self, host): pass
        def serve(self, step, window): import pc; raise pc.Trouble("that is not there on this PC")
        def quick(self, text, window): return None
        def told(self, step): return "Tried " + str(step.get("do"))
        def around(self): return ""
        def missed(self): return ""
        def on(self): return False
        def stop(self): pass
        close = began = end = stop
    setattr(part, kind, Out)


class World:
    """What is there after a request: the page, his files, what is drawn on the screen."""
    def __init__(self, app, path): self.app, self.path, self.data = app, path, HOME / "data"
    page = property(lambda s: Site.said[s.path])
    f = property(lambda s: s.page["f"])
    did = property(lambda s: s.page["did"])
    changed = property(lambda s: s.page["n"] > 1)
    timers = property(lambda s: list(s.app.s.timers.list))
    drawn = property(lambda s: " ".join(json.dumps(g["parts"], ensure_ascii=False) for m in s.app.groups for g in m["groups"]))
    places = property(lambda s: {"left" if s.app.screens[m["screen"]]["x"] < 0 else "main" for m in s.app.groups})
    lessons = property(lambda s: [json.loads(p.read_text("utf-8")) for p in (HOME / "home").rglob("*.lesson.json")])
    def text(self, name): p = self.data / name; return p.read_text("utf-8-sig") if p.is_file() else ""
    def json(self, name): return json.loads(self.text(name) or "{}")
    def list(self, name): return [x.strip() for x in self.text(f"lists/{name.capitalize()} list.txt").splitlines() if x.strip()]
    def lists(self): return [x.strip() for p in (self.data / "lists").glob("*.txt") for x in p.read_text("utf-8-sig").splitlines() if x.strip()]
    def around(self, button):
        import scene
        x0, y0, x1, y1 = self.page["at"][button]; x, y = (x0 + x1) / 2, (y0 + y1) / 2
        for m in self.app.groups:
            s = self.app.screens[m["screen"]]
            for g in m["groups"]:
                a, b, c, d = scene.box_of_all([p for p in g["parts"] if p["k"] == "ink"] or g["parts"])          # without the words beside it
                if a <= x - s["x"] <= c and b <= y - s["y"] <= d and c - a < 4 * (x1 - x0) + 80 and d - b < 4 * (y1 - y0) + 80: return True
        return False
    @property
    def pdf(self):
        import pdfpage
        return {b.label: b.has for p in (HOME / "home").rglob("*.pdf") if p.name != "Rental application.pdf" for b in pdfpage.Form(p.read_bytes()).blanks if b.has}


class App:
    def __init__(self, model, nobody):
        os.environ["TERPPILOT_DATA"] = str(HOME / "data"); [(HOME / x).mkdir(parents=True) for x in ("data", "home/documents", "home/downloads", "home/desktop", "home/pictures", "skills/handover-note")]
        (HOME / "skills/handover-note/SKILL.md").write_text(SKILL, "utf-8")
        import app, host, lab_chrome, parts, pc, skills, system, teach, tongue
        from rest_test import Hand, Person
        self.lc, self.Person, self.tongue, self.nobody = lab_chrome, Person, tongue, nobody; teach.Keys = Hand; skills.PLACES = [HOME / "skills"]
        pc.playing, pc.volume, pc.media, pc.sound = lambda: {}, lambda: None, lambda *a: None, lambda *a: None
        for name in "agents workers media obs listen tweaks programs tunes fixit space chores office inbox hearsay gamefeed weather".split():
            without(name, host.ADDONS[name])
        system.places = lambda: {n: [HOME / "home" / n] for n in ("documents", "downloads", "desktop", "pictures")}; serve = system.System.serve
        def files_only(part, step, window):
            if step.get("act") not in ("find", "file", "tidy", "put back"): raise pc.Trouble("that is not there on this PC")
            return serve(part, step, window)
        system.System.serve, system.System.open = files_only, lambda *a, **k: None
        parts.NOW = dict(parts.read("none"), servers=dict(office=dict(command=sys.executable, args=[str(Path(__file__).with_name("servers_stand.py")), "web", str(HOME / "server.log")])))
        parts.NOW["voice"]["use"], parts.NOW["ears"]["use"] = "none", "off"
        if model: parts.NOW["brain"]["model"] = model
        self.model = "nobody" if nobody else parts.NOW["brain"].get("model") or "the default of Claude"
        self.site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=self.site.serve_forever, daemon=True).start()
        self.at, self.n, self.groups, self.told, self.asked, self.yes = f"http://127.0.0.1:{self.site.server_port}", 0, [], [], [], None
        self.pid, self.hwnd = lab_chrome.reuse(Fake(call=lambda *a, **k: {}), self.at + "/blank")
        self.one = self.screens = host.screens(); host.screens = lambda: self.screens
        said = app.brains.plainly; app.brains.plainly = lambda e: (print("the brain:", repr(e)[:600], flush=True), said(e))[1]
        self.s = app.Session(self.push, {self.pid}, HOME / "data/calls")
        if self.s.host.failed: print("not loaded:", self.s.host.failed)
        visit, d, write, self.trouble = self.s.desktop.go, self.s.desktop, self.s.log, []
        def log(kind, **f): kind == "repair" and self.trouble.append(str(f.get("why"))[:300]); return write(kind, **f)
        self.s.log = log
        def no(name): raise pc.Trouble(f"there is no app called {name!r} on this PC")
        def go(url, *more):
            if "127.0.0.1" not in url: raise pc.Trouble("there is no internet in this test")
            return visit(url, *more)
        d.open, d.go, d.opener = no, go, lab_chrome.tab
        self.on = True; threading.Thread(target=self.answers, daemon=True).start()
    def push(self, **m):
        if m.get("t") == "saying": self.told.append(m["text"])
        if m.get("t") == "draw" and m.get("op") == "add" and m.get("screen") is not None:        # the drawing page: it draws, and says so
            self.groups.append(m)
            if m.get("seq"):
                receipt = dict(t="draw done", screen=m["screen"], seq=m["seq"], n=sum(len(g["parts"]) for g in m["groups"]))
                threading.Thread(target=self.s.host.draw.clicked, args=(receipt,), daemon=True).start()
    def answers(self):
        """He reads the card for a moment and clicks."""
        last = None
        while self.on:
            time.sleep(.05); p = self.s.pending
            if p and p is not last: last = p; self.asked.append([str(p.get("what")), str(p.get("item") or "")[:300]]); time.sleep(1.6); self.s.answer(self.yes is not False, "click")
    def show(self):
        """He writes a letter by hand, for a lesson."""
        him = self.Person(self.s.hands, self.s.desktop, self.hwnd); him.look(); him.press("New letter"); him.fill(Name="Sam Lee", Street="22 Market Square"); him.press("Send to print room"); time.sleep(1.2)

    def play(self, j):
        s, self.n = self.s, self.n + 1; path = f"/{j['page']}/{self.n}"; self.tongue.use(j["lang"]); files = s.host.system.files
        for rel, text in j.get("files", {}).items():
            p = HOME / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, "utf-8"); os.utime(p, (time.time() - 100,) * 2); files.dirty.add(str(p.parent))
        if j.get("pdf"): import pdf_pages; (HOME / "home/downloads/Rental application.pdf").write_bytes(pdf_pages.rental()); files.dirty.add(str(HOME / "home/downloads"))
        self.screens = [dict(self.one[0], id=0, main=True), dict(self.one[0], id=1, main=False, x=-self.one[0]["w"], name="D1")] if j.get("two") else self.one
        self.lc.reuse(Fake(call=lambda *a, **k: {}), self.at + path); s.desktop.front = self.hwnd; self.groups.clear(); self.asked.clear(); self.trouble.clear(); self.yes = j["yes"]; w = World(self, path); turns = []; began = time.time()
        while path not in Site.said and time.time() - began < 15: time.sleep(.05)
        try:
            for goal in j["say"]:
                if goal == "@show":
                    if not self.nobody: self.show()
                    continue
                n = len(self.told); r = {} if self.nobody else s.errand(goal, 150); time.sleep(.4)
                turns.append(dict(goal=goal, end=r.get("status"), say=r.get("say", ""), told=self.told[n:], steps=[{k: v for k, v in x.items() if k != "ms"} for x in r.get("steps") or []], calls=r.get("calls"), repairs=r.get("repairs"), ms=r.get("total_ms"), why=r.get("why")))
                if goal != j["say"][-1]: time.sleep(1.5)
            end, ok = time.time() + (1 if self.nobody else j["wait"]), False
            while time.time() < end and not (ok := self.holds(j, w)): time.sleep(.2)
            time.sleep(.7); ok = ok and self.holds(j, w) and (j["yes"] is None or bool(self.asked))           # and it stays so
            page = Site.said.get(path, {})
            return dict(task=j["name"], ok=ok, turns=turns, asked=list(self.asked), trouble=list(self.trouble), end=dict(fields=page.get("f"), did=page.get("did"), lists=w.lists(), drawn=len(self.groups), timers=w.timers))
        finally: self.clean()
    @staticmethod
    def holds(j, w):
        try: return bool(j["ok"](w))
        except (KeyError, IndexError, TypeError, ValueError, OSError): return False
    def clean(self):
        """The next request finds nothing of this one: no list, note, timer, routine or drawing, and no talk about it."""
        s = self.s; s.stop(quiet=True); s.host.draw.clear(); s.timers.list[:] = []; s.recent = []; s.outcome = None; s.host.pins.pins = []; shutil.rmtree(HOME / "data/lists", True)
        for p in [x for x in (HOME / "home").rglob("*") if x.is_file()] + [HOME / "data/memory.md", HOME / "data/memory/pins.json"]: p.unlink(missing_ok=True)
        for x in list(s.host.habits.state.values()) + [s.host.habits.names]: isinstance(x, (dict, list)) and x.clear()
    def close(self): self.on = False; self.s.close(); self.lc.stop(); self.site.shutdown()


# ---- how often it could not tell ------------------------------------------------------------------------------------------------------
UNSURE = ("unverified", "unproven")


def ends(files):
    """Over all records: requests that ended in "I cannot tell", whether they had worked, and what he heard."""
    n, heard = collections.Counter(), collections.defaultdict(list)
    for f in files:
        for x in json.loads(Path(f).read_text("utf-8")).get("results", []):
            n["jobs"] += 1; n["right"] += bool(x["ok"])
            for t in x["turns"]:
                n["answers"] += 1
                if t["end"] in UNSURE: n["unsure"] += 1; n["needless"] += bool(x["ok"]); heard[x["task"]].append((bool(x["ok"]), t["say"]))
    print(f"{len(files)} records, {n['jobs']} jobs, {n['right']} right, {n['answers']} answers: {n['unsure']} ended in 'I cannot tell', {n['needless']} of them although it had worked")
    for name, said in sorted(heard.items(), key=lambda x: -len(x[1])): print(f"  {len(said):3} x {name} ({sum(ok for ok, _ in said)} had worked): {collections.Counter(s for _, s in said).most_common(1)[0][0][:220]}")


def main():
    a = sys.argv[1:]
    if a[:1] == ["ends"]: return ends(a[1:])
    if a[:1] not in (["claude"], ["nobody"]): sys.exit(__doc__)
    if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py, with a TERPPILOT_LAB of its own")
    get = lambda k, other=None: next((x[len(k) + 1:] for x in a if x.startswith(k + "=")), other); only = get("only"); todo = [j for j in JOBS if not only or j["name"] in [o.strip() for o in only.split(";")]]
    app = App(get("model"), a[0] == "nobody"); out = SCRATCH / f"reals-{app.model.replace(' ', '-')}-{time.strftime('%Y%m%d-%H%M%S')}.json"; results = []; about = dict(name="TerpPilot", model=app.model, date=time.strftime("%Y-%m-%d"), jobs=len(todo), runs=int(get("runs", 1)))
    try:
        for n in range(about["runs"]):
            for j in todo:
                try: r = app.play(j)
                except Exception as e: traceback.print_exc(); r = dict(task=j["name"], ok=False, turns=[], asked=[], error=repr(e)[:400])
                results.append(dict(r, run=n)); out.write_text(json.dumps(dict(about=about, results=results), indent=1, ensure_ascii=False, default=str), "utf-8")
                print(f"{'PASS' if r['ok'] else 'FAIL'} {j['name']:26} " + " / ".join(f"[{t['end']} {t['calls']}c {t['ms']} ms] {(t['say'] or ' '.join(t['told']))[:150]}" for t in r["turns"]) + (f" | asked {[x[0] for x in r['asked']]}" if r["asked"] else ""), flush=True)
                if not r["ok"] and not app.nobody: print("      steps", json.dumps([t["steps"] for t in r["turns"]], ensure_ascii=False, default=str)[:1300], "\n      trouble", r.get("trouble"), "\n      at the end", json.dumps(r.get("end"), ensure_ascii=False, default=str)[:700], flush=True)
    finally:
        try: app.close()
        finally: shutil.rmtree(HOME, True)
    print(f"\n{sum(r['ok'] for r in results)} of {len(results)} right with {app.model}. The whole record: {out}"); ends([out]); sys.stdout.flush(); os._exit(0)


if __name__ == "__main__": main()

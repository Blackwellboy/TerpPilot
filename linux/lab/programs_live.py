"""Works in real big programs on a desktop of its own: lab/desks/x11.sh -- python3 lab/programs_live.py [firefox] [electron] [writer] [calc] [qt6] [thunderbird], or lab/desks/sway.sh python3 lab/programs_live.py …

What is not installed is skipped. TERP_FIREFOX, TERP_ELECTRON and TERP_THUNDERBIRD name a program that is somewhere else. Pages come from this PC alone. --rows shows all that is read.
"""
from __future__ import annotations

import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from terp.core import Trouble  # noqa: E402

SEEN = "document.getElementById('st').textContent"
FORM = """<!doctype html><meta charset=utf-8><title>Order desk</title><body style="font:16px sans-serif">
<h1>Order form</h1><p>Please read the <a href="/two">second page</a> first. <a href="#end">To the end</a></p><p id=st role=status>Nothing sent</p>
<form onsubmit="SEEN='Sent '+[n.value,m.value,c.value,g.checked,document.querySelector('[name=w]:checked').value,t.value,a.value,d.value].join('|');return false">
<label>Name <input id=n value="Old name"></label> <input id=m placeholder="you@example.com"> <label>Password <input id=p type=password value=hunter2></label>
<label>Shown secret <input type=password value=abc></label><br>
<label>Notes <textarea id=t></textarea></label> <label>Country <select id=c><option>Germany<option>France<option>Spain</select></label> <label>Amount <input type=number id=a value=2 min=1 max=50></label> <label>Day <input id=d type=date value=2030-01-02></label><br>
<label>Colours <select id=many size=3 multiple><option>Red<option>Green<option>Blue</select></label>
<label><input type=checkbox id=g> Gift wrap</label> <fieldset><legend>Delivery</legend><label><input type=radio name=w value=fast checked> Express</label> <label><input type=radio name=w value=slow> Standard</label></fieldset>
<button>Send order</button> <button type=button disabled>Refund</button> <button type=button onclick="this.setAttribute('aria-pressed',this.getAttribute('aria-pressed')!='true')" aria-pressed=false>Star</button></form>
<div id=ed contenteditable role=textbox aria-multiline=true aria-label="Message" style="border:1px solid;min-height:30px"></div>
<div id=ed2 contenteditable aria-label="Plain editor" style="border:1px solid;min-height:30px"><p>First line</p><p>Second <b>bold</b> line</p></div>
<div role=button tabindex=0 onclick="SEEN='div clicked'">Fancy button</div> <span onclick="SEEN='span clicked'" style="cursor:pointer">Bare words</span>
<div role=tablist><span role=tab tabindex=0 aria-selected=true onclick="pick(this)">First tab</span> <span role=tab tabindex=0 aria-selected=false onclick="pick(this)">Second tab</span></div>
<details><summary>More about this</summary><p>Hidden words</p></details>
<iframe src="/frame" width=500 height=90 title="Inner page"></iframe><div id=host></div>
<table border=1><tr><th>Article<th>Price</tr><tr><td>Lamp<td>12.50</tr></table><ul id=u></ul><h2 id=end>The very end</h2><button onclick="SEEN='last pressed'">Last button</button>
<script>const r=host.attachShadow({mode:'open'});r.innerHTML='<label>Shadow box <input id=s></label> <button>Shadow button</button><p id=o>quiet</p>';r.querySelector('button').onclick=()=>{r.getElementById('o').textContent='shadow says '+r.getElementById('s').value};
function pick(x){for(const k of x.parentNode.children)k.setAttribute('aria-selected',k==x)}
for(let i=1;i<=400;i++){let l=document.createElement('li');l.innerHTML='Line '+i+' <a href="#l'+i+'">open '+i+'</a>';u.append(l)}</script>""".replace("SEEN", SEEN)
FRAME = """<title>Inner page</title><label>Inner box <input id=i></label> <label>Inner password <input type=password value=hunter3></label> <button onclick="o.textContent='inner says '+i.value">Inner button</button> <span id=o>silent</span>"""
right, wrong = 0, []


def check(what: str, ok, more="") -> bool:
    global right
    right += bool(ok)
    if not ok:
        wrong.append(what)
    print(("  ok    " if ok else "  WRONG ") + what + ("" if ok else f"   {str(more)[:900]}"), flush=True)
    return bool(ok)


def tried(what: str, do, wait: float = 0):
    """It has to run without an error, and what comes back must not be False."""
    t, last = time.monotonic(), None
    while True:
        try:
            got = do()
            if got is not False and got is not None or not wait:
                break
            last = got
        except Exception as e:
            got = last = e
            if not wait:
                break
        if time.monotonic() - t > wait:
            got = last if last is not None else False
            break
        time.sleep(.1)
    bad = isinstance(got, Exception)
    if bad and not isinstance(got, Trouble):
        traceback.print_exception(got)
    check(f"{what} ({(time.monotonic() - t) * 1000:.0f} ms)", not bad and got is not False, f"{type(got).__name__}: {got}")
    return None if bad else got


def lines(s) -> list[str]:
    return [("w " if r.web else "  ") + r.line() for r in s.rows]


def row(s, label: str, kind: str = "", web: bool | None = None, fresh: bool = True):
    if fresh:
        s.read()
    fits = sorted((r for r in s.rows if (not kind or r.kind == kind) and (web is None or r.web == web)), key=lambda r: r.kind == "text")
    got = next((r for r in fits if r.label == label), None) or next((r for r in fits if label.lower() in f"{r.label} {r.hint}".lower()), None)
    if not got:
        raise Trouble(f"no {kind or 'row'} {label!r} in " + " / ".join(lines(s))[:700])
    return got


def shows(s, words: str, wait: float = 2.5) -> bool:
    end = time.monotonic() + wait
    while True:
        try:
            s.read()
            if any(words in f"{r.label} {r.value}" for r in s.rows):
                return True
        except Trouble:
            pass
        if time.monotonic() > end:
            return False
        time.sleep(.08)


def secrets_kept(s, *words: str) -> bool:
    return not any(w in f"{r.label} {r.value} {r.hint} {s.whole(r)}" for r in s.rows for w in words)


def page_work(s) -> None:
    """The same form in every kind of browser."""
    tried("press a link inside the page", lambda: s.press(row(s, "To the end", "link")) or shows(s, "The very end"))
    tried("scroll to the top", lambda: s.scroll("top") or shows(s, "Order form"))
    for label, value in (("Name", "Emil Ünal"), ("you@example.com", "emil@example.org"), ("Notes", "Two lines\nof notes"), ("Country", "France"), ("Amount", "7"), ("Day", "2031-05-06"), ("Message", "Hello Maya,\nsee you ☕"), ("Plain editor", "New words"), ("Inner box", "deep"), ("Shadow box", "dark")):
        def put():
            r = row(s, label, web=True)
            s.set(r, value)
            got = row(s, label, web=True)
            if label == "Day":
                return sorted(re.findall(r"\d+", got.value)) == ["05", "06", "2031"] or Trouble_(got.line())
            return re.sub(r"\s+", " ", s.whole(got) if got.holds_text else got.value).strip() == re.sub(r"\s+", " ", value) or Trouble_(f"it shows {got.line()}")
        tried(f"set {label}", put)
    tried("add to Notes", lambda: s.set(row(s, "Notes", web=True), "and more", add=True) or "and more" in s.whole(row(s, "Notes", web=True)))
    tried("tick Gift wrap", lambda: s.set(row(s, "Gift wrap", "checkbox"), "on") or row(s, "Gift wrap").selected)
    tried("choose Standard", lambda: s.press(row(s, "Standard", "radio")) or row(s, "Standard").selected)
    tried("Express is off now", lambda: row(s, "Express").selected is False)
    tried("choose Blue in the list", lambda: s.press(row(s, "Blue", web=True)) or bool(row(s, "Blue").selected))
    tried("send the form", lambda: s.press(row(s, "Send order", "button")) or shows(s, "Sent Emil Ünal|emil@example.org|France|true|slow|Two lines") or Trouble_(next((x for x in lines(s) if "Sent" in x or "Nothing sent" in x), "")))
    tried("a disabled button stays alone", lambda: refuses(lambda: s.press(row(s, "Refund"))))
    tried("a button that stays in", lambda: s.press(row(s, "Star")) or bool(row(s, "Star").selected))
    tried("a button made of a div", lambda: s.press(row(s, "Fancy button")) or shows(s, "div clicked"))
    tried("words that can be pressed", lambda: s.press(row(s, "Bare words")) or shows(s, "span clicked"))
    tried("a tab inside the page", lambda: s.press(row(s, "Second tab", "tab")) or bool(row(s, "Second tab").selected))
    tried("open what is folded", lambda: s.press(row(s, "More about this")) or shows(s, "Hidden words"))
    tried("a button in a frame", lambda: s.press(row(s, "Inner button")) or shows(s, "inner says deep"))
    tried("a button in a shadow tree", lambda: s.press(row(s, "Shadow button")) or shows(s, "shadow says dark"))
    refuses(lambda: s.scroll("top"))
    s.read()
    for label in ("Password", "Shown secret", "Inner password"):
        tried(f"{label} is secret", lambda: row(s, label, "field", True).secret and refuses(lambda: s.set(row(s, label, "field", True), "x")))
    check("no secret is told", secrets_kept(s, "hunter2", "hunter3", "abc", "•••"))

    def type_there():
        s.focus(row(s, "Password", "field", True))
        return refuses(lambda: s.type("oops")) and refuses(lambda: s.replace("oops")) and s.selection() == "" and s.focused().secret
    tried("nothing is typed in a password box that has the cursor", type_there)
    tried("type where the cursor is", lambda: s.focus(row(s, "Name", "field", True)) or s.key_press("end") or s.type("!") or row(s, "Name", "field", True).value == "Emil Ünal!")
    tried("focused() is that box", lambda: s.focused().label == "Name")
    tried("replace what is selected", lambda: s.key_press("ctrl+a") or time.sleep(.3) or s.selection() == "Emil Ünal!" and bool(s.replace("Ada")) and shows(s, "Ada"))
    first = {r.label for r in s.rows if r.web}
    tried("scroll down", lambda: s.scroll("down") or s.read() or bool({r.label for r in s.rows} - first))
    tried("scroll up", lambda: s.scroll("up") or s.read() or bool({r.label for r in s.rows if r.web} & first))
    tried("scroll to the end", lambda: s.scroll("bottom") or shows(s, "The very end"))
    tried("the last button", lambda: s.press(row(s, "Last button")) or s.scroll("top") or shows(s, "last pressed"))
    print(f"        read in {s.ms} ms, {len(s.rows)} rows, partial {s.partial}")


def Trouble_(text: str) -> bool:
    print("       ", text)
    return False


def refuses(f) -> bool:
    try:
        f()
    except Trouble:
        return True
    return False


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        page = FORM if self.path == "/" else FRAME if self.path == "/frame" else f"<title>Page {self.path}</title><h1>Hello from {self.path}</h1><p>Some words</p><a href=/>Back to the form</a>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page.encode())

    def log_message(self, *a):
        pass


def entry(name: str, command: str, more: str = "", id_: str = "") -> None:
    at = Path(os.environ["XDG_DATA_HOME"]) / "applications"
    at.mkdir(parents=True, exist_ok=True)
    (at / f"{id_ or name.lower()}.desktop").write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec={command}\n{more}")


def firefox(desk, url: str) -> None:
    program = os.environ.get("TERP_FIREFOX") or shutil.which("firefox")
    if not program:
        return print("  skipped: no Firefox")
    at = Path(os.environ["HOME"]) / "fox"
    at.mkdir()
    prefs = {"browser.shell.checkDefaultBrowser": False, "browser.aboutwelcome.enabled": False, "datareporting.policy.dataSubmissionEnabled": False, "network.proxy.type": 0, "browser.startup.homepage_override.mstone": "ignore", "toolkit.telemetry.enabled": False,
             "termsofuse.bypassNotification": True, "browser.startup.page": 0, "browser.newtabpage.activity-stream.feeds.topsites": False, "app.normandy.enabled": False, "browser.sessionstore.resume_from_crash": False}
    (at / "user.js").write_text("".join(f'user_pref("{k}", {str(v).lower() if isinstance(v, (bool, int)) else chr(34) + v + chr(34)});\n' for k, v in prefs.items()))
    entry("Firefox", f"{program} --profile {at} %u", "Categories=Network;WebBrowser;\nMimeType=text/html;x-scheme-handler/https;x-scheme-handler/http;\nStartupWMClass=firefox\n")
    desk.apps.refresh(True)
    s = tried("open a page in a browser that is not running", lambda: desk.go(url))
    if not s or not tried("the page is there", lambda: shows(s, "Order form"), 15):
        return print("       ", s and lines(s))
    if "--rows" in sys.argv:
        print("\n".join(lines(s)))
    check("it is a browser", s.is_browser and "firefox" in s.app.lower(), (s.app, s.bundle, s.is_browser))
    check("address and host", s.url == url and s.host == "127.0.0.1", (s.url, s.host))
    page_work(s)
    tried("the link to the second page", lambda: s.press(row(s, "second page", "link")) or shows(s, "Hello from /two") and s.url.endswith("/two"))
    tried("back with the keys", lambda: s.key_press("alt+left") or shows(s, "Order form") and s.url.split("#")[0] == url)
    s = tried("another page opens in a tab", lambda: (x := desk.go(url + "three", s)) and shows(x, "Hello from /three") and x) or s
    tried("both tabs are listed, one is chosen", lambda: s.read() or [r.label for r in s.rows if r.kind == "tab" and r.selected] == ["Page /three"] and any("Order desk" in r.label for r in s.rows if r.kind == "tab") or Trouble_(str([r.line() for r in s.rows if r.kind == "tab"])))
    tried("go to the other tab", lambda: s.press(row(s, "Order desk", "tab")) or shows(s, "Order form") and s.url.split("#")[0] == url)
    tried("still one window", lambda: len(desk.windows()) == 1)

    def address():
        r = next(r for r in s.rows if r.kind in ("field", "popup") and not r.web)
        s.set(r, url + "four")
        s.focus(row(s, r.label, web=False))
        s.key_press("enter")
        return shows(s, "Hello from /four")
    tried("the address bar", address)
    tried("a command that is not there", lambda: refuses(lambda: s.menu(["File", "Not there"])) and shows(s, "four"))
    tried("a command in a menu in a menu", lambda: s.menu(["View", "Zoom", "Zoom In"]) or True)
    tried("a menu command", lambda: s.menu(["File", "New Tab"]) or shows(s, "New Tab"))
    tried("close the tab", lambda: s.key_press("ctrl+w") or shows(s, "Hello from /four"))
    tried("find in the page", lambda: s.key_press("escape") or s.key_press("ctrl+f") or time.sleep(.6) or row(s, "Find in page", "field").kind == "field")
    tried("quit", lambda: desk.quit("firefox") or not desk.is_running("firefox"))


def electron(desk, url: str) -> None:
    program = os.environ.get("TERP_ELECTRON") or shutil.which("electron")
    if not program:
        return print("  skipped: no Electron")
    at = Path(os.environ["HOME"]) / "tool"
    at.mkdir()
    (at / "package.json").write_text('{"name":"practice-tool","version":"1.0.0","main":"main.js"}')
    (at / "main.js").write_text("""const {app,BrowserWindow,Menu}=require('electron');app.whenReady().then(()=>{const w=new BrowserWindow({width:1200,height:850,title:'Practice Tool'});
const say=t=>()=>w.webContents.executeJavaScript(`document.getElementById('st').textContent=${JSON.stringify(t)}`);
Menu.setApplicationMenu(Menu.buildFromTemplate([{label:'File',submenu:[{label:'New Note',accelerator:'Ctrl+N',click:say('note made')},{label:'Export',submenu:[{label:'As Text',click:say('text exported')}]},{role:'quit'}]},{role:'editMenu'}]));
w.loadURL(process.argv[process.argv.length-1])});app.on('window-all-closed',()=>app.quit());""")
    entry("Practice Tool", f"{program} --no-sandbox --disable-gpu {at} {url}", id_="practice-tool")
    desk.apps.refresh(True)
    s = tried("open it", lambda: desk.open("practice tool"))
    if not s or not tried("the page is there", lambda: shows(s, "Order form"), 15):
        return print("       ", s and lines(s))
    if "--rows" in sys.argv:
        print("\n".join(lines(s)))
    check("it is no browser", not s.is_browser, (s.app, s.bundle))
    page_work(s)
    tried("a command that is not there", lambda: refuses(lambda: s.menu(["File", "Not there"])))
    tried("a menu command", lambda: s.menu(["File", "New Note"]) or shows(s, "note made"))
    tried("a menu in a menu", lambda: s.menu(["File", "Export", "As Text"]) or shows(s, "text exported"))
    tried("quit", lambda: desk.quit("practice tool") or True)


def office(desk, name: str, title: str):
    if not shutil.which("soffice"):
        return print("  skipped: no LibreOffice")
    s = tried("open it", lambda: desk.open(name))
    if not s:
        return None

    def there():
        w = desk.current()
        w.read()
        return w if (title in w.title or "Tip" in w.title) and len(w.rows) > 2 else None
    s = tried("its window is there", there, 25)
    for _ in range(20):                                         # the first start of the day has a tip over the window
        time.sleep(.1)
        if (w := desk.current()) and "Tip" in w.title:
            tried("press OK in the tip", lambda: w.read() or w.press(row(w, "OK", "button")) or True)
            break
    s = tried("its window is in front", lambda: (w := there()) and title in w.title and w, 5) or s
    if s and "--rows" in sys.argv:
        print("\n".join(lines(s)))
    return s


def writer(desk, url: str) -> None:
    s = office(desk, "libreoffice writer", "Writer")
    if not s:
        return
    tried("type a letter", lambda: s.type("Dear Maya,\nsee you on Friday ü.") or shows(s, "see you on Friday ü."))
    tried("Enter makes a new line", lambda: s.key_press("enter") or s.type("Third part") or shows(s, "Third part"))
    tried("select all by menu", lambda: s.menu(["Edit", "Select All"]) or "Friday" in s.selection() or Trouble_(repr(s.selection())))
    old = s.selection()

    def over():
        back = s.replace("One\nTwo")
        there = shows(s, "Two") and not shows(s, "Friday", .1)
        back()
        s.menu(["Edit", "Select All"])
        return there and s.selection() == old or Trouble_(f"{s.selection()!r} was {old!r}")
    tried("replace all of it, and take it back", over)
    shows(s, "Bold")
    tried("bold", lambda: s.press(row(s, "Bold", "button")) or bool(row(s, "Bold", "button").selected))
    tried("many menu commands", lambda: len(s.menu_commands()) > 100)
    tried("a shortcut", lambda: s.shortcut(["Edit", "Select All"]) == "ctrl+a" or Trouble_(s.shortcut(["Edit", "Select All"])))
    tried("a menu command", lambda: s.menu(["Tools", "Word Count"]) or True)

    def count():
        w = desk.current()
        if w is None:
            return None
        w.read()
        return w if any("Words" in r.label for r in w.rows) else None
    w = tried("its dialog", count, 4)
    if w:
        tried("close the dialog", lambda: w.press(row(w, "Close", "button")) or True)
        time.sleep(.5)
    s = desk.current()
    tried("write all of it anew", lambda: s.read() or rewrite(s))
    tried("quit asks about the work", lambda: refuses(lambda: desk.quit("writer")))
    end(desk, "Don’t Save", "Don't Save")


def rewrite(s) -> bool:
    area = max((r for r in s.rows if r.kind == "area"), key=lambda r: r.frame.w * r.frame.h if r.frame else 0)
    s.focus(area)
    s.key_press("ctrl+a")
    s.type("All new")
    return shows(s, "All new") and not shows(s, "Friday", .1)


def end(desk, *words: str) -> None:
    def leave():
        w = desk.current()
        w.read()
        r = next((r for r in w.rows if r.kind == "button" and r.label.replace("’", "'") == "Don't Save"), None)
        return bool(r and (w.press(r) or True)) or Trouble_(str(lines(w))[:900])
    tried("leave without saving", leave, 2)
    time.sleep(1.5)


def calc(desk, url: str) -> None:
    s = office(desk, "libreoffice calc", "Calc")
    if not s:
        return
    tried("cells can be read", lambda: any(r.kind in ("row", "field") and re.search(r"\bA1\b", r.label) for r in s.rows) or Trouble_(str(lines(s))[:1500]))
    tried("type in the first cell", lambda: s.type("12") or s.key_press("enter") or s.type("30") or s.key_press("enter") or s.type("=A1+A2") or s.key_press("enter") or shows(s, "42"))
    tried("set a cell", lambda: s.set(row(s, "A1"), "20") or shows(s, "50"))
    tried("press a cell", lambda: s.press(row(s, "B2")) or s.type("here") or s.key_press("enter") or row(s, "B2").value == "here")
    tried("a word that it completes stays as it was said", lambda: s.set(row(s, "B3"), "her") or row(s, "B3").value == "her")
    tried("empty a cell", lambda: s.set(row(s, "B2"), "") or row(s, "B2").value == "")
    tried("a price is written its own way", lambda: s.set(row(s, "B2"), "$5") or "5" in row(s, "B2").value)
    if "--rows" in sys.argv:
        s.read()
        print("\n".join(lines(s)))
    print(f"        read in {s.ms} ms, {len(s.rows)} rows, partial {s.partial}")
    tried("quit asks about the work", lambda: refuses(lambda: desk.quit("calc")))
    end(desk)


def qt6(desk, url: str) -> None:
    """The practice window of this folder, with PyQt6."""
    if subprocess.run([sys.executable, "-c", "import PyQt6.QtWidgets"], capture_output=True, timeout=20).returncode:
        return print("  skipped: no PyQt6")
    at = Path(os.environ["HOME"]) / "six.py"
    at.write_text("""import sys
from PyQt6 import QtWidgets as Q, QtGui
a=Q.QApplication(sys.argv);w=Q.QMainWindow();w.setWindowTitle('Six');c=Q.QWidget();w.setCentralWidget(c);f=Q.QFormLayout(c)
n=Q.QLineEdit();p=Q.QLineEdit('hunter2');p.setEchoMode(Q.QLineEdit.EchoMode.Password);t=Q.QTextEdit();b=Q.QComboBox();b.addItems(['Germany','France','Spain']);g=Q.QCheckBox('Gift wrap');s=Q.QSpinBox();s.setMaximum(50);l=Q.QListWidget();l.addItems(['Red','Green','Blue'])
tabs=Q.QTabWidget();tabs.addTab(Q.QLabel('page one'),'First');tabs.addTab(Q.QLabel('page two'),'Second');o=Q.QLabel('Nothing sent');k=Q.QPushButton('Send');k.clicked.connect(lambda:o.setText('|'.join([n.text(),t.toPlainText(),b.currentText(),str(g.isChecked()),str(s.value()),''.join(x.text() for x in l.selectedItems())])))
for x,y in (('Name',n),('Password',p),('Notes',t),('Country',b),('',g),('Amount',s),('Colours',l),('',tabs),('',k),('',o)): f.addRow(x,y)
m=w.menuBar().addMenu('File');q=m.addAction('Export');q.setShortcut('Ctrl+E');q.triggered.connect(lambda:o.setText('exported'));w.resize(700,800);w.show();a.exec()""")
    entry("Practice Six", f"{sys.executable} {at}", id_="practice-six")
    desk.apps.refresh(True)
    s = tried("open it", lambda: desk.open("practice six"))
    if not s:
        return
    if "--rows" in sys.argv:
        print("\n".join(lines(s)))
    for label, value in (("Name", "Emil Ünal"), ("Notes", "One\nTwo"), ("Country", "France"), ("Amount", "7")):
        tried(f"set {label}", lambda: s.set(row(s, label), value) or row(s, label).value == value or Trouble_(row(s, label).line()))
    tried("tick", lambda: s.set(row(s, "Gift wrap", "checkbox"), "on") or row(s, "Gift wrap").selected)
    tried("choose in the list", lambda: s.press(row(s, "Green", "row")) or bool(row(s, "Green").selected))
    tried("the other tab", lambda: s.press(row(s, "Second", "tab")) or shows(s, "page two"))
    tried("the password is secret", lambda: row(s, "Password").secret and refuses(lambda: s.set(row(s, "Password"), "x")) and secrets_kept(s, "hunter2"))
    tried("send", lambda: s.press(row(s, "Send", "button")) or shows(s, "|France|True|7|Green") or Trouble_(str(lines(s)[-12:])))
    tried("a menu command and its shortcut", lambda: s.menu(["File", "Export"]) or shows(s, "exported") and s.shortcut(["File", "Export"]) == "ctrl+e")
    tried("quit", lambda: desk.quit("practice six") or True)


def thunderbird(desk, url: str) -> None:
    program = os.environ.get("TERP_THUNDERBIRD") or shutil.which("thunderbird")
    if not program:
        return print("  skipped: no Thunderbird")
    at = Path(os.environ["HOME"]) / "bird"
    at.mkdir()
    prefs = {"mail.accountmanager.accounts": "account1,account2", "mail.accountmanager.defaultaccount": "account1", "mail.accountmanager.localfoldersserver": "server2", "mail.account.account1.identities": "id1", "mail.account.account1.server": "server1", "mail.account.account2.server": "server2",
             "mail.identity.id1.fullName": "Emil", "mail.identity.id1.useremail": "emil@example.org", "mail.identity.id1.smtpServer": "smtp1", "mail.identity.id1.valid": True, "mail.server.server1.type": "pop3", "mail.server.server1.hostname": "127.0.0.1", "mail.server.server1.port": 9, "mail.server.server1.userName": "emil",
             "mail.server.server1.name": "Work", "mail.server.server1.login_at_startup": False, "mail.server.server1.check_new_mail": False, "mail.server.server2.type": "none", "mail.server.server2.hostname": "Local Folders", "mail.server.server2.name": "Local Folders", "mail.server.server2.userName": "nobody",
             "mail.smtpservers": "smtp1", "mail.smtpserver.smtp1.hostname": "127.0.0.1", "mail.smtpserver.smtp1.port": 9, "mail.provider.suppress_dialog_on_startup": True, "mail.spotlight.firstRunDone": True, "mail.shell.checkDefaultClient": False, "mail.rights.version": 1, "mailnews.start_page.enabled": False,
             "app.donation.eoy.version.viewed": 999, "datareporting.policy.dataSubmissionEnabled": False, "network.proxy.type": 0}
    (at / "user.js").write_text("".join(f'user_pref("{k}", {str(v).lower() if isinstance(v, (bool, int)) else chr(34) + v + chr(34)});\n' for k, v in prefs.items()))
    entry("Thunderbird", f"{program} --profile {at} %u", "Categories=Network;Email;\nMimeType=x-scheme-handler/mailto;\nStartupWMClass=thunderbird\n")
    desk.apps.refresh(True)
    s = tried("open it", lambda: desk.open("thunderbird"))
    if not s or not tried("its folders are there", lambda: shows(s, "Local Folders"), 15):
        return print("\n".join(lines(s)) if s else "")
    if "--rows" in sys.argv:
        print("\n".join(lines(s)))
    tried("press a folder", lambda: s.press(row(s, "Local Folders", "row")) or bool(row(s, "Local Folders", "row").selected))
    tried("write a message", lambda: s.press(row(s, "New Message", "button")) or True)

    def letter():
        w = desk.current()
        if w is None:
            return None
        w.read()
        return w if "Write" in w.title and len(w.rows) > 10 else None
    w = tried("its window", letter, 10)
    if not w:
        return
    tried("whom", lambda: w.set(row(w, "To", "field"), "maya@example.org") or True)
    tried("subject", lambda: w.set(row(w, "Subject", "field"), "Friday") or row(w, "Subject", "field").value == "Friday")
    tried("text", lambda: w.set(next(r for r in w.rows if r.kind == "area"), "See you at 8.\nEmil") or shows(w, "See you at 8."))
    if "--rows" in sys.argv:
        w.read()
        print("\n".join(lines(w)))

    def second():
        r = next(r for r in w.rows if r.kind == "area" and "See you" in r.value)
        w.focus(r)
        w.key_press("ctrl+end")
        w.key_press("enter")
        w.type("Below")
        w.read()
        w.set(next(r for r in w.rows if r.kind == "area" and "See you" in r.value), "See you at 9.")
        return shows(w, "See you at 9.") and shows(w, "Below", .5) and not shows(w, "at 8", .1) or Trouble_(str(lines(w)[-4:]))
    tried("one paragraph anew, the others stay", second)
    tried("the button that sends is there", lambda: row(w, "Send", "button").enabled)


def main() -> None:
    from terp import desktops
    os.environ["HOME"] = tempfile.mkdtemp(prefix="home", dir=os.environ["XDG_RUNTIME_DIR"])
    os.environ["XDG_DATA_HOME"] = os.environ["HOME"] + "/data"
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    desktops.speak_up()
    desk = desktops.pick()
    print(f"desktop: {desk.name}, hands: {getattr(desk.hands, 'name', None)}")
    if os.environ.get("SWAYSOCK"):
        subprocess.run(["swaymsg", "output * resolution 1600x1200"], capture_output=True, timeout=5)
    known = dict(firefox=firefox, electron=electron, writer=writer, calc=calc, qt6=qt6, thunderbird=thunderbird)
    for name in [a for a in sys.argv[1:] if a in known] or known:
        print(name)
        try:
            known[name](desk, f"http://127.0.0.1:{server.server_port}/")
        except Exception:
            check(f"{name} got to its end", False, traceback.format_exc()[-1500:])
    print(f"\n{right} right, {len(wrong)} wrong" + (": " + "; ".join(wrong) if wrong else ""), flush=True)
    os._exit(1 if wrong else 0)


if __name__ == "__main__":
    main()

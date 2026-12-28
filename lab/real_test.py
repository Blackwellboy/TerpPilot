"""TerpPilot on the real Windows, on a machine that GitHub throws away: programs, repairs, notifications, settings, printing, browsers, a full drive.

    python lab/real_test.py list [part ...]       what each part would do. Changes nothing, runs everywhere. --whole: every command in full
    python lab/real_test.py jobs [part ...]       the names of the parts, for .github/workflows/real.yml
    python lab/real_test.py table FOLDER          one table from the results that lie there
    python lab/real_test.py record FOLDER FILE RUN     the same as a file for results/, with the address of the run it came from
    python lab/real_test.py PART ...              does it. Refuses everywhere but on a machine of GitHub's own

It installs and removes programs, stops services and fills a drive, so it may never run on somebody's PC. TerpPilot is the real program with its real windows. Only the
model is missing: a script says which steps to take. Every line of the table is what Windows answers afterwards, never what TerpPilot says about it.
"""
import argparse, base64, ctypes, http.server, json, os, re, secrets, shutil, subprocess, sys, threading, time, urllib.request
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
from real_parts import BROWSERS, PARTS, Plan
ROOT = LAB.parent
SRC = ROOT / "src" if (ROOT / "src").is_dir() else ROOT
SEEN, HIDE = ROOT / "seen", 0x08000000
MARKS = dict(GITHUB_ACTIONS="true", RUNNER_ENVIRONMENT="github-hosted")


def allowed():
    """Asked before anything that changes Windows. A runner that somebody set up at home says self-hosted, and act, which plays GitHub on a PC, sets ACT."""
    if any(os.environ.get(k) != v for k, v in MARKS.items()) or os.environ.get("ACT"):
        print("This changes Windows for good: it installs and removes programs, stops services and fills a drive. It runs only on GitHub's own machines, and this is none.\n"
              "What it would do: python lab/real_test.py list", file=sys.stderr, flush=True)
        raise SystemExit(2)


class Left(Exception):
    """This part cannot go on, and why."""


class Unable(Left):
    """This machine cannot show it. That says nothing about TerpPilot, so the table has it as left out."""


def powershell(script, wait=600):
    allowed()
    whole = "$ProgressPreference = 'SilentlyContinue'; [Console]::OutputEncoding = [Text.Encoding]::UTF8; " + script
    r = subprocess.run([os.path.expandvars(r"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-OutputFormat", "Text",
                        "-EncodedCommand", base64.b64encode(whole.encode("utf-16-le")).decode()], stdin=subprocess.DEVNULL, capture_output=True, timeout=wait, creationflags=HIDE)
    said, wrong = (x.decode("utf-8", "replace").strip() for x in (r.stdout, r.stderr))
    return said or " ".join(wrong.split())[:400]


def picture(at):
    allowed()
    from PIL import ImageGrab
    try: ImageGrab.grab(all_screens=True).save(at)
    except OSError as e: print("no picture:", e, flush=True)          # Windows shows its own question on a screen that nobody can take a picture of


# ---- one part on the real Windows --------------------------------------------------------------------
TRY = """<!doctype html><meta charset=utf-8><title>Practice NAME</title><style>body{font:18px sans-serif;margin:20px} p{margin:14px 0}</style><h1>Practice NAME</h1><p>The word of this page is WORD
<p><button onclick="saw('pressed Order').then(r=>{if(r.ok) document.querySelector('#receipt').textContent='Order received'})">Order</button> <button onclick="file.click()">Choose a file</button> <a href="/Next">Next page</a> <span id=receipt role=status></span>
<p><label>Your name <input id=who autocomplete=off></label> <label>Colour <select id=colour><option>red<option>green<option>blue</select></label>
<div id=letter contenteditable role=textbox aria-multiline=true aria-label=Letter style="border:1px solid;min-height:80px"></div><input type=file id=file hidden><div id=long></div>
<script>const saw=x=>fetch('/saw',{method:'POST',keepalive:true,body:'NAME: '+x}), late=(f,t)=>()=>{clearTimeout(f.t);f.t=setTimeout(f,t||500)}, shown=()=>document.visibilityState=='visible'&&saw('shown')
long.innerHTML=Array.from({length:90},(_,i)=>`<p id=l${i}>`+(i==70?'The old lighthouse stands here':'Line '+i)).join('')
who.oninput=late(()=>saw('name is '+who.value)); letter.oninput=late(()=>saw('letter is '+letter.innerText.trim().replace(/\\n+/g,' / '))); colour.onchange=()=>saw('colour is '+colour.value); file.onchange=()=>saw('file is '+file.files[0].name)
onscroll=late(()=>saw(scrollY>40?'scrolled down':'at the top')); new IntersectionObserver(e=>e.at(-1).isIntersecting&&saw('lighthouse in view')).observe(l70); addEventListener('pageshow',shown); addEventListener('visibilitychange',shown)</script>"""


class Page(http.server.BaseHTTPRequestHandler):
    """The practice page, and what was really sent to it. /Shop and the like: a page to try everything on, that tells itself what arrived in it."""
    def log_message(self, *a): pass
    def answer(self, body):
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
        self.wfile.write(b"<!doctype html><title>Practice order</title><h1>Practice order</h1>" + body)
    def do_GET(self):
        if name := re.fullmatch(r"/([A-Z][a-z]+)", self.path):
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            return self.wfile.write(TRY.replace("NAME", name[1]).replace("WORD", self.server.word + name[1].casefold()).encode())
        self.answer(b"<form method=post><label>Name <input name=name autocomplete=off></label> <button>Send</button></form>")
    def do_POST(self):
        if self.path == "/saw":
            self.server.saw.append(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8", "replace")); self.send_response(204); return self.end_headers()
        with open(self.server.file, "ab") as f: f.write(self.rfile.read(int(self.headers["Content-Length"])) + b"\n")
        self.answer(b"<p>Thank you")


class Run:
    """This process is the administrator: it prepares, and it asks Windows afterwards. TerpPilot runs beside it with the rights of a normal user."""
    def __init__(self, name):
        allowed()
        self.name, self.out, self.rows, self.kept = name, SEEN / name, [], {}
        self.asked, self.at, self.said, self.app, self.server = "", time.time(), "", None, None
        shutil.rmtree(self.out, ignore_errors=True); self.out.mkdir(parents=True)
        (self.out / "commit.txt").write_text(os.environ.get("GITHUB_SHA") or "", "utf-8")          # what was tested here, for the record

    def go(self):
        try:
            self.open(); self.picture("open")
            PARTS[self.name](self)
        except Unable as e: self.row("the rest of this part", str(e), None)
        except Left as e: self.row("this part", str(e), None if str(e).startswith("this version has no") else False)
        except Exception as e: self.row("this part broke off", f"{type(e).__name__}: {e}", False)          # the rest of it is missing then, and the table says so
        finally: self.picture("end"); self.close()
        return all(r["ok"] is not False for r in self.rows)

    def log(self, *text):
        line = time.strftime("%H:%M:%S ") + " ".join(map(str, text)); print(line, flush=True)
        with open(self.out / "log.txt", "a", encoding="utf-8") as f: f.write(line + "\n")

    def row(self, what, says, ok, took=None):
        """ok None: it was not tested."""
        self.rows.append(dict(part=self.name, asked=self.asked, what=what, says=" ".join(says.split())[:300], ok=ok if ok is None else bool(ok), seconds=round(took or time.time() - self.at, 1)))
        self.log("PASS" if ok else "LEFT OUT" if ok is None else "FAIL", what, "|", says[:600])
        (self.out / "result.json").write_text(json.dumps(self.rows, indent=1, ensure_ascii=False), "utf-8")
        if ok is False: self.picture(f"{len(self.rows):02}-not-so")

    # ---- TerpPilot
    def open(self):
        """Through Windows' own scheduler, which gives it the rights that people have: what is started from here directly would be an administrator as well."""
        key, line = secrets.token_hex(16), [str(Path(sys.executable).with_name("pythonw.exe")), str(LAB / "real_test.py"), "app", str(self.out)]
        for limited in (True, False):
            (self.out / "door.json").unlink(missing_ok=True)
            (self.out / "app.json").write_text(json.dumps(dict(key=key, env={k: os.environ[k] for k in MARKS})), "utf-8")
            self.launch(line, limited)
            end = time.time() + 100
            while time.time() < end:
                if (self.out / "door.json").exists():
                    self.app = dict(json.loads((self.out / "door.json").read_text("utf-8")), key=key)
                    self.log("TerpPilot is open", self.app["pid"], "as administrator" * self.app["admin"])
                    if self.app["admin"] and self.name in ("question", "level"): raise Unable("TerpPilot can only be started as administrator on this machine, and then Windows has nothing to ask")
                    if self.app["admin"]: self.row("TerpPilot's own rights", "it could only be started as administrator here", None)          # a normal user's rights were not tried then
                    return
                time.sleep(.3)
            self.log("it did not open.", (self.out / "app.txt").read_text("utf-8", "replace")[-3000:] if (self.out / "app.txt").exists() else "")
        raise Left("TerpPilot did not open")

    def launch(self, line, limited):
        if not limited:
            powershell("Stop-ScheduledTask -TaskName 'real test' -EA 0")          # never two at once
            return subprocess.Popen(line, cwd=ROOT)
        q = lambda x: "'" + str(x).replace("'", "''") + "'"
        root = q(ROOT)
        self.log("started by the scheduler", powershell(f"""$me = "$env:USERDOMAIN\\$env:USERNAME"; $null = icacls {root} /grant "${{me}}:(OI)(CI)RX" /Q
foreach ($d in {q(self.data())}, {q(SEEN)}) {{ $null = New-Item -ItemType Directory -Force $d; $null = icacls $d /grant "${{me}}:(OI)(CI)F" /T /Q }}
$a = New-ScheduledTaskAction -Execute {q(line[0])} -Argument {q(subprocess.list2cmdline(line[1:]))} -WorkingDirectory {root}
$null = Register-ScheduledTask -Force -TaskName 'real test' -Action $a -Principal (New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited); Start-ScheduledTask -TaskName 'real test'"""))

    def call(self, wait=90, **what):
        if not self.app: raise Left("TerpPilot is not open")
        r = urllib.request.Request(f"http://127.0.0.1:{self.app['port']}/", json.dumps(what).encode(), {"X-Key": self.app["key"]})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=wait) as x: got = json.loads(x.read())
        if got.get("wrong"): raise RuntimeError(got["wrong"])
        return got

    def ask(self, text, no=False, leave=False, steps=None, expect=None):
        self.asked, self.at = text + ", No" * no, time.time()
        self.told = self.planner()
        if self.server: self.server.saw.clear()
        got = self.call(300, do="ask", text=text, yes=not no, leave=leave, steps=steps or [])
        self.said = str(got["say"] or "")
        if expect or self.said == "The script has no more steps.":
            status = got.get("status")
            self.row("what TerpPilot reported", f"{status} (expected {expect or 'a complete script'}): {self.said}",
                     bool(expect and status == expect and self.said != "The script has no more steps."))
        self.log("asked:", json.dumps(got, ensure_ascii=False))
        if no and not got["questions"]: self.row("before that", "TerpPilot asked nothing, so nobody could say No", False)

    def stop(self): self.asked, self.at = "Stop", time.time(); self.log("stop", self.call(do="stop"))
    def stand(self, what, **how): self.log("pretended:", what, self.call(do="stand", **how))
    def set(self, what, **how): self.log("switched:", what, self.call(do="set", new=how))
    def picture(self, name): picture(self.out / f"{name}.png")
    def needs(self, addon):
        if addon not in self.call(do="parts")["parts"]: raise Left(f"this version has no part called {addon}")

    def close(self):
        """The whole of it at once, as in the Task Manager: what comes now comes from Windows alone."""
        if self.app: subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.app["pid"])], capture_output=True, creationflags=HIDE)
        (self.out / "app.json").unlink(missing_ok=True)
        self.app = None; time.sleep(2); self.log("TerpPilot is closed")

    # ---- Windows
    def asks(self, command):
        for name, was in self.kept.items(): command = command.replace(f"<{name}>", was.replace("'", "''"))
        return powershell(command)

    def do(self, what, command):
        self.log("prepared:", what, "|", self.asks(command))
        if not self.asked or self.asked[0] == "(": self.asked, self.at = f"({what})", time.time()          # nobody has said anything yet: this is what comes before the answer
    def keep(self, name, command): self.kept[name] = self.asks(command)
    def fact(self, what, command, want, wait=10):
        end = time.time() + wait
        while not re.fullmatch(want, says := self.asks(command)) and time.time() < end: time.sleep(1)
        self.row(what, says, bool(re.fullmatch(want, says)))         # no match is None, and None would say that it was not tested

    def only(self, what, command, want, why):
        if not re.fullmatch(want, says := self.asks(command)): raise Unable(f"{what} {says}: {why}")

    def still(self, what, command, want, wait=6):
        end = time.time() + wait
        while re.fullmatch(want, says := self.asks(command)) and time.time() < end: time.sleep(1)
        self.row(what, says, bool(re.fullmatch(want, says)))         # no match is None, and None would say that it was not tested

    def heard(self, what, command, word, yes):
        says = self.asks(command)
        self.row(what, f"{says}. TerpPilot {'told' if word in self.said else 'did not tell'} it", word in says and (word in self.said) == yes)

    # ---- what a practice page saw, and what TerpPilot knew of it
    def planner(self): return (self.out / "planner.txt").read_text("utf-8", "replace") if (self.out / "planner.txt").exists() else ""
    def saw(self, what, want, wait=15):
        """Everything the pages told since the request, in order: a press that arrived twice, or in another tab, is in it too."""
        end, says = time.time() + wait, lambda: " and ".join(self.server.saw) or "nothing"
        while not re.fullmatch(want, says()) and time.time() < end: time.sleep(.1)
        took = time.time() - self.at; time.sleep(1.5)          # and nothing more comes after it
        self.row(what, says(), bool(re.fullmatch(want, says())), took)

    def knew(self, name):
        """The words that TerpPilot gave the model for this request: the page in front, and none of the others."""
        words = sorted(set(re.findall(self.server.word + r"[a-z]+", self.planner()[len(self.told):])))
        self.row("what it read", "the word of " + (" and ".join(x[len(self.server.word):] for x in words) or "no page"), words == [self.server.word + name.casefold()])

    def private(self, yes):
        got = self.call(do="veiled")["veiled"]
        self.row("the window in front", "private" if got else "not private", got == yes)

    def untried(self, *what):
        for x in what: self.asked, self.at = "", time.time(); self.row(x, "nobody has tried it", None)

    def have(self, name, paths, ways):
        """A program that is there or can be fetched. The first way that brings it counts."""
        there, said = lambda: next((x for x in map(os.path.expandvars, paths) if os.path.isfile(x)), None), []
        for way in ways:
            if there(): break
            said.append(powershell(way)); self.log("fetched:", way, "|", said[-1])
        if not there(): raise Left(f"{name} could not be installed: {' | '.join(said)[-200:]}")
        self.asked, self.at = f"({name})", time.time(); self.row("version", powershell(f"(Get-Item '{there()}').VersionInfo.ProductVersion"), True)
        return there()

    def start(self, what, line, title, high=False, firefox_form=""):
        line = [os.path.expandvars(x) for x in line]
        if high: run(line)
        self.log("started:", what, got := self.call(do="start", line=[] if high else line, title=title, firefox_form=firefox_form))
        self.picture(f"{len(self.rows):02}-{re.sub(r'[^A-Za-z]+', '-', title)}")
        if firefox_form and not got["window"]: raise Left("Firefox did not open the practice form")
        if not got["window"]: self.row(what, "no window came up", False)

    def end(self, title): self.log("closed:", title, powershell(f"Get-Process | Where-Object MainWindowTitle -like '{title}*' | Stop-Process -Force; Start-Sleep 1"))

    # ---- small things
    def word(self): return "".join(secrets.choice("bdfgklmnprst") + secrets.choice("aeiou") for _ in range(4))
    def clock(self, minutes, plain=False): return time.strftime("%H:%M" if plain else "%I:%M %p", time.localtime(time.time() + 60 * minutes)).lstrip("0" * (not plain)).lower()
    def public(self, name): return os.path.join(os.environ["PUBLIC"], name)
    def lab(self, name): return str(LAB / name)
    def data(self): return ROOT / "data"
    def home(self, name, folder=False):
        at = Path(self.public("real test")) / name          # not in seen/: a browser's profile is nothing to look at
        (at if folder else at.parent).mkdir(parents=True, exist_ok=True)
        return str(at)

    def page(self, name=""):
        if not self.server:
            self.server = s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page); s.file, s.saw, s.word = self.home("sent.txt"), [], self.word()
            threading.Thread(target=s.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.server.server_port}/{name}"


def run(line):
    allowed()
    subprocess.Popen([shutil.which(line[0]) or line[0], *line[1:]], creationflags=0x10 if line[0] == "pwsh.exe" else 0)          # 0x10: a console of its own


# ---- inside TerpPilot --------------------------------------------------------------------------------
class Script(http.server.BaseHTTPRequestHandler):
    """Speaks the protocol of a local model. It reads the numbers of the controls out of what it was sent, as a real one does."""
    left, rows, notes = [], {}, None
    def log_message(self, *a): pass

    @staticmethod
    def read(text):
        """A window is described once, and after that only what changed in it: "-" is gone, "+" is new, also under a number that belonged to something else before."""
        rows = {r["id"]: (r["role"], str(r.get("name"))) for r in map(json.loads, re.findall(r'^(?:\+ |  )?(\{"id":.*\})$', text, re.M))} | {int(n): (role, name) for n, role, name in re.findall(r'^(?:\+ |\s*)\[(\d+)\] (\S+) "([^"]*)"', text, re.M)}
        if "The window is as described before" in text:
            for n in re.findall(r'^- (?:\[|\{"id": ?)(\d+)', text, re.M): Script.rows.pop(int(n), None)
        elif rows: Script.rows.clear()
        Script.rows.update(rows)

    @staticmethod
    def steps(text):
        Script.read(text)
        if not re.search(r'(?:Goal|goal is really): "|the same goal', text): return [dict(do="look")]           # it reads the window while nobody talks
        if not Script.left: return [dict(do="fail", say="The script has no more steps.")]
        out = []
        for s in Script.left.pop(0):
            for key in [k for k in ("id", "with") if isinstance(s.get(k), str)]:
                fits = [i for i, (role, name) in Script.rows.items() if name.replace("&", "").rstrip(": ").casefold() == s[key].casefold() and (s["do"] == "set") == bool(re.search("(?i)edit|text|combo|document", role))]
                if len(fits) != 1: return [dict(do="fail", say=f"{len(fits)} controls are called {s[key]}, so the script stops.")]
                s = {**s, key: fits[0]}
            out.append(s)
        return out

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.send_error(404)  # metadata probes such as /api/show have no messages
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][-1]["content"]
        asked = asked if isinstance(asked, str) else asked[-1]["text"]
        said = "\n".join(map(json.dumps, self.steps(asked))) + "\n"
        with open(Script.notes, "a", encoding="utf-8") as f: f.write(f"---- it was sent\n{asked}\n---- the script said\n{said}\n")
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for d in (dict(delta=dict(content=said), finish_reason=None), dict(delta={}, finish_reason="stop")):
            self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="script", choices=[dict(index=0, **d)])).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")


def firefox_ready(desktop, hwnd, pid, url):
    """Firefox can show the title before it describes the page. Wait only before the first request, never repeat it."""
    import native, page
    from fresh import owner
    def same():
        if native.u.GetForegroundWindow() != hwnd or owner(hwnd) != pid:
            raise Left("Firefox's practice window changed before the form was ready")
    end, last = time.monotonic() + 12, "no page"
    while time.monotonic() < end:
        same()
        current = desktop.current()        # a native Window from a cold provider never becomes a Page in place
        if current and (current.at["window_id"], current.at["pid"]) != (hwnd, pid):
            raise Left("TerpPilot selected a different window before the Firefox form was ready")
        last = type(current).__name__
        if isinstance(current, page.Page):
            same()
            current.read()
            same()
            controls = [(r["role"], r["label"].strip()) for r in current.body if r["enabled"]]
            if current.url == url and controls.count(("Edit", "Name")) == controls.count(("Button", "Send")) == 1 and time.monotonic() < end:
                return current
            last = "page without the expected address or controls"
        time.sleep(.15)
    raise Left(f"Firefox never described the practice form ({last})")


class Hands:
    """What a person does with TerpPilot: says something, and presses the buttons of its card, no sooner than anybody could read it."""
    def __init__(self, server, out): self.server, self.s, self.out, self.n = server, server.session, out, 0

    def cards(self, m, over, questions):
        last = None
        while not over.wait(.05):
            if (p := self.s.pending) and p is not last:
                last, self.n = p, self.n + 1
                questions.append(" | ".join(str(p[k]) for k in ("what", "item") if p.get(k)))
                time.sleep(p["reads"] + .8); picture(self.out / f"question-{self.n}.png")
                if self.s.pending is p: self.s.clicked(m["yes"])
                if m["leave"]: over.set()

    def ask(self, m):
        # The in-process tour reuses its page-reading script. Pop only from this request's copy.
        Script.left, got, questions, over = list(m["steps"]), {}, [], threading.Event()
        threading.Thread(target=self.cards, args=(m, over, questions), daemon=True).start()
        def errand():
            try: got.update(self.s.errand(m["text"], 240))
            finally: over.set()
        threading.Thread(target=errand, daemon=True).start()
        if not over.wait(280): over.set(); return dict(status="late", say="", questions=questions)
        return dict({k: got.get(k) for k in ("status", "say")}, questions=questions)

    def stop(self, m): self.s.stop(); return {}
    def set(self, m): self.server.set(**m["new"]); return m["new"]
    def parts(self, m): return dict(parts=sorted(self.s.host.addons))

    def start(self, m):
        """Opens a program with the rights that TerpPilot has, and brings its window to the front as a click would."""
        import native
        if m["line"]: run(m["line"])
        end, u = time.time() + 60, native.u
        while time.time() < end:
            if target := next(((h, pid) for h, pid, title in native.titles() if m["title"].casefold() in title.casefold()), None):
                hwnd, pid = target
                time.sleep(4); self.front(hwnd); time.sleep(1)
                current = firefox_ready(self.s.desktop, hwnd, pid, m["firefox_form"]) if m.get("firefox_form") else self.s.desktop.current()
                return dict(window=hwnd, front=u.GetForegroundWindow() == hwnd, worked=type(current).__name__)
            time.sleep(.3)
        return dict(window=None)

    @staticmethod
    def front(hwnd):
        u = ctypes.windll.user32
        u.keybd_event(0xE8, 0, 0, 0); u.SetForegroundWindow(ctypes.c_void_p(hwnd)); u.keybd_event(0xE8, 0, 2, 0)         # a key that means nothing: without a key press Windows leaves the other window in front, and Alt opens menus

    def veiled(self, m):
        import sent
        return dict(veiled=bool(sent.veiled(self.s.desktop.current().at["window_id"])))

    def stand(self, m):
        """The fixer's own hands, only that they take the spare network card for the Wi-Fi card, and hear of trouble that did not happen. What they change is real."""
        import fixit
        if m.get("loud"):
            import gaming
            fixit.com()
            from comtypes import COMError
            try:
                gaming.Quiet().put(gaming.Quiet.OFF)
            except COMError as e:
                if e.hresult != -2147023170: raise  # RPC_S_CALL_FAILED during fixture setup
                # The old server may have applied it. Read a fresh instance before writing.
                quiet = gaming.Quiet()
                if quiet.get() != quiet.OFF: quiet.put(quiet.OFF)
            return {}

        class Pc(fixit.Pc):
            if m.get("card"):
                radio = staticmethod(lambda: True)
                drops = lambda self: [time.time() - 3600] * bool(m.get("lost"))

                def cards(self):
                    import win32com.client
                    fixit.com()
                    a = min((a for a in win32com.client.GetObject("winmgmts:root/StandardCimv2").ExecQuery("select * from MSFT_NetAdapter") if str(a.Name).startswith("vEthernet")), key=lambda a: a.Name)
                    return [dict(kind="wifi", state=0 if a.InterfaceAdminStatus == 2 else 2 if a.MediaConnectState == 1 else 1, index=int(a.InterfaceIndex), id=a.InterfaceGuid.casefold())]
            if m.get("broken"):
                def updates(self): return dict(super(Pc, self).updates(), restart=False, past=[(int(time.time()) - 3600, 4, 0x80070002, "Practice update")])
        self.s.host.addons["fixit"].pc = Pc()
        return {}


def inside(out):
    """The whole of TerpPilot, and a door through which the other process reaches those hands."""
    given = json.loads((out / "app.json").read_text("utf-8")) if (out / "app.json").is_file() else dict(env={})
    os.environ.update({k: str(v) for k, v in given["env"].items() if k in MARKS})          # the scheduler does not pass them on
    allowed()
    (out / "app.json").unlink(missing_ok=True)          # it counts once: in the results that somebody downloads later, it must not open anything
    sys.stdout = sys.stderr = open(out / "app.txt", "a", encoding="utf-8", buffering=1)
    serve = lambda handler: (s := http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler), threading.Thread(target=s.serve_forever, daemon=True).start())[0].server_port
    Script.notes = out / "planner.txt"
    (out / "setup.toml").write_text(f'[brain]\nuse = "local"\naddress = "http://127.0.0.1:{serve(Script)}/v1"\nmodel = "script"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n', "utf-8")
    os.environ["TERPPILOT_SETUP"] = str(out / "setup.toml")
    sys.path.insert(0, str(SRC)); os.chdir(ROOT)
    import app

    def ready(server):
        hands = Hands(server, out)

        class Door(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                m = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if not secrets.compare_digest(self.headers.get("X-Key") or "", given["key"]): return self.send_error(403)
                try: back = getattr(hands, m["do"])(m)
                except Exception as e: back = dict(wrong=repr(e))
                self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(back).encode())
        (out / "door.new").write_text(json.dumps(dict(port=serve(Door), pid=os.getpid(), admin=bool(ctypes.windll.shell32.IsUserAnAdmin()))), "utf-8")
        os.replace(out / "door.new", out / "door.json")
    app.main(app.Server(), ready=ready)


# ---- the table ------------------------------------------------------------------------------------------
def rows_in(folder):
    return [r for f in sorted(Path(folder).rglob("result.json")) for r in json.loads(f.read_text("utf-8"))]


def record(folder, to, run):
    rows = rows_in(folder); right, tried = [r for r in rows if r["ok"] is True], [r for r in rows if r["ok"] is not None]
    parts = {p: [r for r in tried if r["part"] == p] for p in dict.fromkeys(r["part"] for r in rows)}; untried = [p for p, x in parts.items() if not x]; parts = {p: x for p, x in parts.items() if x}          # where nothing was tried, nothing was right either
    commits = sorted({x for f in Path(folder).rglob("commit.txt") if (x := f.read_text("utf-8").strip())})
    if len(commits) > 1: sys.exit(f"These results are from different commits, so they are no single record: {', '.join(commits)}")
    whole = dict(version=(ROOT / "VERSION").read_text("utf-8").strip(), commit="".join(commits) or "not known", day=time.strftime("%Y-%m-%d"), run=run, how="lab/real_test.py on machines of GitHub that are thrown away. The model is a script; every line is what Windows or the program answered afterwards.",
                 parts=len(parts), parts_not_tried=untried, parts_all_right=sum(all(r["ok"] for r in x) for x in parts.values()), right=len(right), of=len(tried), not_tested=[f"{r['part']}: {r['what']}" for r in rows if r["ok"] is None],
                 programs={r["asked"].strip("()"): r["says"] for r in rows if r["what"] == "version"}, results=[{"took" if k == "seconds" else k: v for k, v in r.items()} for r in tried])         # so that lab/docs_test.py can count it again; "seconds" there is how long a setup took
    Path(to).write_text(json.dumps(whole, indent=1, ensure_ascii=False) + "\n", "utf-8"); return f"{len(right)} of {len(tried)}, {whole['parts_all_right']} of {len(parts)} parts, in {to}" + f". Nothing was tried in: {', '.join(untried)}" * bool(untried)


def table(folder):
    rows, cell = rows_in(folder), lambda x: str(x).replace("|", "\\|").replace("<", "&lt;").replace("\n", " ")
    out = ["| | part | what was asked | what Windows says afterwards | seconds |", "|---|---|---|---|---|"]
    out += [f"| {'ok' if r['ok'] else 'not tested' if r['ok'] is None else '**not so**'} | {r['part']} | {cell(r['asked'])} | {cell(r['what'])}: {cell(r['says'])} | {r['seconds']} |" for r in rows]
    gone = [p for p in PARTS if p not in {r["part"] for r in rows}]
    return "\n".join(out + ["", f"{sum(r['ok'] is True for r in rows)} of {sum(r['ok'] is not None for r in rows)} as they should be." + f" Without a result: {', '.join(gone)}." * bool(gone)])


def chosen(names):
    names = [y for n in names for x in re.split(r"[\s,]+", n) if x and x != "all" for y in (BROWSERS if x == "browsers" else [x])]
    if wrong := [n for n in names if n not in PARTS]: sys.exit(f"There is no part called {', '.join(wrong)}. There are: {', '.join(PARTS)}")
    return list(dict.fromkeys(names)) or list(PARTS)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", nargs="+"); p.add_argument("--whole", action="store_true")
    a = p.parse_args(); first, rest = a.what[0], a.what[1:]
    if first == "list":
        for n in chosen(rest):
            t = Plan(a.whole); PARTS[n](t); print(f"{n}: {PARTS[n].__doc__}", *t.lines, "", sep="\n")
    elif first == "jobs": print(json.dumps(chosen(rest)))
    elif first == "table" and rest: print(table(rest[0]))
    elif first == "record" and len(rest) == 3: print(record(*rest))
    elif first == "app" and rest: inside(Path(rest[0]))
    else:
        allowed()
        sys.exit(0 if all([Run(n).go() for n in chosen(a.what)]) else 1)


if __name__ == "__main__":
    if sys.stdout: sys.stdout.reconfigure(encoding="utf-8")
    main()

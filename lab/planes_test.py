"""What works without the internet: what doctor.py --offline says about each setup, that it asks nobody outside this PC, and that nothing in the program waits for the internet to find what is on the disk.

    python lab/planes_test.py          no model, no window, no internet. A stand-in for a model server on this PC
"""
import ast, json, os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import light, planes, parts, speech, ears            # noqa: F401
from host import ADDONS
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


# every connection this program opens, by name or by number
OUT, HOME = [], ("127.0.0.1", "::1", "localhost", None, "")
def seen(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto"):
        at = args[1] if event in ("socket.connect", "socket.sendto") else args[0]
        at = at[0] if isinstance(at, tuple) else at
        if at not in HOME: OUT.append((event, at))
sys.addaudithook(seen)


class Models(BaseHTTPRequestHandler):
    asked, has = [], [dict(id="qwen"), dict(id="kokoro-tts")]
    def log_message(self, *_): pass
    def do_GET(self):
        self.asked.append(("GET", self.path)); body = json.dumps(dict(data=self.has)).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        self.asked.append(("POST", self.path)); self.send_response(500); self.end_headers()


server = ThreadingHTTPServer(("127.0.0.1", 0), Models); threading.Thread(target=server.serve_forever, daemon=True).start(); AT = f"http://127.0.0.1:{server.server_port}/v1"
LOCAL = '[brain]\nuse="local"\nmodel="qwen"\naddress="%s"\n' % AT


def setup(text):
    p = Path(tempfile.mkdtemp()) / "setup.toml"; p.write_text(text, "utf-8"); return parts.read(p)


def look(text, models=("base.en", "small"), voice="Zira - English", switches={}, tell=(), **more):
    def sample(want, say):
        [say(x) for x in tell]
        if not voice: raise RuntimeError("there is none")
        return voice
    return {r["name"]: Fake(**r) for r in planes.look(setup(text), switches, kept=lambda n: n in models and n, sample=sample, card=False, **more)}


# ---- each setup -------------------------------------------------------------------
r = look(LOCAL + '[voice]\nuse="local"')
check("everything on this PC: all that he talks to works", {r[n].works for n in planes.NEEDED} == {"yes"} and r["Documents"].works == "yes", r)
check("  the weather does not, and says where it comes from", r["Weather"].works == "no" and "Open-Meteo" in r["Weather"].seen, r["Weather"])
check("  the server was asked for its list and for nothing else", Models.asked and set(Models.asked) == {("GET", "/v1/models")}, Models.asked)
r = look("")
check("Claude and the live voice: no planner, but it starts, and a call runs on this PC's own voice", (r["Planner"].works, r["Thinker"].works, r["Voice"].works, r["Starting it"].works, r["Documents"].works) == ("no", "no", "yes", "yes", "no"), r)
check("  what is missing then is said", "Claude and ChatGPT" in r["Starting it"].seen and "short commands" in r["Starting it"].seen, r["Starting it"])
check("  this PC has a voice of its own: said", "Zira" in r["Voice"].seen, r["Voice"])
r = look('[voice]\nspare=false'); check("  not with that switched off: then there are no calls", r["Voice"].works == "no" and "Zira" in r["Voice"].seen and "local" in r["Voice"].fix, r["Voice"])
r = look(LOCAL + '[thinker]\nuse="claude"\n[voice]\nuse="local"')
check("only hard questions go out: the planner works, and the start does not wait for Claude", (r["Planner"].works, r["Thinker"].works, r["Starting it"].works) == ("yes", "no", "yes"), r)
r = look('[brain]\nuse="local"\nmodel="gpt-oss:120b-cloud"\n[voice]\nuse="local"')
check("one of Ollama's cloud models is not on this PC, though its address is", r["Planner"].works == "no" and "Ollama's cloud" in r["Planner"].seen, r["Planner"])
r = look('[brain]\nuse="local"\nmodel="qwen"\naddress="http://192.0.2.7:8080/v1"\n[voice]\nuse="local"')
check("a model on another PC stays at home", r["Planner"].works == "no" and "another PC" in r["Planner"].seen and r["Starting it"].works == "yes", r)
r = look('[brain]\nuse="local"\nmodel="qwen"\naddress="http://127.0.0.1:9/v1"\n[voice]\nuse="local"')
check("a server on this PC that is off: start it", r["Planner"].works == "if" and "nothing answers" in r["Planner"].seen and r["Starting it"].works == "yes", r)
r = look(LOCAL.replace('"qwen"', '"other"') + '[voice]\nuse="local"')
check("a server without the chosen model", r["Planner"].works == "if" and "does not have" in r["Planner"].seen, r["Planner"])
for none in ([], [dict(id="nomic-embed-text")], None):
    Models.has, had = none, Models.has; r = look(LOCAL + '[voice]\nuse="local"'); Models.has = had
    check(f"a server that has {'only one for searching' if none else 'no model at all'} is not ready", (r["Planner"].works, r["Thinker"].works, r["Documents"].works) == ("if", "if", "if") and "does not have" in r["Planner"].seen, r["Planner"])
r = look(LOCAL + '[voice]\nuse="local"', models=())
check("no speech model on the disk: the command that gets it", r["Ears"].works == "if" and r["Ears"].fix == r".\install.cmd -Keep", r["Ears"])
r = look(LOCAL + '[voice]\nuse="local"', models=("base.en",), switches=dict(language="de", wake=True))
check("he speaks German: the English model does not count, for the start phrase neither", (r["Ears"].works, r["Start phrase"].works) == ("if", "if") and "--languages" in r["Ears"].fix, r)
r = look(LOCAL + '[voice]\nuse="local"', models=("small",), switches=dict(language="de", wake=True, phrase="Hey Terp"))
check("  with the one that knows it, both do", (r["Ears"].works, r["Start phrase"].works) == ("yes", "yes"), r)
r = look(LOCAL, switches=dict(wake=True)); check("the start phrase before the live voice: heard, and the call runs on this PC's own voice", r["Start phrase"].works == "yes", r["Start phrase"])
r = look(LOCAL + '[voice]\nspare=false', switches=dict(wake=True))
check("with that switched off: heard, but no call", r["Start phrase"].works == "if" and "no call" in r["Start phrase"].seen, r["Start phrase"])
r = look(LOCAL + '[voice]\nuse="local"\n[ears]\nuse="elevenlabs"')
check("ElevenLabs as the ears: this PC steps in", r["Ears"].works == "yes" and "by itself" in r["Ears"].seen, r["Ears"])
r = look(LOCAL + '[voice]\nuse="local"\nengine="server"\naddress="http://192.0.2.7:5001/v1"')
check("a voice on another PC: Windows' own talks", r["Voice"].works == "yes" and "another PC" in r["Voice"].seen and "Zira" in r["Voice"].seen, r["Voice"])
r = look(LOCAL + '[voice]\nuse="local"', voice="Microsoft Aria Online (Natural) - English")
check("a web voice among Windows' own does not count as one of this PC", r["Voice"].works == "no" and "Microsoft" in r["Voice"].seen, r["Voice"])
r = look(LOCAL + '[voice]\nuse="local"\nengine="kokoro"', tell=["Windows' own voice talks, because Kokoro needs its files"])
check("Kokoro's files are missing: it talks, and says how to get them", r["Voice"].works == "yes" and r["Voice"].fix.endswith("--speaker kokoro"), r["Voice"])
r = look(LOCAL + '[voice]\nuse="local"', voice="")
check("no voice at all", r["Voice"].works == "if" and "Speech" in r["Voice"].fix, r["Voice"])
r = look(LOCAL + '[voice]\nuse="none"\n[ears]\nuse="off"\n[addons]\nleave_out=["weather", "papers"]')
check("typing only, without weather and documents: nothing is missing", {r[n].works for n in (*planes.NEEDED, "Weather", "Documents")} == {"yes"}, r)
r = {x["name"]: x for x in planes.look(setup(LOCAL + '[voice]\nuse="local"'), {}, kept=lambda n: 1 / 0, sample=lambda *a: "Zira")}
check("a part that cannot be looked at is not said to work, and the others are", r["Ears"]["works"] == "if" and r["Planner"]["works"] == "yes", r)
check("NOBODY OUTSIDE THIS PC WAS ASKED", not OUT, OUT)
import socket
try: socket.getaddrinfo("nowhere.invalid", 443)
except OSError: pass
check("  control: one that goes out is caught", bool(OUT), OUT)

text = (ROOT / "docs/COMMANDS.md").read_text("utf-8"); easy = text.split("## At once")[1].split("## It plans")[0]
check("the short commands it names stand in the guide among those without a model", all(x in easy for x in planes.SHORT), [x for x in planes.SHORT if x not in easy])
check("the add-ons it names are there", set(planes.OUT) <= set(ADDONS), set(planes.OUT) - set(ADDONS))

# ---- what is on the disk is found there -------------------------------------------
top = Path(tempfile.mkdtemp()); (top / "half").mkdir(); (top / "half/config.json").write_text("{}"); (top / "whole").mkdir(); (top / "whole/model.bin").write_text("x")
places, asked, made = {"distil-large-v3": top / "half", "base.en": top / "half", "small.en": top / "whole"}, [], []
class Whisper:
    def __init__(self, name, **how): made.append((name, how)); self.model = Fake(device=how["device"])
    def transcribe(self, *a, **k): return [], None
    encode = lambda self, x: x
was, light.whisper = light.whisper, lambda part="": Fake(download_model=lambda name, **how: asked.append(how) or str(places[name]), WhisperModel=Whisper)
os.environ.pop("HF_HUB_OFFLINE", None)
check("a download that was cut off is no model", ears.kept("base.en") is None and ears.kept("small.en") == str(top / "whole") and ears.kept("tiny.en") is None, ears.kept("base.en"))
check("  and the whole one beside it is taken", (ears.whisper("auto", "cpu"), ears.whisper("auto", "gpu")) == ("small.en", "small.en"), (ears.whisper("auto", "cpu"), ears.whisper("auto", "gpu")))
check("  it only looks on this PC, and the library is told so before it is loaded", all(x.get("local_files_only") for x in asked) and os.environ.get("HF_HUB_OFFLINE") == "1", asked)
os.environ["HF_HUB_OFFLINE"] = "0"; find, ears.ctypes.util.find_library = ears.ctypes.util.find_library, lambda name: name; exact, ears.exact = ears.exact, lambda: "float16"; ears.load("auto", "cpu"); ears.load("auto", "gpu"); ears.ctypes.util.find_library, ears.exact = find, exact
check("loading it asks nobody whether there is a newer one, whatever that variable says", len(made) == 2 and all(how.get("local_files_only") for _, how in made), made); light.whisper = was; os.environ.pop("HF_HUB_OFFLINE")

class Token:
    def __init__(self, name, language): self.name, self.language = name, language
    def GetAttribute(self, _): return self.language
def engine(name=""):
    e = speech.Engine.__new__(speech.Engine); e.found = [Token("Microsoft Aria Online (Natural) - English (United States)", "409"), Token("Microsoft Zira - English (United States)", "409"), Token("Microsoft Katja Online (Natural) - German", "407")]
    e.names, e.name, e.code, e.voice, e.sound = [t.name for t in e.found], name, None, Fake(Voice=None), lambda t: None; return e
e = engine(); check("a voice from the web is not taken by itself, though it sounds best", e.speaks("en") and "Zira" in e.title, e.title); check("  and in his language he rather reads it", e.speaks("de") is False)
e = engine("Aria"); check("  one that he chose by name is his choice", e.speaks("en") and "Aria" in e.title, e.title)
e = engine("Katja"); check("  also in another language than English", e.speaks("de") and "Katja" in e.title, e.code)

# ---- who can reach out at all -----------------------------------------------------
# Every file of the program that can open a connection, and why that is right when everything is on this PC. A new one belongs here, and docs/PRIVACY.md may need a word about it
WAYS = {"urllib.request", "http.client", "socket", "aiohttp", "requests", "httpx", "webbrowser", "websockets", "ftplib", "smtplib", "imaplib", "huggingface_hub", "openai", "anthropic", "mcp", "yt_dlp"}
KNOWN = dict(agenda="the address he pasted, when he asks", app="its own window", brain="the model in his setup", callers="numbers only", choices="this PC, or the service he chooses", configure="setup, started by him", doctor="the proxy, not with everything local",
             fixit="asks Windows instead with everything local", gamefeed="games on this PC", line="the model in his setup", listen="YouTube's captions, not with everything local", nearby="his speech server", obs="OBS on this PC", parts="the proxy on the way to Claude",
             pdfform="turns an address into a path", phones="his phone, once he switches that on", renew="GitHub, when he asks for a new version", scheduler="TerpPilot on this PC", scribe="ElevenLabs, if he chose it", sites="only what an add-on lists, for the add-on", small="the model server on this PC", terppilot="TerpPilot on this PC", weather="after he knows of it")
def ways(path):
    for n in ast.walk(ast.parse(path.read_text("utf-8"))):
        for name in [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module, *(f"{n.module}.{a.name}" for a in n.names)] if isinstance(n, ast.ImportFrom) and n.module else []:
            if name in WAYS or name.split(".")[0] in WAYS: yield name
found = {p.stem: sorted(set(ways(p))) for p in (ROOT / "src").glob("*.py")}; found = {k: v for k, v in found.items() if v}
check("no file can reach out that is not on the list in this test, with its reason", set(found) <= set(KNOWN), {k: v for k, v in found.items() if k not in KNOWN}); print("     ", ", ".join(sorted(found)))

print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bad > 0)

"""What must not go out by the way: chats of apps on the private list, the way to an AI app on this PC, programs started by opening the settings with everything local, and what "What leaves this PC?" says.
Made-up apps and servers on this PC. Nothing goes out, no window, no microphone.    python lab/staysin_test.py"""
from here import ROOT
import os, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
HOME = Path(tempfile.mkdtemp()); os.environ["TERPPILOT_SETUP"] = str(HOME / "setup.toml"); (HOME / "setup.toml").write_text("")
heard = []


class Listens(BaseHTTPRequestHandler):
    """The way out of a company, and the app on this PC behind it: who was asked for what."""
    def log_message(self, *_): pass
    def do_POST(self):
        heard.append((self.server.name, self.path)); self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")


def listens(name):
    s = ThreadingHTTPServer(("127.0.0.1", 0), Listens); s.name = name; threading.Thread(target=s.serve_forever, daemon=True).start(); return s.server_port


for k in ("http_proxy", "HTTP_PROXY"): os.environ[k] = f"http://127.0.0.1:{listens('proxy')}"           # before anything is loaded, as on such a PC
for k in ("no_proxy", "NO_PROXY"): os.environ.pop(k, None)
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import accounts, agents, choices, parts, privacy                                # noqa: E402
from agent_connect.adapters import agy_client                                   # noqa: E402
from agent_connect.core import IDLE, Adapter                                    # noqa: E402
from agent_connect.hub import Hub                                               # noqa: E402
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


class App(Adapter):
    def __init__(self, name, *titles): self.name, self.titles, self.asked = name, titles, 0
    def list(self, limit=20):
        self.asked += 1
        return [dict(app=self.name, id=t, title=t, state=IDLE, updated=time.time(), status="", extra="", steps=0) for t in self.titles]
    def close(self): pass


def setup(text): (HOME / "setup.toml").write_text(text, "utf-8"); return parts.read(HOME / "setup.toml")


LOCAL = '[brain]\nuse="local"\nmodel="m"\n[voice]\nuse="none"\n[ears]\nuse="off"\n'

# an AI app on this PC is asked directly, whatever way the PC has to the outside
agy_client.Agy(agy_client.Hub(1, listens("app"), "made up")).rpc("GetAll", dict(text="hi"))
check("Antigravity is asked on this PC, past the proxy", [who for who, _ in heard] == ["app"], heard)

# the private list holds for the chats of the AI apps as well
privacy.names = privacy.Names(HOME / "private.txt")
apps = dict(codex=App("codex", "Billing"), claude=App("claude", "Chase mortgage dispute", "Garden plan"))
host = Fake(data=HOME, said="", push=lambda **d: None, log=lambda *a, **k: None, desktop=None)
was, parts.NOW = getattr(parts, "NOW", None), setup(LOCAL); a = agents.Agents(host, Hub(apps)); a.look()
check("without a list the brain knows all of them", all(t in a.around() for t in ("Billing", "Chase", "Garden")), a.around())
privacy.names.add("Chase"); privacy.names.add("Codex"); t = a.around()
check("named just now: at once left out", "Garden" in t and "Chase" not in t and "Billing" not in t, t)
conv = lambda app, title: dict(app=app, id=title, title=title, state=IDLE)
a.open = {1: dict(conv=conv("codex", "Billing"), since=time.time())}; a.answers = {2: dict(conv=conv("claude", "Chase mortgage dispute"), heard=False)}; a.kept = [dict(app="codex", name="Billing in Codex", at=time.time())]; t = a.around()
check("also what is waited for, answered or kept for them", "Billing" not in t and "Chase" not in t, t); a.open, a.answers, a.kept = {}, {}, []
n = apps["codex"].asked; got = a.look(); rows = [r["title"] for x in got for r in x["rows"]]
check("an app on the list is not asked, a chat on it is not kept", apps["codex"].asked == n and rows == ["Garden plan"] and len(got) == 2, (apps["codex"].asked - n, got))
try: a.find("Codex"); why = ""
except Exception as e: why = str(e)
check("he hears why when he names it", "private" in why, why)
check("only that one app: still one answer, and it is not asked", [x["ok"] for x in a.look(only=["codex"])] == [False] and apps["codex"].asked == n)
check("how are my agents: no trouble is made up", "could not reach" not in a.status(), a.status()); a.close()

# opening the settings with everything on this PC starts no program that goes out by itself
ran = []
def signed_out(cmd, **k):
    ran.append((cmd, k["env"].get("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC")))
    return Fake(returncode=1, stdout="", stderr="Not logged in")


choices.SERVERS, choices.SPEECH, choices.models, choices.heard_by, choices.card = {}, [], lambda *a, **k: None, lambda use: True, lambda: None
with patch.object(os, "environ", {"TERPPILOT_LAB": "staysin"}), patch.object(choices.speech, "names", return_value=[]), \
        patch.object(accounts, "program", lambda who: "/" + who), \
        patch.object(accounts, "subprocess", Fake(run=signed_out, DEVNULL=-3, TimeoutExpired=TimeoutError)), \
        patch.object(choices, "trial") as trial:
    page = choices.Choices(Fake(push=lambda **m: None, session=None, data=HOME, closed=threading.Event())); page.look()
    check("everything local: the settings start neither Claude Code nor Codex", parts.stays() and not ran and page.found["claude"] == page.found["chatgpt"] == "unknown", (ran, page.found))
    page.change("try", dict(what="brain", id="claude"))
    check("  he tries one: then it is asked whether he is signed in", [cmd for cmd, _ in ran] == [["/claude", "auth", "status"]] and page.found["claude"] == "out" and page.found["chatgpt"] == "unknown", (ran, page.found))
    check("  and told to send nothing it does not need", ran and ran[0][1] == "1")
    check("  no model request while signed out", not trial.called and bool(page.tried["brain claude"]["wrong"]))
    parts.NOW = setup(""); ran.clear(); page.look(); check("with Claude as the brain both are asked as before", sorted(c[0][0] for c in ran) == ["/chatgpt", "/claude"], ran)
parts.NOW = was

# "What leaves this PC?"
t = privacy.leaves(setup(LOCAL)); check("everything local: nothing, and what only goes when he asks", t.startswith("Nothing.") and all(x in t for x in ("Open-Meteo.com", "GitHub", "calendar")), t)
t = privacy.leaves(setup(LOCAL + '[addons]\nuse=["draw"]')); check("  not what is switched off", t.startswith("Nothing.") and not any(x in t for x in ("Open-Meteo", "GitHub", "calendar")), t)
t = privacy.leaves(setup(LOCAL + '[addons]\nuse=["workers"]')); check("agents that run at Anthropic are told, and nothing more than they get", "background agent" in t and "Anthropic" in t and not t.startswith("Nothing") and "Planning and thinking stay" in t and "What you ask" not in t, t)
check("his town goes with everything else", ("weather.json", True) in [(name, goes) for name, _, goes in privacy.FILES])
print(f"{good}/{good + bad}", flush=True); sys.stdout.flush(); os._exit(bool(bad))

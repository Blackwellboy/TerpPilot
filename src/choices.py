"""The settings page's other half: what TerpPilot can run on, what of that is on this PC, and changing it while it runs.

Nothing is switched blind. The new part is built and has answered a real question first; only then is it written into data/setup.toml and put
in the place of the old one. If anything goes wrong on the way, the old one was never gone. A key is only ever a name here: its value
goes to the service it belongs to and is never shown or kept.
"""
import base64
import hashlib
import http.client
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import tomllib
import urllib.error
import urllib.request
import wave
from urllib.parse import urlsplit

import numpy as np
import psutil

import accounts
import brain as brains
import configure
import doctor
import ears
import extras
import line
import native
import nearby
import options
import parts
import pc
import recipe
import scribe
import silent
import sites
import speech
import welcome
import whynot
from host import ADDONS
from voice import VOICES

SERVERS = {"http://127.0.0.1:11434/v1": "Ollama", "http://127.0.0.1:1234/v1": "LM Studio", "http://127.0.0.1:8080/v1": "llama.cpp", "http://127.0.0.1:8000/v1": "vLLM"}
KEYS = dict(ANTHROPIC_API_KEY=("Anthropic", {}), OPENAI_API_KEY=("OpenAI", dict(maker="openai")),       # the names to look for, and what else belongs into the setup
            OPENROUTER_API_KEY=("OpenRouter", dict(maker="openai", address="https://openrouter.ai/api/v1")),
            AIMLAPI_API_KEY=("AI/ML API", dict(maker="openai", address="https://api.aimlapi.com/v1")),
            TRUSTEDROUTER_API_KEY=("TrustedRouter", dict(maker="openai", address="https://api.trustedrouter.com/v1")))
ROUTED = "key " + parts.ROUTED           # its row on the page
CHAT = "openai/chat-completions"   # AI/ML API says for each model which protocol it speaks, such as openai/image-generations. Only these are chat models
ROOM = 32768                    # tokens. The rules alone are about 12,000
OWN = "terppilot-"              # what the copies with more room are called in Ollama, the same as in configure.py
SPEECH = [f"http://127.0.0.1:{port}/v1" for port in (5001, 8000, 8004, 8080, 8880)]          # where speech servers usually are: KoboldCpp, Speaches, Chatterbox, LocalAI, Kokoro-FastAPI
SENTENCE, SOUNDS = "Open the calculator.", "Hi, this is Terp. This is how I would sound."
QUESTION, RULES = "Why is the sky blue?", "You are TerpPilot, a voice assistant on somebody's PC. Answer in one short sentence, as you would say it out loud."
WAITS = dict(local=240, claude=45, chatgpt=45, api=45, speech=120)          # seconds a trial may take. A model at home is read from disk first
EARS = [("auto", "Best for this PC", "The large model on a graphics card, a small one without"), ("large", "Large", "Most accurate. Wants a graphics card"), ("small", "Small", "Quick on any PC"),
        ("tiny", "Smallest", "For slow PCs"), ("elevenlabs", "ElevenLabs", "Knows the names on your screen. Your voice in a call, names from the window in front and Your words go to ElevenLabs, on your own key"), ("off", "Off", "Short commands wait for the live voice")]
OURS = "# Written by the settings page. setup.example.toml shows everything that can stand here.\n"
PARTS = dict(tunes=("Music", "Finds music and plays it, without leaving what you work on"),
             draw=("Drawing", "Circles, diagrams and lessons on your screen"), strokes=("Drag and draw in apps", "Sliders, maps, shapes in drawing apps"),
             agents=("Messages to AI apps", "Writes to your other AI apps and reads their answers"), workers=("Background agents", "Research, writing and code while you go on, done by Claude"),
             pdfform=("PDF forms", "Fills in a copy of a PDF form from what you say or what is on the screen"),
             meetings=("Video calls", "Mutes you, camera off, leaves the call. Writes instead of talking while you are in one"),
             fixit=("Fixing the PC", "Finds why the printer, Wi-Fi, sound or updates fail or the PC is slow, and repairs it after your yes"), space=("Disk and start", "What fills the disk, copies of files, what starts with Windows"), system=("Windows and files", "Arranging windows, finding files, clipboard, screenshots"), habits=("Routines", "Several steps with one word, watching for things, timers"),
             guide=("Show me how", "Points at each step and waits for you"), lesson=("Lessons", "What you showed it as a file for somebody else, and lessons others made"), follow=("Follow a video with you", "A YouTube lesson stops after each step until you did it"), media=("Video and files", "Cuts, subtitles, conversions"), obs=("OBS", "Scenes, sources, your microphone, clips and the stream"),
             listen=("Reading out loud", "Reads pages to you. Hears what the PC plays as well, once you switch that on below"), hello=("What you can say", "Tells you what fits where you are, and gives a tip now and then"),
             captions=("Live captions", "The words of a video, stream or call at the bottom of the screen, also in English. Needs the switch Hear what the PC plays"),
             privacy=("Forgetting", "Forgets when you ask, and deletes old call logs. Apps you keep private stay private either way"),
             hearsay=("Listening for a name", "Tells you when this PC plays your name or a word you wait for, and plays the last seconds again, slower. Only after you ask, and the bar shows it"),
             styles=("Dictation fits the program", "Chats, mails, searches and code each in their way, and saved texts"),
             inbox=("Notifications", "What did I miss, and who wrote. Has a switch of its own below"),
             teach=("Learn by watching", "Do it once while it watches, and it becomes a routine"), rest=("You do the rest", "Put one row of a list into a form while it watches, and it does the other rows after your yes"), pickers=("Dates, colors and files", "Calendars, long lists, color fields and attaching files"),
             office=("Word, Excel, LibreOffice", "Works in the program itself, so big jobs take a moment"), bulk=("Whole lists", "Archives, ticks or answers many at once, after you see how many"),
             count=("Counting out loud", "You call out names and numbers, it fills in the list and says them back"), across=("From one app to another", "Copies names, prices and rows between a page, a sheet and a form"), gdocs=("Google Sheets and Docs", "Reads all of it and fills in cells and text in the browser"), surf=("Browser", "Tabs, cookie notices, zoom, going back"),
             servers=("Connected servers", "Uses the MCP servers named in data/setup.toml. Asks before anything is sent or changed"),
             chores=("Pictures, bin, Bluetooth", "Pictures smaller, as JPG or in one PDF, the Recycle Bin, Bluetooth and Wi-Fi. Your own pictures stay as they are"),
             narrate=("Say it again", "Repeats itself, goes on after you cut in, tells you what it did and what is on the screen. Has a switch of its own below"),
             lists=("Lists and notes", "Shopping, to-do and quick notes, in plain text files"),
             weather=("Weather", "The forecast for your town or any other. Only the town goes out. Weather data by Open-Meteo.com"),
             reader=("Reading pages", "Answers about what a page says, also the part you do not see"), redpen=("Check before sending", "Marks wrong dates, sums, names and typos in what you wrote"), papers=("Your documents", "Answers from your PDFs, letters and sheets, with the page. Keeps their text on this PC"), agenda=("Your calendar", "What is on, when you are free, and a summary of your day. Only reads"), memory=("Memory", "What you told it to remember, and the quick ways it learned"),
             quiz=("Test me", "Covers the key words of a page and asks for them. What you missed comes back after a day"),
             pins=("Sticky notes", "A small note beside a name, an error or a page whenever it comes up"),
             tweaks=("Windows without the nagging", "Ads and tips off, file endings shown, the old right-click menu. Asks first, and puts each back"),
             programs=("Installing programs", "Installs, updates and removes programs by name. Always asks first"),
             skills=("Your skills", "Works by the skills of Claude Code and Codex on this PC, when you name one"),
             java=("Java programs", "Switches Java's own bridge on when you ask for something in a Java program. Asks first"),
             gaming=("Games and streams", "Quieter games while it talks, and no pop-ups while you are live"),
             veil=("Private while others watch", "While you are live or share your screen: sticky notes are hidden, a reminder does not say what it is about, and it asks before it shows or reads out lists, your day or notifications"),
             gamefeed=("Your numbers in a game", "Health, money and score from Counter-Strike 2 and Dota 2 themselves"),
             handover=("Your part", "Waits while you sign in or type a code, then goes on by itself"))
PARTS["mailweb"] = "Web mail and calendar", "Finds, answers and clears mail in Gmail or Outlook in the browser, and adds to your calendar. Asks before anything is deleted or ended"
PARTS["ease"] = "Easier to see, hear and type", "Magnifier, Narrator, contrast, Sticky Keys, the pointer and more of Windows' own, on and off when you say so"
PARTS["meter"] = "Usage", "Answers how much you used, and sets limits when you say so"      # not in the list above: every lane writes there
PARTS["pointat"] = "What you point at", "\"Copy this\", \"delete these three\", \"put this there\": it knows where your mouse was at each word. Kept for half a minute, only during a call"
PARTS["scrolls"] = "Scrolling", "Half a page or three, sideways, or only the sidebar or a list. A little more goes on from there"
PARTS["react"] = "The right moment", "Presses something the moment it appears, one target after another if you like, and plays 2048"
PARTS["sums"] = "Sums and dates", "Answers sums, units, dates and the time at once, without a model"
PARTS["spelling"] = ("Spelling", "Say spell and the letters, or spell mode. Spell that says a word letter by letter")
PARTS["retouch"] = "Editing by voice", "Select the last sentence, replace Tuesday with Thursday, all caps that. Also while you dictate"
PARTS["formfill"] = "Forms, field by field", "Next field, what is still empty, or go through this form with me. It never sends the form"
PARTS["appbook"] = "Knowing your apps", "Pages, searches and shortcuts of certain apps and sites, done at once when you name them"


PARTS["pointer"] = ("The mouse by voice", "Say mouse left, then stop, then click. Also drag from here, and where is the mouse")
PARTS["dwell"] = ("Clicking by resting", "Say click when I rest the mouse, for when you can aim but not press. A small ring fills, then it clicks. Off until you say so")
PARTS["keys"] = ("The keyboard by voice", "Say press enter, press tab three times or press control shift T. Asks before the same keys as ever")
PARTS["menuing"] = ("Menus and lists by voice", "Say open the File menu, the third one, right click on a file, or select the first three")
PARTS["windowing"] = ("Windows by voice", "Say what windows are open, next window, make the window bigger or what is on the taskbar")
PARTS["headings"] = ("A page by its headings", "Reads out headings, links, buttons and tables, goes to the one you name, and tells you where you are")
PARTS["notices"] = "What it noticed", "Offers a routine or a time for what you ask for again and again. Never does it by itself"
PARTS["digits"] = ("Numbers on buttons", "Say show numbers, then click 14. Grid does it where there are no buttons")
PARTS["barsize"] = "Its own size", "Say make your text bigger, normal size again, or stronger contrast on the bar"


PARTS["unhurried"] = "More time to speak", "Waits longer when you pause, once you say give me more time to speak"


def part(name):
    """What the settings call an add-on. A new one without a line above is not a reason for an empty page."""
    return PARTS.get(name, (name.capitalize(), ""))


PARTS |= dict(gather=("All pages of results", "Turns the pages of a list, says the best one and leaves you on its page"), results=("Comparing results", "Finds the cheapest or best rated on a page of results, counts and compares them"), trail=("Pages of results", "Next page, load more, next result, back to the results"),
              sift=("Filters and sorting", "Uses a shop's own sort order and filters by voice"), sitesearch=("Searching a site", "Finds the site's own search box and says when it found nothing"),
              checkout=("Before you buy", "Reads the items, fees and total of an order, and says what to look at twice"), formcheck=("Forms that do not go through", "Says what is still empty, not ticked or wrong"),
              webstate=("What is wrong with a page", "Says whether a page is missing, down, blocked or still loading"), tabkeeper=("Many tabs at once", "Closes the others, the doubles or those of one site after one yes, and lists them"))
PARTS["backup"] = "Backups", "Copies your folders to another drive on a schedule, also while it is closed. Never deletes a copy"


class No(RuntimeError):
    """Why it was not switched. The text is for him. field: the option of an add-on that it is about."""

    def __init__(self, text, field=""):
        super().__init__(text)
        self.field = field


# ---- putting right what is missing --------------------------------------------
PLACES = dict(claude="https://code.claude.com/docs/en/setup", chatgpt="https://learn.chatgpt.com/docs/codex/cli",         # the same two pages as in install.ps1
              microphone="ms-settings:privacy-microphone", sound="ms-settings:sound", storage="ms-settings:storagesense", speech="ms-settings:speech", proxy="ms-settings:network-proxy")
FETCH = """import os, sys, threading, time
from pathlib import Path
from faster_whisper import download_model
from huggingface_hub.constants import HF_HUB_CACHE
def size():
    n = 0
    for f in Path(HF_HUB_CACHE).glob("models--*whisper*/**/*"):
        try: n += f.lstat().st_size if f.is_file() else 0
        except OSError: pass
    return n
def tell(had):
    while True:
        time.sleep(1)
        print(f"MB {(size() - had) // 1000000}", flush=True)
threading.Thread(target=tell, args=(size(),), daemon=True).start()
download_model(sys.argv[1])
os._exit(0)"""


def python():
    """TerpPilot's own Python, for a helper whose words are read."""
    return sys.executable.replace("pythonw.exe", "python.exe")


def model_for(use):
    """The speech model that these ears need at least."""
    return "base.en" if use in ("auto", "off") else ears.MODELS.get(use, "")


def tied(p):
    """A helper that ends with this program, however that ends: a check or a download is for nobody then."""
    try:
        import workers
        TIE[:] = TIE or [workers.bundle()]
        workers.win32job.AssignProcessToJobObject(TIE[0], int(p._handle))
    except Exception:                           # then it goes on until it is done by itself
        pass
    return p


TIE = []


def end(p):
    """This helper and whatever it started itself."""
    try:
        for one in [*psutil.Process(p.pid).children(recursive=True), p]:
            one.kill()
    except psutil.Error:                        # gone already
        pass


def remedy(c):
    """The button beside something the health check found: who (his sign-in), open (one of PLACES, the window for variables, or this folder) or go (a part of the settings page). Nothing where
    words have to do. say: what stands there instead, where doctor.py speaks to somebody in a terminal."""
    name, fix = c["name"], c["fix"]
    if c["ok"]:
        return {}
    for who in accounts.NAMES:
        if name == f"Signed in to {accounts.NAMES[who]}":
            return dict(who=who, text="Sign in", say="Once, in its own window and in your browser")
        if name == accounts.PROGRAMS[who] and not c["seen"]:
            if accounts.getter(who):            # the same as on the bar: in a window that asks before it installs
                return dict(who=who, text="Get it", say=f"Your {accounts.NAMES[who]} plan is reached through it. A window opens and asks before it installs")
            return dict(open=who, text="Get it", say=f"Your {accounts.NAMES[who]} plan is reached through it. The maker's page shows how to install it")
    if "environment variables" in fix:
        return dict(open="keys", text="Open variables")
    if name.startswith("Model server at "):
        return dict(go="brain", text="Brain settings")   # keep the doctor's instructions for this server
    if name.startswith("It has "):
        return dict(go="brain", text="Brain settings", say="The server answered. Check the model name against the server's list")
    if name.startswith(("Brain, ", "Thinker, ", "Fast enough")):
        return dict(go="thinker", text="Thinker settings") if name.startswith("Thinker") else dict(go="brain", text="Brain settings")
    if "speech server" in name:
        return dict(go="voice" if "voice" in name else "ears", text="Choose another")
    if at := next((at for words, at in (("Microphone", "microphone"), ("Speech", "speech"), ("Proxy", "proxy"), ("Sound", "sound"), ("Storage", "storage")) if re.search(rf"Windows Settings, [^:.]*\b{words}\b", fix)), ""):
        return dict(open=at, text="Open Windows settings")
    return dict(open="folder", text="Open the folder", also="Without a terminal: quit TerpPilot, double-click install.cmd in that folder and leave the settings as they are.") if re.search(r"install\.cmd -Keep(?! -Gpu)", fix) else {}


def report(ok, checks):
    """What `doctor.py --report` writes, from a check that was just made. Without names, folders, addresses and keys."""
    try:
        pc_ = [doctor.clean(x) for x in doctor.this_pc()]
    except Exception:                           # then without what kind of PC it is
        pc_ = [f"TerpPilot {parts.version()}"]
    return "\n".join([*pc_, "All that it needs is here" if ok else f"Not right yet: {sum(c['needed'] and not c['ok'] for c in checks)}",
                      *(f"{'PASS' if c['ok'] else 'FIX ' if c['needed'] else 'NOTE'}  {doctor.clean(c['name'])}{': ' + doctor.clean(c['seen'])[:200] if c['seen'] else ''}" for c in checks)]) + "\n"


# ---- what is there ----------------------------------------------------------
class Stay(urllib.request.HTTPRedirectHandler):
    """A server on this PC cannot send what it is asked on to another one."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, newurl) if parts.at_home(dict(address=newurl)) else None


def get(url, send=None, wait=2, key=""):
    ask = urllib.request.Request(url, json.dumps(send).encode() if send is not None else None, {"Content-Type": "application/json"})
    if key:
        ask.add_unredirected_header("Authorization", "Bearer " + parts.key(key))          # a redirect to somewhere else does not take the key along
    way = [urllib.request.ProxyHandler({})] if not key or parts.at_home(dict(address=url)) else [parts.through()]       # what is on this PC or one nearby never goes through a proxy
    way += [Stay()] if parts.at_home(dict(address=url)) else []
    with urllib.request.build_opener(*way).open(ask, timeout=wait) as r:
        return json.loads(r.read(1 << 24) or b"{}")         # a list never is that long. What never ends does, in the middle


def models(address, key="", wait=2, *, explicit=False):
    """The chat models a service has, or None if nothing answers."""
    try:
        u = urlsplit(address)
        if not line.reaches(u.hostname, u.port or (443 if u.scheme == "https" else 80), .7 if not key or parts.near(address) else 4):        # Windows itself waits two seconds for a port where nobody is
            return None
        return chats(get(address + "/models", wait=wait, key=key))
    except urllib.error.HTTPError as e:
        if explicit:
            raise No(configure.model_problem(e.code, home=parts.near(address))) from None
        return None
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
        return None


def own_models(address, key=""):
    """The same for a server of his own: configure.Locked if it wants a key, or another one. An older llama.cpp shows its models to everybody and turns questions away all the same, see configure.wants_key."""
    have = models(address, key)
    if not parts.near(address):
        return have
    configure.keyed(address, key)
    if have is None:
        u = urlsplit(address)
        shut = line.reaches(u.hostname, u.port or (443 if u.scheme == "https" else 80), .7) and configure.wants_key(address, False)
    else:
        shut = have and configure.wants_key(address)
    return configure.Locked(have or []) if shut else have


def chats(said):
    """The chat models in what a service says it has."""
    return list(dict.fromkeys(m["id"] for m in said.get("data") or [] if not re.search(r"(?i)embed|rerank|whisper|moderation|dall-e|tts|image|sora", m["id"])
                              and not ("/" in str(m.get("type") or "") and m["type"] != CHAT)))      # the same model can stand there once for each protocol


def strangers(known):
    """Model servers on this PC at a port nobody named: {address: its chat models}. Every program of his that listens is asked the one question such a server answers, and little of what comes back
    is read, for a short time: behind a port can be anything. Windows' own programs are left alone."""
    ours, ports = os.environ.get("SystemRoot", r"C:\Windows").lower() + "\\", set()
    try:
        open_ = psutil.net_connections("tcp")
    except (psutil.Error, OSError, RuntimeError):     # GetExtendedTcpTable can be unavailable
        return {}
    for c in open_:
        if c.status != psutil.CONN_LISTEN or c.laddr.port < 1024 or str(c.laddr.port) in known or c.laddr.ip not in ("127.0.0.1", "0.0.0.0", "::") or c.pid in (None, 0, os.getpid()):
            continue
        try:
            path = psutil.Process(c.pid).exe().lower()
            if path and not path.startswith(ours):          # Windows itself has none
                ports.add(c.laddr.port)
        except psutil.Error:                    # gone again, or not for us to see
            pass

    def ask(port):
        way = http.client.HTTPConnection("127.0.0.1", port, timeout=1.5)          # by itself this goes through no proxy and follows no redirect
        try:
            way.request("GET", "/v1/models")
            r, said, end = way.getresponse(), b"", time.monotonic() + 3
            if r.status != 200 or not (r.getheader("Content-Type") or "").startswith("application/json"):
                return None
            while len(said) < 1 << 20 and time.monotonic() < end and (more := r.read1(1 << 16)):
                said += more
            said = json.loads(said)
            return chats(said) if isinstance(said.get("data"), list) else None
        finally:
            way.close()
    found = together(**{str(p): lambda p=p: ask(p) for p in sorted(ports)})
    return {f"http://127.0.0.1:{p}/v1": have for p, have in found.items() if have is not None}


def base(address):
    """What people type, as the address of an OpenAI-style service."""
    try:
        address = parts.full(address)
        u = urlsplit(address)
        if not parts.web(address) or u.username is not None or re.search(r"[?#\\\s\x00-\x1f\x7f]", address):
            raise ValueError
    except ValueError:
        raise No("That is not an address. It looks like http://other-pc:8080") from None
    return address.rstrip("/") if u.path.strip("/") else address.rstrip("/") + "/v1"


def card():
    """What is free on the graphics card and what it has, in GB: a voice, the ears and a model at home share it. None without a card of NVIDIA's."""
    try:
        import pynvml as n
        n.nvmlInit()
        m = max((n.nvmlDeviceGetMemoryInfo(n.nvmlDeviceGetHandleByIndex(i)) for i in range(n.nvmlDeviceGetCount())), key=lambda m: m.total)
        return [round(m.free / 2 ** 30, 1), round(m.total / 2 ** 30)]
    except Exception:
        return None


def heard_by(use):
    """Is the speech model for this on the PC? None are downloaded here. ElevenLabs needs his key instead."""
    if use == "elevenlabs":
        return parts.has(scribe.KEY)
    return any(map(ears.kept, dict(auto=("distil-large-v3", "base.en")).get(use) or (ears.MODELS[use],)))


def together(**jobs):
    """All of them at once. One that fails gives None."""
    out = {}

    def one(name, do):
        try:
            out[name] = do()
        except Exception:
            out[name] = None
    threads = [threading.Thread(target=one, args=x, daemon=True) for x in jobs.items()]
    [t.start() for t in threads]
    [t.join(25) for t in threads]
    return {n: out.get(n) for n in jobs}


# ---- the file ---------------------------------------------------------------
def raw():
    """What the file says, without anything filled in. None if it cannot be read."""
    try:
        said = tomllib.loads(parts.FILE.read_text("utf-8-sig"))
        parts.read(said=said)
        return {t: dict(v) for t, v in said.items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError, parts.Wrong):
        return None


def written(v):
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{json.dumps(k)} = {written(x)}" for k, x in v.items()) + " }"
    return "[" + ", ".join(map(written, v)) + "]" if isinstance(v, list) else json.dumps(v, ensure_ascii=False)


def tables(said):
    """What stands in the file, by the line above it: {"voice": {...}, "options.money": {...}}."""
    return {t: v for t, v in said.items() if v and t != "options"} | {f"options.{n}": v for n, v in said.get("options", {}).items() if v}


def edited(text, said):
    """The setup file with these tables. The other tables stay as he wrote them, and so do his notes."""
    want = tables(said)
    lines = lambda t: "".join(f"{k} = {written(v)}\n" for k, v in want.get(t, {}).items())
    try:
        now, out = tables(tomllib.loads(text)), text if text.endswith("\n") or not text else text + "\n"
        for t in [*parts.FIELDS, *dict.fromkeys(t for t in (*now, *want) if t.startswith("options."))]:
            if want.get(t, {}) == now.get(t, {}):
                continue
            put = lambda m: m[1] + lines(t) + "".join(x for x in m[2].splitlines(True) if not x.strip() or x.lstrip().startswith("#"))
            out, n = re.subn(rf"(?ms)^(\[{re.escape(t)}\][^\n]*\n)(.*?)(?=^\[|\Z)", put, out)
            out += "" if n else f"\n[{t}]\n{lines(t)}"
        if tables(tomllib.loads(out)) == want:
            return out
    except ValueError:
        pass
    return OURS + "".join(f"\n[{t}]\n{lines(t)}" for t in want)      # written in some other way than ours


# ---- a model on his own PC --------------------------------------------------
def copy_of(model):
    return OWN + re.sub(r"[^a-z0-9._-]+", "-", model.lower().removesuffix(":latest")).strip("-")


def fitted(m, plans=True, halt=None, detected=None):
    """What this local model needs to plan well, or to think about hard questions. Ollama gives a model 4,000 tokens on most cards and silently cuts off the rest, so there it gets a
    second name with enough room: the same files, no more space. And a few models plan better with less thinking first."""
    more = dict(key=m["key"]) if m.get("key") else {}
    def ask(url, body=None, wait=2):
        if halt is None:
            return get(url, body, wait=wait, **more)
        # Only the one request in flight may outlive Stop. The worker cannot issue the next one.
        stopped(halt)
        return given(lambda: get(url, body, wait=wait, **more), None, halt, wait + 1)

    root, m = m["address"].removesuffix("/v1"), dict(m)
    def vision(model):
        caps = configure.capabilities(ask(root + "/api/show", dict(model=model)))
        return None if caps is None else "vision" in caps

    try:
        if "version" in ask(root + "/api/version"):
            model = m["model"]
            if m.get("sees") is not False:
                supported = vision(model)
                if supported:
                    m["sees"] = True
                elif supported is False:
                    m.pop("sees", None)          # local defaults to off. Only an explicit false should follow him to another model
            if not m["model"].startswith(OWN):
                ask(root + "/api/create", dict(model=copy_of(m["model"]), **{"from": m["model"]}, parameters=dict(num_ctx=ROOM), stream=False), wait=120)
                m["model"] = copy_of(m["model"])
            # A saved restriction stays in force. Missing metadata must not block text-only setup.
            if m.get("sees") is False and detected is not None and vision(model):
                detected.add("vision")
    except configure.ODD:
        pass                                    # another server: its owner sets the room there, and the planner notices if it is too small
    if plans and "effort" not in m and (effort := parts.less(m["model"], lambda body: ask(m["address"] + "/chat/completions", body, wait=180))):
        m["effort"] = effort
    return m


# ---- trying -----------------------------------------------------------------
def why(e):
    text = str(e) if isinstance(e, No) else brains.plainly(e)
    if text.startswith("My brain stopped"):
        text = "I couldn't test that connection. Run Check in Settings to see which part failed."
    return re.sub(r"\bsk[-_]\S+", "(a key)", text).replace(parts.FILE.name + ": ", "")


def stopped(halt):
    if halt.is_set():
        raise No("Stopped. Nothing was changed.")


def wait(threads, seconds, halt):
    """Until all of them are through. Says so if they are not: it took too long, or he stopped it."""
    end = time.time() + seconds
    while any(t.is_alive() for t in threads):
        if halt.is_set() or time.time() > end:
            return No("Stopped. Nothing was changed." if halt.is_set() else "It took too long to answer.")
        halt.wait(.05)
    if halt.is_set():                          # Stop and a quick answer can arrive together
        return No("Stopped. Nothing was changed.")


# Some gateways return HTTP success and put a sign-in error in the assistant's reply.
AUTH_REPLY = re.compile(r"(?i)\b(?:(?:credentials?|authentication|api key|login|sign in) (?:(?:is|are) )?(?:required|missing|invalid|expired|failed)|"
                        r"(?:missing|invalid|expired) (?:authentication )?(?:credentials?|api key)|please (?:log|sign) in|unauthenticated)\b")


def trial(role, m, halt):
    """One real question to this model: dict(said, ms). A program has to start first, which it does once and not at every question, so that is not counted."""
    out, held = {}, []

    def ask():
        try:
            if m["use"] == "claude" and (conflict := welcome.override("claude")):
                raise No(conflict)
            stopped(halt)
            held.append(brains.make(role, RULES, setup={role: m}))
            if out or halt.is_set():            # nobody waits for it any more
                return held[0].kill()
            if m["use"] != "api":               # with a key every question costs, and nothing has to start
                held[0].ask("Say only: ready.")
            stopped(halt)
            r = held[0].ask(QUESTION)
            answer = r["final"].strip()
            kind = whynot.kind(answer)
            if kind == "proxy":
                raise No(whynot.let_in("the selected service"))
            if kind in ("out", "denied") or AUTH_REPLY.search(re.sub(r"[_\s-]+", " ", answer)):
                raise No("The model asked for credentials. Check the sign-in or API key and try again.")
            out.update(said=answer[:200], ms=r["total"])
        except Exception as e:
            out.setdefault("wrong", e)
    t = threading.Thread(target=ask, daemon=True)
    t.start()
    if late := wait([t], WAITS[m["use"]], halt):
        out["wrong"] = late
        for _ in range(10):                     # it is started once more by itself when it dies at the first question
            held and held[0].kill()
            t.join(.5)
    if held:
        threading.Thread(target=held[0].close, daemon=True).start()         # some take seconds to end politely
    if out.get("wrong") or not out.get("said"):
        raise out.get("wrong") or No("It gave no answer.")
    return dict(out)


def spoken():
    """The sentence that a speech server has to write down, in one of Windows' voices. Without one it is quiet, which at least shows whether it answers."""
    try:
        with wave.open(io.BytesIO(speech.Engine().wav(SENTENCE))) as f:
            sound, rate = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768, f.getframerate()
        gap = np.zeros(nearby.RATE // 4, np.float32)
        return np.concatenate((gap, np.interp(np.arange(0, len(sound), rate / nearby.RATE), np.arange(len(sound)), sound).astype(np.float32), gap)), True
    except Exception:
        return np.zeros(nearby.RATE, np.float32), False


def hearing(want, halt):
    """One real sentence to a speech server: dict(said: what it wrote down, ms). The first time does not count, many load the model then."""
    far = nearby.Hears(want, halt=halt)

    def ask():
        sound, words = spoken()
        stopped(halt)
        far.ask(sound, "en", WAITS["speech"])
        stopped(halt)
        start = time.perf_counter()
        said = " ".join(p.text.strip() for p in far.ask(sound, "en")[0]).strip()
        if words and not re.search(r"\w", said):
            raise No("It answers, but wrote down nothing of a clear sentence. Is that a model that hears?")
        return dict(said=said[:200] if words else "It answers", ms=round(1000 * (time.perf_counter() - start)))
    return given(ask, far.close, halt)


def talking(want, halt):
    """One sentence from a voice on a speech server: dict(said, ms, wav)."""
    far = speech.Server(want, halt=halt)

    def ask():
        far.says.ask("Ready.", WAITS["speech"])
        stopped(halt)
        start = time.perf_counter()
        wav = speech.Reader.wav(far, SOUNDS)            # without anybody who stands in for it
        return dict(said=SOUNDS, ms=round(1000 * (time.perf_counter() - start)), wav=wav)
    return given(ask, far.close, halt)


def given(ask, close, halt, seconds=None):
    """What it gives, unless that takes too long or he stops it."""
    out = {}

    def go():
        try:
            stopped(halt)
            got = ask()
            out.setdefault("got", got)
        except Exception as e:
            out.setdefault("got", e)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    late = wait([t], WAITS["speech"] if seconds is None else seconds, halt)
    if close:
        close()
    got = late or out["got"]
    if close and isinstance(got, (OSError, nearby.Failed)):
        text = nearby.plainly(got)
        raise No(text[:1].upper() + text[1:])
    if isinstance(got, Exception):
        raise got
    return got


# ---- switching --------------------------------------------------------------
def idle(s):
    """Between two requests nobody is in the middle of a conversation with the old one."""
    while s.active:
        time.sleep(.1)


def wanted(setup):
    return [*parts.addons(ADDONS, setup), *(n for n in setup["addons"].get("extra", []) if n not in ADDONS)]


def anew(h, setup):
    """Add-ons somebody else wrote that he has just switched on again, after their files had changed. One that ended because of that and has its old files back counts as well."""
    kept = extras.switched(h.data) or {}
    return [n for n in setup["addons"].get("extra", []) if n not in h.failed and (getattr(h.addons.get(n), "prints", None) != kept.get(n) or back(h.addons.get(n)))]


def back(a):
    try:
        return getattr(a, "ended", False) is True and extras.prints(a.folder) == a.prints
    except extras.Bad:
        return False


def refit(s, new, halt, redo=()):
    """Builds what this setup needs and the old one does not have. Gives the function that puts it in force; until that is called, nothing has changed.
    redo: add-ons that are built anew because the user has just set something in them."""
    old, h, made = parts.now(), s.host, []
    plans = any(new[r] != old[r] for r in ("brain", "thinker"))
    speaks = new["voice"] != old["voice"]
    hears = new["ears"] != old["ears"] or (new["voice"]["use"] == "local") != (old["voice"]["use"] == "local")          # not s.alone: a call may just run on this PC's own voice for once, see spare_voice.py
    want = wanted(new)
    again = [*dict.fromkeys((*anew(h, old), *redo))]
    was = [n for n in wanted(old) if n not in again]
    adds = want != was
    mine = planner = thinker = listens = voice = None
    try:
        if adds:
            if at := next((n for n, a in h.addons.items() if (n not in want or n in again) and working(a) or n in redo and a.busy()), None):
                raise No(f"{title(at)}: something is still running. Stop it, or let it finish first.")
            mine = {n: a for n, a in h.addons.items() if n in want and n not in again}
            h.fill(mine, ADDONS, new)
            made += [a for n, a in mine.items() if h.addons.get(n) is not a]
            if at := next((n for n in want if n not in mine and n not in was), None):
                raise No(f"{title(at)} did not start: {h.failed.get(at, '')}")
            if "listen" in mine and s.shell_pid:
                mine["listen"].skip = s.shell_pid           # the voice comes out of that window; it must not hear itself
            mine = {n: mine[n] for n in want if n in mine}          # in their order: the first one that is sure of a request gets it
        waits = getattr(s, "limited", None)             # started without its model, see offline.py: that one brings the planner by itself, and with what is chosen here
        keeps = waits and new["brain"] == old["brain"]
        if plans or adds and not keeps:
            got, wrong, late = {}, [], None

            def build(name, do):
                try:
                    got[name] = do()
                    got[name].close() if late else made.append(got[name])
                except Exception as e:
                    if not (waits and name == "thinker" and isinstance(e, line.Away)):         # what is not there now is tried again when it is needed
                        wrong.append(e)
            both = [threading.Thread(target=build, args=x) for x in [("planner", lambda: s.new_brain(new, mine))] * (not keeps) + [("thinker", lambda: s.new_thinker(new))] * plans]
            [t.start() for t in both]
            late = wait(both, 300 if "local" in (new["brain"]["use"], new["thinker"]["use"]) else 60, halt)        # as long as at a start
            if wrong or late:
                raise wrong[0] if wrong else late
            planner, thinker = got.get("planner"), got.get("thinker")
        if hears:
            listens = s.new_ears(new)
            made.append(listens)
            listens.up.wait(90)
            if not listens.model and new["ears"]["use"] != "off" and (new["voice"]["use"] == "local" or new["ears"] != old["ears"]):
                raise No("This PC's ears could not start with that model.")
            if new["ears"]["use"] == "elevenlabs" and old["ears"]["use"] != "elevenlabs":
                try:
                    (listens.far or scribe.Scribe()).works()
                except RuntimeError as e:
                    raise No(f"{str(e)[:1].upper()}{str(e)[1:]}.")
        if speaks:
            voice = speech.make(s.on_voice, s.push, new["voice"])
            made.append(voice)
            voice.connect()
    except BaseException:
        for x in made:
            x.close()
        for n in redo:                          # the one that ran goes on, so nothing is wrong with it
            n in h.addons and h.failed.pop(n, None)
        raise

    def swap():
        idle(s)
        gone = []
        if adds:
            gone += [a for n, a in h.addons.items() if mine.get(n) is not a]
            h.addons = mine
        if planner:
            with s.terppilot.busy:
                gone.append(s.terppilot.brain)
                s.terppilot.brain, s.goals, s.terppilot.sent = planner, 0, 0
            if short := getattr(s, "limited", None):
                short.nudge.set()               # after many vain looks it sleeps for a minute, and the bar would go on about the old one
            s.outside.goals = 99                # other programs' planner is made anew at their next request
        if thinker or old["thinker"] != new["thinker"]:
            # Offline startup may defer the replacement. Retire the previous
            # route at commit so the next question retries the saved choice.
            gone += [s.thinker, s.searcher]
            s.thinker, s.searcher = thinker, None
            if thinker:
                s.warm_search()
            for m in h.minds.values():
                threading.Thread(target=empty, args=(m,), daemon=True).start()
        while listens or voice:
            with s.door:
                if s.state != "live":           # he may have called meanwhile, and that call keeps what it began with
                    if voice:
                        s.voice.on_event = lambda *_: None      # its goodbye is not the end of a call
                        gone.append(s.voice)
                        s.voice = voice
                    if listens:
                        gone.append(s.ears)
                        listens.names, listens.here = s.ears.names, s.ears.here         # the names on his screen, for the new ones as well
                        s.ears, s.alone = listens, new["voice"]["use"] == "local"
                    break
            time.sleep(.3)
        s.introduce()
        if speaks and not plans or keeps and not planner and (plans or adds):
            s.refresh()                         # it knows which voice it has, for when somebody asks. And one that joined just now does not know the new add-ons yet
        idle(s)
        for x in gone:
            if x:
                try:
                    x.close()
                except Exception as e:
                    s.log("note", text=f"closing the old one: {e!r}"[:200])
    return swap, lambda: [x.close() for x in made]


def seal(prints):
    return hashlib.sha256(json.dumps(prints).encode()).hexdigest()


def title(name):
    return PARTS.get(name, (name,))[0]


def working(addon):
    """Is it in the middle of something that would be lost?"""
    jobs = getattr(addon, "all", None) or getattr(addon, "jobs", None)
    return isinstance(jobs, (list, tuple)) and any(getattr(x, "ended", 0) is None for x in jobs)         # a broken one can be switched off as well


def says(m):
    """Three sentences that the add-on says are its own."""
    some = recipe.tries(m)
    return [options.line(x["say"], 120) for x in (some if isinstance(some, list) else []) if isinstance(x, dict) and x.get("do") and isinstance(x.get("say"), str) and x["say"].strip()][:3]


def lacks(m):
    """(the Windows variables it works with, and what is missing in each; what to do first when none of its sites can be used yet). Only names: what stands in them is looked at here and told nobody."""
    out, able = {}, []
    for site, rule in (m.get("sites") or {}).items():
        bad = ""
        for part, look, what in (("address", sites.server, "The address of your server"), ("key", sites.secret, "Your key" + f" for {site}" * ("address" not in rule))):
            if part in rule:
                try:
                    look(rule)
                    why = ""
                except sites.Failed as e:
                    why = str(e)
                bad = bad or why
                out[rule[part]] = dict(name=rule[part], what=what, why=why)
        able.append(bad)
    return list(out.values()), able[0] if able and all(able) else ""


def empty(mind):
    """An add-on's conversation. It ends the answer it is giving, and the next question goes to the new model."""
    with mind.lock:
        real, mind.real = mind.real, None
    if real:
        real.close()


def source(m):
    """What a row on the page is called."""
    if m["use"] != "api":
        return "at " + m["address"] if m["use"] == "local" else m["use"]
    key, at = m["key"], configure.asked_at(m)
    usual = KEYS.get(key, ("", {}))[1]
    maker = "anthropic" if key == "ANTHROPIC_API_KEY" else "openai"
    if key in KEYS and m["maker"] == maker and at == usual.get("address", "https://api.anthropic.com/v1" if maker == "anthropic" else "https://api.openai.com/v1"):
        return "key " + key
    # A gateway can share a key name with another server. Keep even its path out of the page.
    return "key " + key + " " + hashlib.sha256((m["maker"] + " " + at).encode()).hexdigest()


def providers(s, role):
    """The current role wins when the two use the same Windows variable. Only setup and the built-in services can choose a destination."""
    if role not in ("brain", "thinker"):
        raise No("There is no such choice.")
    by_key = {k: dict(use="api", key=k, maker="anthropic") | defaults
              for k, (_, defaults) in KEYS.items()}
    for m in (s["thinker" if role == "brain" else "brain"], s[role]):
        if m["use"] == "api":
            by_key[m["key"].upper()] = m
    return {source(m): m for m in by_key.values()}


def image_opt_out(said, role):
    """Read the explicit choice before defaults. A local model's detected capabilities belong to that model."""
    current = said.get(role, {})
    if role == "thinker" and not current.get("use") and "sees" not in current:
        current = said.get("brain", {})
    return current.get("sees") is False


def keyed(text, address=False):
    """Is there a key in what stands in the box for a model or an address: alone, in quotes, behind a name and "=", or inside an address? An address has parts that are long and odd without being
    one, such as the account in that of a gateway, so in there only what begins like the keys of the known services counts."""
    words = [w for w in re.split("[\\s\"'\u201c\u201d=,;]+", text) if w]
    return any(configure.keyish(w) and (len(w) >= 20 or not address) for w in words) or any(len(w) >= 20 and (w.startswith(("sk-", "sk_")) or parts.SHAPE.match(w)) for w in re.split(r"[/?&@:]", " ".join(words)) if address or "://" in text)


def signed(who):
    """With everything on this PC those programs are not started just because this page opens: they reach out by themselves. Then only whether they are there is known, and trying one says the rest."""
    return accounts.state(who) if not parts.stays() else "unknown" if accounts.program(who) else "missing"


def server_key(address, *tables):
    """The variable with the key for this server of his own, by the first table that names that very address. "" if it needs none."""
    return next((m["key"] for m in tables if m.get("use") == "local" and m.get("address") == address and m.get("key")), "")


def speech_key(m, address):
    """Only his setup can say which variable, and only for the address beside it. Never take either half of that pair from the page."""
    return m.get("key", "") if m.get("address") == address else ""


class Choices:
    """What the page asks for, one thing after the other, and what it shows."""
    cold = False                                # was the setup file damaged at the start already, so that no earlier setup is known

    def __init__(self, server):
        self.server, self.one, self.looks = server, threading.Lock(), threading.Lock()
        self.waiting_look = threading.Lock()
        self.starts, self.halt = threading.Lock(), threading.Event()        # starts: held while the session is built, see app.py
        self.found, self.tried, self.doing, self.wish, self.lists = None, {}, None, {}, {}
        self.at, self.near, self.offers, self.engine = dict(ears=[], voice=[]), [], {}, None       # speech servers: the addresses he typed, those found at a port of their own, what is at each, and which engine talked on this PC before one did
        self.health, self.checking, self.halted, self.asking = {}, None, None, threading.Lock()          # what the last health check found, and the program that makes one now
        self.watched = {}                       # what he went to get, and until when it is looked for
        self.had = {k: parts.as_meant(os.environ.get(k, "")) for k in (*KEYS, scribe.KEY)}
        self.alone = {k for k, v in self.had.items() if v and v != (parts.looked_up(k) or v)}            # set for this start alone, though Windows has another one: that stays
        self.good = raw()
        self.cold, self.good = self.good is None, self.good or {}
        self.file = parts.FILE.with_name("choices.json")            # what each source was set to when he last used it, so going back is one click too
        try:
            self.known = {k: v for k, v in json.loads(self.file.read_text("utf-8")).items() if isinstance(v, dict)}
        except (OSError, ValueError, AttributeError):
            self.known = {}

    def said(self, *, repair=True):
        """Keep the last complete setup while an editor has the file open or a repair is needed."""
        current = raw()
        if current is None:
            if not repair:
                raise pc.Trouble(f"{parts.FILE.name} has a mistake in it")
            original = configure.setup_snapshot()
            for role in configure.refusals(original):
                self.good[role] = dict(self.good.get(role, {}), sees=False)
            if self.cold:
                self.good["voice"] = dict(use=configure.homely(original or b""))
        elif current:
            self.good, self.cold = current, False
        return {t: dict(v) for t, v in self.good.items()}

    def asked(self, d):
        do = d.get("do")
        try:
            if do == "look":
                if d.get("wide") is True:
                    self.new_keys()
                self.look(d.get("wide") is True)
            elif do == "check":
                self.check()
            elif do == "check stop":
                if p := self.checking:
                    self.halted = p
                    end(p)
            elif do == "open":
                self.open(str(d.get("id")))
            elif do == "models":
                self.list(d.get("what"), str(d.get("id")))
            elif do == "hear":
                self.sample(str(d.get("name") or ""))
            elif do == "stop":
                self.halt.set()
            elif do in ("try", "use", "address", "get", "set"):
                self.change(do, d)
        except Exception as e:                  # a page that asks for something odd
            self.show(note=why(e))

    # ---- the page ---------------------------------------------------------
    def look(self, wide=False):
        """What is there. `wide`, when he asks for it himself: also at ports where nobody expects a model server."""
        if wide:
            if not self.looks.acquire(timeout=30):
                return
        else:
            # 'Signed in' asks for an ordinary look. One can wait behind a scan
            # that saw him signed out. Until it starts it covers all later requests.
            if not self.waiting_look.acquire(blocking=False):
                return
            try:
                self.looks.acquire()
            finally:
                self.waiting_look.release()
        try:
            self.show()                         # publish both snapshots in scan order
            s, had = parts.shown(), self.found or {}
            places = {**SERVERS, **had.get("places", {}), **{m["address"]: "" for m in (*self.known.values(), s["brain"], s["thinker"]) if m.get("use") == "local" and m.get("address") and m["address"] not in SERVERS}}
            theirs = {*SPEECH, *self.near, *self.at["ears"], *self.at["voice"], s["ears"].get("address"), s["voice"].get("address")} - {None}
            new = {}
            if wide:
                new = strangers({urlsplit(a).netloc.rpartition(":")[2] for a in places if parts.at_home(dict(address=a))})          # one that hears or talks at a usual port may have a chat model as well, such as KoboldCpp
                self.near = [*dict.fromkeys((*self.near, *new))]
                theirs |= {*new}
                new = {a: have for a, have in new.items() if have}          # one that only hears or talks is no brain
                places.update(dict.fromkeys(new, ""))
            # The same address may have different models behind different keys.
            asks = {(a, speech_key(m, a)) for a in theirs for m in (s["ears"], s["voice"]) if m.get("address") == a and parts.web(a)}
            asks.update((a, "") for a in theirs if a not in (s["ears"].get("address"), s["voice"].get("address")))
            heard = threading.Thread(target=lambda: self.offers.update(together(**{f"{key} {a}": lambda a=a, key=key: nearby.offers(a, key) for a, key in asks})), daemon=True)
            heard.start()
            got = together(claude=lambda: signed("claude"), chatgpt=lambda: signed("chatgpt"), **{a: lambda a=a: own_models(a, server_key(a, s["brain"], s["thinker"], *self.known.values())) for a in places if a not in new})
            heard.join(25)
            self.found = dict({k: had[k] for k in ("ears", "voices") if had.get(k)}, **got, **new, places=places, card=card())
            if "ears" not in self.found or "voices" not in self.found:         # those do not change while it runs, and the first time they take seconds
                self.show()
                self.found.update(together(ears=lambda: {n: heard_by(n) for n, _, _ in EARS if n != "off"}, voices=speech.names))
            self.settle()
            self.show()
        finally:
            self.looks.release()

    def settle(self):
        """He signed in after the health check: that line of it is right now. The others stay as they were found, until the next check."""
        h, names = self.health, {f"Signed in to {accounts.NAMES[who]}" for who in accounts.NAMES if self.found.get(who) == "in"}
        if any(c["name"] in names and not c["ok"] for c in h.get("checks", [])):
            checks = [{**{k: v for k, v in c.items() if k != "do"}, "ok": True, "seen": "since the check", "fix": ""} if c["name"] in names and not c["ok"] else c for c in h["checks"]]
            ok = all(c["ok"] or not c["needed"] for c in checks)
            new = dict(h, ok=ok, checks=checks, report=report(ok, checks))
            if self.health is h:                # no other check has begun meanwhile
                self.health = new

    def rows(self, s):
        """Every brain he could have, as the page shows it."""
        f, out = self.found, []
        def usual(id, kind):
            # Without a model box, Try and Use must submit exactly what the row names.
            model = {r: s[r]["model"] if source(s[r]) == id else parts.MODELS[kind][i] for i, r in enumerate(("brain", "thinker"))}
            return dict(model=model, usual={r: parts.called(m) for r, m in model.items()})

        for who, sub in (("claude", "Checks your Claude subscription before use"), ("chatgpt", "Goes to OpenAI, on your plan")):
            if s["brain"]["use"] == who or s["thinker"]["use"] == who or f:
                how = f and f[who]
                conflict = welcome.override(who) if who == "claude" else ""
                fix = accounts.words(who, how)[0] if how in ("out", "key") else f"{accounts.PROGRAMS[who]} is not on this PC" if how == "missing" else ""
                out.append(dict(id=who, name=f"{accounts.NAMES[who]} plan", about=conflict or sub, **usual(who, who),
                                fix="Claude plan unavailable" if conflict else fix))
        for address, name in (f["places"] if f else {}).items():
            have, id, u = f[address], "at " + address, urlsplit(address)
            if have is None and id not in self.known and id not in (source(s["brain"]), source(s["thinker"])):
                continue                        # not there, and never was
            mine, key = self.model(s, id), server_key(address, s["brain"], s["thinker"], self.known.get(id, {}))
            shut = isinstance(have, configure.Locked) and (f"It does not accept the key in {key}" if parts.has(key) else f"No key in {key}" if key else "It wants a key: run install.cmd with -Brain local and -Key with the name of the Windows variable that holds it")
            shown = [m for m in have or [] if not m.startswith(OWN)] or have or sorted({m for m in mine.values() if m})
            at = {r: next((m for m in shown if had in (m, copy_of(m), m + ":latest")), (shown or [""])[0]) for r, had in mine.items()}
            out.append(dict(id=id, name=name or (f"Model server on port {(re.findall(r':([0-9]+)$', u.netloc) or [80])[0]}" if parts.at_home(dict(address=address)) else u.hostname), about=("Stays on this PC" + ", unless that program passes it on" * (not name) if parts.at_home(dict(address=address)) else "Goes to another PC of yours" if parts.near(address) else f"Goes to {u.hostname}, on the internet") + ". Models with cloud in their name run at Ollama" * any(parts.cloud(dict(use="local", model=m)) for m in shown), models=shown, model=at,
                            fix=shut or ("" if have else "Not running" if have is None else "Has no model yet")))
        available = {r: providers(s, r) for r in ("brain", "thinker")}
        for id, m in (available["brain"] | available["thinker"]).items():
            key = m["key"]
            # Only the built-in Anthropic key relies on the usual models.
            # A custom variable needs a text box even without a model list.
            types = m["maker"] == "openai" or key.upper() != "ANTHROPIC_API_KEY"
            there = parts.has(key)
            if there or m.get("model"):          # the others are named in one line below, see `keys`
                name = configure.display_name(m) or key
                out.append(dict(id=id, roles=[r for r in available if id in available[r]], name=name, about=f"Goes to {parts.goes(m)}. Costs per use{', if that server passes it on' if parts.near(configure.asked_at(m)) else ''}. Key in {key}" + (id == ROUTED) * (". It gets pictures of your windows, too" if any(source(s[r]) == id and s[r].get("sees") for r in ("brain", "thinker")) else ". It gets no pictures of your windows, unless data/setup.toml says sees = true"), types=types,
                                models=self.lists.get((key, configure.asked_at(m)), []),
                                fix="" if there else f"No key in {key}", **(dict(model=self.model(s, id)) if types else usual(id, "anthropic"))))
        return out

    def served(self, s):
        """The speech servers as the page shows them, for the ears and for the voice: the one in the setup, those he typed, and what was found on this PC."""
        out = {}
        for what, lists in (("ears", "hears"), ("voice", "says")):
            named = [a for a in (s[what].get("address"), *self.at[what]) if a and parts.web(a)]        # one that is not in use may be half written
            out[what], here = [], [a.replace("//localhost:", "//127.0.0.1:") for a in named]
            for at in dict.fromkeys(named + [a for a in (*SPEECH, *self.near) if a not in here and (self.offers.get(" " + a) or {}).get(what)]):
                mine, key = s[what] if s[what].get("address") == at else {}, speech_key(s[what], at)
                has = self.offers.get(f"{key} {at}", {})
                fix = "Not running" if has is None else "" if (has or {}).get(what) is not False else "It runs without a model that hears" if what == "ears" else "It runs without a voice"
                out[what].append(dict(id="at " + at, name=f"Speech server {nearby.name(at)}", about="Stays on this PC" if parts.at_home(dict(address=at)) else "Your voice goes to that PC, and what it writes down counts as your words, also a yes" if what == "ears" else "What it says goes to that PC",
                                      away=not parts.at_home(dict(address=at)), on=bool(mine) and (s["ears"]["use"] == "server" if what == "ears" else s["voice"]["use"] == "local" and s["voice"].get("engine") == "server"),
                                      key=key, fix=nearby.problem(at, key) or fix, models=(has or {}).get(lists, []), one=(has or {}).get(what) is True and not has[lists], model=mine.get("model", ""), **(dict(voices=(has or {}).get("voices", []), speaker=mine.get("speaker", "")) if what == "voice" else {})))
        return out

    def model(self, s, id):
        """Which model of this source plans and which one thinks, or did last."""
        other = next((s[r]["model"] for r in ("brain", "thinker") if source(s[r]) == id), self.known.get(id, {}).get("model", ""))
        selected = {}
        for role in ("brain", "thinker"):
            last = self.known.get(f"effort {role} {id}", {}).get("model") if id.startswith("at ") else None
            selected[role] = s[role]["model"] if source(s[role]) == id else last if isinstance(last, str) and last else other
        return selected

    def show(self, **more):
        wrong = ""
        try:
            parts.read()                        # as it is now. What runs may be from before the mistake
        except parts.Wrong as e:
            wrong = str(e)
        s, file, f = parts.shown(), self.said(), self.found or {}
        have = f.get("ears") or {}
        others, bad = {}, []
        for place in extras.PLACES:
            for folder in sorted(place.glob("*/addon.toml")):
                try:
                    others.setdefault(folder.parent.name, extras.manifest(folder.parent))
                except extras.Bad as e:
                    bad.append(str(e))
        on, claude = parts.addons(ADDONS, s), "claude" in (s["brain"]["use"], s["thinker"]["use"])
        failed = self.server.session.host.failed if self.server.session else {}
        news, seals = {}, {}                    # what changed since he switched it on, and what exactly he is being shown
        for n in others:
            try:
                now = extras.prints(extras.find(n))
                news[n], seals[n] = extras.changed(self.server.data, n, now) if n in s["addons"].get("extra", []) else "", seal(now)
            except extras.Bad as e:
                news[n], seals[n] = str(e), ""
            runs = self.server.session and getattr(self.server.session.host, "addons", {}).get(n)
            if isinstance(runs, extras.Extra) and not runs.still() and not news[n]:         # it ends as soon as this is seen, and does not begin again by itself when the old files are back
                news[n] = "its files changed while it was on"
        rows = self.rows(s)
        self.server.push(t="choices", wrong=wrong, looking=self.found is None, told=configure.display_routes(s), leaves=parts.leaves(s), doing=self.doing, tried=self.tried,
                         brains=rows, brain=source(s["brain"]), thinker=source(s["thinker"]) if file.get("thinker", {}).get("use") else "same",
                         absent=[SERVERS[a] for a in SERVERS if f and f[a] is None and not any(r["id"] == "at " + a for r in rows)],
                         live=accounts.words("chatgpt", f["chatgpt"])[0] if f.get("chatgpt") in ("out", "key", "missing") else "",
                         keys=[k for k in KEYS if not parts.has(k)], gets=[w for w in accounts.NAMES if f.get(w) == "missing" and accounts.getter(w)], health=self.health, card=f.get("card"), speech=self.served(s), engine=s["voice"].get("engine", ""), voice=s["voice"]["use"], name=s["voice"].get("name", ""), voices=f.get("voices") or [], ears=s["ears"]["use"],
                         hears=[dict(id=n, name=name, about=about, fix="" if (parts.has(scribe.KEY) if n == "elevenlabs" else have.get(n, True)) else f"Put your key in the Windows variable {scribe.KEY}" if n == "elevenlabs" else "Not on this PC", size="" if n in ("elevenlabs", "off") else configure.WEIGHT[model_for(n)]) for n, name, about in EARS],
                         addons=[dict(id=n, name=part(n)[0], about=part(n)[1], on=n in on, fix="Needs a Claude plan" if n == "workers" and n not in on and not claude else "Name one in data/setup.toml, then start again" if n == "servers" and not s.get("servers") else failed.get(n, "") if n in on else "") for n in ADDONS] +
                                [self.other(n, m, file, n in s["addons"].get("extra", []), news[n], failed.get(n, ""), seals[n]) for n, m in others.items()],
                         bad=bad, **more)

    def other(self, name, m, file, on, news, failed, seal):
        """An add-on that somebody else wrote, as the page shows it. All its texts are its author's, so each is one line that can be read."""
        fields, wrong = self.options(name, m, file)
        needs, wants = lacks(m)
        steps = [options.line(x, 600) for x in recipe.lines(m, self.now(name, m, file)[1])] if recipe.is_one(m) else []        # one in words: the user reads all of it before switching it on
        return dict(id=name, name=name.replace("_", " ").capitalize(), about=options.line(m["about"], 500), on=on and not news, changed=bool(on and news), by=options.line(m["author"], 80), version=options.line(m["version"], 20), shipped=extras.find(name).parent == extras.PLACES[0],
                    says=says(m), steps=steps, may=extras.may(m), all="programs" in m["may"], options=fields, wrong=wrong if not failed else "", needs=needs, wants=wants, either=sum(bool({"key", "address"} & set(r)) for r in (m.get("sites") or {}).values()) > 1, seal=seal,
                    fix="" if not on else f"It is off now: {news}. If you know why, read what it may do and switch it on again" if news else f"It could not start, so it does nothing: {failed}" if failed else "")

    def options(self, name, m, file):
        """What the user can set for this add-on: (a field for each, what is wrong with what was set)."""
        m, now, wrong = self.now(name, m, file)
        return [options.field(k, m["options"][k], v) for k, v in now.items()], wrong

    def now(self, name, m, file):
        """Its addon.toml, what each option is, and what is wrong with them: in the one that runs, or else what the file says for when it is switched on."""
        runs = self.server.session and getattr(self.server.session.host, "addons", {}).get(name)
        if isinstance(runs, extras.Extra):      # as it was loaded, also when its files say something else by now
            return runs.about, dict(runs.options), ""
        said, has = file.get("options", {}).get(name) or {}, m.get("options", {})
        try:
            return m, dict(extras.settled(m, said)), ""
        except extras.Bad as e:                 # the ones that can be, and the others as the add-on brought them
            out = {}
            for k in has:
                try:
                    out[k] = options.chosen(name, {k: has[k]}, {k: said[k]} if k in said else {})[k]
                except options.Off:
                    out[k] = has[k]["is"]
            return m, out, str(e)

    def to_options(self, id, given):
        """What the user has set in an add-on somebody else wrote. If it is on it is started anew with that, and if it does not start, the one before goes on. This never switches one on."""
        if id in ADDONS or not isinstance(given, dict):
            raise No("There is no such choice.")
        original = configure.setup_snapshot()
        said, folder = self.said(), extras.find(id)
        m, on = extras.manifest(folder), id in said.get("addons", {}).get("extra", [])
        if on and (news := extras.changed(self.server.data, id, extras.prints(folder))):
            raise No(f"{news}. Read what it may do and switch it on again first")
        m, now, _ = self.now(id, m, said)
        has, was = m.get("options", {}), said.get("options", {}).get(id) or {}
        for k, v in given.items():
            if k not in has:
                raise No(f"{id} has nothing called {str(k)[:40]}")
            try:
                now[k] = options.typed(has[k], v)
            except options.Off as e:
                raise No(str(e), k)
        new = {k: options.plain(v) if isinstance(v, tuple) else v for k, v in now.items() if k in was or options.plain(v) != options.plain(has[k]["is"])}         # what the user never touched stays the author's to change
        options.chosen(id, has, new)            # the same look as at a start
        said["options"] = {n: v for n, v in {**said.get("options", {}), id: new}.items() if v}
        runs = on and self.server.session
        if runs:
            self.server.session.host.failed.pop(id, None)       # so that it is tried again, also when it did not start before
        self.put(said, (id,) if runs else (), original=original)
        return dict(kept="Saved" if on else "Saved. It counts once you switch this on")

    def provider(self, role, id, said):
        """Resolve the row again before using a key. Never fall back to an old file or to choices.json."""
        if said is None:
            raise No("Check data/setup.toml before trying a key.")
        setup = parts.read(said=said)
        m = providers(setup, role).get(id)
        if not m:
            raise No("There is no such choice. If you changed setup, start TerpPilot again.")
        # A row may come from the other role. Selecting its provider is not
        # permission to send this role's pictures.
        if parts.theirs(m) and source(setup[role]) != id:
            return dict(m, sees=False)
        return m

    def list(self, role, id):
        """The models behind a key, when he is about to choose one. This costs nothing."""
        m = self.provider(role, id, raw())
        key, at, at_hand = m["key"], configure.asked_at(m), m.get("model", parts.ROUTE) != parts.ROUTE       # at_hand: he named another one in setup.toml
        if m["maker"] == "openai" and not configure.unlocked(at) and parts.has(key) and (key, at) not in self.lists:
            self.lists[key, at] = [m for m in sorted(models(at, key, 10) or []) if id != ROUTED or m == parts.ROUTE or at_hand]
            self.show()

    def sample(self, name):
        """How one of Windows' voices sounds. The page plays it."""
        if silent.on:
            return
        self.server.push(t="sample", wav=base64.b64encode(speech.Engine(name).wav(SOUNDS)).decode())

    # ---- what is missing ----------------------------------------------------
    def check(self):
        """The same health check as in a terminal, in a program of its own: it only looks. What it found stays until the next one."""
        with self.asking:
            if self.checking:
                return
            self.checking = p = tied(subprocess.Popen([python(), str(parts.HERE / "doctor.py"), "--json"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", creationflags=0x08000000))
        before, self.health = self.health, dict(busy=True)
        self.show()
        late = threading.Timer(900, end, (p,))          # it gives up by itself long before that
        late.start()
        try:
            got = json.loads(p.communicate()[0])
            self.health = dict(ok=got["ok"], at=time.time(), report=report(got["ok"], got["checks"]), checks=[dict(c, **({"do": to} if (to := remedy(c)) else {})) for c in got["checks"]])
        except (ValueError, KeyError, TypeError):
            self.health = before if self.halted is p else dict(wrong="The check did not get to its end. Try it once more.")
        finally:
            late.cancel()
            self.checking = None
        self.show()

    def names(self):
        """The variables a key can be in: those of the known services, and those his setup names."""
        s = parts.shown()
        return {*KEYS, scribe.KEY, *(m["key"] for m in (s["brain"], s["thinker"]) if m["use"] == "api" or m["use"] == "local" and m.get("key"))}

    def new_keys(self):
        """A key that he has just put into Windows' variables, or corrected there, so that he need not start again. Gives whether there is one. Its value stays where all variables of this program are."""
        came, s = False, parts.shown()
        for k in self.names():
            if k == "ANTHROPIC_API_KEY" and not os.environ.get(k) and all(m.get("key") != k for m in (s["brain"], s["thinker"])):
                now = parts.looked_up(k)        # shown on the page, and taken over once he uses it: Claude Code would take it before his plan
            else:
                now = parts.key(k, fresh=k not in self.alone)
            if now and now != self.had.get(k):
                self.had[k], came = now, True
                self.lists = {at: have for at, have in self.lists.items() if at[0] != k}
        return came

    def open(self, id):
        """The place where he can put it right himself: a page of Windows or of the maker. Then it is looked whether he did, so that the page shows it."""
        if id == "folder":
            return os.startfile(parts.HERE.parent)
        if id == "keys":
            self.new_keys() and self.show()     # so that only one that comes from now on counts
            parts.variables()
        elif id in PLACES:
            native.launch(PLACES[id])
        there = self.new_keys if id == "keys" else (lambda: accounts.program(id)) if id in accounts.NAMES else None
        if not there:
            return
        watching, self.watched[id] = time.time() < self.watched.get(id, 0), time.time() + 900
        while not watching and time.time() < self.watched[id] and not self.server.closed.wait(2):
            if there():
                self.watched.pop(id)
                return self.look(id in accounts.NAMES)          # that one also waits for a look that has begun before it was there

    def fetch(self, what, id):
        """A speech model that the installer had no reason to bring, because he had chosen otherwise there. Only after a click on a button that says how big it is."""
        use = parts.shown()["ears"]["use"] if what == "voice" else id
        name = model_for(use)
        if what not in ("voice", "ears") or not name:
            raise No("There is no such choice.")
        size, said = configure.WEIGHT[name], []
        env = {k: v for k, v in os.environ.items() if k != "HF_HUB_OFFLINE"} | parts.way_out() | dict(HF_HUB_DISABLE_SYMLINKS_WARNING="1", HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_PROGRESS_BARS="1")
        self.say(f"Downloading {size}")
        p = tied(subprocess.Popen([python(), "-P", "-c", FETCH, name], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", creationflags=0x08000000))

        def read():
            for x in p.stdout:
                if not x.startswith("MB "):
                    said.append(x.strip())
                elif (mb := x[3:].strip()) not in ("", "0"):
                    self.say(f"Downloading, {mb} MB of {size}")
        t = threading.Thread(target=read, daemon=True)
        t.start()
        try:
            if late := wait([t], 4 * 3600, self.halt):
                raise No("Stopped. What is here already is kept for the next time." if self.halt.is_set() else str(late))
            wrong = p.wait(20)
        finally:
            end(p)
        if wrong:
            why_ = next((x for x in reversed(said) if x), "")
            raise No(f"The download did not work: {why_[:160]}. Check the internet connection and the free space, then press it again. It goes on where it stopped")
        if self.found:
            self.found["ears"] = {**(self.found.get("ears") or {}), **{n: heard_by(n) for n, _, _ in EARS if n not in ("off", "elevenlabs")}}
        return "It is on this PC now. Click it to use it"

    # ---- changing ---------------------------------------------------------
    def table(self, role, id, model="", said=None):
        """The [brain] or [thinker] table for a row on the page. What he had set for it before is still right, except for another model."""
        kind, _, rest = id.partition(" ")
        if said is None:
            said = raw() if kind == "key" else self.said()
        current = (said or {}).get(role, {})
        effort = None
        if kind == "key":
            out = self.provider(role, id, said)
        elif kind == "at" and current.get("use") == "local" and source(parts.mind(dict(current), 0, parts.FILE)) == id:
            out = dict(current)                 # edits in setup.toml take precedence over the last visit to the page
            effort = current
        else:
            out = dict(self.known.get(id) or next((dict(t) for n, t in said.items() if n in ("brain", "thinker") and t.get("use") in parts.BRAINS and source(parts.mind(dict(t), 0, parts.FILE)) == id), {}))
            if not (kind == "at" and out.get("use") == "local" and out.get("address") == rest):
                out.pop("key", None)            # a server gets no key but the one that his setup had for that very address
            if kind == "at":
                # Planning and hard questions can share a server, even a model,
                # without sharing how long they should think. Old files only
                # have one row per server. Keep that row for the planner.
                effort = self.known.get(f"effort {role} {id}")
                if effort is None and (role != "brain" or f"effort thinker {id}" in self.known or id not in self.known):
                    out.pop("effort", None)
        # A new model or provider is not consent to send pictures.
        text_only = image_opt_out(said, role) or out.get("sees") is False
        if role == "thinker":                   # its own usual model for hard questions, and it may think
            out = {k: v for k, v in out.items() if (k, v) != ("effort", "none") and (k != "model" or kind == "at" or out.get("maker") == "openai")}
        if model and model != out.get("model") and not (kind == "at" and copy_of(model) == out.get("model")):
            if id == ROUTED and model != parts.ROUTE and out.get("model", parts.ROUTE) == parts.ROUTE:
                raise No(f"Here TrustedRouter is used as {parts.ROUTE}. Another of its models has to be named in data/setup.toml.")
            was_verified = parts.routed(dict(out, use="api"))
            out = {k: v for k, v in out.items() if k in ("address", "key", "maker", "context")} | dict(model=model)
            # An opt-in belongs only to that route. Never infer one when changing models.
            text_only = text_only or was_verified or parts.routed(dict(out, use="api"))
        if text_only:
            out["sees"] = False
        if kind in ("claude", "chatgpt"):
            return dict(out, use=kind)
        if kind == "at":
            if not out.get("model"):
                raise No("Choose a model first.")
            if effort is not None:
                out.pop("effort", None)
                if isinstance(effort.get("effort"), str) and effort.get("model") in (out["model"], copy_of(out["model"])):
                    out["effort"] = effort["effort"]
            return configure.selected_model(dict(dict(context=ROOM), **dict(out, use="local", address=rest)))
        if kind == "key":
            if not out.get("model") and out.get("maker") == "openai":
                raise No("Type which model to use first.")
            return configure.selected_model(dict(out, use="api"))
        raise No("There is no such choice.")

    def slipped(self, do, d):
        """A key in the box for a model or an address. It goes nowhere from here, not even back to the page: that is only told which box to clear."""
        lists = [v for v in (*self.lists.values(), *(self.found or {}).values()) if isinstance(v, list)] + [o.get(k) or [] for o in list(self.offers.values()) if o for k in ("hears", "says", "voices")]
        typed = [str(d.get("id") or "")] if do == "address" else [x for x in (str(d.get(k) or "") for k in ("model", "speaker")) if not any(x in v for v in lists)]          # what a server itself calls so is a name
        if any(keyed(x, do == "address") for x in typed):
            text = "That looks like an API key. It was not used and not kept, and the box is empty again. A key goes into a Windows variable such as OPENAI_API_KEY, never in here"
        elif do == "address" and d.get("what") in ("brain", "thinker") and configure.private_address(typed[0]):
            text = "Enter the model server's base address without a login, key, query or fragment."
        else:
            return False
        what, id = str(d.get("what")), "" if do == "address" else str(d.get("id") or "")
        self.tried[f"{what} {id}"] = wrong = dict(wrong=text)
        self.show(last=wrong, slip=dict(what=what, id=id))
        return True

    def change(self, do, d):
        what, id = str(d.get("what")), str(d.get("id") or "")
        self.tried.pop(f"{what} ", None)        # what was said about a key in the box for an address
        if self.slipped(do, d):
            return
        waited = False
        if what in ("voice", "ears") and do == "use":           # those are part of a call. The newest wish counts
            self.wish[what], s = d, self.server.session
            if waited := bool(s and s.state == "live"):
                self.show(note="Changes when this call ends", at=what)
            while self.server.session and self.server.session.state == "live" and self.wish[what] is d and not self.server.closed.is_set():
                time.sleep(.3)
            if self.wish[what] is not d:
                return
        if not self.one.acquire(blocking=waited):           # another voice and other ears, both chosen during the call: one after the other
            return self.show(note="One moment, the last change is still being made", at=what)
        more = {}
        mark, of = f"{what} {id}", [str(d.get(x) or "") for x in ("model", "speaker")]
        try:
            self.tried.pop(mark, None)
            self.halt = threading.Event()       # a stopped request keeps its own signal
            self.doing = dict(what=what, id=id, say="Trying it" if what in ("brain", "thinker") or id.startswith("at ") else "Getting it ready")
            self.show()
            if do == "address":
                return self.serve(what, id) if what in ("ears", "voice") else self.address(id)
            if do == "get":
                more = dict(note=self.fetch(what, id), at=what)
                return
            if id == "chatgpt" and self.found and self.found.get(id) == "unknown":        # Claude is checked in to_mind, even with a cached sign-in
                self.found[id] = accounts.state(id)
            if do == "set":
                if what != "addons":
                    raise No("There is no such choice.")
                self.tried[mark] = dict(self.to_options(id, d.get("options")), of=of)
                return
            got = getattr(self, "to_" + dict(brain="mind", thinker="mind", voice="voice", ears="ears", addons="addons")[what])(d, do == "try")
            if got:
                self.tried[mark] = dict(got, of=of)
                if what in ("brain", "thinker") and got.get("note"):
                    more = dict(note=got["note"], at=what)
        except Exception as e:
            self.tried[mark] = dict(wrong=why(e), of=of, field=getattr(e, "field", ""))
            s = self.server.session
            s and s.log("note", text=f"settings, {what}: {type(e).__name__}")   # the address and server error may contain a key
        finally:
            self.doing = None
            self.one.release()
            self.show(last=dict(last, id=id) if (last := self.tried.get(mark)) else {}, **more)

    def address(self, typed):
        """A model server on another PC. It is looked at, and then it is a row like the others."""
        address = base(typed)
        have = models(address, explicit=True)
        if have is None:
            raise No("Nothing answers at that address. Check that the server is running and the address and port are right.")
        if not self.found:
            self.look()
        with self.looks:                        # one that is still looking has no list yet, or would put its own over this one, without this address
            self.found["places"].setdefault(address, "")
            self.found[address] = have

    def serve(self, what, typed):
        """A speech server, by its address. What it can do shows when it is tried."""
        address = base(typed)
        key = speech_key(parts.shown()[what], address)
        if why := nearby.problem(address, key):
            raise No(why)
        halt = self.halt
        stopped(halt)
        has = nearby.offers(address, key, halt=halt)
        stopped(halt)
        if has is None:
            raise No(f"Nothing answers at {address}")
        self.offers[f"{key} {address}"], self.at[what] = has, [address, *(a for a in self.at[what] if a != address)]

    def tried_out(self, what, d, only_try):
        """[ears] or [voice] for his speech server, after it has done one real sentence. Gives (the table, what came of it)."""
        said = dict(self.said().get(what, {}))
        address = str(d["id"]).removeprefix("at ")
        if not parts.web(address):
            raise No("There is no such choice.")
        put = {k: "".join(c for c in str(d.get(k) or "") if c.isprintable()).strip()[:200] for k in ("model", "speaker")[:1 + (what == "voice")]}
        key = speech_key(said, address)
        table = {k: v for k, v in {**said, "address": address, "key": key, **put}.items() if v != ""}
        halt = self.halt
        stopped(halt)
        got = (hearing if what == "ears" else talking)(table, halt)
        stopped(halt)
        if wav := got.pop("wav", None):
            if only_try:
                self.server.push(t="sample", wav=base64.b64encode(wav).decode())
        self.offers[f"{key} {address}"] = self.offers.get(f"{key} {address}") or {}      # it runs, whatever was there when the page last looked
        if not only_try:
            self.tried[f"{what} at {address}"] = got
            self.say("Getting it ready")
        return table, got

    def claude_plan(self):
        """Check the proposed route. The current brain may intentionally use a paid key."""
        stopped(self.halt)
        if conflict := welcome.override("claude"):
            raise No(conflict)
        how = accounts.state("claude", plan=True)
        stopped(self.halt)
        if conflict := welcome.override("claude"):
            raise No(conflict)
        if self.found:
            self.found["claude"] = how
        if how == "key":
            raise No("Claude Code is using API billing. Sign in with your Claude subscription.")
        if how != "in":
            raise No("Could not verify your Claude subscription. Check the sign-in in Claude Code and try again.")

    def to_mind(self, d, only_try):
        role, id = d["what"], str(d.get("id"))
        original = configure.setup_snapshot()
        said = raw() if id.startswith("key ") else self.said()
        if said is None or not said and self.good:
            # A vanished setup must not select a built-in key or lose a refusal.
            raise No("Check data/setup.toml before trying a key.")
        if role == "thinker" and id == "same":
            if image_opt_out(said, role):
                said["thinker"] = dict(sees=False)
            else:
                said.pop("thinker", None)
            return self.put(said, original=original)
        m = self.table(role, id, str(d.get("model") or "").strip()[:200], said)
        detected = set()
        if m["use"] == "local" and not only_try:
            m = fitted(m, role == "brain", self.halt, detected)
        claude_plan = m["use"] == "claude"
        if claude_plan:
            self.claude_plan()
            m["plan_only"] = True              # the trial and every later launch must use the plan, even for a remembered CLI model
        stopped(self.halt)
        r = trial(role, parts.mind(dict(m), int(role == "thinker"), parts.FILE), self.halt)
        stopped(self.halt)
        if only_try:
            return r
        self.tried[f"{role} {id}"] = r           # what it said can be read while the rest starts
        self.say("Getting it ready" + ". The first time takes longest" * (m["use"] == "local"))
        if m["use"] == "api" and (raw() != said or source(m) != id):
            raise No("Your setup changed while I was trying that model. Choose it once more.")
        said[role] = m
        if role == "brain" and said.get("thinker"):
            said["thinker"] = configure.unseen(m, said["thinker"])
        self.put(said, original=original, claude_plan=claude_plan)
        if "vision" in detected and m.get("sees") is False:
            return dict(r, note=configure.vision_note(role))
        return r

    def to_voice(self, d, only_try):
        original = configure.setup_snapshot()
        remember = ...
        id, name, got = str(d.get("id")), str(d.get("name") or ""), None
        said = self.said()
        if id.startswith("at "):                # it is still this PC that listens and decides when to talk, so everything else is as with its own voice
            voice, got = self.tried_out("voice", d, only_try)
            if only_try:
                return got
            if voice.get("engine") != "server":
                remember = voice.get("engine")
            id, voice = "local", dict(voice, use="local", engine="server")
        else:
            voice = dict(said.get("voice", {}), use=id)
            if id == "local" and voice.get("engine") == "server":
                del voice["engine"]             # the address stays, so going back is one click
                if self.engine:
                    voice["engine"] = self.engine
        if name:
            voice["name"] = name
        said["voice"] = voice
        if id == "local" and said.get("ears", {}).get("use") == "off":
            said["ears"] = dict(said["ears"], use="auto")           # then it is all it has
        self.put(said, original=original)
        if remember is not ...:
            self.engine = remember
        return got

    def to_ears(self, d, only_try):
        original = configure.setup_snapshot()
        said, id, got = self.said(), str(d.get("id")), None
        ears = said.get("ears", {})
        if id.startswith("at "):
            ears, got = self.tried_out("ears", d, only_try)
            if only_try:
                return got
            id = "server"
        said["ears"] = dict(ears, use=id)
        self.put(said, original=original)
        return got

    def to_addons(self, d, _):
        original = configure.setup_snapshot()
        id, on, said = str(d.get("id")), d.get("on") is True, self.said()
        a = dict(said.get("addons", {}))
        if id in ADDONS:
            out = a.get("leave_out", []) + ([n for n in ADDONS if n not in a["use"] and n != "privacy"] if a.get("use") else [])       # that one is there unless he leaves it out himself
            a.pop("use", None)
            a["leave_out"] = [n for n in ADDONS if n in out and n != id or n == id and not on]
        else:
            if on:
                try:
                    folder = extras.find(id)
                except extras.Bad as e:
                    # The lookup failed before we could read the manifest. Don't echo a supplied path.
                    raise No("There is no add-on called that in addons or data/addons. Check its folder for addon.toml.") from e
                now = extras.prints(folder)
                extras.manifest(folder)
                if "seal" in d and d["seal"] != seal(now):
                    raise No(f"{id} changed while you were looking at it. Read again what it may do")
                extras.switch(self.server.data, id, now)
                if self.server.session:         # so that it is tried again, also when it did not start before
                    self.server.session.host.failed.pop(id, None)
            a["extra"] = [n for n in a.get("extra", []) if n != id] + [id] * on
        said["addons"] = {k: v for k, v in a.items() if v}
        self.put(said, original=original)

    def say(self, text):
        self.doing = dict(self.doing or {}, say=text)
        self.show()

    def tune(self, **new):
        """How fast and how loud it talks, in percent. None: as it is by itself. In force with the next sentence, also in the middle of a call, so nothing is built anew for it.
        Gives why it could not be written down, if so: then it holds until TerpPilot is closed."""
        free = self.one.acquire(timeout=3)      # a new part can be on trial for minutes
        try:
            now, why = parts.now()["voice"], ""
            change = lambda v: {**{k: x for k, x in v.items() if k not in new}, **{k: x for k, x in new.items() if x is not None}}
            try:
                original = configure.setup_snapshot()
                if not free:
                    raise pc.Trouble("another part is just being changed")
                said = self.said(repair=False)
                said["voice"] = change(said.get("voice", {}))
                parts.read(said=said)
                before = parts.FILE.read_text("utf-8-sig") if parts.FILE.is_file() else ""
                text = edited(before, said)
                keep = before and text.startswith(OURS) and not before.startswith(OURS)     # his own notes would be lost
                pc.keep(parts.FILE, text, before_replace=lambda: configure.prepare_replace(original, keep))
            except (OSError, parts.Wrong, pc.Trouble) as e:
                why = str(e)
            now.update(change({}))              # the same table stays: the voice that talks right now looks into it
            for k in new:
                if new[k] is None:
                    now.pop(k, None)
        finally:
            free and self.one.release()
        if self.server.session:
            self.server.session.introduce()
        return why

    def put(self, said, redo=(), *, original, claude_plan=False):
        """In force, now and at the next start."""
        if self.cold and not said.get("brain", {}).get("use"):
            raise No("Your setup file has a mistake, and perhaps everything ran on this PC. Choose a model under Planning first, or correct data/setup.toml.")
        if self.starts.locked():
            self.say("Takes over once TerpPilot has started")
        with self.starts:
            if claude_plan:        # Use starts a new process, possibly long after the trial
                self.claude_plan()
            stopped(self.halt)
            if configure.setup_snapshot() != original:
                raise No("Your setup changed while I was preparing this choice. Choose it once more.")
            self.replace(parts.read(said=said), said, redo, original=original)
        again, self.server.stuck = self.server.stuck, None
        if again:
            threading.Thread(target=again, daemon=True).start()

    def replace(self, new, said, redo=(), *, original=...):
        if original is ...:
            original = configure.setup_snapshot()
        old, was, server, held = parts.shown(), self.said(), self.server, parts.NOW
        s = server.session
        new = s.standin.keep(new, was, said) if s and s.standin else new
        swap, undo = refit(s, new, self.halt, redo) if s else (lambda: None, lambda: None)
        if self.halt.is_set():
            undo()
            raise No("Stopped. Nothing was changed.")
        if parts.NOW is not held:               # another brain took over or went back while this was built, see fallback.py
            undo()
            raise No("Your brain changed just now, so nothing was changed here. Choose it once more.")
        try:
            configure.check_setup(original)
            before = parts.FILE.read_text("utf-8-sig", errors="replace") if parts.FILE.is_file() else ""          # an editor may have saved it in another writing. That is a mistake like any other, and what he wrote is copied below
            damaged = raw() is None
            keep = before and (damaged or not before.startswith(OURS))
            # Keep a byte-for-byte copy of an invalid file. Do not parse it
            # again, or let a later preference change replace that backup.
            pc.keep(parts.FILE, edited(OURS if damaged else before, said), before_replace=lambda: configure.prepare_replace(original, keep))
            self.good = {t: dict(v) for t, v in said.items()}
        except (OSError, pc.Trouble) as e:
            undo()
            raise No(f"The choice could not be kept: {getattr(e, 'strerror', None) or e}")
        for t in (was.get("brain"), said.get("thinker"), said.get("brain")):
            if t and t.get("use"):
                self.known[source(parts.mind(dict(t), 0, parts.FILE))] = t
        # Keep only the last model and its effort per role and local server.
        # An omitted effort clears an older preference, an empty string is explicit.
        for setup in (was, said):
            for role in ("brain", "thinker"):
                row = setup.get(role, {})
                if row.get("use") == "local":
                    id = source(parts.mind(dict(row), 0, parts.FILE))
                    self.known[f"effort {role} {id}"] = {k: row[k] for k in ("model", "effort") if k in row}
        try:
            pc.keep(self.file, json.dumps(self.known, indent=1, ensure_ascii=False))
        except pc.Trouble:
            pass                                # only a convenience
        parts.NOW = new
        s and s.standin and s.standin.chosen(was, said)
        if s and s.active:
            self.say("Takes over when this request is done")
        swap()
        if s and old["voice"] != new["voice"]:
            server.push(t="ready", voices=VOICES, voice=new["voice"]["use"], learned=server.learned)

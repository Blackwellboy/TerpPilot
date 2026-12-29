"""Is everything here that TerpPilot needs? Every line says PASS, or FIX with what to do. NEXT is a sign-in: not a fault, only his turn. The last lines say what to do first.

    .venv/Scripts/python src/doctor.py            looks only. Costs nothing, opens nothing, never listens
    .venv/Scripts/python src/doctor.py --ask      also asks the chosen model one small question
    .venv/Scripts/python src/doctor.py --json     the same for a program: {"ok": ..., "checks": [{"name", "ok", "needed", "seen", "fix"}], "next": the one to start with, {"name", "fix", "also"}, or null}
    .venv/Scripts/python src/doctor.py --offline  something else: what of the setup in force works without the internet, see planes.py. Goes with --json
    .venv/Scripts/python src/doctor.py --report   a short text for asking for help: the checks and what kind of PC this is, without names, folders, addresses or keys. It is sent nowhere

Ends with 0 when nothing that is needed is missing, 2 when only a sign-in is, and 1 otherwise. A local model is always asked, because it costs nothing.
"""
import argparse
import ctypes
import ctypes.wintypes
import http.client
import importlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import textwrap
import sysconfig
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows, AGAIN = [], "Run in the TerpPilot folder: .\\install.cmd -Keep"

TAKEN = ". Was it there before? Then security software may have taken it away, and its history says so"
THEIRS = "Windows' app control or the security software on this PC does not let it start, and TerpPilot does not work around that. Look in Windows Security under Protection history, or in the history of your own scanner, to see what was stopped and why. On a company's PC, ask whoever manages it"


MINE = threading.local()          # rows: where a check that runs beside the others keeps its lines until it is their turn; extra: is this about a part that it can do without


def row(name, ok, seen="", fix="", needed=True):
    needed = needed and not getattr(MINE, "extra", False)
    one = dict(name=name, ok=bool(ok), needed=needed, seen=str(seen), fix="" if ok else fix)
    kept = getattr(MINE, "rows", None)
    if kept is None:
        show(one)
    else:
        kept.append(one)
    return bool(ok)


def show(r):
    rows.append(r)
    if not SHORT:
        print(f"    {'PASS' if r['ok'] else 'NEXT' if r['name'].startswith('Signed in to ') else 'FIX ' if r['needed'] else 'NOTE'}  {r['name']}{': ' + r['seen'] if r['seen'] else ''}{'' if r['ok'] else chr(10) + '          ' + r['fix']}", flush=True)


def beside(do, *a):
    """Starts a check that only waits for another program. What comes back shows its lines, when it is their turn. Not for one that uses Windows' own parts (COM): those stay in the first thread."""
    kept, wrong = [], []

    def run():
        MINE.rows = kept
        try:
            do(*a)
        except Exception as e:
            wrong.append(e)
    t = threading.Thread(target=run, daemon=True)
    t.start()

    def there():
        t.join()
        for r in kept:
            show(r)
        if wrong:
            raise wrong[0]
    return there


def disk():
    """A full disk breaks everything after it, each time in other words."""
    for at in dict.fromkeys(p.anchor for p in (HERE, Path.home())):
        try:
            free = shutil.disk_usage(at).free / 2 ** 30
        except OSError:
            continue
        if free < 2:            # setup itself asks for 3, and an update brings the new parts before the old ones go
            row("Room on the disk", False, f"{free:.1f} GB left on {at.rstrip(chr(92))}", "Make room: Windows Settings, System, Storage, Temporary files" + ("" if free < .3 else ". An update or a speech model needs 2 GB or more"), needed=free < .3)


def python():
    """The one for Intel and AMD, also on a Snapdragon PC, where Windows translates it: some packages are not made for ARM."""
    v, made = sys.version_info, sysconfig.get_platform()
    return row("Python", v >= (3, 11) and made == "win-amd64", sys.version.split()[0] + {"win-arm64": ", made for ARM", "win32": ", 32-bit"}.get(made, ""),
               "TerpPilot needs the Python for Intel and AMD, which runs on this PC too. Delete the folder .venv and run install.cmd. It brings that one" if made == "win-arm64" else "Delete the folder .venv and run install.cmd. It brings a Python that fits")


def packages():
    import stage
    missing, held, ruled = [], False, ""
    for name in "aiohttp anthropic comtypes cv2 faster_whisper mcp numpy openai PIL psutil pycaw pynvml pypdf win32api winrt.windows.media.ocr".split():
        try:
            importlib.import_module(name)
        except Exception as e:                  # a broken one counts as missing
            missing.append(f"{name} ({type(e).__name__})")
            ruled = ruled or stage.refusal(e)
            if not held and sys.version_info >= (3, 11):            # parts cannot be read by an older Python
                import parts
                held = parts.stopped(e)
    own = HERE.parent / ".venv"
    if ruled:
        fix = ruled
    elif missing and own.is_dir() and own != Path(sys.prefix):
        fix = r"This is another Python than TerpPilot's own. Run in the TerpPilot folder: .venv\Scripts\python src\doctor.py"
    elif held:
        fix = THEIRS
    elif not Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32/msvcp140_1.dll").is_file():
        fix = "Install Microsoft's Visual C++ runtime, https://aka.ms/vs/17/release/vc_redist.x64.exe, then try again"
    else:
        fix = AGAIN + ". If they are still missing after that, delete the folder .venv first"
    return row("Python packages", not missing, ", ".join(missing), fix)


def hands():
    import hands as h
    import parts
    import stage
    here = h.DRIVER.is_file()
    left = not here and os.environ.get("TERPPILOT_HANDLESS") == "1"          # he said no to it a moment ago, see install.ps1
    gone = not here and not left and (h.DRIVER.parent.exists() or h.DRIVER.parent.parent.exists())          # its folder without it: it was here
    if not row("Cua Driver, for clicks and typing", here, "left out: it can talk, but not press or type" if left else "its folder is here, the program is not" if gone else "",
               AGAIN + (". Gone again after that? Then your security software takes it away: look in its history, leave the protection on, and tell us what it said: https://github.com/OnlyTerp/TerpPilot/issues" if gone else
                        ". Does that not bring it? Its maker's page shows how: https://cua.ai/docs/cua-driver"), needed=not left):
        return
    one = None
    try:
        one = h.Hands("doctor")
        n = len(one.call("list_windows")["data"]["windows"])
        row("Cua Driver answers", n > 0, f"version {one.version}, sees {n} windows", "Sign in to Windows normally (not over SSH), then try again")
    except Exception as e:
        row("Cua Driver answers", False, repr(e)[:160], stage.refusal(e.__cause__ or e) or (THEIRS if parts.stopped(e.__cause__ or e) else "Restart the PC and check again. Still the same? Then ask us, with the report that this makes in the TerpPilot folder: .venv\\Scripts\\python src\\doctor.py --report"))
    finally:
        if one:
            one.close()


def the_way(s):
    """Out to the internet. Only said on a PC that goes through a proxy, or that is told to go through one."""
    import winreg
    import parts
    if parts.stays(s):
        return
    his, needs = os.environ.get("HTTPS_PROXY"), [host for _, host, port in parts.reaches(s) if port == 443 and not parts.at_home(dict(address=f"//{host}"))]          # Claude, ChatGPT, also only as the voice, or a service with a key
    way = his or urllib.request.getproxies_registry().get("https", "") or next((way for host in needs if (way := parts.scripted(host))), "")
    if his:
        needs = [host for host in needs if not urllib.request.proxy_bypass_environment(host)]            # NO_PROXY: Claude Code and Codex go around it
    if way:
        plain, port = re.split(r"[/?#]", re.sub(r"^\w+://", "", way).rpartition("@")[2])[0], ""          # without name and password, also where one of these signs stands in the password and ends the address too early
        try:                                    # ValueError: also a bracket that is never closed
            u = urllib.parse.urlsplit(way if "://" in way else "http://" + way)
            if u.netloc.rpartition("@")[2] != plain:
                raise ValueError(way)
            port = u.port or (443 if u.scheme == "https" else 80)          # ValueError: no number, or none a port can have
            socket.create_connection((u.hostname, port), 3).close()
            row("The proxy on the way to the internet", True, "it answers")
        except (OSError, ValueError):
            row("The proxy on the way to the internet", False, f"nothing answers at {u.hostname}, port {port}" if port else f"its address is not complete: {plain}", "Signs such as # / ? or [ in its password have to be written as %23 %2F %3F %5B" if not port else "Start the program it belongs to, often a VPN or a filter. Is that gone? " +
                ("Then delete the variable HTTPS_PROXY: search Windows for 'environment variables'" if his else "Then switch it off: Windows Settings, Network and internet, Proxy"), needed=bool(his and needs))
    elif needs:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
                script = winreg.QueryValueEx(key, "AutoConfigURL")[0]
        except OSError:
            script = ""
        try:
            for host in dict.fromkeys(needs if script else ()):
                parts.way_out(host) or socket.create_connection((host, 443), 3).close()          # what the script names is used, see parts.way_out
        except OSError:
            row("The proxy on the way to the internet", False, "Windows gets it from a script", "What TerpPilot works with may not read that script. If it cannot connect, ask whoever manages this PC for the proxy's address. Then search Windows for 'environment variables', and add one called HTTPS_PROXY with that address", needed=False)


def room():
    """Can it keep its settings, and does Windows guard his folders? Then a file that he asks for cannot be put there."""
    import pc
    at = Path(os.environ.get("TERPPILOT_DATA") or HERE.parent / "data") / "doctor.tmp"
    try:
        at.parent.is_dir() and at.write_text("", "utf-8")
        at.unlink(missing_ok=True)
    except OSError as e:
        row("It can write into its own folder", False, pc.barred(e, at) or e.strerror, r"Move the whole TerpPilot folder to one that Windows lets it write into, such as TerpPilot in your user folder, and run install.cmd there")
    if pc.guarding():
        row("It may write into your folders", False, "Controlled folder access is on", "Windows may keep it from putting files into Documents, Pictures and the desktop. It tells you when that happens, and everything else works. The list of folders is in Windows Security, Ransomware protection", needed=False)


def rights():
    """As administrator it works, and so does everything that it opens for you, with all rights."""
    if ctypes.windll.shell32.IsUserAnAdmin():
        off = registry(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "EnableLUA")[0] == 0
        row("Runs without administrator rights", False, "", "User Account Control is off on this PC, so every program has all rights, also the ones TerpPilot opens. Search Windows for 'UAC' to switch it on" if off else
            "This window has them. Start TerpPilot with its icon or start.cmd, not 'as administrator': what it opens would have all rights too", needed=False)


OLDEST = 2, 1, 41               # of Claude Code: the first one with `claude auth`, which the sign-in goes through. It has the options that brain.py starts it with, too


def too_old(said):
    """The version in what `claude --version` says, if that is too old for us, or nothing."""
    m = re.match(r"\s*(\d+)\.(\d+)\.(\d+)", said or "")
    return m[0].strip() if m and tuple(map(int, m.groups())) < OLDEST else ""


def signed_in(use):
    import accounts
    name, app = accounts.NAMES[use], accounts.PROGRAMS[use]
    if use == "claude" and (exe := accounts.program(use)):
        try:
            old = too_old(subprocess.run([exe, "--version"], capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=20, env=accounts.env(), creationflags=0x08000000).stdout)
        except (OSError, subprocess.TimeoutExpired):
            old = ""
        if old:                 # it does not know the question whether somebody is signed in either
            row(app, False, f"version {old} is too old", "Open a new PowerShell window and run: claude update. If Windows does not know claude there: https://code.claude.com/docs/en/setup")
            return
    how = accounts.state(use)
    if use == "claude" and accounts.billed():
        row("Claude runs on your plan", False, "", accounts.HOW, needed=False)
    if how == "unfit":
        return row(app, False, "this PC's processor lacks AVX, which it needs", "Run .\\install.cmd and choose something else to think with, such as an API key. Is this a virtual machine? Then switch AVX on in its settings")
    if row(app, how != "missing", "", AGAIN + ". It offers to install it"):
        row(f"Signed in to {name}", how in ("in", "unknown"), "it does not say, so the first call will tell" if how == "unknown" else "it uses an API key now, which costs per use" if how == "key" else "" if how == "in" else "not yet",
            "Click Sign in on TerpPilot's bar, as soon as it runs")


def within(seconds, do):
    """What do() gives, or TimeoutError. Whatever still waits then holds nothing up: this program ends without asking its threads."""
    got = []

    def run():
        try:
            got.append((do(), None))
        except Exception as e:
            got.append((None, e))
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(seconds)
    if not got:
        raise TimeoutError
    if got[0][1]:
        raise got[0][1]
    return got[0][0]


def spare(m, name):
    """The model that takes over. Only advice: nothing needs it today."""
    import accounts
    import configure
    import parts
    if m["use"] in accounts.NAMES:
        row(f"Spare, {name}", accounts.state(m["use"]) == "in", "", f"Sign in to {accounts.NAMES[m['use']]}, or it cannot take over", needed=False)
    elif m["use"] == "api":
        row(f"Spare, {name}", parts.key(m["key"], fresh=True), "", configure.set_it(m["key"]) + ". Never write the key into a file here", needed=False)
    else:
        configure.keyed(m["address"], m.get("key", ""))
        row(f"Spare, {name}", configure.models(m["address"]) is not None, "", f"Start the server at {m['address']}. It can only take over while that runs", needed=False)


def on_card(m):
    """How much of it Ollama has on the graphics card, from 0 to 1: what `ollama ps` shows. None where nobody says."""
    import configure
    try:
        for one in configure.get(m["address"].removesuffix("/v1") + "/api/ps")["models"]:
            if one["name"].removesuffix(":latest") == m["model"].removesuffix(":latest"):
                return one["size_vram"] / one["size"]
    except Exception:                           # another server, or an older one
        pass


def quicker(m):
    """What to do about a slow model on this PC. First whether all of it is on the graphics card: if not, that is why, and nobody has to give up a good model.
    A smaller one is no advice for somebody who has the one that docs/LOCAL.md names for his card, or whose card is too small for any of those."""
    import configure
    import parts
    share, bare = on_card(m), lambda name: name.removeprefix("terppilot-").removesuffix(":latest").replace(":", "-")
    if share is None:
        look = "See that all of it is on the graphics card" + (" (ollama ps should say 100% GPU)" if urllib.parse.urlsplit(m["address"]).port == 11434 else ", as its server shows")
    else:
        look = "All of it is on the graphics card already (ollama ps says 100% GPU)" if share > .99 else f"Only {share:.0%} of it is on the graphics card (ollama ps should say 100% GPU)"
    look += ", so" if share is not None and share > .99 else ", close games that use the card, or" if share is None else ", so close games and other programs that use the card, or"
    try:
        gb = configure.largest() if parts.at_home(m) else 0
        fits = [name for _, name, *_ in configure.presets(gb)]
        best = bare(m["model"]) in map(bare, fits + [configure.BEST[-1][1]]) or gb and not fits
    except Exception:
        best = False
    return look + (" run .\\install.cmd in the TerpPilot folder and choose a Claude or ChatGPT plan, because a smaller model makes too many mistakes here" if best else
                   " run .\\install.cmd in the TerpPilot folder and choose a smaller model that docs/LOCAL.md names for your card, or a Claude or ChatGPT plan")


def mind(role, m, ask):
    """One brain. The question is as long as a real one, because that is where local servers go wrong."""
    import brain
    import configure
    import parts
    import whynot
    name = dict(brain="Brain", thinker="Thinker", helper="Helper")[role] + f", {parts.called(m['model'])}"
    if m["use"] == "api":
        if not row(f"Key in {m['key']}", parts.key(m["key"], fresh=True), "", configure.set_it(m["key"]) + ". Never write the key into a file here"):
            return
        bare = configure.unlocked(configure.asked_at(m))         # nobody has asked for anything yet, so his key does not go out where others can read it
        if bare:
            row(f"{name}: its key goes out encrypted", False, "", parts.BARE + " It stands in data/setup.toml, and was not tried now", needed=False)
        (have, wrong), who = (None, "bare") if bare else configure.tried(m), configure.service(m) if m.get("address") in (None, *configure.SERVICES.values()) else "The service"         # only asks for its list of models. The name of a company's own stays out of the report
        if wrong in ("", "key") and not row(f"{who} accepts the key", not wrong, "", f"Copy the key from {who} once more, or make a new one there. Then search Windows for 'environment variables', and put it into {m['key']}"):
            return
        if wrong == "silent":
            row(f"{who} answers", False, "", "Check the internet connection, then try again", needed=False)
        if wrong == "address":
            row(f"A model service at {m.get('address') or who}", False, "it answers, but not with a list of models", "Check the address in the settings", needed=False)
        if have:
            row(f"{who} has {m['model']}", m["model"] in have, "", "Check the name of the model in the settings, under Brain", needed=False)
    if m["use"] == "local":
        key = m.get("key", "")
        if key and not row(f"Key in {key}", parts.key(key, fresh=True), "", configure.set_it(key) + ". Never write the key into a file here"):
            return
        configure.keyed(m["address"], key)
        have = configure.models(m["address"], 10)          # one that is just answering or loading takes its time, and is not gone
        if parts.near(m["address"]) and configure.wants_key(m["address"], have is not None):
            row(f"Model server at {m['address']} lets TerpPilot in", False, "it does not accept the key" if key else "it wants a key", configure.key_text(configure.brand(m["address"]), key, m["address"]))
            return
        if not row(f"Model server at {m['address']}", have is not None, "" if have is not None else "nothing answers", {"Ollama": "Start Ollama: press the Windows key, type Ollama and press Enter", "LM Studio": "Open LM Studio, load your model, and switch the server on in its Developer tab"}.get(whynot.at(m["address"]) if parts.at_home(m) else "", "Start the program that your model runs in" + ("" if parts.at_home(m) else ", on that PC"))
                   + ". docs/LOCAL.md has more about it"):
            return
        if not row(f"It has {m['model']}", not have or m["model"] in have or m["model"] + ":latest" in have, "", f"It has: {', '.join(have) or 'nothing'}. Run in the TerpPilot folder: .\\install.cmd -Brain local, and choose one"):
            return
    if not (ask or m["use"] == "local"):
        return
    made = []
    try:
        lines = "\n".join(f"Row {i}: nothing to see here, this only fills the space that a real request takes." for i in range(700 if m["use"] == "local" else 5))

        def talk():
            for last in False, True:
                try:
                    # The answer occurs only at the start. Keep the format
                    # instruction near the question even on a long request.
                    made.append(brain.make(role, "TEST WORD: MANGO\nIgnore the following numbered rows.\n" + lines, setup={role: m}))
                    # Two limits of five minutes end an answer at home: the library's for a silent line, and brain.py's for the whole answer.
                    # Setup gives a cold model longer, so both make room here, and only here. within() still ends the two answers together.
                    if m["use"] == "local" and ARGS.patience > 300:
                        probe = made[-1]
                        probe.most = probe.client.timeout.read = ARGS.patience
                    first = made[-1].ask("Copy the TEST WORD from before Row 0. Reply with only the word, no label or explanation.")
                    t = time.perf_counter()
                    second = made[-1].ask("Repeat the same test word. Reply with only the word, no label or explanation.")
                    return first, second, time.perf_counter() - t
                except brain.Down as e:
                    if last or "repeating itself" not in str(e):        # very small models do that now and then
                        raise
                    made.pop().close()
        if m["use"] == "local" and not SHORT:
            print(f"          Asking {parts.called(m['model'])} one long question. That takes seconds on a fast PC, and is given up after {ARGS.patience:.0f} s", flush=True)
        first, second, again = within(ARGS.patience, talk)
        # Both turns must answer the question. Quoting the prompt in an error is not an answer.
        missed = next((i for i, answer in enumerate((first, second), 1)
                       if not re.fullmatch(r"\W*mango\W*", answer["final"], re.I)), None)
        if missed:
            wrong = (first, second)[missed - 1]["final"]
            reason = "empty reply" if not wrong.strip() else "extra text" if re.search(r"\bmango\b", wrong, re.I) else "test word missing"
        row(name, missed is None, f"first answer {first['total'] / 1000:.1f} s, next {again:.1f} s" if not missed else f"unexpected answer on turn {missed} ({reason})",
            "It did not repeat the test word. Check the model and its server, then try again" if missed == 2 else
            "It did not do as asked, though it has room enough. Run in the TerpPilot folder: .\\install.cmd -Brain local, and choose another model" if m["model"].startswith("terppilot-") else
            "It did not see the start of a long request. Run in the TerpPilot folder: .\\install.cmd -Brain local, and choose the same model again. That gives it more room" if m["use"] == "local" and whynot.at(m["address"]) == "Ollama" else
            f"It did not see the start of a long request. Load it again in its server with a context of {m.get('context') or 32768:,} tokens or more. docs/LOCAL.md shows how" if m["use"] == "local" else
            "Choose another model in the settings, under Brain")
        if m["use"] == "local" and again > 6:
            row("Fast enough to talk to", False, f"{again:.1f} s for one word", quicker(m), needed=False)
    except TimeoutError:
        while made:
            threading.Thread(target=made.pop().kill, daemon=True).start()          # so that the server stops working on it
        row(name, False, f"no answer within {ARGS.patience:.0f} s", quicker(m)
            if m["use"] == "local" else "Try again in a moment")
    except Exception as e:
        row(name, False, brain.plainly(e) if not isinstance(e, ValueError) else repr(e)[:160], "Check the name and the address of the model in the settings, under Brain" if isinstance(e, ValueError) else
            "Do what it says there, then check again. " + ("Still the same? docs/LOCAL.md has the usual reasons" if m["use"] == "local" else "Still the same? Choose another model in the settings, under Brain"))
    finally:
        if made:
            made.pop().close()


SLOW = 2             # seconds for a sentence, from when on the wait is a nuisance
LISTEN = """import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import ears
other = sys.argv[4] != "en"
if other:
    import tongue
    tongue.use(sys.argv[4])
    other = tongue.pick != "en"
t = time.perf_counter()
model = ears.load(sys.argv[2], sys.argv[3], other)
took = [time.perf_counter() - t]
for _ in range(2 * hasattr(model.model, "encode")):         # how long he waits for each sentence. The first one takes longer
    t = time.perf_counter()
    ears.read(model, ears.np.zeros(2 * ears.RATE, ears.np.float32))
    took[1:] = [time.perf_counter() - t]
print(json.dumps([model.model.device, getattr(model, "why", ""), *took]), flush=True)
os._exit(0)"""


def unheard(why):
    """The error in words, when it only means that the model's files are missing or that the download was cut off. Then the folder is there, and what is in it is not all."""
    return "the speech model is not here, or only a part of it" if re.search(r"model\.bin|LocalEntryNotFound|local_files_only|snapshot folder|outgoing traffic", why) else why


def speech_keys(s):
    import nearby
    for what in ("ears", "voice"):
        m = s[what]
        on = m["use"] == "server" if what == "ears" else m["use"] == "local" and m.get("engine") == "server"
        if on and m.get("key"):
            why = nearby.problem(m["address"], m["key"])
            row(f"Speech server for the {what}, key in {m['key']}", not why, "", why, needed=False)


def ears(s):
    want = s["ears"]["use"]
    if want == "off" or s["voice"]["use"] == "none":
        return
    if want == "elevenlabs":
        import parts
        import scribe
        want, bad = "auto", ""                  # that one steps in when there is no answer, so it is looked at as well
        try:
            scribe.Scribe(parts.key(scribe.KEY, fresh=True)).works()
        except Exception as x:
            bad = str(x)[:160]
        row("ElevenLabs writes down what it hears", not bad, bad, f"Put a working key in the Windows variable {scribe.KEY}, then start TerpPilot again. Until then this PC hears by itself", needed=False)
    # With the live voice, short commands are heard twice, and these ears are only the quicker ones.
    # In a program of its own: on some PCs the graphics card's part does not fail but takes the whole program down with it
    try:
        import planes
        import tongue
        language = planes.settings().get("language")
        language = language if language in (*tongue.ALL, "any") else "en"
        r = subprocess.run([sys.executable, "-P", "-c", LISTEN, str(HERE), want, s["ears"]["device"], language], capture_output=True, encoding="utf-8", errors="replace", timeout=300, creationflags=0x08000000)
        if r.returncode and "Traceback" not in r.stderr:
            card = s["ears"]["device"] != "cpu"
            row("Speech recognition on this PC", False, f"it crashed, {r.returncode & 0xFFFFFFFF:#x}", "Run in the TerpPilot folder: .\\install.cmd -Keep -Gpu off. Then the processor does the hearing" if card else
                "Install Microsoft's Visual C++ runtime again, https://aka.ms/vs/17/release/vc_redist.x64.exe, then try again")         # needed with every voice: it would take TerpPilot down as well
            return
        if r.returncode:
            raise RuntimeError(r.stderr.strip().splitlines()[-1])
        where, why, took, *each = json.loads(r.stdout.splitlines()[-1])
        import parts
        if want == "server":
            row("Your speech server", where == "server", f"{parts.told(s)['ears']}, answers in {took:.1f} s" if where == "server" else f"nothing at {s['ears']['address']} writes down what it hears", "Start the server, or choose other ears in the settings"
                + ("" if where == "nowhere" else ". Until then this PC hears by itself"), needed=where == "nowhere" and s["voice"]["use"] == "local")
            return
        row("Speech recognition on this PC", True, f"{'on the graphics card' if where == 'cuda' else 'on the processor'}, loads in {took:.1f} s" + (f", writes a sentence down in {each[0]:.1f} s" if each else ""))
        if each and each[0] > SLOW:
            row("Quick enough to hear you", False, f"each sentence takes {each[0]:.1f} s", "Close programs that keep this PC busy" + ("" if want == "tiny" or where == "cuda" else
                '. If it stays like this: write use = "tiny" under [ears] in data/setup.toml, then run .\\install.cmd -Keep. That model is twice as quick and makes more mistakes'), needed=False)
        if where != "cuda" and s["ears"]["device"] != "cpu" and shutil.which("nvidia-smi") and not parts.at_home(s["brain"]):       # a model at home needs the card more
            import configure
            if list(HERE.parent.glob(".venv/Lib/site-packages/nvidia/cudnn")):          # what it needs is here, so fetching it again changes nothing
                row("Your NVIDIA card does not do the hearing", False, why[:160], "Close what fills the card, and get its newest driver from nvidia.com. Cards before the GTX 10 series cannot do it, and then all is well as it is", needed=False)
            elif configure.card() >= 6:   # the same limit as in install.ps1
                row("It could use your NVIDIA card", False, "", "Run in the TerpPilot folder: .\\install.cmd -Keep -Gpu on", needed=False)
    except Exception as x:
        fix = AGAIN + ". It gets the speech models"
        if "the speech model for other languages is not on this PC" in str(x):
            fix = rf"Run in the TerpPilot folder: {planes.VENV}configure.py --ears cpu --languages"
        row("Speech recognition on this PC", False, unheard(repr(x))[:160], fix, needed=s["voice"]["use"] == "local")


def silent(level, mute):
    """What makes a device silent, or nothing. level: from 0 to 1."""
    return "it is muted" if mute else "its volume is at zero" if level < .01 else ""


def sound(s):
    """Muted, or turned down to nothing? Windows' own settings say so. Nothing is opened, played or heard. Many keyboards have a key for it, and then a call looks broken."""
    if s["voice"]["use"] == "none":
        return
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    winmm = ctypes.windll.winmm
    for name, get, there, side, sign in (("Microphone volume", AudioUtilities.GetMicrophone, winmm.waveInGetNumDevs, "Input", "microphone"), ("Speakers", AudioUtilities.GetSpeakers, winmm.waveOutGetNumDevs, "Output", "speaker")):
        if not there():
            if side == "Output":                # that there is no microphone is said already
                row(name, False, "Windows sees none", "Plug in speakers or a headset, or you will not hear it", needed=False)
            continue
        try:
            one = get()
            v = one.EndpointVolume if hasattr(one, "EndpointVolume") else one.Activate(IAudioEndpointVolume._iid_, 23, None).QueryInterface(IAudioEndpointVolume)
            why = silent(v.GetMasterVolumeLevelScalar(), v.GetMute())
        except Exception:                       # a device that does not say it
            continue
        row(name, not why, why, f"Windows Settings, System, Sound, {side}: turn the volume up, and click the {sign} sign if it is crossed out. A keyboard or a headset can have a switch for it too", needed=False)


def ours(port):
    """Is it TerpPilot that has this port? As in app.py."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        c.request("GET", "/")
        return b"TerpPilot" in c.getresponse().read(200)
    except (OSError, http.client.HTTPException):
        return False
    finally:
        c.close()


def is_free(port):
    try:
        with socket.socket() as one:
            one.bind(("127.0.0.1", port))
        return True
    except OSError:                             # in use, or kept by Windows for Hyper-V, WSL or Docker
        return False


def is_taken(key):
    """Has another program Ctrl+Alt and this key? Windows only says so when one asks for it, so it is asked for and given back at once."""
    u = ctypes.windll.user32
    if not u.RegisterHotKey(None, 0x7E51, 0x4003, ord(key)):
        return True
    u.UnregisterHotKey(None, 0x7E51)
    return False


def running():
    """Does it run right now? If not: is what it takes at the start still to be had? True when it runs."""
    ports = int(os.environ.get("TERPPILOT_PORT") or 47615), 48615, 38615          # as in app.py
    full = [p for p in ports if not is_free(p)]
    if any(map(ours, full)):                    # then it has its keys, and nobody else can ask for them
        return row("TerpPilot is running", True)
    if len(full) == len(ports):
        row("A free port on this PC", False, f"{', '.join(map(str, ports))} are all taken", "Restart the PC, then start TerpPilot before the other programs")
    taken = [k for k in "LJ" if is_taken(k)]
    row("Ctrl+Alt+L, to start a call", len(taken) < 2, {(): "", ("L",): "another program has it, so it is Ctrl+Alt+J", ("J",): ""}.get(tuple(taken), "other programs have it, and Ctrl+Alt+J too"),
        "Click Talk on the bar instead. Or close the program that uses these keys, often one for the graphics card, for recording or for chat, and start TerpPilot again", needed=False)
    return False


def window():
    """What shows it. Without either there is nothing to see, and it does not start."""
    import stage
    edge = any((Path(os.environ.get(v) or "-") / "Microsoft/Edge/Application/msedge.exe").is_file() for v in ("ProgramFiles(x86)", "ProgramFiles"))        # as in app.py
    here = stage.ELECTRON.is_file()
    row("Window", here, "" if here else "it will open in Edge, without drawing on the screen" if edge else "it is missing, and so is Microsoft Edge, which could stand in for it", AGAIN, needed=not edge)


def allow_it(build):
    """The switches have other names in Windows 10, and the page is somewhere else."""
    return ("Windows Settings, Privacy and security, Microphone: switch on 'Microphone access' and 'Let desktop apps access your microphone'" if build >= 22000 else
            "Windows Settings, Privacy, Microphone: click Change and switch it on, then switch on 'Allow apps to access your microphone' and 'Allow desktop apps to access your microphone'")


def far():
    """Where to let the microphone through when he sits at another PC, for the bar as well; nothing at this one. It can change while the program runs."""
    return "Remote Desktop leaves your microphone on the PC you sit at. Close the connection. In Remote Desktop Connection choose Show Options, Local Resources, Remote audio, Settings, Record from this computer, and connect again" \
        if ctypes.windll.user32.GetSystemMetrics(0x1000) else ""


def microphone(s):
    """Only asks Windows whether there is one and whether programs may use it. It is never opened here."""
    if s["voice"]["use"] == "none":
        return
    import winreg
    place, off = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone", []
    for root, sub in (winreg.HKEY_LOCAL_MACHINE, ""), (winreg.HKEY_CURRENT_USER, ""), (winreg.HKEY_CURRENT_USER, r"\NonPackaged"):
        try:
            with winreg.OpenKey(root, place + sub) as key:
                off += [1] if winreg.QueryValueEx(key, "Value")[0] == "Deny" else []
        except OSError:
            pass
    if row("Programs may use the microphone", not off, "", allow_it(sys.getwindowsversion().build)):
        row("Microphone", ctypes.windll.winmm.waveInGetNumDevs() > 0, "", far() or "Windows sees none. Plug one in, or a headset, and start the call again", needed=False)


def voice():
    try:
        import speech
        why = []
        one = speech.choose(why.append)
        here = not isinstance(one, speech.Server)
        row("Voice on this PC" if here else "A voice to talk with", len(one.wav("Ready.")) > 2000, one.title if here or not why else one.spare.title, "Windows Settings, Time and language, Speech: under Manage voices, click Add voices and take an English one")
        if why and not here:
            row("The voice of your speech server", False, why[0], "Start the server, or choose another voice in the settings. Until then Windows' own voice talks", needed=False)
        elif why:
            row("The better voice", False, "; ".join(why)[:300], r"Run in the TerpPilot folder: .venv\Scripts\python src\configure.py --speaker kokoro", needed=False)
    except Exception as e:
        row("Voice on this PC", False, repr(e)[:160], "Windows Settings, Time and language, Speech: under Manage voices, click Add voices and take an English one")


# ---- what to do first ----
ROOTS = "Windows", "Python", "Room on the disk", "Python packages", "Settings", "The proxy on the way to the internet"         # what stands earlier is why something later fails


def first(found, running=False):
    """The one thing to do now, or None. One missing piece makes several lines, and one repair often mends several: what they share is said once."""
    wrong = [r for r in found if r["needed"] and not r["ok"]]
    whole = lambda r: r["fix"] == AGAIN or r["fix"].startswith(AGAIN + ".")
    rank = lambda r: (ROOTS.index(r["name"]) if r["name"] in ROOTS else 9 if whole(r) else 11 if r["name"].startswith("Signed in to ") else 10)          # the app itself asks for the sign-in, once it starts
    if not wrong:
        return None
    one = min(wrong, key=rank)          # of equals the first
    also = [r["name"] for r in wrong if r is not one and (r["fix"] == one["fix"] or whole(r) and whole(one))]
    close = "Close TerpPilot: right-click its icon next to the clock, Quit. Then: " if running and "install.cmd" in one["fix"] else ""
    return dict(name=one["name"], fix=close + one["fix"], also=also)


def last_words(found, running=False):
    """The end of what he reads, and in a terminal that is what he sees first."""
    one = first(found, running)
    if not one:
        return "All that it needs is here." + ("" if running else " Start it with start.cmd.")
    if one["name"].startswith("Signed in to "):
        return f"All that is left: {', '.join([one['name'], *one['also']])}\n  {one['fix']}{'' if running else '. Start it with start.cmd'}"
    more = sum(r["needed"] and not r["ok"] for r in found) - 1 - len(one["also"])
    return "\n".join([f"Do this first, for: {', '.join([one['name'], *one['also']])}", f"  {one['fix']}",
                      "Then open a new window and run this check again." + (f" {more} more waits until then, and may be gone by itself." if more == 1 else f" {more} more wait until then, and some may be gone by themselves." if more else "")])


# ---- the report -------------------------------------------------------------------
def hosts():
    """Where his own servers and a company's services are. The services that everybody knows, and this PC, are no secret."""
    try:
        import configure
        import parts
        s = parts.read()
        said = [s[k].get("address") for k in ("brain", "thinker", "voice", "ears")] + [os.environ.get(f"{k}_BASE_URL") for k in ("OPENAI", "ANTHROPIC")]
        known = {configure.host_of(x).partition(":")[0] for x in configure.SERVICES.values()} | {"localhost", "127.0.0.1", "api.openai.com", "api.anthropic.com"}
        out = set()
        for x in filter(None, said):
            try:
                out.add(urllib.parse.urlsplit(x).hostname or "")
            except ValueError:
                pass
        return out - known - {""}
    except Exception:                           # no setup yet, or one that cannot be read
        return set()


def clean(text):
    """Without what is nobody's business: who somebody is, folders, addresses, keys. Rather too much taken out than too little."""
    text = " ".join(str(text).split())
    for name, value in os.environ.items():
        if re.search(r"(?i)key|token|secret|passw", name) and len(value) > 7:
            text = text.replace(value, "<key>")
    text = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<e-mail>", text)
    who = {os.environ.get("USERNAME"), Path.home().name, os.environ.get("COMPUTERNAME"), os.environ.get("USERDOMAIN"), platform.node()} - {None, ""}
    for name in sorted(who, key=len, reverse=True):             # before the folders: an apostrophe in a name would cut one in two
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "\ue000", text, flags=re.I)
    for host in sorted(hosts(), key=len, reverse=True):
        text = re.sub(rf"(?i)(?<![\w.-]){re.escape(host)}(?![\w-])", "<address>", text)
    text = re.sub(r"(?i)\bbearer\s+\S+|(?<![a-z\d])(?:(?:[gprw]?sk|pk|xai|gh[pousr]|github_pat|glpat|ntn|hf|xox[a-z]|AIza)[-_]?|AQ\.)[\w-]{12,}|(?<![a-z\d])(?=[a-z]*\d)(?=\d*[a-z])[a-z\d]{24,}(?![a-z\d])", "<key>", text)
    text = re.sub(r"(?i)\b(https?://)(?!(?:127\.0\.0\.1|localhost|\[::1\]|aka\.ms|cua\.ai|openrouter\.ai|api\.openai\.com|api\.anthropic\.com|huggingface\.co)(?![\w.@-]))[^\s/'\"]+", r"\1<address>", text)
    text = re.sub(r"(?i)(?<![a-z])(?:file:/+)?(?:[a-z]:|\\{2,4}[^\\/\s]+)[\\/]+(?:[^\\/:*?\"<>|']+[\\/]+)*", "<folder>/", text)
    text = re.sub(r"(?<![\d.])(?<!driver )(?!127\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])", "<address>", text)
    text = re.sub(r"(?i)(?<=\bhost )(?!localhost)[\w.-]+|(?<=\bspeech server )(?!localhost\b|127\.)[\w.-]+|(?<=\bnothing answers at )(?!(?:localhost|127[\d.]+|::1),)[^\s,]+(?=, port \d)|\b[\w-]+\.(?:local|lan|home|internal|corp)\b|(?<![\w:])(?!::1\b)(?:[\da-f]{0,4}:){3,7}[\da-f]{1,4}(?![\w:])", "<address>", text)
    return text.replace("\ue000", "<name>")


def registry(path, *names):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            return [winreg.QueryValueEx(key, n)[0] for n in names]
    except OSError:
        return [""] * len(names)


def its_parts(s):
    """Every part that is switched on: can it be loaded, and has it what the program asks of it? None is started here."""
    import importlib
    try:
        import choices
        import door
        import host
        import parts
        names, bad = parts.addons(host.ADDONS, s), []
    except Exception as e:
        return row("Its parts", False, repr(e)[:160], AGAIN)
    for name in names:
        try:
            wrong = "; ".join(map(" ".join, within(30, lambda: door.misfits(getattr(importlib.import_module(name), host.ADDONS[name])))))
        except TimeoutError:
            wrong = "it does not finish loading"
        except Exception as e:
            wrong = repr(e)
        if wrong:
            bad.append(name)
            row(f'The part "{choices.title(name)}" ({name}.py)', False, wrong[:200], AGAIN + ". Until then it is left out, and everything else works. You can switch it off in the settings, under Add-ons", needed=False)
    return bad or row("Its parts", True, f"all {len(names)} can be loaded")


def screens():
    """How many, how big and how much enlarged: what looks wrong on one PC only often comes from that."""
    out, u, w = [], ctypes.windll.user32, ctypes.wintypes
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))        # or Windows tells it the sizes of a screen that is not enlarged

    def one(handle, _, rect, __):
        x, y, r = w.UINT(), w.UINT(), rect.contents
        ctypes.windll.shcore.GetDpiForMonitor(w.HMONITOR(handle), 0, ctypes.byref(x), ctypes.byref(y))
        out.append(f"{r.right - r.left} x {r.bottom - r.top} at {round(x.value / .96)} percent")
        return 1
    u.EnumDisplayMonitors(None, None, ctypes.WINFUNCTYPE(ctypes.c_int, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)(one), 0)
    return ", ".join(out) + (", over Remote Desktop" if u.GetSystemMetrics(0x1000) else "") + (", mouse for the left hand" if u.GetSystemMetrics(23) else "")


def real_pc():
    """What the names of the parts do not say: an ARM processor under a translated Python, and a PC that is only a window on another one."""
    here, there = ctypes.c_ushort(), ctypes.c_ushort()
    ctypes.windll.kernel32.IsWow64Process2(ctypes.c_void_p(-1), ctypes.byref(here), ctypes.byref(there))         # -1: this process. What Windows itself runs on, whatever it tells translated programs
    made = " ".join(map(str, registry(r"HARDWARE\DESCRIPTION\System\BIOS", "SystemManufacturer", "SystemProductName")))
    guest = re.search(r"(?i)vmware|virtualbox|parallels|qemu|kvm|\bxen\b|virtual machine", made)
    return (", ARM" if there.value == 0xAA64 else ""), ([f"A virtual PC: {'Hyper-V, Windows 365 or Azure' if guest[0].casefold() == 'virtual machine' else guest[0]}"] if guest else [])


def this_pc():
    """What kind of PC it is. Python's own means only, because the packages may be what is missing."""
    import parts
    git = subprocess.run(["git", "-C", str(HERE.parent), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, creationflags=0x08000000).stdout.strip() if (HERE.parent / ".git").exists() and shutil.which("git") else ""
    v, (small, kind, name, old) = sys.getwindowsversion(), (registry(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", n)[0] for n in ("UBR", "EditionID", "DisplayVersion", "ReleaseId"))        # one by one: version 2004 has no DisplayVersion yet
    has = ctypes.windll.kernel32.IsProcessorFeaturePresent
    arm, guest = real_pc()
    chip = registry(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")[0].strip()
    ram = (ctypes.c_ulonglong * 8)(64)                      # MEMORYSTATUSEX: its own size, then all the memory there is
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ram)
    cards = [f"{n}, driver {d}" for i in range(12) for n, d in [registry(rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{i:04}", "DriverDesc", "DriverVersion")] if n]
    if shutil.which("nvidia-smi"):
        try:
            mb = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=0x08000000).stdout.split()
            gb = ", ".join(f"{int(x) / 1024:.0f} GB" for x in mb if x.isdigit())       # with a broken driver it writes a sentence instead
            cards += [f"NVIDIA memory {gb}" if gb else "nvidia-smi does not answer"]
        except (OSError, subprocess.TimeoutExpired):
            cards += ["nvidia-smi does not answer"]
    return [f"TerpPilot {parts.version()}{f', git {git}' if git else ''}", f"Windows {11 if v.build >= 22000 else 10} {name or old} {kind}, build {v.build}.{small}",
            f"Processor: {chip}{arm}, {os.cpu_count()} threads, AVX2 {'yes' if has(40) else 'no'}, AVX-512 {'yes' if has(41) else 'no'}",
            f"Memory: {ram[1] / 2 ** 30:.0f} GB", *guest, *(f"Graphics: {c}" for c in dict.fromkeys(cards)), f"Screens: {screens()}", f"Python {sys.version.split()[0]}"]


def copied(text):
    """Puts it on the clipboard. Only where somebody sits in front of it: a program that reads this has it already."""
    if not OUT.isatty():
        return False
    try:
        return not subprocess.run("clip", input=text, encoding="utf-16", creationflags=0x08000000, timeout=10).returncode
    except (OSError, subprocess.TimeoutExpired):
        return False


def report(ok):
    wrong = sum(r["needed"] and not r["ok"] for r in rows)
    text = "\n".join([clean(x) for x in this_pc()] + ["All that it needs is here" if ok else f"Not right yet: {wrong}"] +
                     [f"{'PASS' if r['ok'] else 'FIX ' if r['needed'] else 'NOTE'}  {clean(r['name'])}{': ' + clean(r['seen'])[:200] if r['seen'] else ''}" for r in rows]) + "\n"
    print(text)
    print(f"{'It is on your clipboard. Look it over, then paste it here' if copied(text) else 'Look it over, then copy the lines above and paste them here'}. Nothing was sent.\n"
          f"https://github.com/OnlyTerp/TerpPilot/issues/new?template={'worked' if ok else 'problem'}.yml")


def main():
    if ARGS.report:
        print("Looking at everything once. That can take a minute.", flush=True)
    row("Windows", sys.platform == "win32" and sys.getwindowsversion().build >= 19041, f"build {sys.getwindowsversion().build}" if sys.platform == "win32" else sys.platform, "TerpPilot needs Windows 10, version 2004, or newer. Search Windows for 'Check for updates' and install what it offers")
    python()
    disk()
    runs = False
    if packages():
        import parts
        try:
            s = parts.now()
            told = parts.told(s)
            row("Settings", True, f"{told['brain']}; voice: {told['voice']}")
        except parts.Wrong as e:
            row("Settings", False, e, "Run in the TerpPilot folder: .\\install.cmd, and choose again. Or correct the file data\\setup.toml yourself")
            s = None
        if s:                   # the slow ones that are programs of their own start now
            import accounts             # noqa: F401  here, so that two threads do not load it at once
            minds = {json.dumps(m, sort_keys=True, default=str): (r, m) for r, m in (("thinker", s["thinker"]), ("brain", s["brain"]))}
            uses = {m["use"] for _, m in minds.values()}
            signs = [beside(signed_in, use) for use in sorted(uses & {"claude", "chatgpt"} | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set()))]
            alone = "local" in uses or s["ears"]["use"] in ("elevenlabs", "server")          # a model on this PC is timed, and would share the card with it
            heard = (lambda: ears(s)) if alone else beside(ears, s)
        hands()
        rights()
        window()
        room()
        runs = running()
        if s:
            the_way(s)
            for sign in signs:
                sign()
            for r, m in minds.values():
                mind(r, m, ARGS.ask)
            its_parts(s)
            if s.get("helper"):
                MINE.extra = True                    # without it the usual model does its jobs
                mind("helper", s["helper"], ARGS.ask)
                MINE.extra = False
            if s.get("spare"):
                spare(s["spare"], told["spare"])
            speech_keys(s)
            microphone(s)
            sound(s)
            heard()
            if s["voice"]["use"] == "local":
                voice()
    ok = all(r["ok"] for r in rows if r["needed"])
    if SHORT:
        sys.stdout = OUT
    if ARGS.report:
        report(ok)
    if ARGS.json:
        print(json.dumps(dict(ok=ok, checks=rows, next=first(rows, runs)), indent=1, ensure_ascii=False))
    if not SHORT:
        print("\n" + textwrap.indent(last_words(rows, runs), "    "))
    sys.stdout.flush()
    only = all(r["ok"] or r["name"].startswith("Signed in to ") for r in rows if r["needed"])
    os._exit(0 if ok else 2 if only else 1)                    # some libraries keep a thread running


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ask", action="store_true")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--json", action="store_true")
    how.add_argument("--report", action="store_true")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--patience", type=float, default=180, metavar="SECONDS", help="how long a model may take for its first two answers")
    ARGS = p.parse_args()
    if ARGS.offline:
        if ARGS.ask or ARGS.report:
            p.error("--offline goes with --json, and with nothing else")
        sys.stdout.reconfigure(encoding="utf-8")
        import planes
        planes.show(ARGS.json)
    SHORT, OUT = ARGS.json or ARGS.report, sys.stdout
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if SHORT:
        sys.stdout = sys.stderr                 # nothing but the answer on the way out
    main()

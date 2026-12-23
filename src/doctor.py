"""Is everything here that TerpPilot needs? Every line says PASS, or FIX with what to do.

    .venv/Scripts/python src/doctor.py            looks only. Costs nothing, opens nothing, never listens
    .venv/Scripts/python src/doctor.py --ask      also asks the chosen model one small question
    .venv/Scripts/python src/doctor.py --json     the same for a program: {"ok": ..., "checks": [{"name", "ok", "needed", "seen", "fix"}]}

Ends with 0 when nothing that is needed is missing. A local model is always asked, because it costs nothing.
"""
import argparse
import importlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows, QUIET = [], dict(capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)


def row(name, ok, seen="", fix="", needed=True):
    rows.append(dict(name=name, ok=bool(ok), needed=needed, seen=str(seen), fix="" if ok else fix))
    if not SHORT:
        print(f"    {'PASS' if ok else 'FIX ' if needed else 'NOTE'}  {name}{': ' + str(seen) if seen else ''}{'' if ok else chr(10) + '          ' + fix}", flush=True)
    return bool(ok)


def packages():
    missing = []
    for name in "aiohttp anthropic comtypes cv2 faster_whisper mcp numpy openai PIL psutil pycaw pynvml win32api winrt.windows.media.ocr".split():
        try:
            importlib.import_module(name)
        except Exception as e:                  # a broken one counts as missing
            missing.append(f"{name} ({type(e).__name__})")
    return row("Python packages", not missing, ", ".join(missing), "Run install.cmd again, or: python -m pip install -r requirements.txt")


def hands():
    import hands as h
    if not row("Cua Driver, for clicks and typing", h.DRIVER.is_file(), "", "In PowerShell: irm https://cua.ai/driver/install.ps1 | iex"):
        return
    one = None
    try:
        one = h.Hands("doctor")
        n = len(one.call("list_windows")["data"]["windows"])
        row("Cua Driver answers", n > 0, f"sees {n} windows", "Sign in to Windows normally (not over SSH), then try again")
    except Exception as e:
        row("Cua Driver answers", False, repr(e)[:160], "Run: cua-driver doctor")
    finally:
        if one:
            one.close()


def signed_in(use):
    import accounts
    name, app = accounts.NAMES[use], accounts.PROGRAMS[use]
    how = accounts.state(use)
    if row(app, how != "missing", "", "Run install.cmd again. It offers to install it"):
        row(f"Signed in to {name}", how in ("in", "unknown"), "it does not say, so the first call will tell" if how == "unknown" else "",
            f"Run start.cmd and click Sign in{'. Codex uses an API key now, which costs per use' if how == 'key' else ''}")


def mind(role, m, ask):
    """One brain. The question is as long as a real one, because that is where local servers go wrong."""
    import brain
    import parts
    name = dict(brain="Brain", thinker="Thinker")[role] + f", {parts.called(m['model'])}"
    if m["use"] == "api" and not row(f"Key in {m['key']}", os.environ.get(m["key"]), "", f"Set the environment variable {m['key']}, then open a new window. Never write the key into a file here"):
        return
    if m["use"] == "local":
        import configure
        have = configure.models(m["address"])
        if not row(f"Model server at {m['address']}", have is not None, "", "Start it. docs/LOCAL.md shows how for Ollama, LM Studio, llama.cpp and vLLM"):
            return
        if not row(f"It has {m['model']}", not have or m["model"] in have or m["model"] + ":latest" in have, "", f"It has: {', '.join(have) or 'nothing'}. Choose one with: python src/configure.py"):
            return
    if not (ask or m["use"] == "local"):
        return
    b = None
    try:
        lines = "\n".join(f"Row {i}: nothing to see here, this only fills the space that a real request takes." for i in range(700 if m["use"] == "local" else 5))
        b = brain.make(role, "The word for today is MANGO. Everything after this is filler.\n" + lines, setup={role: m})
        first = b.ask("What is the word for today? Answer with that one word.")
        t = time.perf_counter()
        b.ask("And once more, the same word.")
        again = time.perf_counter() - t
        row(name, "MANGO" in first["final"].upper(), f"first answer {first['total'] / 1000:.1f} s, next {again:.1f} s" if "MANGO" in first["final"].upper() else first["final"][:80],
            f"It did not see the start of a long request. Give it a context of {m.get('context') or 32768:,} tokens or more in its server")
        if m["use"] == "local" and again > 6:
            row("Fast enough to talk to", False, f"{again:.1f} s for one word", "Use a smaller model, or check that it runs fully on the graphics card (Ollama: ollama ps)", needed=False)
    except Exception as e:
        row(name, False, brain.plainly(e) if not isinstance(e, ValueError) else repr(e)[:160], "Check the lines above and docs/LOCAL.md" if m["use"] == "local" else "Check the sign-in or the key, and the model name")
    finally:
        if b:
            b.close()


def ears(s):
    import ears as e
    want = s["ears"]["use"]
    if want == "off" or s["voice"]["use"] == "none":
        return
    # With the live voice, short commands are heard twice, and these ears are only the quicker ones.
    try:
        t = time.perf_counter()
        model = e.load(want, s["ears"]["device"])
        where = model.model.device
        if getattr(model, "instead", ""):
            row("The speech model you chose", False, model.instead, "python src/configure.py --ears cpu", needed=False)
        row("Speech recognition on this PC", True, f"{'on the graphics card' if where == 'cuda' else 'on the processor'}, loads in {time.perf_counter() - t:.1f} s")
        if where != "cuda" and s["ears"]["device"] != "cpu" and shutil.which("nvidia-smi"):
            row("It could use your NVIDIA card", False, "", "install.cmd -Keep -Gpu on", needed=False)
    except Exception as x:
        row("Speech recognition on this PC", False, repr(x)[:160], "python src/configure.py --ears cpu", needed=s["voice"]["use"] == "local")


def voice():
    try:
        import speech
        one = speech.Engine(s_name())
        row("Windows' own voice", len(one.wav("Ready.")) > 2000, one.voice.Voice.GetDescription(), "Windows Settings, Time and language, Speech: add an English voice")
    except Exception as e:
        row("Windows' own voice", False, repr(e)[:160], "Windows Settings, Time and language, Speech: add an English voice")


def s_name():
    import parts
    return parts.now()["voice"].get("name", "")


def main():
    v = sys.version_info
    row("Windows", sys.platform == "win32" and sys.getwindowsversion().build >= 19041, f"build {sys.getwindowsversion().build}" if sys.platform == "win32" else sys.platform, "TerpPilot needs Windows 10 (2004) or newer. It was built on Windows 11")
    row("Python", v >= (3, 11) and sys.maxsize > 2 ** 32, sys.version.split()[0], "Install 64-bit Python 3.11 or newer, delete .venv, run install.cmd")
    if packages():
        import parts
        try:
            s = parts.now()
            told = parts.told(s)
            row("Settings", True, f"{told['brain']}; voice: {told['voice']}")
        except parts.Wrong as e:
            row("Settings", False, e, "Correct data/setup.toml, or run: python src/configure.py")
            s = None
        hands()
        import stage
        row("Window", stage.ELECTRON.is_file(), "" if stage.ELECTRON.is_file() else "it will open in Edge, without drawing on the screen", "cd src/shell, then: npm install, and: npx install-electron", needed=False)
        if s:
            minds = {json.dumps(m, sort_keys=True, default=str): (r, m) for r, m in (("thinker", s["thinker"]), ("brain", s["brain"]))}
            for use in sorted({m["use"] for _, m in minds.values()} & {"claude", "chatgpt"} | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set())):
                signed_in(use)
            for r, m in minds.values():
                mind(r, m, ARGS.ask)
            ears(s)
            if s["voice"]["use"] == "local":
                voice()
    ok = all(r["ok"] for r in rows if r["needed"])
    if ARGS.json:
        sys.stdout = OUT
        print(json.dumps(dict(ok=ok, checks=rows), indent=1, ensure_ascii=False))
    sys.stdout.flush()
    os._exit(0 if ok else 1)                    # some libraries keep a thread running


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ask", action="store_true")
    p.add_argument("--json", action="store_true")
    ARGS = p.parse_args()
    SHORT, OUT = ARGS.json, sys.stdout
    sys.stdout.reconfigure(encoding="utf-8")
    if SHORT:
        sys.stdout = sys.stderr                 # nothing but the answer on the way out
    main()

"""What works without the internet? For somebody who is about to get on a plane, so it is asked while there is still time to get what is missing.

    .venv/Scripts/python src/doctor.py --offline            every part: works, works if, or does not, and the one command that changes it
    .venv/Scripts/python src/doctor.py --offline --json     the same for a program: {"ok", "checks": [{"name", "works": "yes", "if" or "no", "seen", "fix"}], "short": [...]}

It goes by the setup in force and by what is really here: the speech model's file, a voice that talks, a model server that answers. Nothing is downloaded, a model server is only asked for
the list of its models, and nobody outside this PC is asked anything. So it cannot say how good that model is: doctor.py by itself asks it a question.
"""
import json
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlsplit

import parts

DATA = Path(os.environ.get("TERPPILOT_DATA") or parts.HERE.parent / "data")
SAYS = dict(yes="WORKS", no="NOT  ")
SAYS["if"] = "IF   "
VENV = r".venv\Scripts\python src" "\\"
STARTS = {11434: "ollama serve", 1234: "lms server start --port 1234"}         # by the port each one has by itself
# Short commands that need no model. Each stands in docs/COMMANDS.md under "At once" or "Also without a model", and docs_test.py tries the first of those
SHORT = ("Open Discord.", "Put Discord on the left screen.", "Close the calculator.", "Scroll down.", "Next tab.", "Volume to thirty.", "Pause.", "Set a timer for ten minutes for the pasta.", "Show numbers.")
# The add-ons whose work itself lies on the internet, and what it is
OUT = dict(weather="", workers="background agents are Claude's", agents="your AI apps answer from their own services", programs="installing and updating programs", tunes="music from Spotify and YouTube",
           follow="YouTube lessons", listen="YouTube's captions", agenda="new entries in your calendar", mailweb="web mail", gdocs="Google Sheets and Docs", onair="your stream's page", meetings="video calls")


def settings():
    """His switches, or nothing: a file that cannot be read is for doctor.py itself to tell."""
    try:
        got = json.loads((DATA / "settings.json").read_text("utf-8-sig"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def here(m):
    """Does this model run on this PC? Ollama's cloud models have the same address, and only their name tells."""
    return bool(m.get("address")) and parts.at_home(m) and not parts.cloud(m)


def mind(m, models, command):
    """The planner or the thinker: (works, seen, fix)."""
    called = parts.called(m["model"])
    if not here(m):
        far = m["use"] == "local" and not parts.cloud(m)
        return "no", f"{called} answers from {parts.goes(m)}" + (", so only where you can reach that PC" if far else ""), command
    have, port = models(m["address"]), urlsplit(m["address"]).port
    if have is None:
        return "if", f"{called} is on this PC, but nothing answers at {m['address']} now", STARTS.get(port, "Start your model server. docs/LOCAL.md shows how")
    if have and m["model"] not in have and m["model"] + ":latest" not in have:
        return "if", f"the server at {m['address']} runs, but does not have {called}", f"ollama pull {m['model']}" if port == 11434 and not m["model"].startswith("terppilot-") else r".\install.cmd -Brain local"
    return "yes", f"{called}, at {m['address']}. It answers now. On the plane, start it before TerpPilot", ""


def starts(s):
    """TerpPilot itself. It starts without its models too, see offline.py."""
    out = list(dict.fromkeys(name for name, host, _ in parts.reaches(s) if not parts.at_home(dict(address=f"//{host}"))))
    if out:
        return "yes", f"also while {' and '.join(out)} cannot be reached. Then only short commands work, and the rest joins by itself", ""
    return "yes", "it needs nothing outside this PC", ""


def own_ears(s, language, kept, card):
    """The speech model that this PC would hear with: its name, or nothing."""
    import ears
    use, device = s["ears"]["use"], s["ears"]["device"]
    use = use if use in ears.MODELS else "auto"
    if language != "en":
        names = [*ears.MANY.get(use, ears.MANY["large"]), *ears.MANY.get(use, ears.MANY["small"])]
    else:
        names = [ears.MODELS[use]] if use in ears.MODELS else [*(ears.usually("gpu") if card and device != "cpu" else ()), *(ears.usually("cpu") if device != "gpu" else ())]
    return next(filter(kept, dict.fromkeys(names)), "")


def hears(s, model, language):
    use = s["ears"]["use"]
    if use == "off":
        return "no", "this PC's own ears are off in your setup, so nobody hears you", "In Settings, under Ears, choose Best for this PC"
    get = r".\install.cmd -Keep" if language == "en" else rf"{VENV}configure.py --ears cpu --languages"
    if use == "server" and parts.at_home(s["ears"]):
        import nearby
        there = nearby.offers(s["ears"]["address"])
        if there is not None and there.get("ears") is not False:
            return "yes", f"your speech server at {s['ears']['address']} answers" + (f", and {model} is here for when it does not" if model else ""), ""
    if not model:
        return "if", f"no speech model for {'English' if language == 'en' else 'your language'} is on this PC, or not all of it", get
    first = {"elevenlabs": "ElevenLabs cannot be reached then, so ", "server": "your speech server does not answer, so "}.get(use, "")
    return "yes", f"{first}{'this PC hears by itself, with ' if first else ''}the speech model {model}, which is on the disk", ""


def stands_in(s):
    """Does a call go on with this PC's own voice while the live one cannot be reached? See spare_voice.py. Whether a speech model is here is told under Ears."""
    return s["voice"].get("spare") is not False and s["ears"]["use"] != "off"


def talks(s, sample):
    """sample(table, tell): the name of the voice that this PC talks with, after it has said a word into memory. tell(why): the better one that he wanted is not there. Raises when there is none."""
    v = s["voice"]
    if v["use"] == "none":
        return "yes", "off in your setup: you type, and read the answers", ""
    own = dict({k: v[k] for k in ("engine", "name", "speed") if k in v} if v["use"] == "local" else {}, use="local")
    fallen, notes = "", []
    if own.get("engine") == "server":
        import nearby
        there = nearby.offers(v["address"]) if parts.at_home(v) else None
        if there is not None and there.get("voice") is not False:
            return "yes", f"your speech server at {v['address']} answers", ""
        own["engine"], fallen = "windows", f"your speech server {'does not answer' if parts.at_home(v) else 'is on another PC'}, so Windows' own voice talks: "
    try:
        title, why = sample(own, notes.append), ""
    except Exception as e:
        title, why = "", str(e) or type(e).__name__
    if v["use"] == "chatgpt":
        if title and stands_in(s):
            return "yes", f"the live voice is ChatGPT's. Without internet a call runs on this PC's own voice, {title}, and its own ears", ""
        return "no", "the live voice is ChatGPT's, and nothing here stands in for it, so there are no calls without internet. You can still type" + (f". This PC has a voice of its own: {title}" if title else ""), r".\install.cmd -Voice local"
    if not title:
        return "if", f"no voice on this PC talks: {why}"[:200], "Windows Settings, Time and language, Speech: add an English voice"
    import speech
    if speech.ONLINE.search(title):
        return "no", f"{title} is one of Microsoft's web voices: what it says goes to Microsoft", "In Settings, under Voice, choose another one"
    if notes:                                   # it talks, only not as he chose
        return "yes", "; ".join(notes)[:300], rf"{VENV}configure.py --speaker {'piper' if 'Piper' in notes[-1] else 'kokoro'}"
    return "yes", fallen + title, ""


def phrase(s, model, switches):
    if switches.get("wake") is not True:
        return "yes", "off in your settings. The keys work without internet", ""
    called = f"\"{switches.get('phrase') or 'Hey Terp'}\""
    if not model or s["ears"]["use"] == "off":
        return "if", f"{called} is always listened for with this PC's own ears, and they are not ready", "See Ears"
    if s["voice"]["use"] == "chatgpt" and not stands_in(s):
        return "if", f"this PC hears {called}, but no call can begin. A short command in the same breath is done", r".\install.cmd -Voice local"
    return "yes", f"{called} is heard by this PC itself", ""


def reach(s):
    """The add-ons: which of those that are on need the internet for their work."""
    import extras
    from host import ADDONS
    on = parts.addons(ADDONS, s)
    out = [x for n, x in OUT.items() if n in on and x]
    out += [f"the servers you connected, as far as they reach out: {', '.join(s['servers'])}"] if "servers" in on else []
    for name in s["addons"].get("extra", []):
        try:
            out += [f"{name}, by {extras.manifest(extras.find(name))['author']}"] if "web" in extras.manifest(extras.find(name))["may"] else []
        except extras.Bad:                      # doctor.py is not the place that reads those either: the settings page tells
            pass
    return ("if", f"these do not: {'; '.join(out)}. The other {len(on) - sum(n in on for n in (*OUT, 'servers'))} reach for nothing outside this PC themselves. Where they ask a model, it goes by the lines above", "") if out else ("yes", "", "")


def look(s=None, switches=None, models=None, kept=None, sample=None, card=None):
    """Every part: [dict(name, works, seen, fix)]. The rest of what it takes is for a test: what a server has, where a speech model is, how the voice sounds, is there an NVIDIA card."""
    s, switches, rows = s or parts.now(), settings() if switches is None else switches, []
    if models is None:
        from configure import models
    if kept is None:
        from ears import kept
    card = bool(shutil.which("nvidia-smi")) if card is None else card

    def spoken(want, tell):
        import speech
        one = speech.choose(tell, want)
        if len(one.wav("Ready.")) < 2000:
            raise RuntimeError("Windows' voice gives no sound")
        return one.title

    def add(name, do, *what):
        try:
            works, seen, fix = do(*what)
        except Exception as e:                  # a part that cannot be looked at is not one that works
            works, seen, fix = "if", f"it could not be looked at: {e!r}"[:200], VENV + "doctor.py"
        rows.append(dict(name=name, works=works, seen=seen, fix=fix))
        return works
    language = str(switches.get("language") or "en")
    try:
        model = own_ears(s, language, kept, card) if s["ears"]["use"] != "off" else ""
    except Exception:                           # the package is missing. Then there are no ears here either
        model = ""
    add("Starting it", starts, s)
    plans = add("Planner", mind, s["brain"], models, r".\install.cmd -Brain local")
    if s["thinker"] == s["brain"] or here(s["thinker"]) and all(s["thinker"].get(k) == s["brain"].get(k) for k in ("address", "model")):
        rows.append(dict(rows[-1], name="Thinker", seen="the same as the planner"))
    else:
        add("Thinker", mind, s["thinker"], models, "In Settings, under Hard questions, choose a model on this PC" if here(s["brain"]) else r".\install.cmd -Brain local")
    add("Voice", talks, s, spoken if sample is None else sample)
    typing = s["voice"]["use"] == "none"
    add("Ears", hears, s, model, language) if not typing or s["ears"]["use"] != "off" else rows.append(dict(name="Ears", works="yes", seen="off in your setup, and you type", fix=""))
    add("Start phrase", phrase, s, model, switches)
    add("Add-ons", reach, s)
    papers = "papers" in parts.addons(["papers"], s)
    same = dict(yes="the planner reads them, on this PC. Files that lie only in OneDrive's cloud are left out", no="finding the passage happens here, but the planner writes the answer")
    same["if"] = "as soon as the planner works"
    rows.append(dict(name="Documents", works=plans if papers else "yes", seen=same[plans] if papers else "off in your setup", fix="" if plans == "yes" or not papers else "See Planner"))
    weather = "weather" in parts.addons(["weather"], s)
    rows.append(dict(name="Weather", works="no" if weather else "yes", seen="it comes from Open-Meteo.com, each time you ask" if weather else "off in your setup", fix=""))
    rows.append(dict(name="Updates", works="no", seen="TerpPilot never looks for one by itself, so nothing waits for that either", fix=r".\update.cmd before you go, if you want the newest"))
    return rows


NEEDED = ("Starting it", "Planner", "Thinker", "Voice", "Ears", "Start phrase")          # the weather is no reason to say that he is not ready


def show(as_json=False):
    """What doctor.py --offline does. Ends with 0 when everything he talks to works without internet, and 1 otherwise."""
    out, sys.stdout = sys.stdout, sys.stderr if as_json else sys.stdout          # nothing but the answer on the way out
    try:
        rows, wrong = look(), ""
    except parts.Wrong as e:
        rows, wrong = [], str(e)
    ok = not wrong and all(r["works"] == "yes" for r in rows if r["name"] in NEEDED)
    cloudy = any(r["name"] == "Planner" and r["works"] != "yes" for r in rows)
    if as_json:
        print(json.dumps(dict(ok=ok, checks=rows, short=list(SHORT) if cloudy else [], **(dict(wrong=wrong) if wrong else {})), indent=1, ensure_ascii=False), file=out, flush=True)
    elif wrong:
        print(f"The setup file has a mistake: {wrong}\nCorrect data/setup.toml, or run .\\install.cmd and choose again")
    else:
        print("Without the internet:\n")
        for r in rows:
            print(f"    {SAYS[r['works']]}  {r['name']}{': ' + r['seen'] if r['seen'] else ''}{chr(10) + '           ' + r['fix'] if r['fix'] else ''}")
        if cloudy:
            print("\n    What the planner does not get to, a short command still does, once TerpPilot runs. Type it" + (", or say it: " if parts.now()["voice"]["use"] == "local" else ": ") + " ".join(f'"{x}"' for x in SHORT) +
                  "\n    Anything that needs the planner waits up to ten minutes for the internet. If TerpPilot was started without it, you are told at once that it cannot be done."
                  "\n    Then ask again once it is back.")
        print("\n" + ("Ready for the plane." if ok else "Not ready for the plane yet. Do what stands under IF and NOT, then run this again.") + " docs/OFFLINE.md has the whole of it.", flush=True)
    os._exit(0 if ok else 1)                    # some libraries keep a thread running

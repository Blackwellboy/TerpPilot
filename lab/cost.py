"""What a request costs in text: how much a planner is told once, with the first request and with those after it, and which part of it is how long. No model, no window, a few seconds.

    python lab/cost.py                    three pretend windows, each with three requests in a row, for a quick planner (Claude, ChatGPT, a key) and for a slow one (a model on this PC)
    python lab/cost.py MODEL.gguf         the same in tokens of that model. Needs llama-cpp-python, and reads only its words
    python lab/cost.py show               the prompts themselves

The instructions and the prompts come from the program itself; only the windows, the list of programs, the player and the notes are made up. The tokens without a model file are an estimate: one for every 4 characters.
"""
import importlib, sys, time
from collections import Counter
from inspect import cleandoc
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, desktop, host, native, page, parts, pc, pilot, small
from steps import wording

PARTS = ("goal and problem", "talk", "steps so far", "window", "changes", "other windows", "now, playing, sound", "notes", "from add-ons", "the rest")


# ---- told once, with every new conversation -----------------------------------
def addons():
    """The add-ons of the usual setup, in the order of the program."""
    return {name: getattr(importlib.import_module(name), host.ADDONS[name]) for name in parts.addons(host.ADDONS, parts.read("none"))}


def instructions(kind):
    """The whole of it, as new_brain() in app.py puts it together. kind: "short" for Claude and ChatGPT, "json" for other services and large models at home, "small" for a small one."""
    text = host.instructions(addons(), parts.read("none") if kind != "small" else parts.read(said=dict(brain=dict(use="local", address="http://127.0.0.1:11434/v1", model="qwen3:8b"))))        # a model at home is told the short form
    return wording(small.rules(text, dict(rules="short", address="", model="")) if kind == "small" else text, kind == "short")


# ---- the pretend PC --------------------------------------------------------------
class Desk:
    """An ordinary program with a form and a list, as its driver tells it."""
    def __init__(s, rows, title): s.title, s.v, s.more = title, dict(Name="", Seats="1", Note=""), [dict(role="ListItem", label=f"{n} {last}, table {i}") for i, (n, last) in enumerate((n, l) for l in ("Fischer", "Okafor", "Lind", "Marsh", "Vega", "Abe") for n in ("Lena", "Theo", "Maya", "Bo", "Ann", "Kim", "Ada", "Ravi", "Noor", "Finn"))][:rows]
    def rows(s): return s.more + [dict(role="Edit", label=k, value=v) for k, v in s.v.items()] + [dict(role="CheckBox", label="Lunch", selected=False)] + [dict(role="Button", label=x) for x in ("New", "Save", "Delete", "Print", "Export")]
    def call(s, what, **k): return dict(ok=True, ms=1, text="", image=None, data=dict(snapshot_id="s", tree_markdown='- Text "3 of 60 guests are here"\n- Text "Saved at 9:14"', window_title=s.title, app_name="guests.exe", elements=[dict(r, element_index=n, enabled=True) for n, r in enumerate(s.rows())]) if what == "get_window_state" else {})
    def window(s): return pilot.Window(s, 1, 1)
    def change(s, n): s.v.update({"Name": f"Guest {n}", "Seats": str(n + 1)})


class Site:
    """A page with a list of videos, in a browser with a dozen tabs."""
    def __init__(s, rows): s.n, s.count = 0, rows
    def window(s):
        w = page.Page.__new__(page.Page); pilot.Window.__init__(w, None, 1, 1); s.w = w; s.fill(w)
        w.read = w.recent = w.settle = lambda *a, **k: s.fill(w); return w
    def fill(s, w):
        row = lambda i, role, label, **k: dict(dict(id=i, role=role, label=label, value="", hint="", selected=None, focused=False, enabled=True, at=(10, 10 * i, 400, 10 * i + 9)), **k)
        w.title, w.url, w.options, w.snapshot, w.app = "Learning to sail - Videos", "https://videos.example/watch/481516", {}, True, "chrome.exe"
        w.tabs = [dict(id=900 + i, label=x, selected=i == 0) for i, x in enumerate(TABS)]
        w.body = [row(1, "Edit", "Search"), row(2, "Button", "Like", selected=s.n > 0), row(3, "Button", "Subscribe", selected=s.n > 1)]
        for i in range(s.count): w.body += [row(10 + 2 * i, "Hyperlink", f"How to read the wind, part {i + 1}: {('reefing in a hurry', 'coming about', 'docking alone')[i % 3]}"), row(11 + 2 * i, "Text", f"{3 * i + 4}K views, {i + 2} days ago, 12 minutes")]
        w.rows, w.text = {r["id"]: r for r in w.body}, "\n".join(r["label"] for r in w.body); return w
    def change(s, n): s.n = n


TABS = ["Learning to sail - Videos", "Inbox (3) - Mail", "Q3 budget - Sheets", "Ferry times and fares", "Trip to Porto - Docs", "Weather in Porto this week", "The Harbour Cafe - menu", "Pull requests - Code", "How to tie a bowline", "Calendar, week of March 9", "News from the coast", "Invoice 1041 - Billing"]
APPS = [(1, "", ""), (2, "chrome.exe", "Inbox (3) - Mail - Google Chrome"), (3, "explorer.exe", "Downloads"), (4, "notepad.exe", "packing list.txt - Notepad"), (5, "spotify.exe", "Spotify Premium"), (6, "winword.exe", "Offer for the harbour.docx - Word"), (7, "discord.exe", "#general | Sailing club - Discord"), (8, "code.exe", "notes.py - work - Visual Studio Code")]
NOTES = ["Their daughter is called Mila", "They like short answers", "Work mail goes in Outlook, private mail in Gmail", "The accountant is Ravi Marsh, ravi@example.com", "Prefers window seats", "The boat is called Alma and lies in Leixoes", "Meetings never before ten", "Uses the big screen for videos"]
AROUND = 'His agents, latest first: "Pricing page" (Claude, done); "Receipts" (Codex, at work)\nClipboard: 214 characters of text\nRoutines: stream mode (open OBS, open Discord, volume 30)\nYou do not hear what this PC plays: the switch for that is off in the settings. Never say you do.'
TALK = ["user: Which boats are for sale near Porto?", "terp: I found four. The cheapest is a Folkboat from 1974 for 6,500 euros.", "user: And what do they want for the mooring?", "terp: About 180 euros a month in Leixoes, with water and power.", "user: Okay, remind me to call them tomorrow at ten.", "terp: I'll remind you tomorrow at ten.", "user: Turn it down a little.", "terp: Done."]


def more():
    """The part behind the list of windows, from around() in app.py."""
    return app.Session.around(Fake(timers=Fake(list=[1], all=[1], describe=lambda: ["call the harbour, tomorrow at 10:00 AM"]), notes=Fake(fit=lambda *a: NOTES), host=Fake(around=lambda: AROUND)))


def screen(title, name):
    """The list of windows as Desktop.describe() writes it."""
    rows = [dict(window_id=n, app_name=name if n == 1 else a, title=title if n == 1 else t) for n, a, t in APPS]
    d = Fake(windows=lambda: rows, numbers={r["window_id"]: r["window_id"] for r in rows}, more=more)
    return Fake(describe=lambda w=None: desktop.Desktop.describe(d, w), current=lambda: None)


class Asked:
    """A brain that writes down what it is told and says what it is given to say."""
    name, long, cut, sees, dropped, careful = "m", 160_000, 0, True, False, False
    def __init__(s, slow, script): s.slow, s.short, s.said, s.asked = slow, not slow, list(script), []
    def ask(s, text, on_text=None, picture=None): s.asked.append(text); on_text(s.said.pop(0)); return {}
    def forgets(s, *_): return False
    def drop(s): return True
    def gone(s): return False


LOOK, END = '{"do":"click","id":2}\n{"do":"look"}\n', '{"do":"answer","say":"Fine."}\n'
GOALS = ("Move the guest from Rome to the next free table and tell me which one that is", "Is there anything about docking in here", "Which of these would suit a beginner best")


def talks(world, name, slow):
    """Three requests in one conversation; the first takes three questions. Gives what the planner was told, one text for each question."""
    b, w = Asked(slow, [LOOK, LOOK, END, END, END]), world.window(); l = pilot.TerpPilot(world, b, lambda *a: False); l.reflex, l.onward = lambda *a, **k: None, lambda *a: ""; changed = []
    def act(step, *_): changed.append(1); world.change(len(changed)); l.steps.append(dict(do="click", id=2, ms=5))
    l.act = act; w.read(); d = screen(w.title, name)
    for n, goal in enumerate(GOALS):
        r = l.run(goal, w, 5, d, TALK[-6:] + [f"user: {g}" for g in GOALS[:n]][-2:])
        if r["status"] != "answer": raise RuntimeError(f"the pretend request ended with {r}")
    return b.asked


# ---- which part is how long ---------------------------------------------------------
STARTS = [("talk", "Recent talk: "), ("steps so far", "Steps that already ran"), ("changes", "The window is as described before"), ("window", 'Window: "'), ("window", "The window now:"), ("other windows", "Open windows:"), ("now, playing, sound", "Now: "), ("now, playing, sound", "Volume: "), ("now, playing, sound", "Playing: "),
          ("now, playing, sound", "Timers: "), ("notes", "What you know about the user:"), ("from add-ons", AROUND.split("\n")[0]), ("goal and problem", "Goal: "), ("goal and problem", "Problem: "), ("goal and problem", "Continue with")]


def split(prompt, size=len):
    """How much of each part is in a prompt. Together that is all of it."""
    out, now, texts = Counter(), "the rest", {}
    for line in prompt.splitlines(True):
        now = next((p for p, s in STARTS if line.startswith(s)), now); texts[now] = texts.get(now, "") + line
    for p, text in texts.items(): out[p] = size(text)
    return out


def again(prompt, before):
    """Characters in lines of 20 and more that this conversation has held already."""
    had = {x for p in before for x in p.split("\n") if len(x) >= 20}; return sum(len(x) + 1 for x in prompt.split("\n") if x in had)


WORLDS = dict(form=(lambda: Desk(12, "Guest list - Spring fair"), "guests.exe"), long=(lambda: Desk(60, "Guest list - Spring fair"), "guests.exe"), page=(lambda: Site(45), "chrome.exe"))


def pretend():
    """The parts of Windows this asks are made up as well, so it is the same on every PC and says nothing of what is open on this one. The clock stands still, or a minute that is over would count as a change."""
    app.NOW = "Friday, January 2, 2026, 09:14 AM"
    pc.player.glance, pc.volume, native.popups, native.kind = lambda: dict(title="Harbour Lights", by="The Slow Tide", playing=True), lambda: (35, False), lambda h: [], lambda h: ""
    native.options, native.home, native.under_mouse, native.table = lambda *a: {}, lambda h: None, lambda h: None, lambda h: 0
    page.tabs = lambda h: [dict(id=700 + i, label=x) for i, x in enumerate(TABS)] if h == 2 else []; desktop.privacy.names.shut = lambda *a: False; desktop.privacy.names.hides = lambda **k: False


def measure():
    """Everything a test needs: the length of the instructions, and of each question in each window."""
    pretend(); return {k: len(instructions(k)) for k in ("short", "json", "small")}, {(n, slow): talks(make(), exe, slow) for n, (make, exe) in WORLDS.items() for slow in (False, True)}


def main():
    model = next((x for x in sys.argv[1:] if x.endswith(".gguf")), None); size, unit = len, "characters"
    if model:
        from llama_cpp import Llama
        words = Llama(model_path=model, vocab_only=True, verbose=False); size, unit = lambda t: len(words.tokenize(t.encode(), add_bos=False)), "tokens"
    about = lambda n: f"{n:7,}" + ("" if model else f"  (about {n // 4:,} tokens)")
    start = time.time(); _, all_ = measure(); told = {k: instructions(k) for k in ("short", "json", "small")}
    print(f"INSTRUCTIONS, in {unit}: told once in every new conversation"); short, small_ = {n: a.PROMPT for n, a in addons().items() if a.PROMPT}, small.LINES
    for k, what in (("short", "Claude, ChatGPT"), ("json", "other services, a large model at home"), ("small", "a small model at home")): print(f"  {k:6}{about(size(told[k]))}  {what}")
    whole = lambda text: size(wording(text, True)); fits = "\n".join(line for need, line in host.FITS)
    print(f"    of these: the planner's own rules {whole(pilot.SYSTEM + pilot.DESK):,}, which step fits {size(fits):,}, about itself {size(parts.about(parts.read('none'))):,}, the small ones' own rules {size(small.RULES + small.DESK):,}")
    print("  each add-on:" + " " * 11 + "full  small")
    for name in sorted(short, key=lambda n: -whole(cleandoc(short[n]))): print(f"    {name:18}{whole(cleandoc(short[name])):6,} {size(small_.get(name, cleandoc(short[name]))):6,}" + ("   longer for a small one" if size(small_.get(name, "")) > whole(cleandoc(short[name])) else ""))
    for (name, slow), asked in all_.items():
        print(f"\n{name.upper()}, {'a slow planner at home' if slow else 'a quick planner'}, in {unit}"); print(" " * 24 + "".join(f"{x:>10}" for x in ("1st", "2nd", "3rd", "request 2", "request 3")))
        rows = [split(p, size) for p in asked]
        for part in PARTS:
            if any(r[part] for r in rows): print(f"  {part:22}" + "".join(f"{r[part]:10,}" for r in rows))
        print(f"  {'all of it':22}" + "".join(f"{size(p):10,}" for p in asked)); print(f"  {'had it already (chars)':22}" + "".join(f"{again(p, asked[:n]):10,}" for n, p in enumerate(asked)))
        if "show" in sys.argv: print("\n".join(f"\n----- {n + 1} -----\n{p}" for n, p in enumerate(asked)))
    print(f"\n{time.time() - start:.1f} s")


if __name__ == "__main__": main()

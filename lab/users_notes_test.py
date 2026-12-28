"""What people say to their lists, notes, programs, calendar and memory in passing: taken back, corrected, put off, or said to somebody else in the room. Said by simulated users.

    python lab/users_notes_test.py

No window, no model, no sound. LEFT: no rule may take it, the model does. The others stand beside them and have to go on working.
"""
import datetime as dt, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import fixit, guide, lists, mailweb, memory, programs, reflex, system, weather

good = bad = 0
def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:400]}", flush=True)


HOST = Fake(data=Path(tempfile.mkdtemp(prefix="users-notes-")), terppilot=Fake(goal="", report=""), said="", asked="", s=Fake(), log=lambda *a, **k: None, approve=lambda *a, **k: False)
L, P = lists.Lists(HOST), programs.Programs(HOST)
def on(text):
    """What goes on which list, as "shopping: milk, eggs". None: the model gets it."""
    s = L.quick(text)
    return s and f"{s['list']}: {', '.join(s['items'])}" if not s or s["act"] == "add" else s["act"]


# ---- notes ---------------------------------------------------------------------
LEFT = """take a note never mind|take a note no wait cancel|take a note forget it|take a note stop|note to self never mind|make a note uh never mind|take a note hold on
Take a note, please.|make a note, please|take a quick note please|take a note for me please|take a note right now|take a note okay|take a note thanks|take a note real quick|Can you take a note, please?|jot this down for me please
take a note and then open Word|take a note and open Notepad|take a note and send it to Dana|make a note and set a timer for ten minutes|take a note then open Excel
take a note buy stamps, never mind|Take a note buy stamps, scratch that, buy envelopes|take a note call the plumber, no, the electrician|note to self buy stamps, no wait, envelopes|take a note buy stamps, I mean envelopes
make a note that the meeting is at three, no, at four|Take a note the server password policy changed, no, never mind.|take a note
add another item to my shopping list|add an item to my to-do list|add a new item to my to-do list|add a task to my to-do list|add one more thing to my to-do list|add a couple of things to my to-do list|add two more things to my shopping list|add the following to my shopping list
add milk not cream to my shopping list|add milk, two eggs, Liam get down, and cheese to the shopping list|add eggs, Emma sit down, and milk to the shopping list|add eggs, get off the table, and milk to the shopping list
is milk or eggs on the shopping list|take eggs or butter off the shopping list|add eggs milk cheese bread to the grocery list|add eggs milk and cheese to the grocery list|make a shopping list with milk eggs and bread"""
for x in LEFT.replace("\n", "|").split("|"):
    check(f"left to the model: {x}", on(x) is None, on(x))
for x, want in {"take a note the router password is on the fridge": "The router password is on the fridge", "note to self don't restart the computer": "Don't restart the computer", "take a note: cancel the gym": "Cancel the gym", "note to self stop buying coffee": "Stop buying coffee",
                "take a note: call the gym to cancel": "Call the gym to cancel", "take a note mom's birthday is Friday, don't forget it": "Mom's birthday is Friday, don't forget it", "take a note please call the landlord": "Please call the landlord",
                "make a note to call Sam and tell him about Friday": "Call Sam and tell him about Friday", "Note to self, buy Ada a gift and wrap it": "Buy Ada a gift and wrap it", "take a note open the store at nine and close the register": "Open the store at nine and close the register",
                "take a note: gate B12": "Gate B12", "take a note: Sam said no, the meeting is off": "Sam said no, the meeting is off", "take a note buy milk please": "Buy milk", "note to self always say please": "Always say please", "take a note the magic word is please": "The magic word is please"}.items():
    check(x, on(x) == f"notes: {want}", on(x))

# ---- lists ---------------------------------------------------------------------
for x, want in {"put milk back on my shopping list": "milk", "add just for men to the shopping list": "just for men", "add just right cereal to the shopping list": "just right cereal", "add just milk to the shopping list": "milk", "add a and b batteries to the shopping list": "a and b batteries", "add an avocado to the shopping list": "avocado", "add milk, then eggs to the shopping list": "milk, eggs",
                "put the milk back on my shopping list": "milk", "add milk again to my shopping list": "milk", "add milk as well to my shopping list": "milk", "add bread please to my shopping list": "bread", "add also bread to my shopping list": "bread",
                "add like three apples to my shopping list": "three apples", "add eggs, please, to the shopping list": "eggs", "add bread, milk, please, to my shopping list": "bread, milk", "add maybe some juice to the shopping list": "juice",
                "add baby back ribs to my shopping list": "baby back ribs", "add more milk to my shopping list": "more milk", "add half and half to my shopping list": "half and half", "also add bread to my shopping list": "bread", "add milk to the shopping list please": "milk",
                "add um milk and uh eggs to the shopping list": "milk, eggs", "add oat milk to the shopping list": "oat milk", "add salt and vinegar chips to the shopping list": "salt and vinegar chips", "add two pints of milk to the shopping list": "two pints of milk",
                "add extra virgin olive oil to my shopping list": "extra virgin olive oil", "add task lamp to my shopping list": "task lamp", "add two bottles of milk to my shopping list": "two bottles of milk", "add milk and eggs to my shopping list": "milk, eggs", "add M and M's to my shopping list": "M and M's"}.items():
    check(x, on(x) == f"shopping: {want}", on(x))
for x, want in {"add pay rent, then call mom to my to-do list": "pay rent, call mom", "add P and L review to my to-do list": "P and L review", "add Q and A session to my to-do list": "Q and A session", "add profit and loss review to my to-do list": "profit and loss review", "add laundry and taxes to my to-dos": "laundry, taxes",
                "add call Bo back to my to-do list": "call Bo back", "add following up with Sam to my to-do list": "following up with Sam"}.items():
    check(x, on(x) == f"to-do: {want}", on(x))
check("is bread and milk on the shopping list", on("is bread and milk on the shopping list") == "has")

# ---- programs ------------------------------------------------------------------
for x in ("uninstall Steam later|uninstall Steam tomorrow|uninstall Zoom after the meeting|uninstall Steam but keep my games|uninstall Zoom no wait Teams|uninstall Zoom never mind|uninstall Zoom actually no|uninstall Discord not Spotify|uninstall Zoom instead|"
          "uninstall VLC and install Spotify|uninstall Zoom and then open Teams|uninstall not Slack|uninstall nothing|uninstall Discord, not Slack|install Zoom and restart|"
          "install the dependencies|okay install the dependencies please|install the requirements|install the node modules|install the certificate|install my dotfiles|install the app").split("|"):
    check(f"left to the model: {x}", P.quick(x, None) is None, P.quick(x, None))
for x, act, name in (("uninstall Steam", "remove", "Steam"), ("uninstall Zoom right now", "remove", "Zoom"), ("can you uninstall Teams and Zoom", "remove", "Teams and Zoom"), ("uninstall After Effects", "remove", "After Effects"), ("install Adobe After Effects", "install", "Adobe After Effects"), ("install No Man's Sky", "install", "No Man's Sky"), ("install Never Alone", "install", "Never Alone"), ("install Command and Conquer", "install", "Command and Conquer"), ("install VLC", "install", "VLC"), ("install python", "install", "python"), ("install Docker", "install", "Docker")):
    s = P.quick(x, None) or {}
    check(x, (s.get("act"), s.get("name")) == (act, name), s)

# ---- a printer he swears at ------------------------------------------------------
hp = dict(name="HP LaserJet 200", paper=True, there=True, offline=True, status=0, jobs=[])
for x, find in (("goddamn", "offline"), ("fucking", "offline"), ("poor little", "offline"), ("stupid", "offline"), ("hp", "offline"), ("", "offline"), ("brother", "unknown")):
    got = fixit.printer(None, dict(service=(True, 2), printers=[hp], default=hp["name"]), x)[0].kind
    check(f"my {x} printer is offline", got == find, got)

# ---- his calendar ----------------------------------------------------------------
NOW = dt.datetime(2026, 12, 24, 10, 0)
for x, want in {"add a 30 minute call with Dana to my calendar tomorrow at two": ("call with dana", 14, 30), "put a 90 minute review on my calendar Tuesday at nine": ("review", 9, 90), "add a half hour call with Dana to my calendar tomorrow at two": ("call with dana", 14, 30),
                "put a 2 hour block on my calendar Tuesday at nine": ("block", 9, 120), "put a quick 10 minute sync on my calendar Tuesday at nine": ("sync", 9, 10), "add an event tomorrow at three called budget review": ("budget review", 15, 60),
                "add a workshop to my calendar on Tuesday at nine for 90 minutes": ("workshop", 9, 90), "put happy hour with Sam on my calendar Friday at five": ("happy hour with sam", 17, 60), "put flight UA 312 on my calendar Tuesday at nine": ("flight ua 312", 9, 60),
                "put morning run on my calendar Tuesday at 7 am": ("morning run", 7, 60), "add an event called half year review on Tuesday at three": ("half year review", 15, 60), "put dentist on Thursday at 3 in my calendar": ("dentist", 15, 60),
                "put evening walk on my calendar tomorrow at 7": ("evening walk", 19, 60), "put night shift on my calendar tomorrow at 10": ("night shift", 22, 60), "put morning run on my calendar tomorrow at 6": ("morning run", 6, 60), "put date night on my calendar tomorrow at 7:30": ("date night", 19, 60),
                "put evening shift on my calendar tomorrow from 4 to 12": ("evening shift", 16, 480), "put lunch on my calendar tomorrow from 11 to 12": ("lunch", 11, 60), "put night train on my calendar tomorrow from 10 to 6": ("night train", 22, 480), "put evening gown fitting on my calendar tomorrow at 10": ("evening gown fitting", 10, 60),
                "schedule event table for 4 on Saturday at 7": ("table for 4", 19, 60), "schedule event lunch at Studio 54 tomorrow at 1": ("lunch at studio 54", 13, 60), "put gym on my calendar tomorrow from 5 to 6": ("gym", 17, 60), "put last minute shopping on my calendar tomorrow at 10": ("last minute shopping", 10, 60),
                "put wait for the plumber on my calendar tomorrow at 9": ("wait for the plumber", 9, 60), "put no knead bread class on my calendar Saturday at 2": ("no knead bread class", 14, 60)}.items():
    e = mailweb.heard(reflex.plain(x), NOW)
    got = e and (e["title"], e["start"].hour, (e["end"] - e["start"]).total_seconds() / 60)
    check(x, got == want, got)
for x in ("add an event tomorrow at half three called budget review|add an event tomorrow at 3ish called budget review|create an event Tuesday morning called budget review|schedule an appointment Friday afternoon with the auditor|add an event tomorrow after lunch called budget review|"
          "add an event on Friday at 2|add an event on January 5th at noon|put a 2 hour block on my calendar Tuesday|add a 30 minute call to my calendar tomorrow from 2 to 4|"
          "schedule event lunch with Sam at 1 at Nando's tomorrow|put movie at 7:30 on my calendar tomorrow|schedule event lunch at 12:30 for two|schedule event lunch Saturday at ten to one|put party for 2 hours on my calendar tomorrow at 9|mark Friday as busy on my calendar|mark Friday off on my calendar|add the ten minute play festival to my calendar Saturday at 7|add a 24 hour race to my calendar Saturday at 10").split("|"):
    check(f"left to the model: {x}", mailweb.heard(reflex.plain(x), NOW) is None, mailweb.heard(reflex.plain(x), NOW))

# ---- what to remember --------------------------------------------------------------
M = memory.Memory(HOST)
def kept(text): HOST.asked = text; return (M.quick(reflex.plain(text)) or {}).get("note")
for x in ("remember that I'm allergic to peanuts, sorry, cashews", "remember that Sam likes tea, scratch that", "remember I hate cilantro, never mind", "remember that my dog is called Rex, no, Max"):
    check(f"left to the model: {x}", kept(x) is None, kept(x))
for x, want in (("remember that my dog is called Biscuit", "My dog is called Biscuit"), ("Remember that my sister likes Open and Shut Case, the show.", "My sister likes Open and Shut Case, the show")):
    check(x, kept(x) == want, kept(x))

# ---- the room, the windows and a guide -----------------------------------------------
W = weather.Weather(HOST)
for x, yes in (("what's the temperature in here", False), ("how's the temperature in here", False), ("what's the temperature", True), ("what's the temperature around here", True), ("what's the temperature in Berlin", True), ("what's the weather in here", True)):
    check(x, bool(W.quick(reflex.plain(x), None)) == yes, W.quick(reflex.plain(x), None))
S = system.System.__new__(system.System); S.kept, S.files, S.found, S.host = dict(layouts={}, done=[]), Fake(places={}), [], HOST
saved = lambda x: (S.quick(x, None) or {}).get("name")
check("a layout and one more thing to do are two", saved("save this layout as my work setup and lock the pc") is None, saved("save this layout as my work setup and lock the pc"))
check("a name with an and in it", (saved("save this layout as my work setup"), saved("save this layout as research and writing")) == ("work", "research and writing"), saved("save this layout as research and writing"))
G = guide.Guide(HOST); window = Fake(rows={})
check("go back, without a guide, is not the guide's", G.quick("go back", window) is None)
G.lesson = Fake(open=True, lending=None, past=["a step before this one"])
for x, act in (("go back", "back"), ("back", "back"), ("go back a step", "back"), ("go back please", "back"), ("skip this", "skip"), ("go back to the calendar", None)):
    check(f"in a guide: {x}", (G.quick(x, window) or {}).get("act") == act, G.quick(x, window))

print(f"{good} passed, {bad} failed")
sys.exit(bool(bad))

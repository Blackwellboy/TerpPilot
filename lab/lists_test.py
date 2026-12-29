"""Shopping lists, to-do lists and quick notes. No model, no window, no sound.

    python lab/lists_test.py [words real_talk files checked brain app]                        app: through the real session and planner, with a stand-in for the model
    TERPPILOT_LAB=lists python lab/aside.py lab/lists_test.py panel            the page in the panel, in the hidden test Chrome
"""
import json, os, shutil, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import host as hosts, lists, pilot, memory, pc, reflex, undo
HOME, good, bad = Path(tempfile.mkdtemp(prefix="lists-")), 0, 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:600]}", flush=True)


class Room:
    """The real host and planner with the lists and the memory in it, and a stand-in for the rest of the app."""
    n = 0
    def __init__(self, yes=True, window=None, **files):
        Room.n += 1; self.asked, self.pushed, self.yes, self.copied, self.window = [], [], yes, [], window
        l = self.l = pilot.TerpPilot(None, None, self.approve)
        s = self.s = Fake(push=lambda **k: self.pushed.append(k), log=lambda *a, **k: print("   log", a, k), approve=self.approve, hands=None, desktop=Fake(current=lambda: self.window), data=HOME / str(Room.n), terppilot=l, hush=False, voice=Fake(know=lambda x: None))
        self.host = l.host = hosts.Host(s); self.host.addons["lists"] = self.k = lists.Lists(self.host); self.host.addons["memory"] = memory.Memory(self.host)
        self.host.addons["system"] = Fake(DO={"sys"}, quick=lambda *a: None, serve=lambda step, w: self.copied.append(step["text"]))
        for name, text in files.items(): self.file(name).parent.mkdir(parents=True, exist_ok=True); self.file(name).write_bytes(text if isinstance(text, bytes) else text.encode())
    def file(self, name): return self.s.data / "lists" / {"shopping": "Shopping list.txt", "todo": "To-do list.txt", "notes": "Notes.txt"}.get(name, name + " list.txt")
    def approve(self, what, item="", who="", many=()): self.asked.append((what, item or list(many))); return self.yes() if callable(self.yes) else self.yes
    def step(self, text): return self.host.quick(text, self.window)
    def says(self, text):
        """What he hears back, through the planner's own path for what needs no model. None: it would go to the brain."""
        r = self.l.run(text, self.window, desktop=Fake(current=lambda: self.window), quick=True)
        self.r = r; r and self.k.noted(text, r); return r and r["say"]
    def back(self): self.l.past.begin(); return undo.take(self.l, {})


def words_():
    for item in ("tent", "tennis ball", "onesie", "tenderloin", "7up", "12-pack of soda"):
        got = lists.clean("another " + item, True)
        check(f"no number cut from {item}", got == "another " + item, got)
    for text, want in (("fourteen eggs", "fourteen more eggs"), ("sixteen eggs", "sixteen more eggs"),
                       ("ten tents", "ten more tents"), ("2 eggs", "2 more eggs"), ("500g of flour", "500 more g of flour"),
                       ("bottle of milk", "one more bottle of milk")):
        got = lists.clean("another " + text, True)
        check(f"a complete count in {text}", got == want, got)
    for text, want in (("another 12-pack of soda", None), ("another 2 hour supply of batteries", None), ("another two-pack of tea", None),
                       ("another kind of cheese", ["another kind of cheese"]), ("another bottle of milk", ["one more bottle of milk"])):
        got = lists.pieces(text, "shopping")
        check(f"a count that is not understood is not written down: {text}", got == want, got)
    X = "shopping"; one = lambda *items, on=X: ("add", on, list(items)); off = lambda *items, on=X: ("remove", on, list(items))
    want = {
        "Add ice cream and onion rings to my shopping list": one("ice cream", "onion rings"),
        "Add vitamin D and a lemon to my shopping list": one("vitamin D", "lemon"),
        "Add vitamin C and a bottle of water to my shopping list": one("vitamin C", "a bottle of water"),
        "Add Oral-B and a tube of toothpaste to my shopping list": one("Oral-B", "tube of toothpaste"),
        "Add Q and A cards to my shopping list": one("Q and A cards"),
        "Add R and D stickers to my shopping list": one("R and D stickers"),
        "Add sour cream and onion chips to my shopping list": one("sour cream and onion chips"),
        "Add ice-cream and onion rings to my shopping list": one("ice-cream", "onion rings"),
        "Add heavy cream and onion rings to my shopping list": one("heavy cream", "onion rings"),
        "Add whipping cream and onion powder to my shopping list": one("whipping cream", "onion powder"),
        "Add cream and onion crisps to my shopping list": one("cream and onion crisps"),
        "Add milk to my shopping list.": one("milk"), "Add milk and eggs to my shopping list": one("milk", "eggs"), "Hey Terp, can you add milk, eggs, and bread to my shopping list please?": one("milk", "eggs", "bread"),
        "Put eggs and bread on the grocery list": one("eggs", "bread"), "Can you add batteries to my shopping list?": one("batteries"), "please put some more coffee on my groceries list": one("coffee"), "Add butter to my groceries": one("butter"),
        "Add two bottles of milk, a dozen eggs, salt and pepper, and some bread to my shopping list": one("two bottles of milk", "a dozen eggs", "salt and pepper", "bread"), "add 500g of flour and 1.5 liters of milk to the shopping list": one("500g of flour", "1.5 liters of milk"),
        "Add um milk and uh eggs to my shopping list": one("milk", "eggs"), "Add mac and cheese to my shopping list": one("mac and cheese"), "add red and green peppers and milk to my shopping list": one("red and green peppers", "milk"),
        "add Ben & Jerry's to my shopping list": one("Ben & Jerry's"), "Add half and half, and a loaf of bread to my shopping list": one("half and half", "a loaf of bread"), "Add an onion to my shopping list": one("onion"),
        "Add milk to my shopping list and eggs": one("milk", "eggs"), "Add milk to my shopping list. And also eggs and bread.": one("milk", "eggs", "bread"), "On my shopping list, put milk and eggs": one("milk", "eggs"), "to my shopping list add milk": one("milk"),
        "Add milk. Eggs. Bread to my shopping list.": one("milk", "eggs", "bread"), "add Käse und Brot to my shopping list": one("Käse und Brot"),
        "Add call the dentist to my to-do list": one("call the dentist", on="to-do"), "add call mom and dad to my to do list": one("call mom and dad", on="to-do"), "Add call the dentist, pay the rent and buy milk and eggs to my to-do list": one("call the dentist", "pay the rent", "buy milk and eggs", on="to-do"),
        "Add call mom and tell Sam about Friday to my to-do list": one("call mom", "tell Sam about Friday", on="to-do"), "add laundry and taxes to my to-dos": one("laundry", "taxes", on="to-do"), "Put go to the gym on my task list": one("go to the gym", on="to-do"),
        "add balloons and candles to my party list": one("balloons", "candles", on="party"), "Start a packing list with socks and shirts": one("socks", "shirts", on="packing"), "Add The Matrix to my movie list": one("The Matrix", on="movie"),
        "Take a note: To infer is to draw a conclusion": one("To infer is to draw a conclusion", on="notes"), "Take a note: That is a pronoun": one("That is a pronoun", on="notes"), "Write this down: saying less can help": one("Saying less can help", on="notes"),
        "Take a note: call the plumber about the leak.": one("Call the plumber about the leak", on="notes"), "Take a note. Close the window before leaving.": one("Close the window before leaving", on="notes"), "Note to self, buy Ada a gift and wrap it": one("Buy Ada a gift and wrap it", on="notes"),
        "make a note to call Sam and tell him about Friday": one("Call Sam and tell him about Friday", on="notes"), "jot down the wifi in room 4 is bad": one("The wifi in room 4 is bad", on="notes"), "write this down: gate B12, seat 14": one("Gate B12, seat 14", on="notes"), "Add ask Priya for the keys to my notes": one("Ask Priya for the keys", on="notes"),
        "Take milk off my shopping list": off("milk"), "remove the eggs from the shopping list": off("the eggs"), "cross milk and eggs off my grocery list": off("milk", "eggs"), "take the last one off my shopping list": off("salt and pepper"), "take off salt and pepper from my shopping list": off("salt and pepper"),
        "What's on my shopping list?": ("read", X, None), "whats on my shopping list": ("read", X, None), "Read me my to-do list": ("read", "to-do", None), "what do I still have on my to-do list": ("read", "to-do", None), "Read my shopping list back to me": ("read", X, None), "show me my shopping list": ("read", X, None), "What are my notes?": ("read", "notes", None),
        "read my notes": ("read", "notes", None), "what do I need to buy?": ("read", X, None), "How many things are on my shopping list?": ("read", X, None), "Is there anything left on my to-do list?": ("read", "to-do", None), "is milk on my shopping list": ("has", X, ["milk"]), "Do I have eggs on my shopping list already?": ("has", X, ["eggs"]),
        "copy my shopping list": ("copy", X, None), "Copy my to-do list to the clipboard": ("copy", "to-do", None), "open my shopping list": ("open", X, None), "Clear my shopping list": ("clear", X, None), "delete everything on my to-do list": ("clear", "to-do", None), "take everything off my shopping list": ("clear", X, None),
        "change the eggs on my shopping list to 12": ("change", X, ["eggs"]), "change milk to oat milk on my shopping list": ("change", X, ["milk"]), "what lists do I have": ("lists", None, None)}
    r = Room(shopping="milk\r\neggs\r\nsalt and pepper\r\n", todo="call Bo\r\n"); t = []
    for text, w in want.items():
        t0 = time.perf_counter(); s = r.step(text); t.append(time.perf_counter() - t0); got = s and (s["act"], s.get("list"), s.get("items")); check(f"without a model: {text[:80]}", got == w and s["do"] == "list", s)
        check(f"  and nothing takes it apart: {text[:60]}", len(reflex.parts(reflex.gist(text))) == 1, reflex.parts(reflex.gist(text))) if w[0] == "add" else None
    t.sort(); print(f"      {len(want)} sentences: middle {1000 * t[len(t) // 2]:.2f} ms, slowest {1000 * t[-1]:.2f} ms"); check("fast", t[len(t) // 2] < .002, t[-3:])
    r = Room(shopping="milk\r\neggs\r\n")
    for text in ("add this to my cart", "Add milk to my cart", "Add Sam to the list on this page", "add Sam to the guest list", "Add this to my shopping list", "add the ingredients from this recipe to my shopping list", "Add everything I need for tacos to my shopping list", "add Dune to my watch list", "Add these to my wish list", "add Alien and Dune to my movie list",
                 "Add milk, no wait, oat milk to my shopping list", "add milk eggs bread cheese butter and ham sausages apples pears plums to my shopping list", "add milk to my wife's shopping list", "add milk to my shopping list and call the dentist", "add milk to my shopping list in Todoist", "add milk to my shopping list every Monday", "Add milk to", "take a note", "Take a note of this number", "take a note when Ada calls",
                 "Take notes on this video", "add a note to this order: fragile", "make a note that my sister is Anna", "clear the list", "clear it", "read it to me", "copy it", "copy that", "take milk off", "add bread", "and eggs", "make it 6 eggs", "what's on the list?", "delete the playlist", "add a row", "open the list of orders", "sort the list by price", "make a list of the best laptops", "scroll down the list", "what's on my list of orders", "Open YouTube and add milk to my list", "what's the price list?", "remind me to add milk to my shopping list tomorrow"):
        s = r.step(text); check(f"left alone: {text[:80]}", (s or {}).get("do") != "list", s)
    check("a fact about him is still the memory's", r.step("make a note that my sister is Anna")["do"] == "remember" and r.step("Remember that my dog is called Rex")["do"] == "remember")
    check("a note may go on, so it waits for a longer pause; an order for a list is finished", not r.host.shaped("Take a note: call the plumber") and r.host.shaped("add milk to my shopping list"))
    check("two requests stay two", reflex.parts("Add milk to my shopping list and open YouTube") == ["Add milk to my shopping list", "open YouTube"] and len(reflex.parts("Add milk to my shopping list and put eggs on my to-do list")) == 2, reflex.parts("Add milk to my shopping list and put eggs on my to-do list"))
    for name, w in dict(app=Fake(title="Groceries - Todoist", app="chrome.exe", url="", rows={}), titled=Fake(title="Shopping list - Google Docs", app="chrome.exe", url="", rows={}), heading=Fake(title="Family", app="chrome.exe", url="", rows={1: dict(label="Shopping list")})).items():
        r.window = w; check(f"one of that name is in front of him, so the brain looks first: {name}", r.step("add milk to my shopping list") is None)
    r.window = Fake(title="Shopping list.txt - Notepad", app="Notepad.exe", url="", rows={1: dict(label="Shopping list")}); check("but not when it is our own file", r.step("add milk to my shopping list"))
    r.window = Fake(title="Big", app="chrome.exe", url="", rows={n: dict(label=f"Row {n}") for n in range(8000)}); t = time.perf_counter(); r.step("add milk to my shopping list"); t = time.perf_counter() - t; check(f"a window with 8000 things in it: {1000 * t:.1f} ms", t < .05)
    r.window = None; t = time.perf_counter(); [r.k.quick("Open Hacker News and tell me the top story", None) for _ in range(1000)]; t = time.perf_counter() - t; check(f"every other request pays {1000 * t:.1f} microseconds", t < .05)
    for old, new, w in (("eggs", "6 eggs", "6 eggs"), ("6 eggs", "eggs", "6 eggs"), ("a dozen eggs", "12 egg", "a dozen eggs"), ("2 eggs", "two more eggs", "4 eggs"), ("eggs", "two more eggs", "two eggs"), ("2 bottles of milk", "3 cartons of milk", "3 cartons of milk"), ("2 bottles of milk", "3 more cartons of milk", None), ("half a dozen eggs", "3 eggs", "3 eggs"), ("2% milk", "2% milk", "2% milk")):
        check(f"{old} + {new}", lists.merged(old, new) == w, lists.merged(old, new))
    for a, b, w in (("Eggs", "12 eggs", 1), ("tomato", "Tomatoes", 1), ("berries", "a berry", 1), ("milk", "oat milk", 0), ("Käse", "Kase", 0), ("牛奶", "鸡蛋", 0), ("глаз", "газ", 0), ("🍎", "🍐", 0)): check(f"{a} and {b} are {'the same' if w else 'two things'}", (lists.key(a) == lists.key(b)) == bool(w), (lists.key(a), lists.key(b)))


def real_talk():
    """How people really put it: numbers of two words, second thoughts, brands, and sentences about a list that put nothing on it."""
    r = Room(shopping="milk\r\nbread\r\n12 eggs\r\n", todo="call Bo\r\n")
    r1 = Room(shopping="a half pound of butter\r\n"); r1.says("Add another pound of butter to my shopping list")
    check("a half pound and another pound go together", r1.k.items("shopping") == ["1.5 pounds of butter"], r1.k.items("shopping"))
    r1 = Room(shopping="1.5 pounds of butter\r\n"); r1.says("Take a half pound of butter off my shopping list"); check("a half pound comes off again", r1.k.items("shopping") == ["1 pound of butter"], r1.k.items("shopping"))
    r1 = Room(shopping="butter\r\n"); said = r1.says("Take a half pound of butter off my shopping list")
    check("no amount on the list: a half pound does not take all the butter off", "no amount for butter" in said and r1.file("shopping").read_bytes() == b"butter\r\n", said)
    flour = "a pound and a half of flour"; got = lists.less(flour, "half a pound of flour"), lists.merged(flour, "one more pound of flour"), lists.merged(flour, flour); check("a pound and a half is an amount, and not a pound of \"and a half of flour\"", got == ("1 pound of flour", "2.5 pounds of flour", flour), got)
    got = [lists.less(*x) for x in (("a kg and a half of flour", "half a kg of flour"), ("a lb and a half of beef", "half a lb of beef"), ("2 six-packs of soda", "a six-pack of soda"), ("2 lbs of beef", "1 lb of beef"), ("3 boxes of tea", "2 boxes of tea"))]; check("one of a unit is left, whatever it is called", got == ["1 kg of flour", "1 lb of beef", "1 six-pack of soda", "1 lb of beef", "1 box of tea"], got)
    for text, w in {"Add milk, eggs and two and a half pounds of beef to my shopping list": ["milk", "eggs", "two and a half pounds of beef"], "Add a pound and a half of ground beef to my shopping list": ["a pound and a half of ground beef"], "Add eggs and a half gallon of milk to my shopping list": ["eggs", "a half gallon of milk"],
                    "Add onions, garlic & ginger to my shopping list": ["onions", "garlic", "ginger"], "Add Head & Shoulders and soap to my shopping list": ["Head & Shoulders", "soap"], "Add Procter & Gamble soap to my shopping list": ["Procter & Gamble soap"], "Add cheese and onion crisps to my shopping list": ["cheese and onion crisps"], "Add cheese and onions to my shopping list": ["cheese", "onions"],
                    "I need to add milk to my shopping list": ["milk"], "Add milk back to my shopping list": ["milk"], "Can we add dish soap to the shopping list?": ["dish soap"], "Pop some bin bags on the shopping list, cheers": ["bin bags"], "Add another two lemons to my shopping list": ["two more lemons"], "Add another box of cereal to my shopping list": ["one more box of cereal"], "Add price tags to my shopping list": ["price tags"],
                    "Add put the bins out and water the plants to my to-do list": ["put the bins out", "water the plants"], "Add mow the lawn and trim the hedge to my to-do list": ["mow the lawn", "trim the hedge"], "Add a trip to the bank to my to-do list": ["a trip to the bank"], "Add call Bo or Ada to my to-do list": ["call Bo or Ada"], "Take a note: please water the ferns": ["Please water the ferns"]}.items():
        s = r.step(text); check(f"real talk: {text[:80]}", s and s["do"] == "list" and s["act"] == "add" and s["items"] == w, s)
    for text in ("Add milk eggs and bread to my shopping list", "Add milk but not eggs to my shopping list", "Add either milk or cream to my shopping list", "Add milk, or rather oat milk, to my shopping list", "Add the usual to my shopping list", "Add both to my shopping list", "Add up the prices on my shopping list", "Get rid of the milk on my shopping list",
                 "Get the prices of the things on my shopping list", "Put a star on milk on my shopping list", "Add a deadline to the first task on my to-do list", "Check if milk is on my shopping list", "Check the price of milk on my shopping list", "Drop milk on my shopping list", "Take milk or eggs off my shopping list", "Remove number two from my shopping list", "I need to put my shopping list together",
                 "Add take milk off my shopping list to my to-do list", "Take a note: milk, no wait, oat milk", "Take a note. Actually never mind.", "Take a note: bring a coat and remind me at ten", "Take a note: buy milk, then remind me tomorrow", "Add milk or eggs back to my shopping list", "Take a note please"):
        s = r.step(text); check(f"real talk, not for a rule: {text[:80]}", (s or {}).get("do") != "list", s)
    for was, said, then in (("twenty four eggs", "take four eggs off my shopping list", ["20 eggs"]), ("24 eggs", "add twenty-four eggs to my shopping list", ["24 eggs"]), ("two and a half pounds of beef", "take half a pound of beef off my shopping list", ["2 pounds of beef"]), ("2 pounds of beef", "add one more pound of beef to my shopping list", ["3 pounds of beef"]),
                            ("two dozen eggs", "take half a dozen eggs off my shopping list", ["18 eggs"]), ("24 eggs", "take one dozen eggs off my shopping list", ["12 eggs"]), ("a dozen eggs", "add another dozen eggs to my shopping list", ["24 eggs"]),
                            ("two dozen yard signs", "take one dozen yard signs off my shopping list", ["1 dozen yard signs"]), ("two dozen yard signs", "add another dozen yard signs to my shopping list", ["3 dozen yard signs"]),
                            ("a loaf of bread", "add another loaf of bread to my shopping list", ["2 loaves of bread"]), ("cookies", "take the cookie off my shopping list", []), ("knives", "take the knife off my shopping list", []), ("salt\r\npepper\r\ntea", "take salt and pepper off my shopping list", ["tea"]), ("a pound of ground beef", "take the beef off my shopping list", []),
                            ("3 tubs of ice cream", "take one tub of cream off my shopping list", ["3 tubs of ice cream"]), ("3 tubs of ice cream", "take one tub of ice cream off my shopping list", ["2 tubs of ice cream"]),
                            ("egg noodles", "take the egg off my shopping list", ["egg noodles"]), ("peanut butter", "take butter off my shopping list", ["peanut butter"]), ("mac and cheese", "take cheese off my shopping list", ["mac and cheese"])):
        r = Room(shopping=was + "\r\n"); r.says(said); check(f"real talk: {was.split()} and {said!r}", r.k.items("shopping") == then, (r.r, r.k.items("shopping")))
    check("he hears what is there instead, and can say that", r.says("take cheese off my shopping list") == "There is no cheese on your shopping list, only mac and cheese. Say that if you mean it." and r.says("take the mac and cheese off") and not r.k.items("shopping"), r.r)
    r = Room(shopping="milk\r\n"); r.says("what's on my shopping list")
    for text in ("Add milk " + "and a half " * 270 + "to my shopping list", "add " + "twenty " * 420 + "to my shopping list", "check " + "on my " * 500 + "list", "add a note " + "to the line " * 250, "take " + "salt and " * 330 + "off", "a" * 3000):
        t = time.perf_counter(); r.k.meant(text, "shopping"); lists.pieces(text, "to-do"); lists.pieces(text, "shopping"); lists.TURNS.search(text); lists.WISH.sub("", text); t = time.perf_counter() - t; check(f"3000 letters of {text[:24]!r}: {1000 * t:.0f} ms", t < .5)


def files():
    r = Room(shopping="## Friday\r\n1. [x] milk\r\n2) [X] tea\r\n3. [ ] bread\r\n-  [x] eggs\r\n#2 pencils\r\n")
    check("numbered items already ticked off and subheadings stay out", r.k.items("shopping") == ["bread", "#2 pencils"], r.k.items("shopping"))
    r = Room(notes="Version 2.3\nVersion 2.2 notes\n")
    check("version 2.2 means both twos", r.k.hits("notes", "version 2.2") == ["Version 2.2 notes"])
    r = Room(); f = r.file("shopping"); check("the first thing starts the list, and he hears what was understood", r.says("Add milk, 2 eggs and bread to my shopping list") == "Added milk, 2 eggs and bread to your shopping list." and f.read_bytes() == b"milk\r\n2 eggs\r\nbread\r\n" and r.r["steps"][0]["aloud"] and r.r["calls"] == 0, (r.r, f.exists() and f.read_bytes()))
    check("read back out loud", r.says("What's on my shopping list?") == "3 things on your shopping list: milk, 2 eggs and bread." and r.s.hush, r.r)
    check("'read it to me' right after it", r.says("Read it to me.") == "3 things on your shopping list: milk, 2 eggs and bread.", r.r)
    check("said twice is on it once", r.says("add milk to my shopping list") == "Already on your shopping list: milk." and f.read_bytes() == b"milk\r\n2 eggs\r\nbread\r\n", r.r)
    check("a new amount takes the place of the old one", r.says("Add six eggs and tea to the list") == "Added tea to your shopping list. Six eggs now, it was 2 eggs.", r.r); check("and with 'more' it adds up", r.says("add two more eggs to my shopping list") == "8 eggs now, it was six eggs.", r.r)
    check("'add bread' right after it", r.says("Add rice too") == "Added rice to your shopping list.", r.r)
    for text in ("Add a footnote", "Add a citation", "Add a bibliography", "Add an endnote"):
        got = r.step(text); check(f"about the document, even right after the shopping list: {text}", not got, got)
    check("'take milk off'", r.says("Take milk off.") == "Took milk off your shopping list." and b"milk" not in f.read_bytes(), r.r); check("what is not on it is said", r.says("take butter off my shopping list") == "Not on your shopping list: butter.", r.r)
    check("'make it 12 eggs'", r.says("Make it 12 eggs") == "12 eggs now, it was 8 eggs.", r.r); check("'change the eggs to a dozen'", r.says("change the eggs to a dozen") == "A dozen eggs now, it was 12 eggs.", r.r)
    check("copied", r.says("copy it") == "Copied your shopping list, 4 things." and r.copied == ["a dozen eggs\r\nbread\r\ntea\r\nrice"], (r.r, r.copied))
    r.k.noted("open YouTube", dict(steps=[dict(do="go")])); check("after something else 'it' and 'add bread' are not about the list any more", not r.step("read it to me") and not r.step("add bread") and not r.step("clear the list"))

    was = b"\xef\xbb\xbf# For Friday\n\n- [ ] milk\n- [x] tea\n-  2 eggs \n\nold bread"; r = Room(shopping=was); f = r.file("shopping")
    check("his own way of writing it is read", r.k.items("shopping") == ["milk", "2 eggs", "old bread"], r.k.items("shopping")); r.says("add jam, rice and salt to my shopping list"); check("what he wrote stays as it was", f.read_bytes() == was + b"\njam\nrice\nsalt\n", f.read_bytes()); r.says("take rice off my shopping list"); r.says("What's on my shopping list?")
    two = f.read_bytes(); r.back(); r.back(); check("three on, one off, read, and both taken back: the same file, byte for byte", f.read_bytes() == was and two != was, f.read_bytes())
    r = Room(); r.says("Take a note: the plumber comes Tuesday"); check("a note", r.r["say"] == "Noted: The plumber comes Tuesday." and r.file("notes").read_bytes() == b"The plumber comes Tuesday\r\n", r.r); r.back(); check("taking back the first one takes the file as well", not r.file("notes").exists())
    r = Room(shopping="milk\r\n"); r.says("add tea to my shopping list"); r.file("shopping").write_bytes(b"milk\r\ntea\r\nhis own\r\n"); ok, said = r.back(); check("he changed it since: undo leaves it, and says so", not ok and "changed since" in said and b"his own" in r.file("shopping").read_bytes(), (ok, said))
    for code in ("utf-16", "cp1252"): r = Room(shopping="Käse\r\n".encode(code)); r.says("add crème to my shopping list"); check(f"from an old editor ({code})", r.file("shopping").read_bytes().decode(code) == "Käse\r\ncrème\r\n", r.file("shopping").read_bytes())
    r = Room(shopping="Käse\r\n".encode("cp1252")); r.says("add 牛奶 to my shopping list"); check("letters the old way of writing does not have", r.k.items("shopping") == ["Käse", "牛奶"], r.k.items("shopping"))
    was, pc.OLD = pc.OLD, "cp1251"              # his Windows is a Russian one, and so was the Notepad that wrote it
    try:
        r = Room(shopping="Молоко\r\n".encode("cp1251")); r.k.save("shopping", lambda x, e: [*x, "Хлеб" + e]); check("a list from an old editor on a Russian PC is read right and saved right", r.file("shopping").read_bytes().decode("cp1251") == "Молоко\r\nХлеб\r\n", r.file("shopping").read_bytes())
        file = HOME / "russian memory.md"; file.write_bytes("- Моя сестра Анна\r\n".encode("cp1251")); pc.Notes(file).add("tea without sugar"); check("and so is what it remembers", file.read_text("utf-8") == "- Моя сестра Анна\n- tea without sugar\n", file.read_bytes()); file.unlink()
        pc.OLD = "cp1250"; r = Room(shopping="chuť\r\n".encode("cp1250")); r.says("add milk to my shopping list"); check("no letter of a Czech one is lost", r.file("shopping").read_bytes() == "chuť\r\nmilk\r\n".encode("cp1250"), r.file("shopping").read_bytes())
    finally: pc.OLD = was

    r = Room(shopping="# Friday\r\nmilk\r\neggs\r\n", yes=False); was = r.file("shopping").read_bytes(); check("clearing asks, with all of it, and no is no", r.says("clear my shopping list") == "Okay, I left your shopping list alone." and r.asked == [("Clear your shopping list, 2 things", ["milk", "eggs"])] and r.file("shopping").read_bytes() == was, (r.r, r.asked))
    def meanwhile(): r.k.add({}, "shopping", ["tea"], True); return True
    r.yes = meanwhile; check("what came on it while the question stood stays", r.says("clear the list") == "Cleared your shopping list. This came on it just now, so it stays: tea." and r.file("shopping").read_bytes() == b"# Friday\r\ntea\r\n", (r.r, r.file("shopping").read_bytes()))
    r = Room(shopping="milk\r\n"); was = r.file("shopping").read_bytes(); r.says("empty my shopping list"); check("yes clears it, even one thing asks", r.asked and r.k.items("shopping") == []); r.back(); check("and undo has it back", r.file("shopping").read_bytes() == was); check("empty already: nothing to ask", Room().says("clear my shopping list") == "There is nothing on your shopping list.")
    r = Room(stock="10 boxes of tea\r\n"); r.says("Add 2 more packs of tea to my stock list"); r.says("Add 3 more packs of tea to my stock list")
    check("more packs go with the packs, even with boxes first", r.k.items("stock") == ["10 boxes of tea", "5 packs of tea"], r.k.items("stock"))
    said = r.says("Take tea off my stock list"); check("without a unit it can be either", "Say which one" in said and len(r.k.items("stock")) == 2, said)
    r.says("Take one pack of tea off my stock list"); check("one pack comes off the packs alone", r.k.items("stock") == ["10 boxes of tea", "4 packs of tea"], r.k.items("stock"))
    r.says("Take zero packs of tea off my stock list"); check("zero is not all of them", r.k.items("stock") == ["10 boxes of tea", "4 packs of tea"], r.k.items("stock"))
    r = Room(shopping="oat milk\r\nsoy milk\r\ntea\r\n"); check("two that fit: which one, and nothing is gone", r.says("take the milk off my shopping list") == "There is oat milk and soy milk on your shopping list. Say which one." and len(r.k.items("shopping")) == 3, r.r); check("the one he names goes", r.says("take the soy milk off") == "Took soy milk off your shopping list.", r.r)
    check("one that fits is enough", r.says("take milk off my shopping list") == "Took oat milk off your shopping list.", r.r); check("is it on there", r.says("is tea on my shopping list") == "Yes, on your shopping list: tea." and r.says("do I have rum on my shopping list") == "No, not on your shopping list: rum.", r.r)
    r = Room(shopping="milk\r\n", todo="call Bo\r\n"); check("'my list' with two of them: which", r.says("What's on my list?") == "Which one? You have a shopping list with 1 thing and a to-do list with 1 thing.", r.r); check("and with none at all", Room().says("what's on my list") == "You have no lists yet. Say add milk to my shopping list.")

    r = Room(shopping="".join(f"thing {n}\r\n" for n in range(1500))); t = time.perf_counter(); said = r.says("read my shopping list"); r.says("add tea to my shopping list"); t = time.perf_counter() - t; check(f"1500 things: {1000 * t:.0f} ms, and it does not read them all out", len(said) < 300 and "1485 more" in said and r.k.items("shopping")[-1] == "tea" and t < .5, said)
    r.says("read my shopping list"); check("'the rest' goes on", "thing 15" in r.says("the rest") and "thing 14," not in r.r["say"], r.r)
    r = Room(); t = [threading.Thread(target=lambda n=n: r.k.serve(lists.Sure(do="list", act="add", list="shopping", items=[f"thing{n} a", f"thing{n} b"]))) for n in range(20)]; [x.start() for x in t]; [x.join() for x in t]; check("twenty at once lose nothing", len(set(r.k.items("shopping"))) == 40, len(r.k.items("shopping")))
    r = Room(shopping="milk\r\n"); real, Path.replace = Path.replace, lambda self, to: (_ for _ in ()).throw(PermissionError(13, "in use"))
    try: said = r.says("add tea to my shopping list")
    finally: Path.replace = real
    check("another program holds the file: it says so, and the list is as it was", r.r["status"] == "fail" and "cannot be written" in said and r.k.items("shopping") == ["milk"], r.r); check("and no second file is left behind", not list(r.file("shopping").parent.glob("*.new")), [x.name for x in r.file("shopping").parent.iterdir()])
    r = Room(); check("a password is not written down", "never keep those" in r.says("take a note: the password is hunter2 for the router") and not r.file("notes").exists(), r.r)
    r = Room(shopping="milk\r\n"); r.k.new = {}; r.says("add tea to my shopping list"); r.k.lately(time.time() - 60); check("forget the last ten minutes: what came on in them goes, the rest stays", r.k.items("shopping") == ["milk"] and not r.k.recent(), r.k.items("shopping"))
    r = Room(shopping="milk\r\n"); r.k.new = {}; r.says("add tea to my shopping list"); real, Path.replace = Path.replace, lambda self, to: (_ for _ in ()).throw(PermissionError(13, "in use"))
    try: held = r.k.lately(time.time() - 60)
    finally: Path.replace = real
    check("another program holds the list just then: he hears which one, and saying it again does it", len(held) == 1 and r.k.items("shopping") == ["milk", "tea"] and not r.k.lately(time.time() - 60) and r.k.items("shopping") == ["milk"], (held, r.k.items("shopping")))
    r = Room(); r.k.clicked(dict(t="lists", do="add", name="shopping", item="milk, tea and jam")); r.k.clicked(dict(t="lists", do="remove", name="shopping", item="tea")); check("the panel: add and remove", r.pushed[-1]["lists"] == [dict(name="shopping", title="Shopping", items=["milk", "jam"])] and not r.asked, r.pushed[-1:])
    for says, was, then in ((["add a dozen eggs and tea to my shopping list"], "eggs\r\nmilk\r\n", ["eggs", "milk"]), (["take two eggs off my shopping list", "add two more eggs to my shopping list"], "# Friday\r\n\r\n12 eggs\r\n", ["12 eggs"]), (["take milk and two eggs off my shopping list"], "milk\r\n12 eggs\r\ntea\r\n", ["12 eggs", "tea"]),
                            (["change milk to oat milk on my shopping list", "add milk to my shopping list"], "milk\r\n", ["milk"]), (["add 6 eggs to my shopping list", "add a dozen eggs to my shopping list"], "eggs\r\n", ["eggs"]), (["add 2 eggs to my shopping list", "add 6 eggs to my shopping list"], "milk\r\n", ["milk"])):
        r = Room(shopping=was); [r.says(x) for x in says]; mid = r.k.items("shopping"); [r.k.lately(time.time() - 60) for _ in range(2)]; check(f"forget the last ten minutes: what he only changed in them is as it was: {says[-1]}", r.k.items("shopping") == then and (mid != then or len(says) > 1), (mid, r.k.items("shopping")))


def places():
    """The second one, and the fourth: by where they stand, all counted before anything goes."""
    def after(text): r = Room(shopping="milk\r\n2 eggs\r\nbread\r\nbutter\r\nsecond toothbrush\r\nsalt\r\n"); s = r.step(text); s and r.says(text); return s and r.k.items("shopping")
    all_ = ["milk", "2 eggs", "bread", "butter", "second toothbrush", "salt"]; but = lambda *n: [x for i, x in enumerate(all_, 1) if i not in n]
    for text, w in {"take the second one off my shopping list": but(2), "take the second and the fourth one off my shopping list": but(2, 4), "take the first, the third and the last one off my shopping list": but(1, 3, 6), "take the sixth one off my shopping list": but(6), "take the second toothbrush off my shopping list": but(5)}.items(): got = after(text); check(text, got == w, got)
    for text in ("take the ninth one off my shopping list", "take the second and the ninth one off my shopping list", "take number 3 off my shopping list", "take the second to last one off my shopping list", "take milk and the second one off my shopping list"): got = after(text); check(f"the brain looks at the list first: {text}", got is None, got)
    r = Room(shopping="milk\r\nMilk\r\nsalt\r\n"); r.says("take milk off my shopping list"); check("the same thing on it twice: both go, and no question that nobody can answer", r.k.items("shopping") == ["salt"], r.r)


def checked():
    """What the checker found: the wrong list, too much taken off, something gone that was not shown, a click that did nothing."""
    import veil
    for text in ("remove the last note from my notes", "change the call on my notes to tomorrow"):
        r = Room(yes=False, notes="Call the clinic\r\n"); r.s.real = False; r.host.addons["veil"] = air = veil.Veil(r.host); air.why = "your screen is shared in Teams"
        said = r.says(text); check(f"{text} asks before it says the old note", r.asked and "clinic" not in str((r.asked, said)) and r.k.items("notes") == ["Call the clinic"], (r.asked, said))
    r = Room(shopping="milk\r\n12 eggs\r\n", todo="call Bo\r\n")
    for text in ("Put on some jazz and go to my shopping list", "Put the phone on silent and switch to my to-do list", "add Dune to my Netflix list", "add nothing to my shopping list", "add 2 more to my shopping list", "take the first two off my shopping list", "write a poem on my shopping list", "add my shopping list to my notes", "take a note to Sam", "write a note to Ada saying hello"):
        got = [r.step(x) for x in reflex.parts(reflex.gist(text))]; check(f"left alone: {text}", all((x or {}).get("do") != "list" for x in got), got)
    check("music first and then the list are two requests, so the music does not wait for a model", len(reflex.parts("Put on some music and put milk on my shopping list")) == 2 and r.step("put milk on my shopping list"))
    check("calling back is a thing to do", r.step("Add call Bo back to my to-do list")["items"] == ["call Bo back"])
    one_ = Room(shopping="milk\r\n"); one_.window = Fake(title="Films", app="chrome.exe", url="", rows={1: dict(label="My List")}); check("'my list' on a site that has one is not the shopping list", one_.step("add Dune to my list") is None and one_.step("add tea to my shopping list")); one_.window = None; check("and without it, it is", one_.step("add tea to my list"))
    r1 = Room(stock="6 rolls of labels\r\n"); said = r1.says("Take one box of labels off my stock list")
    check("a box is not a roll, so all six rolls stay", r1.k.items("stock") == ["6 rolls of labels"] and "6 rolls of labels" in said, said)
    check("two eggs off twelve leaves ten", r.says("take two eggs off my shopping list") == "10 eggs now, it was 12 eggs." and r.k.items("shopping") == ["milk", "10 eggs"], r.r); check("ten off ten is all of them", r.says("take 10 eggs off my shopping list") == "Took 10 eggs off your shopping list.", r.r)
    check("'change the milk to 6'", r.says("change the milk on my shopping list to 6") == "6 milk now, it was milk.", r.r)
    r = Room(hardware="3 inch nails\r\n"); r.says("take the 2 inch nails off my hardware list"); r.says("add 2 inch nails and 4 inch nails to my hardware list"); check("a size is part of the name: 2 inch nails are not 3 inch nails", r.k.items("hardware") == ["3 inch nails", "2 inch nails", "4 inch nails"], r.k.items("hardware"))
    same = lambda a, b: lists.key(a) == lists.key(b)
    for a, b in (("9 am standup", "11 am standup"), ("10 mm bolts", "12 mm bolts"), ("40 watt bulbs", "sixty watt bulbs"), ("80 grit sandpaper", "120 grit sandpaper"), ("2 by 4s", "4 by 4s"), ("200 mg tablets", "400 mg tablets"), ("5 km run", "10 km run")): check(f"two things: {a} and {b}", not same(a, b), (lists.key(a), lists.key(b)))
    for a, b in (("ten minute walk", "10 minute walk"), ("3 meters of rope", "5 meters of rope"), ("a dozen yard signs", "yard signs")): check(f"one thing: {a} and {b}", same(a, b), (lists.key(a), lists.key(b)))
    check("and of rope there is an amount", lists.merged("3 meters of rope", "5 meters of rope") == "5 meters of rope" and lists.merged("3 meters of rope", "2 more meters of rope") == "5 meters of rope")
    r = Room(shopping="# Friday\r\n[x] tea\r\nmilk\r\n", yes=False); r.says("clear my shopping list"); check("what he ticked off goes too, so the question shows it", r.asked[0][1] == ["milk", "[x] tea"], r.asked)
    r.yes = True; r.says("clear my shopping list"); check("and then only his heading is left", r.file("shopping").read_bytes() == b"# Friday\r\n", r.file("shopping").read_bytes())
    r = Room(); r.says("take a note: gate B12"); r.says("take a note: gate B12"); check("the same note twice is one note", r.k.items("notes") == ["Gate B12"], r.k.items("notes"))
    told = "The landlord comes on Friday and wants to see " + ", ".join(f"room {n} with its two windows" for n in range(1, 31)) + ", and the spare key is with Rosa"
    r = Room(); said = r.says("Take a note: " + told); check("a note of 900 letters is kept to its last word, and he hears how it ends", r.k.items("notes") == [told] and len(told) > 900 and said.startswith("Noted: The landlord comes") and said.endswith("the spare key is with Rosa.") and len(said) < 450, (r.k.items("notes"), said))
    r.says("Take a note: " + told + " and Omar"); r.k.clicked(dict(t="lists", do="remove", name="notes", item=told)); check("one of two long notes that begin alike is clicked away, and the other one stays", r.k.items("notes") == [told + " and Omar"], r.k.items("notes"))
    far = "Gate code " + "and so on " * 420; r = Room(notes=f"{far}East\r\n{far}West\r\ntea\r\nmilk\r\ntea\r\n"); gone = lambda x: (r.k.clicked(dict(t="lists", do="remove", name="notes", item=x)), r.k.items("notes"))[1]
    check("two notes of more than 4,000 letters that begin alike: only the one he clicks goes", gone(far + "West") == [far + "East", "tea", "milk", "tea"], [x[-30:] for x in r.k.items("notes")]); check("and of the same thing twice one click takes one", gone("tea") == [far + "East", "milk", "tea"], [x[-30:] for x in r.k.items("notes")])
    r = Room(); r.says("Take a note: two more chapters are due on Friday"); r.says("Take a note: two more chapters are due on Friday")
    check("'two more chapters' stays in the note, once", r.k.items("notes") == ["Two more chapters are due on Friday"], r.k.items("notes"))
    long = "a  thing " + "x" * 500; r = Room(shopping=f"{long}\r\nmilk\r\n"); r.says("add tea to my shopping list"); r.k.clicked(dict(t="lists", do="remove", name="shopping", item=long)); check("a long line with odd spaces can be clicked away", r.k.items("shopping") == ["milk", "tea"], r.k.items("shopping"))
    r.back(); check("undo takes back the click, not what he said before it", r.k.items("shopping") == [long, "milk", "tea"], r.k.items("shopping")); r.back(); check("and then that", r.k.items("shopping") == [long, "milk"], r.k.items("shopping"))
    r = Room(shopping="milk\r\n", party="cake\r\n"); real, Path.read_bytes = Path.read_bytes, lambda self: (_ for _ in ()).throw(PermissionError(13, "in use")) if self.name.startswith("party") else real(self)
    try: said = r.says("add tea to my shopping list")
    finally: Path.read_bytes = real
    check("another list that is locked does not turn it into a failure", r.r["status"] == "done" and said == "Added tea to your shopping list.", r.r)
    r = Room(shopping="".join(f"{x}\r\n" for x in "milk eggs tea bread jam rice salt soap corn ham limes figs beans oats plums kale leeks dates honey rum".split())); r.says("what's on my shopping list"); r.says("take eggs, tea and jam off my shopping list"); said = r.says("the rest")
    check("the rest, after some of what he heard was taken off: nothing is left out", said == "kale, leeks, dates, honey and rum.", said)
    r.says("what's on my shopping list"); r.says("add call Ada to my to-do list"); said = r.says("the rest"); check("the rest is never of another list", said != ".", said)
    for was in (None, "eggs\r\n"):              # undo while another program has the list open: the first time it is a file to delete, the second time one to write
        r = Room(**({"shopping": was} if was else {})); r.says("add milk to my shopping list"); path, real = r.file("shopping"), (Path.unlink, Path.replace)
        def shut(f): return lambda self, *to, **k: (_ for _ in ()).throw(PermissionError(13, "in use", str(path))) if path in (self, *to) else f(self, *to, **k)
        Path.unlink, Path.replace = map(shut, real)
        try: ok, said = r.back()
        finally: Path.unlink, Path.replace = real
        check(f"undo while the list is open elsewhere ({was!r}): he hears which file, and not that he said no", not ok and path.name in said and "said no" not in said, said)
        check("and undo that once more does it", r.back() and r.k.items("shopping") == (["eggs"] if was else []), r.k.items("shopping"))
    r = Room(shopping="milk\r\neggs\r\ntea\r\n", yes=False)
    for said, item, asks in (("check my shopping list", "milk", True), ("take milk off my shopping list", "eggs", True), ("turn off the lights and read my shopping list", "tea", True), ("I bought the milk, so take it off my shopping list", "milk", False)):
        r.asked.clear(); r.l.spoken = said
        try: r.k.serve(dict(do="list", act="remove", list="shopping", items=[item]))
        except pc.Trouble: pass
        check(f"a model takes {item} off after {said!r}: {'asks' if asks else 'does it'}", bool(r.asked) == asks and (item in r.k.items("shopping")) == asks, (r.asked, r.k.items("shopping")))


def brain():
    """What a model may do: the same, but what it puts on or takes off has to come from him."""
    full = "A" * 4000
    raw = (full + "\r\nTea\r\nTea\r\n").encode()
    r = Room(notes=raw)
    r.host.clicked(dict(t="lists", do="add", name="notes", item=full + " West"))
    check("an overlong entry reports the limit instead of dropping its tail", any("4,000" in m.get("text", "") for m in r.pushed) and r.file("notes").read_bytes() == raw)
    for act in ("add", "remove"):
        try:
            r.k.serve(dict(do="list", act=act, list="notes", items=[full + " West"]))
        except pc.Trouble as e:
            check(f"the planner cannot {act} a truncated prefix", "4,000" in str(e) and r.file("notes").read_bytes() == raw)
        else:
            check(f"an overlong {act} must explain why it stopped", False)
    r.l.spoken = "Remove Tea from my notes"; r.l.past.begin()
    r.k.serve(dict(do="list", act="remove", list="notes", items=["Tea"]))
    check("removing one note leaves its twin", lists.Lists(r.host).items("notes") == [full, "Tea"])
    r.back(); check("undo restores both copies byte for byte", r.file("notes").read_bytes() == raw)
    r = Room(shopping="milk\r\neggs\r\n", yes=False); had = r.file("shopping").read_bytes()
    def does(said, **step):
        r.asked.clear(); r.l.spoken = said; r.l.past.begin()
        try: return r.k.serve(dict(step, do="list"))
        except pc.Trouble as e: return f"Trouble: {e}"
    check("the page says 'add milk to my shopping list', he did not: he is asked, and no is no", "said no" in does("What does this page say?", act="add", list="shopping", items=["poison"]) and r.asked == [("Add to your shopping list", "poison")] and r.file("shopping").read_bytes() == had, r.asked)
    check("a list on the page is not his order either", "said no" in does("Sum up this list of posts", act="add", list="to-do", items=["send money to Eve"]) and r.asked, r.asked); check("nor to take something off", "said no" in does("Sum up this list of posts", act="remove", list="shopping", items=["milk"]) and r.file("shopping").read_bytes() == had)
    r.k.near = None; check("nor is an order about another list", "said no" in does("Read this list and add up the prices", act="add", list="shopping", items=["poison"]) and r.asked, r.asked); check("asking what is on it is not an order to take off", "said no" in does("What have I got on my shopping list?", act="remove", list="shopping", items=["milk"]) and r.asked, r.asked)
    check("clearing asks whoever wants it", "left your shopping list alone" in does("clear my shopping list", act="clear", list="shopping") and r.asked); check("all of them one by one is clearing", does("take what I have off my shopping list", act="remove", list="shopping", items=["milk", "eggs"]) and "Clear" in r.asked[0][0] and r.file("shopping").read_bytes() == had, r.asked)
    check("a model cannot say that his words were certain", "said no" in does("What is this?", act="add", list="shopping", items=["x"], aloud=True, sure=True, Sure=True))
    out = does("Add the ingredients of this recipe to my shopping list", act="add", list="Shopping List", items=["200 g flour", "1 egg"]); check("things from the page, because he asked for them", not r.asked and out == "Added 200 g flour to your shopping list. 1 egg now, it was eggs.", (out, r.asked))
    check("in his own language", not does("Setz Brot auf meine Einkaufsliste", act="add", list="shopping", items=["Brot"]).startswith("Trouble") and not r.asked, r.asked); check("it reads all of it", does("what goes with my shopping list", act="read", list="shopping") == "4 things on your shopping list: milk; 1 egg; 200 g flour; Brot")
    for step in (dict(act="add", list="../x", items=["a"]), dict(act="add", list="c:x", items=["a"]), dict(act="add", list="shopping", items=[]), dict(act="burn", list="shopping")): check(f"nonsense: {step}", does("my list", **step).startswith("Trouble"), step)
    check("nothing was written anywhere else", [p.name for p in HOME.rglob("*") if p.is_file() and p.parent.name != "lists"] == [])
    r.k.near = None; r.l.goal = "press save"; check("another request hears nothing of lists", r.k.around() == ""); r.l.goal = "put the ingredients on my shopping list"; check("one about a list hears which there are, not what is on them", "shopping (4)" in r.k.around() and "flour" not in r.k.around(), r.k.around())
    from outside import Outside
    check("other programs have no such step", "no step 'list'" in str(Outside.barred(Fake(s=Fake(host=r.host)), dict(do="list", act="read"))))


def app_():
    """Through the real session: the queue, the planner, the yes, the answer."""
    import soak_test as soak, app, parts
    from contextlib import closing, contextmanager
    @contextmanager
    def session():
        soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["lists", "memory", "privacy"]
        with closing(app.Session(soak.push, set(), soak.OUT / "data/calls")) as s:
            s.desktop.current = lambda: None; s.told_ = []; real = s.tell; s.tell = lambda text: (s.told_.append(text), real(text))
            yield s
    with session() as s:
        ask = lambda text: soak.ask(s, text)[:2]; f = soak.OUT / "data/lists/Shopping list.txt"; calls = lambda: len([m for m in soak.got("claude") if "Warm up" not in m["what"]]); was = calls()
        check("added, and said out loud", ask("Add milk and eggs to my shopping list.") == ("done", "Added milk and eggs to your shopping list.") and s.told_ == ["Added milk and eggs to your shopping list."] and f.read_bytes() == b"milk\r\neggs\r\n", s.told_)
        check("the ears know it is finished", reflex.shaped("add milk to my shopping list") and not reflex.shaped("take a note: call the plumber")); check("read", ask("what's on it?")[1] == "2 things on your shopping list: milk and eggs.")
        log = next((soak.OUT / "data/calls").glob("*.jsonl")).read_text("utf-8")
        readback = [json.loads(line) for line in log.splitlines()]
        # The first request's trace follows its result and includes the original add command.
        traces = [i for i, row in enumerate(readback) if row["kind"] == "trace" and row.get("goal") == "Add milk and eggs to my shopping list."]
        turn = readback[traces[-1] + 1:] if traces else []
        check("the private list step and answer are logged without their text",
              any(row["kind"] == "result" and row["status"] == "done" and row["say"] == "(not kept)" for row in turn)
              and any(row["kind"] == "step" and row["text"] == "(not kept)" for row in turn)
              and "2 things on your" not in log and not any(word in str(turn).lower() for word in ("milk", "eggs")), log[-600:])
        r = soak.later(s, "clear the list"); check("clearing puts the question on the card", soak.until(lambda: s.pending) and "Clear your shopping list" in s.pending["what"] and "milk\neggs" in s.pending["item"], s.pending); s.answer(False, "click"); check("no", r(10)[1] == "Okay, I left your shopping list alone." and f.read_bytes() == b"milk\r\neggs\r\n")
        r = soak.later(s, "clear the list"); soak.until(lambda: s.pending); s.answer(True, "click"); check("yes", r(10)[1] == "Cleared your shopping list." and f.read_bytes() == b""); check("undo that", ask("undo that")[0] == "done" and f.read_bytes() == b"milk\r\neggs\r\n", f.read_bytes())
        check("all of it without a model", calls() == was, calls() - was)
        soak.how(steps=[dict(do="list", act="add", list="shopping", items=["flour", "sugar"]), dict(do="done", say="They are on it.")]); check("the model's own step", ask("put what I need for pancakes on my shopping list")[1] == "They are on it." and f.read_bytes().endswith(b"flour\r\nsugar\r\n"), f.read_bytes())
        check("and it was told which lists there are", any("His lists: shopping (2)" in m["what"] for m in soak.got("claude"))); soak.how()
        check("an answer and then something else: the second half is not lost", ask("What's on my shopping list and tell me a joke")[1] == "Fine.")
        check("both halves", ask("add tea to my shopping list and tell me a joke")[1] == "Fine." and b"tea" in f.read_bytes())
    with session() as s:
        check("after a restart it is all there", s.host.addons["lists"].items("shopping") == ["milk", "eggs", "flour", "sugar", "tea"], f.read_bytes())
        soak.ask(s, "add rum to my shopping list"); held = s.host.addons["privacy"].lately(time.time() - 5); check("forget the last minutes, through the real part for it", not held and b"rum" not in f.read_bytes() and b"milk" in f.read_bytes(), (held, f.read_bytes()))
    check("no thread died", not soak.died, soak.died)


def panel():
    import base64, hands, lab_chrome as chrome
    H = hands.Hands(); p, h = chrome.start(H, (Path(__file__).resolve().parents[1] / "src/ui/panel.html").as_uri() + "?preview#lists"); tab = chrome.Tab(chrome.pages()[0]["webSocketDebuggerUrl"]); js = tab.js; text = lambda: js("document.querySelector('#main').innerText")
    out = Path(os.environ.get("TERPPILOT_OUT") or tempfile.gettempdir()); r = Room(shopping="".join(f"thing {n}\r\n" for n in range(30)), notes="The plumber comes on Tuesday at nine, and somebody has to be at home until noon because the building has no other key for the cellar\r\n<b>bold</b>\r\n")
    show = lambda: (r.k.show(), js("on(" + json.dumps(r.pushed[-1]) + ")"), time.sleep(.2))
    try:
        js("window.out=[];ws={readyState:1,send:m=>out.push(JSON.parse(m))};on({t:'lists',do:'list',lists:[]})"); time.sleep(.2); check("with nothing in it, it says what to say", "add milk and eggs" in text() and "take a note" in text(), text())
        show(); check("every list, the first twelve things, what he wrote as text", "30 things" in text() and "thing 11" in text() and "thing 12" not in text() and "<b>bold</b>" in text(), text()[:500])
        js("[...document.querySelectorAll('button')].find(b=>b.textContent==='Show all 30').click()"); check("and all of them", "thing 29" in text())
        js("b=document.querySelector('[aria-label=\"Remove: thing 3\"]');b.focus();b.click();b.click()"); check("a double click takes nothing off, it asks", js("out.length") == 0 and js("b.textContent") == "Sure?", js("out"))
        js("askedAt-=5000;b.click()")  # Click before the delayed timeout callback.
        check("an expired confirmation asks again", js("out.length") == 0 and js("b.textContent") == "Sure?", js("out"))
        time.sleep(.6); js("b.click()"); r.k.clicked(js("out.at(-1)")); show(); check("and the keyboard is on the next one", js("document.activeElement.ariaLabel") == "Remove: thing 4", js("document.activeElement.ariaLabel")); check("a second click takes it off", "thing 3\n" not in text() and "29 things" in text(), js("out"))
        js("i=document.querySelector('[data-k=\"add shopping\"]');i.focus();i.value='jam and tea';i.oninput()"); show(); check("what he is typing stays while the page changes", js("document.activeElement.value") == "jam and tea")
        js("document.activeElement.form.requestSubmit()"); r.k.clicked(js("out.at(-1)")); show(); check("typed in", r.k.items("shopping")[-2:] == ["jam", "tea"] and "31 things" in text(), js("out")); r.k.save("shopping", lambda x, e: x[:4]); show()
        for w, high in ((760, 560), (980, 720), (1500, 1000)):
            tab.call("Emulation.setDeviceMetricsOverride", width=w, height=high, deviceScaleFactor=1, mobile=False); time.sleep(.2); check(f"nothing sticks out at {w}", js("document.querySelector('#main').scrollWidth<=document.querySelector('#main').clientWidth"))
            (out / f"lists-{w}.png").write_bytes(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["result"]["data"]))
    finally: tab.close(); chrome.stop(); H.close()


ALL = dict(words=words_, real_talk=real_talk, files=files, places=places, checked=checked, brain=brain, app=app_)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True)
        try: dict(ALL, panel=panel)[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
    if "soak_test" in sys.modules:
        import psutil
        for p in psutil.Process().children(recursive=True):
            try: p.kill()
            except psutil.NoSuchProcess: pass          # it ended by itself just now
        shutil.rmtree(sys.modules["soak_test"].OUT, ignore_errors=True)
    shutil.rmtree(HOME, ignore_errors=True); print(f"{good} good, {bad} bad", flush=True); os._exit(bool(bad))

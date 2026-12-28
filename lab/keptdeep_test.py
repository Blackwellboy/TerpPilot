"""What he had written down is still there: his lists and his saved texts, under odd input. No model, no window, no sound.

Lists: many made-up files are changed at random and compared with a plain model of what should stand there; every line that was not
meant stays byte for byte, and "undo" puts back the very same bytes. Amounts add up and come apart again. Items with "and" or a comma inside stay whole.
Saved texts: whatever is saved comes back out of the file the same, a name inside a longer name does not win over it,
and a file that is broken off halfway is never written over.

    python lab/keptdeep_test.py
"""
from here import LAB, ROOT
import os, random, shutil, sys, tempfile, threading
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lists, pc, styles, undo
HOME, good, bad, backs = Path(tempfile.mkdtemp(prefix="keptdeep-")), 0, 0, []
os.fsync = lambda f: None                   # hundreds of small files: that they reach the disk is not what is tested here
undo.note = lambda host, kind, what, back, **k: backs.append(back)          # the way back of the last change, to call it here


def check(name, got, want=True):
    global good, bad
    ok = got == want
    good, bad = good + ok, bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n        got  {str(got)[:500]!r}\n        want {str(want)[:500]!r}", flush=True)


def every(name, wrong):
    """One line for many cases: the first few that went wrong, if any did."""
    check(name, list(wrong)[:4], [])


def trouble(do):
    try:
        do()
    except pc.Trouble as e:
        return str(e)
    return ""


class Room:
    n = 0

    def __init__(self, was=None, name="shopping"):
        Room.n += 1
        self.data, self.asked, self.pushed = HOME / str(Room.n), [], []
        self.host = Fake(data=self.data, said="", private=lambda: None, push=lambda **k: self.pushed.append(k), owner=lambda x: None, approve=lambda what, *a, **k: self.asked.append(what) or True, terppilot=Fake(past=None, goal=""))
        self.k = lists.Lists(self.host)
        self.file = self.k.path(name)
        if was is not None:
            self.file.parent.mkdir(parents=True)
            self.file.write_bytes(was if isinstance(was, bytes) else was.encode())

    def do(self, act, *items, on="shopping", **more):
        step = lists.Sure(do="list", act=act, list=on, items=list(items), **more)
        return self.k.serve(step) or step["said"]

    has = property(lambda self: self.k.items("shopping"))


# ---- lists -------------------------------------------------------------------
def spoken():
    S, T, N = lists.SHOPPING, lists.TODO, lists.NOTES
    for name, said, want in (
        (S, "salt and pepper chips and milk", ["salt and pepper chips", "milk"]), (S, "peanut butter and jelly and ham and cheese", ["peanut butter and jelly", "ham and cheese"]), (S, "fish and chips, and beer", ["fish and chips", "beer"]),
        (S, "Salt And Pepper and Gin and Tonic", ["Salt and Pepper", "Gin and Tonic"]), (S, "1.5 liters of milk and 2,5 kg of flour", ["1.5 liters of milk", "2,5 kg of flour"]), (S, "small and large bags, tea", ["small and large bags", "tea"]),
        (S, "milk; eggs; and also bread plus jam as well as tea", ["milk", "eggs", "bread", "jam", "tea"]), (S, "candy and sandwiches", ["candy", "sandwiches"]), (S, "brandy, almonds", ["brandy", "almonds"]),
        (S, "some more milk, the bread, an apple and a few plums", ["milk", "bread", "apple", "a few plums"]), (S, "crème fraîche and 牛奶", ["crème fraîche", "牛奶"]), (S, "milk. Eggs. And bread.", ["milk", "eggs", "bread"]),
        (T, "call mom and dad and pay the rent", ["call mom and dad", "pay the rent"]), (T, "wash and dry the car", ["wash and dry the car"]), (T, "talk to Dr. Smith and Bob", ["talk to Dr. Smith and Bob"]), (T, "taxes and laundry", ["taxes", "laundry"]),
        (T, "buy bread and butter, then call Bo", None), (N, "milk, eggs and what Bo said", None), (N, "gate B12, seat 14 and row 3", ["Gate B12, seat 14 and row 3"]), ("movie", "Fast and Furious", None), ("movie", "Alien, Dune", ["Alien", "Dune"]),
        (S, "", None), (S, " ,.; ", None), (S, "and", ["and"]), (S, "milk, this", None), (S, "one two three four five six", None)):
        got = lists.pieces(said, name)
        if said.startswith("buy bread") or said == "and":           # only that nothing is lost: how it is cut is open
            got, want = bool(got) and all(w in " ".join(got) for w in said.replace(",", "").replace("then ", "").split()), True
        elif said.startswith("milk, eggs and what"):
            got, want = got, ["Milk, eggs and what Bo said"]
        check(f"{name}: {said[:60]!r}", got, want)
    dice, wrong = random.Random(41), []
    goods = ["milk", "salt and pepper", "2 eggs", "a dozen eggs", "oat milk", "mac and cheese", "Käse", "1.5 liters of juice", "half and half", "牛奶", "3 inch nails", "hot and cold packs"]
    for _ in range(400):
        some = dice.sample(goods, dice.randint(1, 5))
        said = some[0] + "".join(dice.choice([", ", " and ", ", and ", " plus ", "; "]) + x for x in some[1:])
        if lists.pieces(said, S) != some:
            wrong.append((said, lists.pieces(said, S)))
    every("400 made-up sentences: every item comes out whole, in the order he said them", wrong)
    every("cleaned twice is cleaned once", [x for x in ("- [ ] milk.", "* the tea", "•  some   more jam!", "[x] rice", "an a cappella song", "## a # b", " , ;: ") for shop in (0,) if lists.clean(lists.clean(x, shop), shop) != lists.clean(x, shop)])


def amounts():
    for old, new, want in (("a dozen eggs", "half a dozen more eggs", "18 eggs"), ("1.5 l milk", "1,5 more l milk", "3 l milk"), ("0.1 kg salt", "0.2 more kg salt", "0.3 kg salt"), ("1 bottle of milk", "2 more bottles of milk", "3 bottles of milk"),
                           ("2 eggs", "two eggs", "2 eggs"), ("500g flour", "500 g of flour", "500g flour"), ("a couple of eggs", "2 more eggs", "4 eggs"), ("2 kg flour", "3 more bags of flour", None), ("2 eggs", "2 bags of eggs", "2 bags of eggs")):
        check(f"{old} + {new}", lists.merged(old, new), want)
    for old, want, left in (("a dozen eggs", "2 eggs", "10 eggs"), ("1.5 l milk", "1 l milk", "0.5 l milk"), ("2 bottles of milk", "1 milk", None), ("2 eggs", "2 eggs", None), ("2 eggs", "3 eggs", None), ("eggs", "2 eggs", None), ("12 eggs", "eggs", None)):
        check(f"{old} - {want}", lists.less(old, want), left)
    wrong = []
    for n in range(1, 60):
        for m in range(1, 60, 7):
            for unit in ("", "bags of ", "kg of "):
                both = lists.merged(f"{n} {unit}figs", f"{m} more {unit}figs")
                if both != f"{n + m} {unit}figs" or lists.less(both, f"{m} {unit}figs") != f"{n} {'bag of ' if n == 1 and unit == 'bags of ' else unit}figs":
                    wrong.append((n, m, unit, both))
    every("so many more on, and as many off again: what it was", wrong)
    same = lambda a, b: lists.key(a) == lists.key(b)
    every("the same thing", [x for x in (("Eggs", "a dozen eggs"), ("THE Milk", "2 bottles of milk"), ("cherries", "a cherry"), ("glasses", "glass"), ("CAFÉ", "café"), ("cafe\u0301", "café"), ("forks", "3 forks")) if not same(*x)])
    every("not the same thing", [x for x in (("milk", "oat milk"), ("ham", "hamburger"), ("oil", "foil"), ("C++ book", "C book"), ("Käse", "Kase"), ("5 mm drill", "6 mm drill"), ("🍎", "🍐"), ("!!!", "???"), ("bus", "bun")) if same(*x)])
    every("a thing always has something to know it by", [x for x in ("the", "a", "🍎", "!!!", "12", "2 the") if not lists.key(x) or lists.key(x) == ("",)])


def names():
    """Lists whose names hold other names, and names in other letters."""
    r = Room()
    for n in ("party", "birthday party", "party food", "hardware", "ware", "買菜", "École", "straße"):
        r.do("add", f"thing for {n}", on=n)
    every("each one has its own file and its own thing", [n for n in ("party", "birthday party", "party food", "hardware", "ware", "買菜", "école", "STRASSE") if [x[10:].casefold() for x in r.k.items(r.k.called(n))] != [("straße" if n == "STRASSE" else n).casefold()]])
    every("the file's name leads back to the list", [n for n in map(r.k.called, ("party", "To do", "todos", "Groceries", "note", "x_y", "a-b", "Größe", "ﬁsh", "a.b", "list")) if r.k.called(r.k.path(n).stem) != n])
    check("the shopping list by its other names is one", {r.k.called(x) for x in ("shopping", "Shopping list", "GROCERIES", "grocery list", "supermarket")}, {"shopping"})
    every("a name that is no file name is turned down", [n for n in ("../x", "a/b", "a\\b", "c:x", "x?", "x.", "..", "a|b", "a\0b") if not trouble(lambda: r.do("add", "tea", on=n))])
    check("and nothing was written outside", sorted({p.parent.name for p in r.data.rglob("*.txt")}), ["lists"])
    r = Room("oil\r\nolive oil\r\ncoconut oil\r\nham\r\nhamburger\r\n")
    check("a thing whose name is in others: only that one goes", (r.do("remove", "oil"), r.has), ("Took oil off your shopping list.", ["olive oil", "coconut oil", "ham", "hamburger"]))
    check("now two could be meant: he is asked, and both stay", ("Say which one" in r.do("remove", "oil"), len(r.has)), (True, 4))
    check("ham is no hamburger", (r.do("remove", "the ham"), r.has[-1]), ("Took ham off your shopping list.", "hamburger")); check("and burger is not on it", r.do("remove", "burger"), "Not on your shopping list: burger.")
    r = Room("apple pie\r\ntea\r\n"); check("two words for one entry take it off once", (r.do("remove", "apple pie", "the apple pie"), r.has), ("Took apple pie off your shopping list.", ["tea"]))
    r = Room("milk\r\ntea\r\nmilk\r\n"); check("it stands there twice: both go", (r.do("remove", "milk"), r.has), ("Took milk off your shopping list.", ["tea"]))
    r = Room("12 eggs\r\nmilk\r\njam\r\n"); check("some of one, all of another, and one that is not there", (r.do("remove", "2 eggs", "milk", "rum"), r.has), ("Took milk off your shopping list. 10 eggs now, it was 12 eggs. Not on it: rum.", ["10 eggs", "jam"]))
    r = Room("oat milk\r\nsoy milk\r\n"); check("changing what could be two is refused", ("not clear" in trouble(lambda: r.do("change", "milk", to="tea")), r.has), (True, ["oat milk", "soy milk"]))
    r = Room(); check("the same thing twice in one breath is there once", (r.do("add", "milk", "Milk", "the milk"), r.has), ("Added milk to your shopping list.", ["milk"]))
    r = Room(); r.do("add", "milk\r\nbread", "- [ ] jam", "[x] tea", "# rice"); check("a line break or a mark in an item makes no second line, no heading and no tick", r.has, ["milk bread", "jam", "tea", "rice"])
    r = Room(); r.do("add", *["eggs", "Eggs", "2 eggs"], on="notes"); check("notes are his words: only the very same is the same", r.k.items("notes"), ["eggs", "Eggs", "2 eggs"])


def bytes_():
    """Files as people and programs leave them."""
    for was, then in ((b"* [ ] milk\r", b"* [ ] milk\r* [ ] tea\r"), (b"\tmilk", b"\tmilk\r\n\ttea\r\n"), (b"milk\n\neggs", b"milk\n\neggs\ntea\n"), (b"", b"tea\r\n"), (b"\r\n\r\n", b"\r\n\r\ntea\r\n"), (b"\xef\xbb\xbf", b"\xef\xbb\xbftea\r\n"), (b"\xff\xfe", "\ufefftea\r\n".encode("utf-16-le")),
                      (b"\xef\xbb", b"\xef\xbb\r\ntea\r\n"), (b"milk\r\n\0\0\0", b"milk\r\n\0\0\0\r\ntea\r\n"), (b"- [x] milk\n- [ ] jam\n", b"- [x] milk\n- [ ] jam\n- [ ] tea\n"), (b"# Friday\n", b"# Friday\ntea\n"), (b"K\xe4se\r\n", b"K\xe4se\r\ntea\r\n")):
        r = Room(was); r.do("add", "tea"); now = r.file.read_bytes(); backs[-1]()
        check(f"tea onto {was!r}, and undone", (now, r.file.read_bytes()), (then, was))
    r = Room(); r.do("add", "tea"); backs[-1](); check("undoing the first thing on a new list leaves no empty file", r.file.exists(), False)
    r = Room(b"milk\r\n"); r.do("add", "tea"); r.file.write_bytes(b"milk\r\ntea\r\nhis\r\n"); left = 0
    try: backs[-1]()
    except undo.Left: left = 1
    check("he wrote in it since: undo keeps its hands off", (left, r.file.read_bytes()), (1, b"milk\r\ntea\r\nhis\r\n"))
    r = Room(b"milk\r\n"); half = r.file.with_name(r.file.name + ".new"); half.write_bytes(b"mi"); check("half a file from a power cut is no list", (r.k.names(), r.has), (["shopping"], ["milk"]))
    r.do("add", "tea"); check("and the next save tidies it away", (r.has, half.exists()), (["milk", "tea"], False))
    r = Room(b"milk\r\n"); (r.file.parent / "old list.txt").mkdir(); check("a folder that is called like a list breaks nothing", (r.do("add", "tea"), r.pushed[-1]["lists"][0]["items"]), ("Added tea to your shopping list.", ["milk", "tea"]))
    r = Room(b"milk\r\n"); check("a card number stays out, and all that came with it", ("never keep those" in trouble(lambda: r.do("add", "tea", "4111 1111 1111 1111")), r.has), (True, ["milk"]))

    dice, lost = random.Random(97), []
    goods = ["milk", "tea", "Käse", "牛奶", "salt and pepper", "figs", "soap", "2 pears", "rum 🍹", "jam"]
    for turn in range(8):
        end, code, mark = dice.choice(["\r\n", "\n", "\r"]), dice.choice(["utf-8", "utf-8-sig", "utf-16"]), dice.choice(["", "- ", "* [ ] ", "  "])
        start = dice.sample(goods, 4); odd = [f"# {dice.choice(goods)}", "", "- [x] milk", "   "]
        lines = [mark + x for x in start] + odd; dice.shuffle(lines)
        was = (end.join(lines) + dice.choice(["", end])).encode(code); r = Room(was); want = [x for x in r.has]; steps = []
        if sorted(want) != sorted(start): lost.append(("read", was, want)); continue
        for _ in range(5):
            x, before = dice.choice(goods), r.file.read_bytes()
            if x in want and dice.random() < .6: r.do("remove", x); want.remove(x)
            else: r.do("add", x); x in want or want.append(x)
            steps.append(before)
            if r.has != want: lost.append((x, r.has, want)); break
            if r.file.read_bytes() != before and dice.random() < .4:
                now = r.file.read_bytes(); backs[-1]()
                if r.file.read_bytes() != before: lost.append(("undo", before, r.file.read_bytes()))
                r.file.write_bytes(now)
        text = r.file.read_bytes().decode(code)
        if [x for x in text.split(end) if x in odd and x.strip()] != [x for x in lines if x in odd and x.strip()] or text.count("\n") != text.count(end) * ("\n" in end): lost.append(("his own lines", lines, text))
    every("8 files, five changes each: the list is what it should be, and his headings, ticks and line ends are his", lost)


def together():
    r = Room(b"# Friday\r\nold\r\n" + b"".join(b"gone%d\r\n" % n for n in range(8))); wrong = []

    def sure(*step):
        while "cannot be read right now" in (told := trouble(lambda: r.do(*step))):         # Windows may refuse to open a file in the instant that another thread puts a new one in its place: he hears that, and says it again
            pass
        if told: wrong.append(told)

    def work(n):
        try:
            sure("add", f"new{n} x", f"new{n} y"); sure("remove", f"gone{n}"); sure("add", "1 more figs")
        except Exception as e:
            wrong.append(repr(e))
    all_ = [threading.Thread(target=work, args=(n,)) for n in range(8)]; [t.start() for t in all_]; [t.join() for t in all_]
    check("eight at once put on, take off and count up: nothing is lost and nothing comes back", (wrong, sorted(r.has)), ([], sorted(["old", "8 figs"] + [f"new{n} {x}" for n in range(8) for x in "xy"])))
    check("and no half-written file is left", [p.name for p in r.file.parent.iterdir()], [r.file.name])


# ---- saved texts ---------------------------------------------------------------
def kept_file():
    k = styles.Kept(HOME / "round.toml"); dice, wrong = random.Random(7), []
    parts = ['"', "'", "\\", "\n", "\t", '"""', "'''", "#", "[texts]", "=", "é", "你好", "😀", "\x07", "\x7f", "\x1b", " ", "\\n", "\\u0041", "{date}", "a", "end", "\u2028", "\x85", "\ufeff", "]", "$", "%s"]
    for turn in range(8):
        texts = {f"name {i} {dice.choice(['a', 'é', chr(34), chr(92), '#', '.', '=', chr(39)])}": "".join(dice.choices(parts, k=dice.randint(1, 14))) for i in range(60)}
        k.write(texts=texts); again = styles.Kept(k.path).look()
        if (again.texts, again.wrong) != (texts, ""): wrong.append((again.wrong, [x for x in texts.items() if x not in again.texts.items()][:2]))
    every("480 texts of quotes, slashes, breaks and signs come back out of the file the same", wrong)
    k.write(texts={"most": "x" * styles.LONG}); check("the longest that may be comes back whole", len(styles.Kept(k.path).look().texts["most"]), styles.LONG)
    k.write(texts={"my address": "12 Oak Street\nBerlin", "sign off": "Best,\nAnna"}, programs={"slack": "casual"}); raw = k.path.read_bytes(); wrong = []
    for cut in range(raw.index(b"[programs]"), len(raw), 13):            # broken off anywhere
        k.path.write_bytes(raw[:cut]); half = styles.Kept(k.path).look(); had = dict(half.texts); told = trouble(lambda: half.write(texts={"new one": "x"}))
        if half.wrong and ("Mend that first" not in told or k.path.read_bytes() != raw[:cut]): wrong.append((cut, told))
        if not half.wrong and any(v and v != {"my address": "12 Oak Street\nBerlin", "sign off": "Best,\nAnna"}.get(n) for n, v in had.items()): wrong.append((cut, had))
    every("broken off at any place: no half a text is taken for a whole one, and a file with a mistake is not written over", wrong)
    for junk in (b"\xff\xfe\x00", b"\x00" * 50, b"\xc3", b"[texts", b"texts = 5", b'[texts]\n"a b" = "x"\n"a b" = "y"\n'):
        k.path.write_bytes(raw); k.look(); k.path.write_bytes(junk); k.look()
        check(f"nonsense in the file, {junk[:12]!r}: his texts still work, he is told, and it stays as it is", (k.texts.get("sign off"), bool(k.wrong), bool(trouble(lambda: k.write(texts={}))), k.path.read_bytes()), ("Best,\nAnna", True, True, junk))
    k.path.write_bytes(raw); check("mended, and all is well again", (k.look().wrong, len(k.texts), k.programs), ("", 2, {"slack": "casual"}))


def kept_names():
    k = styles.Kept(HOME / "names.toml")
    k.write(texts={"mail": "M", "mail footer": "MF", "mail footer long": "MFL", "room 2": "R2", "room 20": "R20", "room two extra": "RX", "café bar": "CB", "it's fine": "F", "c.o.d. note": "COD", "a (b) [c]*": "RE"})
    every("the longest name that fits is meant, and a number is the same as a word or a digit", [(said, k.filled(said, {})) for said, want in {
        "Insert mail footer long.": "MFL", "Insert mail footer.": "MF", "Insert mail.": "M", "Insert the mail footer.": "MF", "Insert room two.": "R2", "Insert room 20.": "R20", "Insert room 2.": "R2", "Room 2 extra.": "RX", "Insert café bar.": "CB",
        "Insert CAFÉ BAR.": "CB", "It’s fine.": "F", "Please insert mail footer.": "MF", "Insert mail-footer.": "MF", "Insert a b c.": "RE"}.items() if k.filled(said, {}) != want])
    every("words that only hold a name are his own", [(said, k.filled(said, {})) for said in ("Insert mailbox.", "Insert room 21.", "Mail footers.", "Remail footer.", "Insert email.", "The mail footer is wrong.", "He said insert coin, then mail footer it is.") if k.filled(said, {}) != said])
    check("two in one go, and one of them twice", k.filled("Take snippet mail footer long, snippet mail and snippet mail footer long", {}), "Take MFL, M and MFL")
    check("nothing goes in while the name may still go on", (k.marked("Insert mail", {}, whole=False)[0], k.filled("Insert mail", {})), ("Insert mail", "M"))
    k.write(texts={"room seven": "West", "room 7 A": "East"})
    check("the longer name still wins when the shorter one spells the number out", k.filled("See snippet room 7 A and snippet room seven.", {}), "See East and West.")
    check("a text with another one's order in it is not opened up", (k.write(texts={"one two": "Insert three four.", "three four": "no"}), k.filled("Insert one two.", {}))[1], "Insert three four.")
    k.clip = lambda: "{time} {clipboard}"; k.write(texts={"what I copied": "<{clipboard}>", "keys": "a\x08\x1bb\r\nc\rd"}); check("what is on the clipboard goes in as it stands", k.filled("Insert what I copied.", {}), "<{time} {clipboard}>")
    check("and no text ever presses a key", k.fill("keys"), "ab\nc\nd")
    every("said by himself, or not", [x for x in (("art", "start the game", False), ("my address", "insert address", True), ("my address", "the address bar", False), ("room 2", "insert room two", True), ("sign off", "sign-off please", True), ("sign off", "design offer", False)) if styles.meant(*x[:2]) != x[2]])


def kept_clicks():
    pushed, host = [], Fake(data=HOME / "clicks", asked="", addons={}, desktop=Fake(has=lambda n: False)); host.push = lambda **m: pushed.append(m); (HOME / "clicks").mkdir()
    s, k = styles.Styles(host), styles.kept; click = lambda do, **more: (s.clicked(dict(more, do=do)), pushed[-1]["wrong"])[1]
    check("saved by a click, tidied", (click("save", name="  my   mail ", text="\r\na\r\nb\r\n"), k.texts), ("", {"my mail": "a\nb"})); click("save", name="second one", text="2"); click("save", name="third one", text="3")
    check("a new name keeps its place", (click("save", name="other mail", text="c", was="my mail"), list(k.look().texts.items())), ("", [("other mail", "c"), ("second one", "2"), ("third one", "3")]))
    full = dict(k.texts)
    for name, text, was, why in (("Second-One", "x", None, "already"), ("second one", "x", "third one", "already"), ("second one", "x", None, "already"), ("ab", "x", None, "three letters"), ("...", "x", None, "three letters"), ("good name", " \n", None, "a text"), ("good name", "x" * 5001, None, "too long"), ("good name", "4111 1111 1111 1111", None, "card number")):
        check(f"turned down, and nothing changes: {name!r} {text[:8]!r}", (why in click("save", name=name, text=text, was=was), k.look().texts), (True, full))
    click("remove", name="second one"); after = dict(k.texts); backs[-1](); check("one removed, only that one, and back in its place", (list(after), list(k.look().texts)), (["other mail", "third one"], list(full)))
    click("remove", name="second one"); back = backs[-1]; click("save", name="fourth one", text="4"); left = 0
    try: back()
    except undo.Left: left = 1
    check("something came after it: that undo leaves it", (left, list(k.look().texts)), (1, ["other mail", "third one", "fourth one"]))
    click("save", name="half pair", text="a\ud83db"); check("half a character does not spoil the file", (k.look().texts["half pair"], k.wrong), ("ab", "")); s.close()


def shapes():
    dice, wrong = random.Random(5), []
    words_ = ["Hi", "Tom,", "I", "USB", "TerpPilot", "etc.", "3.5", "p.m.", "Ünal", "你好。", "Thanks,", "Best", "regards,", "Anna.", "well.", "Really?", "https://A.example/B", "\n", "I’m", "...", ".", "@Bob", "#Tag"]
    letters = lambda t: "".join(x for x in t.casefold() if x.isalnum())
    for _ in range(1500):
        said = " ".join(dice.choices(words_, k=dice.randint(1, 9)))
        for kind in styles.KINDS:
            out = styles.shape(said, kind)
            if letters(out) != letters(said) or kind == "plain" and out != said or kind == "search" and "\n" in out or kind == "casual" and ("USB" in said) != ("USB" in out): wrong.append((kind, said, out))
    every("1500 made-up sentences in every style: not a letter more or less", wrong)
    every("nothing said is nothing written", [k for k in styles.KINDS if styles.shape("", k) != ""])


try:
    for part in (spoken, amounts, names, bytes_, together, kept_file, kept_names, kept_clicks, shapes):
        part()
finally:
    shutil.rmtree(HOME, ignore_errors=True)
print(f"{good} of {good + bad} passed")
sys.exit(bool(bad))

"""docs/KNOWN.md, made from src/book: which apps and sites it knows by name, what can be said there, and whether somebody tried it.

    python lab/booklist.py              prints the page
    python lab/booklist.py write        writes it to docs/KNOWN.md
    python lab/booklist.py check        ends with 1 when docs/KNOWN.md is out of date, or a file in src/book is broken

Every sentence on the page is asked of appbook.py first, so none stands there that it would not understand. No window, no model, no internet.
"""
import difflib
import re
import sys
import tomllib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src")]
import appbook, reflex

PAGE = ROOT / "docs" / "KNOWN.md"
ANYWHERE, IN_FRONT = 3, 2           # how many examples a cell holds
# The files hold words as they are heard, in small letters. These are written differently
WRITTEN = {"gif": "GIF", "gifs": "GIFs", "pdf": "PDF", "pdfs": "PDFs", "prs": "PRs", "ai": "AI", "etf": "ETF", "etfs": "ETFs", "url": "URL", "i": "I", "tv": "TV", "dm": "DM", "dms": "DMs", "google": "Google", "copilot": "Copilot"}
# What is his own there: "open my eBay watchlist", but "open eBay deals"
OWN = re.compile(r"\b(?:orders?|purchases?|purchase history|watch history|history|watchlist|lists?|likes?|liked|bookmarks|saved|drafts|inbox|library|playlists|messages|chats|notifications|cart|bids|points|favorites|storage)\b")
# What somebody would look for there: the first line that fits what the search is called
WANTED = [(r"coin|crypto|token", "bitcoin"), (r"symbol|stock|ticker|chart|compan", "Microsoft"), (r"direction|route", "the airport"), (r"issue|pull request|code|discussion|question", "memory leak"), (r"people|user|profile|contact", "Ada Lovelace"), (r"job", "gardener"), (r"\bplaces?\b|map", "coffee"), (r"stay|hotel|home|house|propert|apartment|rental", "Lisbon"), (r"product|item|listing|marketplace|shop|store|for sale|order", "blue mugs"),
          (r"song|track|music|album|artist|playlist", "jazz"), (r"mail|message|attachment|file|folder|document|sheet|presentation|slide|pdf|note|page", "budget"), (r"event|meeting", "dentist")]
INTRO = """# Apps and sites it knows by name

For these, TerpPilot has a small file with their pages, their searches and their own shortcuts. So "open my GitHub pull requests" goes straight there, without an AI model. In every other app, and for everything else in these, it [reads the window](APPS.md).

- **From anywhere** means whatever is in front. You need to be signed in where the site wants that.
- **While it is in front** means a shortcut of the app itself, so it works only in the app or site you are looking at.
- These are examples. Click a name to see all of its file.
- A file can open a page or press a harmless shortcut. Sending, buying and deleting are never in it and [wait for your yes](SAFETY.md).

{tried}

| App | From anywhere | While it is in front | Tried in the real app |
|---|---|---|---|
"""
SAMPLE = """name = "Thing"                               # as it is written
says = ["thing"]                             # as it is spoken: small letters, no signs
exe = ["thing.exe"]                          # its program, and
site = ["thing.com"]                         # its site: one of the two is enough
tried = false                                # true once somebody tried all of it in the real app
sources = ["https://thing.com/help/keys"]    # the page that says so
note = "Enter sends at once."                # for the planner while it is in front, 600 letters at most
[[place]]                                    # a page: "open my thing orders"
say = ["orders", "order history"]
url = "https://thing.com/orders"
[[find]]                                     # a search: "search thing orders for mugs"
say = ["orders"]
url = "https://thing.com/orders?q={}"        # main = true makes it "search thing for mugs" too
[[do]]                                       # a shortcut, while it is in front: toggle = true if it goes both ways
say = ["open the search"]
keys = "ctrl+k"
told = "Opened the search"
"""
TEACH = """
## Teach it an app

One app is one file, `src/book/NAME.toml`, and needs no code. This is all there is to it:

```
{sample}```

- Take addresses and shortcuts from the maker's own pages, never from memory, and name those pages in `sources`.
- What sends, buys, deletes, closes or calls is refused, and so is a key that types.
- `python lab/appbook_test.py NAME` says what is wrong with your file, also on a Mac or on Linux.
- `python lab/booklist.py write` makes this page again. Do not change it by hand.

An ability that needs code is an [add-on](../kit/GUIDE.md).
"""


def written(text, app):
    """Words as they are heard, as somebody would write them."""
    return " ".join({**WRITTEN, app["name"].casefold(): app["name"]}.get(w, w) for w in text.split())


def cased(text, app):
    """A sentence, from words as they are heard."""
    text = written(text, app)
    return text[:1].upper() + text[1:]


def called(app):
    """Its name in a sentence: as it is written, when that is also how it is spoken."""
    says = app.get("says", [])
    return app["name"] if not says or appbook.spoken(app["name"]) in says else says[0].title()


def anywhere(app, book):
    """Pages and searches, by turns, so that both are seen."""
    name = called(app) if app.get("says") else ""
    places, finds = [], []
    if name:
        for i, x in enumerate(app.get("place", [])):
            what = written(x["say"][0], app)
            my = "my " if OWN.search(what) else ""; texts = [f"Open {my}{name} {what}", f"Go to {my}{what} on {name}"]
            places.append(next((t for t in (texts[::-1] if i % 2 else texts) if (hit := book.place(reflex.plain(t))) and hit[1] is x), None))
        for x in app.get("find", []):
            what = written(x["say"][0], app)
            wanted = next((q for rule, q in WANTED if re.search(rule, x["say"][0])), "lighthouse")
            texts = [cased(s.replace("{}", wanted), app) for s in x.get("asks", [])] + [f"Search {name} for {wanted}"] * bool(x.get("main")) + [f"Search {name} {what} for {wanted}"]
            finds.append(next((t for t in texts if (hit := book.find(reflex.plain(t))) and hit[1] is x), None))
    places, finds = [t for t in places if t], [t for t in finds if t]
    few = min(len(finds), max(1, ANYWHERE - len(places)))
    return places[:ANYWHERE - few] + finds[:few]


def in_front(app):
    both = {"app": " (in the program)", "site": " (on the site)"}
    return [(cased(x["say"][0], app), both.get(x.get("only"), "")) for x in app.get("do", [])][:IN_FRONT]


def page(apps):
    book = appbook.Book(apps)
    tried = sum(app["tried"] for app in apps)
    out = INTRO.format(tried="**These files have not been tried in the real apps yet.** They were written from help pages and from the code of other programs; each file names its sources." if not tried else
                       "**All of these were tried in the real apps.**" if tried == len(apps) else "**Most of these files have not been tried in the real apps yet.** They were written from help pages and from the code of other programs; each file names its sources. The last column says which were tried." if tried * 2 < len(apps) else
                       "**Some of these files have not been tried in the real apps yet.** The last column says which.")
    files = {app["name"]: f.stem for f in appbook.BOOK.glob("*.toml") for app in [tomllib.loads(f.read_text("utf-8"))]}
    for app in sorted(apps, key=lambda a: a["name"].casefold()):
        far, near = " ".join(f'"{t}."' for t in anywhere(app, book)), " ".join(f'"{t}."{where}' for t, where in in_front(app))
        if not far and not near:
            far = "Nothing by name yet. It only knows how the app works"
        out += f"| [{app['name']}](../src/book/{files[app['name']]}.toml) | {far} | {near} | {'Yes' if app['tried'] else 'Not yet'} |\n"
    return out + TEACH.format(sample=SAMPLE)


def main(words):
    if words not in ([], ["write"], ["check"]):
        print(__doc__); return 2
    broken = []
    apps = appbook.load(log=broken.append)
    broken += [f"the example under Teach it an app: {x}" for x in appbook.wrong(tomllib.loads(SAMPLE))]
    names = [app["name"] for app in apps]
    broken += [f"two files are called {n}" for n in sorted({n for n in names if names.count(n) > 1})]
    if broken:
        print(*broken, sep="\n", file=sys.stderr); return 1
    text = page(apps)
    if words == ["check"]:
        there = PAGE.read_text("utf-8") if PAGE.exists() else ""
        if there != text:
            print("docs/KNOWN.md is out of date. Make it again: python lab/booklist.py write")
            print(*[x[:160] for x in difflib.unified_diff(there.splitlines(), text.splitlines(), "docs/KNOWN.md", "src/book", n=0, lineterm="")][:12], sep="\n"); return 1
        print(f"docs/KNOWN.md is up to date: {len(apps)} apps and sites")
    elif words:
        PAGE.write_text(text, "utf-8", newline="\n"); print(f"docs/KNOWN.md: {len(apps)} apps and sites")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); sys.exit(main(sys.argv[1:]))

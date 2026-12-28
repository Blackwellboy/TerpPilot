"""Write docs/GALLERY.md: every add-on in addons/ and kit/examples, from what its addon.toml says.

    python kit/gallery.py              writes the page again
    python kit/gallery.py --check      writes nothing. Ends with 0 only when the page is what it would write

It reads addon.toml and nothing else: no code of an add-on runs. The same files give the same page on every PC.
"""
import os
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import nowindows                                                # noqa: F401  before all of TerpPilot: on a Mac or Linux it stands in for Windows
import extras
import recipe

PAGE = ROOT / "docs" / "GALLERY.md"
TOP = """<!-- Made by `python kit/gallery.py` from the addon.toml files. Do not change it by hand. -->
# Add-ons you can switch on

What each one does, two things to say to it, and what it may do on your PC. All of this is what the add-on says about itself.

They are all off until you switch them on. [ADDONS.md](ADDONS.md) shows how, how to get one from somebody else, and what protects you. To make one, see [kit/GUIDE.md](../kit/GUIDE.md); to hand it in, [CONTRIBUTING.md](../CONTRIBUTING.md#hand-in-an-add-on).
"""
PARTS = (("addons", "Come with TerpPilot", "Switch them on in TerpPilot's settings, under **Add-ons**."),
         ("kit/examples", "Examples to learn from", r"They work, and each shows how something is done. In a terminal in the TerpPilot folder, `.venv\Scripts\python kit\kit.py new NAME` puts a copy of the one with that name into `data/addons`. Then it is in the settings with the others."))


def plain(text):
    """Somebody's words as one line that stays words: no heading, list, picture or HTML comes of them, and no address in them can be clicked."""
    text = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in text)
    text = re.sub(r"([\\`*_\[\]<>|&~@])", r"\\\1", " ".join(text.split()))
    text = re.sub(r"(?i)\b(www)\.", r"\1\\.", text.replace("://", ":\\//"))
    return re.sub(r"^(\d*)([-+=#.)])", r"\1\\\2", text)


def may(m):
    """What it may do, in the words of the settings. Where the user's own server is stands in a variable of this PC, and belongs on no page."""
    theirs = {r["address"] for r in m.get("sites", {}).values() if "address" in r}
    kept = {k: os.environ.pop(k) for k in theirs if k in os.environ}
    try:
        return [w.replace("(which is not set, ", "(").replace(" (which is not set)", "") for w in extras.may(m)]
    finally:
        os.environ.update(kept)


def entry(m):
    says = [t["say"] for t in recipe.tries(m) if t.get("do") and t.get("say")][:2]
    allowed = may(m)
    return "\n".join([f"### {m['name']}", "", plain(m["about"]), "",
                      *["- **Say:** " + " ".join(f"*{plain(s)}*" for s in says)] * bool(says),
                      "- **It may:** " + (plain("; ".join(allowed)) if allowed else "nothing but keep things in a folder of its own"),
                      f"- **By:** {plain(m['author'])}, version {plain(m['version'])}", ""])


def page(root=ROOT):
    out = [TOP]
    for where, title, how in PARTS:
        folders = sorted((p.parent for p in (root / where).glob("*/addon.toml")), key=lambda p: p.name)
        out += [f"## {title}\n\n{how}\n", *(entry(extras.manifest(p)) for p in folders)]
    return "\n".join(out)


def main(args, root=ROOT, at=PAGE):
    if args not in ([], ["--check"]):
        sys.exit(__doc__)
    try:
        now = page(root)
    except extras.Bad as e:
        sys.exit(f"The page cannot be made: {e}")
    was = at.read_text("utf-8") if at.is_file() else ""
    if args and now != was:
        a, b = was.splitlines(), now.splitlines()
        at_line = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        sys.exit(f"docs/GALLERY.md is out of date, from line {at_line + 1} on. Run: python kit/gallery.py")
    if not args:
        at.write_text(now, "utf-8", newline="\n")
    print(f"docs/GALLERY.md: {len(re.findall('^### ', now, re.M))} add-ons, {'up to date' if now == was else 'written'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])

"""The page that lists the add-ons: made from addon.toml alone, the same everywhere, up to date. No model, no window, no internet.

    python lab/gallery_test.py
"""
from here import ROOT, SCRATCH
import contextlib, io, os, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.append(str(Path(__file__).resolve().parent.parent / "kit")); import gallery
HOME = Path(tempfile.mkdtemp(prefix="gallery-", dir=SCRATCH)); AT = HOME / "GALLERY.md"; good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def put(name, about="It does x", more="", may="", where="addons"):
    f = HOME / where / name; f.mkdir(parents=True, exist_ok=True)
    (f / "addon.toml").write_text(f"name = '{name}'\nabout = '{about}'\nauthor = 'x'\nversion = '1'\nmay = [{may}]\n{more}", "utf-8")
    (f / "addon.py").write_text("raise SystemExit('it was run')", "utf-8")


def run(*args):
    """What it says, and whether it ended well."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            gallery.main(list(args), HOME, AT)
    except SystemExit as e:
        return False, str(e)
    return True, out.getvalue()


TRY = "".join(f"[[try]]\nsay = '{s}'\ndo = '{d}'\n" for s, d in (("not mine", ""), ("one", "a"), ("two", "a"), ("three", "a")))
put("beta", more=TRY); put("alpha", may="'files'"); put("shown", where="kit/examples")
ok, said = run("--check"); check("a page that is not there is out of date, and --check does not write it", not ok and "python kit/gallery.py" in said and not AT.exists(), said)
ok, said = run(); text = AT.read_text("utf-8"); check("it is written, and no code of an add-on ran", ok and "3 add-ons" in said, said)
check("then it is up to date", run("--check")[0]); check("and the same again, to the byte", (was := AT.read_bytes()) and run()[0] and AT.read_bytes() == was and b"\r" not in was)
check("in the order of their names, the examples last", text.index("### alpha") < text.index("### beta") < text.index("### shown"))
check("two sentences that are its own, and no other", '**Say:** *one* *two*\n' in text and "three" not in text and "not mine" not in text, text)
check("what it may do in the words of the settings", gallery.extras.MAY["files"][0] in text)
put("gamma"); kept = AT.read_bytes(); ok, said = run("--check"); check("a new add-on makes it out of date, and nothing is written", not ok and AT.read_bytes() == kept, said); run()
put("alpha", may="'files', 'programs'"); check("so does a new permission", not run("--check")[0]); run()
AT.write_text(AT.read_text("utf-8") + "by hand\n", "utf-8"); check("and so does a change by hand", not run("--check")[0]); run()

put("home", may="'sites'", more='[sites]\nhome = {address = "GALLERY_TEST_URL", key = "GALLERY_TEST_TOKEN"}\n"api.example.com" = {}\n')
os.environ.pop("GALLERY_TEST_URL", None); run(); kept = AT.read_text("utf-8"); os.environ["GALLERY_TEST_URL"] = "http://192.168.7.7:8123"
check("where the user's own server is stays off the page", run("--check")[0] and "192.168" not in kept and "which is not set" not in kept, kept)
check("  and the variable is as it was", os.environ.pop("GALLERY_TEST_URL") == "http://192.168.7.7:8123")
check("  the sites and the key's name are on it", all(w in kept for w in ("api.example.com", "your own server in GALLERY\\_TEST\\_URL (which gets your key from GALLERY\\_TEST\\_TOKEN)")), kept)

for hostile, never in (("<img src=x>", "\n<img"), ("[here](https://example.com)", "[here]("), ("see https://example.com", "https://"), ("www.example.com", "www.e"), ("# Big", "\n# Big"), ("- a list", "\n- a list"), ("1. a list", "\n1. a list"), ("a \u202eb", "\u202e"), ("`code`", "\n`code")):
    put("odd", hostile); run(); text = AT.read_text("utf-8").split("### odd")[1].split("\n#")[0]
    check(f"{hostile!r} stays words", never not in text and text.count("\n") == 6, text)
put("odd", may="'everything'"); kept = AT.read_bytes(); ok, said = run(); check("an addon.toml that is wrong is named, and the page stays as it was", not ok and "odd" in said and AT.read_bytes() == kept, said)
(HOME / "addons/odd/addon.toml").write_text("name = 'od", "utf-8"); ok, said = run(); check("so is one that is cut off", not ok and "odd" in said and AT.read_bytes() == kept, said)
check("a word it does not know changes nothing", not run("--chek")[0] and AT.read_bytes() == kept)

root = Path(__file__).resolve().parents[1]; now = (root / "docs/GALLERY.md").read_text("utf-8")
check("docs/GALLERY.md is up to date. If not: python kit/gallery.py", now == gallery.page())
tries = {(t["say"], t["do"]) for p in (root / "addons").glob("*/addon.toml") for t in gallery.extras.manifest(p.parent).get("try", [])}
part = (root / "docs/COMMANDS.md").read_text("utf-8").split("## With an add-on")[1].split("\n## ")[0]
rows = [(s, line.split("(`")[1].split("`")[0]) for line in part.splitlines() if line.startswith("- ") for s in line.split("*")[1::2]]
check("what docs/COMMANDS.md says of the add-ons stands in their addon.toml", rows and set(rows) <= tries, set(rows) - tries)
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))

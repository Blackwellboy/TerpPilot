"""The two settings files, read when they are not as they should be: data/setup.toml (parts.py, configure.py) and data/settings.json (app.py and who else looks into it).

    python lab/settingsdeep_test.py        no window, no model, no network

It proves that a setup file cut off anywhere is either refused in plain words or read as far as it says something; that a wrong type, a wrong word or an unknown name is
refused with the place where it stands; that what looks like a key is refused and never repeated; that what configure.py writes comes back the same, and that a refused
change leaves the old file alone; and that a damaged settings.json costs him his switches at most, never the file itself or his logs.
"""
import contextlib, io, json, os, random, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
from here import ROOT
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(tempfile.mkdtemp(prefix="settingsdeep-"))
os.environ["TERPPILOT_SETUP"] = str(OUT / "own" / "setup.toml"); os.environ["TERPPILOT_DATA"] = str(OUT / "data")
import configure, parts
FILE, BOM, random = parts.FILE, b"\xef\xbb\xbf", random.Random(20)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def put(text):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))


def read(text):
    """What the program makes of this file: its parts, or the words with which it refuses. Anything else that is raised is a finding."""
    put(text)
    try:
        return parts.read()
    except parts.Wrong as e:
        return str(e)
    except Exception as e:
        return e


def quiet(do, *a, **k):
    """(what it gives or how it stops, everything it printed)"""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try:
            got = do(*a, **k)
        except (SystemExit, parts.Wrong) as e:
            got = e
    return got, said.getvalue()


def main(*args):
    had, sys.argv = sys.argv, ["configure.py", *args]
    try:
        return quiet(configure.main)
    finally:
        sys.argv = had


FULL = """# mine: für Zoë 日本語
[brain]
use = "local"
address = "http://127.0.0.1:1234/v1"
model = "Modell-Zoë"
context = 16384
sees = true
extra = { temperature = 0.7, "top k" = 20 }

[thinker]
use = "claude"

[voice]
use = "local"
speed = 120

[ears]
use = "small"
device = "cpu"

[addons]
leave_out = ["media"]

[servers.files]
command = "npx"
args = ["-y", "thing"]
keys = ["FILES_TOKEN"]
"""


# ---- setup.toml: how it is written -----------------------------------------
def the_file():
    plain = read("")
    check("no file, an empty one, only blanks and only a note are all the same", all(read(x) == plain for x in (b"", BOM, "\n \t\n", "# nothing", "[brain]\n[voice]\n[servers]\n")) and (FILE.unlink(), parts.read())[1] == plain, plain)
    whole = read(FULL)
    check("a whole file: every value arrives as it was written", isinstance(whole, dict) and (whole["brain"]["model"], whole["brain"]["context"], whole["brain"]["sees"], whole["brain"]["extra"]) == ("Modell-Zoë", 16384, True, {"temperature": .7, "top k": 20})
          and whole["servers"]["files"]["keys"] == ["FILES_TOKEN"] and whole["voice"]["speed"] == 120, whole)
    check("  with the mark that Notepad puts in front", read(BOM + FULL.encode()) == whole)
    check("  with Windows' line ends, and both", read(FULL.replace("\n", "\r\n")) == whole and read(BOM + FULL.replace("\n", "\r\n").encode()) == whole)
    for name, data in ("UTF-16", FULL.encode("utf-16")), ("Windows' old letters", FULL.replace("日本語", "").encode("cp1252")), ("zeros after a power cut", bytes(400)), ("two marks in front", BOM * 2 + FULL.encode()):
        got = read(data)
        check(f"{name}: refused in plain words", isinstance(got, str) and got.startswith("setup.toml cannot be read") and len(got) < 200, got)
    raw, odd, short = FULL.encode(), [], 0
    for n in range(0, len(raw), 3):
        got = read(raw[:n])
        if isinstance(got, Exception):
            odd.append((n, got))
        elif isinstance(got, str):
            short += 1
            if not got.startswith("setup.toml") or "\n" in got:
                odd.append((n, got))
    check(f"cut off at any of {len(raw) // 3} places: refused in one line, or read as far as it goes", not odd and 20 < short < len(raw) // 3, odd[:3] or short)
    odd = []
    for _ in range(120):
        b = bytearray(raw)
        for _ in range(random.randint(1, 4)):
            b[random.randrange(len(b))] = random.choice(b'"[]{}=\n\\#\x00\xff.a0')
        got = read(bytes(b))
        if isinstance(got, Exception):
            odd.append((bytes(b), got))
    check("120 files with a few wrong letters: never anything but settings or plain words", not odd, odd[:1])
    (OUT / "folder.toml").mkdir()
    try:
        got = parts.read(OUT / "folder.toml")
    except parts.Wrong as e:
        got = str(e)
    check("a folder with that name is refused, not taken for no file", isinstance(got, str) and got.startswith("folder.toml cannot be read"), got)


# ---- setup.toml: what stands in it -----------------------------------------
KINDS = {str: '"x"', int: "7", bool: "true", list: '["x"]', dict: "{ x = 1 }", float: "1.5", "date": "2026-12-22"}
WORDS = {str: "text in quotes", int: "a number", bool: "true or false", list: "a list", dict: "a table"}


def the_values():
    odd, n = [], 0
    for table, fields in parts.FIELDS.items():
        for field, kind in fields.items():
            for other, text in KINDS.items():
                if other is not kind:
                    n, got = n + 1, read(f"[{table}]\n{field} = {text}\n")
                    if got != f"setup.toml: {field} in [{table}] should be {WORDS[kind]}":
                        odd.append((table, field, text, got))
    check(f"every setting, with every wrong type ({n}): refused, with its name, its part and what it should be", n > 100 and not odd, odd[:2])
    got = [read(f"[addons]\n{field} = {text}\n") for field in parts.FIELDS["addons"] for text in ("[1]", '["dice", 1]', '[["dice"]]')]
    check("add-ons that are no names: refused with the setting they stand in", all(isinstance(x, str) and x.endswith("in [addons] should be a list of names in quotes") for x in got) and isinstance(read('[addons]\nuse = []\nextra = ["dice"]\n'), dict), got)
    got = read("[brain]\nextra = { a = " + "[" * 100000 + "]" * 100000 + " }\n")
    check("brackets without an end: refused in plain words", isinstance(got, str) and "too many brackets" in got, got)
    odd = []
    address = 'address = "http://127.0.0.1:1/v1"\n'
    for (table, field), choices in parts.CHOICES.items():
        for word in ("", "nonsense", choices[0].upper(), choices[0] + " ", *choices):
            text = f'[{table}]\n{field} = "{word}"\nmodel = "m"\n'
            if field == "maker":
                text += 'use = "api"\n'
            native = field == "maker" and word == "anthropic"
            got = read(text if native else text + address)
            if word in choices:
                ok = isinstance(got, dict) and got[table].get(field) == word
            else:
                ok = isinstance(got, str) and all(x in got for x in (field, table, *choices))
            if not ok:
                odd.append((table, field, word, got))
            if native:
                put(text + address)
                error, _ = quiet(parts.read)
                check(f"[{table}] refuses a custom address for Anthropic", isinstance(error, parts.AddressConflict) and "-Address" in str(error), error)
    check("where there is a choice: each one is taken as written, anything else is told what there is", not odd, odd[:2])
    for text, says in (("[brian]\nuse = 1", "no part called [brian]"), ('use = "claude"', "no part called [use]"), ("brain = 3", "no part called [brain]"), ("[[brain]]\nuse = 'claude'", "no part called [brain]"),
                       ("[brain.deep]\na = 1", "no setting called deep"), ("[voice]\nUse = 'none'", "no setting called Use"), ("[ears]\nspeed = 100", "no setting called speed"), ("[brain]\nuse = 'claude'\nuse = 'local'", "cannot be read")):
        got = read(text)
        check(f"not known or not possible: {says}", isinstance(got, str) and says in got, got)
    speeds = {n: isinstance(read(f"[voice]\nspeed = {n}"), dict) for n in (-100, 0, 49, 50, 300, 301, 10 ** 30)}
    check("speed: 50 to 300, both of them included", speeds == {-100: False, 0: False, 49: False, 50: True, 300: True, 301: False, 10 ** 30: False}, speeds)
    check("this PC's ears off: only a trouble for the voice that needs them", [isinstance(read(f'[voice]\nuse = "{v}"\n[ears]\nuse = "off"'), dict) for v in ("chatgpt", "none", "local")] == [True, True, False])
    webs = {a: parts.web(a) for a in ("http://127.0.0.1:8000/v1", "https://example.com", "http://[::1]:8000/v1", "http://münchen.example", "", "example.com:80", "ftp://example.com", "http://", "http://[::1", "http://x:0", "http://x:99999", "http://x:abc", "http://me:pw@example.com", "http://example.com/?key=1", "http://" + "a" * 64 + ".example")}
    check("where a speech server could be, and where not", list(webs.values()) == [True] * 4 + [False] * 11, webs)
    check("a speech server without a place is refused for the ears and for the voice", all("say where the speech server" in str(read(t)) for t in ('[ears]\nuse = "server"', '[voice]\nengine = "server"\naddress = "nowhere"')))
    said = dict(brain=dict(use="local", model="m", extra=dict(top_k=1)), voice=dict(use="none"))
    had = json.dumps(said); one, two = parts.read(said=said), parts.read(said=said)
    check("trying out settings changes nothing in them, and gives the same twice", json.dumps(said) == had and one == two and "address" in one["brain"], said)
    whole = read('[brain]\nuse = "local"\nmodel = "m"\n')
    check("what is filled in for the thinker is not the brain's own table", whole["thinker"] is not whole["brain"] and whole["thinker"]["extra"] is not whole["brain"]["extra"])


def servers():
    for name, text in (("a name in capitals", '[servers.Files]\ncommand = "x"'), ("one letter", '[servers.f]\ncommand = "x"'), ("25 letters", f"[servers.{'a' * 25}]\ncommand = 'x'"), ("a dot in it", '[servers."a.b"]\ncommand = "x"'), ("a line end in it", '[servers."ab\\n"]\ncommand = "x"'),
                       ("no table", "servers = 3"), ("a list", "[[servers]]\ncommand = 'x'"), ("a text where the part should be", '[servers]\nfiles = "npx"'), ("no command", "[servers.files]\nargs = []"), ("an empty command", '[servers.files]\ncommand = "  "'), ("a list as the command", '[servers.files]\ncommand = ["npx"]'),
                       ("numbers as args", '[servers.files]\ncommand = "x"\nargs = [1]'), ("a text as args", '[servers.files]\ncommand = "x"\nargs = "-y"'), ("something unknown", '[servers.files]\ncommand = "x"\nenv = { A = "b" }'), ("a name with a space as key", '[servers.files]\ncommand = "x"\nkeys = ["A B"]')):
        got = read(text)
        check(f"a server with {name} is refused", isinstance(got, str) and got.startswith("setup.toml: "), got)
    check("the shortest and the longest name are fine", all(isinstance(read(f'[servers.{n}]\ncommand = "x"'), dict) for n in ("ab", "a" * 24, "a-1_b")))


# ---- what looks like a key ---------------------------------------------------
def keys():
    tail = "Zq7" * 8 + "x9"          # made up, and in no name of anything
    for start in ("sk-", "sk_", "sk-ant-api03-", "sk-or-v1-", "sk-proj-"):
        for part in ("brain", "thinker"):
            got = read(f'[{part}]\nuse = "api"\nmodel = "m"\nkey = "{start + tail}"\n')
            check(f"a key itself ({start}...) in [{part}]: refused, and not repeated", isinstance(got, str) and "that is a key itself" in got and tail not in got, got)
    for start in ("sk-", "ghp_", "github_pat_", "xoxb-", "glpat-", "ntn_"):
        got = read(f'[servers.files]\ncommand = "npx"\nkeys = ["FILES_TOKEN", "{start + tail}"]\n')
        check(f"a key itself ({start}...) for a server: refused, and not repeated", isinstance(got, str) and "never a key itself" in got and tail not in got, got)
    check("names of variables that only begin like a key are fine", isinstance(read('[servers.files]\ncommand = "npx"\nkeys = ["GHP_TOKEN", "secret_for_my_own_files_A", "SK_THING", "_x"]\n'), dict))
    for name, text in ("the quote at the end is missing", f'[brain]\nuse = "api"\nkey = "{tail}\n'), ("no quotes at all", f"[brain]\nkey = {tail}\n"), ("a number too many", f'[brain]\nkey = "{tail}" 3\n'), ("a wrong setting beside it", f'[brain]\nuse = "api"\nkey = "{tail}"\ncontext = "8k"\n'), ("a list of them", f'[brain]\nkey = ["{tail}"]\n'):
        got = read(text)
        check(f"a file with a key in it and a mistake, {name}: the key is not in the message", isinstance(got, str) and tail not in got, got)
    for start in ("sk-", "sk_", "sk-or-v1-"):
        put(""); before = FILE.read_bytes()
        got, said = main("--brain", "api", "--key", start + tail, "--model", "m", "--yes")
        check(f"--key {start}...: stops, does not repeat it, writes nothing", isinstance(got, SystemExit) and "NAME of an environment variable" in said and tail not in said and FILE.read_bytes() == before and not FILE.with_name("setup.new.toml").exists(), said)
    os.environ["LAB_MADE_UP_KEY"] = tail
    got, said = main("--brain", "api", "--address", "https://example.com/v1", "--key", "LAB_MADE_UP_KEY", "--model", "m", "--voice", "none", "--yes")
    s = parts.read(); words = " ".join([said, parts.leaves(s), str(parts.told(s)), parts.about(s), FILE.read_text("utf-8")])
    check("a key that is in its variable: its value is neither printed nor kept, only its name", s["brain"]["key"] == "LAB_MADE_UP_KEY" and "LAB_MADE_UP_KEY" in words and tail not in words, words)
    check("and without one that is missing it says how to set it", "is not set" in quiet(configure.api, Fake(key="LAB_NOT_THERE_KEY", maker="", address="https://example.com/v1", model="m", yes=True))[1] and "is not set" not in said, said)


# ---- configure.py: writing it ----------------------------------------------
LETTERS = 'abz AZ09_-./:\\"\'#=[]{}\t\n\rü日😀\u2028'


def writing():
    odd, text = [], lambda: "".join(random.choice(LETTERS) for _ in range(random.randint(1, 12)))
    for _ in range(40):
        want = dict(brain=dict(use="local", model=text(), address=f"http://127.0.0.1:{random.randint(1, 65535)}/v1", context=random.randint(1, 10 ** 6), sees=random.random() < .5, extra={text().replace("😀", "ö"): random.choice([text(), 3, .25, 1e-9, True, [1, 2], ["a", text()], dict(deep=text())]) for _ in range(3)}),
                    voice=dict(use="none", name=text(), address=text(), speed=random.randint(50, 300)), addons=dict(leave_out=[text(), text()]), servers=dict(files=dict(command="x" + text(), args=[text()], keys=["A_B"])))
        configure.write(want)
        if configure.before() != want:
            odd.append((want, configure.before()))
    check("40 made-up setups with quotes, line ends and letters of all kinds come back the same", not odd, odd[:1])
    check("an empty part is left out", (configure.write(dict(brain=dict(use="claude"), thinker={}, ears={})), "thinker" not in FILE.read_text("utf-8") and configure.before() == dict(brain=dict(use="claude")))[1])
    put(BOM + FULL.encode()); old = FILE.read_bytes(); aside = FILE.with_name("setup.before.toml"); aside.unlink(missing_ok=True)
    got, said = quiet(configure.write, dict(brain=dict(use="gemini")))
    check("what the program would not accept is not written: it stops, says why under the right name, and leaves nothing behind", isinstance(got, SystemExit) and "setup.toml: use in [brain] can be" in said and "setup.new" not in said and FILE.read_bytes() == old and not aside.exists() and [p.name for p in FILE.parent.iterdir()] == ["setup.toml"], (said, list(FILE.parent.iterdir())))
    main("--voice", "none")
    now = configure.before()
    check("only the voice is chosen: all else stays, also from a file with a mark in front", (now["voice"], now["brain"]["model"], now["brain"]["extra"], now["thinker"], now["addons"], now["servers"]["files"]["args"]) == (dict(use="none"), "Modell-Zoë", {"temperature": .7, "top k": 20}, dict(use="claude"), dict(leave_out=["media"]), ["-y", "thing"]), now)
    check("and the old file is kept beside it, byte for byte", aside.read_bytes() == old)
    for name, broken in ("half of it", FULL.encode()[:90]), ("UTF-16", FULL.encode("utf-16")), ("an unknown part", b"[engine]\nx = 1\n"):
        put(broken)
        check(f"a file that is wrong ({name}) counts as nothing", configure.before() == {})
        got, said = main("--yes")
        check("  it says so, and does not write over it unasked", isinstance(got, parts.Wrong) and FILE.read_bytes() == broken, (got, said))
        for change in (("--voice", "none"), ("--brain", "claude"), ("--model", "other")):
            got, said = main(*change, "--yes")
            check(f"  just {change[0]}: it cannot keep the other choices, so it stops", isinstance(got, parts.Wrong) and FILE.read_bytes() == broken, (got, said))
            put(broken)
        main("--brain", "claude", "--voice", "none", "--yes")
        check("  he chooses again: that works, and the wrong one is kept beside it", configure.before() == dict(brain=dict(use="claude"), voice=dict(use="none")) and aside.read_bytes() == broken, configure.before())
    put('[brain]\nuse = "claude"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n')
    main("--voice", "local", "--yes")
    check("the local voice switches the ears on that it needs", configure.before()["ears"]["use"] == "small", configure.before())
    keep, parts.NOW = parts.NOW, None
    put("[brain\n"); shown = parts.shown(); parts.NOW = keep
    check("a wrong file: the windows still open, with the usual parts", shown == parts.read(said={}))
    bases = {a: configure.base(a) for a in ("localhost:1234", "http://x:1/", "http://x/v1/", "https://example.com/api/v1", "[::1]:8080")}
    check("an address as people type it", list(bases.values()) == ["http://localhost:1234/v1", "http://x:1/v1", "http://x/v1", "https://example.com/api/v1", "http://[::1]:8080/v1"], bases)


def answers():
    """Another program has the port, or a model server answers something unexpected."""
    was, odd = configure.get, []
    asks = dict(models=(lambda: configure.models("x"), None), ollama=(lambda: configure.ollama("x"), None), can=(lambda: configure.can("x", "m"), []), sizes=(lambda: configure.sizes("x"), {}), quick=(lambda: configure.quick("x", "qwen3-27b"), ""), little=(lambda: configure.quick("x", "glimmer-1.5"), ""))
    try:
        for text in ("5", "null", "[]", '"x"', "[" * 100000, '{"data": 5, "capabilities": 5, "models": 5, "choices": 5}', '{"data": [1], "models": [1], "choices": [{"message": []}]}', '{"data": [{"id": 1}], "choices": [{"message": {"content": 5}}]}'):
            configure.get = lambda *a, **k: json.loads(text)
            for name, (ask, nothing) in asks.items():
                try:
                    got = ask()
                except Exception as e:
                    got = e
                if got != nothing:
                    odd.append((name, text[:60], got))
        check("odd answers from a server count as none, whoever asks", not odd, odd[:3])
        configure.get = lambda *a, **k: dict(version="1", capabilities=["vision"])
        check("  and right ones are still taken", (configure.ollama("http://x/v1"), configure.can("x", "m")) == ("http://x", ["vision"]))
    finally:
        configure.get = was
    typed = ["\u00b2", "3", "x", "2"]
    configure.input = lambda *_: typed.pop(0)
    try:
        got = quiet(configure.choose, "Which?", [("a", "A"), ("b", "B")], False)[0]
    except ValueError as e:
        got = e
    finally:
        del configure.input
    check("a small raised 2 is no number to choose by: he is asked again", got == "b", got)


# ---- settings.json ---------------------------------------------------------
def switches():
    import agents, app, dictate, inbox, listen, meter, narrate, privacy, silent
    count = iter(range(10 ** 6))

    def start(data, logs=False):
        """The program's own first look at this file: (its settings, what it tells him, the folder)."""
        home = OUT / f"data{next(count)}"; (home / "calls").mkdir(parents=True)
        if logs:
            (home / "calls" / "2026-01-01.jsonl").write_text("{}\n")
        if data is not None:
            (home / "settings.json").write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        s = app.Server(port=47799, logs=home / "calls")
        return s.settings, s.lost, home
    first, lost, home = start(None)
    check("no file: as on the first day, nothing to tell, and logs get an end", not lost and first["record"] is True and first["listen"] is False and first["inbox"] is False and first["keep"] == privacy.KEEP == json.loads((home / "settings.json").read_text())["keep"], first)
    check("an older file without an end for logs, and logs are there: they stay", start(dict(record=False), logs=True)[0]["keep"] == 0 and start(dict(record=False))[0]["keep"] == privacy.KEEP)
    got, lost, home = start(BOM + json.dumps(dict(keep=7, name="Zoë", steps=True, inbox=True, silent=True), ensure_ascii=False).encode())
    check("a mark in front, as editors put it: read all the same", not lost and (got["keep"], got["name"], got["steps"], got["inbox"], got["silent"]) == (7, "Zoë", True, True, True) and silent.on, (got, lost))
    check("  also by the messages and the switch for silence", inbox.Inbox.chosen(Fake(host=Fake(data=home))).get("inbox") is True)
    start(dict(keep=7)); check("silence ends with the next start without it", not silent.on)
    got, lost, home = start(dict(first, keep=9, glow=.4, from_tomorrow=dict(a=1), agents="yes", listen=1, record=None, hold=5, language=["de"], words={}))
    check("wrong types and names from another version are passed over, the rest holds", not lost and got["keep"] == 9 and got == dict(first, keep=9), {k: v for k, v in got.items() if first.get(k) != v})
    check("  and the file is not touched for it", "from_tomorrow" in json.loads((home / "settings.json").read_text()))
    got, _, home = start(dict(record=False, from_tomorrow=5)); kept = json.loads((home / "settings.json").read_text())
    check("an older file gets its end for logs written in, and loses nothing", kept == dict(record=False, from_tomorrow=5, keep=privacy.KEEP), kept)
    whole = json.dumps(dict(keep=5, name="Zoë", listen=True, inbox=True, agents=True, nudge=False), ensure_ascii=False).encode()
    damaged = [("empty", b""), ("only a mark", BOM), ("zeros", bytes(200)), ("UTF-16", whole.decode().encode("utf-16")), ("a list", b"[1, 2]"), ("null", b"null"), ("a number", b"5"), ("a text", b'"x"'), ("brackets without an end", b"[" * 100000), *((f"cut off after {n}", whole[:n]) for n in range(1, len(whole), 23))]
    for name, data in damaged:
        got, lost, home = start(data)
        beside = home / "settings.unreadable.json"
        ok = "could not be read" in lost and got == dict(first, keep=0) and beside.is_file() and beside.read_bytes() == data and json.loads((home / "settings.json").read_text()) == dict(keep=0)
        check(f"damaged ({name}): he is told, nothing private is switched on, logs stay, the file is kept beside", ok, (lost, got.get("keep"), sorted(p.name for p in home.iterdir())))
    # the parts that look for themselves, on every kind of file
    look = OUT / "look"; look.mkdir(); me = Fake(host=Fake(data=look)); (look / "settings.json").unlink(missing_ok=True)
    every = lambda: (narrate.Narrate.on(me), listen.Listen.on(me))
    check("no file: logs have an end, limits are the usual ones", privacy.Privacy.days(me) == privacy.KEEP and all(meter.limit(look, k) == v for k, v in meter.LIMITS.items()) and every() == (False, False) and not silent.kept(look))
    (look / "settings.json").write_bytes(BOM + json.dumps(dict(keep=7, steps=True, listen=True, nudge=False, language="de")).encode())
    check("a mark in front: each part that looks for itself reads it too, so old logs do go", (privacy.Privacy.days(me), *every()) == (7, True, True), (privacy.Privacy.days(me), *every()))
    looked = []
    with contextlib.suppress(AttributeError):   # the stand-in has nothing for what comes after the look
        agents.Agents.notice(Fake(host=me.host, look=lambda: looked.append(1) or [], hooks={}, nudge=Fake(look=lambda *a: ([], [])), written={}, front="", rows=[]))
    check("  and no reminders about waiting agents, when he switched them off", not looked, looked)
    class Writes:                               # stands in for the dictation, and only takes what it is started with
        on, sound = False, None
        def __init__(self, s): pass
        def start(self, key, kept, *_, first):
            check("  and starting dictation by key adds no words", first == "", first)
            looked.append(kept)
    was, dictate.Dictation = dictate.Dictation, Writes; looked.clear()
    try:
        app.Session.dictate(Fake(data=look, kept_settings=lambda: app.Session.kept_settings(Fake(data=look)), mode="", dictation=Writes(0), before_it="", ears=None, set_mode=lambda *a, **k: None, log=lambda *a, **k: None), key=True)
    finally:
        dictate.Dictation = was
    check("  and dictation starts with his language", looked and isinstance(looked[0], dict) and looked[0].get("language") == "de", looked)
    odd = []
    for name, data in damaged:
        if data[:2] == b"[[":
            continue                            # the start has put that one aside before any of them looks
        (look / "settings.json").write_bytes(data)
        try:
            seen = (privacy.Privacy.days(me), [meter.limit(look, k) for k in meter.LIMITS], inbox.Inbox.chosen(me).get("inbox"), *every(), silent.kept(look))
        except Exception as e:
            seen = e
        if seen != (0, list(meter.LIMITS.values()), None, False, False, False):
            odd.append((name, seen))
    check("damaged, and read by each part for itself: no log is deleted, limits stay usual, nothing listens or reads", not odd, odd[:2])
    seen = {}
    for keep in (0, 1, 30, -1, "30", None, True, [30], 1.5):
        (look / "settings.json").write_text(json.dumps(dict(keep=keep))); seen[repr(keep)] = privacy.Privacy.days(me)
    check("only a real number of days ever lets logs go", seen == {"0": 0, "1": 1, "30": 30, "-1": 0, "'30'": 0, "None": 0, "True": 0, "[30]": 0, "1.5": 1.5}, seen)
    odd = []
    for name in meter.LIMITS:
        for value in (-10 ** 9, 10 ** 9, 1e300, float("nan"), float("inf"), "5", None, True, [], meter.AT_LEAST[name], meter.AT_MOST[name]):
            (look / "settings.json").write_text(json.dumps({name: value})); n = meter.limit(look, name)
            if not meter.AT_LEAST[name] <= n <= meter.AT_MOST[name] or type(value) not in (int, float) and n != meter.LIMITS[name]:
                odd.append((name, value, n))
    check("a limit never leaves its bounds, whatever stands there", not odd, odd[:3])


for part in (the_file, the_values, servers, keys, writing, answers, switches):
    try:
        part()
    except (Exception, SystemExit) as e:
        check(f"{part.__name__} runs to its end", False, e)
print(f"{good}/{good + bad}")
sys.exit(bad > 0)

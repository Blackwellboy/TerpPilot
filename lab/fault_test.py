"""src/fault.py: where something went wrong, and never a word of what it was about. Plain Python: no model, no window.

    python lab/fault_test.py
"""
import os, re, sys, tempfile, threading
from pathlib import Path
from types import SimpleNamespace as Fake
SRC = Path(__file__).resolve().parents[1] / "src"
sys.path[:0] = [str(SRC)]; sys.stdout.reconfigure(encoding="utf-8")
import fault
OUT = Path(tempfile.mkdtemp(prefix="fault-", dir=os.environ.get("TERPPILOT_OUT") or None)); failed = []


def check(name, ok, seen=""): print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   | {seen!r}"[:900]), flush=True); ok or failed.append(name)


def load(name, file, text):
    """A practice module, as if it lay in that file."""
    module = type(sys)(name); module.__file__ = str(file); sys.modules[name] = module
    exec(compile(text, str(file), "exec"), module.__dict__); return module


def caught(f, *a):
    try: f(*a)
    except BaseException as e: return e


PART = '''
class Trouble(Exception): pass
class Stop(Exception): pass
def put(word):
    private = word
    raise Trouble(f"there is no {private} in C:/Users/{word}/taxes.docx")
def act(word, how):
    try: put(word)
    except Trouble as e:
        if how == "from": raise Stop(str(e)) from e
        if how == "none": raise Stop(word) from None
        raise Stop(str(e))
def look(word): return {}[word]
def helped(word): return look(word)
def deep(word, n): return deep(word, n - 1) if n else look(word)
def forever(word): return forever(word)
def chain(word, n):
    try: chain(word, n - 1) if n else put(word)
    except Exception as e: raise Stop(word * n) from e
def named(word): raise type(word, (Trouble,), {})(word)
def through(f, word): return f(word)
def circle(word):
    a, b = Trouble(word), Stop(word); a.__cause__, b.__cause__ = b, a; raise a
class Nasty(Exception):
    def __str__(self): raise RuntimeError("Berta")
    __repr__ = __str__
def nasty(word): raise Nasty(word)
'''
part = load("practice_part", SRC / "practice_part.py", PART)
addon = load("addon_berta_bank", OUT / "berta_bank/addon.py", "class BertaBalance(ValueError): pass\ndef berta_login(word): raise BertaBalance(word)\ndef calls(f, word): return f(word)\n")
outside = load("elsewhere_berta", OUT / "berta.py", "def berta(f, *a): return f(*a)\n")

one = fault.code(caught(part.act, "Berta", "")); check("the example: the kind and the place, and what it came from", re.fullmatch(r"Stop practice_part\.act:\d+ < Trouble practice_part\.put:\d+ via practice_part\.act:\d+", one), one); print("    ", one)
where = lambda name: next(i for i, line in enumerate(PART.split("\n"), 1) if name in line)
check("the lines are the right ones", f"put:{where('raise Trouble(f')}" in one and f"act:{where('        raise Stop(str(e))')}" in one, one)
WAYS = dict(context=lambda w: part.act(w, ""), cause=lambda w: part.act(w, "from"), hidden=lambda w: part.act(w, "none"), key=part.look, helper=part.helped, named=part.named, circle=part.circle, nasty=part.nasty, chain=lambda w: part.chain(w, 30),
            addon=addon.berta_login, into=lambda w: part.through(addon.berta_login, w), out=lambda w: part.through(lambda x: addon.calls(part.look, x), w), outside=lambda w: outside.berta(part.look, w), number=lambda w: int(w), file=lambda w: open(f"/{w}/{w}.txt"))
for name, f in WAYS.items():
    a, b = (fault.code(caught(f, w)) for w in ("Berta", "Wilma Feuerstein"))
    check(f"{name}: no word of his, and the same for other words", a == b and a and not re.search(r"(?i)berta|wilma|users|docx|[/\\]|[\"']", a) and len(a) <= fault.MOST, (a, b))
say = lambda name: fault.code(caught(WAYS[name], "Berta"))
check("a file that is not in src/ is not named, a lab file neither", say("number") == "ValueError" and "elsewhere" not in say("outside") and "fault_test" not in say("outside"), (say("number"), say("outside")))
check("an add-on is only called that, its own kind of exception by what it is made from", say("addon") == "ValueError add-on" and re.fullmatch(r"ValueError add-on via practice_part\.through:\d+", say("into")), (say("addon"), say("into")))
check("behind it the program's own part still shows", re.fullmatch(r"KeyError practice_part\.look:\d+ via add-on", say("out")), say("out"))
check("a class made on the way can be called after anything: the one it is made from counts", say("named").startswith("Trouble practice_part.named:"), say("named"))
check("also behind `from None`", " < Trouble practice_part.put:" in say("hidden"), say("hidden"))
deep = fault.code(caught(part.deep, "Berta", 200)); check("200 deep: one line for all of it", re.fullmatch(r"KeyError practice_part\.look:\d+ via practice_part\.deep:\d+", deep), deep)
endless = fault.code(caught(part.forever, "Berta")); check("without an end: the same", re.fullmatch(r"RecursionError practice_part\.forever:\d+", endless), endless)
long = say("chain"); check("a long chain: its beginning and what it all came from", long.count(" < ") == fault.LINKS and " < ... < Trouble practice_part.put:" in long, long)
check("what is no exception gives nothing", [fault.code(x) for x in (None, "Berta", ValueError)] == ["", "", ""]); check("one that was never raised: its kind", fault.code(KeyError("Berta")) == "KeyError")


# a real app.py: the hook for threads that die, and what gets into the report
import app
kept, seen = threading.excepthook, []; threading.excepthook = seen.append; server = Fake(data=OUT, NOTING=threading.Lock()); server.note_down = lambda text: app.Server.note_down(server, text)
try:
    app.Server.watch_threads(server)
    for word in ("Berta", "Wilma"): t = threading.Thread(target=part.helped, args=(word,), name=word); t.start(); t.join()
    t = threading.Thread(target=sys.exit); t.start(); t.join()
finally: threading.excepthook = kept
text = (OUT / "trouble.txt").read_text("utf-8") if (OUT / "trouble.txt").exists() else ""
check("a thread that dies: one line for the same place, without a word", re.fullmatch(r"[\d-]+ [\d:]+ a thread died: KeyError practice_part\.look:\d+ via practice_part\.helped:\d+\n", text), text); check("whoever listened before still hears of it", len(seen) == 3, len(seen))

import shutil; shutil.rmtree(OUT, ignore_errors=True)
print(f"{len(failed)} failed", *failed, sep="\n  "); os._exit(bool(failed))

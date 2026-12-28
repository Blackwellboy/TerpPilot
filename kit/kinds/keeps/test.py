"""The add-on's own test. python kit/kit.py check NAME runs it. kit/practice.py says what a and host can do."""
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
file = a.real.file                              # in a folder of the test's own, gone afterwards


def do(act, **more):
    return a.serve(dict(more, do="keeps", act=act), None)


def fails(act, says, **more):
    try:
        raise SystemExit(f"it did not mind: {do(act, **more)}")
    except RuntimeError as e:
        assert says in str(e), e


assert a.quick("count one more coffee", None) == dict(do="keeps", act="add", what="coffee")
assert a.quick("count the words in this", None) is None, "it took a sentence that is not its own"
assert do("show") == "Nothing is counted yet." and a.way_back(dict(act="show")) == {}         # it only looked, so "undo that" goes to what was done before
assert do("add", what="Coffee") == "coffee: 1." and do("add", what="coffee", n=2) == "coffee: 3."

# "undo that" takes back the last one, and only as long as nothing else has changed it
back = a.way_back(dict(act="add"))
assert do("undo", mark=back["mark"]) == "coffee is back at 1." and do("show", what="coffee") == "coffee: 1."
fails("undo", "changed since", mark=back["mark"])
fails("undo", "changed since")

# what makes no sense changes nothing
for step in (dict(), dict(what="tea", n=0), dict(what="tea", n="many"), dict(what="x" * 50)):
    fails("add", "what to count", **step)
assert do("show") == "coffee: 1."

# another start finds it again, and a damaged file is kept
again = type(a.real)(a.real.host)
assert again.serve(dict(act="show"), None) == "coffee: 1."
file.write_text('{"coffee": 1', "utf-8")
fails("show", "could not be read")
assert file.with_name(f"{a.name}-damaged.json").read_text("utf-8") == '{"coffee": 1' and do("show") == "Nothing is counted yet."
assert not host.asked and not host.aloud, "nothing here can be lost, so nothing is asked"
print("ok")

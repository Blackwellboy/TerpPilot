"""The add-on's own test. It never asks the real site: host.web holds the answers. python kit/kit.py try NAME title=Dune does ask it."""
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)


def at(title):
    return f"https://openlibrary.org/search.json?title={title}&limit=1&fields=title%2Cauthor_name%2Cfirst_publish_year"


def fails(title, says):
    try:
        said = a.serve(dict(do="site", title=title), None)
        raise SystemExit(f"it did not mind: {said}")
    except RuntimeError as e:
        assert says in str(e), e


assert a.quick("Look up the book Rain Man.", None) == dict(do="site", title="Rain Man", more=True)
assert a.quick("Book a table.", None) is None, "it took a sentence that is not its own"

host.web[at("Dune")] = dict(docs=[dict(title="Dune", author_name=["Frank Herbert"], first_publish_year=1965)])
assert a.serve(dict(do="site", title=" Dune "), None) == "Open Library has Dune by Frank Herbert, first out in 1965."
host.web[at("Nobody")] = dict(docs=[])
assert a.serve(dict(do="site", title="Nobody"), None) == "Open Library knows no book called Nobody."
host.web[at("a%26limit%3D9")] = dict(docs=[dict(title="x\n" * 500)])
assert len(a.serve(dict(do="site", title="a&limit=9"), None)) < 150, "words from outside have no end"

# the site is down, or answers something else
for n, wrong in enumerate((404, 500, [], "<html>", dict(docs=[1]), dict(docs=[dict(author_name="x")]))):
    host.web[at(f"b{n}")] = wrong
    fails(f"b{n}", "")

# what makes no sense is not sent at all
sent = len(host.fetched)
for title in ("", None, 5, "x" * 500):
    fails(title, "title of the book")
assert len(host.fetched) == sent and not host.asked
print("ok")

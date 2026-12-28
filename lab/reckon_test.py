"""The add-on reckon: its own test, that it takes no sentence that belongs to somebody else, and on Windows the clock of Windows itself.

    python lab/reckon_test.py
"""
import ast
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

TOP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOP / "kit"), str(TOP / "lab"), str(TOP / "src")]
import reflex
from kit import ORDINARY
from practice import load

r = subprocess.run([sys.executable, str(TOP / "addons" / "reckon" / "test.py")], capture_output=True, text=True, encoding="utf-8")
assert r.returncode == 0, r.stdout + r.stderr
a, host = load(TOP / "addons" / "reckon")
theirs = [*ORDINARY, *(n.value for n in ast.walk(ast.parse((TOP / "lab" / "commands_test.py").read_text("utf-8"))) if isinstance(n, ast.Constant) and isinstance(n.value, str))]         # read and not imported: that one ends the program
assert len(theirs) > 200
took = [x for x in theirs if a.quick(x, None)]
assert not took, f"it took what is not its own: {took}"
mine = ["What's 18 percent of 240?", "72 Fahrenheit in Celsius.", "3 PM in Tokyo, my time."]
assert all(a.quick(x, None) and not reflex.shaped(reflex.gist(x)) for x in mine)

if sys.platform == "win32":
    clock, at = a.module.clock, lambda month: datetime(2026, month, 15, tzinfo=timezone.utc).timestamp()
    got = [clock.ahead(z, at(m)) / 3600 for z, m in (("Asia/Tokyo", 1), ("America/New_York", 1), ("America/New_York", 7), ("Asia/Kolkata", 1), ("Australia/Sydney", 1), ("Australia/Sydney", 7))]
    assert got == [9, -5, -4, 5.5, 11, 10], got
    for zone in {*clock.PLACES.values()}:
        clock.ahead(zone, at(1))
print(f"ok, {len(theirs)} sentences of others left alone")

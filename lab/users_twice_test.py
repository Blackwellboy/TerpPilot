"""One name for two things: a rule given twice at the top of a file of src, or a pattern compiled twice in one __init__. No window, no model: it only reads.

    python lab/users_twice_test.py

Two branches each needed a name, and after the merge the second took the place of the first everywhere: three rules about yes and stop were off, and nothing said so.
lab/check.py knows this for NAMES LIKE THIS and for functions. This one also looks at the other names, at a function and a value of one name, and into __init__.
"""
import ast, sys
from pathlib import Path
SRC = Path(__file__).resolve().parents[1] / "src"; sys.stdout.reconfigure(encoding="utf-8")
MEANT = set()           # ("words.py", "NAME") that is given twice on purpose


def stored(x): return {n.id for n in ast.walk(x) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


def compiles(x): return any(isinstance(n, ast.Call) and "compile" in (getattr(n.func, "attr", ""), getattr(n.func, "id", "")) for n in ast.walk(x))


def given(x):
    """The names that one line at the top gives, and what they get."""
    if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): return {x.name}, None
    if isinstance(x, ast.Assign): return set().union(*map(stored, x.targets)), x.value
    if isinstance(x, ast.AnnAssign) and x.value: return stored(x.target), x.value
    return set(), None


def twice(text):
    """(line, name, line of the first) for each. X = more(X) goes on with the first one, and is none."""
    tree, had, out = ast.parse(text), {}, []
    for x in tree.body:
        names, value = given(x)
        for n in sorted(names - {"_"}):
            if n in had and not (value and any(isinstance(k, ast.Name) and k.id == n and isinstance(k.ctx, ast.Load) for k in ast.walk(value))): out.append((x.lineno, n, had[n]))
            had.setdefault(n, x.lineno)
    for start in [f for c in ast.walk(tree) if isinstance(c, ast.ClassDef) for f in c.body if isinstance(f, ast.FunctionDef) and f.name == "__init__"]:
        had = {}            # attribute: (line, is it a pattern)
        for x in sorted((x for x in ast.walk(start) if isinstance(x, (ast.Assign, ast.AnnAssign)) and x.value), key=lambda x: x.lineno):
            pattern = compiles(x.value)
            for a in [a for t in getattr(x, "targets", None) or [x.target] for a in ast.walk(t) if isinstance(a, ast.Attribute) and isinstance(a.ctx, ast.Store) and getattr(a.value, "id", "") == "self"]:
                if a.attr in had and (pattern or had[a.attr][1]): out.append((x.lineno, "self." + a.attr, had[a.attr][0]))
                had.setdefault(a.attr, (x.lineno, pattern))
    return out


bad = n = 0


def ok(what, good, got=""):
    global bad, n
    n += 1; bad += not good
    if not good: print("FAIL", what, got)


# does it find them at all?
for code, name in {"A1 = 1\nB = 2\nA1 = 3": "A1", "yes = rule('a')\nyes = rule('b')": "yes", "def f(): pass\nf = 3": "f", "A, B = 1, 2\nB = 5": "B", "A = B = 1\nB: int = 2": "B", "def f(): pass\ndef f(): pass": "f",
                   "class W: \n def __init__(self, d):\n  self.opens = re.compile(d)\n  self.b = 1\n  self.opens = re.compile('x')": "self.opens", "class W: \n def __init__(self):\n  self.a, self.b = [re.compile(x) for x in 'ab']\n  self.b = 1": "self.b"}.items():
    ok(code, [x[1] for x in twice(code)] == [name], twice(code))
for code in ("A = 1\nA = A + 1", "A = 1\ndef f():\n A = 2", "A = 1\nA += 2", "A = [x for x in y]\nB = [x for x in y]", "class W: \n def __init__(self):\n  self.a = 0\n  self.a = 1", "class W: \n def __init__(self):\n  self.a = re.compile('a')\n def b(self):\n  self.a = 0"):
    ok(code, not twice(code), twice(code))

files = sorted(SRC.rglob("*.py")); ok("there are files to read", len(files) > 50, len(files))
seen = set()
for p in files:
    for line, name, first in twice(p.read_text("utf-8-sig")):
        seen.add((p.name, name))
        ok(f"src/{p.relative_to(SRC).as_posix()}:{line}", (p.name, name) in MEANT, f"{name} is already something else since line {first}: give one of them another name")
ok("every name on the list of meant ones is still given twice", MEANT <= seen, MEANT - seen)
print(f"{n - bad} of {n} right")
sys.exit(bool(bad))

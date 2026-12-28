"""Is there really such a name? Every `file.name` and `Class.name` by which one part of the program uses another one. Python itself only notices when that line runs.

    python lab/exists_test.py
"""
import ast, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import native
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def given(body):
    """The names that these lines make."""
    out = set()
    for n in body:
        for x in [n] if isinstance(n, DEFS) else ast.walk(n):
            if isinstance(x, DEFS): out.add(x.name)
            elif isinstance(x, (ast.Import, ast.ImportFrom)): out |= {(a.asname or a.name).split(".")[0] for a in x.names}
            elif isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store): out.add(x.id)
    return out


def missing(files):
    """files: {name of the module: its text}. What is used and not there."""
    trees, out = {m: ast.parse(t) for m, t in files.items()}, []
    names = {m: given(t.body) | {"__file__", "__name__", "__doc__", "__dict__"} for m, t in trees.items()}
    classes = {(m, n.name): n for m, t in trees.items() for n in t.body if isinstance(n, ast.ClassDef)}
    own = {k: given(n.body) for k, n in classes.items()}
    for m, t in trees.items():
        for x in ast.walk(t):
            if isinstance(x, ast.Global): names[m] |= set(x.names)
            if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) and isinstance(x.value, ast.Name) and x.value.id in names: names[x.value.id].add(x.attr)        # set from outside
    for k, n in classes.items():
        own[k] |= {x.attr for x in ast.walk(n) if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) and isinstance(x.value, ast.Name) and x.value.id in ("self", "cls", n.name)}

    def has(k, name):
        if k not in classes or name in own[k] or name.startswith("__"):
            return True
        return any(not isinstance(b, ast.Name) or b.id != "object" and has(next((q for q in ((k[0], b.id), *classes) if q in classes and q[1] == b.id), None), name) for b in classes[k].bases)
    for m, t in trees.items():
        files_, parts = {}, {n.name: (m, n.name) for n in t.body if isinstance(n, ast.ClassDef)}
        for x in ast.walk(t):
            if isinstance(x, ast.Import): files_ |= {a.asname or a.name: a.name for a in x.names if a.name in trees}
            if isinstance(x, ast.ImportFrom) and x.module in trees:
                out += [f"{m}.py:{x.lineno} {x.module}.{a.name}" for a in x.names if a.name != "*" and a.name not in names[x.module]]
                parts |= {a.asname or a.name: (x.module, a.name) for a in x.names if (x.module, a.name) in classes}

        def look(n, hidden):
            """hidden: what means something else in this function."""
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                hidden = hidden | {a.arg for a in ast.walk(n.args) if isinstance(a, ast.arg)} | (set() if isinstance(n, ast.Lambda) else {y.id for y in ast.walk(n) if isinstance(y, ast.Name) and isinstance(y.ctx, ast.Store)})
            elif isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                hidden = hidden | {y.id for g in n.generators for y in ast.walk(g.target) if isinstance(y, ast.Name)}
            if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and isinstance(n.value, ast.Name) and (v := n.value.id) not in hidden:
                if not has(parts[v], n.attr) if v in parts else v in files_ and n.attr not in names[files_[v]]: out.append(f"{m}.py:{n.lineno} {v}.{n.attr}")
            for x in ast.iter_child_nodes(n): look(x, hidden)
        look(t, set())
    return out


made = dict(shop="PRICE = 3\nclass Till:\n    open = 1\n    def count(self): self.sum = 2\nclass Big(Till): pass\n",
            street="import shop\nfrom shop import Till, Big\nshop.PRICE, Till.open, Big.sum, Big.count\ndef f(shop): return shop.colour\n")
bad = [] if missing(made) == [] else ["it finds something where nothing is wrong"]
made["street"] += "Big.QUIET\nshop.COST\nfrom shop import Bag\n"
bad += [] if sorted(missing(made)) == ["street.py:5 Big.QUIET", "street.py:6 shop.COST", "street.py:7 shop.Bag"] else [f"it misses some: {missing(made)}"]
ours = {p.stem: p.read_text("utf-8") for p in Path(native.__file__).resolve().parent.glob("*.py")}
bad += missing(ours)
for x in bad: print("FAIL", x)
print(f"{len(ours)} files, " + (f"{len(bad)} names that are not there" if bad else "all good")); sys.exit(bool(bad))

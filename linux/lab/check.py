"""Everything that can be checked without a desktop, a model, a sign-in or a microphone. This is also what GitHub runs for every change in linux/.

    python3 lab/check.py                all of it, in about a minute
    python3 lab/check.py quick          only reads the files: a few seconds
    python3 lab/check.py steps gate     only the tests with these names
    python3 lab/check.py live           on virtual desktops of its own as well, those that are installed here: Xvfb, sway, KWin, GNOME Shell

Your settings, history and windows are left alone. Needs pytest, and for reading pyflakes and shellcheck (both come with every distribution; without them that part is left out and said).
"""
from __future__ import annotations

import ast
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tokenize
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parent
TOP = LAB.parent
CI = bool(os.environ.get("GITHUB_ACTIONS"))
STRICT = {"gate", "closed", "pilot", "ipc", "store", "hands", "commands", "gate_shell", "mcp", "guests", "install", "doctor"}      # who may do what, and what needs a yes: these get no second try
LIMIT = 240
MISTAKES = "UndefinedName UndefinedLocal UndefinedExport ImportStarUsage DuplicateArgument IfTuple AssertTuple IsLiteral MultiValueRepeatedKeyLiteral RaiseNotImplemented ReturnOutsideFunction".split()
SKIP = {"__pycache__", ".git", ".venv", "node_modules", "data", ".pytest_cache", ".ruff_cache"}
TEXT = {".py", ".md", ".txt", ".json", ".js", ".sh", ".yml", ".svg", ".css", ".rules", ".nix", ".in", ".desktop", ""}
PRIVATE = {"a key": r"\bsk-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|\bAKIA[0-9A-Z]{16}|\bAIza[\w-]{30,}|\bhf_[A-Za-z0-9]{20,}|\beyJ[\w-]{15,}\.[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE",
           "a folder of somebody's own": r"/home/(?!you\b|user\b|me\b|ada\b|sam\b|someone\b|somebody\b|runner\b|linuxbrew\b|test\b|[a-z]{1,4}\b)[a-z][\w-]*/"}
LIVE = {        # name: (what it needs, how it is started). Each starts a desktop of its own that nobody sees, and takes it down again
    "x11 openbox": (("Xvfb", "openbox", "xprop"), ["lab/desks/x11.sh", "openbox", "--", sys.executable, "lab/x11_live.py"]),
    "x11 xfwm4": (("Xvfb", "xfwm4", "xprop"), ["lab/desks/x11.sh", "xfwm4", "--", sys.executable, "lab/x11_live.py"]),
    "agents": (("Xvfb", "openbox", "xprop"), [sys.executable, "lab/agents_live.py"]),
    "x11 followup": (("Xvfb", "openbox", "xprop", "dbus-run-session"), [sys.executable, "lab/pilot_live.py", "followup"]),
    "sway": (("sway",), ["lab/desks/sway.sh", sys.executable, "lab/wlr_live.py"]),
    "kwin": (("kwin_wayland", "kcalc", "kate"), [sys.executable, "lab/kwin_live.py"]),
    "gnome": (("gnome-shell", "gnome-calculator", "gnome-text-editor", "gedit"), ["lab/desks/gnome.sh", sys.executable, "lab/gnome_live.py"]),
}


def files() -> list[Path]:
    return sorted(p for p in TOP.rglob("*") if p.is_file() and not p.is_symlink() and not SKIP & set(p.relative_to(TOP).parts) and not p.name.startswith("."))


# ---- what is found by reading ----

def older(text: str) -> list[tuple[int, str]]:
    """What only Python 3.12 allows between the braces of an f-string, and ast lets through there: a backslash, and the quote that the string itself has."""
    out, inside = [], []
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        kind, quote = tokenize.tok_name[t.type], t.string.lstrip("rRfFbBuU")[:3]
        if inside and kind in ("STRING", "FSTRING_START") and ("\\" in t.string or quote[0] == inside[-1]):
            out.append((t.start[0], "Python 3.10 cannot read this f-string: put what is in the braces into a variable first"))
        if kind == "FSTRING_START":
            inside.append(quote)                        # one character, or three
        elif kind == "FSTRING_END":
            inside.pop()
    return out


def lint(path: Path, text: str) -> list[tuple[int, str]]:
    """Only what is certainly wrong. An import that is there for its effect says so in a comment on its line."""
    try:
        tree = ast.parse(text, feature_version=(3, 10))
    except SyntaxError as e:
        return [(e.lineno or 0, f"does not compile: {e.msg}")]
    out, lines = older(text), text.splitlines()
    for x in ast.walk(tree):
        if isinstance(x, ast.Call):
            named = {k.arg: k.value for k in x.keywords}
            if isinstance(named.get("shell"), ast.Constant) and named["shell"].value:
                out.append((x.lineno, "shell=True: give the program a list of words"))
            if "terp" in path.relative_to(TOP).parts[:1] and isinstance(x.func, ast.Attribute) and isinstance(x.func.value, ast.Name) and x.func.value.id == "subprocess" and x.func.attr in ("run", "check_output", "check_call", "call") and not {"timeout", None} & set(named):
                out.append((x.lineno, "a program without a timeout can hang everything"))
    if importlib.util.find_spec("pyflakes"):
        from pyflakes import checker, messages as m
        for x in checker.Checker(tree, str(path)).messages:
            said = x.message % x.message_args
            if isinstance(x, m.UnusedImport):
                if "#" in lines[x.lineno - 1]:
                    continue
            elif isinstance(x, m.RedefinedWhileUnused):
                if not re.match(r"\s*(async )?def |\s*class ", lines[x.message_args[1] - 1]):
                    continue
            elif type(x).__name__ not in MISTAKES:
                continue
            out.append((x.lineno, said))
    for c in (x for x in ast.walk(tree) if isinstance(x, ast.ClassDef)):       # self.name = ... takes the place of a method of that name
        methods = {x.name for x in c.body if isinstance(x, ast.FunctionDef) and not x.decorator_list}
        out += [(x.lineno, f"self.{x.attr} is a method of {c.name}, and this puts something else there") for x in ast.walk(c)
                if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) and isinstance(x.value, ast.Name) and x.value.id == "self" and x.attr in methods]
    return out


def table(text: str) -> list[tuple[int, str]]:
    """packages.txt: nine columns, each probe one that install.sh and the doctor understand."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("#") or not line.strip():
            continue
        part = [x.strip() for x in line.split("|")]
        if len(part) != 9 or not all(part):
            out.append((n, f"has {len(part)} columns, not 9, or an empty one"))
        elif part[1] not in ("must", "nice") or not re.fullmatch(r"py:[\w,]+|cmd:[\w,.+-]+|gi:\w+-[\d.]+", part[2]) or not all(re.fullmatch(r"-|[A-Za-z0-9][\w.+-]*( [A-Za-z0-9][\w.+-]*)*", x) for x in part[4:]):
            out.append((n, "cannot be understood"))
    return out


def links(path: Path, text: str) -> list[tuple[int, str]]:
    """Links in the guides that lead nowhere."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for to in re.findall(r"(?:\]\(|(?:src|href)=\")([^)\"\s]+)", line):
            file, _, part = to.partition("#")
            if re.match(r"[a-z]+:", to):
                continue
            at = (path.parent / file) if file else path
            if not at.exists():
                out.append((n, f"links to {to}, which is not there"))
            elif part and at.suffix == ".md":
                heads = {re.sub(r"[^\w\- ]", "", re.sub(r"[*`]|\[([^]]*)\]\([^)]*\)", r"\1", h)).strip().lower().replace(" ", "-") for h in re.findall(r"^#+ (.+)$", at.read_text("utf-8"), re.M)}
                if part not in heads:
                    out.append((n, f"links to {to}, and there is no such heading"))
    return out


def read(paths: list[Path], tmp: Path) -> list[tuple[Path, int, str]]:
    bad: list[tuple[Path, int, str]] = []
    shells = []
    for p in paths:
        if p.suffix not in TEXT:
            continue
        try:
            text = p.read_text("utf-8")
        except UnicodeDecodeError:
            bad.append((p, 0, "is not UTF-8"))
            continue
        got = [(n, kind) for n, line in enumerate(text.splitlines(), 1) for kind, r in PRIVATE.items() if re.search(r, line)] if "tests" not in p.parts else []
        if p.suffix == ".py":
            got += lint(p, text)
        elif p.suffix == ".json":
            try:
                json.loads(text)
            except ValueError as e:
                got.append((0, f"cannot be read: {e}"))
        elif p.suffix == ".md":
            got += links(p, text)
        elif p.name == "packages.txt":
            got += table(text)
        elif p.suffix == ".js" and shutil.which("node"):
            at = tmp / (p.stem + ".mjs")
            at.write_text(text, "utf-8")
            r = subprocess.run(["node", "--check", str(at)], capture_output=True, text=True, timeout=30)
            if r.returncode:
                got.append((0, "does not compile: " + (re.search(r"^\w*Error: .*", r.stderr, re.M) or [r.stderr[-200:]])[0]))
        if text.startswith("#!") and re.match(r"#!.*\b(ba)?sh\b", text):
            shells.append(p)
            if not os.access(p, os.X_OK):
                got.append((1, "is a script that cannot be run: chmod +x"))
        bad += [(p, *x) for x in got]
    if shells and shutil.which("shellcheck"):
        r = subprocess.run(["shellcheck", "-f", "json", "-S", "warning", *map(str, shells)], capture_output=True, text=True, timeout=120)
        try:
            bad += [(Path(x["file"]), x["line"], f"SC{x['code']}: {x['message']}") for x in json.loads(r.stdout or "[]") if x["level"] == "error" or LAB not in Path(x["file"]).parents]
        except ValueError:
            bad.append((shells[0], 0, "shellcheck could not look at the scripts: " + r.stderr[:300]))
    return bad


# ---- the tests ----

def run(words: list[str], tmp: Path, limit: float = LIMIT, own: bool = True) -> tuple[int | str, float, str]:
    """One program with a home and a runtime folder of its own: (exit code, seconds, what it printed)."""
    at = Path(tempfile.mkdtemp(prefix="", dir=tmp))                     # short names all the way: a socket's may have 107 letters
    (at / "run").mkdir(mode=0o700)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1", TMPDIR=str(at), PYTEST_ADDOPTS=f"--basetemp={at / 'p'}")
    if own:
        env = {k: v for k, v in env.items() if not k.startswith(("TERPPILOT_", "XDG_")) and k not in ("DISPLAY", "WAYLAND_DISPLAY", "SWAYSOCK", "I3SOCK", "HYPRLAND_INSTANCE_SIGNATURE", "DBUS_SESSION_BUS_ADDRESS")}
        env.update(HOME=str(at), XDG_RUNTIME_DIR=str(at / "run"))
    start = time.perf_counter()
    with open(at / "said.txt", "w+b") as said:
        p = subprocess.Popen(words, cwd=TOP, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code: int | str = p.wait(limit)
        except subprocess.TimeoutExpired:
            code = f"not done after {limit:.0f} s"
        finally:
            try:
                os.killpg(p.pid, signal.SIGTERM if p.poll() is None else signal.SIGKILL)       # also what it left behind
                p.wait(5)
            except (ProcessLookupError, PermissionError):
                pass
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
        said.seek(0)
        return code, time.perf_counter() - start, said.read().decode("utf-8", "replace")


def say(good: bool, what: str, seconds: float, more: str = "") -> None:
    print(f"{'PASS' if good else 'FAIL'}  {what:44}{seconds:6.1f} s{more}", flush=True)


def summary(text: str) -> str:
    """The last line of pytest: 12 passed, 1 skipped."""
    m = re.findall(r"^=* ?((?:\d+ \w+(?:, )?)+) in [\d.]+s", text, re.M)
    return "   " + m[-1] if m else ""


def pytest(path: Path) -> list[str]:
    return [sys.executable, "-X", "faulthandler", "-m", "pytest", "-q", "-x", "--tb=short", "-p", "no:cacheprovider", str(path)]


def tests(picked: list[Path], tmp: Path) -> list[str]:
    """Side by side. One that fails because the PC was busy passes when it is alone; those about safety get no second try. Both are told."""
    again, bad = [], []

    def one(p: Path):
        return p, run(pytest(p), tmp)
    with ThreadPoolExecutor(int(os.environ.get("CHECK_AT_ONCE") or min(4, os.cpu_count() or 2))) as pool:
        for p, (code, seconds, text) in pool.map(one, picked):
            name = p.stem.removeprefix("test_")
            if code in (0, 5):                          # 5: all of it was left out, because what it needs is not here
                say(True, name, seconds, summary(text) or "   nothing to do here")
            elif name in STRICT:
                bad.append(name)
                say(False, name, seconds, f"   exit {code}")
                print(tail(text), flush=True)
            else:
                again.append((p, name, text))
    for p, name, text in again:
        code, seconds, more = run(pytest(p), tmp)
        say(code in (0, 5), name, seconds, "   at the second try, alone. The first said:" if code in (0, 5) else f"   exit {code}, twice")
        print(tail(text if code in (0, 5) else more), flush=True)
        if code not in (0, 5):
            bad.append(name)
    return bad


def tail(text: str, lines: int = 40) -> str:
    return "\n".join("      " + x[:300] for x in text.splitlines()[-lines:])


def live(tmp: Path, only: list[str]) -> list[str]:
    bad = []
    for name, (needs, words) in LIVE.items():
        if only and not any(o in name for o in only):
            continue
        missing = [x for x in needs if not shutil.which(x)]
        script = next(w for w in reversed(words) if w.startswith("lab/"))
        if missing or not (TOP / script).exists():
            print(f"LOOK  {name} was left out: {', '.join(missing) or script} is not here", flush=True)
            continue
        words = [str(TOP / w) if w.startswith("lab/") else w for w in words]
        for again in (True, False):                     # windows open late on a busy PC, so a desktop gets a second try. Both are told
            code, seconds, text = run(words, tmp, 600, own=False)
            say(code == 0, "live on " + name, seconds, "" if code == 0 else f"   exit {code}" + ", so once more" * again)
            if code == 0:
                break
            print(tail(text, 60), flush=True)
        else:
            bad.append("live on " + name)
    return bad


def main(words: list[str]) -> int:
    start = time.perf_counter()
    all_ = {p.stem.removeprefix("test_"): p for p in sorted((TOP / "tests").glob("test_*.py"))}
    quick, real = words == ["quick"], words[:1] == ["live"]
    if not quick and not real and (unknown := set(words) - set(all_)):
        print(f"There is no test called {', '.join(sorted(unknown))}. These are here: {', '.join(all_)}")
        return 2
    if not quick and not importlib.util.find_spec("pytest"):
        print("pytest is missing. Your distribution has it: python3-pytest (Debian, Ubuntu, Fedora, openSUSE), python-pytest (Arch), py3-pytest (Alpine)")
        return 2
    bad, failed = [], []
    with tempfile.TemporaryDirectory(prefix="tc-", ignore_cleanup_errors=True) as d:
        tmp = Path(d)
        if not words or quick:
            for x, what in (("pyflakes", "the Python files were only compiled"), ("shellcheck", "the scripts were not read"), ("node", "the extension's JavaScript was not read")):
                if not (shutil.which(x) or importlib.util.find_spec(x)):
                    print(f"LOOK  no {x} here, so {what}")
            paths = files()
            bad = read(paths, tmp)
            say(not bad, f"{len(paths)} files read", time.perf_counter() - start)
            for p, line, what in bad:
                at = p.relative_to(TOP).as_posix()
                print(f"      {at}:{line}  {what}")
                if CI:
                    print(f"::error file=linux/{at},line={max(line, 1)}::{what}")
        if not quick and not real:
            failed = tests([p for n, p in all_.items() if not words or n in words], tmp)
        if real:
            failed += live(tmp, words[1:])
    print(f"{'all good' if not bad and not failed else f'{len(bad)} mistakes in the files, {len(failed)} tests failed: ' + ', '.join(failed)}, after {time.perf_counter() - start:.0f} s", flush=True)
    return int(bool(bad or failed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

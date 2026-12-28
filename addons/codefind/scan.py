"""Reads a project: which files it has, and what is defined in them on which line. It only looks, and it starts nothing that lies in the project.

The names and lines stay in memory. Nothing of the code itself is kept, and nothing is written anywhere.
"""
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .match import Names

FILES, BIG, ALL, DEFS = 30_000, 1_000_000, 300_000_000, 150_000        # the most files, the biggest one that is read, all of them together, and the most definitions
SKIP = set("node_modules bower_components __pycache__ venv env site-packages dist build out target obj coverage vendor".split())      # only without git. With it, .gitignore says it better
PIECE = 30_000                  # letters looked at in one go
LISTING = 25                    # seconds git may take
HIDE = 0x08000000               # no black window
WORD = r"[A-Za-z_$][\w$]*"
NOT = set("if for while switch catch return else do try with new throw await yield delete typeof using lock foreach sizeof when case default finally super this self elif function in of and or not constructor".split())


def rules(text):
    """"kind: pattern" lines. The name is the last group that found something."""
    return [(kind.strip(), re.compile(p, re.M)) for kind, p in (x.split(": ", 1) for x in text.strip().split("\n"))]


# One look at a file for each line here, so every pattern starts at the start of a line and stays in it. No parser: a half-written file has to work as well.
MODS = r"(?:(?:public|private|protected|internal|static|final|abstract|sealed|virtual|override|async|partial|readonly|const|extern|unsafe|new|synchronized|native|default|volatile|transient|required|strictfp|file)[ \t]+)"
TYPE = r"[\w<][\w<>\[\],.?:]*(?:[ \t]*<[^\n;(){}=]{0,120}>)?(?:\[\])*\??"
PYTHON = rules(r"""
function: ^[ \t]*(?:async[ \t]+)?def[ \t]+(\w+)[ \t]*[(\[]
class: ^[ \t]*class[ \t]+(\w+)[ \t]*[(:\[]
constant: ^[ \t]*([A-Z][A-Z0-9_]+)[ \t]*(?::[^=\n]{1,80})?=(?!=)
variable: ^(?![A-Z0-9_]+\b)([A-Za-z_]\w*)[ \t]*(?::[^=\n]{1,80})?=(?!=)
type: ^type[ \t]+(\w+)[^=\n]{0,80}=
""")
SCRIPT = rules(r"""
function: ^[ \t]*(?:export[ \t]+)?(?:default[ \t]+)?(?:declare[ \t]+)?(?:async[ \t]+)?function[ \t]*\*?[ \t]*([\w$]+)
class: ^[ \t]*(?:(?:export|default|declare|abstract)[ \t]+)*class[ \t]+([\w$]+)
interface: ^[ \t]*(?:(?:export|default|declare)[ \t]+)*interface[ \t]+([\w$]+)
enum: ^[ \t]*(?:(?:export|declare|const)[ \t]+)*enum[ \t]+([\w$]+)
type: ^[ \t]*(?:(?:export|declare)[ \t]+)*type[ \t]+([\w$]+)[^=\n]{0,120}=
function: ^[ \t]*(?:export[ \t]+)?(?:const|let|var)[ \t]+([\w$]+)[^=\n]{0,120}=[ \t]*(?:async[ \t]*)?(?:function\b|\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)[^=;\n]{0,80}=>|[\w$]+[ \t]*=>|\([ \t]*$)
constant: ^(?:export[ \t]+)?(?:const|let|var)[ \t]+([\w$]+)(?=[ \t]*[:=])
function: ^[ \t]+(?:(?:public|private|protected|static|async|readonly|override|get|set|abstract)[ \t]+)*[*#]?([\w$]+)[ \t]*(?:<[^()\n]{1,80}>)?\([^;\n]*\)?[^;=\n]{0,120}\{[ \t]*$
function: ^[ \t]+(?:(?:public|private|protected|static|readonly)[ \t]+)*#?([\w$]+)[ \t]*[:=][ \t]*(?:async[ \t]*)?(?:function\b|\([^()\n]*\)[^=;\n]{0,80}=>)
function: ^(?:module\.)?exports\.([\w$]+)[ \t]*=
""")
SHARP = rules(rf"""
class: ^[ \t]*{MODS}*(?:class|struct|record(?:[ \t]+(?:class|struct))?)[ \t]+(\w+)
interface: ^[ \t]*{MODS}*@?interface[ \t]+(\w+)
enum: ^[ \t]*{MODS}*enum[ \t]+(\w+)
function: ^[ \t]*{MODS}+(?:<[^()\n]{{1,80}}>[ \t]+)?(?:{TYPE}[ \t]+)?(\w+)[ \t]*(?:<[^()\n]{{1,80}}>)?\(
function: ^[ \t]+(?!return\b|new\b|throw\b|else\b|await\b|yield\b){TYPE}[ \t]+(\w+)[ \t]*(?:<[^()\n]{{1,80}}>)?\([^;=\n]*\)[^;=\n]{{0,80}}(?:\{{[^\n]*|;)?[ \t]*$
constant: ^[ \t]*{MODS}*(?:const|static[ \t]+final|final[ \t]+static|static[ \t]+readonly)[ \t]+{TYPE}[ \t]+(\w+)[ \t]*=
variable: ^[ \t]*{MODS}+{TYPE}[ \t]+(\w+)[ \t]*(?:=|;|\{{)
""")
GO = rules(r"""
function: ^func[ \t]+(?:\([^)\n]*\)[ \t]*)?(\w+)[ \t]*[(\[]
interface: ^type[ \t]+(\w+)(?:\[[^\n]{1,80}\])?[ \t]+interface\b
struct: ^type[ \t]+(\w+)(?:\[[^\n]{1,80}\])?[ \t]+struct\b
type: ^type[ \t]+(\w+)
constant: ^const[ \t]+(\w+)
variable: ^var[ \t]+(\w+)
constant: ^\t([A-Za-z]\w*)(?:[ \t]+[\w.]+)?[ \t]+=[ \t]
""")
RUST = rules(r"""
function: ^[ \t]*(?:pub(?:\([^)\n]*\))?[ \t]+)?(?:(?:default|async|const|unsafe|extern|"C")[ \t]+)*fn[ \t]+(\w+)
struct: ^[ \t]*(?:pub(?:\([^)\n]*\))?[ \t]+)?(?:struct|union)[ \t]+(\w+)
enum: ^[ \t]*(?:pub(?:\([^)\n]*\))?[ \t]+)?enum[ \t]+(\w+)
interface: ^[ \t]*(?:pub(?:\([^)\n]*\))?[ \t]+)?(?:unsafe[ \t]+)?trait[ \t]+(\w+)
type: ^[ \t]*(?:pub(?:\([^)\n]*\))?[ \t]+)?type[ \t]+(\w+)
constant: ^[ \t]*(?:pub(?:\([^)\n]*\))?[ \t]+)?(?:const|static(?:[ \t]+mut)?)[ \t]+(?!fn\b)(\w+)[ \t]*:
function: ^[ \t]*macro_rules![ \t]*(\w+)
module: ^[ \t]*(?:pub(?:\([^)\n]*\))?[ \t]+)?mod[ \t]+(\w+)
""")
PLAIN_C = rules(r"""
class: ^[ \t]*(?:template[ \t]*<[^\n]{0,120}>[ \t]*)?class[ \t]+(?:[A-Z_]+[ \t]+)?(\w+)(?=[ \t]*(?:final\b|:|\{|$))
struct: ^[ \t]*(?:typedef[ \t]+)?(?:struct|union)[ \t]+(\w+)(?=[ \t]*(?:final\b|:|\{|$))
enum: ^[ \t]*(?:typedef[ \t]+)?enum[ \t]+(?:class[ \t]+|struct[ \t]+)?(\w+)(?=[ \t]*(?::|\{|$))
constant: ^[ \t]*#[ \t]*define[ \t]+(\w+)
type: ^[ \t]*typedef\b[^\n;{}]{1,200}?\b(\w+)[ \t]*;
type: ^\}[ \t]*(\w+)[ \t]*;
type: ^[ \t]*using[ \t]+(\w+)[ \t]*=
constant: ^[ \t]*(?:(?:static|inline|extern)[ \t]+)*(?:const|constexpr)[ \t]+[\w:<>]+[ \t*&]+(\w+)(?:\[[^\n]{0,40}\])?[ \t]*[={]
function: ^[ \t]*(?!return\b|else\b|new\b|delete\b|throw\b|case\b|goto\b|using\b|typedef\b|#)[\w:<>~,*&\[\]][\w:<>~,*&\[\] \t]{0,150}?[ \t*&](?:[\w<>]+::)*~?(\w+)[ \t]*\([^;{}\n]*(?:\)[^;\n]{0,80})?(?:\{[^\n]*)?$
""")
PHP = rules(r"""
function: ^[ \t]*(?:(?:public|private|protected|static|final|abstract)[ \t]+)*function[ \t]+&?(\w+)
class: ^[ \t]*(?:(?:final|abstract|readonly)[ \t]+)*(?:class|trait)[ \t]+(\w+)
interface: ^[ \t]*interface[ \t]+(\w+)
enum: ^[ \t]*enum[ \t]+(\w+)
constant: ^[ \t]*(?:(?:public|private|protected|final)[ \t]+)*const[ \t]+(?:[\w|?]+[ \t]+)?(\w+)[ \t]*=
constant: ^[ \t]*define\([ \t]*['"](\w+)
""")
RUBY = rules(r"""
function: ^[ \t]*def[ \t]+(?:self\.|\w+\.)?(\w+[?!]?)
class: ^[ \t]*class[ \t]+(?:\w+::)*(\w+)
module: ^[ \t]*module[ \t]+(?:\w+::)*(\w+)
constant: ^[ \t]*([A-Z][A-Z0-9_]+)[ \t]*=(?!=)
""")
SHELL = rules(r"""
function: ^[ \t]*(?i:function|filter)[ \t]+(?:(?i:global|script|local|private):)?([\w-]+)
class: ^[ \t]*(?i:class)[ \t]+(\w+)[^=\n]{0,80}$
enum: ^[ \t]*(?i:enum)[ \t]+(\w+)
variable: ^\$(?:(?i:script|global):)?(\w+)[ \t]*=(?!=)
""")
BASH = rules(r"""
function: ^[ \t]*(?:function[ \t]+)?([\w-]+)[ \t]*\(\)
function: ^[ \t]*function[ \t]+([\w-]+)
constant: ^(?:export[ \t]+|readonly[ \t]+)?([A-Z][A-Z0-9_]+)=
""")
SQL = rules(r"""
%s
""".replace("%s", "\n".join(rf"""{kind}: ^[ \t]*(?i:create)[ \t]+(?:(?i:or[ \t]+(?:replace|alter)|temp|temporary|unique|materialized|unlogged|clustered|nonclustered|global|local)[ \t]+)*(?i:{word})[ \t]+(?:(?i:if[ \t]+not[ \t]+exists|concurrently)[ \t]+)?(?:[\w"`\[\]]{{1,80}}\.){{0,2}}["`\[]?(\w+)"""
                                      for kind, word in dict(table="table", view="view", function="function|procedure|proc", index="index", trigger="trigger", type="type|domain").items())))
READS = {**dict.fromkeys("py pyw pyi pyx".split(), PYTHON), **dict.fromkeys("js jsx ts tsx mjs cjs mts cts vue svelte astro".split(), SCRIPT), **dict.fromkeys("cs java kt".split(), SHARP), "go": GO, "rs": RUST,
         **dict.fromkeys("c h cc cpp cxx hpp hh hxx ino cu".split(), PLAIN_C), "php": PHP, **dict.fromkeys("rb rake".split(), RUBY), **dict.fromkeys("ps1 psm1".split(), SHELL), **dict.fromkeys("sh bash zsh".split(), BASH), "sql": SQL}
TEXTS = set(READS) | set("json toml yaml yml xml html htm css scss sass less md txt ini cfg conf env swift scala lua dart ex exs clj hs ml r jl gradle cmake tf proto graphql gql razor cshtml csproj props bat cmd".split())


def ext(rel):
    name = rel.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[-1].casefold() if "." in name[1:] else ""


def long(path):
    """The same place as Windows takes it when it has more than 260 letters. Written the usual way, such a file is as good as not there on most PCs."""
    path = str(path)
    return "\\\\?\\" + os.path.normpath(path) if os.name == "nt" and len(path) > 240 and re.match(r"[A-Za-z]:[\\/]", path) else path


def lies(path):
    """Where it really lies, with every link followed, or "" when Windows cannot say: then it is not looked at."""
    try:
        return os.path.realpath(long(path)).removeprefix("\\\\?\\")
    except OSError:
        return ""


def text_of(path):
    """What is in it. PowerShell and SQL programs like to save as UTF-16. "" when it is no text."""
    with open(long(path), "rb") as f:
        data = f.read(BIG + 1)
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    return "" if b"\0" in data[:4000] else data.decode("utf-8-sig", "replace")


def defined(text, kind):
    """What is defined in it: [(name, kind, line)], each once a line."""
    if kind not in READS:
        return []
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[^\n]{600,}", "", text)     # squeezed code for browsers. The lines keep their numbers
    found, starts, line, at, done = {}, [], 1, 0, 0
    while done < len(text):                     # in pieces of whole lines: nothing else runs while a pattern looks, and a file can be made to take it seconds
        until = text.find("\n", done + PIECE) + 1 or len(text)
        piece = text[done:until]
        for what, p in READS[kind]:
            for m in p.finditer(piece):
                name = m[m.lastindex]
                if name not in NOT and len(name) < 100 and not (name.isdigit() or name == "_"):
                    starts.append((done + m.start(m.lastindex), name, what))
            if len(text) > PIECE:
                time.sleep(0)
        done = until
    out = []
    for start, name, what in sorted(starts, key=lambda x: x[0]):
        line, at = line + text.count("\n", at, start), start
        if (line, name) not in found:           # the first pattern that saw it knows best what it is
            found[line, name] = True
            out.append((name, what, line))
    return out


def spots(text, name):
    """The lines a name stands in, as a whole word."""
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    out, line, at = [], 1, 0
    for m in re.finditer(rf"(?<![\w$]){re.escape(name)}(?![\w$])", text):
        line, at = line + text.count("\n", at, m.start()), m.start()
        if not out or out[-1] != line:
            out.append(line)
    return out


def git():
    """The real git, never one that lies in the folder we happen to be in."""
    path = shutil.which("git")
    return path if path and os.path.isabs(path) else None


def end(p):
    """Ends a program of ours with what it started: git.exe on Windows is only a small one that starts the real one."""
    if p.poll() is None:
        if os.name == "nt":
            subprocess.run([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe"), "/T", "/F", "/PID", str(p.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDE, timeout=10)
        else:
            os.killpg(p.pid, 9)
        p.kill()
    p.wait(5)


def listed(folder, halted=lambda: False):
    """The files that git knows or would take, and whether that is all of them. None when it is no repository, or git does not want to say."""
    tool = git()
    if not tool or Path(tool).resolve().is_relative_to(Path(folder).resolve()):
        return None
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")} | dict(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_PAGER="", LC_ALL="C", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="none")          # a list that is not whole makes git fetch the rest, with a program the project's settings may choose
    run = [tool, "--no-pager", "-C", str(folder), "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false", "-c", "core.longpaths=true", "-c", "safe.bareRepository=explicit", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--deduplicate"]
    p = subprocess.Popen(run, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, cwd=str(Path(tool).parent), **(dict(creationflags=HIDE) if os.name == "nt" else dict(start_new_session=True)))
    over = threading.Event()

    def watch():
        until = time.monotonic() + LISTING
        while not over.wait(.1):
            if halted() or time.monotonic() > until:
                late.append(True)
                return end(p)
    late, names, rest, more = [], [], b"", False
    threading.Thread(target=watch, daemon=True).start()
    try:
        while chunk := p.stdout.read(1 << 16):
            *whole, rest = (rest + chunk).split(b"\0")
            names += whole
            if len(names) > 4 * FILES:          # among them are some that are not looked at
                more = True
                break
        if more:
            end(p)
        good = p.wait(10) == 0 or more
    finally:
        over.set()
        end(p)
        p.stdout.close()
    return None if late or not good else ([x.decode("utf-8", "replace") for x in names if x], not more)


def real(path):
    """Its stat when it is a plain file here, or None. What is only a link can lead anywhere, so it is not followed."""
    try:
        s = os.lstat(long(path))
    except (OSError, ValueError):
        return None
    return s if s.st_mode & 0o170000 == 0o100000 and getattr(s, "st_reparse_tag", 0) not in (0xA000000C, 0xA0000003) else None


def near(s):
    """Does it lie on this PC? One that is only in the cloud would be fetched first."""
    return not getattr(s, "st_file_attributes", 0) & 0x401000


def walked(folder, halted=lambda: False):
    """The same without git."""
    out, todo = [], [""]
    while todo and not halted():
        here = todo.pop()
        try:
            with os.scandir(long(os.path.join(folder, here))) as rows:
                rows = sorted(rows, key=lambda e: e.name)
                for e in rows:
                    rel = f"{here}/{e.name}" if here else e.name
                    if e.is_dir(follow_symlinks=False):
                        tag = getattr(e.stat(follow_symlinks=False), "st_reparse_tag", 0)
                        if e.name.casefold() not in SKIP and not e.name.startswith(".") and tag not in (0xA000000C, 0xA0000003):
                            todo.append(rel)
                    elif e.is_file(follow_symlinks=False):
                        out.append(rel)
                        if len(out) > FILES:
                            return out, False
        except OSError:
            continue                            # a folder that nobody may look into
    return out, True


class Found:
    """Everything that is known of a project at one moment. It never changes, a new one takes its place."""

    def __init__(self, files, old, whole, rest):
        self.files, self.whole = files, whole           # {place: (time, size, what is defined in it)}; whole: what was left out, in words, or ""
        self.places, self.stems, self.dirs = {}, {}, {}
        for rel, (_, _, defs) in files.items():
            for name, kind, line in defs:
                self.places.setdefault(name, []).append((rel, kind, line))
            folder, _, name = rel.rpartition("/")
            stem = name.rsplit(".", 1)[0] if "." in name[1:] else name
            self.stems.setdefault(stem, []).append(rel)
            while folder and folder not in self.dirs:
                self.dirs[folder] = []
                folder = folder.rpartition("/")[0]
        for rel in files:
            self.dirs.setdefault(rel.rpartition("/")[0], []).append(rel)
        self.folders = {}
        for d in self.dirs:
            self.folders.setdefault(d.rpartition("/")[2], []).append(d)
        keep = lambda what, of: Names(sorted(of), rest=rest, old=old and getattr(old, what))
        self.names, self.file_names, self.folder_names = keep("names", self.places), keep("file_names", self.stems), keep("folder_names", (x for x in self.folders if x))


class Project:
    def __init__(self, folder):
        self.folder, self.known, self.now, self.lock = Path(folder), {}, None, threading.Lock()
        self.thread, self.halt, self.at, self.seen, self.of, self.trouble = None, threading.Event(), 0.0, 0, 0, ""
        self.part = set()

    def fresh(self, wait, gone=lambda: False):
        """What is in it now. Looks again when the last look is a moment old, and waits so long for that. What it knew before is better than nothing; None: not ready yet."""
        with self.lock:
            if not (self.thread and self.thread.is_alive()) and (self.now is None or time.monotonic() - self.at > 2):
                self.halt, self.trouble = threading.Event(), ""
                self.thread = threading.Thread(target=self.look, args=(self.halt,), daemon=True)
                self.thread.start()
            thread = self.thread
        until = time.monotonic() + wait
        while thread and thread.is_alive() and time.monotonic() < until and not gone():
            thread.join(.02)
        if self.trouble and self.now is None:
            raise RuntimeError(self.trouble)
        return self.now

    def look(self, halt):
        try:
            self.scan(halt)
        except Exception as e:                  # nobody would hear of it otherwise, and wait for ever
            self.trouble = f"I could not read the project: {getattr(e, 'strerror', None) or type(e).__name__}"

    def scan(self, halt):
        begun = time.monotonic()
        if not self.folder.is_dir():
            self.trouble, self.now = "that project folder is not there any more", None
            return
        got = listed(self.folder, halt.is_set)
        rows, all_ = got if got and got[0] else walked(self.folder, halt.is_set)
        if halt.is_set():
            return
        why = [] if all_ and len(rows) <= FILES else [f"only its first {FILES:,} files"]
        rows, files, total, defs, big = rows[:FILES], {}, 0, 0, 0
        self.seen, self.of, top, inside = 0, len(rows), os.path.realpath(self.folder), {}
        self.known = dict(self.known)           # a copy: the one from last time belongs to what is known now, and would look as if nothing were new
        part = set()                            # not read, or not all that is in it was kept: the next look may not take it for known
        for n, rel in enumerate(rows):
            if halt.is_set():
                return
            rel = rel.replace("\\", "/") if os.name == "nt" else rel
            path, self.seen = os.path.join(self.folder, rel), n
            if rel.startswith("/") or ".." in rel.split("/") or not (s := real(path)):
                continue
            up = os.path.dirname(path)
            if up not in inside:                # a folder on the way to it can be a link as well
                inside[up] = Path(lies(up)).is_relative_to(top)
            if not inside[up]:
                continue
            was, defined_ = self.known.get(rel), []
            code = ext(rel) in READS and near(s)
            if code and s.st_size > BIG:
                big += 1
            elif was and was[:2] == (s.st_mtime_ns, s.st_size) and rel not in self.part:
                defined_ = was[2]
            elif code and defs < DEFS:
                if total + s.st_size <= ALL:
                    total += s.st_size
                    try:
                        defined_ = defined(text_of(path), ext(rel))
                    except OSError:
                        continue                # another program holds it. Next time
                    if n % 8 == 7:
                        time.sleep(.001)        # somebody may be talking: the ears need the processor as well
                else:
                    part.add(rel)
                    "not every file, there is too much in them" in why or why.append("not every file, there is too much in them")
            if defs + len(defined_) > DEFS or code and defs >= DEFS:
                defined_ = defined_[:DEFS - defs]
                part.add(rel)
                f"only the first {DEFS:,} definitions" in why or why.append(f"only the first {DEFS:,} definitions")
            defs += len(defined_)
            files[rel] = (s.st_mtime_ns, s.st_size, defined_)
            if rel not in part:                 # also when it is stopped halfway: that much need not be read again
                self.known[rel] = files[rel]
        if big:
            why.append(f"not the {big} files of more than a megabyte" if big > 1 else "not one file of more than a megabyte")
        old = self.now
        if not old or old.files != files:
            self.now = Found(files, old, " and ".join(why), lambda: time.sleep(.001))
        else:
            old.whole = " and ".join(why)
        self.known, self.part, self.at = files, part, begun

    def stop(self):
        self.halt.set()

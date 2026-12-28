"""Finds code by how its name sounds: where something is defined, which files use it, what is in a folder, and opens it at the line.

It only looks. The names of a project are read in the background into memory and never leave the PC by themselves; what is told goes through the planner like every answer.
"""
import json
import os
import re
import threading
import time
from pathlib import Path

from . import editor, places, scan
from .match import Names, spoken

KINDS = {"function": {"function"}, "method": {"function"}, "class": {"class", "struct", "interface", "module"}, "struct": {"struct", "class"}, "interface": {"interface", "type"}, "trait": {"interface"}, "enum": {"enum"}, "type": {"type", "interface", "class", "struct", "enum"},
         "constant": {"constant", "variable"}, "variable": {"variable", "constant"}, "table": {"table", "view"}, "view": {"view"}, "trigger": {"trigger"}, "index": {"index"}, "module": {"module"}, "file": {"file"}, "component": {"function", "class", "constant"}, "procedure": {"function"}}
KIND = "function|method|class|struct|interface|trait|enum|type|constant|variable|table|component|procedure"
FIRST = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth".split(), 1)} | {w: n for n, w in enumerate("one two three four five six seven eight".split(), 1)} | {str(n): n for n in range(1, 9)}
ENDS = {"pie": "py", "pi": "py", "python": "py", "tee s": "ts", "typescript": "ts", "javascript": "js", "sequel": "sql", "json": "json", "jason": "json", "j son": "json", "yaml": "yaml", "markdown": "md", "c sharp": "cs", "see sharp": "cs", "rust": "rs", "go": "go", "ruby": "rb", "powershell": "ps1", "p s one": "ps1", "ps one": "ps1", "text": "txt"}
WORDS = set("go text env python pie pi c r h conf rust ruby json jason yaml swift dart bat".split())       # endings that are words as well, so they need the "dot"
TWINS = [{"yml", "yaml"}, {"ts", "tsx"}, {"js", "jsx", "mjs"}, {"htm", "html"}, {"cpp", "cc", "cxx"}, {"ps1", "psm1"}]
CLEAR, GAP, MOST = .8, .045, 5                  # so sure, and so far ahead of the next one, that only one is told; and how many are told otherwise
WORDY = 120_000                                 # different words that are compared at most: that is 3 seconds and 150 megabytes
# What people ask about in everyday life with the same words. Left to the planner.
DAILY = re.compile(r"\b(?:the most|the least|space|storage|disk|battery|internet|data|wifi|download|downloads|documents|pictures|photos|music|videos|desktop|recycle bin|trash|email|page|article|book|song|movie|this|these|those|it|that|he|she|they|we|you|i|(?<!read )me|my|your|a lot|so much|memory|ram|excel|word|photoshop|printer|microphone)\b|^(?:for|line \d+) |\b(?:of|of the|of a)$")
RULES = [(re.compile(p), step) for p, step in (
    (rf"(?:where(?:'s| is| are| do (?:we|i) (?:define|declare))|(?:show|tell) me where)(?: the)?(?: (?P<kind>{KIND}))?(?: called| named)? (?P<name>.+?)(?: is| gets?)? (?:defined|declared|implemented)", dict(act="find")),
    (r"where do (?:we|i) (?:define|declare|implement) (?P<name>.+)", dict(act="find")),
    (rf"(?:find|look for|search for|where is|where's|show me)(?: me)? (?:the |a )?(?P<kind>{KIND})(?: that is| that's| which is)? (?:called|named) (?P<name>.+)", dict(act="find")),
    (r"(?:find|where is|where's|show me)(?: me)? the (?P<name>.+?) (?P<kind>function|method|struct|enum)", dict(act="find")),
    (rf"(?:open|go to|jump to|take me to) the (?P<kind>{KIND}) (?:called|named) (?P<name>.+)|(?:go|jump|take me) to the definition of (?P<name2>.+)|(?:open|go to|jump to|take me to) the (?P<name3>.+?) (?P<kind3>function|method)", dict(act="open")),
    (r"(?:which|what) (?:other )?files (?:are using|use|call|import|mention|reference)(?: the)? (?P<name>.+)", dict(act="uses")),
    (r"(?:which|what) project (?:are you|do you) (?:looking (?:in|at|through)|searching|using)(?: for code)?", dict(act="project")))]
# These could be about anything, so they count only while an editor is in front.
THERE = [(re.compile(p), step) for p, step in (
    (r"(?:open(?: up)?|go to|jump to|pull up|take me to) (?:the )?(?P<name>.+?) (?P<kind>file)(?: (?:in|from) (?:the )?(?P<in>.+?) (?:folder|directory))?", dict(act="open")),
    (r"(?:open(?: up)?|go to|pull up) (?:the file |file )?(?P<name>.+? dot (?:[a-z]+|[a-z] [a-z]|[a-z] [a-z] [a-z]))", dict(act="open", kind="file")),
    (r"(?:what's|what is|what files are|what do we have|show me what's|show me what is|list the files|list what's) (?:in|inside) (?:the )?(?P<name>.+?) (?:folder|directory)", dict(act="list")),
    (r"where (?:is|are|do (?:we|i)) (?:the )?(?P<name>.+?) (?:used|called|imported|referenced)|(?:who|what) (?:calls|uses|imports) (?:the )?(?P<name2>.+)|where do (?:we|i) (?:use|call|import) (?:the )?(?P<name3>.+)", dict(act="uses")),
    (rf"where(?:'s| is) the (?P<kind>{KIND}) (?P<name>.+)|where(?:'s| is) the (?P<name2>.+?) (?P<kind2>{KIND}|file)", dict(act="find")))]
NEARLY = set("open show me take go to the number first second third fourth fifth sixth seventh eighth one two three four five six seven eight please and uh um".split())       # words of "the second one", while he still speaks
VAGUE = set("the a my your our this next previous last first second third new same other another current recent right left wrong parent whole entire old empty calling enclosing surrounding saved open opened recent pdf zip excel".split())       # alone these are no name: "go to the next function"
NTH = re.compile(rf"(?:open|show me|go to|jump to|take me to|pick|take)(?: up)?(?: the)?(?: number| result| match)? (?P<n>{'|'.join(FIRST)})(?: (?:one|result|match|file|hit))?|(?:the )?(?P<m>first|second|third|fourth|fifth)(?: one)?|number (?P<k>{'|'.join(FIRST)})")


def show(name, most=60):
    """A name from the project as it may be told: whoever wrote it, it stays one short piece without signs that hide or steer."""
    name = "".join(c if c.isalnum() or c in " ._-+@$!?[]()#~" else " " for c in str(name))
    name = " ".join(name.split())
    return (name if len(name) <= most else name[:most - 1] + "…") or "a file without a readable name"


def base(rel):
    return rel.rpartition("/")[2]


def inside(rel):
    folder = rel.rpartition("/")[0]
    return f" in the {show(base(folder), 40)} folder" if folder else ""


def several(n, what):
    return f"{n} {what if n == 1 else {'class': 'classes', 'index': 'indexes'}.get(what, what + 's')}"


def ending(said):
    """"T s" is ts and "jason" is json, or nothing when no text file ends like that."""
    end = ENDS.get(said) or said.replace(" ", "")
    return end if end in scan.TEXTS else ""


def test_like(rel):
    return bool(re.search(r"(?:^|[/._-])(?:tests?|specs?|mocks?|fixtures?|examples?)(?:[/._-]|$)|\.d\.ts$", rel.casefold()))


class Addon:
    DO = {"codefind"}
    PROMPT = """
    Finds code in the user's project by how its name sounds. "name" as the user said it: never guess the spelling.
    {"do":"codefind","act":"find","name":"parse config","kind":"function"}  where it is defined. "kind" (function, class, constant, file...) and "in" (a folder) are optional
    {"do":"codefind","act":"uses","name":"max retries"}  which files use it
    {"do":"codefind","act":"list","name":"auth"}  what is in that folder
    {"do":"codefind","act":"open","name":"user service","kind":"file"}  opens it in the editor at the line. "n":2 opens the second one just told
    {"do":"codefind","act":"project","name":"shop"}  which project from now on; or a whole path. Without a name it says which
    End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.projects, self.hits, self.when, self.told_of, self.lock = host, {}, [], 0.0, None, threading.Lock()
        self.file, self.halted = host.data / "projects.json", threading.Event()
        try:
            kept = json.loads(self.file.read_text("utf-8"))
            self.kept = [x for x in kept if isinstance(x, str)][:20] if isinstance(kept, list) else []
        except (OSError, ValueError):
            self.kept = []

    # ---- which project ---------------------------------------------------------
    def windows(self):
        """What is open, front one first. It costs a moment, so it is asked only when something is to be done."""
        try:
            return self.host.desktop.windows() if self.host.desktop else []
        except Exception:                       # then the kept project has to do
            return []

    def title(self, window):
        """Its title. A window that nobody read yet has none, and the list of windows has it sooner than reading it."""
        if window and getattr(window, "title", ""):
            return window.title
        at = (getattr(window, "at", None) or {}).get("window_id")
        return next((x.get("title") or "" for x in self.windows() if at is not None and x.get("window_id") == at), "")

    def project(self, window):
        """The project in front, or the one that was named, or the one in an editor behind."""
        folder = places.of(window, self.title(window), self.kept) if window else None
        if not folder and places.edits(window):
            self.told_of = None                 # another one than the editor in front shows, so its name is said
        folder = folder or next(filter(None, map(places.good, self.kept[:1])), None)
        if not folder:
            for x in map(places.Seen, self.windows()):
                if places.edits(x) and (folder := places.of(x, x.title, self.kept)):
                    break
        if not folder:
            raise RuntimeError("I do not know which project you mean. Bring your editor to the front, or tell me the project's folder once")
        with self.lock:
            p = self.projects.pop(folder, None) or scan.Project(folder)
            self.projects[folder] = p           # the last one stands last
            while len(self.projects) > 3:
                self.projects.pop(next(iter(self.projects))).stop()
        return p

    def ready(self, p):
        now = p.fresh(1.5 if p.now else 15, self.halted.is_set)
        if self.halted.is_set():
            raise RuntimeError("stopped")
        if now is None:
            raise RuntimeError(f"I am still reading {show(p.folder.name)}: {p.seen:,} of {p.of:,} files so far. Ask me again in a moment" if p.of else f"I am still reading {show(p.folder.name)}. Ask me again in a moment")
        if not now.files:
            raise RuntimeError(f"there are no files in {show(p.folder.name)}")
        return now

    def said(self, p, now, text):
        """The answer, with the project's name when it is another one than last time, and what was left out."""
        new, self.told_of = self.told_of != p.folder, p.folder
        return (f"In {show(p.folder.name)}: " if new else "") + text + (f" I looked at {now.whole}." if now.whole and new else "")

    # ---- what is meant ---------------------------------------------------------
    def words(self, step):
        """The name without what only says what it is: [(name, kind, folder, ending, how sure)]."""
        text = " ".join(str(step.get("name") or "").split())[:200]
        if not text:
            raise RuntimeError("say what I should look for")
        kind, folder = str(step.get("kind") or "").casefold().rstrip("s"), str(step.get("in") or "")
        kind = {"clas": "class", "indexe": "index", "propertie": "variable", "folder": "", "directory": ""}.get(kind, kind)
        text = re.sub(r"^(?:the|my|our) (?=\S)", "", text, flags=re.I)
        out = [(text, kind, folder, "", 1.0)]
        m = re.fullmatch(rf"(?i)(?:({KIND}|file) (?:called |named )?(.+)|(.+) ({KIND}|file))", text)
        if m:
            out.append((m[2] or m[3], kind or (m[1] or m[4]).casefold(), folder, "", .985))
        if "/" in text or "\\" in text or " slash " in text:
            up, _, name = re.sub(r"\\| slash ", "/", text).rpartition("/")
            if name.strip():
                out.append((name.strip(), kind, folder or up.rpartition("/")[2].strip(), "", .99))
        for t, k, f, _, sure in list(out):
            if k == "file":                     # "the docker file" is Dockerfile
                out.append((t + " file", k, f, "", .99 * sure))
            parts = re.sub(r"\.(?=\w)", " dot ", t).split()
            for n in (3, 2, 1) if k in ("", "file") else ():
                front, tail = parts[:-n], " ".join(parts[-n:]).casefold()
                end, dotted = ending(tail), front[-1:] == ["dot"]
                front = front[:-1] if dotted else front
                if front and end and (dotted or n == 1 and tail not in WORDS or n > 1 and all(len(x) == 1 for x in parts[-n:])):
                    out.append((" ".join(front), "file", f, end, sure if dotted else .985 * sure))
                    break
        return out

    def folders(self, now, text):
        """The folders somebody means: [(how sure, place)]."""
        text = re.sub(r"(?i)^(?:the|my|our) | (?:folder|directory)$", "", text.strip())
        parts = [x.strip() for x in re.split(r"[\\/]| slash ", text) if x.strip()]
        out = []
        for sure, name in now.folder_names.ask(parts[-1])[:12] if parts else []:
            for d in now.folders[name]:
                up = d.split("/")[:-1]
                fits = min((max((s for s, _ in Names(up).ask(x)), default=0) for x in parts[:-1]), default=1) if up or len(parts) == 1 else 0
                if fits > .7:
                    out.append((sure * (.9 + .1 * fits), d))
        return sorted(out, key=lambda x: (-x[0], x[1].count("/"), x[1]))

    def look(self, now, step):
        """Everything that fits, best first: [(how sure, name, kind, file, line)]."""
        best = {}
        for text, kind, folder, end, sure in self.words(step):
            want = KINDS.get(kind)
            under = None
            if folder:
                there = self.folders(now, folder)
                under = tuple(d + "/" for s, d in there if s > max(.75, there[0][0] - .03))
                if not under:
                    raise RuntimeError(f"there is no folder that sounds like {show(folder)}")
            lies = lambda rel: under is None or rel.startswith(under)
            if want != {"file"}:
                has = lambda n: under is None or any(lies(rel) for rel, _, _ in now.places[n])
                for s, name in now.names.ask(text, None if under is None else has)[:40]:
                    for rel, k, line in now.places[name]:
                        if lies(rel):
                            fits = s * sure * (1 if not want or k in want else .9)
                            best[rel, line, name] = max(best.get((rel, line, name), (0,)), (fits, name, k, rel, line))
            if kind in ("", "file"):
                fit = lambda rel: lies(rel) and (not end or scan.ext(rel) == end or any(end in x and scan.ext(rel) in x for x in TWINS))
                has = lambda n: any(map(fit, now.stems[n]))
                for s, name in now.file_names.ask(text, has)[:40]:
                    for rel in now.stems[name]:
                        if fit(rel):
                            fits = s * sure * (1 if kind == "file" or end else .97) - .004 * bool(end and scan.ext(rel) != end)
                            best[rel, 0, name] = max(best.get((rel, 0, name), (0,)), (fits, base(rel), "file", rel, 1))
        return sorted(best.values(), key=lambda x: (-round(x[0], 3), x[2] == "variable", test_like(x[3]), x[3].count("/"), x[3], x[4]))

    def choose(self, step, window):
        """(the project, what is known of it, the hits that are left). One hit means there is no doubt."""
        p = self.project(window)
        now = self.ready(p)
        hits = self.look(now, step)
        if not hits or hits[0][0] < .6:
            near = [f"{show(h[1])}" for h in hits[:2]]
            raise RuntimeError(f"I found nothing in {show(p.folder.name)} that sounds like {show(step.get('name'))}" + (f". The nearest is {' or '.join(dict.fromkeys(near))}" if near else "") + (f". I looked at {now.whole}" if now.whole else ""))
        top = hits[0]
        gap = GAP if top[0] < .95 else .012     # the same words: then the spelling may decide
        left = [h for h in hits if h[0] > top[0] - gap] if top[0] >= CLEAR else [h for h in hits if h[0] > top[0] - .12]
        best = [h for h in left if h[1] == top[1] and h[0] > top[0] - .004]
        if top[0] >= .99 and best != left and top[2] != "file":        # word for word: what is only spelled like it does not count
            left = best
        if len(left) > 1 and not test_like(top[3]):
            real = [h for h in left if not test_like(h[3])]
            left = real if top[0] >= CLEAR else left
        if len(left) > 1 and all(h[3] == top[3] for h in left) and {h[1].casefold() for h in left} == {top[1].casefold()} and any(h[2] in ("class", "struct") for h in left):
            left = [next(h for h in left if h[2] in ("class", "struct"))]        # a class and what makes one have the same name
        left = [h for h in map(lambda h: self.still(p, now, h), left[:MOST]) if h] + left[MOST:]
        if not left:
            raise RuntimeError(f"{show(top[1])} was in {show(base(top[3]))}, but that changed just now. Ask me again")
        return p, now, left

    def still(self, p, now, hit):
        """The place with the line where it is at this moment, or nothing. A big project is told from what was read before, and somebody types in it."""
        sure, name, kind, rel, line = hit
        path = os.path.join(p.folder, rel)
        s = scan.real(path)
        if not s or kind == "file" or (s.st_mtime_ns, s.st_size) == now.files[rel][:2]:
            return hit if s else None
        try:
            lines = [x[2] for x in scan.defined(scan.text_of(path), scan.ext(rel)) if x[0] == name]
        except OSError:
            return hit
        return (sure, name, kind, rel, min(lines, key=lambda x: abs(x - line))) if lines else None

    # ---- what it does ----------------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "find")
        if act not in ("find", "uses", "list", "open", "project"):
            raise RuntimeError(f"codefind cannot {show(act)}")
        self.halted.clear()
        if act in ("find", "uses", "list") or act == "open" and step.get("n") is None:
            self.hits = []                      # "the second one" is one of the new answer, or none
        return getattr(self, "do_" + act)(step, window)

    def line(self, hit, more=True):
        _, name, kind, rel, line = hit
        return f"{show(name)}{inside(rel)}" if kind == "file" else f"{show(name)}, {'an' if kind[0] in 'aeiou' else 'a'} {kind} in {show(base(rel))}, line {line}{inside(rel) if more else ''}"

    def remember(self, p, hits):
        self.hits, self.when = [(p.folder, *h[1:]) for h in hits], time.monotonic()

    def listing(self, p, hits, head):
        self.remember(p, hits[:MOST])
        twice = len({(h[1], base(h[3])) for h in hits[:MOST]}) < len(hits[:MOST])
        rows = [f"{n}. {self.line(h, twice or h[2] == 'file')}." for n, h in enumerate(hits[:MOST], 1)]
        return "\n".join([head, *rows] + [f"And {len(hits) - MOST} more."] * (len(hits) > MOST))

    def do_find(self, step, window):
        p, now, hits = self.choose(step, window)
        self.remember(p, hits[:MOST])
        if len(hits) > 1:
            return self.said(p, now, self.listing(p, hits, f"{len(hits)} places fit." if hits[0][0] >= CLEAR else "Not sure. The nearest are:"))
        _, name, kind, rel, line = hits[0]
        sure = "" if hits[0][0] >= CLEAR else "Perhaps "
        return self.said(p, now, f"{sure}{show(name)} is{inside(rel) or ' at the top of the project'}." if kind == "file" else f"{sure}{show(name)} is {'an' if kind[0] in 'aeiou' else 'a'} {kind} in {show(base(rel))}, line {line}{inside(rel)}.")

    def do_uses(self, step, window):
        """The definitions say how it is written. What is only used here, such as a setting or something from a library, is looked for among all words in the files."""
        p = self.project(window)
        now = self.ready(p)
        fits = [(s * sure, name) for text, kind, _, end, sure in self.words(step) if kind != "file" and not end for s, name in now.names.ask(text)[:10]]
        top = max(fits, default=(0, ""))
        names = {top[1]} if top[0] >= .95 else set()
        where, cut = self.search(p, now, names, step)
        if not where and not names:
            raise RuntimeError(f"I found nothing in {show(p.folder.name)} that sounds like {show(step.get('name'))}" + ", but I did not get through all files" * cut)
        name, files = where
        at = {(rel, line) for rel, _, line in now.places.get(name, ())}
        rows = sorted(((rel, lines) for rel, lines in files.items() if [x for x in lines if (rel, x) not in at]), key=lambda x: (test_like(x[0]), -len(x[1]), x[0]))
        part = " I did not get through all files." if cut else ""
        if not rows:
            return self.said(p, now, f"Nothing uses {show(name)}" + (", it is only defined." if at else ".") + part)
        rows = [(rel, [x for x in lines if (rel, x) not in at]) for rel, lines in rows]
        self.remember(p, [(1, name, "use", rel, lines[0]) for rel, lines in rows[:MOST]])
        if len(rows) == 1:
            return self.said(p, now, f"Only {show(base(rows[0][0]))} uses {show(name)}, {'on line' if len(rows[0][1]) == 1 else f'{len(rows[0][1])} times, first on line'} {rows[0][1][0]}.{part}")
        told = [f"{n}. {show(base(rel))}{inside(rel)}, line {lines[0]}{f' and {len(lines) - 1} more' if len(lines) > 1 else ''}." for n, (rel, lines) in enumerate(rows[:MOST], 1)]
        return self.said(p, now, "\n".join([f"{len(rows)} files use {show(name)}.{part}", *told] + [f"And {len(rows) - MOST} more."] * (len(rows) > MOST)))

    def search(self, p, now, names, step):
        """((name, {file: lines}) or None, was it cut short). Reads the files again: what they use is not kept."""
        until, seen, cut, texts = time.monotonic() + 12, {}, False, sorted((rel for rel in now.files if scan.ext(rel) in scan.TEXTS - {"md", "txt"} and base(rel) != ".env" and scan.ext(rel) != "env"), key=lambda x: (test_like(x), x))
        want = next(iter(names), None)

        def rest():
            time.sleep(.001)
            if self.halted.is_set():
                raise RuntimeError("stopped")
        for look in (("name",) if want else ("words", "name")):
            p1 = re.compile(r"[A-Za-z_$][\w$]{2,80}")
            for n, rel in enumerate(texts):
                if self.halted.is_set():
                    raise RuntimeError("stopped")
                if time.monotonic() > until:
                    cut = True
                    break
                path = os.path.join(p.folder, rel)
                try:
                    if not (s := scan.real(path)):
                        continue
                    if s.st_size > scan.BIG or not scan.near(s):
                        cut = cut or scan.ext(rel) in scan.READS
                        continue
                    text = scan.text_of(path)
                except OSError:
                    continue
                if look == "words":
                    for w in p1.findall(text):
                        seen[w] = seen.get(w, 0) + 1
                    if len(seen) > WORDY:
                        cut = True
                        break
                elif want in text:
                    if starts := scan.spots(text, want):
                        seen[rel] = starts
                if n % 8 == 7:
                    time.sleep(.001)
            if look == "words":
                got = sorted(((s * sure, name) for all_ in [Names(seen, rest=rest)] for text, kind, _, end, sure in self.words(step) if kind != "file" and not end for s, name in all_.ask(text)[:5]), key=lambda x: (-round(x[0], 3), -seen[x[1]]))
                if not got or got[0][0] < CLEAR:
                    return None, cut
                want, seen, until = got[0][1], {}, time.monotonic() + 12
        return (want, seen), cut

    def do_list(self, step, window):
        p = self.project(window)
        now = self.ready(p)
        name = str(step.get("name") or "").strip()
        if not name or re.fullmatch(r"(?i)(?:the )?(?:root|project|top|main|whole project)(?: folder)?", name) and not (now.folders.get(name)):
            fits = [(1, "")]
        else:
            fits = self.folders(now, name)
            if not fits or fits[0][0] < .72:
                raise RuntimeError(f"there is no folder in {show(p.folder.name)} that sounds like {show(name)}")
            fits = [x for x in fits if x[0] > fits[0][0] - .02]
        if len(fits) > 1:
            return self.said(p, now, f"{len(fits)} folders are called that: " + ", ".join(f"{show(base(d))} in {show(base(d.rpartition('/')[0]) or p.folder.name)}" for _, d in fits[:4]) + (f" and {len(fits) - 4} more" if len(fits) > 4 else "") + ". Which one?")
        d = fits[0][1]
        files = sorted(now.dirs.get(d, ()), key=lambda x: (test_like(x), base(x).startswith("."), base(x)))
        below = sorted(x for x in now.dirs if x and x.rpartition("/")[0] == d and x != d)
        self.remember(p, [(1, base(rel), "file", rel, 1) for rel in files[:8]])
        head = f"{show(base(d) or p.folder.name)} has {several(len(files), 'file')}" + (f" and {several(len(below), 'folder')}" if below else "")
        told = [", ".join(show(base(x)) for x in files[:8]) + (f" and {len(files) - 8} more" if len(files) > 8 else "")] if files else []
        told += ["Folders: " + ", ".join(show(base(x)) for x in below[:6]) + (f" and {len(below) - 6} more" if len(below) > 6 else "")] if below else []
        return self.said(p, now, ". ".join([head, *told]) + ".")

    def do_open(self, step, window):
        if step.get("n") is not None:
            try:
                n = int(step["n"])
            except (TypeError, ValueError):
                n = 0
            if not 1 <= n <= len(self.hits):
                raise RuntimeError(f"there is no number {show(step['n'])} in what I found" if self.hits else "I have not found anything yet that I could open")
            folder, name, kind, rel, line = self.hits[n - 1]
        else:
            p, now, hits = self.choose(step, window)
            if len(hits) > 1:
                return self.said(p, now, self.listing(p, hits, f"{len(hits)} places fit. Which one?" if hits[0][0] >= CLEAR else "Not sure. Which one of these?"))
            if hits[0][0] < CLEAR:
                self.remember(p, hits)
                return self.said(p, now, f"Not sure. The nearest is {self.line(hits[0])}. Say open the first one if that is it.")
            self.remember(p, hits)
            folder, (_, name, kind, rel, line) = p.folder, hits[0]
        return self.open(folder, name, kind, rel, line, window)

    def open(self, folder, name, kind, rel, line, window):
        path = Path(folder) / rel
        says = f"{show(base(rel))}{inside(rel)}" + (f", line {line}" if kind != "file" else "")
        if not scan.real(path) or not Path(scan.lies(path)).is_relative_to(scan.lies(folder)):
            raise RuntimeError(f"{show(base(rel))} is not there any more")
        if kind not in ("file", "use"):         # lines may have moved since it was read
            try:
                now = [x for x in scan.defined(scan.text_of(path), scan.ext(rel)) if x[0] == name]
            except OSError:
                now = []
            if not now:
                raise RuntimeError(f"{show(name)} is not in {show(base(rel))} any more")
            line = min((x[2] for x in now), key=lambda x: abs(x - line))
            says = f"{show(base(rel))}{inside(rel)}, line {line}"
        elif kind == "use":
            try:
                now = scan.spots(scan.text_of(path), name)
            except OSError:
                now = [line]
            if not now:
                raise RuntimeError(f"{show(name)} is not in {show(base(rel))} any more")
            line = min(now, key=lambda x: abs(x - line))
            says = f"{show(base(rel))}{inside(rel)}, line {line}"
        if scan.ext(rel) == "code-workspace":   # the editor would leave the project for it
            return f"It is {says}. I did not open it, because the editor would take it for another project to switch to."
        got = editor.pick(window, [places.program(x) for x in map(places.Seen, self.windows())], Path(folder))
        if not got:
            return f"It is {says}. I found no VS Code or Cursor here to open it with."
        called, tool = got
        shown = lambda: any(re.split(r" [-\u2013\u2014] ", x.title.replace("\u25cf", "").strip())[0].casefold() == base(rel).casefold() and places.program(x) in places.CODES for x in map(places.Seen, self.windows()[:12]))
        p = self.projects.get(folder)
        twin = p and p.now and sum(base(x) == base(rel) for x in p.now.files) > 1 and shown()       # a file of this name is open already, and it may be the other one
        try:
            p = editor.show(tool, path, line)
        except ValueError as e:
            return f"It is {says}. I did not open it: {e}."
        except OSError:
            raise RuntimeError(f"{called} did not start. It is {says}")
        until = time.monotonic() + 6
        while time.monotonic() < until and not self.halted.wait(.15):
            if p.poll():
                raise RuntimeError(f"{called} did not open it. It is {says}")
            if twin:
                return f"I asked {called} for {says}. A file called {show(base(rel))} was already open there, so I cannot tell whether it is the right one now."
            if shown():
                return f"Opened {says}, in {called}."
        return f"I asked {called} to open {says}, but I have not seen it there yet."

    def do_project(self, step, window):
        name = step.get("folder") or step.get("name")
        if not name:
            p = self.project(window)
            now = self.ready(p)
            self.told_of = p.folder
            return f"I am looking in {show(p.folder.name)}, in the {show(p.folder.parent.name or 'top')} folder: {several(len(now.files), 'file')} and {several(len(now.places), 'name')}." + (f" I looked at {now.whole}." if now.whole else "")
        folder = places.called(name, self.kept)
        self.kept = [str(folder)] + [x for x in self.kept if x != str(folder)][:19]
        new = self.file.with_suffix(".new")
        new.write_text(json.dumps(self.kept, ensure_ascii=False, indent=1), "utf-8")
        new.replace(self.file)
        with self.lock:
            p = self.projects.setdefault(folder, scan.Project(folder))
        p.fresh(0)                              # it reads on while he goes on talking
        return f"From now on I look in {show(folder.name)}, in the {show(folder.parent.name or 'top')} folder, when no other project is in front."

    # ---- what he says ----------------------------------------------------------
    def quick(self, text, window):
        if len(text) > 120:
            return None
        coding = places.edits(window)
        m = NTH.fullmatch(text)
        if not m and not NEARLY.issuperset(text.split()):
            self.when = min(self.when, time.monotonic() - 120)          # he went on to something else, and "the second one" can answer a question about that. The planner still knows the list
        if m:
            n = FIRST[m["n"] or m["m"] or m["k"]]
            here = window is None or coding or places.types(window) and m["n"]          # "number two" alone, in a terminal, can answer what a program there asks
            return dict(do="codefind", act="open", n=n) if here and n <= len(self.hits) > 1 and time.monotonic() - self.when < 120 else None
        if window is not None and not coding and not places.types(window):
            return None                         # a page or a mail is in front: "where is success defined" may be about that
        for p, step in RULES + THERE * coding:
            if m := p.fullmatch(text):
                got = {re.sub(r"\d$", "", k): v for k, v in m.groupdict().items() if v}
                name = got.get("name", "")
                if name and (len(name.split()) > 7 or DAILY.search(name) or VAGUE.issuperset(name.split()) or name.partition(" ")[0] in ("next", "previous", "new")) or not name and step["act"] != "project":
                    return None
                if " dot " in name and "kind" in step and not ending(name.rpartition(" dot ")[2]):
                    return None                 # "youtube dot com"
                if not coding and name and " " not in name:
                    return None                 # "where is love defined", "which files mention the lease": one word alone is code only when code is in front
                if coding and name and (" " not in name or re.match(r"(?:who|what) (?:calls|uses|imports) ", text)) and not self.knows(name):
                    return None                 # people ask that while their editor is open as well
                return dict(do="codefind", **{**step, **got})
        return None

    def knows(self, name):
        """Is something called that in a project that was read already? It costs nothing, so it is asked before a sentence that anybody could say is taken for code."""
        said = {q.flat for x in (name, name + " file") for q, _ in spoken(x)}
        return any(x in of.flat for p in list(self.projects.values()) if (now := p.now) for of in (now.names, now.file_names, now.folder_names) for x in said)

    def around(self):
        return f'codefind told {len(self.hits)} numbered places a moment ago; {{"do":"codefind","act":"open","n":1}} opens one.' if len(self.hits) > 1 and time.monotonic() - self.when < 300 else ""

    def told(self, step):
        name = show(step.get("name") or "it", 40)
        return dict(find=f"Looked for {name}", uses=f"Looked for what uses {name}", list=f"Looked into {name}", open="Went to the code", project="Looked at the project").get(step.get("act"), "Looked for code")

    def stop(self):
        self.halted.set()
        for p in list(self.projects.values()):
            p.stop()

    def close(self):
        self.stop()

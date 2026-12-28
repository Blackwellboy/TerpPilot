"""Walks through changes in code by ear: what changed, one place after the other, in plain words, and what in it is worth a look.

It only ever looks. Git is asked for the difference and nothing else (repo.py), the difference is read (patch.py), said in words (aloud.py) and
looked through by a list of rules (risks.py). No model is asked, so the same change is always told the same way, and nothing leaves the PC.
"""
import hashlib
import json
import os
import re
import time

from . import aloud, patch, risks
from .aloud import clean, listed, many, upper
from .repo import AWAY, DIFF, EDITOR, HEADS, Finder, Git, local, names, paths, squash

OPEN = 30 * 60                                  # seconds after the last step in which "next change" can only mean this
FILES, BIG, ALL = 300, 200_000, 4_000_000       # files that Git does not know yet: how many are read, how much of each, and of all together
COUNTED = dict(lock=("lock file",), made=("generated file",), binary=("picture or other file that is no text", "pictures or other files that are no text"))
WHAT = dict(changes="what is not committed yet", unstaged="what is not staged yet", staged="what is staged")
WORDS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
NEXT = re.compile(r"(?:(?:go (?:on )?to|show me|read(?: me)?|take me to|on to) )?(?:the )?next (?:change|hunk)")
BACK = re.compile(r"(?:(?:go(?: back)? to|show me|read(?: me)?|take me(?: back)? to|back to) )?(?:the )?previous (?:change|hunk)|(?:go )?back (?:a|one) (?:change|hunk)")
SKIP = re.compile(r"skip (?:this|the rest of this|the whole) file")


class Addon:
    DO = {"review"}
    PROMPT = """
    Walk through code changes of a Git repository by ear, one at a time; it only looks. Only which files changed: git. The front editor or terminal says which repository, or "folder":"name".
    {"do":"review","act":"start","what":"changes"}  not committed yet. Or "staged", "unstaged", "branch" with "base":"main", "commit" for the last one or with "ref", "n":3 for the last three, "range" with "from" and "to"
    {"do":"review","act":"next"}  or "previous", "skip" (rest of this file), "again", "left" (what is left), "stop"
    {"do":"review","act":"exact"}  reads the changed lines themselves; "more":true goes on
    {"do":"review","act":"file","name":"app.py"}  goes to that file
    {"do":"review","act":"risks"}  what is worth a look, with file and line; "more":true goes on
    It is told to the user as it is. End with done.
    """

    def __init__(self, host):
        self.host, self.git, self.find = host, Git(), Finder()
        self.file, heads = host.data / "review.json", host.data / "heads.txt"
        try:
            if not heads.is_file() or heads.read_text("utf-8") != HEADS:
                heads.write_text(HEADS, "utf-8", newline="\n")
            self.git.heads = str(heads)
        except OSError:
            pass                                # then a method is sometimes told without its name
        self.files, self.walk, self.notes, self.print, self.risky, self.read_to, self.risk_to = [], [], [], "", [], 0, 0
        try:
            kept = json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            kept = {}
        kept = kept if isinstance(kept, dict) else {}
        self.known = [x for x in kept.get("known") or [] if local(x)][:50]
        at = kept.get("at")                     # where he was: names and numbers, never a line of code
        self.at = at if isinstance(at, dict) and local(at.get("top")) and isinstance(at.get("spec"), dict) and all(isinstance(at.get(k), list) for k in ("heard", "skipped", "ids")) and all(isinstance(at.get(k), (int, float)) for k in ("n", "used")) and '"-' not in json.dumps(at["spec"]) else None

    # ---- what the user says -----------------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "start").casefold()
        go = dict(start=self.start, next=self.next, previous=self.previous, back=self.previous, skip=self.skip, again=self.again, exact=self.exact, file=self.go, left=self.left, risks=self.risks, stop=self.finish).get(act)
        if not go:
            raise RuntimeError(f"a review can not {clean(act, 20)}")
        self.git.halt = False
        if act in ("start", "risks"):
            return go(step, window)
        if not self.at:
            raise RuntimeError("no review is open. Say walk me through my changes")
        return go(step)

    def quick(self, text, window):
        if not self.fresh() or not (NEXT.fullmatch(text) or BACK.fullmatch(text) or SKIP.fullmatch(text)):
            return None
        if re.search(r"(?i)\bword\b|winword|powerpnt|powerpoint|soffice|libreoffice|google docs|\bexplorer\b", f"{window.app} {window.title}" if window else ""):
            return None                         # Word and its like have a "next change" of their own, and Windows asks "skip this file" when it copies
        return dict(do="review", act="skip" if text.startswith("skip") else "next" if "next" in text else "previous")

    def fresh(self):
        return bool(self.at) and 0 <= time.time() - (self.at.get("used") or 0) < OPEN

    def around(self):
        if not self.fresh():
            return ""
        return f"A code review is open, at change {self.at.get('n', 0) + 1} of {len(self.at['ids'])}. Next, previous, skip, again, exact lines, what is left and risky are steps of review."

    def told(self, step):
        return dict(next="Next change", previous="Previous change", skip="Skipped the file", again="Read it again", exact="Read the lines", file="Went to the file", left="What is left", risks="Looked for risky things", stop="Closed the review").get(step.get("act"), "Looked at the changes")

    def stop(self):
        self.git.stop()

    close = stop

    # ---- which repository, and what of it ----------------------------------------------
    def where(self, step, window):
        """The repository that is meant. What a window says is only ever used as the name of a folder to look at."""
        said = step.get("folder")
        if said:
            said = str(said).strip()
            if re.match(r"[\\/]{2}", said):
                raise RuntimeError("I only look at folders on this PC, not on another one")
            if local(os.path.expanduser(said)):
                return self.git.top(os.path.expanduser(said))
            return self.one(said, self.find.named(said, self.known), True)
        title, app, term = (str(window.title or ""), str(window.app or ""), getattr(window, "term", None)) if window else ("", "", None)
        rows = [str(x) for x in (getattr(term, "lines", None) or [])]
        rows = rows[:getattr(term, "at", len(rows)) + 1]
        now = str(getattr(term, "before", "") or "") or (rows[-1] if rows else "")
        lines = [now] if term else []           # only the prompt that waits now. One further up may be of a shell he has left behind: after "wsl" it still names the folder of Windows
        if re.match(r"\s*[$❯λ%>](?: |$)", now):
            lines += [x for x in reversed(rows[-3:-1]) if not re.search(r"[>$#]\s*\S", x)]
        for text in [*lines, title]:
            for path in paths(text[:1000]):
                path = path if os.path.isdir(path) else os.path.dirname(path)
                if local(path) and os.path.isdir(path):
                    try:
                        return self.git.top(path)
                    except RuntimeError as e:
                        if "not a Git" not in str(e):
                            raise
                        if lines:               # he stands in it, so another folder would be a wrong answer
                            raise RuntimeError(f"the folder {clean(os.path.basename(path))} is not a Git repository") from None
        editor = bool(EDITOR.search(f"{title} {app}"))
        if AWAY.search(title):
            raise RuntimeError("that editor works on another PC, and I only see folders on this one")
        parts = names(title[:500]) if title else []
        for name in reversed(parts):            # editors put the folder behind the file
            if found := self.find.named(name, self.known, editor):
                try:
                    return self.one(name, found, editor)
                except RuntimeError:
                    if editor:
                        raise
        if self.at and os.path.isdir(self.at["top"]) and not editor:
            return self.git.top(self.at["top"])
        raise RuntimeError("I can not tell which folder that is. Say its name, or open it in your editor" if not editor else "I can not find the folder of that editor window on this PC. Say its name or its full path")

    def one(self, name, found, strict):
        tops = {}
        for x in found:
            try:
                tops.setdefault(os.path.normcase(os.path.realpath(top := self.git.top(x))), top)
            except RuntimeError as e:
                if len(found) == 1:
                    raise RuntimeError(f"{clean(name)}: {e}") from None
        if len(tops) > 1:
            raise RuntimeError(f"there are {len(tops)} folders called {clean(name)}: in {listed([clean(os.path.basename(os.path.dirname(x))) for x in tops.values()])}. Say {clean(name)} in {clean(os.path.basename(os.path.dirname(next(iter(tops.values())))))}, for example")
        if not tops:
            raise RuntimeError(f"I found no Git repository called {clean(name)}")
        return next(iter(tops.values()))

    def number(self, x):
        n = WORDS.get(str(x).casefold(), x)
        try:
            n = int(n)
        except (TypeError, ValueError):
            n = 0
        if not 1 <= n <= 1000:
            raise RuntimeError("I need the number of commits, from 1 to 1000")
        return n

    def spec(self, step, top):
        """What is compared with what. Commits are pinned to their numbers here, so a new one does not change the review; a branch and the open files are looked at anew each time."""
        what = str(step.get("what") or ("range" if step.get("from") else "branch" if step.get("base") else "commit" if step.get("n") or step.get("ref") else "changes")).casefold()
        what = dict(working="changes", uncommitted="changes", all="changes", last="commit", commits="commit", cached="staged").get(what, what)
        version = lambda x: self.git.version(top, x) or self.no(f"there is no branch, tag or commit called {clean(x)}")
        if what in WHAT:
            return dict(what=what, says=WHAT[what])
        head = self.git.version(top, "HEAD") or self.no("nothing was ever committed there, so there is only what is not committed yet")
        if what == "branch":
            base, twin = str(step.get("base") or ""), ""
            if not base:
                base = next((x for x in (self.git.line(top, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", bad="").partition("/")[2], "main", "master", "develop", "trunk") if x and self.git.version(top, x)), "") or self.no("I can not tell which branch to compare with. Say its name")
            version(base)
            full = self.git.branch(top, base) or base
            if full.startswith("refs/heads/"):
                twin = "refs/remotes/origin/" + full[11:]
            return dict(what=what, base=[x for x in (full, twin) if x and self.git.line(top, "rev-parse", "--verify", "--quiet", x + "^{commit}", bad="")], says=f"this branch against {clean(re.sub('^refs/[a-z]+/', '', full))}")
        if what == "commit":
            n = self.number(step.get("n") or 1)
            to = version(step["ref"]) if step.get("ref") else head
            old = self.git.line(top, "rev-parse", "--verify", "--quiet", f"{to}~{n}^{{commit}}", bad="")
            if not old:
                have = int(self.git.line(top, "rev-list", "--count", "--first-parent", to, bad="0") or 0)
                if self.git.line(top, "rev-parse", "--is-shallow-repository", bad="") == "true":
                    self.no("only the newest part of the history is on this PC, so I can not compare that")
                if n > have:
                    self.no(f"there are only {many(have, 'commit')}")
                old = self.git.empty(top)
            about = clean(risks.mask(self.git.line(top, "log", "-1", "--format=%s", to, "--", bad=""), "txt"), 90)
            which = "the commit" if step.get("ref") else "the last commit"
            return dict(what=what, old=old, new=to, says=f"{which}, {about}" if n == 1 else f"the last {n} commits" + (f" up to {clean(step['ref'])}" if step.get("ref") and not re.fullmatch(r"(?i)head|[0-9a-f]{7,}", str(step["ref"])) else ""))
        if what == "range":
            a, b = step.get("from") or self.no("say from which version to which"), step.get("to") or "HEAD"
            name = lambda x: "a commit" if re.fullmatch(r"[0-9a-f]{7,64}", str(x)) else "now" if str(x).upper() == "HEAD" else clean(x)
            return dict(what=what, old=version(a), new=version(b), says=f"from {name(a)} to {name(b)}")
        self.no(f"I can go through changes, staged, unstaged, a branch, a commit or a range, not {clean(what, 30)}")

    def no(self, why):
        raise RuntimeError(why)

    # ---- the difference ------------------------------------------------------------------
    def look(self, top, spec):
        """Asks Git, and works it out anew only when something is different. True when it is."""
        extra, new = self.git.quiet(top), []
        if spec["what"] in WHAT:
            head = self.git.version(top, "HEAD")
            which = ["--cached", *([head] if head else [])] if spec["what"] == "staged" else ["--ours"] if spec["what"] == "unstaged" else [head or self.git.empty(top)]
            if spec["what"] != "staged":
                new = self.unknown(top)
        elif spec["what"] == "branch":
            head = self.git.version(top, "HEAD")
            base = self.git.line(top, "merge-base", head, *spec["base"], bad="") if head and spec["base"] else ""
            which = [base or self.no("those two have no common beginning, or one of them is gone"), head]
        else:
            which = [spec["old"], spec["new"]]
        fixed = repr((top, which)) if spec["what"] not in WHAT else ""         # between two commits nothing can change
        if fixed and fixed == self.print:
            return False
        line = ["diff", *DIFF, *extra, *which, "--"]
        data, cut = self.git.ask(top, *line)
        now = fixed or hashlib.sha1(repr((top, which, data, cut, [x[:3] for x in new])).encode("utf-8", "replace")).hexdigest()
        if now == self.print:
            return False
        files, self.notes = patch.parse(data), []
        if cut:                                 # so big that it was cut off: once more without what nobody reads, and what is still missing is told
            files = self.rest(top, line, files)
        self.left_over = ALL
        files += [self.fresh_file(top, x, size, mode) for x, size, _, mode in new[:FILES]]
        if len(new) > FILES:
            self.notes.append(f"There are {len(new) - FILES:,} more new files that Git does not know, and I did not open them")
        self.sizes(top, files, spec["what"] in WHAT)
        aloud.split(files)
        self.files = patch.order(files)
        self.risky = risks.find(self.files)
        risks.hide(self.files)
        patch.shift(self.files)
        self.walk = [c for f in self.files if patch.RANK[f.about] < patch.WALK or f.clash for c in patch.stops(f)]
        self.print = now
        return True

    def rest(self, top, line, files):
        """The whole list of files, and the text of those that a person would read, as far as it goes."""
        got, short = self.git.ask(top, *line[:-1], "--numstat", "-z", "--no-renames", "--")
        names = [x.split("\t", 2) for x in got.decode("utf-8", "replace").split("\0") if x.count("\t") >= 2]
        noise = sorted({":(exclude,icase,glob)**/" + x for x in patch.LOCKS} | {":(exclude,glob)**/" + x for x in ("node_modules/**", "vendor/**", "dist/**", "*.min.js", "*.min.css", "*.map", "*.snap")})
        data, cut = self.git.ask(top, *line, ".", *noise)
        files = patch.parse(data)
        if cut and files:
            files[-1].part = True
        have, missing = {x for f in files for x in (f.path, f.old)}, []
        for plus, minus, path in names:
            if path not in have:
                f = patch.File(path)
                f.part, f.about = True, f.sort()
                if f.about in ("lock", "made", "binary"):
                    files.append(f)
                else:
                    missing.append(path)
        if missing or short:
            self.notes.append(f"It is more than I can read at once. {many(len(missing), 'file')}{' or more' if short else ''} are not in this, {clean(missing[0].rsplit('/', 1)[-1]) if missing else 'at the end'} for one" if len(missing) != 1 else f"It is more than I can read at once. {clean(missing[0].rsplit('/', 1)[-1])} is not in this")
        elif cut:
            self.notes.append("It is more than I can read at once, so the end is missing")
        return files

    def unknown(self, top):
        """New files that Git does not know yet: (name, size, time, kind). They belong to his changes as much as the others."""
        got, cut = self.git.ask(top, "ls-files", "--others", "--exclude-standard", "-z")
        rows = got.decode("utf-8", "surrogateescape").split("\0")[:-1]
        out = []
        for n, x in enumerate(rows):
            size, at, mode = -1, 0, 0
            if n < FILES:
                try:
                    s = os.lstat(os.path.join(top, x))
                    size, at, mode = s.st_size, s.st_mtime_ns, s.st_mode
                except (OSError, ValueError):
                    continue                    # gone in the meantime
            out.append((x, size, at, mode))
        return out

    def fresh_file(self, top, x, size, mode):
        name = x.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
        if x.endswith("/"):                     # a repository of its own that lies in this one
            f = patch.File(name.rstrip("/"))
            f.kind, f.module = "new", True
            return f
        if mode & 0o170000 != 0o100000:           # a link, a pipe: never opened
            f = patch.fresh(name, b"", size, "120000")
            return f
        data = b""
        if self.left_over > 0:
            try:
                with open(os.path.join(top, x), "rb") as file:
                    data = file.read(min(BIG, self.left_over))
            except OSError:
                pass
        self.left_over -= len(data)
        f = patch.fresh(name, data, size)
        f.part = size > len(data)
        return f

    def sizes(self, top, files, open_):
        """How big a file is that is no text."""
        for f in [x for x in files if x.binary and x.kind != "deleted" and x.size is None][:30]:
            try:
                f.size = os.lstat(os.path.join(top, f.path)).st_size if open_ else int(self.git.line(top, "cat-file", "-s", f.blobs[1], bad="0") or 0)
            except (OSError, ValueError):
                pass

    # ---- the walk ----------------------------------------------------------------------------
    def begin(self, step, window):
        top = self.where(step, window)
        spec = self.spec(step, top)
        self.print = ""
        self.look(top, spec)
        self.known = [top] + [x for x in self.known if x != top][:49]
        self.at = dict(top=top, spec=spec, n=0, heard=[], skipped=[], ids=[c.id + c.file.path for c in self.walk])
        self.read_to = self.risk_to = 0

    def start(self, step, window):
        self.begin(step, window)
        name, spec = clean(os.path.basename(self.at["top"])), self.at["spec"]
        if not self.files:
            says = self.nothing(name, spec)
            self.at = None
            self.keep()
            return says
        walked = {id(c.file) for c in self.walk}
        more, reads = ([f for f in self.files if (id(f) in walked) == x] for x in (False, True))
        out = [f"{name}, {spec['says']}: " + (f"{many(len(reads), 'file')} with {many(len(self.walk), 'change')}, {many(sum(f.added for f in reads), 'line')} in and {sum(f.removed for f in reads):,} out" if reads else "nothing to read")]
        if more:
            out.append(self.only(more))
        out += self.notes
        if self.risky:
            out.append(f"{many(len(self.risky), 'thing')} {'is' if len(self.risky) == 1 else 'are'} worth a look, ask what is risky")
        if spec["what"] == "branch" and (self.git.ask(self.at["top"], "diff", *DIFF, "--name-only", "HEAD", "--")[0]):
            out.append("What is not committed yet is not in it")
        says = ". ".join([out[0], *map(upper, out[1:])]) + "."
        if self.walk:
            says += " " + self.tell(True)
            if len(self.walk) > 1:
                says += " Say next change to go on."
        self.keep()
        return says

    def nothing(self, name, spec):
        if spec["what"] == "changes":
            return f"In {name}, everything is committed. There is nothing to go through. I can review the last commit, or this branch against main."
        if spec["what"] == "branch":
            return f"In {name}, {spec['says']}: there is nothing on it that the other one does not have."
        return f"In {name}, {spec['says']}: no changes."

    def only(self, files):
        kinds = {}
        for f in files:
            kinds.setdefault(f.about, []).append(f)
        return "I only count " + listed([many(len(v), *COUNTED.get(k, ("other file",))) for k, v in kinds.items()]) + (f", {clean(files[0].name)}" if len(files) == 1 else "")

    def again_look(self):
        """Is it still what he heard about? What was changed meanwhile is told, and the place in the walk is found again."""
        at = self.at
        if not os.path.isdir(at["top"]):
            raise RuntimeError("the folder of this review is gone")
        self.look(at["top"], at["spec"])
        now = [c.id + c.file.path for c in self.walk]
        if now == at["ids"]:
            return ""
        was, n = at["ids"], min(at["n"], len(at["ids"]))
        come, gone = len(set(now) - set(was)), len(set(was) - set(now))
        here = next((x for x in [*was[n:n + 1], *reversed(was[:n])] if x in now), None)      # the one he was at, or the nearest before it that is still there
        lost = bool(was[n:n + 1]) and was[n] not in now
        at.update(ids=now, n=now.index(here) if here else -1 if now else 0, heard=[x for x in at["heard"] if x in now])
        self.read_to = self.risk_to = 0
        if not now:
            return ""
        said = [f"{many(n, 'change')} {'is' if n == 1 else 'are'} {how}" for n, how in ((come, "new"), (gone, "gone")) if n]
        return "The code has changed since: " + (" and ".join(said) if said else "the changes stand in another order") + (". The one you were at is not there any more" if lost else "") + ". "

    def step_to(self, find):
        """Moves to the place that find gives, or says why there is none."""
        news = self.again_look()
        if not self.walk:
            self.at = None
            self.keep()
            return "Nothing is left of these changes: they were committed or taken back."
        before = self.walk[self.at["n"]].file.path if 0 <= self.at["n"] < len(self.walk) else ""
        got = find()
        self.keep()
        if isinstance(got, str):
            return news + got
        self.at["n"], self.read_to = got, 0
        said = news + self.tell(self.walk[got].file.path != before)
        self.keep()
        return said

    def free(self, places):
        return next((n for n in places if self.walk[n].file.path not in self.at["skipped"]), None)

    def next(self, step):
        def find():
            n = self.free(range(self.at["n"] + 1, len(self.walk)))
            if n is None:                       # some came in further up while he was listening
                n = next((x for x, c in enumerate(self.walk) if c.id + c.file.path not in self.at["heard"] and c.file.path not in self.at["skipped"]), None)
            if n is None:
                self.at["n"] = len(self.walk) - 1
                skipped = [f for f in {c.file.path for c in self.walk} if f in self.at["skipped"]]
                return "That was the last change." + (f" You skipped {many(len(skipped), 'file')}." if skipped else "")
            return n
        return self.step_to(find)

    def previous(self, step):
        def find():
            n = self.free(range(self.at["n"] - 1, -1, -1))
            return "That is the first change." if n is None else n
        return self.step_to(find)

    def skip(self, step):
        def find():
            here = self.walk[max(0, self.at["n"])].file.path
            self.at["skipped"] = [*dict.fromkeys([*self.at["skipped"], here])]
            n = self.free(range(self.at["n"] + 1, len(self.walk)))
            n = n if n is not None else next((x for x, c in enumerate(self.walk) if c.id + c.file.path not in self.at["heard"] and c.file.path not in self.at["skipped"]), None)
            return n if n is not None else f"Skipped {self.called(self.walk[max(0, self.at['n'])].file)}. That was the last file."
        return self.step_to(find)

    def again(self, step):
        return self.step_to(lambda: max(0, self.at["n"]))

    def go(self, step):
        said = str(step.get("name") or "")
        want = squash(re.sub(r"(?i)\b(?:dot|dash|underscore|slash)\b", "", said))
        if not want:
            raise RuntimeError("say which file")

        def find():
            for test in (lambda f: squash(f.name) == want, lambda f: squash(f.name.rsplit(".", 1)[0]) == want, lambda f: squash(f.path) == want, lambda f: squash(f.path).endswith(want) or squash(f.name).startswith(want), lambda f: want in squash(f.path)):
                fits = [f for f in self.files if test(f)]
                if fits:
                    break
            else:
                return f"There is no change in a file called {clean(said)}."
            if len(fits) > 1:
                return f"{len(fits)} files fit: {listed([self.called(f) for f in fits])}. Say which one."
            f = fits[0]
            self.at["skipped"] = [x for x in self.at["skipped"] if x != f.path]
            n = next((n for n, c in enumerate(self.walk) if c.file is f), None)
            return n if n is not None else f"{self.called(f)} is only counted: {COUNTED[f.about][0]}, " + (f"{many(f.added, 'line')} in and {f.removed} out." if f.hunks else "and I did not read it.")
        return self.step_to(find)

    def called(self, f):
        """A file as it is said: its name, and the folder only when another one has the same name."""
        twice = sum(x.name == f.name for x in self.files) > 1
        folder = f.path.rsplit("/", 2)[-2] if "/" in f.path else "the top folder"
        return clean(f.name) + (f" in {clean(folder)}" if twice else "")

    def tell(self, whole):
        """The change he is at. whole: he comes to a new file, so its name is said."""
        n = self.at["n"]
        c = self.walk[n]
        key = c.id + c.file.path
        self.at["heard"] = [*dict.fromkeys([*self.at["heard"], key])]
        own = [x for x in self.walk if x.file is c.file]
        head = f"{n + 1} of {len(self.walk)}" + (f", {self.called(c.file)}" + (f", which has {len(own)}" if len(own) > 1 and own[0] is c else "") if whole else "")
        more = f" Only the first {many(c.file.added + c.file.removed, 'line')} of this file were read." if c.file.part and c is own[-1] and c.file.hunks else ""
        line = f", line {c.hunk and next(x.n for x in c.hunk.lines if x.sign != ' ')}" if c.hunk and c.file.kind not in ("new", "deleted") else ""
        return f"{head}{line}. {aloud.tell(c)}{more}"

    def exact(self, step):
        """The lines themselves, a few at a time."""
        before = self.at["n"], self.read_to
        news = self.again_look()
        if not self.walk:
            return self.step_to(lambda: 0)
        if news:
            self.keep()
            return news + "Say next change to go on from there."
        n, start = max(0, before[0]), before[1] if step.get("more") else 0
        self.at["n"] = n
        c = self.walk[n]
        rows = [x for x in c.hunk.lines if x.sign != " " and re.search(r"\w", x.text)] if c.hunk else []
        if not rows:
            return "There are no lines to read here. " + aloud.tell(c)
        if start >= len(rows):
            return "Those were all the lines of this change."
        out, sign, size, i = [], "", 0, start
        while i < len(rows) and i - start < 8 and size < 110:
            x = rows[i]
            said = aloud.code(x.text, c.file.ends, 60, exact=len(x.text) < 400)
            head = ("Out" if x.sign == "-" else "In") + f", line {x.n}: " if x.sign != sign else "Then: "
            out.append(head + said + ".")
            sign, size, i = x.sign, size + len(said.split()), i + 1
        self.read_to = i
        left = len(rows) - i
        self.keep()
        return " ".join(out) + (f" {many(left, 'more line')}. Say read more to go on." if left else "")

    def left(self, step):
        news = self.again_look()
        if not self.walk:
            return self.step_to(lambda: 0)
        rest = [c for c in self.walk if c.id + c.file.path not in self.at["heard"] and c.file.path not in self.at["skipped"]]
        self.keep()
        skipped = len({c.file.path for c in self.walk} & set(self.at["skipped"]))
        more = f" You skipped {many(skipped, 'file')}." if skipped else ""
        if not rest:
            return news + f"Nothing is left, you heard all {len(self.at['heard'])}." + more if not skipped else news + "Nothing is left." + more
        files = list(dict.fromkeys(c.file for c in rest))
        return news + f"{len(rest)} of {many(len(self.walk), 'change')} {'is' if len(rest) == 1 else 'are'} left, in {listed([self.called(f) for f in files], 4)}." + more

    def risks(self, step, window):
        news = ""
        if any(step.get(k) for k in ("what", "folder", "base", "ref", "n", "from")) or not self.fresh():
            self.begin(step, window)
            self.at["n"] = -1                   # nothing was heard yet: "next change" begins with the first
        else:
            news = self.again_look()
        name = clean(os.path.basename(self.at["top"]))
        if not self.files:
            says = self.nothing(name, self.at["spec"])
            self.at = None
            self.keep()
            return says
        start = self.risk_to if step.get("more") and not news else 0
        by = {}
        for x in self.risky:                    # the same thing in the same file is said once, and the same thing in several files in one breath
            by.setdefault(x.what, {}).setdefault(x.file.path, []).append(x)
        rows = [(what, list(places.values())[i:i + 3]) for what, places in by.items() for i in range(0, len(places), 3)]
        self.keep()
        notes = "".join(f" {x}." for x in self.notes) + (" Of some files I read only the beginning." if any(f.part and f.hunks for f in self.files) else "")
        if not rows:
            return f"{news}In {name}, {self.at['spec']['says']}: my rules found nothing that stands out. They look for things like keys, leftovers and switched-off tests, not for whether the code is right.{notes}"
        if start >= len(rows):
            return "That was the last of them."
        out = []
        for what, places in rows[start:start + 4]:
            at = []
            for x in places:
                lines = [str(y.n) for y in x if y.n]
                at.append(self.called(x[0].file) + (f" line{'s' * (len(lines) > 1)} {listed(lines)}" if lines else ""))
            out.append(f"{upper(what)}: {', '.join(at)}.")
        self.risk_to = start + 4
        rest = sum(len(places) for _, places in rows[start + 4:])
        head = "" if start else f"{many(len(self.risky), 'thing')} to look at in {name}, {self.at['spec']['says']}. "
        return news * (not start) + head + " ".join(out) + (f" {many(rest, 'more place')}, say more to hear them." if rest else notes)

    def finish(self, step):
        rest = [c for c in self.walk if c.id + c.file.path not in self.at["heard"]]
        self.at = None
        self.keep()
        return "The review is closed" + (f", {many(len(rest), 'change')} not heard." if rest else ".")

    def keep(self):
        """Where he is, so that it goes on after a restart. No code is written down."""
        if self.at:
            self.at["used"] = time.time()
        new = self.file.with_suffix(".new")
        try:
            new.write_text(json.dumps(dict(at=self.at, known=self.known), ensure_ascii=True), "utf-8")
            new.replace(self.file)
        except OSError:
            pass                                # then it is only remembered until the program ends

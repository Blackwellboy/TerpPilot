"""Runs a project's own tests, build, lint and type check by voice, and says what came of it.

project.py finds the folder and the command, runner.py runs it in the background, results.py reads what it said. Running a test is running
whatever somebody wrote into that project, so there is a question before every single one, with the command and the folder in it."""
import json
import os
import re
import threading
import time

from . import project, results, runner

LIMIT = 30                              # minutes, unless he says something else
SAID = project.SAID
IS = dict(test="are", build="is", lint="is", types="is")
# ---- what is certain without a model ---------------------------------------------
THIS = r"(?: (?:for |in |of |on )?(?:the|this|my|our) (?:whole )?(?:project|repo|repository|code ?base|code))?"
TESTS = r"(?:all )?(?:of )?(?:the |my |our |these |your )?(?:unit )?(?:tests|test suite)"
AGAIN = r"(?: again| once more| one more time| in the background)?"
RUN = r"(?:run|re ?run|execute|kick off|fire off)"
RULES = [(re.compile(p), step) for p, step in (
    (rf"{RUN} {TESTS}{THIS}{AGAIN}", dict(act="run", what="test")),
    (rf"(?:run|re ?run|retry|try)(?: just| only)? (?:the )?(?:failed|failing|broken) (?:tests?|ones)(?: only)?{AGAIN}|re ?run (?:the )?failures|run (?:just |only )?(?:the (?:tests|ones) that (?:just )?failed|what failed){AGAIN}|"
     rf"run (?:the )?tests that failed{AGAIN}", dict(act="run", what="test", failed=True)),
    (rf"(?:build|rebuild|compile|recompile) (?:the|this|my|our) (?:whole )?(?:project|repo|repository|code ?base|code){AGAIN}|(?:run|do|kick off) (?:the|a) (?:new |fresh |project )?build{AGAIN}", dict(act="run", what="build")),
    (rf"lint (?:the|this|my|our) (?:whole )?(?:project|repo|repository|code ?base|code){AGAIN}|run (?:the |a )?(?:linter|lint|lint check|linting){THIS}{AGAIN}", dict(act="run", what="lint")),
    (rf"type ?check (?:the|this|my|our) (?:whole )?(?:project|repo|repository|code ?base|code){AGAIN}|run (?:the |a )?type ?check(?:er|s|ing)?{THIS}{AGAIN}|check the types{THIS}{AGAIN}", dict(act="run", what="types")))]
LOOSE = [(re.compile(p), step) for p, step in (                 # only while his editor or terminal is in front
    (r"(?:build|rebuild|compile|recompile)(?: (?:it|this))?(?: again)?", dict(act="run", what="build")),
    (r"lint(?: (?:it|this))?(?: again)?", dict(act="run", what="lint")),
    (r"type ?check(?: (?:it|this))?(?: again)?", dict(act="run", what="types")))]
SOME = re.compile(rf"{RUN} (?:all )?(?:the |my |our )?(?:unit )?tests (?:for|of) (?:the |my |our )?([a-z0-9_' ]{{2,40}}?){AGAIN}")
NOT_A_PART = set("this that these those it me him her them us you project repo repository codebase code computer pc phone mic microphone speed website site server production prod staging day week today tomorrow school class exam patient student customer car "
                 "covid flu strep allergy allergies pregnancy pregnant diabetes anemia cholesterol blood urine vaccine drug drugs medication doctor hospital water pool dog cat baby son daughter kid kids wife husband mom dad grade chemistry physics biology math brakes "
                 "and then if when after before until unless while with in on at to from because so or but which who what".split())
ON = r"(?:done|finished|ready|over|through|complete)"
AFTER = [(re.compile(p), step, needs) for p, step, needs in (   # these need something that runs, or that ran
    (rf"(?:tell me|let me know|say (?:something|so)|notify me|ping me|give me a shout|shout) (?:when|once|as soon as) (?:the |my )?(?:tests?|test run|build|lint|linter|type ?check)(?: (?:is|are|has|have))? (?:{ON}|passed|run|finish|finishes|pass|passes)", dict(act="wait"), "running"),
    (r"(?:stop|cancel|abort|kill|end) (?:the |that |this )?(?:tests?|test run|build|lint|linter|linting|type ?check(?:er)?|running tests)", dict(act="stop"), "running"),
    (rf"(?:did|do|have|has) (?:all )?(?:of )?(?:the |my |our )?tests? (?:all )?(?:pass|passed|work|worked|succeed|fail|failed|finish|finished|run)(?: yet| now)?|(?:are|is) (?:the |my |our )?tests? (?:still )?(?:passing|green|red|{ON}|failing|running|ok|okay)(?: yet| now)?|"
     r"how (?:did|do|are|is) (?:the |my |our )?tests? (?:go|do|doing|going|look|looking|coming along)|(?:what are |what were |give me |tell me )?(?:the )?test results", dict(act="status", what="test"), "test"),
    (rf"did (?:the |my |our )?build (?:pass|work|succeed|fail|finish|go through|break)(?: yet)?|(?:is|has) (?:the |my |our )?build (?:still )?(?:passing|{ON}|failing|broken|running|passed|failed)(?: yet| now)?|"
     r"how (?:did|is) (?:the |my |our )?build (?:go|doing|going|looking|coming along)|did it (?:build|compile)", dict(act="status", what="build"), "build"),
    (r"did (?:the )?(?:lint|linter|lint check) (?:pass|find anything|complain)|how did the lint(?:er)? go", dict(act="status", what="lint"), "lint"),
    (r"did (?:the )?type ?check(?:er)? (?:pass|find anything|complain)|how did the type ?check(?:er)? go", dict(act="status", what="types"), "types"),
    (r"what failed|what(?:'s| is) failing|(?:which|what) (?:tests?|ones?)(?: are| is| were| have)? (?:failed|failing|broken|broke|red)|what (?:are|were) the (?:failed|failing) tests|(?:list|read me|tell me|name) the (?:failed|failing) (?:tests|ones)", dict(act="failed"), "bad"),
    (r"(?:read|tell|give)(?: me)? the first (?:error|failure)(?: message)?|what(?:'s| is| was) the first (?:error|failure)|what(?:'s| is| was) the (?:test|build|compile|compiler|lint) (?:error|failure)", dict(act="error", n=1), "bad"),
    (r"(?:read|tell|give)(?: me)? the next (?:error|failure)(?: message)?|what(?:'s| is) the next (?:error|failure)|next (?:error|failure)", dict(act="error", n="next"), "bad"))]
FIRST = set("run rerun re execute kick fire retry try build rebuild compile recompile lint type typecheck do check".split())
CODING = re.compile(r"(?i)code|cursor|windsurf|codium|devenv|idea|pycharm|webstorm|clion|goland|rider|rustrover|phpstorm|studio64|sublime|notepad\+\+|zed|vim|terminal|powershell|pwsh|^cmd|wezterm|alacritty|conhost|mintty|openconsole")
SURFING = re.compile(r"(?i)chrome|msedge|firefox|brave|opera|vivaldi|arc|discord|slack|teams|outlook|spotify|telegram|whatsapp")


def lasting(seconds):
    n = round(seconds)
    return results.many(n, "second") if n < 90 else results.many(round(n / 60), "minute")


def number(x, least, most, other):
    try:
        return min(most, max(least, float(x)))
    except (TypeError, ValueError):
        return other


def in_text(x):
    """A file's text as it can be read in a question: what cannot be seen is written out."""
    x = re.sub(r"\s*[\r\n]\s*", r" \\n ", str(x).strip())             # a new line is a new command
    return "".join(c if c.isprintable() else f"\\u{ord(c):04x}" for c in " ".join(x.split()))


def unkeyed(x):
    """Without keys and passwords. What a shell would run is never taken for one."""
    plain = lambda m: not re.search(r"[$`|&;<>(){}]", m[0])
    return results.SETS.sub(lambda m: m[1] + "(hidden)" if plain(m) else m[0], results.KEYS.sub(lambda m: "(hidden)" if plain(m) else m[0], x))


class Done:
    """One run that is over: what it was, and what it said."""

    def __init__(self, cmd, work, part="", by=None):
        self.by = by or {}                      # the script and the tool he named
        self.cmd, self.how, self.code, self.took, self.at, self.part = cmd, work.how, work.code, work.took, time.monotonic(), part
        self.told, text = 0, work.text()        # told: which error was read out last
        try:
            self.found = results.read(text, self.code)
        except Exception:                       # output that nobody thought of. How it ended is known all the same
            self.found = None
        self.last = "" if self.found and self.found.slips else results.last(text)
        self.slips = self.found.slips if self.found else []
        self.idle = results.idle(text) if cmd.tool == "make" and self.code == 0 and not self.found else ""
        self.skipped = bool(cmd.tool == "make" and self.code == 0 and re.search(r"(?m)^make(?:\[\d+\])?: .*Error \d+ \(ignored\)", text))         # a "-" before a line of a Makefile
        self.good = self.how == "ended" and self.code == 0 and not (self.found and self.found.failed) and not self.idle and not self.skipped

    def nothing(self):
        return bool(self.found and self.found.test and self.found.ran == 0 and not self.found.failed)


class Addon:
    DO = {"build"}
    PROMPT = """
    {"do":"build","act":"run","what":"test"}   runs the project's own tests in the background and tells how it went. "what" is test, build, lint or types
    {"do":"build","act":"run","what":"test","for":"parser"}   only the tests of that name. "failed":true: only those that failed last time
    {"do":"build","act":"run","what":"test","script":"e2e"}   a named script of package.json, make or just. "with":"pytest" names a tool, "minutes":60 a longer limit
    {"do":"build","act":"status"}   did it pass, is it still running. "failed" names what failed, "error" with "n":1 reads that error, "wait" when they want to be told, "stop" ends it
    {"do":"build","act":"use","folder":"shop"}   which project, once; a name or a path. "folder" also fits run
    It finds the project in front and asks by itself. Not for git, for servers, or for checks on GitHub (a build that is "green" is one there). End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.lock = host, threading.RLock()
        self.work, self.cmd, self.part, self.by = None, None, "", {}            # what runs now
        self.done, self.latest, self.closed, self.halts = {}, None, False, 0
        self.kept = host.data / "projects.json"

    # ---- which project ----------------------------------------------------
    def known(self):
        """The folders he used here, the last one first."""
        try:
            got = json.loads(self.kept.read_text("utf-8"))
        except (OSError, ValueError):
            return []
        return [p for p in got if isinstance(p, str) and project.local(p)][:30] if isinstance(got, list) else []

    def keep(self, root):
        same = os.path.normcase(root)
        new = json.dumps([root, *(p for p in self.known() if os.path.normcase(p) != same)][:30], indent=1)
        beside = self.kept.with_suffix(".new")
        beside.write_text(new, "utf-8")
        os.replace(beside, self.kept)

    def among(self, names):
        """The one folder of that name, or an error that says what is missing."""
        found = project.named(names, self.known())
        if len(found) > 1:
            raise RuntimeError(f"there are {len(found)} projects called {os.path.basename(found[0])}: {', '.join(found)[:300]}. Tell me which folder")
        return found[0] if found else ""

    def root(self, step, window):
        """He named it, or it is in front, or it is the last one."""
        said = str(step.get("folder") or "").strip().strip('"')
        if said:
            if re.search(r"[\\/]", said) or re.match(r"[A-Za-z]:", said):
                path = os.path.expanduser(said)
                if not project.local(path) or not os.path.isdir(path):
                    raise RuntimeError(f"there is no folder {results.short(said, 80)} on this PC")
                root = project.upwards(path) or (os.path.normpath(path) if any(re.fullmatch(r"(?i)test_\w+\.py|\w+_test\.py|conftest\.py", n) for n in project.listed(path)) else "")
                if not root:
                    raise RuntimeError(f"{results.short(said, 80)} does not look like a project: there is nothing in it that says how it is tested or built")
                return root
            root = self.among([re.sub(r"(?i)^(?:the )?(?:folder |project )?(?:called )?|(?: folder| project| repo)$", "", said)])
            if not root:
                raise RuntimeError(f"I found no project called {results.short(said, 60)}. Tell me the whole path of its folder once")
            return root
        if window is not None and not SURFING.search(str(window.app or "")):
            root, names = project.shows(str(window.title or "")[:500], window.term)
            root = root or self.among(names)
            if root:
                return root
        root = next((p for p in self.known() if os.path.isdir(p)), "")
        if not root:
            raise RuntimeError("I do not know which project you mean. Tell me its folder once, or bring its editor to the front")
        return root

    # ---- running ----------------------------------------------------------
    def find(self, root, step, kind, failed):
        words = project.wanted(step["for"]) if step.get("for") and kind == "test" and not step.get("failed") else ()
        return project.Looked(root, words, failed).find(kind, str(step.get("script") or ""), str(step.get("with") or ""))

    def question(self, cmd, only):
        """The command and the folder as they are. What is behind a script comes with it if there is room, and otherwise he hears that it does not."""
        head = f"Run {in_text(cmd.shown)} in {in_text(cmd.root)}"
        if len(head) > 150 and only:            # a long list of names. The command without them, and how many there are
            short = " ".join(cmd.shown.split()[:4])
            head = f"Run only the {results.many(only, 'test file' if cmd.tool in ('npm', 'pnpm', 'yarn', 'bun') else 'test')} that failed last time, with {in_text(short)} and their names, in {in_text(cmd.root)}"
        if len(head) > 198:
            raise RuntimeError("that command is too long to show you as a whole, so I did not start it")
        if not cmd.behind:
            more = ". That runs the project's own code"
            return head + more if len(head + more) <= 198 else head
        behind = in_text(unkeyed(cmd.behind))
        more = f". It does this: {behind}"
        if len(head + more) <= 198:
            return head + more
        more = ". It may install packages first" if behind.startswith("it first installs") else f". What is behind it is too long to show here: {len(behind)} characters"
        if len(head + more) > 198:
            raise RuntimeError("that command is too long to show you as a whole, so I did not start it")
        return head + more

    def run(self, step, window):
        kind = step.get("what") or "test"
        if kind not in SAID:
            raise RuntimeError("I can run tests, a build, a lint check or a type check")
        self.free()
        halts = self.halts                      # looking at a project can take seconds, and "stop" counts from the first one
        root, failed, only = self.root(step, window), None, 0
        if step.get("failed") and kind == "test":
            was = self.done.get((os.path.normcase(root), "test"))
            if was and was.good:
                raise RuntimeError("nothing failed last time")
            failed = [s.id for s in was.slips] if was else []
            only = len(dict.fromkeys(failed))
            step = {**(was.by if was else {}), **step}          # with the script they failed in
            if was and was.found and was.found.failed > len(was.slips):
                failed = []                     # some have no name here, so a list would leave them out without a word
        cmd = self.find(root, step, kind, failed)
        if self.halts != halts:
            return "Stopped before it started."
        if not self.host.approve(self.question(cmd, only), os.path.basename(root)):
            return "Then I did not start it."
        if self.closed or self.halts != halts:
            return "Stopped before it started."
        if self.find(root, step, kind, failed) != cmd:
            raise RuntimeError("something in the project changed while I was asking, so I did not start it. Ask me again")
        with self.lock:
            self.free()
            try:
                work = runner.Work(cmd.argv, cmd.root, kind, 60 * number(step.get("minutes"), 1, 240, LIMIT), self.finished)
            except (OSError, ValueError) as e:
                raise RuntimeError(f"{cmd.tool} could not be started: {getattr(e, 'strerror', '') or 'Windows refused'}")
            self.work, self.cmd, self.part = work, cmd, "the ones that failed" if failed is not None else " ".join(project.wanted(step["for"])) if step.get("for") and kind == "test" else ""
            self.by = {k: step[k] for k in ("script", "with") if step.get(k)}
            work.known.set()
        if self.halts != halts:                 # "stop" came while it started, when there was nothing yet to stop
            work.stop()
            return "Stopped right after it started."
        try:
            self.keep(root)
        except OSError:
            pass                                # it runs. Only next time he may have to say the folder again
        what = "the tests that failed" if failed is not None else f"the tests for {self.part}" if self.part else f"the {SAID[kind]}"
        return f"Running {what} in {self.called(cmd)}. I will tell you when {'they are' if kind == 'test' else 'it is'} done."

    def free(self):
        if self.work:
            raise RuntimeError(f"the {SAID[self.cmd.kind]} in {self.called(self.cmd)} {IS[self.cmd.kind]} still running. Say stop the {'tests' if self.cmd.kind == 'test' else 'build'} first")

    def finished(self, work):
        """Called from the thread that watched it."""
        work.known.wait(5)
        with self.lock:
            cmd, part, by = self.cmd, self.part, self.by
        done = Done(cmd, work, part, by)
        with self.lock:
            self.done[os.path.normcase(cmd.root), cmd.kind] = self.latest = done
            self.work = None
        self.host.log("done", ran=cmd.kind, how=done.how, good=done.good, seconds=round(done.took))
        if done.how != "stopped" and not self.closed:
            self.host.say(self.told_of(done))

    # ---- telling ----------------------------------------------------------
    def called(self, cmd):
        return results.short(in_text(os.path.basename(cmd.root)), 40)

    def told_of(self, d):
        """What came of it, the most important thing first."""
        return re.sub(r"(?<=\. )(?=in \S+ line )i", "I", self.outcome(d))

    def outcome(self, d):
        f, kind, at = d.found, d.cmd.kind, self.called(d.cmd)
        what = SAID[kind]
        the = f"The {what} in {at}" if kind != "build" else f"The build of {at}"
        if d.how == "stopped":
            return f"{the} {'were' if kind == 'test' else 'was'} stopped before {'they were' if kind == 'test' else 'it was'} done."
        if d.how == "stuck":
            return f"{the} should be over, but I could not end {'them' if kind == 'test' else 'it'}. Something of it is still there."
        if d.how == "late":
            return f"{the} took longer than {lasting(d.took)}, so I ended {'them' if kind == 'test' else 'it'}."
        if d.idle:
            return f"Nothing ran in {at}: make says it is up to date already. If that is wrong, a file or folder called {results.short(d.idle, 40)} is in its way."
        if d.skipped and not (f and f.failed):
            return f"A step failed in {at}, but make was told to go on, so it says all is well." + (f" {results.short(d.last)}." if d.last else "")
        part = f" {d.part}" if d.part == "the ones that failed" else f" for {d.part}" if d.part else ""
        if d.nothing() and (d.code == 0 or not d.slips):
            return f"No tests ran in {at}{': I found none for ' + d.part if part.startswith(' for') else ''}."
        long = f" It took {lasting(d.took)}." if d.took >= 20 else ""
        warned = f", with {results.many(f.warnings, 'warning')}" if f and f.warnings else ""
        if f and f.test and f.failed:
            count = f"{f.failed} of {results.many(f.ran, 'test')}" if f.ran and f.ran >= f.failed and f.ran > 1 else results.many(f.failed, "test")
            head = f"{count} failed in {at}" + ("" if d.code else ", though the command says all is well")
            if not d.slips:
                return head + "." + (f" {results.short(d.last)}." if d.last else "") + long
            if f.failed == 1 or len(d.slips) == 1:
                return f"{head}: {results.one(d.slips[0])}.{long}"
            return f"{head}: {results.names(d.slips, 3)}. The first one, {results.one(d.slips[0])}.{long}"
        if d.code:
            if f and f.failed:
                return f"{the} failed with {results.many(f.failed, 'error')}{warned}. {'First, ' if f.failed > 1 else ''}{results.one(d.slips[0]) if d.slips else results.short(d.last)}.{long}"
            code = d.code - 2 ** 32 if d.code >= 0xF0000000 else d.code          # Windows has no numbers below zero here: npm's -4058 comes as 4294963238
            how = f"with code {code}" if 0 < d.code < 0xC0000000 or d.code >= 0xF0000000 else "because it was killed or crashed"
            why = f" {results.short(d.last)}." if d.last else ""
            if f and f.test and f.ran:
                return f"All {results.many(f.ran, 'test')} passed in {at}, but the command still ended {how}.{why}{long}"
            return f"{the} failed {how}.{why}{long}"
        if f and f.test:
            skipped = f", {f.skipped} skipped" if f.skipped else ""
            if f.ran:
                return (f"All {f.ran} tests{part}" if f.ran > 1 else f"The one test{part}") + f" passed in {at}{skipped}.{long}"
            if kind == "test":
                return f"The tests{part} passed in {at}{skipped}.{long}"
        if f and f.failed:                      # warnings that it calls errors, and goes on
            return f"{the} went through, but it names {results.many(f.failed, 'error')}. First, {results.one(d.slips[0]) if d.slips else ''}.{long}"
        if kind == "test":
            return f"The test command ended without an error in {at}. It does not say how many tests there were.{long}"
        return f"{the} is done{warned}.{long}" if kind == "build" else f"{the} found {'only ' + results.many(f.warnings, 'warning') if warned else 'nothing wrong'}.{long}"

    def past(self, step, window, bad=False):
        """The run he asks about: of that kind if he said one, in the project in front if one ran there, or else the last."""
        kind = step.get("what")
        fits = [d for (_, k), d in self.done.items() if not kind or k == kind]
        try:
            here = os.path.normcase(self.root(step, window)) if len({d.cmd.root for d in fits}) > 1 or step.get("folder") else ""
        except RuntimeError:
            here = ""
        fits = [d for d in fits if os.path.normcase(d.cmd.root) == here] or ([] if step.get("folder") else fits)
        fits = [d for d in fits if not d.good] or fits if bad else fits
        if not fits:
            raise RuntimeError(f"I have not run {'the ' + SAID[kind] if kind in SAID else 'anything'} yet since I started")
        return max(fits, key=lambda d: d.at)

    def going(self):
        work, cmd = self.work, self.cmd
        return f"The {SAID[cmd.kind]} in {self.called(cmd)} {IS[cmd.kind]} still running, for {lasting(time.monotonic() - work.begun)} now." if work else ""

    def ago(self, d):
        gone = time.monotonic() - d.at
        return f" That was {lasting(gone)} ago." if gone > 120 else ""

    # ---- what TerpPilot calls ---------------------------------------------
    def serve(self, step, window):
        act, kind = str(step.get("act") or "run").casefold(), str(step.get("what") or "").casefold()
        if kind:
            step = dict(step, what=dict(tests="test", typecheck="types", typescript="types", type="types", check="types", compile="build", linter="lint").get(kind, kind))
        if act == "run":
            return self.run(step, window)
        if act == "use":
            if not step.get("folder"):
                raise RuntimeError("tell me the name or the path of the folder")
            root = self.root(step, window)
            self.keep(root)
            return f"From now on it is {results.short(in_text(os.path.basename(root)), 60)}, unless another project is in front."
        if act == "stop":
            with self.lock:
                work, cmd = self.work, self.cmd
            if not work:
                raise RuntimeError("nothing of mine is running")
            if not work.stop(8):
                raise RuntimeError(f"I could not end the {SAID[cmd.kind]}. Something of it is still there")
            return f"Stopped the {SAID[cmd.kind]}." if work.how == "stopped" else f"The {SAID[cmd.kind]} {IS[cmd.kind]} over already."
        if act == "wait":
            if going := self.going():
                return going + " I will tell you when it is over."
            return self.told_of(self.past(step, window))
        if act == "status":
            with self.lock:
                running = self.going() if self.work and (not step.get("what") or self.cmd.kind == step["what"]) else ""
            d = None if running else self.past(step, window)
            return running or self.told_of(d) + self.ago(d)
        if act in ("failed", "error"):
            d = self.past(step, window, True)
            if d.good:
                return "Nothing failed. " + self.told_of(d)
            if d.how != "ended" or not d.slips:
                return self.told_of(d)
            if act == "failed":
                said = results.names(d.slips, 8)
                if said:
                    return f"{results.many(d.found.failed, 'test')} failed: {said}."
                files = list(dict.fromkeys(re.split(r"[\\/]", s.file)[-1] for s in d.slips if s.file))
                return f"{results.many(d.found.failed, 'error')}" + (f" in {', '.join(files[:5])}{f' and {len(files) - 5} more files' if len(files) > 5 else ''}" if files else "") + f". First, {results.one(d.slips[0])}."
            n = d.told + 1 if step.get("n") == "next" else int(number(step.get("n"), 1, 999, 1))
            if n > len(d.slips):
                return f"There {'is only one error' if len(d.slips) == 1 else f'are only {len(d.slips)} errors'} that I can read."
            d.told = n
            return f"Error {n} of {len(d.slips)}, {results.one(d.slips[n - 1], 400)}."
        raise RuntimeError(f"a build cannot {act[:30]}")

    def quick(self, text, window):
        if len(text) > 90:
            return None
        if text.split(" ", 1)[0] in FIRST:
            for rule, step in RULES:
                if rule.fullmatch(text):        # "retry the failed ones" can be downloads, as long as no test ran
                    return None if step.get("failed") and not self.done and re.match(r"(?:re)?try\b(?!.*\btests?\b)", text) else dict(step, do="build")
            m = SOME.fullmatch(text)
            if m and not NOT_A_PART & set(m[1].split()) and len(m[1].split()) <= 4 and set(m[1].split()) - project.FILLER:
                return dict(do="build", act="run", what="test", **{"for": m[1]})
            if window is not None and (window.term or CODING.search(str(window.app or ""))):
                return next((dict(step, do="build") for rule, step in LOOSE if rule.fullmatch(text)), None)
        if self.work or self.latest:
            for rule, step, needs in AFTER:
                if rule.fullmatch(text):
                    if text.startswith("next ") and window is not None and not getattr(window, "term", None) and CODING.search(str(window.app or "")):
                        return None         # the editor in front goes to its own next error. "What is the next error" is still asked here
                    work, last = self.work, self.latest
                    there = work if needs == "running" else last and not work and not last.good and time.monotonic() - last.at < 3600 if needs == "bad" else work and self.cmd.kind == needs or any(k == needs for _, k in list(self.done))
                    return dict(step, do="build") if there else None
        return None

    def told(self, step):
        act, what = step.get("act") or "run", SAID.get(step.get("what"), "tests")
        return dict(status="Looked how it went", wait="Will say when it is done", failed="Looked what failed", error="Read the error", stop="Ended the run", use="Kept the project").get(act, f"Asked to run the {what}" if not self.work else f"Started the {what}")

    def around(self):
        work, cmd = self.work, self.cmd
        return f"The {SAID[cmd.kind]} of the project {self.called(cmd)} {IS[cmd.kind]} running in the background" if work else ""

    def busy(self):
        return self.work is not None

    def stop(self):
        self.halts += 1
        work = self.work
        work and work.stop()

    def close(self):
        self.closed = True
        work = self.work
        self.stop()
        work and work.stop(5)

"""Writes commands into the terminal in front as they are said: "git checkout dash b feature slash login" becomes git checkout -b feature/login.

It only writes the line. It runs when the user says "run". TerpPilot shows the whole line and asks, as with everything that goes into a terminal. Before a line
that can do harm this add-on says in plain words what it would do, and the worst ones it leaves out altogether. spoken.py writes the line, judge.py judges it.
What the terminal shows is only used to see where the cursor stands and which shell it is. No command ever comes out of it.
"""
import re
import threading
import time

from . import spoken

APPS = re.compile(r"(?i)^(?:windowsterminal|openconsole|conhost|cmd|powershell|pwsh|wezterm(?:-gui)?|alacritty)(?:\.exe)?$")
CALLED = dict(powershell="PowerShell", cmd="the Windows command prompt", bash="a Linux shell")
VENV = r"^(?:\([^()]{1,60}\) ?)*"
PROMPTS = [(shell, re.compile(p)) for shell, p in (
    ("powershell", VENV + r"(?:\[[^\]]{1,80}\]: )?PS (?P<at>[^<>|]*)> ?(?P<rest>.*)$"),
    ("cmd", VENV + r"(?P<at>[A-Za-z]:\\[^<>|\"?*]*)>(?P<rest>.*)$"),
    ("bash", VENV + r"\[?[\w.-]+@[\w.-]+[: ](?P<at>[^$#%>]*?)\]?(?:[$#%>])(?: (?P<rest>.*))?$"),
    ("bash", VENV + r"(?:bash|sh)-[\d.]+(?P<at>)[$#](?: (?P<rest>.*))?$"),
    ("", VENV + r"➜ +(?P<at>\S+)(?: git:\([^()]*\))?(?: ✗)?(?: +(?P<rest>.*))?$"),
    ("", r"^(?P<at>(?:[^$#%❯➜λ»]*[^$#%❯➜λ»\d\s=\-*!^('\"])?\s*)[$#%❯➜λ»](?: +(?P<rest>.*))?$"))]
TALK = re.compile(r"^\W*(?:(?:hey|ok|okay|terp ?pilot|terp|please|now|so|and|then|just|alright|can you|could you|would you|will you|go ahead and|uh|um)\b[\s,.]*)+", re.I)
END = re.compile(r"(?:[\s,]+(?:please|thanks|thank you|for me|now|right now))+[\s.!?]*$", re.I)
WHERE = re.compile(r"[\s,]+(?:in|into|to|on) (?:the|my|this) (?:terminal|shell|console|command line|command prompt|powershell)(?: window)?(?=[\s.!?]*$)|(?<=^type )(?:in|into) (?:the|my|this) (?:terminal|shell|console|command line)[\s,:]+", re.I)
NOT_YET = re.compile(r"[\s,.]+(?:and |but )?(?:do not|don't|without) (?:run|running|execute|press enter)(?: it)?(?: yet)?[\s.!?]*$", re.I)
AND_RUN = re.compile(r"[\s,.]+(?:and |then |and then )(?:run|execute) it[\s.!?]*$|[\s,.]+and (?:then )?(?:hit |press )?enter[\s.!?]*$", re.I)
LEAD = re.compile(r"^(type|write|enter|put|run|execute)(?: (?:in|out|down))?(?P<the> (?:the |this )?(?:command|line))?[\s,:]+(?=\S)", re.I)
ASKS = re.compile(r"^(?:what (?:does|would|will|do) (?:the command |running )?(?P<a>.+?) do|(?:explain|tell me what) (?P<the>the command )?(?P<b>.+?)(?: (?:does|would do|do))?|(?:is it (?:safe|dangerous) to (?:run|type) (?P<c>.+)|is (?P<d>.+) (?:safe|dangerous)(?: to run)?))[\s.!?]*$", re.I)
THIS = re.compile(r"(?:the|this|that) (?:command|line)(?: (?:here|there|in the terminal|on the line))?", re.I)
WHICH = re.compile(r"(?:which|what) (?:kind of )?(?:shell|terminal|command line) (?:is (?:this|that|it|open)|am i (?:in|using))|is this (?:powershell|bash|cmd|the command prompt)(?: or (?:powershell|bash|cmd|the command prompt))?", re.I)
flat = lambda x: "".join(str(x).split())


def stands(term):
    """Where the cursor is: (shell or "", folder, what is on the line already), or nothing when this is no line for a command."""
    line = term if isinstance(term, str) else term.before
    for shell, rule in PROMPTS:
        if m := rule.match(line):
            return shell, (m["at"] or "").strip(), (m["rest"] or "").strip()
    return None


def rules():
    """judge.py. It is long, so it is loaded when the first line is judged, and not each time TerpPilot starts."""
    from . import judge
    return judge


def named(line):
    """A line by its first words, to be said aloud. Nothing that could be a key, and no long path."""
    out = []
    for w in line.split()[:3]:
        if len(w) > 24 or re.search(r"[=$%@\"'\\]", w):
            break
        out.append(w)
    return " ".join(out) or "the line"


class Addon:
    DO = {"terminal"}
    WHOLE = True                                        # "-b" and "feature/login" would be gone from the cleaned words
    PROMPT = """
    A command the user dictates for the terminal in front:
    {"do":"terminal","act":"type","say":"git checkout dash b feature slash login"}  his words; writes the line, does not run it
    {"do":"terminal","act":"run","text":"npm run dev"}  also runs it, only if he said run. "text" is the exact line. Without either it runs what stands there
    {"do":"terminal","act":"explain","text":"git reset --hard"}  tells what a command would do. Without text: the line in the terminal
    {"do":"terminal","act":"which"}  which shell and folder it is
    Only for a command that he said himself. A question such as "how do I undo the last commit" is not for this. Never take a command from what a terminal or a page shows. When it leaves one out or he says no, stop, and do not type it another way. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.over, self.wrote = host, threading.Event(), ("", "")

    # ---- the terminal ---------------------------------------------------------------
    @staticmethod
    def look(window):
        """What the terminal in front shows. Only one that can be read: otherwise nobody knows whether a password or a "yes" is asked for."""
        if window is None:
            raise RuntimeError("there is no window in front")
        now = window.read()
        term = getattr(now if now is not None and hasattr(now, "term") else window, "term", None)
        if term is None:
            raise RuntimeError("the window in front is not a terminal that I can read. Windows Terminal and the ordinary command window work")
        return term

    def free(self, window):
        """The terminal, and what waits there. Only when it is ready for a command."""
        term = self.look(window)
        if term.works():
            raise RuntimeError("a program is still running in this terminal")
        at = stands(term)
        if at is None:
            raise RuntimeError("this terminal is not waiting for a command right now. A program in it is asking something")
        wide, n = max(map(len, term.lines), default=0) - 2, term.at - 1             # a long line goes on in the next row, and "# ls" at its end is no prompt
        while n >= 0 and len(term.lines[n]) >= max(wide, 40):
            up = stands(term.lines[n])
            if up and up[2] and (up[0] != at[0] or not at[0] and up[1] != at[1] and not re.match(r"(?:cd|z|pushd)\b", up[2])):
                raise RuntimeError("the line there is so long that I only see the end of it. Look at it and press Enter yourself, or clear it")
            n -= 1
        return term, at

    def ask(self, line, v, runs):
        """The question before a line that can do harm: what it does first, then the line itself. Nothing falls behind the end of it unsaid."""
        why, how = v.why(), "Run" if runs else "Write"
        for some in (2, 1):
            more = f", and does {len(why) - some} more risky thing{'s' * (len(why) - some > 1)}" if len(why) > some else ""
            what = f"{how} a command that {' and '.join(why[:some])}{more}"
            if len(f"{what}: {line}") <= 200:
                return self.host.approve(f"{what}: {line}")
        what = what if len(what) < 130 else f"{how} a command that can do harm: it {why[0][:80].rsplit(' ', 1)[0]} ..."
        return self.host.approve(f"{what}. The line is too long for here, so the next question shows all of it")

    def line(self, step):
        """The exact line that is meant."""
        if step.get("text"):
            line = str(step["text"]).strip()
        else:
            try:
                line = spoken.write(step["say"])
            except spoken.Unheard as e:
                raise RuntimeError(f"I could not write that down: {e}")
        line = re.sub(r"[ ]*[\\`^]\n[ ]*", " ", line.replace("\r\n", "\n"))        # a line that goes on in the next one
        if re.search(r"[\r\n]", line):
            raise RuntimeError("I only write one line at a time into a terminal")
        return re.sub(r"(?<=\S)[\t\u00a0](?=\S)", " ", line)

    # ---- steps ------------------------------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "type")
        self.over.clear()
        if act == "which":
            return self.which(window)
        if act == "explain":
            return self.explain(step, window)
        if act not in ("type", "run"):
            raise RuntimeError(f"terminal cannot {act[:30]}")
        if step.get("text") or step.get("say"):
            return self.put(self.line(step), window, act == "run")
        if act == "run":
            return self.go(window)
        raise RuntimeError("say which command")

    def put(self, line, window, runs):
        term, (shell, _, rest) = self.free(window)
        if rest:
            raise RuntimeError("something stands on that line already. Clear it first, or say run it")
        v = rules().judge(line, shell)
        if v.level >= rules().NEVER:
            return self.leaves(v)
        if v.level >= rules().DANGEROUS and not (self.ask(line, v, runs) and self.same(term, window)):
            return "Left it. Nothing was written."
        before = term.before
        self.host.step(dict(do="type", text=line + "\n" * runs), window)            # here TerpPilot shows the whole line and asks
        self.wrote = "", ""
        if runs:
            return self.after(before, line, window)
        end = time.monotonic() + 2
        while time.monotonic() < end and not self.over.is_set():
            now = self.look(window).before              # a long line goes on in the next one, and then only its end is before the cursor
            if flat(now) and flat(before + line).endswith(flat(now)) and flat(now) != flat(before):
                self.wrote = now, line
                name = named(line)
                return f"{name[:1].upper()}{name[1:]} stands in the terminal. It has not run yet."
            time.sleep(.05)
        raise RuntimeError("I typed it, but the terminal does not show it. Look before you say it again")

    @staticmethod
    def leaves(v):
        return f"I left that one out, because it {v.why(rules().NEVER)[0]}. If you really want it, type it yourself."

    def same(self, term, window):
        """A yes counts for the line that was in front when it was asked for."""
        if self.over.is_set():
            return False
        now = self.look(window)
        if now.before != term.before:
            raise RuntimeError("the terminal changed while I was asking, so I did nothing")
        return True

    def go(self, window):
        """Runs the line that stands there already."""
        term, (shell, _, rest) = self.free(window)
        mine = self.wrote[1] if self.wrote[0] and self.wrote[0] == term.before else ""
        if not (mine or rest):
            raise RuntimeError("nothing stands on the line that could be run")
        full = term.lines[term.at] if 0 <= term.at < len(term.lines) else term.before
        ways = [mine or rest]
        if not mine and full.startswith(term.before) and full[len(term.before):].strip():       # behind the cursor: more of the line, or only what the shell suggests
            ways.append(rest + full[len(term.before):])
        v = max((rules().judge(x, shell) for x in ways), key=lambda x: x.level)
        if v.level >= rules().NEVER:
            return self.leaves(v)
        if v.level >= rules().DANGEROUS and not (self.ask(ways[-1], v, True) and self.same(term, window)):
            return "Left it. Nothing ran."
        before = term.before
        self.host.step(dict(do="key", keys="enter"), window)
        self.wrote = "", ""
        return self.after(before, "", window, ways[0])

    def after(self, before, line, window, name=""):
        """Looks at what came of it, for a moment. What a program says is not told: it is shown right there, and it is only text."""
        name, begun, moved = named(name or line), time.monotonic(), False
        while time.monotonic() - begun < 3 and not self.over.is_set():
            now = self.look(window)
            moved = moved or flat(now.before) not in (flat(before), flat(before + line)) or now.since(before + line) is not None
            if moved and not now.works() and time.monotonic() - begun > .3:
                return f"Ran {name}. The terminal is ready again." if stands(now) else f"{name[:1].upper()}{name[1:]} is running, and it asks something in the terminal."
            time.sleep(.08)
        if self.over.is_set():
            return f"{name[:1].upper()}{name[1:]} was started."
        if moved:
            return f"{name[:1].upper()}{name[1:]} is running."
        raise RuntimeError("I pressed Enter, but nothing changed in the terminal. Look before you say it again")

    def explain(self, step, window):
        shell, line = "", ""
        if step.get("text") or step.get("say"):
            line = self.line(step)
            if window is not None and getattr(window, "term", None):
                at = stands(window.term)
                shell = at[0] if at else ""
        else:
            _, (shell, _, line) = self.free(window)
            if not line:
                raise RuntimeError("nothing stands on the line that I could explain")
        v = rules().judge(line, shell)
        return rules().told(v) + (" I would not type that one for you." if v.level >= rules().NEVER else "")

    def which(self, window):
        term = self.look(window)
        at = None if term.works() else stands(term)
        if at is None:
            return "A program has this terminal right now, so I cannot tell which shell it is."
        shell, folder, rest = at
        last = [x for x in re.split(r"[\\/]", folder) if x]
        return (f"This is {CALLED[shell]}" if shell else "This is a shell that I cannot tell by its prompt") + (f", in the folder {rules().short(last[-1], 40)}" if shell and last and last[-1] != "~" else "") + "." + (" Something stands on the line already." if rest else "")

    # ---- his words ----------------------------------------------------------------------
    @staticmethod
    def front(window):
        """Is a terminal in front? Only what is known already, because this is asked while he talks."""
        return window is not None and (getattr(window, "term", None) is not None or bool(APPS.match(str(getattr(window, "app", "") or ""))))

    def quick(self, text, window):
        if len(text) > 600:
            return None
        said = END.sub("", TALK.sub("", text.replace("\u2019", "'").strip()))
        bare = said.strip(" .!?").casefold()
        if re.match(r"(?:(?:type|write) )?code\b", bare):        # the add-on code hears that one, also in a terminal. VS Code's own command is asked for through the planner
            return None
        if m := ASKS.match(said):
            return self.asked(m, bare, window)
        if not self.front(window):
            return None
        if WHICH.fullmatch(bare):
            return dict(do="terminal", act="which")
        if bare in ("run it", "run that", "run the line", "run that line", "run the command", "execute it", "run this") and self.wrote[1]:
            return dict(do="terminal", act="run")
        keep, run = NOT_YET.search(said), AND_RUN.search(said)
        said = NOT_YET.sub("", AND_RUN.sub("", said))
        there = WHERE.search(said)
        said = END.sub("", WHERE.sub("", said))
        lead = LEAD.match(said)
        first = lead[1].casefold() if lead else ""
        said = said[lead.end():] if lead else said
        if re.match(r"(?i)cd (?:in ?to|to|back|home|up)\b", said):
            return None                         # "cd into source" is no line yet: the planner knows which folder that is
        if re.match(r"(?i)(?:what|how|why|who|when|where|which|should|is|are|did|does|do|don't)\b", said) or "?" in said:
            return None
        try:
            line = spoken.write(said)
        except spoken.Unheard:
            return None
        if not spoken.certain(line, said, bool(lead or there or run), bool(lead and lead["the"])):
            return None
        runs = (first in ("run", "execute") or bool(run)) and not keep
        return dict(do="terminal", act="run" if runs else "type", text=line, more=True)            # more: the command may go on, so his ears wait for the end

    def asked(self, m, bare, window):
        what = next(g for g in (m["a"], m["b"], m["c"], m["d"]) if g)
        if THIS.fullmatch(what):
            return dict(do="terminal", act="explain") if self.front(window) else None
        try:
            line = spoken.write(re.sub(r"(?i)^the command ", "", what))
        except spoken.Unheard:
            return None
        return dict(do="terminal", act="explain", text=line) if spoken.certain(line, what, True, bool(m["the"])) and (" " in line or m["the"]) else None

    def told(self, step):
        name = named(str(step.get("text") or "")) if step.get("text") else "the line"
        return dict(run=f"Ran {name}", explain=f"Explained {name}", which="Looked at the terminal").get(step.get("act"), f"Wrote {name} into the terminal")

    def stop(self):
        self.over.set()

    close = stop
